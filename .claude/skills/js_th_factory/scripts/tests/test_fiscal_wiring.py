"""phase 2: scripts that used a December year end now ask fiscal.py; FS Thai-before-English rule."""
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import external_sources as XS  # noqa: E402
import js_report as J  # noqa: E402
import lake_adapter as LA  # noqa: E402
import quarter_sources as QS  # noqa: E402
import source_ledger as SL  # noqa: E402

TMW_LAKE = Path(r"D:\data_lake\TH\TMW")


class Windows(unittest.TestCase):
    def test_ledger_window(self):
        self.assertEqual(SL.quarter_window("Q3-2569", "RJH"), (date(2026, 9, 30), date(2026, 12, 31)))
        self.assertEqual(SL.quarter_window("Q4-2568", "TMW"), (date(2026, 3, 31), date(2026, 6, 30)))
        self.assertEqual(SL.quarter_window("Q2-2569", "TMW"), (date(2026, 9, 30), date(2026, 12, 31)))

    def test_external_quarter_end(self):
        self.assertEqual(XS.quarter_end(2026, 4), date(2026, 12, 31))          # December default unchanged
        self.assertEqual(XS.quarter_end(2025, 4, "TMW"), date(2026, 3, 31))    # TMW Q4-2568
        self.assertEqual(XS.quarter_end(2026, 2, "TMW"), date(2026, 9, 30))    # L12: TMW Q2 = 30 Sep

    def test_external_scan_uses_folder_ticker(self):
        d = Path(tempfile.mkdtemp()) / "TMW"
        (d / "references").mkdir(parents=True)
        (d / "references" / "2026-02-01_BROKER_X_TMW_1.txt").write_text("x", encoding="utf-8")
        r = XS.scan(d, 2025, 3, today=date(2026, 11, 26), trusted=set())   # Q3-2568 ends 31 Dec 2025
        self.assertEqual(r["quarter_end"], "2025-12-31")
        self.assertEqual(len(r["items"]), 1)


class Annual(unittest.TestCase):
    def test_december_same_as_before(self):
        self.assertEqual(J.open_cycle(date(2026, 11, 19)), 2569)
        self.assertEqual(J.next_open(date(2026, 11, 19)), date(2027, 5, 1))

    def test_tmw_cycle(self):
        self.assertEqual(J.open_cycle(date(2026, 7, 31), "TMW"), 2568)
        self.assertEqual(J.open_cycle(date(2026, 8, 1), "TMW"), 2569)       # FY-2568 ends 31 Mar 2569 -> opens 1 Aug
        self.assertEqual(J.next_open(date(2026, 11, 26), "TMW"), date(2027, 8, 1))

    def test_tmw_gate_needs_fy2568_docs(self):
        names = ["2026-06-29_One-Report_2568.pdf", "2026-03-31_FS_FY-2568_statements.xls",
                 "2026-03-31_FS_FY-2568_notes.doc"]
        ok, cyc, why = J.annual_gate("TMW", date(2026, 11, 26), ["TMW_DeepDive_Report_2568-v1.md"], names)
        self.assertTrue(ok, why)
        self.assertEqual(cyc, 2569)
        ok, cyc, why = J.annual_gate("TMW", date(2026, 11, 26), ["TMW_DeepDive_Report_2568-v1.md"], names[:1])
        self.assertFalse(ok)
        self.assertIn("2026-08-01", why[0])


class SeedFolderYear(unittest.TestCase):
    def test_fs3_label(self):                 # SET folder year = BE year the fiscal year ends (L14)
        import lake_gap as G
        self.assertEqual(G.fs3_label("TMW", 2569), 2568)
        self.assertEqual(G.fs3_label("RJH", 2568), 2568)


class NotesPriorYearEnd(unittest.TestCase):
    def test_march_prior(self):
        import notes_q as N
        ln = ("ณ วันที่ 30 กันยายน 2569 บริษัทฯมีภาระผูกพันเกี่ยวกับการก่อสร้างอาคาร จำนวนเงิน 12.5 ล้านบาทในงบการเงินรวม "
              "(31 มีนาคม 2569 : จำนวนเงิน 3.0 ล้านบาทในงบการเงินรวม)")
        self.assertEqual(N.PRIOR_RX.search(ln).groups(), ("3.0", "ล้านบาท"))
        self.assertTrue(N.PRIOR_RX.search(ln.replace("31 มีนาคม", "31 ธันวาคม")))


class ThaiFirst(unittest.TestCase):
    def test_thai_sub(self):
        self.assertEqual(LA.thai_sub("statements_en"), "statements")
        self.assertEqual(LA.thai_sub("en"), "")
        self.assertEqual(LA.thai_sub("auditor-report"), "auditor-report")
        self.assertTrue(LA.is_english({"sub": "notes_en", "path": None}))

    def _doc(self, sub, d="2023-09-30"):
        return {"type": "FS", "period": "Q2-2566", "sub": sub, "ver": 1, "date": d, "files": [Path("x_%s.xlsx" % sub)],
                "exts": {".xlsx"}, "flags": set()}

    def test_pick_fs_thai_first(self):
        th, en = self._doc("statements"), self._doc("statements_en")
        best, log = QS.pick_fs([en, th], "statements")
        self.assertIs(best, th)
        self.assertTrue(any("มีฉบับไทย" in x for x in log))

    def test_pick_fs_english_only(self):
        en = self._doc("statements_en")
        best, log = QS.pick_fs([en], "statements")
        self.assertIs(best, en)
        self.assertEqual(best["lang"], "en")

    @unittest.skipUnless(TMW_LAKE.is_dir(), "TMW lake not on this machine")
    def test_tmw_banner_uses_thai(self):
        r = QS.detect("TMW", "Q3-2566")
        names = [QS.main_file(d).name for d in r["sources"]["fs"]["docs"]]
        self.assertTrue(names and all("_en" not in n for n in names), names)
        self.assertEqual(len([x for x in r["sources"]["fs"]["log"] if "มีฉบับไทย" in x]), 3)

    @unittest.skipUnless(TMW_LAKE.is_dir(), "TMW lake not on this machine")
    def test_tmw_ledger_skips_english(self):
        docs, _ = SL.build("TMW", "Q3-2566")
        en = {k: d for k, d in docs.items() if k.endswith("_en")}
        self.assertEqual(len(en), 3)
        for d in en.values():
            self.assertIn("en-twin", d["flags"])
            self.assertEqual(d["auto"], SL.EN_SKIP)
        self.assertFalse(any("en-twin" in d["flags"] for k, d in docs.items() if not k.endswith("_en")))


if __name__ == "__main__":
    unittest.main()
