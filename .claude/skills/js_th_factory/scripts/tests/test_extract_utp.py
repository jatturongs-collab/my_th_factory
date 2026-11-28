"""UTP (December year end, kraft paper) - statement / note layouts that differ from TMW (memory.md L28)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import extract_fs_lake as X  # noqa: E402
import fs_notes_factory as N  # noqa: E402
import re  # noqa: E402

UTP_LAKE = Path(r"D:\data_lake\TH\UTP")


class Labels(unittest.TestCase):
    def test_utp_labels(self):
        self.assertEqual(X.match("IS", "(ค่าใช้จ่าย) รายได้ภาษีเงินได้"), "tax")
        self.assertEqual(X.match("IS", "รวมรายได้อื่น"), "other_income")        # not total_rev
        self.assertIsNone(X.match("IS", "รายได้อื่น เงินชดเชยความเสียหายจากไฟไหม้"))   # heading + sub-item
        self.assertEqual(X.match("IS", "รวมรายได้"), "total_rev")
        self.assertEqual(X.match("IS", "ต้นทุนในการจัดจำหน่าย"), "selling")
        self.assertEqual(X.match("IS", "กำไรต่อหุ้นขั้นพื้นฐาน"), "eps")
        self.assertEqual(X.match("CF", "จ่ายซื้อสินทรัพย์ถาวร"), "capex_ppe")
        self.assertNotEqual(X.match("IS", "กำไรก่อนค่าใช้จ่ายภาษีเงินได้"), "tax")

    def test_inventory_rows(self):
        key = lambda s: next((k for k, rx in N.INV_ROWS if re.match(rx, s)), None)
        self.assertEqual(key("วัตถุดิบระหว่างทาง"), "inv_transit")
        self.assertEqual(key("วัตถุดิบ"), "inv_rm")
        self.assertEqual(key("สินค้าคงเหลือ - สุทธิ"), "inv_net")
        self.assertEqual(key("หัก : ค่าเผื่อการลดมูลค่าของสินค้าคงเหลือ"), "inv_allow")


@unittest.skipUnless(UTP_LAKE.exists(), "UTP lake not present")
class UtpLake(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ex, cls.files = X.extract("UTP", UTP_LAKE)
        cls.out = X.build_json(cls.ex, cls.files)
        cls.f = cls.out["facts"]

    def test_tie_and_no_note_tie_flags(self):
        self.assertEqual(self.out["tieout"], [])
        self.assertFalse([x for x in self.out["flags"] if x.startswith(("NOTE TIE", "NO UNIT", "NO STATEMENT", "CONFLICT"))])
        # the two blank-label current-asset subtotals are reported, not hidden
        self.assertEqual(len([x for x in self.out["flags"] if x.startswith("TIE SKIPPED")]), 2)

    def test_known_rows(self):                       # FY-2568 statements (baht)
        self.assertAlmostEqual(self.f["C|rev_sales|FY2025"]["v"], 3724.06931116, places=5)   # L80
        self.assertAlmostEqual(self.f["C|tax|FY2025"]["v"], -128.83707425, places=5)         # L90, not OCI tax L96
        self.assertAlmostEqual(self.f["C|eps|FY2025"]["v"], 0.78704491393846077, places=6)   # L99
        self.assertAlmostEqual(self.f["C|inv_total|FY2025"]["v"], 367.21912916, places=5)    # note net, ties to BS
        self.assertAlmostEqual(self.f["C|inv_transit|FY2025"]["v"], 75.612648, places=5)

    def test_tax_and_capex_every_quarter(self):
        for q in ("2025Q1", "2025Q2", "2025Q3", "2025Q4", "2026Q3"):
            self.assertIn("C|tax|%s" % q, self.f)
            self.assertIn("C|capex_ppe|%s" % q, self.f)
            self.assertIn("C|core_np|%s" % q, self.f)

    def test_operating_profit_parts(self):          # fire loss FY-2565 + unlabelled other-income subtotal (fire compensation)
        g = lambda k, p: (self.f.get("C|%s|%s" % (k, p)) or {}).get("v")
        self.assertAlmostEqual(g("fire_loss", "2022Q4"), -167.547337, places=5)
        self.assertAlmostEqual(g("fire_loss", "FY2023"), 0.0, places=5)                # comparative-only row
        self.assertIsNone(g("other_exp", "FY2022"))                                    # fire is not 'other expenses'
        self.assertAlmostEqual(g("fire_comp", "2023Q3"), 80.5508499, places=5)        # Q3-2566 L91, under 'รายได้อื่น'
        self.assertAlmostEqual(g("fire_comp", "FY2023"), 80.5508499, places=5)
        self.assertAlmostEqual(g("other_income", "FY2023"), 89.1752542, places=5)    # FY-2566 L86 subtotal
        for p in ("2022Q4", "2023Q3", "FY2022", "FY2023", "FY2025", "2026Q3"):
            m = sum(g(k, p) or 0 for k in ("rev_sales", "cogs", "other_income", "other_exp", "fire_loss", "selling", "admin"))
            self.assertAlmostEqual(m, g("op_profit", p), places=2, msg=p)

    def test_core_profit_excludes_fire(self):        # owner 27 Nov 2569: fire loss / compensation out of core
        g = lambda k, p: (self.f.get("C|%s|%s" % (k, p)) or {}).get("v")
        for p in ("FY2022", "FY2023", "2022Q4", "2023Q3"):
            etr = -g("tax", p) / g("pbt", p) if g("pbt", p) > 0 else 0.0
            want = g("np", p) - (g("fx_core_pl", p) + g("fire_core_pl", p)) * (1 - etr)
            self.assertAlmostEqual(g("core_np", p), want, places=5, msg=p)
        self.assertAlmostEqual(g("fire_core_pl", "FY2022"), -167.547337, places=5)
        self.assertIsNone(g("fire_core_pl", "FY2025"))

    def test_single_segment_and_renamed_nature_note(self):
        self.assertIn("_FS_", self.out.get("single_segment", ""))         # 'ดำเนินกิจการในส่วนงานเดียว'
        for y in (2024, 2025):                                             # FY-2567+ note = 'ค่าใช้จ่ายตามธรรมชาติ'
            for k in ("exp_rm", "exp_staff", "exp_da"):
                self.assertIn("C|%s|FY%d" % (k, y), self.f)
        self.assertFalse([x for x in self.out["flags"] if x.startswith("NOTE nature unmapped")])


if __name__ == "__main__":
    unittest.main()
