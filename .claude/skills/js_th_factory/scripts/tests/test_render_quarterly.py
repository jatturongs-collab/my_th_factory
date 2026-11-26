"""Tests for render_quarterly.py: narrative check rules, auto placeholders, Markdown/HTML output (synthetic pack)."""
import copy
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import render_quarterly as R  # noqa: E402


def row(i, kind, cur, pq, py, ytd, ytdp, **kw):
    r = {"id": i, "label": i, "kind": kind, "cur": cur, "pq": pq, "py": py, "ytd": ytd, "ytd_py": ytdp, "src": "x"}
    if kind == "pct":
        r.update(yoy_pt=cur - py, qoq_pt=cur - pq, ytd_pt=ytd - ytdp)
    elif kind == "abs":
        r.update(yoy_abs=cur - py, qoq_abs=cur - pq, ytd_abs=ytd - ytdp)
    else:
        r.update(yoy=(cur - py) / abs(py), qoq=(cur - pq) / abs(pq), ytd_yoy=(ytd - ytdp) / abs(ytdp), yoy_abs=cur - py, qoq_abs=cur - pq)
    r.update(kw)
    return r


def src(found, file=None):
    return {"found": found, "docs": [{"file": file}] if found else [], "label": "x", "tier": "T3", "missing_parts": [], "log": []}


PACK = {
    "ticker": "TST", "generated": "2026-11-19T00:00:00", "status": "OK",
    "quarter": {"be": 2569, "ce": 2026, "q": 3, "period": "Q3-2569", "key": "2026Q3"},
    "periods": {"q": "2026Q3", "pq": "2026Q2", "py": "2025Q3", "ytd": "9M2026", "ytd_py": "9M2025"},
    "banner": {"flags": [], "sources": {"fs": src(True, "filings/fs"), "mda": src(True, "filings/mda"),
                                        "slides": src(True, "transcripts/2026-11-15_Oppday_Q3-2569_slides.pdf"),
                                        "transcript": src(True, "transcripts/2026-11-16_Oppday_Q3-2569.md")}},
    "banner_md": "## 1. ความครบของข้อมูล\n",
    "headline": [row("rev", "amt", 1011.10, 780.84, 704.23, 2518.14, 2024.94), row("gpm", "pct", 0.380, 0.272, 0.255, 0.311, 0.240),
                 row("core_np", "amt", 234.37, 113.57, 81.73, 437.82, 207.40), row("one_off", "abs", 0.0, -0.72, 0.0, -0.72, 0.0)],
    "ytd_recon": [{"key": "rev_hosp", "status": "OK"}],
    "seasonality": {"note": "ฤดูกาล: ...", "n": 5},
    "mix": {"rows": [{"id": "sso", "label": "SSO", "cur": 630.01, "pq": 439.61, "py": 302.19, "yoy": 1.0848, "qoq": 0.4331, "share": 0.6231}],
            "sources": {k: {"from": "assumptions", "tier": "T3", "src": "Oppday", "mda_recon": "FAIL"} for k in ("2026Q3", "2026Q2", "2025Q3")},
            "totals": {}, "ladder": [{"period": k, "gpm": 0.3, "sga_pct": 0.1, "core_op_m": 0.2, "core_pbt_m": 0.2, "core_np_m": 0.15}
                                     for k in ("2026Q3", "2026Q2", "2025Q3")]},
    "balance": {"da": [{"q": "2026Q3", "da": 44.26}], "oplev": {}, "dso": {"2026Q3": 43.7, "2026Q2": 39.4, "2025Q3": 30.7},
                "receivables_bs": {"2026Q3": 484.16, "2026Q2": 336.92, "2025Q3": 236.88},
                "cash": {"q": {"cfo": 244.0, "np": 240.23, "cfo_np": 1.0157, "capex": 24.27, "fcf": 219.73},
                         "ytd": {"cfo": 396.77, "np": 444.87, "cfo_np": 0.8919, "capex": 129.05, "fcf": 267.72}},
                "ar": {"method": "notes_q", "file": "n", "over3": {"cur": 110.9, "prior": 74.28},
                       "high_cost": {"cur": 188.37, "prior": 145.74, "src": "n:L346"}},
                "commitments": {"cons": 25.57, "cons_prior": 30.84, "reader": "notes_q", "method": "prose", "src": "n:L877", "items": []}},
    "ops": {"slides": {"file": "s", "charts": []}, "transcript": None},
    "thesis": {"file": "references/thesis.md", "last_updated": "x", "expectations": [],
               "kill_criteria": [{"id": "K1", "what": "a", "criterion": "b", "now": "c", "status": "Watch", "src": "t:L1"},
                                 {"id": "K2", "what": "a", "criterion": "b", "now": "c", "status": "OK", "src": "t:L2"}]},
    "integrity": [{"code": "SIGN_MIXED", "level": "warn", "text": "fin_cost", "src": None}],
}

