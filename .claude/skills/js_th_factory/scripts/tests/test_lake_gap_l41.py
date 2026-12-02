"""memory.md L41: sector rows only from the owner's sectors list; broker papers pair on file name first, then id."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lake_gap as G  # noqa: E402


class OwnerSectors(unittest.TestCase):
    def _run(self, asm):
        d = Path(tempfile.mkdtemp())
        rep, work = d / "reports", d / "work"
        if asm is not None:
            (rep / "TOG").mkdir(parents=True)
            (rep / "TOG" / "TOG_assumptions.json").write_text(json.dumps(asm), encoding="utf-8")
        with mock.patch.dict(G.JS, {"reports_root": str(rep)}), mock.patch.object(G, "WORK", work):
            return G.owner_sectors("TOG")

    def test_reads_owner_list(self):
        self.assertEqual(self._run({"sectors": ["Optics"]}), ["Optics"])

    def test_no_choice_means_no_sector(self):          # was a fixed SECTOR = "Hospital" (TOG got 8 healthcare papers)
        self.assertEqual(self._run({}), [])
        self.assertEqual(self._run(None), [])


class PapersGap(unittest.TestCase):
    def test_same_file_name_without_id_is_same_paper(self):      # TOG DAOL: no id in the name
        seed = ["DAOL_TOG_initiate.pdf"]
        lake = ["2026-11-20_BROKER_DAOL_TOG_initiate.pdf"]
        self.assertEqual(G.papers_gap(seed, ["DAOL_TOG_initiate.pdf"]), ([], []))
        self.assertEqual(G.papers_gap(seed, lake), (seed, lake))  # different name, no id -> both listed

    def test_id_match_and_fetch_date_ignored(self):
        seed = ["TRT_20260901_visit.pdf"]
        lake = ["2026-09-01_BROKER_BLS_TRT260901_Visitnote.pdf"]
        self.assertEqual(G.papers_gap(seed, lake), ([], []))
        self.assertEqual(G.papers_gap([], ["2026-09-01_BROKER_X.pdf"]), ([], ["2026-09-01_BROKER_X.pdf"]))

    def test_no_duplicate_twins(self):
        got = G._uniq_papers(["a.pdf", "a.txt", "a.card.md", "b.txt"])
        self.assertEqual(sorted(got), ["a.pdf", "b.txt"])


if __name__ == "__main__":
    unittest.main()
