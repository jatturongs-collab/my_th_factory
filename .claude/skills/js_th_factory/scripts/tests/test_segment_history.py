import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import segment_history as SH  # noqa: E402

FIN = {"segments": {"seg1": "ส่วนงานผลิตและจำหน่ายผลิตภัณฑ์พลาสติก", "seg2": "ส่วนงานผลิตและจำหน่ายผลิตภัณฑ์แมกนีเซียม"},
       "facts": {}}
for y, (r1, g1, r2, g2) in {2024: (100.0, 10.0, 300.0, 90.0), 2025: (90.0, 9.0, 410.0, 110.0)}.items():
    for k, v in {"seg1_rev": r1, "seg1_gp": g1, "seg2_rev": r2, "seg2_gp": g2, "rev_sales": r1 + r2,
                 "cogs": -(r1 + r2 - g1 - g2), "np": 50.0}.items():
        FIN["facts"]["C|%s|FY%d" % (k, y)] = {"v": v, "src": "t"}


class History(unittest.TestCase):
    def test_mix_and_order(self):
        h = SH.history(FIN, "TMW")
        self.assertEqual([s["id"] for s in h["segments"]], ["seg2", "seg1"])      # fixed entity order (Mg = slot 1)
        c = h["cols"][-1]
        self.assertEqual(c["label"], "FY2568 (เม.ย.68–มี.ค.69)")
        self.assertAlmostEqual(c["seg"]["seg2"]["share"], 410 / 500)
        self.assertAlmostEqual(c["seg"]["seg2"]["gp_share"], 110 / 119)
        self.assertAlmostEqual(c["gpm"], 119 / 500)

    def test_svg_has_three_panels_no_dual_axis(self):
        svg = SH.svg(SH.history(FIN, "TMW"), "TMW")
        self.assertEqual(svg.count('class="t"'), 3)
        self.assertIn("<title>", svg)
        self.assertIn("--series-1:#2a78d6", svg)


if __name__ == "__main__":
    unittest.main()
