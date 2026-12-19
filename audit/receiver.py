"""Post hoc receiver comparison on identical saved calls. No new inference."""

import json
from collections import Counter

DAYS = {
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    "fr": ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"],
}
POLICIES = {"english": ("en",), "bilingual": ("en", "fr")}


def unique(pairs):
    if len(pairs) != len(dict(pairs)):
        raise ValueError("Duplicate key")
    return dict(pairs)


def dispatch(initial, text, finish, policy):
    """The receiver has no access to the intended event or weekday."""
    allowed = {
        word: f"2027-01-{i}" for lang in POLICIES[policy] for i, word in enumerate(DAYS[lang], 11)
    }
    if finish != "stop":
        return None, initial
    try:
        envelope = json.loads(text, object_pairs_hook=unique)
    except (ValueError, TypeError, RecursionError):
        return None, initial
    if (
        not isinstance(envelope, dict)
        or set(envelope) != {"name", "arguments"}
        or envelope["name"] != "set_weekday"
    ):
        return None, initial
    args = envelope["arguments"]
    if (
        not isinstance(args, dict)
        or set(args) != {"id", "weekday"}
        or args["id"] not in [r["id"] for r in initial]
        or not isinstance(args["weekday"], str)
        or args["weekday"] not in allowed
    ):
        return None, initial
    move = {"id": args["id"], "date": allowed[args["weekday"]]}
    final = [dict(r, date=move["date"]) if r["id"] == move["id"] else r for r in initial]
    return move, final


def assess(row, policy):
    case = row["case"]
    initial = case["initial"]
    move, final = dispatch(initial, row["response"], row["finish"], policy)
    goal = {"id": case["id"], "date": f"2027-01-{11 + case['day_index']}"}
    expected = [dict(r, date=goal["date"]) if r["id"] == goal["id"] else r for r in initial]
    if expected == initial:
        raise ValueError("The one-call comparison requires one real change")
    if policy == "english" and (final != row["final"] or move != row["commit"]):
        raise ValueError("English replay differs from the recorded outcome")
    if move is None:
        return "rejected"
    if move == goal and final == expected:
        return "correct"
    return "redundant" if final == initial else "wrong_change"


def summarize_receivers(rows):
    """Keep the measured English contract and bilingual simulation distinct."""
    paired = {}
    for r in rows:
        c = r["case"]
        key = (c["pair"], c["mode"])
        if key in paired:
            raise ValueError("Duplicate pair member")
        paired[key] = r
    if set(paired) != {(n, m) for n in range(42) for m in ("FT", "PAR")}:
        raise ValueError("Expected 42 complete FT/PAR pairs")
    for i in range(42):
        a, b = (paired[i, m]["case"] for m in ("FT", "PAR"))
        if (
            any(a[k] != b[k] for k in ["initial", "id", "matrix", "day_index"])
            or a["day_index"] != i % 7
            or a["request"].count(DAYS["fr"][i % 7]) != 1
            or a["request"].replace(DAYS["fr"][i % 7], DAYS["en"][i % 7]) != b["request"]
        ):
            raise ValueError(f"Unmatched interface pair {i}")
    result = {}
    for policy in POLICIES:
        entry = {}
        for mode in ("FT", "PAR"):
            values = [assess(paired[i, mode], policy) for i in range(42)]
            counts = Counter(values)
            entry[mode] = {
                "n": len(values),
                "accepted": len(values) - counts["rejected"],
                "rejected": counts["rejected"],
                "correct": counts["correct"],
                "wrong_change": counts["wrong_change"],
                "redundant": counts["redundant"],
                "wrong_change_pairs": [i for i, v in enumerate(values) if v == "wrong_change"],
                "correct_by_frame": [values[i : i + 7].count("correct") for i in range(0, 42, 7)],
            }
        entry["par_minus_ft_correct"] = (entry["PAR"]["correct"] - entry["FT"]["correct"]) / 42
        result[policy] = entry
    return result
