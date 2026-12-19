"""The two rules are applied to the same outputs, one frame at a time."""

import unittest

from audit.frame_sensitivity import frame_sensitivity


def counts(ft, par):
    return {"FT": {"correct_by_frame": ft}, "PAR": {"correct_by_frame": par}}


class FrameSensitivityTests(unittest.TestCase):
    def test_shared_change_cancels_in_every_draw(self):
        a = counts([0] * 6, [0, 3, 0, 0, 0, 0])
        b = counts([2] * 6, [2, 5, 2, 2, 2, 2])
        result = frame_sensitivity({"english": a, "bilingual": b})
        self.assertEqual(result["english"]["omit_one_frame"][1], 0)
        self.assertEqual(result["english"]["omit_one_frame"][0], 3 / 35)
        change = result["bilingual_minus_english"]
        self.assertEqual(change["empirical_quantiles_025_975"], [0, 0])
        self.assertEqual(change["ordered_resamples"], 46656)

    def test_sign_and_units(self):
        a = counts([0] * 6, [1] * 6)
        b = counts([7] * 6, [6] * 6)
        result = frame_sensitivity({"english": a, "bilingual": b})
        change = result["bilingual_minus_english"]
        self.assertEqual(change["estimate"], -2 / 7)
        self.assertEqual(change["omit_one_frame"], [-2 / 7] * 6)
        self.assertEqual(change["empirical_quantiles_025_975"], [-2 / 7] * 2)

    def test_required_shape(self):
        other = counts([1] * 6, [2] * 6)
        for bad in ([0] * 5, [1.5] * 6, [8] * 6, [False] * 6):
            with self.assertRaises(ValueError):
                frame_sensitivity({"english": other, "bilingual": counts(bad, [1] * 6)})
