import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import extract_fs_lake as X  # noqa: E402

T = {"TMW": 3}
TMW_LAKE = Path(r"D:\data_lake\TH\TMW")


def cells(s):
    return X.row_cells(s)


class Rows(unittest.TestCase):
    def test_note_column_dropped(self):    # TMW Q2-2569 pl: note '2' left of the values
        self.assertEqual(X.values_of(cells("| รายได้จากสัญญาที่ทำกับลูกค้า | 2 |  | 988994 |  | 1096270 |  |"), 2), [988994, 1096270])

    def test_zero_is_not_a_note(self):     # TMW FY-2566 L433: '| 12 |  | 0 |  | 588429 |'
        self.assertEqual(X.values_of(cells("| ส่วนที่ถึงกำหนดชำระภายในหนึ่งปี |  | 12 |  | 0 |  | 588429 |"), 2), [0, 588429])

    def test_note_list_and_dash(self):
        self.assertEqual(X.values_of(cells("| ลูกหนี้การค้า |  | 6, 8 |  | 568636893 |  | 565929508 |"), 2), [568636893, 565929508])
        self.assertEqual(X.values_of(cells("| เงินปันผลจ่าย |  |  | - |  | (165,585) |"), None), [0.0, -165585])

    def test_stray_zero_between(self):     # TMW FY-2568 total L&E
        self.assertEqual(X.values_of(cells("| รวมหนี้สินและส่วนของผู้ถือหุ้น |  |  | 4896069608 | 0 | 4295864208 |  |"), 2),
                         [4896069608, 4295864208])

    def test_two_small_values_kept(self):
        self.assertEqual(X.values_of(cells("| สินทรัพย์อื่น | 12 |  | 5 |"), 3), [12, 5])
        self.assertEqual(X.values_of(cells("| รายได้ | 2 |  | 988994 |  |  |"), 2), [988994])   # note + current only

    def test_ambiguous(self):
        self.assertIsNone(X.values_of(cells("| x |  | 100 | 200 | 300 |"), None))

    def test_eps_decimals_not_notes(self):
        self.assertEqual(X.values_of(cells("| กำไรสำหรับงวด (บาท) |  | 2.78947368421053 |  | 4.19631578947368 |"), 2),
                         [2.78947368421053, 4.19631578947368])


class Periods(unittest.TestCase):
    def test_ce_key(self):
        self.assertEqual(X.ce_key("Q2-2569"), "2026Q2")
        self.assertEqual(X.ce_key("FY-2568"), "FY2025")
        self.assertEqual(X.ce_key("6M-2569"), "6M2026")

    def test_labels_for_tmw(self):
        ex = X.Extractor("TMW", T)
        self.assertEqual(ex.label_for("BS", 0, date(2026, 9, 30)), ("Q2-2569", "FY-2568"))
        self.assertEqual(ex.label_for("BS", 0, date(2026, 3, 31)), ("FY-2568", "FY-2567"))
        self.assertEqual(ex.label_for("IS", 3, date(2026, 9, 30)), ("Q2-2569", "Q2-2568"))
        self.assertEqual(ex.label_for("IS", 6, date(2026, 9, 30)), ("6M-2569", "6M-2568"))
        self.assertEqual(ex.label_for("IS", 12, date(2026, 3, 31)), ("FY-2568", "FY-2567"))


SAMPLE = """# FINANCIAL_STATEMENTS

## Sheet: old template
| งบแสดงฐานะการเงิน |  |  |
| ณ วันที่ 31 มีนาคม 2557 |  |  |
| (หน่วย: บาท) |  |  |
| รวมสินทรัพย์ | 1 | 2 |

## Sheet: pl
| บริษัท |  |  |  |  |
| :--- | :--- | :--- | :--- | :--- |
| งบกำไรขาดทุนเบ็ดเสร็จ |  |  |  |  |
| สำหรับงวดสามเดือนสิ้นสุดวันที่ 30 กันยายน 2569 |  |  |  |  |
|  |  |  |  | (หน่วย: พันบาท) |
|  |  | หมายเหตุ | 2569 | 2568 |
| รายได้จากสัญญาที่ทำกับลูกค้า | 2 |  | 1000 | 900 |
| ต้นทุนขาย |  |  | 700 | 600 |
| กำไรก่อนค่าใช้จ่ายภาษีเงินได้ |  |  | 120 | 110 |
| ค่าใช้จ่ายภาษีเงินได้ |  | 9 | -20 | -10 |
| กำไรสำหรับงวด |  |  | 100 | 100 |
| งบกำไรขาดทุนเบ็ดเสร็จ |  |  |  |  |
| สำหรับงวดหกเดือนสิ้นสุดวันที่ 30 กันยายน 2569 |  |  |  |  |
|  |  |  |  | (หน่วย: พันบาท) |
| รายได้จากสัญญาที่ทำกับลูกค้า | 2 |  | 2100 | 1800 |
"""


