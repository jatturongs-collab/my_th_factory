"""Guards added 30 Nov 2569: nlm_ask lock (memory.md L31), stock-dir default (L34), factory render only when CLEAN."""
import argparse
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data_roots as DR  # noqa: E402  (thstock_dir / sector_dir from js_config.json; owner 1 Dec 2569)
HAVE_ROOT = DR.available()
import nlm_ask as NA  # noqa: E402
DD = None
if HAVE_ROOT:
    import deepdive as DD  # noqa: E402


class NlmLock(unittest.TestCase):
    def test_second_run_stops(self):
        with tempfile.TemporaryDirectory() as d:
            lk = Path(d) / "nlm_ask.lock"
            self.assertEqual(NA.acquire(lk), (True, ""))
            ok, why = NA.acquire(lk)
            self.assertFalse(ok)
            self.assertIn("STOP", why)

    def test_stale_lock_is_taken_over(self):
        with tempfile.TemporaryDirectory() as d:
            lk = Path(d) / "nlm_ask.lock"
            lk.write_text("pid 1", encoding="utf-8")
            old = time.time() - 4 * 3600
            os.utime(lk, (old, old))
            ok, note = NA.acquire(lk)
            self.assertTrue(ok)
            self.assertIn("stale", note)

    def test_answered(self):
        txt = "# X\n\n### Q1 [L0] question\n\nanswer\n"
        self.assertTrue(NA.answered(txt, "Q1"))
        self.assertFalse(NA.answered(txt, "Q10"))
        self.assertFalse(NA.answered(txt, "Q"))


@unittest.skipUnless(HAVE_ROOT, "thstock_dir / sector_dir not here")
class StockDir(unittest.TestCase):
    def test_default_is_work_dir(self):
        path, msg = DD.resolve_stock_dir("UTP", None, "/w/UTP", True)
        self.assertEqual(path, "/w/UTP")
        self.assertIn("L34", msg)

    def test_no_work_dir_falls_back(self):
        self.assertEqual(DD.resolve_stock_dir("RJH", None, None, False), (None, None))

    def test_wrong_dir_for_factory_stops(self):
        path, msg = DD.resolve_stock_dir("UTP", "/ai/Thstock/UTP", "/w/UTP", True)
        self.assertIsNone(path)
        self.assertTrue(msg.startswith("STOP"))

    def test_same_dir_or_hospital_passes(self):
        self.assertEqual(DD.resolve_stock_dir("UTP", "/w/UTP", "/w/UTP", True), ("/w/UTP", None))
        self.assertEqual(DD.resolve_stock_dir("RJH", "/t/RJH", "/w/RJH", False), ("/t/RJH", None))


@unittest.skipUnless(HAVE_ROOT, "thstock_dir / sector_dir not here")
class RenderOnce(unittest.TestCase):
    def _render(self, probs, allow):
        import render_deepdive_factory as RF
        a = argparse.Namespace(ticker="TMW", narrative=None, auto=False, version=None, allow_issues=allow)
        PF = mock.Mock()
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(DD, "factory_pack", return_value={"ticker": "TMW"}), \
                mock.patch.object(DD.S, "load_json", return_value={"headline": "x"}), \
                mock.patch.object(RF, "check", return_value=probs), \
                mock.patch.object(RF, "write", return_value=("a.md", "a.html")) as w:
            rc = DD.factory_render(d, a, PF)
        return rc, w.called

    def test_issues_stop_render(self):
        self.assertEqual(self._render(["x: '1,234' not in data pack"], False), (1, False))

    def test_allow_issues_renders(self):
        self.assertEqual(self._render(["x"], True), (0, True))

    def test_clean_renders(self):
        self.assertEqual(self._render([], False), (0, True))


if __name__ == "__main__":
    unittest.main()
