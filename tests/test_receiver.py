"""A receiver cannot look up the correct target before deciding whether to write."""

import json
import unittest

from audit.receiver import assess, dispatch


class ReceiverTests(unittest.TestCase):
    def setUp(self):
        self.initial = [{"id": "B", "date": "2027-01-16", "room": "R2"}]
        self.text = '{"name":"set_weekday","arguments":{"id":"B","weekday":"mercredi"}}'

    def test_unrecognized_and_semantically_wrong_are_distinct(self):
        case = {"id": "B", "day_index": 3, "initial": self.initial}
        row = {
            "case": case,
            "finish": "stop",
            "response": self.text,
            "commit": None,
            "final": self.initial,
        }
        self.assertEqual(assess(row, "english"), "rejected")
        self.assertEqual(assess(row, "bilingual"), "wrong_change")
        call, final = dispatch(self.initial, self.text, "stop", "bilingual")
        self.assertEqual(call, {"id": "B", "date": "2027-01-13"})
        self.assertEqual(final, [{"id": "B", "date": "2027-01-13", "room": "R2"}])
        self.assertEqual(self.initial[0]["date"], "2027-01-16")
        case["day_index"] = 2
        self.assertEqual(assess(row, "bilingual"), "correct")

    def test_exact_names_only(self):
        for word in [None, "Mercredi", "WEDNESDAY", "mer.", {}, []]:
            data = json.loads(self.text)
            data["arguments"]["weekday"] = word
            self.assertIsNone(dispatch(self.initial, json.dumps(data), "stop", "bilingual")[0])
        for text in [self.text.replace('"B"', '"A"'), self.text.replace('"B"', '"B","id":"B"')]:
            self.assertIsNone(dispatch(self.initial, text, "stop", "bilingual")[0])
        self.assertIsNone(dispatch(self.initial, self.text, "timeout", "bilingual")[0])

    def test_both_rules_can_commit_the_same_word(self):
        english = self.text.replace("mercredi", "Wednesday")
        en = dispatch(self.initial, english, "stop", "english")
        both = dispatch(self.initial, english, "stop", "bilingual")
        self.assertEqual(en, both)
        self.assertEqual(en[0]["date"], "2027-01-13")