class Synthetic(unittest.TestCase):
    def test_block_dates_units_and_template_skip(self):
        d = Path(tempfile.mkdtemp()) / "TMW"
        (d / "filings").mkdir(parents=True)
        (d / "filings" / "2026-09-30_FS_Q2-2569_statements.txt").write_text(SAMPLE, encoding="utf-8")
        ex, files = X.extract("TMW", d, T)
        f = ex.facts
        self.assertEqual(list(files), ["Q2-2569"])
        self.assertAlmostEqual(f["C|rev_sales|2026Q2"]["v"], 1.0)
        self.assertAlmostEqual(f["C|rev_sales|2025Q2"]["v"], 0.9)
        self.assertAlmostEqual(f["C|rev_sales|6M2026"]["v"], 2.1)
        self.assertAlmostEqual(f["C|tax|2026Q2"]["v"], -0.02)
        self.assertNotIn("C|total_assets|FY2013", f)            # template sheet (31 Mar 2557) ignored
        self.assertTrue(all("2557" not in v["src"] for v in f.values()))
        self.assertEqual(ex.tieout(), [])                       # PBT + tax = NP
        self.assertIn("C|np_owners|2026Q2", f)


@unittest.skipUnless(TMW_LAKE.is_dir(), "TMW lake not on this machine")
class TmwLake(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ex, cls.files = X.extract("TMW", TMW_LAKE)
        cls.out = X.build_json(cls.ex, cls.files)

    def test_all_periods_read_and_tie(self):
        self.assertGreaterEqual(len(self.files), 20)
        self.assertEqual(self.out["tieout"], [])
        self.assertGreaterEqual(self.out["tieout_checked"], 200)
        self.assertFalse([x for x in self.out["flags"] if x.startswith(("AMBIGUOUS", "NO UNIT", "NO STATEMENT", "CONFLICT"))])

    def test_no_calendar_ghost_periods(self):
        self.assertTrue(all(q <= "2026Q2" for q in self.out["quarters"]), self.out["quarters"][-3:])
        self.assertEqual(self.out["years"][-1], 2025)          # FY-2568 is the last full year

    def test_known_rows(self):                                 # values as printed in the statements (thousand / baht)
        f = self.out["facts"]
        self.assertAlmostEqual(f["C|rev_sales|2026Q2"]["v"], 988.994)          # Q2-2569 statements L89
        self.assertAlmostEqual(f["C|np|FY2025"]["v"], 540.444288)               # FY-2568 statements L482
        self.assertAlmostEqual(f["C|total_assets|FY2025"]["v"], 4896.069608)

    def test_quarters_sum_to_year(self):
        f = self.out["facts"]
        for y in (2023, 2024, 2025):
            for k in ("rev_sales", "np", "cfo"):
                s = sum(f["C|%s|%dQ%d" % (k, y, q)]["v"] for q in (1, 2, 3, 4))
                self.assertAlmostEqual(s, f["C|%s|FY%d" % (k, y)]["v"], places=3, msg="%s FY%d" % (k, y))


if __name__ == "__main__":
    unittest.main()


class Core(unittest.TestCase):
    def test_core_removes_unrealised_fx_after_tax(self):
        ex = X.Extractor("TMW", T)
        for k, v in {"np": 80.0, "pbt": 100.0, "tax": -20.0, "cf_fx_unreal": -10.0, "cfo": 50.0}.items():
            ex.facts["C|%s|FY2025" % k] = {"v": v, "src": "t", "rank": 0}
        for k, v in {"np": 80.0, "pbt": 100.0, "tax": -20.0, "cfo": 50.0}.items():      # no FX line -> 0
            ex.facts["C|%s|FY2024" % k] = {"v": v, "src": "t", "rank": 0}
        ex.core_profit()
        self.assertAlmostEqual(ex.facts["C|fx_unreal_pl|FY2025"]["v"], 10.0)          # CF deducts a gain
        self.assertAlmostEqual(ex.facts["C|core_np|FY2025"]["v"], 80.0 - 10.0 * 0.8)
        self.assertAlmostEqual(ex.facts["C|core_np|FY2024"]["v"], 80.0)
