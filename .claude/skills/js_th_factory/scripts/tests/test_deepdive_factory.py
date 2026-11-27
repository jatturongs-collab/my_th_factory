"""S2 for factory stocks: deepdive.py data -> deepdive_factory (synthetic TMW-shaped data, no work folder needed),
plus preflight 4 VALUATION (memory.md L20) and 8 ORIGIN in factory mode."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("AI_ROOT", r"C:\ai")          # snapshot.py stops without it; only its helpers are used here
HAVE_ROOT = os.path.isdir(os.path.join(os.environ["AI_ROOT"], "data")) and os.path.isdir(os.path.join(os.environ["AI_ROOT"], "Thstock"))

if HAVE_ROOT:
    import deepdive as D  # noqa: E402
    import deepdive_factory as DF  # noqa: E402
import preflight as P  # noqa: E402

FY = {2021: 1.0, 2022: 1.1, 2023: 1.2, 2024: 1.3, 2025: 1.4}
QS = ["2024Q3", "2024Q4", "2025Q1", "2025Q2", "2025Q3", "2025Q4", "2026Q1", "2026Q2"]


def facts_for(per, k):
    rev = 1000.0 * k
    return {"rev_sales": rev, "cogs": -0.8 * rev, "selling": -0.03 * rev, "admin": -0.05 * rev, "total_rev": rev * 1.01,
            "pbt": 0.13 * rev, "tax": -0.01 * rev, "np": 0.12 * rev, "np_owners": 0.12 * rev, "core_np": 0.115 * rev,
            "cf_da": -0.07 * rev, "cfo": 0.15 * rev, "capex_ppe": -0.09 * rev, "capex_payable": 50.0, "div_paid": -0.04 * rev,
            "total_assets": 3000.0 * k, "total_liab": 800.0 * k, "total_equity": 2200.0 * k, "cash": 500.0 * k,
            "seg1_rev": 0.4 * rev, "seg1_gp": 0.06 * rev, "seg2_rev": 0.6 * rev, "seg2_gp": 0.14 * rev,
            "rev_dom": 0.75 * rev, "rev_exp": 0.25 * rev, "exp_rm": 0.4 * rev, "exp_staff": 0.2 * rev,
            "inv_total": 300.0 * k, "inventory": 300.0 * k, "inv_rm": 100.0 * k, "inv_wip": 100.0 * k, "inv_fg": 100.0 * k}


def stock_dir(extractor="extract_fs_lake.py", approved=False, extra=None, mda_extra=""):
    root = Path(tempfile.mkdtemp())
    sd = root / "TMW"
    (sd / "report").mkdir(parents=True)
    (sd / "md" / "analyst_notes").mkdir(parents=True)
    (sd / "md" / "analyst_notes" / "guru_ohm150__2026-11-26_GURU_ohm150-thaivi.md").write_text("# note\n", encoding="utf-8")
    (sd / "md" / "raw").mkdir(parents=True)
    (sd / "md" / "raw" / "combined_mda_all.md").write_text(
        "# DOCUMENT: MDA_Q2\nอัตราการใช้กำลังการผลิต 75% ในไตรมาส 2\nอัตรากำไรขั้นต้นต่อรายได้ 20.5%\nจำนวนเตียง 200 เตียง\n" + mda_extra,
        encoding="utf-8")
    f = {}
    for y, k in FY.items():
        for key, v in facts_for("FY%d" % y, k).items():
            f["C|%s|FY%d" % (key, y)] = {"v": v, "src": "test FY%d" % y}
    for i, q in enumerate(QS):
        for key, v in facts_for(q, 0.25 + 0.01 * i).items():
            f["C|%s|%s" % (key, q)] = {"v": v, "src": "test %s" % q}
    fin = {"ticker": "TMW", "extractor": extractor, "years": sorted(FY), "quarters": QS, "facts": f,
           "segments": {"seg1": "ส่วนงานผลิตและจำหน่ายผลิตภัณฑ์พลาสติก", "seg2": "ส่วนงานผลิตและจำหน่ายผลิตภัณฑ์แมกนีเซียม"}}
    asm = {"company": {"name_th": "ทดสอบ"}, "sector": "factory" if extractor == "extract_fs_lake.py" else None,
           "industry": "ชิ้นส่วน", "market": {"price": 50.0, "shares_mn": 40.0, "as_of": "2026-11-01", "dps_last_fy": 4.0},
           "valuation": {"approved": approved, "forecast": {"fy1": {"np": None}}}}
    asm.update(extra or {})
    (sd / "report" / "TMW_financials.json").write_text(json.dumps(fin, ensure_ascii=False), encoding="utf-8")
    (sd / "report" / "TMW_assumptions.json").write_text(json.dumps(asm, ensure_ascii=False), encoding="utf-8")
    return sd


@unittest.skipUnless(HAVE_ROOT, "AI_ROOT (C:\\ai) not here")
class FactoryPack(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sd = stock_dir()
        lake = Path(tempfile.mkdtemp())
        DF.lake_dir = lambda: lake                        # no real lake in unit tests
        cls.p = DF.build_pack(str(cls.sd), "TMW")
        cls.dg = DF.digest(cls.p)

    def test_dispatch(self):
        self.assertIs(D.factory_stock(str(self.sd), "TMW"), DF)
        self.assertIsNone(D.factory_stock(str(stock_dir(extractor="extract_financials.py")), "TMW"))

    def test_hospital_extractor_refused(self):
        with self.assertRaises(SystemExit):
            DF.build_pack(str(stock_dir(extractor="extract_financials.py")), "TMW")

    def test_no_mda_json_written(self):
        self.assertFalse((self.sd / "report" / "TMW_mda.json").exists())    # the hospital MD&A extractor never runs

    def test_fiscal_labels(self):                         # memory.md L17
        self.assertEqual(self.p["labels"]["FY2025"], "FY2568 (เม.ย.68–มี.ค.69)")
        self.assertEqual(self.p["labels"]["6M2026"], "6M/2569 (เม.ย.–ก.ย.69)")
        self.assertIn("FY2568 (เม.ย.68–มี.ค.69)", self.dg)

    def test_valuation_not_without_approval(self):        # memory.md L20
        vb = self.p["val_block"]
        self.assertFalse(vb["ok"])
        self.assertNotIn("scenarios", vb)
        m = self.p["multiples"]
        ttm = sum(0.115 * 1000 * (0.25 + 0.01 * i) for i in range(4, 8))
        self.assertAlmostEqual(m["pe_core_ttm"], 50.0 * 40.0 / ttm)
        self.assertAlmostEqual(m["div_yield"], 4.0 / 50.0)
        self.assertNotIn("VAL SCENARIOS", self.dg)

    def test_no_phase_or_score_without_owner(self):
        self.assertEqual(self.p["lifecycle"]["phase"], DF.PENDING_PHASE)
        self.assertEqual(self.p["lifecycle_pop"]["phase"], DF.PENDING_PHASE)
        self.assertIsNone(self.p["scorecard"]["score"])
        for word in ("Harvest", "Investment", "Saturation", "QUALITY SCORE"):
            self.assertNotIn(word, self.dg)

    def test_no_hospital_material(self):
        for word in ("เตียง", "Category", "SSO", "Hospital", "คุณ Pop", "ผู้ป่วย"):
            self.assertNotIn(word, self.dg)
        self.assertEqual(self.p["peers"], [])
        self.assertIn("ยังไม่เลือก peer", self.dg)

    def test_segments_and_checks(self):
        seg = {r["id"]: r for r in self.p["segments"]}
        self.assertAlmostEqual(seg["seg2"]["share"]["FY2025"], 0.6)
        self.assertAlmostEqual(seg["seg1"]["gpm"]["FY2025"], 0.15)
        self.assertEqual(seg["seg1"]["label"], "ผลิตภัณฑ์พลาสติก")
        self.assertTrue(all(c["ok"] for c in self.p["checks"]), [c for c in self.p["checks"] if not c["ok"]])

    def test_capex_cash_only_and_payout_cash(self):       # memory.md L19
        L = self.p["lines"]["FY2025"]
        self.assertAlmostEqual(L["capex"], 0.09 * 1400)
        self.assertAlmostEqual(L["payout_cash"], 0.04 / 0.12)

    def test_trend_base_three_years_no_skip(self):
        self.assertEqual(self.p["trend_base"], "FY2022")

    def test_guru_name_and_capacity(self):
        self.assertEqual(self.p["analyst_notes"]["notes"][0]["who"], "ohm150")
        caps = [h["text"] for h in self.p["cap_candidates"]]
        self.assertTrue(any("กำลังการผลิต" in t for t in caps))
        self.assertFalse(any("ขั้นต้นต่อ" in t for t in caps))   # 'ต้นต่อ' folds like 'ตันต่อ' - not a capacity line



OWNER = {"sectors": [{"name": "Digital-camera", "role": "main", "note": "กล้อง"}, {"name": "Auto-part", "role": "minor"}],
         "peers": [], "peers_note": "ไม่มี peer (เจ้าของ 27 พ.ย. 2569)", "trend_base": "FY2021", "phase_lens": "ohm150",
         "watch_names": ["CANON", "DJI"], "raw_materials": ["แมกนีเซียม"]}
MDA_MORE = ("รายได้จากผลิตภัณฑ์แมกนีเซียมจำนวน 600 ล้านบาท\n"
            "ราคาแมกนีเซียมปรับเพิ่มขึ้น 12% ส่งผลต่อต้นทุน\n"
            "ลูกค้าหลัก ได้แก่ ผู้ผลิตกล้อง\n"
            "ลูกค้าในกลุ่ม Canon และ Sony\n")


@unittest.skipUnless(HAVE_ROOT, r"AI_ROOT (C:\ai) not here")
class OwnerDecisions(unittest.TestCase):
    """owner 27 Nov 2569 (references/factory_playbook.md): priorities 1-5, guru instead of K. Pop phase, no peers"""
    @classmethod
    def setUpClass(cls):
        cls.sd = stock_dir(extra=OWNER, mda_extra=MDA_MORE)
        lake = Path(tempfile.mkdtemp())
        (lake / "etc" / "sectors" / "Digital-camera" / "cipa").mkdir(parents=True)
        (lake / "etc" / "sectors" / "Digital-camera" / "cipa" / "cipa_monthly.csv").write_text("x", encoding="utf-8")
        (lake / "etc" / "sectors" / "Auto-part").mkdir(parents=True)
        (lake / "etc" / "sectors" / "Auto-part" / "a.card.md").write_text("x", encoding="utf-8")
        lead = {"ticker": "TMW", "segment": "seg2", "n": 7, "hits": 5, "beta": 0.7,
                "backtest": [{"q": "Q1-2569", "seg_yoy": -5.7, "cipa_yoy": -9.7}, {"q": "Q4-2566", "seg_yoy": 35.0, "cipa_yoy": None}],
                "nowcast": {"quarter": "Q3-2569", "series": [{"name": "ILC", "months": ["2026-10"], "yoy": -3.0}]},
                "hypotheses": [{"q": "Q3-2569", "seg": 589.7}]}
        (cls.sd / "report" / "TMW_leading_Q2-2569.json").write_text(json.dumps(lead, ensure_ascii=False), encoding="utf-8")
        DF.lake_dir = lambda: lake
        cls.p = DF.build_pack(str(cls.sd), "TMW")
        cls.dg = DF.digest(cls.p)

    def test_priority_order(self):
        idx = [self.dg.index("PRIORITY %d" % i) for i in range(1, 6)]
        self.assertEqual(idx, sorted(idx))
        self.assertIn("factory_playbook.md", self.dg)

    def test_top_segment_by_gross_profit(self):           # profit contribution, not the highest margin
        self.assertEqual(self.p["top_segment"], "seg2")
        seg = {r["id"]: r for r in self.p["segments"]}
        self.assertAlmostEqual(seg["seg2"]["gp_share"]["FY2025"], 0.14 / 0.20)
        self.assertIn("seg2 ผลิตภัณฑ์แมกนีเซียม  ← กำไรขั้นต้นมากที่สุด", self.dg)

    def test_leading_indicator_without_default_scenarios(self):
        ld = self.p["leading"]
        self.assertEqual((ld["n"], ld["hits"], ld["segment"]), (7, 5, "seg2"))
        self.assertEqual(ld["pairs"], [{"q": "Q1-2569", "seg_yoy": -5.7, "cipa_yoy": -9.7}])
        self.assertNotIn("hypotheses", ld)
        self.assertNotIn("589.7", self.dg)
        self.assertIn("nowcast Q3-2569: ILC -3.0%", self.dg)

    def test_guru_replaces_kpop_phase(self):
        self.assertIn("ohm150", self.p["lifecycle"]["phase"])
        self.assertNotEqual(self.p["lifecycle"]["phase"], DF.PENDING_PHASE)
        self.assertIn("ใช้แทนเกณฑ์ phase", self.dg)
        self.assertIsNone(self.p["scorecard"]["score"])

    def test_no_peers_and_sectors_with_role(self):
        self.assertIn("PEERS: ไม่มี peer (เจ้าของ 27 พ.ย. 2569)", self.dg)
        self.assertIn("SECTOR Digital-camera [main]", self.dg)
        self.assertIn("SECTOR Auto-part [minor]", self.dg)
        self.assertEqual(self.p["sector"]["chosen"], ["Digital-camera", "Auto-part"])

    def test_trend_base_from_owner(self):
        self.assertEqual(self.p["trend_base"], "FY2021")

    def test_raw_material_lines_need_price_or_cost(self):
        raw = [h["text"] for h in self.p["raw_candidates"]]
        self.assertTrue(any("ราคาแมกนีเซียม" in t for t in raw))
        self.assertFalse(any(t.startswith("รายได้จากผลิตภัณฑ์แมกนีเซียม") for t in raw))

    def test_customer_brand_lines_first(self):
        w = [h["text"] for h in self.p["watch_candidates"]]
        self.assertEqual(w[0], "ลูกค้าในกลุ่ม Canon และ Sony")
        self.assertIn("ลูกค้าหลัก ได้แก่ ผู้ผลิตกล้อง", w)          # no digit needed for a customer line


class PreflightFactory(unittest.TestCase):
    def ctx(self, approved=False, files=None):
        rep = Path(tempfile.mkdtemp())
        (rep / "TMW_financials.json").write_text(json.dumps({"extractor": "extract_fs_lake.py"}), encoding="utf-8")
        for n, txt in (files or {}).items():
            (rep / n).write_text(txt, encoding="utf-8")
        return {"rep": rep, "asm": {"sector": "factory", "valuation": {"approved": approved}}}

    def test_valuation_clean_passes(self):
        self.assertEqual(P.c4_valuation("TMW", "2026Q2", self.ctx()), [])

    def test_valuation_scenarios_fail(self):
        c = self.ctx(files={"TMW_deepdive_data.json": json.dumps({"val_block": {"ok": True, "scenarios": [1]}})})
        self.assertTrue(any("L20" in x for x in P.c4_valuation("TMW", "2026Q2", c)))

    def test_valuation_fair_value_in_narrative_fails(self):
        c = self.ctx(files={"TMW_quarterly_narrative_Q2-2569.json": json.dumps({"x": "มูลค่าเหมาะสม 70 บาท"}, ensure_ascii=False)})
        out = P.c4_valuation("TMW", "2026Q2", c)
        self.assertTrue(out and "มูลค่าเหมาะสม" in out[0])

    def test_valuation_approved_uses_generic_checks(self):
        self.assertEqual(P.c4_valuation("TMW", "2026Q2", self.ctx(approved=True)),
                         ["no valuation.forecast.fy1.np in assumptions"])

    def test_origin_patterns(self):
        reps = Path(tempfile.mkdtemp())
        (reps / "TMW").mkdir()
        for n in ("TMW_kill_criteria.json", "TMW_finance_model_v2.xlsx", "TMW_SSO_insured_by_hospital_v3.xlsx", "preflight_Q2-2569.md"):
            (reps / "TMW" / n).write_text("x", encoding="utf-8")
        old = P.REPORTS
        P.REPORTS = reps
        try:
            out = P.c8_origin("TMW", "2026Q2", self.ctx())
            hosp = P.c8_origin("TMW", "2026Q2", {"rep": Path(tempfile.mkdtemp()), "asm": {}})
        finally:
            P.REPORTS = old
        self.assertEqual(len(out), 1)
        self.assertIn("SSO_insured", out[0])                 # hospital-only pattern is not accepted for a factory
        self.assertFalse(any("SSO" in x for x in hosp))      # hospital mode unchanged
        self.assertFalse(any("kill_criteria" in x for x in hosp + out))   # thesis_kpi.py output, both modes


if __name__ == "__main__":
    unittest.main()
