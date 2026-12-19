"""Paired wording check and a descriptive split prompted by adjacent periods."""

from collections import defaultdict

FULL = {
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
SHORT = {
    "en": ["Mon.", "Tue.", "Wed.", "Thu.", "Fri.", "Sat.", "Sun."],
    "fr": ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."],
}
CELLS = ("1A", "1B", "2A", "2B")


def wording(case):
    """Substitute only the marked word, retaining all surrounding punctuation."""
    lang = case["matrix"]
    other = {"fr": "en", "en": "fr"}[lang]
    event = case["cell"][1]
    day = case["goal"][event]
    idx = [f"2027-01-{i}" for i in range(11, 18)].index(day)
    mark = FULL[other][idx] if case["kind"] == "mixed" else SHORT[lang][idx]
    text = case["request"]
    if text.count(mark) != 1:
        raise ValueError("Expected one marked weekday")
    return text.replace(mark, FULL[lang][idx])


def contrasts(items):
    """Each item contains an extension case and its strict failure indicator."""
    arms = ("mixed", "abbrev")
    grid = defaultdict(dict)
    for case, failed in items:
        key = case["kind"], case["cell"]
        family = grid[case["family"]]
        if key in family or key[0] not in arms or key[1] not in CELLS:
            raise ValueError("Unexpected or duplicate item")
        if type(failed) is not bool:
            raise ValueError("Expected a Boolean failure indicator")
        family[key] = (case, failed)
    groups = defaultdict(list)
    if not grid:
        raise ValueError("Missing paired families")
    for name, rows in sorted(grid.items()):
        if len(rows) != 8:
            raise ValueError("Expected two complete quartets per family")
        cases = [case for case, _ in rows.values()]
        if len({wording(case) for case in cases}) != 1:
            raise ValueError("Unmatched templates in " + name)
        for cell in CELLS:
            a, b = (rows[kind, cell][0] for kind in arms)
            if a != dict(b, request=a["request"], kind="mixed"):
                raise ValueError("Unmatched calendar or task in " + name)
            if ".." in a["request"]:
                raise ValueError("Unexpected punctuation in mixed request")
        for kind in arms:
            a, b, c, d = (rows[kind, cell][0] for cell in CELLS)
            if (
                a["request"] != c["request"]
                or b["request"] != d["request"]
                or a["initial"] != b["initial"]
                or c["initial"] != d["initial"]
                or any(case["goal"] != a["goal"] for case in cases)
            ):
                raise ValueError("Unmatched histories in " + name)
        count = sum(".." in case["request"] for case in cases)
        groups["any_double_period" if count else "no_double_period"].append((name, rows, count))

    result = {}
    for label, families in sorted(groups.items()):
        n = 2 * len(families)
        entry = {
            "families": [name for name, _, _ in families],
            "n_per_site": n,
            "abbreviated_requests_with_double_period": sum(x for _, _, x in families),
        }
        for kind in arms:
            changed, stable = (
                sum(rows[kind, cell][1] for _, rows, _ in families for cell in side)
                for side in (("1A", "2B"), ("1B", "2A"))
            )
            entry[kind] = {
                "changed": changed,
                "stable": stable,
                "D": (changed - stable) / n,
            }
        entry["mixed_minus_abbrev"] = entry["mixed"]["D"] - entry["abbrev"]["D"]
        result[label] = entry
    return result
