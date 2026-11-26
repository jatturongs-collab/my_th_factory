"""Unit tests for quarterly.py helpers and notes_q.py (no lake, no work folder, no AI_ROOT needed).

    python -X utf8 -m pytest -q tests/      (run from scripts\\)
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import quarterly as Q  # noqa: E402
import notes_q as NQ  # noqa: E402


def facts(d):
    return {"C|%s|%s" % k: {"v": v, "src": s} for k, (v, s) in d.items()}


class Periods(unittest.TestCase):
    def test_keys(self):
        self.assertEqual(Q.qadd("2026Q1", -1), "2025Q4")
        self.assertEqual(Q.qadd("2026Q3", -4), "2025Q3")
        self.assertEqual(Q.ytd_key("2026Q3"), "9M2026")
        self.assertEqual(Q.ytd_key("2025Q4"), "FY2025")
        self.assertEqual(Q.be_label("2026Q3"), "Q3/2569")

    def test_pct_no_sign_flip(self):
        self.assertAlmostEqual(Q.pct(110, 100), 0.10)
        self.assertIsNone(Q.pct(1.01, -1.72))      # VIH ECL Q3/2568 was a reversal
        self.assertIsNone(Q.pct(5, 0))


class YtdRecon(unittest.TestCase):
    def run_(self, d):
        integ = []
        return Q.ytd_recon(facts(d), "2026Q3", integ), integ

    def test_single_quarters_add_up(self):
        d = {("rev_hosp", "2026Q1"): (726.2, "a"), ("rev_hosp", "2026Q2"): (780.84, "b"), ("rev_hosp", "2026Q3"): (1011.1, "c"),
             ("rev_hosp", "9M2026"): (2518.14, "d")}
        out, integ = self.run_(d)
        r = next(x for x in out if x["key"] == "rev_hosp")
        self.assertEqual(r["status"], "OK")
        self.assertEqual(integ, [])

    def test_ytd_bleed_is_stop(self):
        d = {("rev_hosp", "2026Q1"): (700, "a"), ("rev_hosp", "2026Q2"): (800, "b"), ("rev_hosp", "2026Q3"): (2500, "c"),
             ("rev_hosp", "9M2026"): (2500, "d")}
        out, integ = self.run_(d)
        self.assertEqual(next(x for x in out if x["key"] == "rev_hosp")["status"], "BLEED")
        self.assertEqual(integ[0]["level"], "stop")

    def test_diff_is_flagged(self):
        d = {("pbt", "2026Q1"): (70, "a"), ("pbt", "2026Q2"): (108.4, "b"), ("pbt", "2026Q3"): (269.4, "c"), ("pbt", "9M2026"): (455.26, "d")}
        out, integ = self.run_(d)
        self.assertEqual(next(x for x in out if x["key"] == "pbt")["status"], "DIFF")
        self.assertEqual(integ[0]["code"], "YTD_RECON")

    def test_mixed_sign_expense_reconciles_on_abs(self):
        # RJH fin_cost: Q1 +12.21, Q2 -12.56, Q3 -12.35, 9M -37.12
        d = {("fin_cost", "2026Q1"): (12.210352, "a"), ("fin_cost", "2026Q2"): (-12.56, "b"), ("fin_cost", "2026Q3"): (-12.346541, "c"),
             ("fin_cost", "9M2026"): (-37.116893, "d")}
        out, integ = self.run_(d)
        self.assertEqual(next(x for x in out if x["key"] == "fin_cost")["status"], "OK")
        self.assertEqual([f["code"] for f in integ], ["SIGN_MIXED"])

    def test_derived_quarter_is_info(self):
        d = {("cfo", "2026Q1"): (61, "x"), ("cfo", "2026Q2"): (91.73, "derived =6M2026-3M2026"),
             ("cfo", "2026Q3"): (244.0, "derived =9M2026-6M2026"), ("cfo", "9M2026"): (396.73, "y")}
        out, integ = self.run_(d)
        self.assertEqual(next(x for x in out if x["key"] == "cfo")["status"], "OK")
        self.assertEqual([f["code"] for f in integ], ["DERIVED_QUARTER"])

    def test_missing_quarter_is_na(self):
        d = {("tax", "2026Q2"): (5.3, "a"), ("tax", "2026Q3"): (-29.17, "b"), ("tax", "9M2026"): (-10.4, "c")}
        out, integ = self.run_(d)
        self.assertEqual(next(x for x in out if x["key"] == "tax")["status"], "n/a")
        self.assertEqual(integ[0]["code"], "RECON_NA")


class Seasonality(unittest.TestCase):
    def test_median_and_thin_base(self):
        lines = {}
        for y, (q2, q3) in {2024: (100, 110), 2025: (100, 120)}.items():
            lines["%dQ2" % y] = {"rev": q2, "gpm": 0.25, "core_np": 10}
            lines["%dQ3" % y] = {"rev": q3, "gpm": 0.28, "core_np": 13}
        lines["2026Q2"] = {"rev": 100, "gpm": 0.27, "core_np": 10}
        lines["2026Q3"] = {"rev": 130, "gpm": 0.38, "core_np": 20}
        s = Q.seasonality(lines, "2026Q3")
        self.assertEqual(s["n"], 2)
        self.assertAlmostEqual(s["median"]["rev"], 0.15)
        self.assertAlmostEqual(s["now"]["rev"], 0.30)
        self.assertIn("ฐานเปรียบเทียบน้อย", s["note"])

    def test_q1_compares_with_q4(self):
        lines = {"2025Q4": {"rev": 100, "gpm": 0.3, "core_np": 10}, "2026Q1": {"rev": 90, "gpm": 0.28, "core_np": 8},
                 "2024Q4": {"rev": 100, "gpm": 0.3, "core_np": 10}, "2025Q1": {"rev": 95, "gpm": 0.29, "core_np": 9}}
        s = Q.seasonality(lines, "2026Q1")
        self.assertEqual(s["history"][0]["q"], "2025Q1")
        self.assertAlmostEqual(s["history"][0]["rev"], -0.05)


THESIS = """# T — living thesis
Last updated: 17 พ.ย. 2569

