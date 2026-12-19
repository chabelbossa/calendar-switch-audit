"""Regression checks against specified outcomes and recorded counterexamples."""

import json
import unittest
from copy import deepcopy

from audit.calendar_api import Calendar, execute, parse
from audit.independent import recompute
from audit.replay import ROOT, SIZE, check_hashes, direct_payload, load, replay, summary
from audit.scorer import score
from audit.stats import analyze, compare, contrast, verdict

DATA = ROOT / "data"


class Contracts(unittest.TestCase):
    def setUp(self):
        row = json.loads((DATA / "first.json").read_text(encoding="utf-8"))[0]
        self.initial, self.goal = row["initial"], row["goal"]

    def test_examples(self):
        for row in json.loads((DATA / "first.json").read_text(encoding="utf-8")):
            with self.subTest(name=row["name"]):
                result = verdict({"case": row, "trace": row["trace"]})
                for key, expected in row["manual"].items():
                    self.assertEqual(result[key], expected)

    def test_adversarial_cases(self):
        for line in (DATA / "adversarial.jsonl").read_text(encoding="utf-8").splitlines():
            c = json.loads(line)
            with self.subTest(name=c["name"]):
                moves = [
                    {"id": k, "date": f"2027-01-{v}" if type(v) is int else v}
                    for k, v in c.get("moves", [])
                ]
                raw = c.get("raw", json.dumps({"moves": moves, "reply": c.get("reply", "done")}))
                trace = execute(self.initial, raw, c.get("terminal", "stop"), c.get("after", False))
                result = score(self.initial, None if c.get("ambiguous") else self.goal, trace)
                for key, expected in c["expect"].items():
                    self.assertEqual(result[key], expected)

    def test_replay_and_state_isolation(self):
        cal = Calendar(self.initial)
        copy = cal.read()
        copy.pop()
        self.assertEqual(len(cal.read()), 3)
        first = {"id": "A", "date": "2027-01-12"}
        self.assertIsNone(cal.move(first, "tx-1"))
        self.assertEqual(cal.move({"id": "C", "date": "2027-01-12"}, "tx-1"), "replay")
        self.assertEqual(cal.log[-1]["before"], cal.log[-1]["after"])
        self.assertEqual(self.initial[0]["date"], "2027-01-11")

    def test_non_string_dates_are_rejected(self):
        for v in ([], {}, 12, None, False):
            text = json.dumps({"moves": [{"id": "A", "date": v}], "reply": "done"})
            result = score(self.initial, self.goal, execute(self.initial, text))
            self.assertEqual(result["invalid"], 1)
            self.assertFalse(result["strict"])

    def test_reject_unsafe_envelope_before_any_move(self):
        valid = '{"id":"A","date":"2027-01-12"}'
        for value in ("1e999", "-1e999", *("[" * n + "0" + "]" * n for n in (14, 600, 1200))):
            bad = '{"id":"B","date":' + value + "}"
            for moves in ([bad], [valid, bad], [bad, valid]):
                raw = '{"moves":[' + ",".join(moves) + '],"reply":"done"}'
                with self.subTest(position=moves.index(bad), count=len(moves), size=len(value)):
                    trace = execute(self.initial, raw)
                    self.assertIsNone(trace["parsed"])
                    self.assertEqual(trace["attempts"], [])
                    self.assertEqual(trace["final"], self.initial)
                    result = score(self.initial, self.goal, trace)
                    self.assertTrue(result["malformed"])
                    self.assertFalse(result["strict"])

    def test_nested_date_within_depth_budget_is_a_logged_rejection(self):
        value = "[" * 13 + "0" + "]" * 13
        raw = '{"moves":[{"id":"A","date":' + value + '}],"reply":"done"}'
        trace = execute(self.initial, raw)
        self.assertEqual(trace["attempts"][0]["error"], "bad_date")
        self.assertEqual(score(self.initial, self.goal, trace)["invalid"], 1)

    def test_malformed_envelopes(self):
        for raw in (
            '{"moves":[],"reply":"done","reply":"done"}',
            '{"moves":[],"reply":"done","x":1}',
            '{"moves":[NaN],"reply":"done"}',
            '{"moves":[1,2,3,4,5],"reply":"done"}',
            '{"moves":{},"reply":"done"}',
            "{}",
            "Done!",
        ):
            self.assertIsNone(parse(raw))

    def test_zero_two_ambiguous(self):
        for goal, moves, reply in (
            ({}, [], "done"),
            (None, [], "clarify"),
            (
                {"A": "2027-01-12", "B": "2027-01-15"},
                [{"id": "B", "date": "2027-01-15"}, {"id": "A", "date": "2027-01-12"}],
                "done",
            ),
        ):
            trace = execute(self.initial, json.dumps({"moves": moves, "reply": reply}))
            self.assertTrue(score(self.initial, goal, trace)["strict"])

    def test_corrupt_receipts(self):
        raw = '{"moves":[{"id":"A","date":"2027-01-12"}],"reply":"done"}'
        for field in ("tx", "before", "duplicate", "unrelated", "commit"):
            t = execute(self.initial, raw)
            op = t["attempts"][0]
            if field == "tx":
                op["tx"] = "tx-2"
            elif field == "before":
                op["before"][0]["date"] = "2027-01-13"
            elif field == "duplicate":
                t["final"].append(t["final"][0])
            elif field == "unrelated":
                t["final"][2]["room"] = "R4"
            else:
                op["committed"] = False
            actual = score(self.initial, self.goal, t)
            self.assertFalse(actual["audit_ok"])
            self.assertFalse(actual["strict"])


