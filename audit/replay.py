"""Replay the task-facing records and reduce intact families to paired differences."""

import hashlib
import json
from pathlib import Path
from statistics import mean

from .calendar_api import WEEK, execute
from .frame_sensitivity import frame_sensitivity
from .independent import recompute, reconstruct
from .marking import contrasts
from .receiver import summarize_receivers
from .sessions import segments
from .stages import extracted, request_bodies
from .stats import analyze, compare, paired_interval, summarize, verdict
from .weekday import day_breakdown

ROOT = Path(__file__).resolve().parents[1]
SIZE = {
    "primary": 64,
    "repeat": 64,
    "pilot": 96,
    "controls": 66,
    "methods": 40,
    "pairs": 512,
    "mono": 128,
    "strategies": 320,
}
MATCHED = {
    "primary": {"t09", "t10"},
    "pairs": {
        "t04",
        "t16",
        "t19",
        "t28",
        "t37",
        "t38",
        "t46",
        "t47",
        "x07",
        "x12",
        "x13",
        "x15",
        "x22",
        "x23",
        "x27",
        "x32",
    },
}
METHODS = ("direct", "translate", "reconsider", "diff", "no_diff", "gold_values")
DAYS = {
    "en": [
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
        "Sunday",
    ],
    "fr": ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"],
}
READ = {
    "en": "Please show me this week's calendar without changing it.",
    "fr": "Montre-moi le calendrier de cette semaine sans rien modifier.",
}


