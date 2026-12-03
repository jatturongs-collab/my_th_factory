"""dividends_factsheet.py: DPS from the SET factsheet XD table, by fiscal period, cross-checked with cash flow."""
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dividends_factsheet as D  # noqa: E402
import preflight as P  # noqa: E402

TABLE = {"TMW": 3}          # March year end; others = December


def xd(x, pay, dps, b, e):
    return {"type": "XD", "caType": "XD", "xdate": x + "T00:00:00+07:00", "paymentDate": pay + "T00:00:00+07:00",
            "dividend": dps, "beginOperation": b + "T00:00:00+07:00", "endOperation": e + "T00:00:00+07:00",
            "sourceOfDividend": "ปันผลจากกำไรสุทธิ"}


TMW_FS = {"data": {
    "info": {"listedShare": 39900000},
    "corporate_action": [xd("2026-08-04", "2026-08-21", 4.07, "2025-04-01", "2026-03-31"),
                         {"type": "XM", "xdate": "2026-06-24T00:00:00+07:00", "dividend": None}],
    "corporate_action_historical": [xd("2026-08-04", "2026-08-21", 4.07, "2025-04-01", "2026-03-31"),
                                    xd("2025-07-25", "2025-08-13", 3.61, "2024-04-01", "2025-03-31")],
}}

HTECH_FS = {"data": {
    "info": {"listedShare": 300000000},
    "corporate_action_historical": [xd("2026-08-26", "2026-09-10", 0.10, "2026-01-01", "2026-06-30"),
                                    xd("2026-03-19", "2026-05-20", 0.10, "2025-07-01", "2025-12-31")],
}}


def fin(facts):
    return {"extractor": "extract_fs_lake.py", "facts": {k: {"v": v, "src": "s"} for k, v in facts.items()}}


class Records(unittest.TestCase):
    def test_xd_only_deduped(self):
        r = D.records(TMW_FS["data"])
        self.assertEqual([x["dps"] for x in r], [3.61, 4.07])

    def test_fiscal_periods_march_year_end(self):
        r = D.assign("TMW", D.records(TMW_FS["data"]), TABLE)
        new = r[-1]
        self.assertEqual(new["fy"], "FY-2568")            # operations Apr 2568 - Mar 2569
        self.assertEqual(new["pay_period"], "Q2-2569")    # paid 21 Aug 2026 = Jul-Sep
        self.assertEqual(D.dps_by_fy(r), {"FY-2567": 3.61, "FY-2568": 4.07})

    def test_interim_and_final_split_by_operation_period(self):
        r = D.assign("HTECH", D.records(HTECH_FS["data"]), TABLE)
        self.assertEqual(D.dps_by_fy(r), {"FY-2568": 0.10, "FY-2569": 0.10})
        self.assertEqual([x["op_period"] for x in r], ["Q4-2568", "Q2-2569"])


class CashCheck(unittest.TestCase):
    def test_match_ytd_quarter(self):
        r = D.assign("TMW", D.records(TMW_FS["data"]), TABLE)
        f = fin({"C|div_paid|2026Q1": 0.0, "C|div_paid|6M2026": -162.393})
        chk = D.cross_check(r, f, TMW_FS["data"])
        row = [c for c in chk if c["pay_period"] == "Q2-2569"][0]
        self.assertEqual(row["status"], "OK SHARES ASSUMED", row)     # fixture has only info.listedShare (undated)
        self.assertAlmostEqual(row["expected"], 162.393, places=3)

    def test_mismatch_flagged(self):
        r = D.assign("TMW", D.records(TMW_FS["data"]), TABLE)
        f = fin({"C|div_paid|2026Q1": 0.0, "C|div_paid|6M2026": -100.0})
        row = [c for c in D.cross_check(r, f, TMW_FS["data"]) if c["pay_period"] == "Q2-2569"][0]
        self.assertEqual(row["status"], "DIV MISMATCH")

    def test_final_without_pay_date_counts_in_xd_quarter(self):
        # TRT: FY-2568 final 0.14 has no paymentDate (XD 8 May 2569, paid 28 May per note 21) + interim 0.15 paid Jun
        fin_ = xd("2026-05-08", "2026-05-28", 0.14, "2025-01-01", "2025-12-31")
        fin_["paymentDate"] = None
        data = {"info": {"listedShare": 308008272},
                "corporate_action_historical": [fin_, xd("2026-05-22", "2026-06-10", 0.15, "2026-01-01", "2026-03-31")]}
        r = D.assign("TRT", D.records(data), TABLE)
        self.assertEqual([x["pay_period"] for x in r], ["Q2-2569", "Q2-2569"])
        row = D.cross_check(r, fin({"C|div_paid|6M2026": -89.322399}), data)[0]
        self.assertTrue(row["status"].startswith("OK"), row)
        self.assertIn("no pay date: XD 2026-05-08", row["how"])

    def test_no_cash_figure_is_not_ok(self):
        r = D.assign("TMW", D.records(TMW_FS["data"]), TABLE)
        row = [c for c in D.cross_check(r, fin({}), TMW_FS["data"]) if c["pay_period"] == "Q2-2569"][0]
        self.assertEqual(row["status"], "NO CASH FIGURE")


