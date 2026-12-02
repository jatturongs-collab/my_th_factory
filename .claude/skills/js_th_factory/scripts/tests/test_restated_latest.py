"""owner 2 Dec 2569 (memory.md L43): a later filing's restated comparative wins - whole period, only when it ties out,
always flagged; derived quarters that mix vintages are flagged; preflight shows them as NOTE, NOTE TIE still blocks."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import extract_fs_lake as X  # noqa: E402
import preflight as P  # noqa: E402

OLD, NEW = "2023-12-31_FS_FY-2566_statements.txt", "2024-12-31_FS_FY-2567_statements.txt"


def ex_with(rows_old, rows_new):
    ex = X.Extractor("TRT", None)
    for k, v in rows_old.items():
        ex._st = "IS"
        ex.put("C|%s|FY2023" % k, v, "%s:L1 current" % OLD, 0)
    for k, v in rows_new.items():
        ex._st = "IS"
        ex.put("C|%s|FY2023" % k, v, "%s:L1 comparative" % NEW, 1)
    ex.apply_restated()
    return ex


BASE = {"rev_sales": 100.0, "oth_misc": 5.0, "total_rev": 105.0}


class LatestWins(unittest.TestCase):
    def test_restated_period_uses_latest_and_flags(self):
        ex = ex_with(BASE, {"rev_sales": 101.0, "oth_misc": 4.0, "total_rev": 105.0})
        self.assertEqual(ex.facts["C|rev_sales|FY2023"]["v"], 101.0)
        self.assertIn("restated; original 100.000", ex.facts["C|rev_sales|FY2023"]["src"])
        self.assertEqual(sum(f.startswith("RESTATED C|") for f in ex.flags), 2)

    def test_small_restatement_not_hidden_by_relative_tolerance(self):
        ex = ex_with({"rev_sales": 374.423, "total_rev": 374.423}, {"rev_sales": 374.523, "total_rev": 374.523})
        self.assertAlmostEqual(ex.facts["C|rev_sales|FY2023"]["v"], 374.523)

    def test_latest_that_does_not_tie_keeps_original(self):
        ex = ex_with(BASE, {"rev_sales": 101.0})          # total not restated -> 106 != 105
        self.assertEqual(ex.facts["C|rev_sales|FY2023"]["v"], 100.0)
        self.assertTrue(any(f.startswith("RESTATED? C|rev_sales|FY2023") for f in ex.flags))

    def test_row_dropped_by_restating_filing_goes_to_zero(self):
        # TRT FY2566 'other_exp' 6.0 shown as fv_loss 6.196 in the FY2567 comparative
        old = {"cogs": 50.0, "other_exp": 6.0, "total_exp": 56.0}
        ex = ex_with(old, {"cogs": 49.804, "fv_loss": 6.196, "total_exp": 56.0})
        self.assertEqual(ex.facts["C|other_exp|FY2023"]["v"], 0.0)
        self.assertAlmostEqual(ex.facts["C|fv_loss|FY2023"]["v"], 6.196)
        self.assertEqual(ex.tieout(), [])


class MixedVintage(unittest.TestCase):
    def test_quarter_from_restated_and_original_is_flagged(self):
        ex = X.Extractor("TRT", None)
        ex.facts["C|cfo|9M2023"] = {"v": 10.0, "src": "a", "rank": 0}
        ex.facts["C|cfo|FY2023"] = {"v": 20.0, "src": "b [restated; original 19 x]", "rank": 0}
        ex.derive_quarters()
        self.assertTrue(any(f.startswith("MIXED VINTAGE C|cfo|2023Q4") for f in ex.flags), ex.flags)


class Preflight(unittest.TestCase):
    FIN = {"extractor": "extract_fs_lake.py", "group": False,
           "flags": ["RESTATED C|rev_sales|FY2025: latest 1 (x) used, original 2 (y)",
                     "MIXED VINTAGE C|cfo|2025Q4: YTD restated, earlier YTD as filed",
                     "RESTATED? C|cogs|FY2025: kept original 1 x, latest 2 (y) - latest period does not tie out"]}

    def test_restated_is_note_kept_original_blocks(self):
        out = P.c12_flags("TRT", "2025Q4", {}, fin=self.FIN, lake_tdir=Path("Z:/none"))
        notes = [o for o in out if o.startswith("NOTE ")]
        self.assertEqual(len(notes), 2, out)
        self.assertTrue(any(o.startswith("RESTATED?") for o in out), out)

    def test_note_tie_is_not_treated_as_note(self):
        src = (Path(P.__file__)).read_text(encoding="utf-8")
        self.assertIn('not it.startswith("NOTE TIE")', src)


if __name__ == "__main__":
    unittest.main()
