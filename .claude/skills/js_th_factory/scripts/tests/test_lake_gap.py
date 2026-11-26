import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lake_gap as G  # noqa: E402


class PaperMatch(unittest.TestCase):
    def test_ids_ignore_lake_date_prefix(self):
        self.assertEqual(G._ids("BROKER_LHS_LHS_VIH_359398"), {"359398"})
        self.assertIn("251105", G._ids("20251105-SCB-EIC-Hospital-update"))

    def test_papers_gap_both_ways(self):
        seed = ["LHS_VIH_332284.pdf", "20241113SRIVICHAIVEJVIVAT-3Q24.txt"]
        lake = ["2026-01-30_BROKER_LHS_LHS_VIH_332284.pdf", "2026-11-16_BROKER_LHS_LHS_VIH_359398.card.md"]
        only_seed, only_lake = G.papers_gap(seed, lake)
        self.assertEqual(only_seed, ["20241113SRIVICHAIVEJVIVAT-3Q24.txt"])
        self.assertEqual(only_lake, ["2026-11-16_BROKER_LHS_LHS_VIH_359398.card.md"])

    def test_uniq_papers_drops_twins(self):
        got = G._uniq_papers(["a.pdf", "a.txt", "a.card.md", "b.msg"])
        self.assertEqual(sorted(got), ["a.pdf", "b.msg"])


class Periods(unittest.TestCase):
    def test_lake_and_seed_periods(self):
        with tempfile.TemporaryDirectory() as d:
            lake, seed = Path(d, "lake"), Path(d, "seed")
            (lake / "filings").mkdir(parents=True); (lake / "transcripts").mkdir()
            for n in ("2026-11-13_MDA_Q3-2569.txt", "2026-02-27_MDA_FY-2568.txt"):
                (lake / "filings" / n).write_text("x")
            for n in ("2026-11-24_Oppday_Q3-2569_slides.pdf", "2026-11-24_Oppday_Q3-2569_transcript.md"):
                (lake / "transcripts" / n).write_text("x")
            (seed / "md" / "mda").mkdir(parents=True); (seed / "set" / "oppday").mkdir(parents=True)
            for n in ("MDA_2569_Q3.md", "MDA_2568_Q4.md", "MDA_2564_Q3.md"):
                (seed / "md" / "mda" / n).write_text("x")
            (seed / "set" / "oppday" / "oppday_2026_Q2_1.pdf").write_text("x")
            lp, sp = G.lake_periods(lake), G.seed_periods(seed)
            self.assertEqual(lp["mda"], {(2569, 3), (2568, 4)})
            self.assertEqual(lp["slides"], {(2569, 3)})
            self.assertEqual(lp["transcript"], {(2569, 3)})
            self.assertEqual(set(sp["mda"]) - lp["mda"], {(2564, 3)})
            self.assertEqual(set(sp["slides"]), {(2569, 2)})


if __name__ == "__main__":
    unittest.main()
