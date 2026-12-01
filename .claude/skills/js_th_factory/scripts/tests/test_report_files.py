"""Appendix "ไฟล์ที่เกี่ยวข้อง" of the factory reports (owner 27 Nov 2569): script-built, missing files shown, never hidden."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data_roots as DR  # noqa: E402  (thstock_dir / sector_dir from js_config.json; owner 1 Dec 2569)
HAVE_ROOT = DR.available()
import report_files as RF  # noqa: E402
import render_quarterly as R  # noqa: E402


def tree(files):
    root = Path(tempfile.mkdtemp())
    for f in files:
        p = root / f
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("x", encoding="utf-8")
    return root


class Rows(unittest.TestCase):
    def setUp(self):
        self.root = tree(["reports/TMW/TMW-FACTS.md", "reports/TMW/sources_used_Q1-2569.md", "reports/TMW/sources_used_Q2-2569.md",
                          "reports/TMW/preflight_Q2-2569.md", "reports/TMW/TMW_DeepDive_Report_2568-v1.html",
                          "reports/TMW/TMW_DeepDive_Report_2568-v2.html", "reports/TMW/TMW_Quarterly_Report_Q1-2569-v9.html",
                          "reports/TMW/TMW_Quarterly_Report_Q2-2569-v3.html",
                          "reports/TMW/TMW_quarterly_narrative_Q2-2569_20261126-2340.json",
                          "reports/TMW/TMW_quarterly_narrative_Q2-2569_20261127-1820.json",
                          "reports/TMW/TMW_kill_criteria.json", "work/TMW/report/TMW_finance_model_v2.xlsx",
                          "lake/TH/TMW/references/thesis.md", "cipa/2026-09-30_CIPA_dsc-chart.pdf"])
        self.kw = dict(reports=self.root / "reports", work=self.root / "work", lake=self.root / "lake")

    def by(self, rs):
        return {r["label"]: r for r in rs}

    def test_quarterly_rows(self):
        rs = self.by(RF.rows("TMW", "quarterly", "TMW_Quarterly_Report_Q2-2569-v4", "TMW_tearsheet_Q2-2569-v8.html",
                             quarter="Q2-2569", cipa_path=self.root / "cipa/2026-09-30_CIPA_dsc-chart.pdf", **self.kw))
        self.assertEqual(rs["รายงานฉบับนี้ (.md)"]["status"], RF.THIS)          # not published yet: says where it will be
        self.assertTrue(rs["รายงานฉบับนี้ (.html)"]["link"].startswith("file:///"))
        self.assertEqual(rs["รายงาน Mode 1 (ประจำปี) ฉบับล่าสุด"]["name"], "TMW_DeepDive_Report_2568-v2.html")
        self.assertEqual(rs["ใบรายการแหล่งข้อมูล (ledger) Q2-2569"]["status"], RF.HAVE)
        self.assertEqual(rs["ตัวชี้นำ CIPA (Tier 3) Q2-2569"]["status"], RF.MISSING)  # missing = listed, not hidden
        self.assertIsNone(rs["ตัวชี้นำ CIPA (Tier 3) Q2-2569"]["link"])
        self.assertTrue(rs["narrative json (publish ล่าสุด)"]["name"].endswith("20261127-1820.json"))
        xl = rs["finance model (.xlsx) ล่าสุด"]
        self.assertEqual((xl["name"], xl["status"]), ("TMW_finance_model_v2.xlsx", RF.HAVE))
        self.assertIn("work", xl["note"])                                         # not published: says so
        self.assertEqual(rs["thesis.md (lake, เจ้าของอนุมัติ)"]["status"], RF.HAVE)
        self.assertEqual(rs["กราฟ CIPA ที่ใช้ (Tier 3)"]["status"], RF.HAVE)

    def test_annual_rows_newest_quarter(self):
        rs = self.by(RF.rows("TMW", "annual", "TMW_DeepDive_Report_2568-v3", None, **self.kw))
        self.assertEqual(rs["รายงาน Mode 2 (ไตรมาส) ฉบับล่าสุด"]["name"], "TMW_Quarterly_Report_Q2-2569-v3.html")  # Q2 > Q1 v9
        self.assertEqual(rs["ใบรายการแหล่งข้อมูล (ledger) (ไตรมาสล่าสุด)"]["name"], "sources_used_Q2-2569.md")
        ts = rs["tearsheet คู่กัน (หน้าเดียว)"]
        self.assertEqual(ts["status"], RF.MISSING)
        self.assertIn("TEARSHEET", ts["note"])
        self.assertEqual(rs["narrative json (publish ล่าสุด)"]["status"], RF.MISSING)
        self.assertNotIn("กราฟ CIPA ที่ใช้ (Tier 3)", rs)

    def test_fill_md_paths_html_links(self):
        rs = RF.rows("TMW", "quarterly", "TMW_Quarterly_Report_Q2-2569-v4", "TMW_tearsheet_Q2-2569-v8.html",
                     quarter="Q2-2569", **self.kw)
        md = "\n".join(["# x", ""] + RF.section(9) + ["---", "end"])
        html = R.md_to_html(md, "x")
        md2, html2 = RF.fill(md, html, rs)
        self.assertNotIn("⟦", md2 + html2)
        self.assertIn("## 9. Appendix — ไฟล์ที่เกี่ยวข้อง", md2)
        self.assertIn(str(self.root / "reports" / "TMW" / "TMW-FACTS.md"), md2)        # md: full path
        self.assertIn('<a href="file:///', html2)                                       # html: clickable
        self.assertIn((self.root / "reports" / "TMW" / "TMW-FACTS.md").as_uri(), html2)
        self.assertEqual(md2.count(RF.MISSING) >= 1, True)
        self.assertEqual(len(rs), md2.count("\n|") - 2)                                 # one md row per file (minus header + rule)
        self.assertEqual(len(rs), html2.count("<tr>") - 1)


if __name__ == "__main__":
    unittest.main()


class NoCipaForOtherStocks(unittest.TestCase):           # owner 28 Nov 2569: UTP (paper) has no CIPA rows
    def test_utp_rows_have_no_cipa(self):
        import report_files as RF
        labels = " ".join(r[0] if isinstance(r, (list, tuple)) else str(r) for r in RF.rows("UTP", "quarterly", "UTP_x", quarter="Q3-2569"))
        self.assertNotIn("CIPA", labels)

    def test_quarterly_uses_cipa_only_for_tmw(self):
        import quarterly_factory as QF
        self.assertTrue(QF.uses_cipa("TMW"))
        self.assertFalse(QF.uses_cipa("UTP"))
