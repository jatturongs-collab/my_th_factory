"""memory.md L33: the digest must point the writer to the notes (tax/BOI, geography, key management, related parties,
capital commitments) and flag an ETR move > 3 pt, so "ไม่เปิดเผย" is never written for something the notes disclose."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import deepdive_factory as F  # noqa: E402


class Etr(unittest.TestCase):
    def test_utp_case(self):       # UTP FY2567 14.81% -> FY2568 20.12% (BOI tax effect 36.41 -> 0)
        fin = {"facts": {"C|tax|FY2024": {"v": -107.752213, "src": "a"}, "C|pbt|FY2024": {"v": 727.44321, "src": "b"},
                         "C|tax|FY2025": {"v": -128.837074, "src": "c"}, "C|pbt|FY2025": {"v": 640.416268, "src": "d"}}}
        out = F.etr_flags(fin, ["FY2024", "FY2025"])
        self.assertEqual(len(out), 1)
        self.assertIn("20.12%", out[0]["text"])
        self.assertIn("BOI", out[0]["text"])

    def test_small_move_or_loss_no_flag(self):
        fin = {"facts": {"C|tax|FY2024": {"v": -20, "src": ""}, "C|pbt|FY2024": {"v": 100, "src": ""},
                         "C|tax|FY2025": {"v": -22, "src": ""}, "C|pbt|FY2025": {"v": 100, "src": ""},
                         "C|tax|FY2026": {"v": 5, "src": ""}, "C|pbt|FY2026": {"v": -50, "src": ""}}}
        self.assertEqual(F.etr_flags(fin, ["FY2024", "FY2025", "FY2026"]), [])


class NotePointers(unittest.TestCase):
    def test_topics_found_thai_first(self):
        d = Path(tempfile.mkdtemp())
        th, en = d / "2026-12-31_FS_FY-2568_notes.txt", d / "2026-12-31_FS_FY-2568_notes_en.txt"
        th.write_text("x\n| การส่งเสริมการลงทุน | - | (36,409,215.70) |\nข้อมูลเกี่ยวกับเขตภูมิศาสตร์\n"
                      "ค่าตอบแทนกรรมการและผู้บริหาร\n| ลูกหนี้การค้า - กิจการที่เกี่ยวข้อง | 558 |\n"
                      "24.1ภาระผูกพันรายจ่ายฝ่ายทุน\n", encoding="utf-8")
        en.write_text("investment promotion\n", encoding="utf-8")
        out = F.note_candidates({"source_files": [str(th), str(en)]}, "FY2025")
        self.assertEqual({k: len(v) for k, v in out.items()}, {"tax_boi": 1, "geo": 1, "key_mgmt": 1, "related": 1, "commit": 1})
        self.assertEqual(out["tax_boi"][0]["line"], 2)
        self.assertTrue(all(h["file"] == th.name for v in out.values() for h in v))


if __name__ == "__main__":
    unittest.main()
