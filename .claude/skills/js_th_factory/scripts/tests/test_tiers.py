import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import tiers  # noqa: E402


class TierLadder(unittest.TestCase):
    def test_paths(self):
        cases = {
            "filings/2026-09-30_FS_Q3-2569_statements.pdf": "T1",
            "filings/2026-11-13_MDA_Q3-2569.pdf": "T1",
            "transcripts/2026-11-24_Oppday_Q3-2569_slides.pdf": "T2",
            "set/oppday/oppday_2026_Q3_lake.pdf p5": "T2",
            "transcripts/cv/2026-10-12_CV_Q4-2569_part01.txt": "T2",
            "md/second_source/visit_2026-10-12.md": "T2",
            "references/2026-11-16_BROKER_LHS_LHS_VIH_359398.card.md": "T3",
            "references/2026-11-16_THAIVI_posts.json#post_num=7": "T3",
            "md/analyst_notes/guru_pop__DIGEST.md": "T3",
            "data/sector/Hospital/industry_notes.md (KS, 28 ก.ย. 2569)": "T3",
            "second_source/VIH_Deepdive:L12": "T3",
            r"references\guru\pop\DIGEST.md": "T3",
            "something else": "?",
        }
        for ref, want in cases.items():
            self.assertEqual(tiers.tier_of(ref), want, ref)

    def test_kinds(self):
        self.assertEqual(tiers.KIND["transcripts"], "T2")
        self.assertEqual(tiers.KIND["cv"], "T2")
        for k in ("broker", "thaivi", "guru", "references"):
            self.assertEqual(tiers.KIND[k], "T3", k)


if __name__ == "__main__":
    unittest.main()
