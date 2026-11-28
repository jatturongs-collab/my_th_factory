import csv
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sector_paper as S  # noqa: E402

MONTHS = ["%d-%02d" % (y, m) for y in (2024, 2025) for m in range(1, 13) if (y, m) <= (2025, 10)]


def moc_rows(code, val=lambda mo: 1000.0, qty=lambda mo: 100.0, extra=()):
    rows = []
    for mo in MONTHS:
        y, m = map(int, mo.split("-"))
        rows.append({"code": code, "year": y, "month": m, "country": "World", "value_thb": val(mo), "qty": qty(mo), "unit": "KGM"})
        for c, share in extra:
            rows.append({"code": code, "year": y, "month": m, "country": c, "value_thb": val(mo) * share, "qty": qty(mo) * share,
                         "unit": "KGM"})
    return rows


def write_lake(d, oie_to="2025-09", moc_prefix="2025-10-31"):
    d = Path(d)
    for flow, code in [("import", c) for c in S.PRICE_CODES + ("481910",)] + [("export", "481910")]:
        rows = moc_rows(code, extra=(("มาเลเซีย", 0.6), ("เวียดนาม", 0.4)))
        (d / ("%s_MOC_%s-hs%s-monthly-2021-2026.json" % (moc_prefix, flow, code))).write_text(json.dumps(rows), encoding="utf-8")
    cols = ["year_month", "isic_code", "mpi_index", "production_tons", "domestic_sales_tons", "cap_util_pct", "level",
            "tsic_code", "product_code", "product", "capacity_tons"]
    with (d / ("%s_OIE_isic-1701-1702-monthly-2021-2026.csv" % oie_to.replace("-09", "-09-30"))).open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for mo in MONTHS:
            if mo > oie_to:
                continue
            g = 1.1 if mo >= "2025" else 1.0
            w.writerow([mo, "1701", 100 * g, 0, 0, 80 * g, "isic", "", "", "all", 0])
            w.writerow([mo, "1701", 0, 900 * g, 800, 90, "product", "17012", "020", "kraft paper", 1000])
            w.writerow([mo, "1702", 90 * g, 0, 0, 60, "isic", "", "", "all", 0])
            w.writerow([mo, "1702", 0, 500 * g, 400 * g, 50, "product", "17020", "020", "corrugated boxes", 1000])
            w.writerow([mo, "1702", 0, 300, 250, 40, "product", "17020", "010", "corrugated board", 1000])


def fin():
    f = {}
    for y in (2024, 2025):
        for q in (1, 2, 3, 4):
            if (y, q) > (2025, 3):
                continue
            g = 1.2 if y == 2025 else 1.0
            f["C|rev_sales|%dQ%d" % (y, q)] = {"v": 100.0 * g, "src": "fs"}
            f["C|cogs|%dQ%d" % (y, q)] = {"v": -80.0, "src": "fs"}
    f["C|rev_sales|FY2024"] = {"v": 400.0, "src": "fs"}
    f["C|cogs|FY2024"] = {"v": -320.0, "src": "fs"}
    return {"facts": f}


