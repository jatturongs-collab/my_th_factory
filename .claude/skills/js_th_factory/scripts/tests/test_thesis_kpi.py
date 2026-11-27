import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import thesis_kpi as TK  # noqa: E402

FIN = TK.WORK / "TMW" / "report" / "TMW_financials.json"
CRIT = TK.criteria_path("TMW")


def fin(rows):
    """rows {(fact, '2026Q2'): value}"""
    return {"facts": {"C|%s|%s" % k: {"v": v, "src": "f.txt:L%d" % i} for i, (k, v) in enumerate(rows.items(), 1)}}


def crit(**c):
    c.setdefault("id", "K9")
    c.setdefault("kind", "metric")
    return c


YOY2 = dict(metric={"type": "yoy", "facts": ["inv_wip", "inv_fg"]}, op=">", threshold=0.30, consecutive=2)


class Rules(unittest.TestCase):
    def ev(self, f, c, q="Q2-2569"):
        return TK.evaluate_one("TMW", TK.Facts(f), c, q)

    def test_two_quarters_both_tripped_is_breached_with_src_per_quarter(self):
        f = fin({("inv_wip", "2026Q1"): 140, ("inv_fg", "2026Q1"): 0, ("inv_wip", "2025Q1"): 100, ("inv_fg", "2025Q1"): 0,
                 ("inv_wip", "2026Q2"): 150, ("inv_fg", "2026Q2"): 0, ("inv_wip", "2025Q2"): 100, ("inv_fg", "2025Q2"): 0})
        r = self.ev(f, crit(**YOY2))
        self.assertEqual(r["status"], "Breached")
        self.assertEqual([x["q"] for x in r["rows"]], ["Q1-2569", "Q2-2569"])      # every quarter of the rule, oldest first
        self.assertTrue(all(len(x["src"]) == 4 for x in r["rows"]))                # 2 facts x (cur + base)
        self.assertIn("Q1/2569 (เม.ย.–มิ.ย.69)", r["now"])                       # month range (L17)

    def test_only_latest_tripped_is_watch(self):
        f = fin({("inv_wip", "2026Q1"): 110, ("inv_fg", "2026Q1"): 0, ("inv_wip", "2025Q1"): 100, ("inv_fg", "2025Q1"): 0,
                 ("inv_wip", "2026Q2"): 150, ("inv_fg", "2026Q2"): 0, ("inv_wip", "2025Q2"): 100, ("inv_fg", "2025Q2"): 0})
        self.assertEqual(self.ev(f, crit(**YOY2))["status"], "Watch")

    def test_missing_earlier_quarter_is_na_not_a_guess(self):
        f = fin({("inv_wip", "2026Q2"): 150, ("inv_fg", "2026Q2"): 0, ("inv_wip", "2025Q2"): 100, ("inv_fg", "2025Q2"): 0})
        r = self.ev(f, crit(**YOY2))
        self.assertEqual(r["status"], "n/a")
        self.assertIn("inv_wip Q1-2569", r["why"])

    def test_latest_not_tripped_is_ok_and_missing_latest_is_na(self):
        f = fin({("inv_wip", "2026Q2"): 100, ("inv_fg", "2026Q2"): 0, ("inv_wip", "2025Q2"): 100, ("inv_fg", "2025Q2"): 0})
        self.assertEqual(self.ev(f, crit(**YOY2))["status"], "OK")
        self.assertEqual(self.ev(fin({}), crit(**YOY2))["status"], "n/a")

    def test_and_condition_must_hold(self):
        rows = {("inv_wip", "2026Q2"): 150, ("inv_wip", "2025Q2"): 100, ("seg2_rev", "2026Q2"): 120, ("seg2_rev", "2025Q2"): 100}
        c = crit(metric={"type": "yoy", "facts": ["inv_wip"]}, op=">", threshold=0.3, consecutive=1,
                 **{"and": [{"metric": {"type": "yoy", "facts": ["seg2_rev"]}, "op": "<=", "threshold": 0}]})
        self.assertEqual(self.ev(fin(rows), c)["status"], "OK")                     # revenue grew -> not tripped
        rows[("seg2_rev", "2026Q2")] = 90
        self.assertEqual(self.ev(fin(rows), c)["status"], "Breached")

    def test_ttm_needs_eight_quarters(self):
        rows = {("seg2_rev", k): 100.0 for k in ("2025Q3", "2025Q4", "2026Q1", "2026Q2", "2024Q3", "2024Q4", "2025Q1", "2025Q2")}
        c = crit(metric={"type": "ttm_yoy", "facts": ["seg2_rev"]}, op="<", threshold=-0.15, consecutive=1)
        r = self.ev(fin(rows), c)
        self.assertAlmostEqual(r["rows"][0]["value"], 0.0)
        self.assertEqual(len(r["src"]), 8)
        del rows[("seg2_rev", "2024Q4")]
        self.assertEqual(self.ev(fin(rows), c)["status"], "n/a")

    def test_level_absent_zero_only_when_marked(self):
        c = crit(metric={"type": "level", "terms": [{"fact": "cash", "sign": 1}, {"fact": "lt_debt", "sign": -1, "absent": "zero"}]},
                 op="<", threshold=500, consecutive=1)
        r = self.ev(fin({("cash", "2026Q2"): 400}), c)
        self.assertEqual(r["status"], "Breached")
        self.assertIn("absent=zero", r["rows"][0]["notes"][0])
        self.assertEqual(self.ev(fin({("lt_debt", "2026Q2"): 1}), c)["status"], "n/a")   # cash itself never assumed

    def test_manual(self):
        self.assertEqual(self.ev(fin({}), {"id": "K1", "kind": "manual", "check": "x"})["status"], "manual")


