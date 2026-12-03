"""backlog.py (owner 3 Dec 2569): slides text + bot CSV, newest deck wins, totals tie, quarter-end facts."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import backlog as BL  # noqa: E402

TXT = ("x\nBacklog as of\n30/9/2025\nDelivery in 2025\nTransformer\n1.GOV + Local\n947\n422\n2. Export\n760\n16\n"
       "3. Transformer Service\n25\n25\nTotal Transformer\n1,731\nTotal Non- Transformer\n202\nTotal\n1,934\n")
CSV = ("as_of_date,group,segment,backlog,delivery_y1,delivery_y2,delivery_y3,printed_total,calc_total,check_ok,unit,source_pdf,source_method,page\n"
       "2025-09-30,Transformer,GOV + Local,900,,,,,,,THB million,b.pdf,ocr,20\n"
       "2025-09-30,Transformer,Export,760,,,,,,,THB million,b.pdf,ocr,20\n"
       "2025-09-30,Transformer,Transformer Service,25,,,,,,,THB million,b.pdf,ocr,20\n"
       "2025-09-30,Non-Transformer,Distributing,202,,,,,,,THB million,b.pdf,ocr,20\n")


class Backlog(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        (self.d / "2025-11-20_Oppday_Q3-2568_slides.txt").write_text(TXT, encoding="utf-8")

    def test_text_table_ties(self):
        r = BL.build(self.d)["2025-09-30"]
        self.assertEqual(r["vals"]["total"][0], 1934.0)
        self.assertEqual(r["flags"], [])

    def test_newer_deck_wins_and_flags_restated(self):
        (self.d / "2026-11-26_Oppday_Q3-2569_backlog.csv").write_text(CSV, encoding="utf-8")
        r = BL.build(self.d)["2025-09-30"]
        self.assertEqual(r["vals"]["total"][0], 1887.0)
        self.assertTrue(any(f.startswith("RESTATED") for f in r["flags"]))

    def test_garbled_future_header_skipped(self):
        (self.d / "2025-11-20_Oppday_Q3-2568_slides.txt").write_text(TXT.replace("30/9/2025", "31/12/2026"), encoding="utf-8")
        self.assertEqual(BL.build(self.d), {})

    def test_apply_quarter_keys(self):
        import json
        rows = BL.build(self.d)
        (self.d / "TRT_backlog.json").write_text(json.dumps(rows), encoding="utf-8")
        fin = {"facts": {}}
        self.assertEqual(BL.apply(fin, self.d, "TRT", warn=lambda m: None), 1)
        self.assertEqual(fin["facts"]["C|backlog|2025Q3"]["v"], 1934.0)

    def test_report_lines_qoq_and_delivery(self):
        import json
        csvt = ("as_of_date,group,segment,backlog,delivery_y1,delivery_y2,delivery_y3,source_pdf,page\n"
                "2026-09-30,Transformer,GOV + Local,1100,277,784,39,b,20\n2026-09-30,Transformer,Export,2982,519,2079,384,b,20\n")
        (self.d / "2026-11-26_Oppday_Q3-2569_backlog.csv").write_text(csvt, encoding="utf-8")
        (self.d / "TRT_backlog.json").write_text(json.dumps(BL.build(self.d)), encoding="utf-8")
        txt = "\n".join(BL.report_lines("TRT", self.d, self.d))
        self.assertIn("| 2026-09-30 | 1,100 | 2,982 | – | – | – |", txt)   # no non-transformer row = no total, never invented
        self.assertIn("| 2025-09-30 | 947 | 760 | 227 | 1,934 |", txt)
        self.assertIn("ปี 2569 796 / ปี 2570 2,863 / ปี 2571 423", txt)
        self.assertIsNone(BL.report_lines("UTP", self.d))


if __name__ == "__main__":
    unittest.main()
