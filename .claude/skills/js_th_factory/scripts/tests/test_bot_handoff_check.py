"""bot_handoff_check.py (memory.md L44): the bot's 'complete' is checked by script before use."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bot_handoff_check as B  # noqa: E402

H = "as_of_date,group,segment,backlog,delivery_y1,delivery_y2,delivery_y3,printed_total,calc_total,check_ok,source_pdf\n"
GOOD = (H + "2026-06-30,Transformer,GOV + Local,1055,,,,,,,a\n2026-06-30,Transformer,Export,2012,,,,,,,a\n"
        "2026-09-30,Transformer,GOV + Local,1100,277,784,39,,,,a\n2026-09-30,Transformer,Export,2982,519,2079,384,,,,a\n"
        "2026-09-30,Transformer,Total,,,,,4082,4082,true,a\n")


def lake(files, sub="transcripts"):
    d = Path(tempfile.mkdtemp())
    (d / sub).mkdir(parents=True)
    for n, t in files.items():
        (d / sub / n).write_text(t, encoding="utf-8")
    return d


class Backlog(unittest.TestCase):
    def run_(self, files):
        out = []
        rc = B.run(lake(files), "backlog", out=out.append)
        return rc, out

    def test_good_file_passes(self):
        rc, out = self.run_({"2026-11-26_Oppday_Q3-2569_backlog.csv": GOOD})
        self.assertEqual(rc, 0, out)

    def test_future_date_copies_and_typed_check_ok_fail(self):
        bad = GOOD.replace("4082,true", "4000,true")                     # check_ok typed, not computed
        rc, out = self.run_({"2023-09-14_Oppday_Q2-2566_backlog.csv": GOOD.replace(",a\n", ",b\n"),
                             "2026-11-26_Oppday_Q3-2569_backlog.csv": GOOD,
                             "2026-12-01_Oppday_X_backlog.csv": bad})
        self.assertEqual(rc, 1)
        txt = "\n".join(out)
        self.assertIn("after deck date 2023-09-14", txt)
        self.assertIn("same content as", txt)
        self.assertIn("check_ok=true but computed false", txt)

    def test_delivery_on_older_date_fails(self):
        f = GOOD.replace("2026-06-30,Transformer,GOV + Local,1055,,,", "2026-06-30,Transformer,GOV + Local,1055,277,784,")
        rc, out = self.run_({"2026-11-26_Oppday_Q3-2569_backlog.csv": f})
        self.assertIn("delivery columns on an older as_of", "\n".join(out))


class Moc(unittest.TestCase):
    def test_comtrade_and_no_world_fail(self):
        t = ("month,hs_code,hs_level,flow,partner_code,value_usd,value_thb,source\n"
             "2026-05,850421,6,EXPORT,842,1,,COMTRADE\n")
        out = []
        rc = B.run(lake({"2026-05-31_LEADING_customs-hs85042100.csv": t}, "references/leading"), "moc", out=out.append)
        self.assertEqual(rc, 1)
        txt = "\n".join(out)
        for s in ("source not MOC", "hs_level not 8", "no partner 0", "value_thb blank"):
            self.assertIn(s, txt)



class Twins(unittest.TestCase):
    def test_twin_moved_to_rejected_fails(self):
        d = lake({"2026-11-26_Oppday_Q3-2569_backlog.csv": GOOD, "2026-11-26_Oppday_Q3-2569_slides.pdf": "x"})
        (d / "transcripts" / "_rejected").mkdir()
        (d / "transcripts" / "_rejected" / "2026-11-26_Oppday_Q3-2569_slides.txt").write_text("t", encoding="utf-8")
        out = []
        self.assertEqual(B.run(d, "backlog", out=out.append), 1)
        self.assertIn("no .txt twin (found in _rejected/)", "\n".join(out))
        (d / "transcripts" / "2026-11-26_Oppday_Q3-2569_slides.txt").write_text("t", encoding="utf-8")
        self.assertEqual(B.run(d, "backlog", out=lambda m: None), 0)

if __name__ == "__main__":
    unittest.main()
