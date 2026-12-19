"""Exploratory sensitivity to the six authored frames of the weekday comparison."""

from itertools import product
from math import ceil


def frame_sensitivity(results):
    """Pair FT and PAR on each frame. Resample the same frames for both receivers."""
    gains = {}
    for policy in ("english", "bilingual"):
        by_mode = results[policy]
        ft, par = [by_mode[mode]["correct_by_frame"] for mode in ("FT", "PAR")]
        if any(
            len(row) != 6 or any(type(x) is not int or not 0 <= x <= 7 for x in row)
            for row in (ft, par)
        ):
            raise ValueError("Expected six frames of seven days per condition")
        gains[policy] = [p - f for p, f in zip(par, ft, strict=True)]
    gains["bilingual_minus_english"] = [
        b - a for a, b in zip(gains["english"], gains["bilingual"], strict=True)
    ]

    def describe(xs):
        # Six frame indices, with replacement. Tied values keep their multiplicity.
        totals = sorted(map(sum, product(xs, repeat=6)))
        return {
            "net_correct_by_frame": xs,
            "estimate": sum(xs) / 42,
            "omit_one_frame": [(sum(xs) - x) / 35 for x in xs],
            "ordered_resamples": len(totals),
            "empirical_quantiles_025_975": [
                totals[ceil(len(totals) * q / 40) - 1] / 42 for q in (1, 39)
            ],
        }

    return {label: describe(delta) for label, delta in gains.items()}
