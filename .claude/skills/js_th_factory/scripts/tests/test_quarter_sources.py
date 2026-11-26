"""Unit tests for quarter_sources.py (fixture lake in a temp dir; never touches D:\\data_lake).

    python -X utf8 -m pytest -q tests/test_quarter_sources.py      (run from scripts\\)
"""
import csv
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import quarter_sources as qs  # noqa: E402

THAI_TXT = "คำอธิบายและวิเคราะห์ของฝ่ายจัดการ รายได้ค่ารักษาพยาบาลเพิ่มขึ้นจากผู้ป่วยประกันสังคม " * 20
ENG_TXT = "Management Discussion and Analysis revenue from hospital operations increased " * 20
SLIDE_TXT = "Occupancy rate 72% OPD visits IPD days จำนวนผู้ประกันตน 250,000 Revenue per bill"


def make_lake(root, files, ticker="TST", index_skip=()):
    t = root / "TH" / ticker
    rows = []
    for rel, text in files.items():
        p = t / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        folder, name = rel.split("/", 1)
        if name not in index_skip and "/" not in name:
            rows.append({"ticker": ticker, "folder": folder, "file": name})
    with (root / "INDEX.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["ticker", "folder", "file", "type", "period", "date", "size", "sha256", "storage", "origin"])
        w.writeheader()
        for r in rows:
            w.writerow(r)
    return root


FS_Q3 = {
    "filings/2026-09-30_FS_Q3-2569_statements.xlsx": "x",
    "filings/2026-09-30_FS_Q3-2569_statements.txt": "งบ",
    "filings/2026-09-30_FS_Q3-2569_notes.docx": "x",
    "filings/2026-09-30_FS_Q3-2569_notes.txt": "หมายเหตุ",
}
MDA_Q3 = {"filings/2026-11-13_MDA_Q3-2569.pdf": "x", "filings/2026-11-13_MDA_Q3-2569.txt": THAI_TXT}
SLIDES_Q3 = {"transcripts/2026-11-15_Oppday_Q3-2569_slides.pdf": "x", "transcripts/2026-11-15_Oppday_Q3-2569_slides.txt": SLIDE_TXT}
TRANS_Q3 = {"transcripts/2026-11-16_Oppday_Q3-2569.md": "[00:00:01] สวัสดีครับ"}
SLIDES_Q2 = {"transcripts/2026-08-17_Oppday_Q2-2569_slides.pdf": "x", "transcripts/2026-08-17_Oppday_Q2-2569_slides.txt": SLIDE_TXT}


class QuarterParse(unittest.TestCase):
    def test_forms(self):
        for s in ("2569Q3", "Q3-2569", "3Q2569", "2026Q3", "q3/2569", "2569 Q3"):
            q = qs.parse_quarter(s)
            self.assertEqual((q["be"], q["ce"], q["q"], q["period"], q["key"]), (2569, 2026, 3, "Q3-2569", "2026Q3"), s)

    def test_bad(self):
        with self.assertRaises(ValueError):
            qs.parse_quarter("2569Q5")

    def test_prev(self):
        self.assertEqual(qs.prev_quarter(qs.parse_quarter("Q1-2570"))["period"], "Q4-2569")


class Detect(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def run_(self, files, q="2569Q3", **kw):
        make_lake(self.root, files, **kw)
        return qs.detect("TST", q, lake=self.root)

    def test_complete_is_ok(self):
        r = self.run_({**FS_Q3, **MDA_Q3, **SLIDES_Q3, **TRANS_Q3})
        self.assertEqual(r["status"], "OK")
        self.assertEqual(r["flags"], [])
        self.assertTrue(all(s["found"] for s in r["sources"].values()))

    def test_missing_both_oppday_flags_and_lists_last_deck_metrics(self):
        r = self.run_({**FS_Q3, **MDA_Q3, **SLIDES_Q2})
        self.assertEqual(r["status"], "FLAG")
        self.assertEqual(r["flags"], ["[FLAG: Missing Oppday]"])
        u = r["unavailable"]
        self.assertEqual(u["slides"]["reference_period"], "Q2-2569")
        self.assertIn("อัตราครองเตียง (occupancy)", u["slides"]["metrics"])
        self.assertIn("transcript", u)
        self.assertIn("[FLAG: Missing Oppday]", qs.banner_md(r))

    def test_missing_slides_only(self):
        r = self.run_({**FS_Q3, **MDA_Q3, **TRANS_Q3})
        self.assertEqual(r["flags"], ["[FLAG: Missing Oppday Slides]"])
        self.assertNotIn("transcript", r["unavailable"])

    def test_missing_transcript_only(self):
        r = self.run_({**FS_Q3, **MDA_Q3, **SLIDES_Q3})
        self.assertEqual(r["flags"], ["[FLAG: Missing Oppday Transcript]"])
        self.assertNotIn("slides", r["unavailable"])

    def test_slides_txt_is_not_a_transcript(self):
        r = self.run_({**FS_Q3, **MDA_Q3, **SLIDES_Q3})
        self.assertFalse(r["sources"]["transcript"]["found"])

    def test_cv_folder_is_not_oppday(self):
        r = self.run_({**FS_Q3, **MDA_Q3, "transcripts/cv/2026-10-10_CV_Q3-2569.md": "visit"})
        self.assertFalse(r["sources"]["transcript"]["found"])

    def test_missing_notes_stops(self):
        files = {k: v for k, v in FS_Q3.items() if "notes" not in k}
        r = self.run_({**files, **MDA_Q3, **SLIDES_Q3, **TRANS_Q3})
        self.assertEqual(r["status"], "STOP")
        self.assertEqual(r["stop"], ["fs"])
        self.assertEqual(r["sources"]["fs"]["missing_parts"], ["notes"])

    def test_missing_mda_stops(self):
        r = self.run_({**FS_Q3, **SLIDES_Q3, **TRANS_Q3})
        self.assertEqual(r["stop"], ["mda"])
        self.assertIn("STOP", qs.banner_md(r))

    def test_mda_highest_version_wins(self):
        r = self.run_({**FS_Q3, **MDA_Q3, "filings/2026-11-14_MDA_Q3-2569_v2.pdf": "x",
                       "filings/2026-11-14_MDA_Q3-2569_v2.txt": THAI_TXT})
        d = r["sources"]["mda"]["docs"][0]
        self.assertEqual((d["ver"], d["lang"]), (2, "th"))

    def test_mda_english_v2_loses_to_thai(self):
        # the bot once named the English MD&A '_v2' (RJH Q3-2569): content < 20% Thai -> English twin, Thai kept
        r = self.run_({**FS_Q3, **MDA_Q3, "filings/2026-11-13_MDA_Q3-2569_v2.pdf": "x",
                       "filings/2026-11-13_MDA_Q3-2569_v2.txt": ENG_TXT})
        d = r["sources"]["mda"]["docs"][0]
        self.assertEqual((d["ver"], d["lang"]), (1, "th"))
        self.assertTrue(any("ภาษาอังกฤษ" in x for x in r["sources"]["mda"]["log"]))

    def test_mda_en_subtype_dropped_when_thai_exists(self):
        r = self.run_({**FS_Q3, **MDA_Q3, "filings/2026-11-13_MDA_Q3-2569_en.pdf": "x",
                       "filings/2026-11-13_MDA_Q3-2569_en.txt": ENG_TXT})
        self.assertEqual(r["sources"]["mda"]["docs"][0]["sub"], "")

    def test_mda_english_only_is_used(self):
        r = self.run_({**FS_Q3, "filings/2026-11-13_MDA_Q3-2569_en.pdf": "x",
                       "filings/2026-11-13_MDA_Q3-2569_en.txt": ENG_TXT})
        self.assertEqual(r["sources"]["mda"]["docs"][0]["lang"], "en")

    def test_q4_accepts_fy(self):
        files = {k.replace("2026-09-30", "2025-12-31").replace("Q3-2569", "FY-2568"): v for k, v in FS_Q3.items()}
        files.update({"filings/2026-02-25_MDA_FY-2568.txt": THAI_TXT})
        r = self.run_(files, q="Q4-2568")
        self.assertTrue(r["sources"]["fs"]["found"])
        self.assertTrue(r["sources"]["mda"]["found"])

    def test_other_quarter_ignored(self):
        r = self.run_({**FS_Q3, **MDA_Q3, **SLIDES_Q2})
        self.assertFalse(r["sources"]["slides"]["found"])

    def test_flags_not_in_index_and_no_txt_twin(self):
        r = self.run_({**FS_Q3, **MDA_Q3, "transcripts/2026-11-15_Oppday_Q3-2569_slides.pdf": "x"},
                      index_skip=("2026-11-15_Oppday_Q3-2569_slides.pdf",))
        d = r["sources"]["slides"]["docs"][0]
        self.assertEqual(d["flags"], {"not-in-INDEX", "no-txt-twin"})


if __name__ == "__main__":
    unittest.main()
