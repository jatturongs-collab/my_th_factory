import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import extract_fs_lake as X  # noqa: E402
import mda_fx as M  # noqa: E402

T = {"TMW": 3}
TMW_LAKE = Path(r"D:\data_lake\TH\TMW")


class Levels(unittest.TestCase):
    def test_patterns_as_written_in_tmw_mda(self):          # text as it comes out of the PDFs (split 'ำ')
        cases = {
            "ขาดทุนจากอัตราแลกเปลี่ยนสกุลเงิน USD และสกุลเงิน\nYen จ านวนเงิน 28.85 ล้านบาท ประกอบด้วย": -28.85,
            "รายได้เบ็ดเตล็ด 5.19 ล้านบาท และก าไรจากอัตราแลกเปลี่ยน 16.38 ล้านบาท": 16.38,
            "เศษซาก 7.28 ล้านบาทและก าไร/ขาดทุน\nจากอัตราแลกเปลี่ยน 13.41 ล้านบาท": 13.41,
            "กำไรจากอัตรา\nแลกเปลี่ยนเพิ่มขึ้น 13.94 ล้านบาท รวม 16.36 ล้านบาท": 16.36,
        }
        for text, want in cases.items():
            got = M.levels(text)
            self.assertEqual([round(v, 2) for v, _, _ in got], [want], text)

    def test_a_change_is_not_a_level(self):
        self.assertEqual(M.levels("และก าไรจากอัตราแลกเปลี่ยนลดลง  10.58 ล้านบาท"), [])
        self.assertEqual(M.levels("ก าไร/ ขาดทุนจากอัตราแลกเปลี่ยน ค่าใช้จ่ายทางเงิน 2.71 ล้านบาท"), [])

    def test_ytd_key(self):
        self.assertEqual(M.ytd_key("Q1-2566"), "2023Q1")
        self.assertEqual(M.ytd_key("Q2-2567"), "6M2024")
        self.assertEqual(M.ytd_key("FY-2568"), "FY2025")


class CoreSource(unittest.TestCase):
    def test_mda_beats_cash_flow(self):
        ex = X.Extractor("TMW", T)
        base = {"np": 80.0, "pbt": 100.0, "tax": -20.0, "cf_fx_unreal": -10.0, "cfo": 50.0}
        for p in ("6M2024", "2024Q2"):
            for k, v in base.items():
                ex.facts["C|%s|%s" % (k, p)] = {"v": v, "src": "t", "rank": 0}
        ex.facts["C|fx_mda|6M2024"] = {"v": -28.85, "src": "MD&A", "rank": 0}
        ex.core_profit()
        self.assertAlmostEqual(ex.facts["C|fx_core_pl|6M2024"]["v"], -28.85)
        self.assertAlmostEqual(ex.facts["C|core_np|6M2024"]["v"], 80.0 + 28.85 * 0.8)
        self.assertAlmostEqual(ex.facts["C|fx_core_pl|2024Q2"]["v"], 10.0)       # no MD&A level -> cash flow
        self.assertIn("cash flow", ex.facts["C|core_np|2024Q2"]["src"])


@unittest.skipUnless(TMW_LAKE.is_dir(), "TMW lake not on this machine")
class TmwLake(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ex, _ = X.extract("TMW", TMW_LAKE)
        cls.f = cls.ex.facts

    def test_four_levels_found_and_checked(self):
        used = {key: v for per, key, v, src, status in self.ex.mda_fx if status == "used"}
        self.assertEqual({k: round(v, 2) for k, v in used.items()},
                         {"2023Q1": 16.36, "6M2023": 16.38, "9M2023": 13.41, "6M2024": -28.85})

    def test_derived_quarters_and_mixed_flag(self):
        self.assertAlmostEqual(self.f["C|fx_mda|2023Q3"]["v"], -2.97, places=2)   # 9M - 6M, both MD&A
        self.assertIn("MD&A", self.f["C|fx_core_pl|6M2024"]["src"])
        self.assertTrue(any(x.startswith("CORE FX mixed sources FY2023") for x in self.ex.flags))


if __name__ == "__main__":
    unittest.main()
