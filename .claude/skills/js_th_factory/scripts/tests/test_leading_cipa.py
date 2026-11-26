import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import leading_cipa as L  # noqa: E402

T = {"TMW": 3}


def months(start_y, start_m, n, val):
    out, y, m = {}, start_y, start_m
    for i in range(n):
        out["%d-%02d" % (y, m)] = val(i)
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return out


class Quarters(unittest.TestCase):
    def test_fiscal_quarters_not_calendar(self):            # TMW: Apr-Jun = Q1
        q = L.quarterize("TMW", months(2025, 1, 6, lambda i: 10.0), T)
        self.assertEqual(q["Q4-2567"][1], 3)                 # Jan-Mar 2025 = Q4 of FY-2567
        self.assertEqual(q["Q1-2568"][1], 3)                 # Apr-Jun 2025
        self.assertAlmostEqual(q["Q1-2568"][0], 30.0)

    def test_yoy_needs_full_quarters(self):
        q = L.quarterize("TMW", months(2024, 4, 14, lambda i: 100.0), T)   # Apr 2024 .. May 2025
        self.assertIsNone(L.yoy(q, "Q1-2568"))               # Apr-Jun 2025 has only 2 months
        self.assertIsNone(L.yoy(q, "Q2-2568"))               # Jul-Sep 2025 has no data
        q2 =L.quarterize("TMW", months(2024, 4, 15, lambda i: 100.0 if i < 12 else 110.0), T)
        self.assertAlmostEqual(L.yoy(q2, "Q1-2568"), 10.0)

    def test_beta(self):
        self.assertAlmostEqual(L.beta_through_origin([(10, 7), (-20, -14)]), 0.7)
        self.assertIsNone(L.beta_through_origin([]))


class Hypotheses(unittest.TestCase):
    def test_base_times_beta(self):
        seg = {"Q3-2568": (698.4, "notes"), "Q1-2569": (640.3, "n"), "Q2-2569": (586.2, "n"), "Q4-2568": (589.8, "n")}
        h = L.hypotheses("TMW", seg, 0.7, [(-10.0, "owner")], 2, T)
        self.assertEqual([x["q"] for x in h], ["Q3-2569", "Q4-2569"])
        self.assertAlmostEqual(h[0]["seg"], 698.4 * (1 - 0.07))
        self.assertEqual(h[0]["base_q"], "Q3-2568")


@unittest.skipUnless(L.CIPA_CSV.is_file() and (L.WORK / "TMW" / "report" / "TMW_financials.json").is_file(), "TMW data not here")
class TmwReal(unittest.TestCase):
    def test_report(self):
        import json
        fin = json.loads((L.WORK / "TMW" / "report" / "TMW_financials.json").read_text(encoding="utf-8"))
        md, data, last = L.render("TMW", fin, L.load_cipa())
        self.assertEqual(last, "Q2-2569")
        self.assertGreaterEqual(data["n"], 7)
        self.assertTrue(0 < data["beta"] < 2)
        self.assertEqual(data["nowcast"]["quarter"], "Q3-2569")
        self.assertIn("Q3/2569 (ต.ค.–ธ.ค.69)", md)
        self.assertIn("Tier 3", md)
        self.assertTrue(all(h["base_q"] in ("Q3-2568", "Q4-2568") for h in data["hypotheses"]))


if __name__ == "__main__":
    unittest.main()
