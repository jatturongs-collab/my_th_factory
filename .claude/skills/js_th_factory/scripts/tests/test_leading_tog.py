"""leading_tog.py (owner 1 Dec 2569): MOC 8-digit only, destinations, glass-lens small base, no labels (L24/L40)."""
import csv
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import leading_tog as LT  # noqa: E402

COLS = ["month", "hs_code", "hs_level", "flow", "partner_code", "value_usd", "value_thb", "quantity", "qty_unit",
        "source", "source_url", "fetched_at"]


def write_csv(path, code, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(COLS)
        for month, partner, thb in rows:
            w.writerow([month, code, 8, "EXPORT", partner, "", thb, "", "", "MOC", "https://x", "2026-12-01T00:00:00"])


def months(y0, m0, n):
    out = []
    y, m = y0, m0
    for _ in range(n):
        out.append("%d-%02d" % (y, m))
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return out


def fin_with_segment(values):
    """values: {'2026Q3': mn, ...} -> financials.json shape"""
    return {"facts": {"C|seg1_rev|%s" % k: {"v": v, "src": "notes:L1"} for k, v in values.items()}}


class Build(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        ms = months(2025, 1, 21)                       # Jan 2025 .. Sep 2026
        plastic = [(m, "0", 3000e6) for m in ms] + [(m, "842", 500e6) for m in ms] + [(m, "124", 100e6) for m in ms]
        plastic = [(m, p, v * (1.1 if m >= "2026-07" else 1.0)) for m, p, v in plastic]
        write_csv(d / "2026-09-30_LEADING_customs-hs90015000.csv", "90015000", plastic)
        write_csv(d / "2026-09-30_LEADING_customs-hs90014000.csv", "90014000", [(m, "0", 50000.0) for m in ms])
        self.dir = d
        self.fin = fin_with_segment({"2025Q3": 750.0, "2026Q3": 780.0, "2026Q2": 750.0, "2025Q2": 780.0})

    def tearDown(self):
        self.tmp.cleanup()

    def test_yoy_destinations_and_ratio(self):
        d = LT.build("TOG", self.fin, "Q3-2569", fdir=self.dir, today=date(2026, 10, 15))
        rows = {r["q"]: r for r in d["series"]["plastic"]["rows"]}
        self.assertAlmostEqual(rows["Q3-2569"]["yoy"], 10.0, places=6)
        na = d["destinations"]["rows"][0]
        self.assertEqual(na["codes"], ["842", "124"])
        self.assertAlmostEqual(na["share"], 20.0, places=6)          # (500 + 100) / 3000
        bt = {r["q"]: r for r in d["backtest"]}
        self.assertAlmostEqual(bt["Q3-2569"]["ratio_pct"], 780.0 / 9900.0 * 100, places=6)

    def test_glass_small_base_has_no_yoy_or_outlier(self):
        d = LT.build("TOG", self.fin, "Q3-2569", fdir=self.dir, today=date(2026, 10, 15))
        self.assertTrue(all(r["yoy"] is None for r in d["series"]["glass"]["rows"]))
        self.assertFalse([x for x in d["stale"] if "90014000" in x["text"]])

    def test_monomer_gap_is_always_flagged_and_no_labels(self):
        d = LT.build("TOG", self.fin, "Q3-2569", fdir=self.dir, today=date(2026, 10, 15))
        self.assertTrue(any("โมโนเมอร์" in m for m in d["missing"]))
        text = LT.render(d)
        for word in ("BULLISH", "BEARISH", "-0.29"):
            self.assertNotIn(word, text)

    def test_missing_moc_file_is_flagged_not_replaced(self):
        (self.dir / "2026-09-30_LEADING_customs-hs90015000.csv").unlink()
        d = LT.build("TOG", self.fin, "Q3-2569", fdir=self.dir, today=date(2026, 10, 15))
        self.assertNotIn("plastic", d["series"])
        self.assertTrue(any("90015000" in m for m in d["missing"]))

    def test_other_tickers_stop(self):
        with self.assertRaises(SystemExit):
            LT.build("HTECH", self.fin, "Q3-2569", fdir=self.dir)
        self.assertIsNone(LT.for_report("UTP", self.fin, "Q3-2569", save=False))


if __name__ == "__main__":
    unittest.main()
