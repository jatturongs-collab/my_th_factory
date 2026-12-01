"""Tests for the narrative number tolerance (render_quarterly.tolerance / _numbers_ok, owner 30 Nov 2569).
Default = exact (hospital path unchanged); factory passes amounts within amt_rel and percentages within pct_pt."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import render_quarterly as R  # noqa: E402

TOL = {"amt_rel": 0.01, "pct_pt": 0.1}


def pool(*vals):
    out = set()
    for x in vals:
        for d in (0, 1, 2):
            out.add((d, round(abs(x), d)))
    return out


AMT = pool(1236.4, 988.99, 220.01)
PCT = pool(22.25, 25.77)


class Exact(unittest.TestCase):
    def test_default_is_exact(self):
        self.assertEqual(R._numbers_ok("รายได้ 1,234 ลบ.", AMT, PCT), ["1,234"])
        self.assertEqual(R._numbers_ok("GPM 22.3%", AMT, PCT), ["22.3%"])

    def test_exact_still_passes(self):
        self.assertEqual(R._numbers_ok("รายได้ 1,236.40 ลบ. GPM 22.25%", AMT, PCT, TOL), [])


class Tolerance(unittest.TestCase):
    def test_amount_within_1pct_passes_and_is_listed(self):
        near = []
        self.assertEqual(R._numbers_ok("รายได้ 1,234 ลบ.", AMT, PCT, TOL, near), [])
        self.assertEqual(near, ["1,234 ≈ 1,236.40"])

    def test_amount_beyond_1pct_fails(self):
        self.assertEqual(R._numbers_ok("รายได้ 1,250 ลบ.", AMT, PCT, TOL), ["1,250"])   # +1.1%

    def test_pct_within_point_band(self):
        self.assertEqual(R._numbers_ok("GPM 22.3%", AMT, PCT, TOL), [])               # 0.05 pt off
        self.assertEqual(R._numbers_ok("GPM 22.5%", AMT, PCT, TOL), ["22.5%"])        # 0.25 pt off

    def test_pct_uses_points_not_relative(self):
        # 1% relative of 25.77 would be 0.26 pt; the point band (0.1) must still catch 26.0%
        self.assertEqual(R._numbers_ok("GPM 26.0%", AMT, PCT, TOL), ["26.0%"])

    def test_pct_is_not_matched_against_amounts(self):
        self.assertEqual(R._numbers_ok("โต 220%", AMT, PCT, TOL), ["220%"])


class Config(unittest.TestCase):
    def test_tolerance_from_config(self):
        self.assertIsNone(R.tolerance({}))
        self.assertIsNone(R.tolerance({"number_tolerance": {"amt_rel": 0.01, "enabled": False}}))
        self.assertEqual(R.tolerance({"number_tolerance": {"amt_rel": 0.01, "pct_pt": 0.1, "note": "x"}}), TOL)

    def test_skill_config_tolerance_is_off_until_owner_decides(self):
        import json
        js = json.loads((Path(__file__).resolve().parents[2] / "js_config.json").read_text(encoding="utf-8"))
        self.assertIsNone(R.tolerance(js))


class Hint(unittest.TestCase):
    def test_nearest_amount(self):
        self.assertEqual(R.nearest_hint("1,234", AMT, PCT), " (nearest in pack: 1,236.40, -0.2%)")

    def test_nearest_pct(self):
        self.assertEqual(R.nearest_hint("22.5%", AMT, PCT), " (nearest in pack: 22.25%, +0.25 pt)")

    def test_factory_check_message_has_hint(self):
        import render_deepdive_factory as RF
        self.assertTrue(RF.bad_numbers("รายได้ 1,234 ลบ.", AMT, PCT))           # still a failure
        self.assertIn("hint", __import__("inspect").signature(RF.check).parameters)


class Wiring(unittest.TestCase):
    def test_factory_deepdive_check_accepts_tolerance(self):
        import inspect
        import render_deepdive_factory as RF
        self.assertIn("tol", inspect.signature(RF.check).parameters)
        self.assertIn("tol", inspect.signature(RF.bad_numbers).parameters)

    def test_quarterly_check_accepts_tolerance(self):
        import inspect
        import quarterly_factory as QF
        self.assertIn("tol", inspect.signature(R.check).parameters)
        self.assertIn("tol", inspect.signature(QF.check_extra).parameters)


if __name__ == "__main__":
    unittest.main()
