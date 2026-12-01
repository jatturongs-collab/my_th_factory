"""Mode 1 factory: render_deepdive_factory.check (owner rules 27 Nov 2569, memory.md L11/L17/L20/L24) and render."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import data_roots as DR  # noqa: E402  (thstock_dir / sector_dir from js_config.json; owner 1 Dec 2569)
HAVE_ROOT = DR.available()
import render_deepdive_factory as RF  # noqa: E402

NOTE = "md/analyst_notes/guru_ohm150__2026-11-26_GURU_ohm150-thaivi.md"
NO_FACTS = (set(), set())


def pack(**kw):
    p = {"ticker": "TMW", "lines": {"FY2025": {"rev": 4190.83, "gpm": 0.2312}}, "segments": [], "flags": [],
         "val_block": {"approved": False, "why": "x"}, "peers_chosen": [], "scorecard": {"components": []},
         "analyst_notes": {"notes": [{"file": NOTE, "who": "ohm150"}]}, "leading": {"pairs": [{"q": "Q2-2569", "seg_yoy": -17.3, "cipa_yoy": -22.2}]}}
    p.update(kw)
    return p


def nar(**kw):
    n = {"headline": "แมกนีเซียมเป็นเครื่องยนต์กำไร", "summary": ["ข้อ 1"], "verdict": ["ข้อสรุป"], "profit_engine": {"notes": ["x"]},
         "raw_materials": ["x"], "sga": ["x"], "capacity": {"notes": ["ไม่เปิดเผย"]}, "market": {"customers": ["x"]},
         "guru_view": [{"who": "ohm150", "text": "มุมมอง", "src": NOTE, "verdict": "opinion"}]}
    n.update(kw)
    return n


def chk(n, p=None, facts=NO_FACTS):
    return RF.check(p or pack(), n, facts)


class CheckNumbers(unittest.TestCase):
    def test_clean_minimal(self):
        self.assertEqual(chk(nar()), [])

    def test_unknown_number_flagged_pack_number_ok(self):
        P = chk(nar(sga=["รายได้ FY2568 (เม.ย.68–มี.ค.69) 4,190.83 ลบ. GPM 23.1%", "ตัวเลขแปลก 777.77 ลบ."]))
        self.assertEqual(len(P), 1)
        self.assertIn("777.77", P[0])

    def test_src_and_facts_and_calc(self):
        self.assertEqual(chk(nar(sga=[{"text": "777.77 ลบ.", "src": "filings/2026-03-31_FS_FY-2568_notes.txt:L1"},
                                      "[คำนวณ: 1 + 2 = 999.99] ok"])), [])
        self.assertEqual(chk(nar(sga=["ลูกค้า 3 ราย 1,736.00 ลบ."]), facts=({(2, 1736.0), (1, 1736.0), (0, 1736.0)}, set())), [])

    def test_leading_pairs_are_percent(self):
        self.assertEqual(chk(nar(raw_materials=["CIPA -22.2% ส่วนงาน -17.3%"])), [])

    def test_facts_numbers_parses_table(self):
        d = tempfile.mkdtemp()
        f = os.path.join(d, "F.md")
        Path(f).write_text("| # | รายการ | ค่า | หน่วย | งวด | แหล่ง | tier |\n|---|---|---:|---|---|---|---|\n"
                           "| 1 | รายได้ | 3,063.30 | ล้านบาท | FY2564 | x | 1 |\n| 2 | GPM | 23.1% | % | FY2568 | x | 1 |\n", encoding="utf-8")
        a, pc = RF.facts_numbers(f)
        self.assertIn((2, 3063.3), a)
        self.assertIn((1, 23.1), pc)


class CheckPeriods(unittest.TestCase):
    def test_label_needs_month_range_once_per_item(self):
        P = chk(nar(sga=["SG&A FY2568 ลดลง"]))
        self.assertTrue(any("month range" in x and "FY2568 (เม.ย.68–มี.ค.69)" in x for x in P), P)
        self.assertEqual(chk(nar(sga=["SG&A FY2568 (เม.ย.68–มี.ค.69) ลดลง; FY2568 ยังต่ำ"])), [])
        P = chk(nar(sga=["Q2/2569 ลดลง"]))
        self.assertTrue(any("Q2/2569 (ก.ค.–ก.ย.69)" in x for x in P), P)

    def test_ce_json_key_rejected(self):
        P = chk(nar(sga=["FY2025 ดีขึ้น"]))
        self.assertTrue(any("json key" in x for x in P), P)

    def test_december_stock_needs_no_range(self):
        self.assertEqual(chk(nar(sga=["SG&A FY2568 ลดลง"]), pack(ticker="ZZZTEST")), [])

    def test_sourced_text_still_checked(self):
        P = chk(nar(sga=[{"text": "FY2568 ลดลง", "src": "filings/x_FS_FY-2568_notes.txt:L1"}]))
        self.assertTrue(any("month range" in x for x in P), P)


class CheckOwnerRules(unittest.TestCase):
    def test_required_keys(self):
        P = RF.check(pack(), {"headline": "x"}, NO_FACTS)
        for k in ("summary", "verdict", "profit_engine", "raw_materials", "sga", "capacity", "market"):
            self.assertTrue(any("`%s`" % k in x for x in P), k)

    def test_fair_value_blocked_until_approved(self):
        n = nar(verdict=["มูลค่าเหมาะสมสูงกว่าราคา"])
        self.assertTrue(any("valuation.approved" in x for x in chk(n)))
        self.assertFalse(any("valuation.approved" in x for x in chk(n, pack(val_block={"approved": True}))))

    def test_kpop_phase_names_blocked_outside_guru(self):
        self.assertTrue(any("phase" in x for x in chk(nar(verdict=["อยู่ในระยะเก็บเกี่ยว (Harvest)"]))))
        g = [{"who": "ohm150", "text": "guru มองว่าเป็น Harvest", "src": NOTE, "verdict": "opinion"}]
        self.assertEqual(chk(nar(guru_view=g)), [])

    def test_no_peers_notes_when_owner_chose_none(self):
        self.assertTrue(any("peers_notes" in x for x in chk(nar(peers_notes=["x"]))))
        self.assertEqual(chk(nar(peers_notes=["x"]), pack(peers_chosen=["UTP"])), [])

    def test_tiers(self):
        P = chk(nar(market={"customers": [{"text": "x", "src": "references/guru/ohm150/DIGEST.md"}]}))
        self.assertTrue(any("Tier 3" in x for x in P), P)
        self.assertEqual(chk(nar(market={"customers": [{"text": "x", "src": "references/guru/ohm150/DIGEST.md", "external": True}]})), [])
        P = chk(nar(market={"customers": [{"text": "x", "src": "transcripts/2026-11-24_Oppday_Q2-2569_slides.pdf"}]}))
        self.assertTrue(any("Tier 2" in x for x in P), P)
        self.assertEqual(chk(nar(market={"customers": [{"text": "x", "tier": 2, "src": "transcripts/2026-11-24_Oppday_Q2-2569_slides.pdf"}]})), [])

    def test_guru_view_required_and_complete(self):
        self.assertTrue(any("guru_view" in x for x in chk(nar(guru_view=[]))))
        P = chk(nar(guru_view=[{"who": "ohm150", "text": "x", "src": "elsewhere.md", "verdict": "maybe"}]))
        self.assertTrue(any("analyst_notes" in x for x in P) and any("verdict" in x for x in P), P)
        P = chk(nar(guru_view=[{"who": "ohm150", "text": "x", "src": NOTE, "verdict": "differs"}]))
        self.assertTrue(any("conflicts" in x for x in P), P)

    def test_capacity_rows_leading_flags_ctrl(self):
        P = chk(nar(capacity={"rows": [{"plant": "โคราช"}], "notes": ["x"]}, profit_engine={"notes": ["x"], "leading": ["CIPA"]}))
        self.assertTrue(any("capacity.rows[0]" in x for x in P) and any("leading[0]" in x for x in P), P)
        P = chk(nar(), pack(flags=[{"id": "fy_da", "text": "x"}]))
        self.assertTrue(any("fy_da" in x for x in P), P)
        P = chk(nar(sga=["path filings\x07x"]))
        self.assertTrue(any("control" in x for x in P), P)


class Render(unittest.TestCase):
    @unittest.skipUnless(HAVE_ROOT, "needs thstock_dir / sector_dir")
    def test_sections_in_owner_order_and_no_fair_value(self):
        import test_deepdive_factory as T
        import deepdive_factory as DF
        sd = T.stock_dir(extra={"phase_lens": "ohm150", "peers": [], "peers_note": "ไม่มี peer"})
        p = DF.build_pack(str(sd), "TMW")
        for n in ({}, nar()):
            md = RF.build_md(p, n, [])
            idx = [md.index("## %d." % i) for i in range(10)]
            self.assertEqual(idx, sorted(idx))
            self.assertIsNone(RF.RE_FAIR.search(md.replace(p["val_block"]["why"], "")))
            self.assertIn("ไม่มี peer", md)
        self.assertIn(RF.AUTO, RF.build_md(p, {}, []))
        out = tempfile.mkdtemp()
        md_p, html_p = RF.write(p, nar(), out, [], 1)
        self.assertTrue(md_p.endswith("TMW_DeepDive_Report_2568-v1.md") and os.path.isfile(html_p))
        # tearsheet panels (owner 27 Nov 2569): html has them, md keeps a pointer, no marker left; the one-pager is written
        md, html = open(md_p, encoding="utf-8").read(), open(html_p, encoding="utf-8").read()
        self.assertNotIn("⟦", md + html)
        # memory.md L17: periods the renderer writes itself (flags, §4 table, CAGR base, CIPA table) carry month ranges
        import re as _re
        rng = _re.compile(r"(FY25\d\d|Q[1-4]/25\d\d) \([ก-๙.]+\d*–[ก-๙.]+\d\d\)")
        for ln in md.splitlines():
            if ln.startswith("- 🚩") or ln.startswith("| FY") or ln.startswith("| Q") or ln.startswith("CAGR"):
                self.assertRegex(ln, rng)
        self.assertEqual(RF.full(p, "Q1-2568"), "Q1/2568 (เม.ย.–มิ.ย.68)")
        self.assertIn("## 10. Appendix — ไฟล์ที่เกี่ยวข้อง", md)                   # owner 27 Nov 2569, report_files.py
        self.assertLess(md.index("## 9."), md.index("## 10. Appendix"))
        self.assertIn("TMW_DeepDive_Report_2568-v1.md", md)
        self.assertIn("TMW_tearsheet_Q4-2568-v1.html", md)
        self.assertIn('<a href="file:///', html)
        for t in ("REVENUE BY SEGMENT", "INVENTORY (แท่ง)", "REVENUE (annual)", "DIVIDEND: EPS vs DPS"):
            self.assertIn(t, html)
        self.assertIn("tearsheet", md)
        self.assertLess(html.index("REVENUE BY SEGMENT"), html.index("INVENTORY (แท่ง)"))
        self.assertLess(html.index("INVENTORY (แท่ง)"), html.index("REVENUE (annual)"))
        self.assertTrue(os.path.isfile(os.path.join(out, "TMW_tearsheet_Q4-2568-v1.html")))
        self.assertEqual(RF.annual_quarter(p), "Q4-2568")
        with self.assertRaises(SystemExit):
            RF.write(p, nar(), out, [], 1)

    @unittest.skipUnless(HAVE_ROOT, "needs thstock_dir / sector_dir")
    def test_deepdive_check_dispatches_to_factory(self):
        import argparse
        import json
        import deepdive as D
        import test_deepdive_factory as T
        sd = T.stock_dir(extra={"phase_lens": "ohm150"})
        (sd / "report" / "TMW_deepdive_narrative.json").write_text(json.dumps({"headline": "x"}, ensure_ascii=False), encoding="utf-8")
        a = argparse.Namespace(stock_dir=str(sd), ticker="TMW", narrative=None, root=None, rebuild=False, peers=None)
        self.assertEqual(D.factory_check(str(sd), a), 1)          # factory rules ran (missing keys), not the hospital check
        self.assertFalse((sd / "report" / "TMW_mda.json").exists())   # memory.md L23


if __name__ == "__main__":
    unittest.main()
