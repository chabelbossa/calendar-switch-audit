"""Balance checks for the released switch and abbreviation examples."""

import unittest

from audit.marking import contrasts
from audit.replay import load
from audit.stats import verdict


class MarkingChecks(unittest.TestCase):
    def test_reconstruct_complete_extension(self):
        rows = load("pairs")
        groups = contrasts((r["case"], not verdict(r)["strict"]) for r in rows)
        a, b = groups["any_double_period"], groups["no_double_period"]
        self.assertEqual([len(a["families"]), len(b["families"])], [34, 30])
        self.assertEqual(a["abbreviated_requests_with_double_period"], 80)
        self.assertEqual([a["n_per_site"], b["n_per_site"]], [68, 60])
        self.assertEqual(a["mixed"], {"changed": 19, "stable": 19, "D": 0})
        self.assertEqual(b["abbrev"], {"changed": 17, "stable": 22, "D": -5 / 60})
        self.assertAlmostEqual(a["mixed_minus_abbrev"], -1 / 68)
        self.assertAlmostEqual(b["mixed_minus_abbrev"], 13 / 60)

    def test_unpaired_calendar_or_repaired_string(self):
        for key in ("initial", "request", "goal"):
            rows = [(r["case"], False) for r in load("pairs") if r["case"]["family"] == "t16"]
            with self.assertRaises(ValueError):
                contrasts(rows[:-1])
            with self.assertRaises(ValueError):
                contrasts(rows + rows[:1])
            damaged = next(c for c, _ in rows if ".." in c["request"])
            if key == "initial":
                damaged[key][0]["minutes"] += 1
            if key == "request":
                damaged[key] = damaged[key].replace("..", ".")
            if key == "goal":
                damaged[key]["A"] = "2027-01-11"
            with self.assertRaises(ValueError):
                contrasts(rows)
