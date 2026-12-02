"""one_report_factory.py: geo table, parent vs group industry tables, capacity summed from product rows, newest report wins."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import one_report_factory as O  # noqa: E402

GEO = """โครงสร้างรายได้จากในประเทศและจากต่างประเทศ
2566
2567
2568
รายได้รวม (พันบาท)
1,000.00
2,000.00
3,000.00
รายได้จากในประเทศ (พันบาท)
600.00
1,000.00
1,000.00
รายได้จากต่างประเทศ (พันบาท)
400.00
1,000.00
2,000.00
ประเทศสหรัฐอเมริกา (พันบาท)
400.00
1,000.00
2,000.00
รายได้อื่น ตามที่ระบุในงบการเงิน"""

IND = """บริษัท แฮลเซี่ยน เทคโนโลยี่ จำกัด (มหาชน) หรือ บริษัทใหญ่ มีสัดส่วนการขายไปยังกลุ่มลูกค้าในอุตสาหกรรมต่างๆ ดังนี้
กลุ่มอุตสาหกรรม
ปี 2566
ปี 2567
ปี 2568
อุตสาหกรรม HDD & Digital Storage
44%
48%
49%
ทั้งกลุ่มบริษัทมีสัดส่วนการขายไปยังกลุ่มลูกค้าในอุตสาหกรรมต่างๆ ดังนี้
กลุ่มอุตสาหกรรม
ปี 2566
ปี 2567
ปี 2568
อุตสาหกรรม HDD & Digital Storage
20%
24%
26%"""

CAP = """บริษัท แฮลเซี่ยน เทคโนโลยี่ จ ำกัด (มหำชน)
ประเภทสินค้ำ
ก ำลังกำรผลิตรวม
(ชิ้น)
PCD Cutting Tools
300,000
150,000
50%
Carbide Cutting Tools
100,000
  50,000
50%
รวม
200,000
400,000
50%"""


class OneReport(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        fd = Path(self.tmp.name) / "filings"
        fd.mkdir()
        (fd / "2026-03-30_One-Report_2568.txt").write_text(GEO + "\n" + IND, encoding="utf-8")
        (fd / "2022-03-30_One-Report_2564.txt").write_text(CAP + "\n" + GEO.replace("3,000.00", "9,999.00"), encoding="utf-8")
        self.d = O.build("HTECH", self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_geo_thousand_baht_to_million_and_newest_wins(self):
        f = self.d["facts"]
        self.assertAlmostEqual(f["C|geo_total|FY2025"]["v"], 3.0)          # 2568 edition, not the older 9,999
        self.assertAlmostEqual(f["C|geo_us|FY2024"]["v"], 1.0)
        self.assertIn("2026-03-30_One-Report_2568.txt:L", f["C|geo_us|FY2024"]["src"])

    def test_parent_and_group_kept_apart(self):
        f = self.d["facts"]
        self.assertAlmostEqual(f["C|ind_par_hdd|FY2025"]["v"], 0.49)
        self.assertAlmostEqual(f["C|ind_grp_hdd|FY2025"]["v"], 0.26)

    def test_capacity_from_products_and_swapped_total_flagged(self):
        f = self.d["facts"]
        self.assertAlmostEqual(f["C|cap_htech|FY2021"]["v"], 400000)
        self.assertAlmostEqual(f["C|out_htech|FY2021"]["v"], 200000)
        self.assertAlmostEqual(f["C|util_htech|FY2021"]["v"], 0.5)
        self.assertTrue(any(x.startswith("CAP TOTAL htech FY2021") for x in self.d["flags"]))


if __name__ == "__main__":
    unittest.main()
