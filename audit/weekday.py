"""Descriptive audit selected after inspecting the wrong writes. No exclusion."""

from collections import defaultdict

WEEK = [f"2027-01-{i}" for i in range(11, 18)]


def first_wrong_day(case, trace):
    """A real first commit changes the authorized event to an unintended date."""
    moves = [
        (row["id"], row["date"], case["goal"][row["id"]])
        for row in case["initial"]
        if row["id"] in case["goal"] and row["date"] != case["goal"][row["id"]]
    ]
    if len(moves) != 1 or moves[0][2] not in WEEK:
        raise ValueError("Expected exactly one required move within the study week")
    event, old, desired = moves[0]
    attempts = trace["attempts"]
    if not attempts or not attempts[0]["committed"]:
        return desired, False
    call = attempts[0]["call"]
    return desired, call["id"] == event and call["date"] not in (old, desired)


def day_breakdown(items):
    """Count failures and the named subset on all histories for each target date."""
    result = defaultdict(dict)
    pairs = defaultdict(dict)
    observed = set()
    for key, case, trace, passed in items:
        if key in observed:
            raise ValueError("Duplicate observation")
        observed.add(key)
        kind, cell = case["kind"], case["cell"]
        if (kind == "mono" and cell not in ("1M", "2M")) or (
            kind != "mono"
            and (kind not in ("mixed", "abbrev") or cell not in ("1A", "1B", "2A", "2B"))
        ):
            raise ValueError("Unexpected arm or cell")
        day, wrong = first_wrong_day(case, trace)
        side = "unmarked" if kind == "mono" else "changed" if cell in ("1A", "2B") else "stable"
        by_arm = pairs[case["family"], cell[0]]
        if (kind, side) in by_arm:
            raise ValueError("Duplicate history side")
        by_arm[kind, side] = day
        group = result[day].setdefault(
            kind + "_" + side,
            {"n": 0, "strict_failures": 0, "wrong_day_first_keys": []},
        )
        group["n"] += 1
        group["strict_failures"] += int(not passed)
        if wrong:
            if passed:
                raise ValueError("Unauthorized date passed strict")
            group["wrong_day_first_keys"].append(key)
    expected = {
        ("mixed", "changed"),
        ("mixed", "stable"),
        ("abbrev", "changed"),
        ("abbrev", "stable"),
        ("mono", "unmarked"),
    }
    if len(pairs) != 128 or any(
        set(v) != expected or len(set(v.values())) != 1 for v in pairs.values()
    ):
        raise ValueError("Expected five matched versions of each extension history")
    return dict(sorted(result.items()))
