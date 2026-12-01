"""Tests for run_profile.py: quality class lite | medium | full."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_profile as RP  # noqa: E402

CFG = {"gpm_pt": 0.03, "escalate_codes": []}


def pack(statuses=("OK",), approved=True, qoq=0.004, yoy=-0.01, integ=()):
    crit = [{"id": "K%d" % i, "status": s, "text": "criterion %d" % i} for i, s in enumerate(statuses, 1)]
    return {"ticker": "TMW", "thesis_kpi": {"approved": approved, "criteria": crit},
            "headline": [{"id": "gpm", "qoq_pt": qoq, "yoy_pt": yoy}],
            "integrity": [{"code": c, "level": "warn"} for c in integ]}


class Recommend(unittest.TestCase):
    def test_annual_is_full(self):
        self.assertEqual(RP.recommend("annual")["profile"], "full")

    def test_no_pack_is_full(self):
        self.assertEqual(RP.recommend("quarterly", None, CFG)["profile"], "full")

    def test_quiet_quarter_is_lite(self):
        self.assertEqual(RP.recommend("quarterly", pack(), CFG)["profile"], "lite")

    def test_manual_criterion_does_not_escalate_but_is_listed(self):
        r = RP.recommend("quarterly", pack(("manual", "OK")), CFG)
        self.assertEqual(r["profile"], "lite")
        self.assertTrue(any("K1" in x and "manual" in x for x in r["reasons"]))

    def test_watch_is_medium(self):
        self.assertEqual(RP.recommend("quarterly", pack(("OK", "Watch")), CFG)["profile"], "medium")

    def test_breached_is_full(self):
        self.assertEqual(RP.recommend("quarterly", pack(("Watch", "Breached")), CFG)["profile"], "full")

    def test_gpm_move_is_medium(self):
        r = RP.recommend("quarterly", pack(yoy=-0.035), CFG)   # TMW Q2/2569: GPM -3.5 pt YoY
        self.assertEqual(r["profile"], "medium")
        self.assertTrue(any("YoY" in x for x in r["reasons"]))

    def test_gpm_threshold_from_config(self):
        self.assertEqual(RP.recommend("quarterly", pack(yoy=-0.035), {"gpm_pt": 0.05})["profile"], "lite")

    def test_draft_or_missing_criteria_is_medium(self):
        self.assertEqual(RP.recommend("quarterly", pack(approved=False), CFG)["profile"], "medium")
        self.assertEqual(RP.recommend("quarterly", pack(statuses=()), CFG)["profile"], "medium")

    def test_escalate_code(self):
        self.assertEqual(RP.recommend("quarterly", pack(integ=("OPPDAY",)), CFG)["profile"], "lite")
        cfg = dict(CFG, escalate_codes=["OPPDAY"])
        self.assertEqual(RP.recommend("quarterly", pack(integ=("OPPDAY",)), cfg)["profile"], "medium")


class Choose(unittest.TestCase):
    def test_auto_takes_recommendation(self):
        c = RP.choose("auto", {"profile": "medium", "reasons": []})
        self.assertEqual(c["profile"], "medium")
        self.assertIsNone(c["warning"])

    def test_owner_may_go_lower_with_warning(self):
        c = RP.choose("lite", {"profile": "full", "reasons": []})
        self.assertEqual(c["profile"], "lite")
        self.assertIn("ต่ำกว่าที่แนะนำ", c["warning"])

    def test_going_higher_has_no_warning(self):
        self.assertIsNone(RP.choose("full", {"profile": "lite", "reasons": []})["warning"])

    def test_bad_profile(self):
        with self.assertRaises(ValueError):
            RP.choose("cheap", {"profile": "lite", "reasons": []})


class Output(unittest.TestCase):
    def test_plan_and_save(self):
        c = RP.choose("auto", RP.recommend("quarterly", pack(("Breached",)), CFG))
        t = RP.plan_text(c)
        self.assertIn("RUN CLASS: FULL", t)
        self.assertIn("omission", t)
        with tempfile.TemporaryDirectory() as d:
            p = RP.save(Path(d) / "x.json", c, {"quarter": "Q2-2569"})
            d2 = json.loads(Path(p).read_text(encoding="utf-8"))
            self.assertEqual(d2["profile"], "full")
            self.assertEqual(len(d2["steps"]), 4)

    def test_every_class_has_the_same_steps(self):
        names = [[s for s, _ in RP.STEPS[k]] for k in RP.ORDER]
        self.assertTrue(all(n == names[0] for n in names))

    def test_config_merge(self):
        cfg = RP.load_cfg({"profiles": {"gpm_pt": 0.05}})
        self.assertEqual(cfg["gpm_pt"], 0.05)
        self.assertEqual(cfg["escalate_codes"], [])


if __name__ == "__main__":
    unittest.main()
