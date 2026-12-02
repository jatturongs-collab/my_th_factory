"""TRT: sales and service revenue on their own rows, GPM per line (owner 2 Dec 2569)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_finance_sheet as B  # noqa: E402

FAC = "extract_fs_lake.py"


def facts(**kw):
    f = {"C|%s|FY2025" % k: {"v": v, "src": "s"} for k, v in kw.items()}
    return B.Facts({"extractor": FAC, "facts": f, "group": True}, {})


class ServiceRows(unittest.TestCase):
    def test_other_income_excludes_service_and_contract_revenue(self):
        f = facts(total_rev=2072.606, rev_sales=1883.726, rev_service=165.503, rev_contract=0.0)
        self.assertAlmostEqual(f.get("C", "oth_inc", "FY2025")[0], 23.377, places=3)
        self.assertTrue(f.multi_rev)

    def test_rows_only_for_multi_line_stocks(self):
        ids = lambda rows: [r["id"] for r in rows if isinstance(r, dict)]
        plain = ids(B.factory_rows(True))
        multi = ids(B.factory_rows(True, multi_rev=True))
        self.assertNotIn("rev_svc", plain)
        for k in ("rev_svc", "rev_ops", "cogs_svc", "gp_svc", "gpm_svc", "gp_all", "gpm_all"):
            self.assertIn(k, multi)
        rows = {r["id"]: r for r in B.factory_rows(True, multi_rev=True) if isinstance(r, dict)}
        self.assertIn("N([rev_svc])", rows["total_rev"]["f"])
        self.assertIn("N([cogs_svc])", rows["ebit"]["f"])
        self.assertIn("[rev_ops]", rows["sga_pct"]["f"])

    def test_single_line_stock_unchanged(self):
        f = facts(total_rev=100.0, rev_sales=90.0)
        self.assertAlmostEqual(f.get("C", "oth_inc", "FY2025")[0], 10.0)
        self.assertFalse(f.multi_rev)


if __name__ == "__main__":
    unittest.main()
