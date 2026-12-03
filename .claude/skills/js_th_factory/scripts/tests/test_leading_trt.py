"""leading_trt.py (owner 3 Dec 2569): MOC 8-digit transformer exports, total only when complete, PPI, 59-2 (PDP dropped) (L24/L40)."""
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import leading_trt as LR  # noqa: E402
from test_leading_tog import write_csv, months  # noqa: E402

CODES = ["85042100", "85042200", "85042300", "85043300", "85043400"]


def fin_seg2(values):
    return {"facts": {"C|seg2_rev|%s" % k: {"v": v, "src": "notes:L1"} for k, v in values.items()}}


class Build(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = self.dir = Path(self.tmp.name)
        ms = months(2025, 1, 21)                                   # Jan 2025 .. Sep 2026
        up = lambda m, v: v * (1.2 if m >= "2026-07" else 1.0)
        for c in CODES:
            rows = [(m, "0", up(m, 100e6)) for m in ms]
            if c == "85042300":
                rows += [(m, "842", up(m, 40e6)) for m in ms] + [(m, "702", 10e6) for m in ms]
            write_csv(d / ("2026-09-30_LEADING_customs-hs%s.csv" % c), c, rows)
        (d / "2026-10-01_LEADING_fred-ppi-transformer.csv").write_text(
            "month,value\n" + "".join("%s,%s\n" % (m, 300.0 if m < "2026-01" else 330.0) for m in ms), encoding="utf-8")
        (d / "2026-12-03_LEADING_aiomax-insider-59-2.csv").write_text(
            "trade_date,person,action,shares,price\n2026-09-10,A,buy,1000,13\n2026-07-22,B,transfer,500,4.9\n"
            "2026-10-07,C,sell,200,12.9\n", encoding="utf-8")
        self.fin = fin_seg2({"2025Q3": 100.0, "2026Q3": 150.0})

    def tearDown(self):
        self.tmp.cleanup()

    def b(self):
        return LR.build("TRT", self.fin, "Q3-2569", fdir=self.dir, today=date(2026, 10, 15))

    def test_total_yoy_destinations_backtest(self):
        d = self.b()
        tot = {r["q"]: r for r in d["series"]["total"]["rows"]}
        self.assertAlmostEqual(tot["Q3-2569"]["value"], 5 * 3 * 120e6, places=0)
        self.assertAlmostEqual(tot["Q3-2569"]["yoy"], 20.0, places=6)
        us = d["destinations"]["rows"][0]
        self.assertEqual(us["code"], "842")
        self.assertAlmostEqual(us["share"], 40.0, places=6)         # 48 / 120
        bt = {r["q"]: r for r in d["backtest"]}
        self.assertAlmostEqual(bt["Q3-2569"]["seg_yoy"], 50.0, places=6)
        self.assertEqual(d["n"], 1)
        self.assertEqual(d["lead_name"], LR.LEAD_NAME)

    def test_ppi_quarter_average_and_insider_by_quarter(self):
        d = self.b()
        p = {r["q"]: r for r in d["ppi"]["rows"]}
        self.assertAlmostEqual(p["Q3-2569"]["yoy"], 10.0, places=6)
        ins = {r["q"]: r for r in d["insider"]["rows"]}
        self.assertEqual((ins["Q3-2569"]["buy"], ins["Q3-2569"]["transfer"]), (1000.0, 500.0))
        self.assertEqual(ins["Q4-2569"]["sell"], 200.0)
        self.assertFalse(any("PDP" in m for m in d["missing"]))

    def test_no_total_when_a_code_is_missing_and_no_labels(self):
        (self.dir / "2026-09-30_LEADING_customs-hs85042100.csv").unlink()
        d = self.b()
        self.assertNotIn("total", d["series"])
        self.assertEqual(d["n"], 0)
        self.assertTrue(any("85042100" in m for m in d["missing"]))
        text = LR.render(d)
        for word in ("BULLISH", "BEARISH"):
            self.assertNotIn(word, text)

    def test_other_tickers_stop(self):
        with self.assertRaises(SystemExit):
            LR.build("TOG", self.fin, "Q3-2569", fdir=self.dir)
        self.assertIsNone(LR.for_report("HTECH", self.fin, "Q3-2569", save=False))


if __name__ == "__main__":
    unittest.main()


class FlowAndDates(unittest.TestCase):
    """bot files 3 Dec 2569: IMPORT rows in the same file; FRED months as YYYY-MM-DD"""
    def test_import_rows_ignored_and_fred_dates(self):
        import leading_tog as LT
        d = Path(tempfile.mkdtemp())
        f = d / "x.csv"
        f.write_text("month,hs_code,hs_level,flow,partner_code,value_usd,value_thb,source\n"
                     "2026-07,85042100,8,EXPORT,0,1,100,MOC\n2026-07,85042100,8,IMPORT,0,1,999,MOC\n", encoding="utf-8")
        self.assertEqual(LT.by_partner(f)["0"]["2026-07"], 100.0)
        g = d / "p.csv"
        g.write_text("month,value\n2026-07-01,1\n2026-08-01,2\n2026-09-01,3\n", encoding="utf-8")
        self.assertEqual(sorted(LR._monthly(g)), ["2026-07", "2026-08", "2026-09"])