class NarrativeCheck(unittest.TestCase):
    KPI = {"criteria": [{"id": "K5", "status": "Breached", "why": "w", "now": "n"}, {"id": "K3", "status": "OK", "why": "", "now": ""},
                        {"id": "K1", "status": "manual", "now": ""}]}

    def test_weaker_judgement_is_a_problem(self):
        P = TK.contradictions(self.KPI, [{"id": "K5", "status": "OK"}, {"id": "K3", "status": "Watch"}, {"id": "K1", "status": "OK"}])
        self.assertEqual(len(P), 1)
        self.assertIn("K5", P[0])

    def test_na_while_script_has_number(self):
        self.assertTrue(TK.contradictions(self.KPI, [{"id": "K3", "status": "n/a"}]))
        self.assertFalse(TK.contradictions(self.KPI, [{"id": "K5", "status": "Breached"}]))


@unittest.skipUnless(FIN.is_file() and CRIT.is_file(), "TMW data not here")
class Tmw(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kpi = TK.evaluate("TMW", json.loads(FIN.read_text(encoding="utf-8")), "Q2-2569")
        cls.by = {c["id"]: c for c in cls.kpi["criteria"]}

    def test_k5_two_quarters_in_a_row(self):
        k5 = self.by["K5"]
        self.assertEqual(k5["status"], "Breached")
        v = [round(r["value"] * 100, 1) for r in k5["rows"]]
        self.assertEqual(v, [37.9, 55.8])                                           # thesis.md K5, notes Q1/Q2-2569 L124-125
        self.assertEqual([round(r["and"][0]["value"] * 100, 1) for r in k5["rows"]], [-5.7, -17.3])
        self.assertTrue(any("2026-06-30_FS_Q1-2569_notes.txt:L125" in s for s in k5["src"]))

    def test_other_criteria(self):
        self.assertEqual(self.by["K1"]["status"], "manual")
        self.assertEqual(self.by["K2"]["status"], "OK")
        self.assertAlmostEqual(self.by["K2"]["rows"][-1]["value"], 2514.7 / 2467.6 - 1, places=3)
        self.assertEqual(self.by["K3"]["status"], "OK")
        self.assertAlmostEqual(self.by["K4"]["rows"][0]["value"], 1129.98, places=1)
        self.assertTrue(self.kpi["approved"])                                       # owner approved 27 Nov 2569


if __name__ == "__main__":
    unittest.main()