GOOD = {
    "ticker": "TST", "quarter": "Q3-2569",
    "verdict": "รายได้ 1,011.10 (+43.6% YoY) GPM 38.0% กำไรปกติ 234.37",
    "thesis_check": [{"id": "K1", "status": "Watch", "actual": "SSO 630.01", "src": "slides p.12"},
                     {"id": "K2", "status": "n/a", "actual": "ไม่มีข้อมูลอัตราจ่ายในไตรมาสนี้"}],
    "pl_notes": [{"text": "AdjRW>2 +67% YoY", "src": "filings/2026-11-13_MDA_Q3-2569.txt:L40"}, "SSO สัดส่วน 62.3%"],
    "oppday": {"guidance": [{"text": "อัตรา 12,000 บาท/RW", "src": "transcripts/2026-11-16_Oppday_Q3-2569.md:L120 [00:10:31]"}],
               "metrics": [{"text": "OPD utilization 81.3%", "src": "oppday_2026_Q3_lake.pdf:p7"}]},
    "watchlist": [{"trigger": "SSO ต่อหัว", "threshold": "≤ 1,709 บาท", "why": "K1", "src": "thesis.md:L55"}],
}


class Check(unittest.TestCase):
    def test_clean(self):
        self.assertEqual(R.check(PACK, GOOD), [])

    def test_untraced_number(self):
        n = copy.deepcopy(GOOD)
        n["mix_notes"] = ["SSO โต 99.9% จากผู้ประกันตนใหม่ 4,321 ราย"]
        p = R.check(PACK, n)
        self.assertTrue(any("'99.9%'" in x for x in p))
        self.assertTrue(any("'4,321'" in x for x in p))

    def test_percentage_points(self):
        n = copy.deepcopy(GOOD)
        n["mix_notes"] = ["GPM +12.5 pt YoY"]                    # 0.380 - 0.255 = 12.5 pt
        self.assertEqual(R.check(PACK, n), [])
        n["mix_notes"] = ["GPM +9.9 pt YoY"]
        self.assertTrue(any("'+9.9'" in x for x in R.check(PACK, n)))

    def test_calc_bracket_and_src_pass(self):
        n = copy.deepcopy(GOOD)
        n["mix_notes"] = ["สัดส่วน SSO [คำนวณ: 630.01 / 1,011.10]", {"text": "ผู้ประกันตน 261,880", "src": "slides p.10"}]
        self.assertEqual(R.check(PACK, n), [])

    def test_every_kill_criterion_judged(self):
        n = copy.deepcopy(GOOD)
        n["thesis_check"] = n["thesis_check"][:1]
        self.assertTrue(any("K2 not judged" in x for x in R.check(PACK, n)))

    def test_kill_needs_actual_and_src(self):
        n = copy.deepcopy(GOOD)
        n["thesis_check"][0] = {"id": "K1", "status": "Watch"}
        self.assertTrue(any("K1: needs" in x for x in R.check(PACK, n)))

    def test_oppday_src_must_be_this_quarter(self):
        n = copy.deepcopy(GOOD)
        n["oppday"]["qa"] = [{"text": "x", "src": "transcripts/2026-08-17_Oppday_Q2-2569.md:L5"}]
        self.assertTrue(any("not this quarter's Oppday" in x for x in R.check(PACK, n)))

    def test_oppday_items_rejected_when_missing(self):
        pk = copy.deepcopy(PACK)
        pk["banner"]["sources"]["slides"] = src(False)
        pk["banner"]["sources"]["transcript"] = src(False)
        p = R.check(pk, GOOD)
        self.assertTrue(any("none in the lake" in x for x in p))

    def test_quarter_and_watchlist(self):
        n = copy.deepcopy(GOOD)
        n["quarter"] = "Q2-2569"
        n["watchlist"] = [{"trigger": "x"}]
        p = R.check(PACK, n)
        self.assertTrue(any("quarter must be" in x for x in p))
        self.assertTrue(any("watchlist[0]" in x for x in p))

    def test_control_chars(self):
        n = copy.deepcopy(GOOD)
        n["pl_notes"] = ["filings\x82026"]
        self.assertTrue(any("control characters" in x for x in R.check(PACK, n)))