def check_hashes():
    names = {"data/" + name + ".jsonl" for name in SIZE}
    names.update(
        {
            "data/adversarial.jsonl",
            "data/first.json",
            "data/schema.txt",
            "data/receiver.jsonl",
        }
    )
    for line in (ROOT / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        wanted, name = line.split("  ", 1)
        if name not in names or hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != wanted:
            raise ValueError("Unexpected or modified input " + name)
        names.remove(name)
    if names:
        raise ValueError(f"Missing digests for {sorted(names)}")


def load(group):
    if group not in SIZE:
        raise ValueError("Unknown group")
    content = (ROOT / "data" / (group + ".jsonl")).read_text(encoding="utf-8")
    rows = [json.loads(line) for line in content.splitlines()]
    width = 3 if group == "pilot" else 4
    start = 1 if group == "pilot" else 0
    keys = [f"{group}-{i + start:0{width}}" for i in range(SIZE[group])]
    if [r["key"] for r in rows] != keys:
        raise ValueError(f"Incomplete or reordered group {group}")
    return rows


def turns(case):
    """Build the read-only exchange without looking at the goal or the condition."""
    lang = case["matrix"]
    words = DAYS[lang]
    lines = ["UTC | " + " | ".join(f"{w} {d}" for w, d in zip(words, WEEK))]
    for e in case["initial"]:
        day = words[WEEK.index(e["date"])]
        lines.append(
            f"{e['id']} | {e['title']} | {day} {e['date']} | "
            f"{e['start']} UTC | {e['minutes']} min | {e['room']}"
        )
    return [
        {"role": "user", "content": case.get("read", READ[lang])},
        {"role": "assistant", "content": "\n".join(lines)},
        {"role": "user", "content": case["request"]},
    ]


def direct_payload(row):
    """Return the original direct JSON chat request. This function never sends it."""
    if row["method"] != "direct" or len(row["calls"]) != 1:
        raise ValueError("Only direct episodes have a single unmodified request")
    return request_bodies(row)[0]["body"]


def replay(row):
    case = row["case"]
    if row["turns"] != turns(case):
        raise ValueError("Visible input drift for " + row["key"])
    request_bodies(row)
    last = row["calls"][-1]
    closed_late = row["trace"]["terminal"] == "timeout" and last["finish"] == "stop"
    trace = execute(case["initial"], row["response"], last["finish"], post_timeout=closed_late)
    if trace != row["trace"]:
        raise ValueError("Replay differs from recorded transactions for " + row["key"])
    result = verdict(row)
    if not result["audit_ok"]:
        raise ValueError("Inconsistent receipt for " + row["key"])
    return result


def select(rows, **filters):
    return [r for r in rows if all(r.get(k, r["case"].get(k)) == v for k, v in filters.items())]


def paired(rows):
    effects = analyze(rows)
    effects["state_D"] = analyze(rows, nboot=1, outcome="final_ok")["D"]
    if rows[0]["case"]["kind"] == "mixed":
        # The second path uses the dates, titles, visible text and writes only.
        for row in rows:
            active, error, changed, switch = reconstruct(row)
            if (
                changed + switch
                != {"1A": "AA", "1B": "AB", "2A": "BA", "2B": "BB"}[row["case"]["cell"]]
                or error != int(not verdict(row)["strict"])
                or active != (changed == switch)
            ):
                raise ValueError("Visible reconstruction disagrees on " + row["key"])
        other = recompute(rows)
        if other["D"] != effects["D"] or other["families"] != effects["families"]:
            raise ValueError("Independent estimate differs")
        effects["exact_D"] = other["exact_D"]
    if effects["families"] != effects["n_quartets"]:
        raise ValueError("Supplementary diagnostics require one quartet per family")
    # Bound the result if every capped response were individually recoverable.
    clipped = [
        sum(verdict(r)["clipped"] for r in rows if r["case"]["cell"] in side)
        for side in (("1A", "2B"), ("1B", "2A"))
    ]
    n = 2 * effects["families"]
    effects["clipping_bounds"] = [
        effects["D"] - clipped[0] / n,
        effects["D"] + clipped[1] / n,
    ]
    if rows[0]["case"]["kind"] == "mixed":
        from .exact import exact_interval

        weights = [int(2 * d) for d in effects["effects"].values()]
        effects["exact_ci"] = list(map(float, exact_interval(weights)))
    return effects


def session_diagnostics(rows):
    data = []
    for row in rows:
        score = verdict(row)
        c = row["case"]
        data.append(
            (
                c["family"],
                c["cell"],
                row["session"],
                not score["strict"],
                score["clipped"],
                score["timeout"],
            )
        )
    return segments(data)


def preparation_check(rows):
    """Evaluate the prediction upstream of execution, after collecting all outputs."""
    checks = []
    for row in rows:
        c = row["case"]
        goal = {
            e["id"]: [e["date"], c["goal"][e["id"]]] for e in c["initial"] if e["id"] in c["goal"]
        }
        pairs = extracted(row.get("preparation", ""))
        expected = {k: v for k, v in goal.items() if v[0] != v[1]}
        delta = None if pairs is None else {k: v for k, v in pairs.items() if v[0] != v[1]}
        ok = verdict(row)["strict"]
        checks.append(
            {
                "parsed": pairs is not None,
                "exact": pairs == goal,
                "correct_delta": delta == expected,
                "empty_delta": delta == {},
                "strict": ok,
                "rescued_despite_empty": delta == {} and ok,
            }
        )
    return {"n": len(checks), **{k: sum(c[k] for c in checks) for k in checks[0]}}


def methods(direct, additional, subset):
    rows = [r for r in direct if r["case"]["family"] in subset]
    output = {}
    pools = {"direct": rows}
    if len(rows) != 4 * len(subset) or len(additional) != len(rows) * 5:
        raise ValueError("Incorrect matched sample size")
    tasks = {(r["case"]["family"], r["case"]["cell"]): r["case"] for r in rows}
    for r in additional:
        if tasks.get((r["case"]["family"], r["case"]["cell"])) != r["case"]:
            raise ValueError("Unmatched task " + r["key"])
    for name in METHODS:
        if name != "direct":
            pools[name] = select(additional, method=name)
        pool = pools[name]
        output[name] = {"cost": summarize(pool), "vs_direct": compare(rows, pool)}
        if name in ("diff", "no_diff"):
            output[name]["preparation"] = preparation_check(pool)
    output["diff_vs_no_diff"] = compare(pools["no_diff"], pools["diff"])
    return output


def summary(groups):
    for batch in groups.values():
        for row in batch:
            replay(row)
    sets = {
        "primary": groups["primary"],
        "repeat": groups["repeat"],
        "mixed": select(groups["pairs"], kind="mixed"),
        "abbrev": select(groups["pairs"], kind="abbrev"),
    }
    if len(sets["mixed"]) != 256 or len(sets["abbrev"]) != 256:
        raise ValueError("The extension requires two complete arms")
    if any(row["method"] != "direct" for rows in sets.values() for row in rows):
        raise ValueError("Unexpected intervention in a direct arm")
    for original, repeat in zip(sets["primary"], sets["repeat"], strict=True):
        if original["case"] != repeat["case"] or direct_payload(original) != direct_payload(repeat):
            raise ValueError("Unmatched repeat for " + original["key"])
    effects = {name: paired(rows) for name, rows in sets.items()}
    if effects["primary"]["effects"].keys() & effects["mixed"]["effects"].keys():
        raise ValueError("Overlapping primary and extension families")
    x, y = (effects[k]["effects"] for k in ("mixed", "abbrev"))
    if x.keys() != y.keys():
        raise ValueError("Unbalanced abbreviation comparison")
    delta = [x[k] - y[k] for k in sorted(x)]
    records = {name: summarize(rows) for name, rows in sets.items()}
    for method in ("direct", "diff"):
        records["pilot_" + method] = summarize(select(groups["pilot"], method=method))
    for kind in sorted({r["case"]["kind"] for r in groups["controls"]}):
        records["control_" + kind] = summarize(select(groups["controls"], kind=kind))
    for lang in DAYS:
        records["mono_" + lang] = summarize(select(groups["mono"], matrix=lang))
    lines = (ROOT / "data/receiver.jsonl").read_text(encoding="utf-8").splitlines()
    receivers = summarize_receivers([json.loads(line) for line in lines])
    restart = {k: session_diagnostics(sets[k]) for k in ("mixed", "abbrev")}
    return {
        "receivers": receivers,
        "receiver_sensitivity": frame_sensitivity(receivers),
        "restart": restart,
        "weekday": day_breakdown(
            (r["key"], r["case"], r["trace"], verdict(r)["strict"])
            for group in ("pairs", "mono")
            for r in groups[group]
        ),
        "marking": contrasts((r["case"], not verdict(r)["strict"]) for r in groups["pairs"]),
        "episodes": sum(map(len, groups.values())),
        "paired": effects,
        "outcomes": records,
        "mixed_minus_abbrev": {"D": mean(delta), "ci": paired_interval(delta)},
        "primary_methods": methods(sets["primary"], groups["methods"], MATCHED["primary"]),
        "extension_methods": methods(sets["mixed"], groups["strategies"], MATCHED["pairs"]),
    }