## 3. Kill criteria
| # | อะไร | เกณฑ์ | ตอนนี้ | สถานะ |
|---|---|---|---|---|
| K1 | Q3 ครั้งเดียว | SSO ต่อหัว ≤ 1,709 | 2,406 | Watch |
| K2 | AdjRW ถูกตัด | < 12,000 | 12,000 | OK |

## 4. ความคาดหวังรายไตรมาส vs ผล
| Quarter | ความคาดหวัง | ผล | Held? |
|---|---|---|---|
| Q4/2569 | กำไร ≥ 100 | | |
"""


class Thesis(unittest.TestCase):
    def test_parse(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "references").mkdir()
            (Path(d) / "references" / "thesis.md").write_text(THESIS, encoding="utf-8")
            integ = []
            t = Q.thesis_section("T", d, integ)
        self.assertEqual([k["id"] for k in t["kill_criteria"]], ["K1", "K2"])
        self.assertEqual(t["kill_criteria"][0]["status"], "Watch")
        self.assertTrue(t["kill_criteria"][0]["src"].endswith(":L7"))
        self.assertEqual(t["expectations"][0]["quarter"], "Q4/2569")
        self.assertEqual(integ, [])

    def test_missing(self):
        with tempfile.TemporaryDirectory() as d:
            integ = []
            self.assertIsNone(Q.thesis_section("T", d, integ))
        self.assertEqual(integ[0]["code"], "THESIS_MISSING")


NOTES = """ลูกหนี้การค้าและลูกหนี้หมุนเวียนอื่น

| (หน่วย: บาท) |  |  |  |  |
| ลูกหนี้การค้า-กิจการอื่น | 507,621,255.79 | 260,840,828.22 | 1 | 1 |

ยอดคงเหลือของลูกหนี้การค้า แยกตามอายุหนี้ที่ค้างชำระได้ดังนี้

