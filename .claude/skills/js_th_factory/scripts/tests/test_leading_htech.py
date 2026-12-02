"""leading_htech.py: MOC World only, fiscal quarters, nowcast, no status labels, outlier flag, STOP without mapping."""
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import leading_htech as LH  # noqa: E402

HEAD = "month,hs_code,hs_level,flow,partner_code,value_usd,value_thb,quantity,qty_unit,source,source_url,fetched_at\n"


def months(y0, m0, n):
    out, y, m = [], y0, m0
    for _ in range(n):
        out.append("%d-%02d" % (y, m))
        m += 1
        if m > 12:
            y, m = y + 1, 1
    return out


def write_moc(d, code, vals, partner_extra=True):
    rows = []
    for mo, v in vals.items():
        rows.append("%s,%s,8,EXPORT,0,,%s,0,,MOC,https://moc,2026-12-01T00:00:00" % (mo, code, v))
        if partner_extra:
            rows.append("%s,%s,8,EXPORT,842,,%s,0,,MOC,https://moc,2026-12-01T00:00:00" % (mo, code, v * 0.1))
    (d / ("2026-10-31_LEADING_customs-hs%s.csv" % code)).write_text(HEAD + "\n".join(rows) + "\n", encoding="utf-8")


def write_comtrade(d, code, vals):
    rows = ["%s,%s,6,EXPORT,458,%s,,0,,COMTRADE,https://ct,2026-12-01T00:00:00" % (mo, code, v) for mo, v in vals.items()]
    (d / ("2026-05-31_LEADING_customs-hs%s.csv" % code)).write_text(HEAD + "\n".join(rows) + "\n", encoding="utf-8")


def fin_with_seg1(vals):
    return {"facts": {"C|seg1_rev|%s" % k: {"v": v, "src": "fs.txt:L1"} for k, v in vals.items()}}


class LeadingHtech(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        ms = months(2025, 1, 22)                                   # 2025-01 .. 2026-10
        write_moc(self.d, "84717020", {m: 100.0 if m < "2026-01" else 150.0 for m in ms})
        for c in ("82075000", "82077000", "82078000", "82079000"):
            write_moc(self.d, c, {m: 10.0 for m in ms})
        write_comtrade(self.d, "847170", {m: 999999.0 for m in ms})   # must be ignored: MOC exists
        q = {"2025Q%d" % i: 50.0 for i in range(1, 5)}
        q.update({"2026Q%d" % i: 60.0 for i in range(1, 4)})
        self.fin = fin_with_seg1(q)

    def tearDown(self):
        self.tmp.cleanup()

    def build(self):
        return LH.build("HTECH", self.fin, "Q3-2569", self.d, today=date(2026, 12, 1))

    def test_moc_world_only_and_quarters(self):
        d = self.build()
        rows = {r["q"]: r for r in d["series"]["hdd"]["rows"]}
        self.assertAlmostEqual(rows["Q3-2569"]["value"], 450.0)          # World only, Comtrade and partner rows ignored
        self.assertAlmostEqual(rows["Q3-2569"]["yoy"], 50.0)
        self.assertNotIn("Q4-2569", rows)                                 # partial quarter is not a full row
        self.assertEqual(d["series"]["hdd"]["nowcast"]["months"], ["2026-10"])
        self.assertAlmostEqual(d["series"]["hdd"]["nowcast"]["yoy"], 50.0)
        self.assertAlmostEqual(rows["Q3-2569"]["value"] / 1e6, 450.0 / 1e6)

    def test_backtest_and_small_sample_note(self):
        d = self.build()
        self.assertEqual(d["n"], 3)
        self.assertEqual(d["hits"], 3)
        self.assertIn("ยังสรุปความสัมพันธ์ไม่ได้", "\n".join(LH.md_body(d)))

    def test_no_status_labels(self):
        txt = LH.render(self.build()).upper()
        for w in ("BULLISH", "BEARISH", "NEUTRAL"):
            self.assertNotIn(w, txt)

    def test_outlier_flag(self):
        ms = months(2025, 1, 22)
        write_moc(self.d, "82079000", {m: (3000.0 if m == "2026-03" else 10.0) for m in ms})
        codes = [x["code"] for x in self.build()["stale"]]
        self.assertIn("LEADING_OUTLIER", codes)

    def test_comtrade_fallback_when_moc_missing(self):
        (self.d / "2026-10-31_LEADING_customs-hs84717020.csv").unlink()
        d = self.build()
        self.assertTrue(d["series"]["hdd"]["unit"].startswith("USD"))
        self.assertEqual(d["series"]["hdd"]["sources"][0]["source"], "COMTRADE")

    def test_stop_without_mapping(self):
        with self.assertRaises(SystemExit):
            LH.build("TMW", self.fin, "Q3-2569", self.d)

    def test_for_report_none_for_other_stocks(self):
        self.assertIsNone(LH.for_report("UTP", self.fin, "Q3-2569", save=False))


if __name__ == "__main__":
    unittest.main()
