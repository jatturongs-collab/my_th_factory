"""memory.md L28: re-extracting the finished stocks must change nothing."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import regress_extract as R  # noqa: E402


class Compare(unittest.TestCase):
    def test_changed_added_removed(self):
        s = {"facts": {"a": {"v": 1.0}, "b": {"v": 2.0}, "c": {"v": 3.0}}}
        n = {"facts": {"a": {"v": 1.0}, "b": {"v": 2.5}, "d": {"v": 4.0}}}
        self.assertEqual(R.compare(s, n), (["b"], ["d"], ["c"]))


@unittest.skipUnless(all((R.X.WORK / t / "report" / ("%s_financials.json" % t)).is_file() for t in R.DONE),
                     "work financials.json of the finished stocks not on this machine")
class Finished(unittest.TestCase):
    def test_done_stocks_unchanged(self):
        for t in R.DONE:
            r = R.regress(t)
            self.assertEqual((r["tieout"], r["changed"], r["removed"]), ([], [], []), t)


if __name__ == "__main__":
    unittest.main()
