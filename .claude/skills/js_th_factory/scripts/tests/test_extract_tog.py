"""TOG (December year end, group filer, English statements Q3-2566..Q2-2569, fire OP1 Q2-2569) - memory.md L28 / L41."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import extract_fs_lake as X  # noqa: E402

TOG_LAKE = Path(r"D:\data_lake\TH\TOG")


class GroupColumns(unittest.TestCase):
    def test_glued_stray_zero_dropped(self):
        # 'รวมสินทรัพย์หมุนเวียน | | | | 2496963 | 0 | 2476017 | | 1692550 | | 1645477'
        cells = ["รวมสินทรัพย์หมุนเวียน", "", "", "", "2496963", "0", "2476017", "", "1692550", "", "1645477"]
        self.assertEqual(X.values_of(cells, None, group=True), [2496963.0, 2476017.0])

    def test_glued_working_column_dropped(self):
        # FY-2568 English: a working figure right after the separate prior value
        cells = ["Short-term loans from banks", "17", "", "920000000", "", "945000000", "", "610000000", "", "630000000", "573750000", ""]
        self.assertEqual(X.values_of(cells, 1, group=True), [920000000.0, 945000000.0])

    def test_four_small_values_are_figures_not_notes(self):
        cells = ["Finance income", "", "64", "", "114", "", "899", "", "126", "", ""]
        self.assertEqual(X.values_of(cells, 1, group=True), [64.0, 114.0])


class Labels(unittest.TestCase):
    def test_loans_to_related_parties_are_not_debt(self):
        self.assertIsNone(X.match("BS", "Short-term loans to related party"))
        self.assertIsNone(X.match("BS", "Current portion of long-term loans to related parties"))
        self.assertIsNone(X.match("BS", "Long-term loans to related parties - net of current portion"))
        self.assertEqual(X.match("BS", "Short-term loans from banks"), "st_debt")
        self.assertEqual(X.match("BS", "Current portion of long-term loans from banks"), "lt_debt_cur")
        self.assertEqual(X.match("BS", "เงินกู้ยืมระยะยาวจากธนาคาร - สุทธิจากส่วนที่ถึงกำหนดชำระภายในหนึ่งปี"), "lt_debt")

    def test_fire_fx_tax_cash_flow_labels(self):
        self.assertEqual(X.match("IS", "Loss on write-off of damaged assets"), "fire_loss")
        self.assertEqual(X.match("IS", "ขาดทุนจากการตัดจำหน่ายสินทรัพย์ที่เสียหาย"), "fire_loss")
        self.assertEqual(X.match("IS", "Insurance compensation income"), "fire_comp")
        self.assertEqual(X.match("IS", "รายได้ค่าสินไหมทดแทนจากประกันภัย"), "fire_comp")
        self.assertEqual(X.match("IS", "Gain on exchange"), "fx_gain")
        self.assertEqual(X.match("IS", "Loss on exchange"), "fx_loss")
        self.assertEqual(X.match("IS", "Income tax revenue (expense)"), "tax")
        self.assertEqual(X.match("IS", "Profit (loss) from operating activities"), "op_profit")
        self.assertEqual(X.match("CF", "Net cash from (used in) operating activities"), "cfo")
        self.assertEqual(X.match("CF", "Cash flows from (used in) investing activities"), "cfi")
        self.assertEqual(X.match("CF", "Cash flows used in financing activities"), "cff")
        self.assertIsNone(X.match("CF", "Cash flows from investing activities"))          # heading, not the total
        self.assertEqual(X.match("CF", "Cash paid for purchase of property, plant and equipment"), "capex_ppe")
        self.assertEqual(X.match("CF", "Cash paid for purchase of intangible assets"), "capex_intang")


@unittest.skipUnless(TOG_LAKE.is_dir(), "TOG lake not present")
class LakeRun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ex, files = X.extract("TOG", TOG_LAKE)
        cls.out = X.build_json(ex, files)
        cls.f = cls.out["facts"]

    def v(self, key):
        return round(self.f["C|%s" % key]["v"], 3)

    def test_tieout_zero(self):
        self.assertEqual(self.out["tieout"], [])
        self.assertGreater(self.out["tieout_checked"], 200)

    def test_q3_2569_figures(self):          # 2026-09-30_FS_Q3-2569_statements.txt (พันบาท)
        self.assertEqual(self.v("rev_sales|2026Q3"), 879.332)
        self.assertEqual(self.v("np|2026Q3"), 167.877)
        self.assertEqual(self.v("cash|2026Q3"), 183.756)
        self.assertEqual(self.v("inventory|2026Q3"), 1730.768)

    def test_fire_out_of_core(self):         # Q2-2569: write-off 299.344, insurance 150.000 (note 20)
        self.assertEqual(self.v("fire_core_pl|2026Q2"), -149.344)
        self.assertEqual(self.v("fire_core_pl|2026Q3"), 71.344)

    def test_segments_local_plus_export(self):   # 2026-09-30_FS_Q3-2569_notes.txt L453-456 (พันบาท)
        self.assertEqual(self.v("seg1_rev|2026Q3"), 777.549)          # 28,568 + 748,981
        self.assertEqual(self.v("seg1_gp|2026Q3"), 176.583)
        self.assertEqual(self.v("seg4_gp|2026Q3"), 1.542)             # eliminations column kept as printed
        total = sum(self.v("seg%d_rev|2026Q3" % n) for n in (1, 2, 3, 4))
        self.assertAlmostEqual(total, self.v("rev_sales|2026Q3"), places=3)

    def test_segments_gp_without_elimination_column(self):   # Q3-2568 prints GP for segments + consolidated only
        gp = sum(self.v("seg%d_gp|2025Q3" % n) for n in (1, 2, 3, 4))
        self.assertAlmostEqual(gp, 161.273, places=3)

    def test_fy2568_debt(self):              # FY-2568 English statements L141 / L143
        self.assertEqual(self.v("st_debt|FY2025"), 920.0)
        self.assertEqual(self.v("lt_debt_cur|FY2025"), 128.630)


if __name__ == "__main__":
    unittest.main()