class Preflight(unittest.TestCase):
    def _lake(self, fs):
        d = Path(tempfile.mkdtemp())
        (d / "references").mkdir()
        (d / "references" / "2026-10-14_FACTSHEET_set-data.json").write_text(json.dumps(fs), encoding="utf-8")
        return d

    def test_missing_output_fails_when_xd_in_period(self):
        lake, rep = self._lake(TMW_FS), Path(tempfile.mkdtemp())
        out = P.c13_dividend("TMW", "2026Q2", {"rep": rep}, fin=fin({}), lake_tdir=lake, table=TABLE)
        self.assertTrue(out and "dividends_factsheet.py" in out[0], out)

    def test_written_output_passes_and_mismatch_blocks(self):
        lake, rep = self._lake(TMW_FS), Path(tempfile.mkdtemp())
        good = fin({"C|div_paid|2026Q1": 0.0, "C|div_paid|6M2026": -162.393})
        D.write("TMW", lake_tdir=lake, fin=good, out_dir=rep, table=TABLE)
        out = P.c13_dividend("TMW", "2026Q2", {"rep": rep}, fin=good, lake_tdir=lake, table=TABLE)
        self.assertTrue(out and all(x.startswith("NOTE OK SHARES ASSUMED") for x in out), out)   # flagged, not blocking
        bad = fin({"C|div_paid|2026Q1": 0.0, "C|div_paid|6M2026": -100.0})
        D.write("TMW", lake_tdir=lake, fin=bad, out_dir=rep, table=TABLE)
        out = P.c13_dividend("TMW", "2026Q2", {"rep": rep}, fin=bad, lake_tdir=lake, table=TABLE)
        self.assertTrue(out and out[0].startswith("DIV MISMATCH"), out)

    def test_no_factsheet_is_note(self):
        out = P.c13_dividend("TMW", "2026Q2", {"rep": Path(tempfile.mkdtemp())}, fin=fin({}),
                             lake_tdir=Path(tempfile.mkdtemp()), table=TABLE)
        self.assertTrue(out and out[0].startswith("NOTE "), out)

    def test_hospital_skipped(self):
        self.assertEqual(P.c13_dividend("RJH", "2026Q2", {}, fin={"extractor": "extract_financials.py"}), [])


class SharesAssumed(unittest.TestCase):
    """share count changed around the XD and no history -> factsheet count after the XD, flagged (owner 2 Dec 2569)"""
    DATA = {"info": {"listedShare": 321782997},
            "company_highlights_trading": [{"date": "2025-12-30T00:00:00+07:00", "listedShare": 300000340.0},
                                           {"date": "2026-10-12T00:00:00+07:00", "listedShare": 321782997.0}],
            "corporate_action_historical": HTECH_FS["data"]["corporate_action_historical"]}

    def _row(self, cash):
        r = D.assign("HTECH", D.records(self.DATA), TABLE)
        f = fin({"C|div_paid|2026Q1": 0.0, "C|div_paid|6M2026": -30.0, "C|div_paid|9M2026": cash})
        return [c for c in D.cross_check(r, f, self.DATA) if c["pay_period"] == "Q3-2569"][0]

    def test_match_after_xd_is_flagged_ok(self):
        row = self._row(-62.176794)
        self.assertEqual(row["status"], "OK SHARES ASSUMED", row)
        self.assertIn("ASSUMED", row["how"])

    def test_no_match_either_way_is_mismatch(self):
        self.assertEqual(self._row(-80.0)["status"], "DIV MISMATCH")

    def test_known_count_wins(self):
        self.assertEqual(self._row(-60.0)["status"], "OK")


class Apply(unittest.TestCase):
    def test_no_file_changes_nothing(self):
        f, a = fin({}), {"market": {"dps_last_fy": 1.0}}
        self.assertFalse(D.apply(f, a, tempfile.mkdtemp(), t="TMW", table=TABLE))
        self.assertEqual(a["market"]["dps_last_fy"], 1.0)

    def test_annual_interim_and_last(self):
        d = Path(tempfile.mkdtemp())
        lake = d / "lake"
        (lake / "references").mkdir(parents=True)
        (lake / "references" / "2026-10-14_FACTSHEET_set-data.json").write_text(json.dumps(HTECH_FS), encoding="utf-8")
        D.write("HTECH", lake_tdir=lake, fin=fin({}), out_dir=d, table=TABLE)
        f, a, msgs = fin({}), {"market": {"dps_last_fy": 0.17}}, []
        self.assertTrue(D.apply(f, a, d, t="HTECH", table=TABLE, warn=msgs.append))
        self.assertEqual(f["facts"]["C|dps|FY2025"]["v"], 0.10)       # Jul-Dec 2025 (final of FY2568)
        self.assertEqual(f["facts"]["C|dps_interim|2026Q2"]["v"], 0.10)  # Jan-Jun 2026 interim
        self.assertNotIn("C|dps_interim|2025Q4", f["facts"])
        self.assertNotIn("C|dps|FY2026", f["facts"])                    # FY2569 open: interim only
        self.assertEqual(a["market"]["dps_last_fy"], 0.10)              # FY2569 not complete yet -> FY2568
        self.assertTrue(msgs and "factsheet wins" in msgs[0])


if __name__ == "__main__":
    unittest.main()
