import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import preflight as P  # noqa: E402

T = {"TMW": 3}
TMW_LAKE = Path(r"D:\data_lake\TH\TMW")


def lake(files):
    d = Path(tempfile.mkdtemp())
    (d / "filings").mkdir()
    for name, text in files.items():
        p = d / "filings" / name
        if text is None:
            p.write_bytes(b"")
        else:
            p.write_text(text, encoding="utf-8")
    return d


H_Q2 = "| ณ วันที่ 30 กันยายน 2569 |\n| ณ วันที่ 30 กันยายน 2569 |\n| 31 มีนาคม 2569 |\n"


class Fiscal(unittest.TestCase):
    def test_good(self):
        d = lake({"2026-09-30_FS_Q2-2569_statements.txt": H_Q2, "2026-09-30_FS_Q2-2569_statements.xls": None,
                  "2026-09-30_FS_Q2-2569_notes.txt": "สำหรับงวดหกเดือนสิ้นสุดวันที่ 30 กันยายน 2569\n",
                  "2026-09-30_FS_Q2-2569_auditor-report.txt": "รายงานของผู้สอบบัญชี\n"})
        self.assertEqual(P.c11_fiscal("TMW", "", {}, lake_tdir=d, table=T), [])

    def test_calendar_name_of_old_bot(self):   # L14 case: 31 Mar statements named as calendar FY with a future date
        d = lake({"2026-12-31_FS_FY-2569_statements.txt": "ณ วันที่ 31 มีนาคม 2569\n"})
        out = P.c11_fiscal("TMW", "", {}, lake_tdir=d, table=T)
        self.assertEqual(len(out), 2, out)
        self.assertIn("FY-2569 ends 2027-03-31", out[0])
        self.assertIn("header says 2026-03-31", out[1])

    def test_quarter_shifted(self):            # L14 case: 30 Jun statements named Q1 ending 31 Mar
        d = lake({"2026-03-31_FS_Q1-2569_statements.txt": "ณ วันที่ 30 มิถุนายน 2569\n"})
        out = P.c11_fiscal("TMW", "", {}, lake_tdir=d, table=T)
        self.assertTrue(any("Q1-2569 ends 2026-06-30" in x for x in out), out)
        self.assertTrue(any("header says 2026-06-30" in x for x in out), out)

    def test_no_txt_or_no_header(self):
        d = lake({"2026-09-30_FS_Q2-2569_notes.docx": None, "2026-09-30_FS_Q2-2569_statements.txt": "งบ\n",
                  "2026-09-30_FS_Q2-2569_auditor-report.doc": None})
        out = P.c11_fiscal("TMW", "", {}, lake_tdir=d, table=T)
        self.assertEqual(len(out), 2, out)                 # auditor-report without txt is not a failure
        self.assertTrue(any("notes: no .txt twin" in x for x in out))
        self.assertTrue(any("statements.txt: no" in x for x in out))

    def test_english_twin_checked(self):
        d = lake({"2023-09-30_FS_Q2-2566_statements_en.txt": "As at 30 June 2023\n"})
        out = P.c11_fiscal("TMW", "", {}, lake_tdir=d, table=T)
        self.assertEqual(len(out), 1, out)

    @unittest.skipUnless(TMW_LAKE.is_dir(), "TMW lake not on this machine")
    def test_tmw_lake_passes(self):
        self.assertEqual(P.c11_fiscal("TMW", "", {}), [])


class Chars(unittest.TestCase):
    def test_tab_in_rule_file(self):
        d = Path(tempfile.mkdtemp())
        good, bad = d / "AGENTS.md", d / "memory.md"
        good.write_text("code: `.claude/skills/js_th_factory/scripts/tiers.py`\n", encoding="utf-8")
        bad.write_text("ok\ncode: scripts\tiers.py\n", encoding="utf-8")
        out = P.c9_chars("ZZZ", "", {"rep": d}, rule_files=[good, bad])
        self.assertEqual(len(out), 1, out)
        self.assertIn("memory.md:L2 control char U+0009", out[0])

    def test_missing_rule_file(self):
        d = Path(tempfile.mkdtemp())
        out = P.c9_chars("ZZZ", "", {"rep": d}, rule_files=[d / "AGENTS.md"])
        self.assertTrue(out and "missing" in out[0])

    def test_project_rule_files_clean(self):
        self.assertTrue(all(f.is_file() for f in P.RULE_FILES))
        self.assertEqual(P.c9_chars("ZZZ", "", {"rep": Path(tempfile.mkdtemp())}), [])


if __name__ == "__main__":
    unittest.main()
