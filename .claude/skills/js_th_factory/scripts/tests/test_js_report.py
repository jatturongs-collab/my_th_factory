"""Tests for js_report.py: the Mode 1 annual gate and the ORIGIN patterns for Mode 2 files."""
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import js_report as J  # noqa: E402

FILINGS_2569 = ["2027-03-20_One-Report_2569.pdf", "2027-03-20_One-Report_2569.txt",
                "2026-12-31_FS_FY-2569_statements.xlsx", "2026-12-31_FS_FY-2569_notes.docx"]


class Cycle(unittest.TestCase):
    def test_open_cycle(self):
        self.assertEqual(J.open_cycle(date(2026, 11, 19)), 2569)
        self.assertEqual(J.open_cycle(date(2027, 4, 30)), 2569)
        self.assertEqual(J.open_cycle(date(2027, 5, 1)), 2570)
        self.assertEqual(J.next_open(date(2026, 11, 19)), date(2027, 5, 1))
        self.assertEqual(J.next_open(date(2027, 3, 1)), date(2027, 5, 1))

    def test_report_cycles(self):
        c = J.report_cycles(["RJH_DeepDive_Report_2569-v16.md", "RJH_DeepDive_Report_2569-v17.md",
                             "RJH_DeepDive_Report_2569-v17.html", "VIH_DeepDive_Report_2569-v40.md"], "RJH")
        self.assertEqual(c, {2569: [16, 17]})


class Gate(unittest.TestCase):
    def test_initial_coverage(self):
        ok, cyc, why = J.annual_gate("BCH", date(2026, 11, 19), [], [])
        self.assertTrue(ok)
        self.assertIn("initial coverage", why[0])

    def test_same_cycle_new_version(self):
        ok, cyc, why = J.annual_gate("RJH", date(2026, 11, 19), ["RJH_DeepDive_Report_2569-v17.md"], [])
        self.assertTrue(ok)
        self.assertIn("2027-05-01", why[0])

    def test_new_cycle_needs_annual_filings(self):
        ok, cyc, why = J.annual_gate("RJH", date(2027, 5, 2), ["RJH_DeepDive_Report_2569-v17.md"], [])
        self.assertFalse(ok)
        self.assertEqual(cyc, 2570)
        self.assertIn("one_report", why[0])

    def test_new_cycle_open_when_filed(self):
        ok, cyc, why = J.annual_gate("RJH", date(2027, 5, 2), ["RJH_DeepDive_Report_2569-v17.md"], FILINGS_2569)
        self.assertTrue(ok)
        self.assertTrue(any("AGM" in w for w in why))

    def test_esg_book_is_not_the_one_report(self):
        files = [f for f in FILINGS_2569 if "One-Report" not in f] + ["2027-04-30_One-Report_2569_esg.txt"]
        ok, _, _ = J.annual_gate("VIH", date(2027, 5, 2), ["VIH_DeepDive_Report_2569-v41.md"], files)
        self.assertFalse(ok)


class Origin(unittest.TestCase):
    def test_quarterly_files_have_known_origin(self):
        import re
        import preflight as PF
        pats = [re.compile(p) for p, _ in PF.known_patterns("RJH")]
        for n in ("RJH_Quarterly_Report_Q3-2569-v2.md", "RJH_Quarterly_Report_Q3-2569-v2.html",
                  "RJH_quarterly_narrative_Q3-2569_20261119-1300.json"):
            self.assertTrue(any(p.fullmatch(n) for p in pats), n)


if __name__ == "__main__":
    unittest.main()
