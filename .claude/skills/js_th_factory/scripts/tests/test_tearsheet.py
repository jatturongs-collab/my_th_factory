import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import tearsheet as TS  # noqa: E402

FIN = TS.WORK / "TMW" / "report" / "TMW_financials.json"


class Basics(unittest.TestCase):
    def test_refuses_hospital_extractor(self):
        with self.assertRaises(TS.Stop):
            TS.build("XXX", "Q2-2569", fin={"extractor": "extract_financials.py", "facts": {}, "quarters": ["2026Q2"]}, assumptions={})

    def test_quarters_back_crosses_year(self):
        self.assertEqual(TS.quarters_back(2026, 2, 4), ["2025Q3", "2025Q4", "2026Q1", "2026Q2"])

    def test_placer_no_overlap(self):
        p = TS.Placer((0, 0, 100, 100))
        a = p.try_place(50, [50], 20, 8)
        b = p.try_place(50, [50, 70], 20, 8)
        self.assertEqual((a, b), (50, 70))


class EbitAndShare(unittest.TestCase):
    def setUp(self):
        f = {"pbt": 100.0, "fin_cost": -5.0, "rev_sales": 1000.0, "cogs": 800.0, "selling": 30.0, "admin": 50.0,
             "seg1_gp": 150.0, "seg2_gp": 50.0, "seg3_gp": 0.0}
        self.D = TS.Data({"facts": {"C|%s|2026Q2" % k: {"v": v, "src": "t"} for k, v in f.items()}}, "TMW")

    def test_ebit_adds_back_interest(self):
        self.assertAlmostEqual(self.D.line("ebit", "2026Q2")[0], 105.0)
        self.assertAlmostEqual(self.D.line("ebit_m", "2026Q2")[0], 0.105)
        self.assertAlmostEqual(self.D.line("core_op", "2026Q2")[0], 120.0)   # 200 GP - 80 SG&A

    def test_gp_share_sums_to_one(self):
        sh = TS.gp_share(self.D, ["seg1", "seg2", "seg3"], ["2026Q2", "2026Q1"])
        self.assertEqual([sh[k][0] for k in ("seg1", "seg2", "seg3")], [0.75, 0.25, 0.0])
        self.assertIsNone(sh["seg1"][1])                                     # missing period -> N/A, not 0

    def test_rolling_avg_needs_four(self):
        self.assertEqual(TS.rolling_avg([4, 4, 4, None, 4, 4, 4, 8]), [None, None, None, None, None, None, None, 5.0])


@unittest.skipUnless(FIN.is_file(), "TMW financials.json not present")
class TMW(unittest.TestCase):
    def test_render_q2_2569(self):
        page, gaps, meta = TS.build("TMW", "Q2-2569")
        fin = json.loads(FIN.read_text(encoding="utf-8"))
        self.assertIn("Q2/2569 (ก.ค.–ก.ย.69)", page)                     # month range (L17)
        self.assertIn("{:,.1f}".format(fin["facts"]["C|rev_sales|2026Q2"]["v"]), page)
        self.assertEqual(meta["fy_prev"], "FY2025")                       # fiscal, not calendar
        self.assertIn("Backlog (Oppday, Tier 2)", gaps)
        self.assertNotIn("มูลค่าเหมาะสม", page.replace("ไม่มีมูลค่าเหมาะสม", ""))

    def test_single_segment_note_not_charts(self):     # owner 28 Nov 2569: UTP has one segment
        f = TS.WORK / "UTP" / "report" / "UTP_financials.json"
        if not f.exists():
            self.skipTest("no UTP financials")
        ts = TS.for_stock(str(TS.WORK / "UTP"), "UTP", "Q4-2568")
        pt = ts["parts"]
        self.assertEqual(pt["seg_gp"], "")
        self.assertIn("ส่วนงานเดียว", pt["seg_rev"])
        self.assertNotIn("<svg", pt["seg_rev"])
        self.assertIn("ส่วนงานเดียว", pt["seg_md"])
        self.assertNotIn("REVENUE BY SEGMENT (ล้านบาท)", ts["page"])

    def test_tmw_keeps_segment_charts(self):
        pt = TS.for_stock(str(TS.WORK / "TMW"), "TMW", "Q2-2569")["parts"]
        self.assertIn("<svg", pt["seg_rev"])
        self.assertNotIn("seg_md", pt)

    def test_q4_dividend_window_ends_at_that_year(self):
        """annual report tearsheet (Q4): EPS/DPS run to the closed year and the DPS sits on the newest FY, not a year early"""
        asm = {"market": {"dps_last_fy": 4.07, "dps_note": "FY2568"}}
        _, _, q4 = TS.build("TMW", "Q4-2568", assumptions=asm)
        div = q4["parts"]["div"]
        self.assertIn("FY2568", div)
        self.assertNotIn("FY2563", div)                                    # five years: FY2564..FY2568
        _, _, q2 = TS.build("TMW", "Q2-2569", assumptions=asm)
        self.assertIn("FY2568", q2["parts"]["div"])                        # mid-year: the same newest FY
        for meta in (q4, q2):
            i = meta["parts"]["div"].index("4.07")
            self.assertGreater(i, meta["parts"]["div"].index("FY2567"))     # DPS drawn after the FY2567 tick, on FY2568



class SegmentGpm(unittest.TestCase):
    """margin table row per segment (owner 3 Dec 2569, TRT domestic vs export)"""
    def test_segment_gpm(self):
        D = TS.Data({"facts": {"C|seg2_gp|2026Q3": {"v": 108.73, "src": "n"}, "C|seg2_rev|2026Q3": {"v": 437.63, "src": "n"}}}, "TRT")
        self.assertAlmostEqual(D.line("seggpm:seg2", "2026Q3")[0], 0.24845, places=4)
        self.assertIsNone(D.line("seggpm:seg1", "2026Q3")[0])
        self.assertEqual(D.gaps, {})

if __name__ == "__main__":
    unittest.main()
