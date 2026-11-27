"""S5 build_facts.py factory mode (owner OK 27 Nov 2569): factory item set, fiscal month ranges (memory.md L17),
CAPEX = cash paid only (L19), factory extractor flags (L18 NOTE TIE, L21 CORE FX); hospital output unchanged."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_facts as B  # noqa: E402

YEARS = [2020, 2021, 2022, 2023, 2024, 2025]
QS = ["2024Q4", "2025Q1", "2025Q2", "2025Q3", "2025Q4", "2026Q1", "2026Q2"]
KEYS = ["rev_sales", "cogs", "seg1_rev", "seg1_gp", "seg2_rev", "seg2_gp", "seg3_rev", "seg3_gp", "selling", "admin",
        "exp_rm", "exp_staff", "exp_tech_fee", "pbt", "tax", "np_owners", "core_np", "cfo", "cf_da", "capex_ppe",
        "capex_intang", "capex_mold", "capex_payable", "inventory", "inv_rm", "inv_wip", "inv_fg", "receivables",
        "payables", "cash", "st_invest", "rev_dom", "rev_exp"]


def factory_fin():
    facts = {}
    for p in ["FY%d" % y for y in YEARS] + QS:
        for k in KEYS:
            facts["C|%s|%s" % (k, p)] = {"v": 100.0, "src": "2026-09-30_FS_Q2-2569_statements.txt:L10"}
    return {"ticker": "TMW", "extractor": "extract_fs_lake.py", "generated": "x", "years": YEARS, "quarters": QS,
            "segments": {"seg1": "ส่วนงานผลิตและจำหน่ายผลิตภัณฑ์พลาสติก", "seg2": "ส่วนงานผลิตและจำหน่ายผลิตภัณฑ์แมกนีเซียม",
                         "seg3": "ส่วนงานผลิตและจำหน่ายแม่พิมพ์"},
            "facts": facts,
            "flags": ["NOTE TIE boi 2022-03-31_FS_FY-2564_notes.txt:L754 total 3036.301 != rev_sales FY2021 3063.30",
                      "CORE FX mixed sources FY2023: quarters sum 16.50 vs FY 1.56", "something else"]}


def hospital_fin():
    facts = {}
    for p in ["FY2024", "2025Q1"]:
        for k, _ in B.ITEMS:
            facts["C|%s|%s" % (k, p)] = {"v": 1.0, "src": "x.txt:L1"}
    return {"ticker": "RJH", "generated": "x", "years": [2024], "quarters": ["2025Q1"], "facts": facts, "flags": []}


class FactoryMode(unittest.TestCase):
    def setUp(self):
        self.text, self.n_rows, self.gaps, self.flags = B.build_text(factory_fin(), "TMW")

    def test_factory_labels_not_hospital(self):
        self.assertNotIn("ค่ารักษาพยาบาล", self.text)
        self.assertIn("| รายได้จากการขาย |", self.text)
        self.assertIn("| รายได้ส่วนงาน: ผลิตภัณฑ์แมกนีเซียม |", self.text)
        self.assertIn("| กำไรขั้นต้นส่วนงาน: แม่พิมพ์ |", self.text)
        self.assertIn("| วัตถุดิบใช้ไป |", self.text)

    def test_month_range_labels(self):
        self.assertIn("| Q2/2569 (ก.ค.–ก.ย.69) |", self.text)
        self.assertIn("| FY2568 (เม.ย.68–มี.ค.69) |", self.text)

    def test_default_window_5y_6q(self):
        self.assertIn("FY2564 (", self.text)
        self.assertNotIn("FY2563 (", self.text)
        self.assertIn("Q1/2568 (", self.text)
        self.assertNotIn("Q4/2567 (", self.text)

    def test_capex_cash_paid_only(self):
        for lab in ("CAPEX: ที่ดิน อาคารและอุปกรณ์", "CAPEX: สินทรัพย์ไม่มีตัวตน", "CAPEX: ค่าแม่พิมพ์รอตัดจ่าย"):
            self.assertIn("| %s |" % lab, self.text)
        self.assertNotIn("เจ้าหนี้จากการซื้อสินทรัพย์", self.text)

    def test_factory_flags_shown(self):
        self.assertIn("NOTE TIE boi", self.text)
        self.assertIn("CORE FX mixed", self.text)
        self.assertNotIn("something else", self.text)
        self.assertEqual(self.flags, 2)

    def test_missing_item_is_a_gap(self):
        self.assertIn("จำนวนหุ้น", self.text.split("## ช่องว่าง")[1])

    def test_kept_notebooklm_block(self):
        text, *_ = B.build_text(factory_fin(), "TMW", kept="## เพิ่มจาก NotebookLM (Tier 3 until checked)\n| 1 | x |")
        self.assertTrue(text.endswith("| 1 | x |"))


class HospitalUnchanged(unittest.TestCase):
    def test_hospital_labels_and_plain_periods(self):
        text, *_ = B.build_text(hospital_fin(), "RJH")
        self.assertIn("| รายได้ค่ารักษาพยาบาล |", text)
        self.assertIn("| Q1/2568 |", text)
        self.assertIn("| FY2567 |", text)


if __name__ == "__main__":
    unittest.main()
