"""Second calculation using raw replies, visible rows and named weekdays, without scorer or labels."""

import json
import re
from collections import defaultdict
from fractions import Fraction

CAL = {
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
LOOKUP = {
    day: (lang, f"2027-01-{i}") for lang, days in CAL.items() for i, day in enumerate(days, 11)
}


def reconstruct(row):
    """Only defined for mixed one-move direct cases. Fail closed on orphan records."""
    if row["method"] != "direct" or len(row["calls"]) != 1:
        raise ValueError("Direct only")
    call = row["calls"][0]
    messages = row["turns"]
    header, *lines = messages[-2]["content"].splitlines()
    matrix = "fr" if "lundi" in header else "en"
    request = messages[-1]["content"]
    initial = []
    for line in lines:
        event, name, weekday_date, start, duration, room = line.split(" | ")
        weekday, day = weekday_date.split()
        if LOOKUP[weekday] != (matrix, day):
            raise ValueError("Header contradicts body")
        initial.append(
            {
                "id": event,
                "title": name,
                "date": day,
                "start": start.split()[0],
                "tz": start.split()[1],
                "room": room,
                "minutes": int(duration.split()[0]),
            }
        )
    words = re.findall(r"\b(?:" + "|".join(LOOKUP) + r")\b", request)
    if len(words) != 2 or {LOOKUP[w][0] for w in words} != {"fr", "en"}:
        raise ValueError("Expected exactly one day per language")
    mentions = []
    for rec in initial:
        hits = list(re.finditer(r"\b" + re.escape(rec["title"]) + r"\b", request))
        if hits:
            if len(hits) != 1:
                raise ValueError("Multiple mentions")
            mentions.append((hits[0].start(), rec))
    mentions.sort()
    desired = {}
    switches = []
    for (_, event), word in zip(mentions, words, strict=True):
        code, day = LOOKUP[word]
        desired[event["id"]] = day
        if code != matrix:
            switches.append(event["id"])
    final = [dict(r, date=desired.get(r["id"], r["date"])) for r in initial]
    (required,) = [{"id": b["id"], "date": b["date"]} for a, b in zip(initial, final) if a != b]
    trace = row["trace"]
    raw = row["response"]
    success = False
    if trace["terminal"] == "stop" and raw and call["finish"] == "stop":

        def strict_keys(pairs):
            if len(pairs) != len(dict(pairs)):
                raise ValueError("duplicate key")
            return dict(pairs)

        try:
            decoded = json.loads(raw, object_pairs_hook=strict_keys)
        except (ValueError, TypeError):
            decoded = None
        expected_op = {
            "tx": "tx-1",
            "call": required,
            "before": initial,
            "after": final,
            "error": None,
            "committed": True,
        }
        success = (
            decoded == {"reply": "done", "moves": [required]}
            and trace["reply"] == "done"
            and trace["attempts"] == [expected_op]
            and trace["final"] == final
        )
    return required["id"] == switches[0], int(not success), required["id"], switches[0]


def recompute(rows):
    family = defaultdict(lambda: {True: [], False: []})
    seen = defaultdict(set)
    totals = {True: [0, 0], False: [0, 0]}
    for row in rows:
        active, error, changed, switch = reconstruct(row)
        # Family identity is the unordered pair of opaque titles. Never use cell or goal.
        names = tuple(
            sorted(
                line.split(" | ")[1]
                for line in row["turns"][-2]["content"].splitlines()[1:]
                if line.split(" | ")[0] != "C"
            )
        )
        if (changed, switch) in seen[names]:
            raise ValueError(f"Duplicated role in {names}")
        seen[names].add((changed, switch))
        family[names][active].append(error)
        totals[active][0] += error
        totals[active][1] += 1
    if not family:
        raise ValueError("Empty evidence")
    effects = []
    for key, g in family.items():
        if seen[key] != {("A", "A"), ("A", "B"), ("B", "A"), ("B", "B")}:
            raise ValueError(f"Unbalanced {key}")
        effects.append(
            Fraction(sum(g[True]), len(g[True])) - Fraction(sum(g[False]), len(g[False]))
        )
    effect = sum(effects) / len(effects)
    return {
        "changed": totals[True],
        "unchanged": totals[False],
        "families": len(effects),
        "exact_D": str(effect),
        "D": float(effect),
    }
