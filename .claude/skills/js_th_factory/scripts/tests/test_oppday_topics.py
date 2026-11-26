import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import oppday_topics as T  # noqa: E402

LAKE_DECK = Path(r"D:\data_lake\TH\VIH\transcripts\2026-11-24_Oppday_Q3-2569_slides.pdf")


class Periods(unittest.TestCase):
    def test_per_key(self):
        self.assertEqual(T.per_key("Q3", "2569"), "2026Q3")
        self.assertEqual(T.per_key("9M", "2568"), "9M2025")
        self.assertEqual(T.per_key(None, "2568"), "FY2025")

    def test_qadd(self):
        self.assertEqual(T._qadd("2026Q1", -1), "2025Q4")
        self.assertEqual(T._qadd("2026Q3", -7), "2024Q4")


class Derive(unittest.TestCase):
    def test_q4_from_fy_minus_9m_and_q2_from_6m(self):
        s = {"u": {"rev": {"2025Q1": {"v": 10.0}, "6M2025": {"v": 25.0}, "9M2025": {"v": 40.0}, "FY2025": {"v": 60.0}}}}
        T.derive(s)
        r = s["u"]["rev"]
        self.assertEqual(r["2025Q2"]["v"], 15.0)
        self.assertEqual(r["2025Q3"]["v"], 15.0)
        self.assertEqual(r["2025Q4"]["v"], 20.0)
        self.assertTrue(r["2025Q4"]["derived"])

    def test_q4_from_quarters_when_no_9m(self):
        s = {"u": {"rev": {"2025Q1": {"v": 1.0}, "2025Q2": {"v": 2.0}, "2025Q3": {"v": 3.0}, "FY2025": {"v": 10.0}}}}
        T.derive(s)
        self.assertEqual(s["u"]["rev"]["2025Q4"]["v"], 4.0)

    def test_no_q4_without_fy(self):
        s = {"u": {"rev": {"2025Q1": {"v": 1.0}, "2025Q2": {"v": 2.0}, "2025Q3": {"v": 3.0}}}}
        T.derive(s)
        self.assertNotIn("2025Q4", s["u"]["rev"])


class Row(unittest.TestCase):
    def test_yoy_and_reason(self):
        s = {"2025Q3": {"v": 100.0}, "2026Q3": {"v": 110.0}}
        cells = T._row(s, ["2026Q2", "2026Q3"], why=lambda q: "gap " + q)
        self.assertEqual(cells[0], {"v": None, "why": "gap 2026Q2"})
        self.assertAlmostEqual(cells[1]["yoy"], 0.10)

    def test_pct_yoy_in_points(self):
        s = {"2025Q3": {"v": 50.0}, "2026Q3": {"v": 51.81}}
        self.assertAlmostEqual(T._row(s, ["2026Q3"], pct=True)[0]["yoy"], 1.81)


class OwnerPick(unittest.TestCase):
    def test_restated_pick_closes_review_and_sets_value(self):
        import tempfile
        seen = [("consolidated", "ebitda", "2025Q1", 166.58, "old p.16"), ("consolidated", "ebitda", "2025Q1", 166.62, "new p.22")]
        name = "consolidated ebitda 2025Q1 restated between decks"
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(T.checks_for("X", seen, {}, {}, Path(d))[0]["result"], "REVIEW")
            Path(d, "X_oppday_topics_owner.json").write_text(
                '{"restated": [{"check": "%s", "use": 166.58, "decided": "owner 2026-11-25"}]}' % name, encoding="utf-8")
            picks = T.owner_picks(d, "X")
            c = T.checks_for("X", seen, {}, {}, Path(d), picks)[0]
            self.assertEqual((c["result"], c["use"]), ("OWNER", 166.58))
            h = {"consolidated": {"ebitda": {"2025Q1": {"v": 166.62, "src": "new p.22"}}}}
            T.apply_picks(h, seen, picks)
            self.assertEqual(h["consolidated"]["ebitda"]["2025Q1"]["src"], "old p.16")


@unittest.skipUnless(LAKE_DECK.exists(), "lake deck not on this machine")
class RealDeck(unittest.TestCase):
    def test_vih_q3_2569_pages(self):
        import pymupdf
        d = pymupdf.open(str(LAKE_DECK))
        vals, per, notes = T.hospital_page(d[19].get_text("words"), "p.20")
        self.assertEqual(per, {"LY": "2025Q3", "CY": "2026Q3"})
        self.assertEqual(vals["omnoi"]["rev"]["CY"]["v"], 363.36)
        self.assertEqual(vals["consolidated"]["rev"]["CY"]["v"], 879.72)
        self.assertEqual(vals["consolidated"]["np"]["CY"]["v"], 153.24)
        self.assertEqual(vals["omnoi"]["interest"]["CY"]["v"], 0.0)          # '-' on the slide
        ops, notes = T.operation_page(d[23].get_text("words"), "p.24")
        self.assertEqual(ops["selfpay_ins"]["2026Q3"]["v"], 458.65)
        self.assertEqual(ops["sso"]["2026Q3"]["v"], 196.60)
        self.assertEqual(ops["heart"]["9M2026"]["v"], 320.67)
        self.assertAlmostEqual(ops["selfpay_ins"]["2026Q3"]["v"] + ops["checkup"]["2026Q3"]["v"] + ops["heart"]["2026Q3"]["v"], 695.15, 2)


if __name__ == "__main__":
    unittest.main()
