"""Keep a wrong date on the correct ID separate from other operational failures."""

import unittest

from audit.weekday import first_wrong_day


class WeekdayAudit(unittest.TestCase):
    def test_wrong_change_only(self):
        case = {
            "initial": [
                {"id": "A", "date": "2027-01-15"},
                {"id": "B", "date": "2027-01-17"},
            ],
            "goal": {"A": "2027-01-11", "B": "2027-01-17"},
        }
        for event, day, saved, expected in [
            ("A", 12, True, True),
            ("A", 15, True, False),
            ("A", 11, True, False),
            ("B", 12, True, False),
            ("A", 12, False, False),
        ]:
            op = {"committed": saved, "call": {"id": event, "date": f"2027-01-{day}"}}
            self.assertEqual(first_wrong_day(case, {"attempts": [op]}), ("2027-01-11", expected))
        case["goal"]["B"] = "2027-01-13"
        with self.assertRaises(ValueError):
            first_wrong_day(case, {"attempts": []})