class Render(unittest.TestCase):
    def test_auto_is_labelled(self):
        nar = R.auto_narrative(PACK)
        md = R.build_md(PACK, nar)
        self.assertIn(R.AUTO, md)
        self.assertIn("ยังไม่ประเมิน", md)
        for h in ("## 2.", "## 3.", "## 4.", "## 5.", "## 6.", "## 7."):
            self.assertIn(h, md)
        self.assertIn("Δ -0.72", md)                   # abs row shows a change, not a %

    def test_tier2_label_and_html(self):
        md = R.build_md(PACK, GOOD)
        self.assertNotIn(R.AUTO, md)
        self.assertIn("ผู้บริหารกล่าว — Tier 2", md)
        h = R.md_to_html(md, "TST Q3-2569")
        self.assertIn("<table>", h)
        self.assertIn("prefers-color-scheme:dark", h)
        self.assertIn('class="r"', h)
        self.assertIn("tr.sel", h)                        # click-to-highlight rows + zebra stripes
        self.assertIn("nth-child(even)", h)

    def test_yoy_row_has_no_raw_entity(self):
        h = R.md_to_html("\n".join(["| x | Q1 |", "|---|---:|", "| รายได้ | 1 |", "| &nbsp;&nbsp;YoY | +2.0% |"]), "t")
        self.assertNotIn("&amp;nbsp;", h)
        self.assertIn('<tr class="yoy">', h)

    def test_topics_section(self):
        pk = copy.deepcopy(PACK)
        cell = lambda v, yoy=None: {"v": v, "yoy": yoy, "derived": False, "src": "d p.20"}
        gap = {"v": None, "why": "deck Q4 has no page"}
        pk["oppday_topics"] = {
            "quarters": ["2026Q2", "2026Q3"], "missing": [], "checks": [], "checks_n": 3, "sources": {"by_hospital": ["d p.20"]},
            "hospitals": {"omnoi": "อ้อมน้อย"},
            "by_hospital": {"omnoi": {k: [cell(10.0), cell(12.0, 0.2)] for k in ("rev", "gp", "sga", "ebitda", "np")}},
            "by_operation": {"sso": [gap, cell(196.6, 0.12)]},
            "ops": {"occupancy_pct": [cell(40.04), cell(51.81, 1.5)]},
            "centre_bands": {"quarters": ["2026Q3"], "bands": {"คลินิกมะเร็ง": {"2026Q3": "down >30%"}},
                             "status": ["owner to check"], "src": ["d p.13"]}}
        md = R.build_md(pk, GOOD)
        for s in ("### 6.1", "### 6.2", "### 6.3", "### 6.4", "### 6.7", "▼ >30%", "+20.0%", "+1.50 pt", "deck Q4 has no page"):
            self.assertIn(s, md)

    def test_topic_notes_need_src(self):
        n = copy.deepcopy(GOOD)
        n["oppday"]["topics"] = {"6.2": [{"text": "อ้อมน้อยโต"}], "6.9": []}
        P = R.check(PACK, n)
        self.assertTrue(any("oppday.topics.6.2[0]: needs src" in p for p in P))
        self.assertTrue(any("unknown key '6.9'" in p for p in P))

    def test_next_version(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            Path(a, "TST_Quarterly_Report_Q3-2569-v1.md").write_text("x")
            Path(b, "TST_Quarterly_Report_Q3-2569-v3.md").write_text("x")
            self.assertEqual(R.next_version([a, b], "TST_Quarterly_Report_Q3-2569"), 4)


if __name__ == "__main__":
    unittest.main()
