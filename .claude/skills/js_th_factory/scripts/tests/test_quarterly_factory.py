import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import quarterly_factory as QF  # noqa: E402
import quarter_sources as QS  # noqa: E402

FIN = QF.WORK / "TMW" / "report" / "TMW_financials.json"


class Periods(unittest.TestCase):
    def test_tmw_q2_keys(self):
        P = QF.periods(QS.parse_quarter("Q2-2569"))
        self.assertEqual(P, {"cur": "2026Q2", "pq": "2026Q1", "py": "2025Q2", "ytd": "6M2026", "ytd_py": "6M2025", "fy_prev": "FY2025"})

    def test_q1_and_q4(self):
        self.assertEqual(QF.periods(QS.parse_quarter("Q1-2569"))["ytd"], "2026Q1")
        P4 = QF.periods(QS.parse_quarter("Q4-2568"))
        self.assertEqual((P4["cur"], P4["ytd"], P4["pq"]), ("2025Q4", "FY2025", "2025Q3"))


class Headline(unittest.TestCase):
    def test_computed_rows(self):
        fin = {"facts": {"C|%s|%s" % (k, p): {"v": v, "src": "t"} for p in ("2026Q2", "2026Q1", "2025Q2", "6M2026", "6M2025")
                         for k, v in {"rev_sales": 100.0, "cogs": 80.0, "selling": 5.0, "admin": -10.0, "pbt": 10.0, "tax": -2.0,
                                      "np": 8.0, "core_np": 7.5}.items()}}
        P = QF.periods(QS.parse_quarter("Q2-2569"))
        rows = {r["id"]: r for r in QF.headline(QF.F(fin), P)}
        self.assertAlmostEqual(rows["gp"]["cur"], 20.0)
        self.assertAlmostEqual(rows["gpm"]["cur"], 0.2)
        self.assertAlmostEqual(rows["sga"]["cur"], 15.0)            # expenses shown positive whatever the filing sign
        self.assertAlmostEqual(rows["etr"]["cur"], 0.2)
        self.assertEqual(rows["gpm"]["yoy_pt"], 0.0)


@unittest.skipUnless(FIN.is_file() and Path(r"D:\data_lake\TH\TMW").is_dir(), "TMW data not here")
class TmwPack(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pk = QF.build("TMW", "Q2-2569")

    def test_pack_reads_the_statements(self):
        h = {r["id"]: r for r in self.pk["headline"]}
        self.assertAlmostEqual(h["rev"]["cur"], 988.994)                # MD&A Q2-2569 L64 / statements L89
        self.assertAlmostEqual(h["np"]["cur"], 111.3)
        self.assertAlmostEqual(h["gp"]["cur"], 220.012, places=3)       # MD&A L120
        self.assertEqual(self.pk["labels"]["cur"], "Q2/2569 (ก.ค.–ก.ย.69)")

    def test_segment_bridge_adds_up(self):
        for r in self.pk["mix"]["rows"]:
            self.assertAlmostEqual(r["bridge_volume"] + r["bridge_margin"], r["bridge_total"], places=6)
        mg = next(r for r in self.pk["mix"]["rows"] if "แมกนีเซียม" in r["label"])
        self.assertAlmostEqual(mg["gp_cur"], 146.399)                    # MD&A L106

    def test_flags_and_sections(self):
        self.assertEqual(self.pk["status"], "FLAG")                     # Oppday missing
        self.assertTrue(self.pk["external"]["items"])
        self.assertEqual([k["id"] for k in self.pk["thesis"]["kill_criteria"]], ["K1", "K2", "K3", "K4", "K5"])
        slides = self.pk["banner"]["sources"]
        self.assertFalse(slides["slides"]["found"])
        self.assertNotIn("occupancy", self.pk["banner_md"])             # factory metrics, not hospital ones

    def test_thesis_kpi_in_pack_and_report(self):
        kpi = {c["id"]: c for c in self.pk["thesis_kpi"]["criteria"]}
        self.assertEqual(kpi["K5"]["status"], "Breached")                 # memory.md L22: both Q1 and Q2/2569
        md = QF.build_md(self.pk, QF.auto_narrative(self.pk))
        self.assertIn("สคริปต์ (thesis_kpi)", md)
        self.assertIn("Breached — Q1/2569 (เม.ย.–มิ.ย.69) +37.9%", md)

    def test_check_flags_narrative_that_contradicts_script(self):
        nar = {"thesis_check": [{"id": "K5", "status": "OK", "actual": "x", "src": "y"}]}
        self.assertTrue(any("K5" in p and "thesis_kpi" in p for p in QF.check_extra(self.pk, nar)))
        nar["thesis_check"][0]["status"] = "Breached"
        self.assertFalse(any("thesis_kpi" in p for p in QF.check_extra(self.pk, nar)))

    def test_auto_narrative_renders(self):
        md = QF.build_md(self.pk, QF.auto_narrative(self.pk))
        for sec in ("## 1.", "## 2.", "## 3.", "## 4.", "## 5.", "## 6.", "## 7.", "## 8.", "## 9. Appendix"):
            self.assertIn(sec, md)
        self.assertLess(md.index("## 8."), md.index("## 9. Appendix"))
        self.assertIn("ร่างอัตโนมัติ", md)


if __name__ == "__main__":
    unittest.main()
