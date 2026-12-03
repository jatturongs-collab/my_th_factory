"""notes_extra.py (owner 3 Dec 2569): TRT customer advances from each period's notes, first figure = consolidated current."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import notes_extra as N  # noqa: E402


class NotesExtra(unittest.TestCase):
    def test_key_and_first_figure(self):
        self.assertEqual(N.key_of("2026-09-30_FS_Q3-2569_notes.txt"), "2026Q3")
        self.assertEqual(N.key_of("2025-12-31_FS_FY-2568_notes.txt"), "FY2025")
        self.assertIsNone(N.key_of("2025-12-31_FS_FY-2568_notes_from-one-report.txt"))
        d = Path(tempfile.mkdtemp())
        (d / "2026-09-30_FS_Q3-2569_notes.txt").write_text(
            "x\n| เงินรับล่วงหน้าค่าสินค้าและบริการ |  | 1,497,025,980.66 |  | 451,447,332.97 |\n", encoding="utf-8")
        fin = {"facts": {}}
        self.assertEqual(N.apply(fin, d, warn=lambda m: None), 1)
        self.assertAlmostEqual(fin["facts"]["C|cust_adv|2026Q3"]["v"], 1497.025981, places=5)
        fin2 = {"facts": {"C|cust_adv|2026Q3": {"v": 1.0, "src": "s"}}}
        self.assertEqual(N.apply(fin2, d, warn=lambda m: None), 0)       # extractor wins


if __name__ == "__main__":
    unittest.main()
