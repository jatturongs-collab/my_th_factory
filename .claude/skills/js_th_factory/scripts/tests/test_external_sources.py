"""Tests for external_sources.py (§8 scanner) and render_quarterly.check_external (memory.md L12)."""
import copy
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import external_sources as XS  # noqa: E402
import render_quarterly as R  # noqa: E402


def lake(root):
    t = Path(root) / "TST"
    ref, g, cv = t / "references", t / "references" / "guru" / "pop", t / "transcripts" / "cv"
    for d in (ref, g, cv):
        d.mkdir(parents=True)
    for n in ("2026-11-16_BROKER_KS_review.pdf", "2026-11-16_BROKER_KS_review.txt", "2026-11-16_BROKER_KS_review.card.md",
              "2026-11-18_BROKER_LHS_new.pdf",                      # no text twin -> unread
              "2026-09-15_BROKER_KS_old.txt",                       # before quarter end -> out
              "2026-12-01_BROKER_KS_future.txt"):                   # after today -> out
        (ref / n).write_text("x", encoding="utf-8")
    (g / "2026-11-19_GURU_pop-post.txt").write_text("x", encoding="utf-8")
    (g / "2026-10-22_GURU_pop-chart.png").write_bytes(b"x")
    (g / "DIGEST.md").write_text("x", encoding="utf-8")
    (cv / "2026-10-12_CV_Q4-2569_qa.txt").write_text("x", encoding="utf-8")
    posts = [{"post_num": 1, "author": "pop5888", "datetime": "2026-11-14T09:00:00", "likes": 8, "content": "Q3 ดี"},
             {"post_num": 2, "author": "x", "datetime": "2026-09-01T09:00:00", "content": "old"},
             {"post_num": 3, "author": "y", "datetime": "", "content": "no date"},
             {"post_num": 4, "author": "z", "datetime": "2026-11-13T09:00:00", "content": ""}]
    (ref / "2026-11-16_THAIVI_posts.json").write_text(json.dumps(posts), encoding="utf-8")
    return t


class Scan(unittest.TestCase):
    def test_window_kinds_and_unread(self):
        with tempfile.TemporaryDirectory() as d:
            r = XS.scan(lake(d), 2026, 3, today=date(2026, 11, 19), trusted={"pop5888"})
        ids = [x["id"] for x in r["items"]]
        self.assertEqual(r["quarter_end"], "2026-09-30")
        self.assertIn("broker:2026-11-16_BROKER_KS_review", ids)
        self.assertEqual(sum(1 for i in ids if i.startswith("broker:")), 2)           # old/future excluded
        rv = next(x for x in r["items"] if x["id"] == "broker:2026-11-16_BROKER_KS_review")
        self.assertTrue(rv["file"].endswith(".card.md"))                               # card first
        self.assertEqual(r["unread"], ["guru:pop/2026-10-22_GURU_pop-chart", "broker:2026-11-18_BROKER_LHS_new"])
        self.assertIn("cv:2026-10-12_CV_Q4-2569_qa", ids)                              # Q4-named CV still in the Q3 window
        tv = [x for x in r["items"] if x["kind"] == "thaivi"]
        self.assertEqual([x["id"] for x in tv], ["thaivi:4", "thaivi:1"])
        self.assertTrue(tv[1]["trusted"] and tv[0]["empty"])
        self.assertFalse(any("DIGEST" in i for i in ids))

    def test_quarter_end(self):
        self.assertEqual(XS.quarter_end(2026, 2), date(2026, 6, 30))
        self.assertEqual(XS.quarter_end(2026, 4), date(2026, 12, 31))


EXT = {"quarter_end": "2026-09-30", "today": "2026-11-19", "unread": ["broker:B2"],
       "items": [{"id": "broker:B1", "kind": "broker", "tier": "T2", "date": "2026-11-16", "file": "references/B1.card.md", "readable": True},
                 {"id": "broker:B2", "kind": "broker", "tier": "T2", "date": "2026-11-18", "file": "references/B2.pdf", "readable": False},
                 {"id": "thaivi:7", "kind": "thaivi", "tier": "opinion", "date": "2026-11-14", "file": "references/p.json#7", "readable": True,
                  "author": "pop5888", "trusted": True}]}
PK = {"ticker": "TST", "quarter": {"period": "Q3-2569"}, "external": EXT}
NAR = {"external": [
    {"ref": "broker:B1", "claims": [
        {"text": "กำไรปกติ 234 +187% YoY", "status": "confirmed", "ours": "234.37 +186.8%", "src": "FS:L1"},
        {"text": "ภาษีได้คืน 4.5", "status": "unverified"},
        {"text": "ปันผล 0.20 บาท", "status": "gap", "action": "§2"}]},
    {"ref": "broker:B2", "status": "unread"},
    {"ref": "thaivi:7", "status": "same_as", "same_as": "broker:B1", "note": "โพสต์เดียวกัน"}],
    "watchlist": [{"trigger": "x", "threshold": "y", "ext": ["broker:B1", "broker:B2"]}]}


class CheckExternal(unittest.TestCase):
    def test_clean(self):
        self.assertEqual(R.check_external(PK, NAR), [])

    def test_missing_item_and_old_format(self):
        n = copy.deepcopy(NAR)
        n["external"] = n["external"][:2] + ["free text"]
        p = R.check_external(PK, n)
        self.assertTrue(any("thaivi:7: found in the lake" in x for x in p))
        self.assertTrue(any("old free-text" in x for x in p))

    def test_claim_rules(self):
        n = copy.deepcopy(NAR)
        n["external"][0]["claims"] = [{"text": "a", "status": "confirmed"}, {"text": "b", "status": "gap"}, {"text": "c", "status": "maybe"}]
        p = R.check_external(PK, n)
        self.assertTrue(any("needs \"ours\"" in x for x in p))
        self.assertTrue(any("gap needs \"action\"" in x for x in p))
        self.assertTrue(any("needs text and status" in x for x in p))

    def test_unverified_and_unread_need_watchlist(self):
        n = copy.deepcopy(NAR)
        n["watchlist"][0]["ext"] = []
        p = R.check_external(PK, n)
        self.assertTrue(any("claim 2: unverified needs a watchlist" in x for x in p))
        self.assertTrue(any("unread item needs a watchlist" in x for x in p))

    def test_unread_only_for_unreadable(self):
        n = copy.deepcopy(NAR)
        n["external"][0] = {"ref": "broker:B1", "status": "unread"}
        self.assertTrue(any("readable — compare it" in x for x in R.check_external(PK, n)))

    def test_unknown_ref(self):
        n = copy.deepcopy(NAR)
        n["external"].append({"ref": "broker:ZZ", "status": "no_claim", "note": "x"})
        self.assertTrue(any("not an item of this data pack" in x for x in R.check_external(PK, n)))

    def test_section8_md(self):
        md = "\n".join(R.external_md(PK, NAR, False))
        self.assertIn("## 8.", md)
        self.assertIn("✓ ยืนยัน", md)
        self.assertIn("อ่านไม่ได้", md)
        self.assertIn("pop5888 ⭐", md)
        self.assertIn("ยืนยัน 1", md)

    def test_no_external_key_is_skipped(self):
        self.assertEqual(R.check_external({"ticker": "TST"}, {}), [])


if __name__ == "__main__":
    unittest.main()
