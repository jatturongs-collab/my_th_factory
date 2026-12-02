"""HTECH (December year end, group filer) - consolidated + separate columns, positive-printed expenses (memory.md L28)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import extract_fs_lake as X  # noqa: E402

HTECH_LAKE = Path(r"D:\data_lake\TH\HTECH")


class GroupColumns(unittest.TestCase):
    def test_four_values_take_the_group_pair(self):
        cells = ["รายได้จากการขายและบริการ", "", "400867568", "313185037", "171199333", "123057816"]
        self.assertEqual(X.values_of(cells, None, group=True), [400867568.0, 313185037.0])
        self.assertIsNone(X.values_of(cells, None))                  # single-entity rule still calls it ambiguous

    def test_note_and_trailing_zero_dropped(self):
        cells = ["", "", "x", "", "", "7", "199800105", "", "256924575", "", "33241976", "", "91808034", "", "", "", "0"]
        self.assertEqual(X.values_of(cells, 6, group=True), [199800105.0, 256924575.0])

    def test_three_values_stay_ambiguous(self):
        self.assertIsNone(X.values_of(["x", "717031", "0", "0"], None, group=True))


class Labels(unittest.TestCase):
    def test_htech_labels(self):
        self.assertEqual(X.match("IS", "กำไร(ขาดทุน)สุทธิสำหรับงวด"), "np")
        self.assertEqual(X.match("IS", "Profit (loss) for the preriod"), "np")             # company typo
        self.assertEqual(X.match("IS", "Profit (loss) from continuing operations"), "op_profit")
        self.assertEqual(X.match("IS", "กำไร(ขาดทุน)ก่อนภาษีเงินได้"), "pbt")
        self.assertEqual(X.match("IS", "กำไรจากอัตราแลกเปลี่ยน"), "fx_gain")
        self.assertEqual(X.match("IS", "ขาดทุนจากอัตราแลกเปลี่ยน"), "fx_loss")
        self.assertEqual(X.match("IS", "Impairment loss on goodwill"), "impairment")
        self.assertEqual(X.match("IS", "ส่วนที่เป็นของบริษัทใหญ่"), "np_owners")
        self.assertEqual(X.match("CF", "เงินปันผลจ่ายจากบริษัทย่อยให้แก่ส่วนได้เสีย ที่ไม่มีอำนาจควบคุม"), "div_nci")
        self.assertEqual(X.match("CF", "เงินปันผลจ่าย"), "div_paid")
        self.assertEqual(X.match("CF", "เงินสดสุทธิได้มา(ใช้ไป)จากกิจกรรมดำเนินงาน"), "cfo")
        self.assertEqual(X.match("BS", "Total shareholders' equity attributable to owners of the parent"), "equity_owners")
        # FY-2568 / Q3-2568 English editions (owner 1 Dec 2569): 'current' payables, US spelling 'Unrealized'
        self.assertEqual(X.match("BS", "Trade and other current payables"), "payables")
        self.assertEqual(X.match("CF", "Unrealized (gains) loss from exchange rate"), "cf_fx_unreal")


@unittest.skipUnless(HTECH_LAKE.exists(), "HTECH lake not present")
class HtechLake(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ex, cls.files = X.extract("HTECH", HTECH_LAKE)
        cls.out = X.build_json(cls.ex, cls.files)
        cls.f = cls.out["facts"]

    def g(self, k, p):
        return (self.f.get("C|%s|%s" % (k, p)) or {}).get("v")

    def test_group_and_tie(self):
        self.assertTrue(self.out["group"])
        self.assertEqual(self.out["tieout"], [])
        self.assertGreater(self.out["tieout_checked"], 200)

    def test_known_rows_q3_2569(self):              # 2026-09-30_FS_Q3-2569_statements.txt (baht), group columns
        self.assertAlmostEqual(self.g("rev_sales", "2026Q3"), 400.867568, places=5)       # L110
        self.assertAlmostEqual(self.g("tax", "2026Q3"), -8.102003, places=5)              # L125, printed positive
        self.assertAlmostEqual(self.g("fin_cost", "2026Q3"), -1.215174, places=5)         # L123, printed positive
        self.assertAlmostEqual(self.g("np", "2026Q3"), 75.815985, places=5)               # L126
        self.assertAlmostEqual(self.g("np_owners", "2026Q3"), 72.233264, places=5)        # L145
        self.assertAlmostEqual(self.g("np_nci", "2026Q3"), 3.582721, places=5)            # L146
        self.assertAlmostEqual(self.g("equity_owners", "2026Q3"), 1460.473394, places=5)  # L96
        self.assertAlmostEqual(self.g("total_assets", "2026Q3"), 1822.160547, places=5)   # L36
        self.assertAlmostEqual(self.g("fx_gl", "2026Q3"), -1.457124, places=5)            # L113 gain row (negative), L119 loss 0
        self.assertAlmostEqual(self.g("eps", "2026Q3"), 0.2373493757, places=6)           # L153

    def test_goodwill_impairment_fy2568(self):       # FY-2568 L104, out of core in full (owner 1 Dec 2569)
        self.assertAlmostEqual(self.g("impairment", "FY2025"), 59.79624, places=5)
        self.assertTrue([x for x in self.out["flags"] if x.startswith("ONE-OFF C|impairment|FY2025")])
        for p in ("FY2025", "2025Q4"):
            fx = self.g("fx_core_pl", p) or 0.0
            etr = -self.g("tax", p) / self.g("pbt", p) if self.g("pbt", p) > 0 else 0.0
            self.assertAlmostEqual(self.g("core_np", p), self.g("np", p) - fx * (1 - etr) + self.g("impairment", p), places=5)

    def test_group_notes_q3_2569(self):              # 2026-09-30_FS_Q3-2569_notes.txt note 9 / note 27 (Thai)
        self.assertAlmostEqual(self.g("inv_total", "2026Q3"), 375.898091, places=5)      # 'สุทธิ' = BS inventory
        self.assertAlmostEqual(self.g("inv_fg", "2026Q3"), 287.553871, places=5)
        self.assertAlmostEqual(self.g("inv_allow", "2026Q3"), -38.896745, places=5)
        self.assertAlmostEqual(self.g("seg1_rev", "2026Q3"), 218.690644, places=5)       # external revenue, not incl. inter-segment
        self.assertAlmostEqual(self.g("seg3_gp", "2026Q3"), 6.789054, places=5)
        self.assertAlmostEqual(self.g("seg2_rev", "2025Q3"), 130.41554, places=5)        # comparative column
        self.assertFalse([x for x in self.out["flags"] if x.startswith("NOTE")])

    def test_english_notes_fy2568(self):             # FY-2568 notes are English: 'Revenue from external customers' L1393
        self.assertAlmostEqual(self.g("seg1_rev", "FY2025"), 642.356279, places=5)
        self.assertAlmostEqual(self.g("seg1_gp", "FY2025"), 245.311562, places=5)
        for p in ("2025Q1", "2025Q2", "2026Q1", "2026Q2"):
            self.assertIsNotNone(self.g("inv_total", p), p)

    def test_reclassified_fx_latest_filing_wins(self):
        # owner 2 Dec 2569 (L43): 2025 filings split FX out of admin; the latest (Q3-2568 comparative) wins for the whole
        # period: admin 43.886 + fx_loss 13.099 = the original admin 56.985, costs still add up
        self.assertAlmostEqual(self.g("fx_loss", "2024Q3"), 13.098783, places=5)
        self.assertAlmostEqual(self.g("admin", "2024Q3"), 43.886121, places=5)           # Q3-2568 L114 comparative
        self.assertAlmostEqual(self.g("admin", "2024Q3") + self.g("fx_loss", "2024Q3"), 56.984904, places=5)


if __name__ == "__main__":
    unittest.main()