class Build(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        write_lake(self.tmp.name)
        self.d = S.build("UTP", fin(), folder=self.tmp.name, today=date(2025, 11, 29), table={})

    def tearDown(self):
        self.tmp.cleanup()

    def test_only_owner_stocks(self):
        with self.assertRaises(SystemExit):
            S.build("TMW", fin(), folder=self.tmp.name)
        self.assertIsNone(S.for_report("TMW", fin(), None, "Q", folder=self.tmp.name, save=False))

    def test_newest_file_by_date_prefix(self):
        old = Path(self.tmp.name) / "2025-09-30_MOC_import-hs470710-monthly-2021-2026.json"
        old.write_text("[]", encoding="utf-8")
        self.assertEqual(S.moc_file(self.tmp.name, "import", "470710").name[:10], "2025-10-31")

    def test_quarters_need_three_months_and_last_reported(self):
        self.assertEqual(self.d["last_reported"], "Q3-2568")
        self.assertEqual(self.d["open_q"], "Q4-2568")
        self.assertEqual(self.d["fy_last"], "FY-2567")
        self.assertAlmostEqual(self.d["q"]["imp_470710_kt"]["Q3-2568"]["v"], 3 * 100 / 1e6)   # kg -> kt
        self.assertEqual(self.d["open"]["imp_470710_kt"]["q"]["months"], ["2025-10"])          # open quarter: Oct only
        self.assertEqual(self.d["open"]["box_prod"]["q"]["months"], [])                         # OIE has no Oct yet

    def test_price_is_volume_weighted(self):
        data = {"kind": "price", "unit": "THB/kg", "months": {"2025-01": (100.0, 10.0), "2025-02": (300.0, 10.0), "2025-03": (10.0, 1.0)}}
        p = S.series_periods("UTP", data, {})
        self.assertAlmostEqual(p["Q"]["Q1-2568"]["v"], 410 / 21)                               # not mean(10, 30, 10)

    def test_cap_util_ratio_and_pt_change(self):
        self.assertAlmostEqual(self.d["q"]["cu_kraft"]["Q1-2568"]["v"], 99.0)                  # 990 / 1000
        self.assertAlmostEqual(self.d["q"]["cu_kraft"]["Q1-2568"]["chg"], 9.0)                 # pt, not %
        self.assertAlmostEqual(self.d["q"]["cu_1701"]["Q1-2568"]["v"], 88.0)                   # mean of OIE's monthly
        self.assertAlmostEqual(self.d["q"]["box_prod"]["Q1-2568"]["chg"], 10.0)                # +10% YoY

    def test_company_and_direction_hits(self):
        c = self.d["company"]["q"]["Q1-2568"]
        self.assertAlmostEqual(c["gp"], 40.0)
        self.assertAlmostEqual(c["rev_chg"], 20.0)
        self.assertAlmostEqual(c["gpm_chg"], 13.3333333, 5)
        self.assertEqual(self.d["hits"]["box_prod"], {"n": 3, "hits": 3, "first": "Q1-2568", "last": "Q3-2568"})

    def test_country_ranking(self):
        t = self.d["compete"]["480519"]["q"]
        self.assertEqual([r["country"] for r in t["rows"]], ["มาเลเซีย", "เวียดนาม"])
        self.assertAlmostEqual(t["rows"][0]["share"], 60.0)

    def test_stale_flags(self):
        self.assertEqual(self.d["stale"], [])
        d = S.build("UTP", fin(), folder=self.tmp.name, today=date(2026, 1, 5), table={})
        self.assertEqual(sorted(s["code"] for s in d["stale"]), ["MOC_STALE", "OIE_STALE"])

    def test_missing_files_flagged(self):
        with tempfile.TemporaryDirectory() as empty:
            d = S.build("UTP", fin(), folder=empty, today=date(2025, 11, 29), table={})
        self.assertIn("OIE isic-1701-1702", d["missing"])
        self.assertTrue(any("SECTOR_MISSING" in x for x in S.flags_md(d)))

    def test_markdown_names_files_and_tier(self):
        md = S.render(self.d)
        self.assertIn("Tier 3", md)
        self.assertIn("2025-10-31_MOC_import-hs480519-monthly-2021-2026.json", md)
        self.assertIn("2025-09-30_OIE_isic-1701-1702-monthly-2021-2026.csv", md)
        self.assertNotIn(".card.md", md)

    def test_numbers_for_checks(self):
        amts, pcts = S.numbers(self.d)
        self.assertTrue(any(abs(p - 10.0) < 1e-9 for p in pcts))       # box production YoY
        self.assertTrue(any(abs(p - 99.0) < 1e-9 for p in pcts))       # cap util value counts as %
        self.assertTrue(any(abs(a - 10.0) < 1e-9 for a in amts))       # price 1000 / 100 THB/kg


class Wiring(unittest.TestCase):
    def test_sector_folder_exclude(self):
        import deepdive_factory as DF
        with tempfile.TemporaryDirectory() as lake:
            d = Path(lake) / "etc" / "sectors" / "Paper-packaging"
            (d / "moc").mkdir(parents=True)
            (d / "utp").mkdir()
            (d / "moc" / "a.card.md").write_text("x", encoding="utf-8")
            (d / "utp" / "b.card.md").write_text("x", encoding="utf-8")
            out = DF.sectors({"sectors": [{"name": "Paper-packaging", "exclude": ["utp"]}]}, lake)
            self.assertEqual(out["folders"][0]["files"], 1)
            self.assertEqual([Path(c).name for c in out["folders"][0]["cards"]], ["a.card.md"])
            plain = DF.sectors({"sectors": ["Paper-packaging"]}, lake)          # TMW-style entry: unchanged
            self.assertEqual(plain["folders"][0]["files"], 2)

    def test_appendix_lists_sector_files(self):
        import report_files as RF
        sec = {"file": "D:/x/UTP_sector_Q3-2569.md", "folder": "D:/lake/moc", "files": {"oie": "2025-09-30_OIE_x.csv"}}
        txt = " ".join(str(r) for r in RF.rows("UTP", "quarterly", "UTP_x", quarter="Q3-2569", sector=sec))
        self.assertIn("UTP_sector_Q3-2569.md", txt)
        self.assertIn("2025-09-30_OIE_x.csv", txt)
        self.assertNotIn("sector_paper", " ".join(str(r) for r in RF.rows("TMW", "quarterly", "TMW_x", quarter="Q2-2569")))


if __name__ == "__main__":
    unittest.main()
