"""Exercise the deployable information boundary and the deliberately privileged exception."""

import copy
import json
import unittest

from audit.replay import load, replay
from audit.stages import extracted, first, reconstruct, request_bodies, second


class StageChecks(unittest.TestCase):
    def test_reference_visible_only_in_diagnostic(self):
        for r in load("methods"):
            changed = copy.deepcopy(r)
            changed["case"]["goal"] = {}
            changed["case"]["cell"] = "dummy"
            if r["method"] == "gold_values":
                with self.assertRaises(ValueError):
                    reconstruct(changed)
            else:
                self.assertEqual(reconstruct(r), reconstruct(changed))

    def test_diff_removes_only_identical_predictions(self):
        sample = load("primary")[47]["turns"]
        draft = '{"A":["2027-01-14","2027-01-15"],"B":["2027-01-17","2027-01-17"]}'
        self.assertEqual(first("diff", sample), first("no_diff", sample))
        for method, expected_ids in [("diff", {"A"}), ("no_diff", {"A", "B"})]:
            hint = second(method, sample, draft)[-1]["content"]
            self.assertTrue(hint.startswith(sample[-1]["content"]))
            self.assertEqual(set(json.loads(hint.split("): ")[-1])), expected_ids)
        for bad in ["null", "[]", '{"A":[1,2]}', '{"A":[],"A":[]}', '{"C":{}}']:
            self.assertIsNone(extracted(bad))
            self.assertTrue(second("diff", sample, bad)[-1]["content"].endswith("null"))
        with self.assertRaises(ValueError):
            first("gold_values", sample)

    def test_stored_input_hash_is_checked(self):
        r = load("methods")[0]
        r["preparation"] = '{"A":["2027-01-11","2027-01-14"]}'
        with self.assertRaises(ValueError):
            replay(r)

    def test_extraction_is_scored_before_execution(self):
        from audit.replay import preparation_check

        cases = [r for r in load("methods") if r["method"] == "diff"]
        result = preparation_check(cases)
        self.assertEqual(result["n"], 8)
        self.assertEqual(result["empty_delta"], 8)
        self.assertEqual(result["rescued_despite_empty"], 5)
        self.assertEqual(result["correct_delta"], 0)
        malformed = copy.deepcopy(cases[0])
        malformed["preparation"] = "invalid JSON"
        score = preparation_check([malformed])
        self.assertEqual([score["parsed"], score["empty_delta"], score["correct_delta"]], [0, 0, 0])

    def test_native_and_chat_requests(self):
        row = load("methods")[0]
        first_stage, second_stage = request_bodies(row)
        self.assertEqual(first_stage["path"], "/completion")
        self.assertEqual(first_stage["body"]["n_predict"], 256)
        self.assertTrue(first_stage["body"]["prompt"].endswith("<think>\n\n</think>\n\n"))
        self.assertEqual(second_stage["path"], "/v1/chat/completions")
        self.assertEqual(second_stage["body"]["max_tokens"], 2144)
        self.assertEqual(second_stage["body"]["messages"], reconstruct(row)[1])
        early = next(r for r in load("pilot") if len(r["calls"]) == 2)
        self.assertEqual([v["body"]["max_tokens"] for v in request_bodies(early)], [1200, 1200])
        row["calls"][1]["cap"] += 1
        with self.assertRaises(ValueError):
            request_bodies(row)

    def test_clipped_first_stage_does_not_write(self):
        r = next(r for r in load("pilot") if r["method"] == "diff" and len(r["calls"]) == 1)
        self.assertEqual(len(reconstruct(r)), 1)
        self.assertEqual(replay(r)["commits"], 0)
        self.assertFalse(replay(r)["strict"])