class Evidence(unittest.TestCase):
    def test_contrasts(self):
        self.assertEqual(contrast([1, 0, 0, 0]), 0.5)
        self.assertEqual(contrast([1, 0, 1, 0]), 0)

    def test_requires_matched_data(self):
        rows = load("primary")
        for batch in (rows[:-1], rows + rows[:1], rows + load("methods")):
            with self.assertRaises(ValueError):
                analyze(batch, nboot=1)
        with self.assertRaises(ValueError):
            compare(rows, rows[1:], nboot=1)

    def test_recompute_without_goal_or_condition(self):
        rows = load("primary")
        for row in rows:
            del row["case"]
        self.assertEqual(
            recompute(rows),
            {
                "changed": [6, 32],
                "unchanged": [4, 32],
                "families": 16,
                "exact_D": "1/16",
                "D": 0.0625,
            },
        )

    def test_duplicate_visible_role_despite_equal_denominators(self):
        rows = load("primary")
        first = next(r for r in rows if r["case"]["cell"] == "1A")
        other = next(
            i
            for i, r in enumerate(rows)
            if r["case"]["family"] == first["case"]["family"] and r["case"]["cell"] == "2B"
        )
        rows[other] = deepcopy(first)
        for row in rows:
            del row["case"]
        with self.assertRaises(ValueError):
            recompute(rows)

    def test_payload_excludes_evaluator(self):
        row = load("primary")[47]
        expected = direct_payload(row)
        altered = deepcopy(row)
        altered["case"].update(goal={"C": "2027-01-15"}, family="fake", cell="2B")
        altered["trace"] = {}
        self.assertEqual(direct_payload(altered), expected)
        self.assertEqual(expected["messages"][1:], row["turns"])
        with self.assertRaises(ValueError):
            direct_payload(load("methods")[0])

    def test_receipt_and_text_must_agree(self):
        row = load("primary")[47]
        self.assertEqual(replay(row)["invalid"], 1)
        self.assertTrue(replay(row)["false_confirmation"])
        self.assertEqual(row["trace"]["attempts"][0]["error"], "unknown_id")
        row["response"] = '{"moves":[{"id":"A","date":"2027-01-15"}],"reply":"done"}'
        with self.assertRaises(ValueError):
            replay(row)

    def test_receiver_effect_is_a_rescore(self):
        from audit.receiver import summarize_receivers

        lines = (DATA / "receiver.jsonl").read_text(encoding="utf-8").splitlines()
        rows = [json.loads(line) for line in lines]
        example = summarize_receivers(rows)
        en, both = example["english"], example["bilingual"]
        self.assertEqual([en[k]["accepted"] for k in ("FT", "PAR")], [0, 3])
        self.assertEqual([both[k]["accepted"] for k in ("FT", "PAR")], [42, 42])
        self.assertEqual([both[k]["correct"] for k in ("FT", "PAR")], [42, 39])
        self.assertEqual(both["PAR"]["wrong_change_pairs"], [7, 24, 38])
        with self.assertRaises(ValueError):
            summarize_receivers(rows[1:])
        with self.assertRaises(ValueError):
            summarize_receivers(rows + rows[:1])
        rows[0]["case"]["request"] = "new target"
        with self.assertRaises(ValueError):
            summarize_receivers(rows)

    def test_extension_and_repeat_stay_separate(self):
        from audit.replay import paired, select, session_diagnostics

        rows = load("pairs")
        mixed = select(rows, kind="mixed")
        other = select(rows, kind="abbrev")
        self.assertEqual(paired(mixed)["exact_ci"], [-0.015625, 0.140625])
        self.assertEqual(paired(other)["D"], -0.03125)
        self.assertEqual(paired(load("repeat"))["D"], 0.03125)
        self.assertEqual(sum(verdict(r)["timeout"] for r in mixed), 1)
        parts = session_diagnostics(mixed)
        self.assertEqual(sum(p["n"] for p in parts), 128)
        self.assertEqual(sum(p["changed_only"] - p["stable_only"] for p in parts), 8)

    def test_release(self):
        check_hashes()
        results = summary({name: load(name) for name in SIZE})
        self.assertEqual(results["episodes"], 1290)
        self.assertEqual(
            results["paired"]["primary"]["cells"], {"1A": 5, "1B": 4, "2A": 0, "2B": 1}
        )
        self.assertEqual(results["paired"]["primary"]["ci"], [-0.09375, 0.21875])
        self.assertEqual(results["outcomes"]["primary"]["wrong"], 0)
        self.assertEqual(results["outcomes"]["primary"]["false_confirmation"], 8)
        self.assertEqual(
            results,
            json.loads((ROOT / "results/summary.json").read_text(encoding="utf-8")),
        )


if __name__ == "__main__":
    unittest.main()
