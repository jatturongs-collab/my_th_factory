import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import extract_fs_lake as X  # noqa: E402

T = {"TMW": 3}
TMW_LAKE = Path(r"D:\data_lake\TH\TMW")

STATEMENTS = """## Sheet: bs
| งบฐานะการเงิน |  |  |  |
| ณ วันที่ 31 มีนาคม 2569 |  |  |  |
|  |  |  | (หน่วย: พันบาท) |
|  | หมายเหตุ | 2569 | 2568 |
| สินค้าคงเหลือ | 9 | 532,749 | 367,875 |

## Sheet: pl
| งบกำไรขาดทุนเบ็ดเสร็จ |  |  |  |
| สำหรับปีสิ้นสุดวันที่ 31 มีนาคม 2569 |  |  |  |
|  |  |  | (หน่วย: พันบาท) |
| รายได้จากสัญญาที่ทำกับลูกค้า | 23 | 4,190,827 | 3,890,270 |
"""

NOTES = """9.  สินค้าคงเหลือ

(หน่วย: พันบาท)

|  | ราคาทุน | ลด | สุทธิ |  |  |  |
|  | 2569 | 2568 | 2569 | 2568 | 2569 | 2568 |
| สินค้าสำเร็จรูป | 127,340 | 98,264 | (15) | (15) | 127,325 | 98,249 |
| วัตถุดิบ | 405,495 | 269,697 | (71) | (71) | 405,424 | 269,626 |
| รวม | 532,835 | 367,961 | (86) | (86) | 532,749 | 367,875 |

19.   ค่าใช้จ่ายตามลักษณะ

(หน่วย: พันบาท)

|  | 2569 | 2568 |
| ค่าใช้จ่ายพนักงาน | 998,737 | 915,304 |
| ค่าอะไรสักอย่าง | 1 | 2 |

23.การส่งเสริมการลงทุน

| (หน่วย: พันบาท) |  |  |  |  |  |  |
| รายได้จากการขาย ในประเทศ | 885,779 | 25,085 | 2,279,522 | 2,962,644 | 3,165,301 | 2,987,729 |
| รายได้จากการส่งออก | 147,335 | 35,016 | 878,191 | 867,525 | 1,025,526 | 902,541 |
| รวมรายได้จากการขาย | 1,033,114 | 60,101 | 3,157,713 | 3,830,169 | 4,190,827 | 3,890,270 |

24.   ข้อมูลทางการเงินจำแนกตามส่วนงาน

ส่วนงานผลิตและจำหน่ายผลิตภัณฑ์พลาสติก

ส่วนงานผลิตและจำหน่ายผลิตภัณฑ์แมกนีเซียม

(หน่วย: พันบาท)

|  | 2569 |  |  |  |  |
| รายได้จากสัญญาที่ทำกับลูกค้า | 1,500,000 | 2,690,827 | 4,190,827 | - | 4,190,827 |
| กำไรขั้นต้นของส่วนงาน | 210,338 | 718,376 | 928,714 | 0 | 928,714 |
|  | 2568 |  |  |  |  |
| รายได้จากสัญญาที่ทำกับลูกค้า | 1,000,000 | 2,000,000 | 3,000,000 | - | 3,000,000 |

25. การอนุมัติงบการเงิน
"""


class Synthetic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = Path(tempfile.mkdtemp()) / "TMW"
        (d / "filings").mkdir(parents=True)
        (d / "filings" / "2026-03-31_FS_FY-2568_statements.txt").write_text(STATEMENTS, encoding="utf-8")
        (d / "filings" / "2026-03-31_FS_FY-2568_notes.txt").write_text(NOTES, encoding="utf-8")
        cls.ex, _ = X.extract("TMW", d, T)
        cls.f = {k: v["v"] for k, v in cls.ex.facts.items()}

    def test_inventory_tied(self):
        self.assertAlmostEqual(self.f["C|inv_fg|FY2025"], 127.325)
        self.assertAlmostEqual(self.f["C|inv_rm_cost|FY2024"], 269.697)
        self.assertAlmostEqual(self.f["C|inv_total_nrv|FY2025"], -0.086)

    def test_nature_and_unmapped_flag(self):
        self.assertAlmostEqual(self.f["C|exp_staff|FY2025"], 998.737)
        self.assertTrue(any("unmapped" in x and "ค่าอะไรสักอย่าง" in x for x in self.ex.flags))

    def test_boi(self):
        self.assertAlmostEqual(self.f["C|boi_rev_total|FY2025"], 1033.114)
        self.assertAlmostEqual(self.f["C|rev_exp|FY2024"], 902.541)

    def test_segments_dated_by_tie(self):
        self.assertAlmostEqual(self.f["C|seg1_rev|FY2025"], 1500.0)
        self.assertAlmostEqual(self.f["C|seg2_gp|FY2025"], 718.376)
        self.assertNotIn("C|seg1_rev|FY2024", self.f)                    # 3,000,000 matches no rev_sales -> skipped
        self.assertTrue(any("segments" in x and "skipped" in x for x in self.ex.flags))
        self.assertEqual(self.ex.notes.segment_names[2], "ส่วนงานผลิตและจำหน่ายผลิตภัณฑ์แมกนีเซียม")

    def test_inventory_mismatch_dropped(self):
        d = Path(tempfile.mkdtemp()) / "TMW"
        (d / "filings").mkdir(parents=True)
        (d / "filings" / "2026-03-31_FS_FY-2568_statements.txt").write_text(STATEMENTS.replace("532,749", "532,000"), encoding="utf-8")
        (d / "filings" / "2026-03-31_FS_FY-2568_notes.txt").write_text(NOTES, encoding="utf-8")
        ex, _ = X.extract("TMW", d, T)
        self.assertNotIn("C|inv_fg|FY2025", ex.facts)
        self.assertTrue(any(x.startswith("NOTE TIE inventory") for x in ex.flags))


@unittest.skipUnless(TMW_LAKE.is_dir(), "TMW lake not on this machine")
class TmwNotes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ex, cls.files = X.extract("TMW", TMW_LAKE)
        cls.f = cls.ex.facts

    def test_inventory_every_balance_date(self):
        bs = [k.split("|")[2] for k in self.f if k.startswith("C|inventory|")]
        missing = [p for p in bs if "C|inv_total|%s" % p not in self.f]
        self.assertLessEqual(len(missing), 1, missing)            # Q-file comparatives only = prior FY end, same key

    def test_segments_sum_and_quarters(self):
        for y in (2023, 2024, 2025):
            tot = sum(self.f["C|seg%d_rev|FY%d" % (n, y)]["v"] for n in (1, 2, 3))
            self.assertAlmostEqual(tot, self.f["C|rev_sales|FY%d" % y]["v"], places=3)
            for q in (1, 2, 3, 4):
                self.assertIn("C|seg2_rev|%dQ%d" % (y, q), self.f)

    def test_only_known_note_flag(self):       # FY-2564 BOI note total 3,036,301 vs statements 3,063,301 (filing typo)
        bad = [x for x in self.ex.flags if x.startswith("NOTE")]
        self.assertEqual(len(bad), 1, bad)
        self.assertIn("boi 2022-03-31_FS_FY-2564_notes.txt", bad[0])


if __name__ == "__main__":
    unittest.main()