|  | (หน่วย: บาท) |  |  |  |
| ลูกหนี้การค้าที่อยู่ในกำหนดชำระ | 182,346,598.46 | 103,624,687.02 | 1 | 1 |
| -  ไม่เกิน  3 เดือน | 214,376,035.93 | 82,932,839.41 | 1 | 1 |
| -  มากกว่า 3 เดือน ถึง 6 เดือน | 50,905,189.89 | 21,587,843.77 | 1 | 1 |
| -  มากกว่า 12 เดือน ถึง 24 เดือน | 59,993,431.51 | 52,695,457.97 | 1 | 1 |
| รวม | 507,621,255.79 | 260,840,828.22 | 1 | 1 |
| หัก ค่าเผื่อผลขาดทุนด้านเครดิตที่คาดว่าจะเกิดขึ้น | (46,288,432.69) | (33,371,335.53) | 1 | 1 |
| สุทธิ | 461,332,823.10 | 227,469,492.69 | 1 | 1 |

รายได้ค่าบริการทางการแพทย์ค้างรับ

|  | (หน่วย: บาท) |  |  |  |
| รายได้ค่าบริการทางการแพทย์สำหรับ ผู้ป่วยด้วยโรคที่มีค่าใช้จ่ายสูงค้างรับ | 188,369,371.71 | 145,742,178.67 | 1 | 1 |
| รวมรายได้ประกันสังคมค้างรับ | 282,769,495.66 | 256,466,815.46 | 1 | 1 |
| รายได้ค่าบริการทางการแพทย์ค้างรับ  - สุทธิ | 289,827,430.28 | 260,577,838.64 | 1 | 1 |

ภาระผูกพัน
ณ วันที่ 30 กันยายน 2569 กลุ่มบริษัทมีภาระผูกพันสัญญาเช่าระยะสั้นและสัญญาบริการ จำนวนเงิน 797,253.50 บาทในงบการเงินรวม
ณ วันที่ 30 กันยายน 2569 กลุ่มบริษัทมีสัญญาก่อสร้างสินทรัพย์ ภาระผูกพันที่ต้องจ่ายในอนาคต จำนวนเงิน 25.41 ล้านบาทในงบการเงินรวม และจำนวนเงิน 10.14 ล้านบาทในงบการเงินเฉพาะกิจการ (31 ธันวาคม 2568 : จำนวนเงิน 30.68 ล้านบาทในงบการเงินรวมและงบการเงินเฉพาะกิจการ)
ณ วันที่ 30 กันยายน 2569 และวันที่ 31 ธันวาคม 2568 บริษัทฯ มีโปรแกรมที่อยู่ระหว่างพัฒนา ภาระผูกพันที่ต้องจ่ายในอนาคต จำนวนเงิน 0.16 ล้านบาท ในงบการเงินรวมและงบการเงินเฉพาะกิจการ
"""


class NotesQ(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        p = Path(cls.tmp.name) / "notes.txt"
        p.write_text(NOTES, encoding="utf-8")
        cls.r = NQ.read(p, "notes.txt")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_aging(self):
        r = self.r["receivables"]
        self.assertTrue(r["check"]["ok"])
        self.assertAlmostEqual(r["over3"]["cur"], 50.90518989 + 59.99343151, places=4)
        self.assertAlmostEqual(r["allowance"]["cur"], 46.28843269, places=4)
        self.assertEqual([b["kind"] for b in r["buckets"]], ["not_due", "lt3", "over3", "over3"])

    def test_accrued(self):
        a = self.r["accrued"]
        self.assertAlmostEqual(a["high_cost"]["cur"], 188.36937171, places=4)
        self.assertAlmostEqual(a["sso_total"]["cur"], 282.76949566, places=4)

    def test_commitments_prose(self):
        c = self.r["commitments"]
        self.assertEqual(c["method"], "prose")
        self.assertAlmostEqual(c["cons"], 25.57)
        self.assertAlmostEqual(c["cons_prior"], 30.84)
        self.assertEqual(len(c["items"]), 2)       # short-term lease / service contracts left out


if __name__ == "__main__":
    unittest.main()
