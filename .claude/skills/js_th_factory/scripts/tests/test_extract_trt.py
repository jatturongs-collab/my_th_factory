"""TRT (December year end, group filer, statements in baht, three revenue lines) - memory.md L28 / L42."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import extract_fs_lake as X  # noqa: E402

TRT_LAKE = Path(r"D:\data_lake\TH\TRT")


class GroupColumns(unittest.TestCase):
    def test_working_column_after_four_figures_dropped(self):
        # 'รวมค่าใช้จ่าย | 1.3 และ 26 | 1870544949 | 2518245828 | 1673583383 | 2334434930 | 677317919'
        cells = ["รวมค่าใช้จ่าย", "1.3 และ 26", "1870544949.32", "2518245828.59", "1673583383.09", "2334434930.46",
                 "677317919.49", "", ""]
        self.assertEqual(X.values_of(cells, 0, group=True), [1870544949.32, 2518245828.59])

    def test_eps_note_as_excel_float_dropped(self):
        cells = ["ส่วนที่เป็นของบริษัทใหญ่", "2.1800000000000002", "0.37216463306543951", "", "0.72520811515737371", "",
                 "0.27147882161424536", "", "0.7457841378039346", "", ""]
        self.assertEqual(X.values_of(cells, 0, group=True), [0.37216463306543951, 0.72520811515737371])

    def test_heading_with_note_only_is_heading(self):
        self.assertEqual(X.values_of(["กำไร (ขาดทุน) ต่อหุ้นขั้นพื้นฐาน", "2.17", "", ""], 0, group=True), [])

    def test_note_then_nil(self):
        cells = ["ขาดทุนจากการวัดมูลค่ายุติธรรมของสินทรัพย์ทางการเงิน", "7", "", "0", "", "0", "", "", ""]
        self.assertEqual(X.values_of(cells, 0, group=True), [0.0, 0.0])
        self.assertEqual(X.values_of(["ขาดทุนจากอัตราแลกเปลี่ยน", "", "", "0", "0", "0", ""], 0, group=True), [0.0, 0.0])

    def test_is_note(self):
        self.assertTrue(X.is_note("2.1800000000000002", 2.18))
        self.assertFalse(X.is_note("0.372", 0.372))
        self.assertFalse(X.is_note("1883725878.24", 1883725878.24))


class Labels(unittest.TestCase):
    def test_revenue_and_cost_lines(self):
        self.assertEqual(X.match("IS", "รายได้จากการให้บริการ"), "rev_service")
        self.assertEqual(X.match("IS", "รายได้ตามสัญญาก่อสร้าง"), "rev_contract")
        self.assertEqual(X.match("IS", "ต้นทุนการให้บริการ"), "cogs_service")
        self.assertEqual(X.match("IS", "ต้นทุนตามสัญญาก่อสร้าง"), "cost_contract")
        self.assertEqual(X.match("IS", "รายได้จากการขาย"), "rev_sales")
        self.assertEqual(X.match("IS", "ต้นทุนขาย"), "cogs")
        self.assertEqual(X.match("IS", "เงินปันผลรับ"), "div_inc_is")

    def test_glued_heading_and_asset_impairment(self):
        # 2022-06-30_FS_Q2-2565 L188 / 2022-12-31_FS_FY-2565 L180: heading glued to the first sub-item
        self.assertEqual(X.match("IS", "ค่าใช้จ่ายอื่น - ขาดทุนจากอัตราแลกเปลี่ยน"), "fx_loss")
        self.assertEqual(X.match("IS", "ค่าใช้จ่ายอื่น - ขาดทุนจากการด้อยค่าของสินทรัพย์"), "impair_asset")
        self.assertEqual(X.match("IS", "-  ขาดทุนจากการด้อยค่าของสินทรัพย์"), "impair_asset")
        self.assertEqual(X.match("IS", "ขาดทุนจากการด้อยค่าค่าความนิยม"), "impairment")     # HTECH goodwill unchanged
        self.assertEqual(X.match("IS", "ค่าใช้จ่ายอื่น"), "other_exp")


@unittest.skipUnless((TRT_LAKE / "filings").is_dir(), "TRT lake not on this machine")
class RealFiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ex, files = X.extract("TRT", TRT_LAKE)
        cls.out = json.loads(json.dumps(X.build_json(ex, files)))
        cls.f = cls.out["facts"]

    def test_tieout_zero_and_group(self):
        self.assertEqual(self.out["tieout"], [])
        self.assertGreaterEqual(self.out["tieout_checked"], 90)
        self.assertTrue(self.out.get("group"))

    def test_fy2568_figures_from_statement_in_baht(self):
        # 2025-12-31_FS_FY-2568_statements.txt L170-177, L199 (baht -> THB million)
        v = lambda k: round(self.f["C|%s|FY2025" % k]["v"], 3)
        self.assertEqual(v("rev_sales"), 1883.726)
        self.assertEqual(v("rev_service"), 165.503)
        self.assertEqual(v("total_rev"), 2072.606)
        self.assertEqual(v("np"), 112.927)
        self.assertEqual(round(self.f["C|eps|FY2025"]["v"], 4), 0.3722)

    def test_geographic_segments_q3_2569(self):
        # 2026-09-30_FS_Q3-2569_notes.txt note 23: ในประเทศ / ต่างประเทศ / รายการตัดบัญชี / รวม (ล้านบาท)
        g = lambda k, p: round(self.f["C|%s|%s" % (k, p)]["v"], 2)
        self.assertEqual([g("seg%d_rev" % n, "2026Q3") for n in (1, 2, 3)], [513.19, 437.63, -96.26])
        self.assertEqual([g("seg%d_gp" % n, "9M2026") for n in (1, 2, 3)], [643.84, 136.70, 5.49])
        self.assertEqual(g("seg1_rev", "2025Q3"), 326.60)                                 # comparative column

    def test_other_income_presentation_bridge(self):
        # 9M-2565 one line 'รายได้อื่น' 10.423 (L302); FY-2565 FX gain 8.476 + อื่นๆ 17.279 (L171-172)
        q = self.f["C|other_income|2022Q4"]
        self.assertAlmostEqual(q["v"], 8.476 + 17.279 - 10.423, places=2)
        self.assertNotIn("C|fx_gain|2022Q4", self.f)
        self.assertTrue(any(x.startswith("OTHER INCOME PRESENTATION 2022Q4") for x in self.out["flags"]))

    def test_asset_impairment_read(self):
        # 2022-09-30_FS_Q3-2565 L314 '-  ขาดทุนจากการด้อยค่าของสินทรัพย์ | 12 | 600000' (9M); FY-2564 comparative 12.56
        self.assertAlmostEqual(self.f["C|impair_asset|9M2022"]["v"], 0.6, places=3)
        self.assertAlmostEqual(self.f["C|impair_asset|FY2020"]["v"], 12.560, places=3)

    def test_inventory_and_nature_bare_unit_row(self):
        # 2025-12-31_FS_FY-2568_notes.txt: unit row '|  | บาท |' (no 'หน่วย'); nature heading 'ค่าใช้จ่ายสำคัญ ๆ', no total
        g = lambda k: round(self.f["C|%s|FY2025" % k]["v"], 2)
        self.assertEqual(g("inv_total"), 1315.04)                       # = BS inventory
        self.assertEqual([g("inv_fg"), g("inv_wip"), g("inv_rm")], [179.96, 445.82, 647.55])
        self.assertEqual([g("exp_rm"), g("exp_staff"), g("exp_da")], [1257.50, 381.74, 68.15])
        self.assertEqual(g("exp_chg_inv"), -135.31)                     # label wrapped over two rows
        self.assertEqual(g("exp_mgmt"), 24.45)                          # 'ค่าตอบแทนกรรมการและผู้บริหาร'

    def test_q4_other_income_derived(self):
        self.assertAlmostEqual(self.f["C|oth_misc|2025Q4"]["v"], 12.962 - 10.003, places=2)


TRT_WORK = Path(r"D:\.AI\my_project\my_th_factory\work\TRT")


@unittest.skipUnless((TRT_WORK / "report" / "TRT_financials.json").is_file(), "TRT work folder not built")
class DigestOperatingRevenue(unittest.TestCase):
    def test_digest_uses_all_operating_lines(self):
        # S2 digest: rev = sales + service + contract, so GP ties to the segment note and EBIT to op_profit (FY2568 202.06)
        import deepdive_factory as DF
        p = DF.build_pack(str(TRT_WORK), "TRT")
        L = p["lines"]["FY2025"]
        self.assertAlmostEqual(L["rev"], 1883.726 + 165.503, places=2)
        self.assertAlmostEqual(L["gp"], 484.81, places=1)
        self.assertAlmostEqual(L["ebit"], 202.061, places=2)
        self.assertTrue(all(c["ok"] for c in p["checks"]), [c for c in p["checks"] if not c["ok"]])


if __name__ == "__main__":
    unittest.main()
