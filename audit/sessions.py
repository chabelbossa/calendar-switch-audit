"""Exploratory restart diagnostics. No case can be dropped from the main result."""

from collections import defaultdict


def segments(items):
    """Each item is (family, cell, session date, strict failure, truncated, timeout)."""
    sessions = ["2026-12-16", "2026-12-19"]
    groups = defaultdict(dict)
    for family, cell, date, failed, clipped, timeout in items:
        key = (family, cell[0])
        changed = cell in ("1A", "2B")
        if date not in sessions or cell not in ("1A", "1B", "2A", "2B") or changed in groups[key]:
            raise ValueError("Unexpected paired item")
        groups[key][changed] = (date, int(failed), int(clipped), int(timeout))
    if len(groups) != 128 or any(set(g) != {False, True} for g in groups.values()):
        raise ValueError("Expected 128 complete history pairs")
    by_start = defaultdict(list)
    for key, g in sorted(groups.items()):
        a, b = g[True], g[False]
        by_start[a[0] + "/" + b[0]].append((a, b))
    result = []
    for sequence, pairs in sorted(by_start.items()):
        change, stable = sequence.split("/")
        plus = sum(a[1] > b[1] for a, b in pairs)
        minus = sum(a[1] < b[1] for a, b in pairs)
        result.append(
            {
                "changed_run": change,
                "stable_run": stable,
                "n": len(pairs),
                "changed_fail": sum(a[1] for a, b in pairs),
                "stable_fail": sum(b[1] for a, b in pairs),
                "changed_only": plus,
                "stable_only": minus,
                "ties": len(pairs) - plus - minus,
                "changed_clip": sum(a[2] for a, b in pairs),
                "stable_clip": sum(b[2] for a, b in pairs),
                "changed_timeout": sum(a[3] for a, b in pairs),
                "stable_timeout": sum(b[3] for a, b in pairs),
                "gap": (plus - minus) / len(pairs),
            }
        )
    return result
