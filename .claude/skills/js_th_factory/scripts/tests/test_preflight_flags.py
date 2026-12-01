"""preflight 12 FLAGS (memory.md L18 NOTE TIE, L32 YTD DECREASE, L39 RECLASS? + group header)."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import preflight as P  # noqa: E402
import extract_fs_lake as X  # noqa: E402

FAC = {"extractor": "extract_fs_lake.py", "group": False}


def lake(name, text):
    d = Path(tempfile.mkdtemp())
    (d / "filings").mkdir()
    (d / "filings" / name).write_text(text, encoding="utf-8")
    return d


class Flags(unittest.TestCase):
    def test_flags_of_analysed_period_only(self):
        fin = dict(FAC, flags=["NOTE TIE inventory 2026-09-30_FS_Q2-2569_notes.txt:L9 net total 1 != BS",
                               "NOTE TIE inventory 2025-09-30_FS_Q2-2568_notes.txt:L9 old period",
                               "YTD DECREASE C|capex_ppe|2026Q3: 9M -31.59 < 6M -32.04 (a; b)",
                               "CORE FX mixed sources 6M2026: not a blocking kind"])
        out = P.c12_flags("TMW", "2026Q2", {}, fin=fin, lake_tdir=Path(tempfile.mkdtemp()))
        self.assertEqual(len(out), 1, out)
        self.assertIn("Q2-2569", out[0])
        out = P.c12_flags("UTP", "2026Q3", {}, fin=fin, lake_tdir=Path(tempfile.mkdtemp()))
        self.assertEqual([o[:12] for o in out], ["YTD DECREASE"])

    def test_hospital_model_skipped(self):
        self.assertEqual(P.c12_flags("RJH", "2026Q3", {}, fin={"flags": ["NOTE TIE 2026Q3"]}), [])

    def test_group_header_mismatch(self):
        d = lake("2026-09-30_FS_Q3-2569_statements.txt", "| | ข้อมูลทางการเงินรวม | | ข้อมูลทางการเงินเฉพาะกิจการ |\n")
        out = P.c12_flags("HTECH", "2026Q3", {}, fin=dict(FAC, flags=[]), lake_tdir=d)
        self.assertEqual(len(out), 1)
        self.assertIn("group filer", out[0])
        self.assertEqual(P.c12_flags("HTECH", "2026Q3", {}, fin=dict(FAC, group=True, flags=[]), lake_tdir=d), [])

    def test_q4_uses_fy_file(self):
        d = lake("2026-03-31_FS_FY-2568_statements.txt", "งบการเงินรวม เฉพาะกิจการ\n")
        self.assertEqual(len(P.c12_flags("TMW", "2025Q4", {}, fin=dict(FAC, flags=[]), lake_tdir=d)), 1)


class YtdDecrease(unittest.TestCase):
    def test_capex_ytd_shrinks(self):     # UTP 9M/2569 31.59 < 6M/2569 32.04 (L32)
        ex = X.Extractor.__new__(X.Extractor)
        ex.flags = []
        ex.facts = {"C|capex_ppe|2026Q1": {"v": -10.0, "src": "q1"}, "C|capex_ppe|6M2026": {"v": -32.04, "src": "6m"},
                    "C|capex_ppe|9M2026": {"v": -31.59, "src": "9m"}, "C|rev_sales|2026Q1": {"v": 1.0, "src": "r"}}
        ex.derive_quarters()
        self.assertAlmostEqual(ex.facts["C|capex_ppe|2026Q3"]["v"], 0.45)
        self.assertEqual(len([f for f in ex.flags if f.startswith("YTD DECREASE C|capex_ppe|2026Q3")]), 1, ex.flags)


if __name__ == "__main__":
    unittest.main()


class QuarterlyCtrl(unittest.TestCase):    # memory.md L26: dumps hides \x07 as \u0007
    def test_ctrl_in_key_and_value(self):
        import render_quarterly as R
        self.assertEqual(list(R.all_strings({"a\x07": ["x", {"b": "c\td"}]})), ["a\x07", "x", "b", "c\td"])
        self.assertTrue(any(R.CTRL.search(s) for s in R.all_strings({"src": "filings\x07pp"})))


class NoTmwConstants(unittest.TestCase):    # memory.md L35: TMW wording must come from data, not literals
    FACTORY = ["quarterly_factory.py", "render_deepdive_factory.py", "deepdive_factory.py", "tearsheet.py", "js_report.py"]

    def test_no_hardcoded_year_end_or_entity(self):
        import re
        here = Path(__file__).resolve().parents[1]
        bad = re.compile(r"ปีบัญชีสิ้นสุด\s*31|สิ้นสุด\s*31\s*มี(?:\.ค\.|นาคม)")
        for name in self.FACTORY:
            for i, line in enumerate((here / name).read_text(encoding="utf-8").split("\n"), 1):
                self.assertIsNone(bad.search(line), "%s:%d %s" % (name, i, line.strip()))
                if "ไม่มีบริษัทย่อย" in line:
                    self.assertIn("ENTITY_TEXT", line, "%s:%d entity wording must follow financials.json group" % (name, i))

    def test_entity_text_follows_group(self):
        import quarterly_factory as QF
        self.assertIn("รวม", QF.ENTITY_TEXT[True])
        self.assertIn("เฉพาะกิจการ", QF.ENTITY_TEXT[False])


class EnsureInputsStops(unittest.TestCase):     # memory.md L23
    def test_factory_financials_never_rebuilt(self):
        import json
        import snapshot as S
        d = Path(tempfile.mkdtemp())
        (d / "report").mkdir()
        fin = d / "report" / "TMW_financials.json"
        fin.write_text(json.dumps({"extractor": "extract_fs_lake.py"}), encoding="utf-8")
        before = fin.read_bytes()
        with self.assertRaises(RuntimeError) as cm:
            S.ensure_inputs(str(d), "TMW", rebuild=True)
        self.assertIn("extract_fs_lake", str(cm.exception))
        self.assertEqual(fin.read_bytes(), before)
        self.assertFalse((d / "report" / "TMW_mda.json").exists())


class ThesisFirstCoverage(unittest.TestCase):    # memory.md L29
    def test_no_thesis_before_first_report_is_note(self):
        old = (P.LAKE, P.REPORTS)
        try:
            P.LAKE, P.REPORTS = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
            out = P.c5_thesis("NEWCO", "2026Q3", {})
            self.assertTrue(out[0].startswith("NOTE "), out)
            (P.REPORTS / "NEWCO").mkdir()
            (P.REPORTS / "NEWCO" / "NEWCO_DeepDive_Report_2568-v1.md").write_text("x", encoding="utf-8")
            out = P.c5_thesis("NEWCO", "2026Q3", {})
            self.assertTrue(out[0].startswith("no thesis.md"), out)
        finally:
            P.LAKE, P.REPORTS = old


class GuruOrphan(unittest.TestCase):    # memory.md L30
    def test_work_copy_without_lake_file(self):
        old = (P.LAKE, P.WORK)
        try:
            P.LAKE, P.WORK = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
            notes = P.WORK / "UTP" / "md" / "analyst_notes"
            notes.mkdir(parents=True)
            (notes / "guru_thaivi_guru__post.md").write_text("x", encoding="utf-8")
            out = P.c10_guru("UTP", "2026Q3", {})
            self.assertEqual(len(out), 1)
            self.assertIn("guru/thaivi_guru/post.md", out[0])
        finally:
            P.LAKE, P.WORK = old
