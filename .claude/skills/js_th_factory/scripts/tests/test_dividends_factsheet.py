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
        self.assertEqual(row["status"], "OK", row)
        self.assertAlmostEqual(row["expected"], 162.393, places=3)

    def test_mismatch_flagged(self):
        r = D.assign("TMW", D.records(TMW_FS["data"]), TABLE)
        f = fin({"C|div_paid|2026Q1": 0.0, "C|div_paid|6M2026": -100.0})
        row = [c for c in D.cross_check(r, f, TMW_FS["data"]) if c["pay_period"] == "Q2-2569"][0]
        self.assertEqual(row["status"], "DIV MISMATCH")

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
        self.assertEqual(P.c13_dividend("TMW", "2026Q2", {"rep": rep}, fin=good, lake_tdir=lake, table=TABLE), [])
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


if __name__ == "__main__":
    unittest.main()
