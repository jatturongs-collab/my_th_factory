import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fiscal  # noqa: E402

T = {"TMW": 3, "TFFIF": 9}          # table given explicitly: unit tests do not depend on the bot's csv
TMW_LAKE = Path(r"D:\data_lake\TH\TMW\filings")


class YearEnd(unittest.TestCase):
    def test_default_december(self):
        self.assertEqual(fiscal.fy_end_month("RJH", T), 12)
        self.assertEqual(fiscal.fy_end_month("tmw", T), 3)

    def test_real_csv_has_tmw_march(self):
        self.assertEqual(fiscal.fy_end_month("TMW"), 3)

    def test_csv_comments_and_bad_month(self):
        import tempfile, os
        d = tempfile.mkdtemp()
        p = os.path.join(d, "fy.csv")
        Path(p).write_text("ticker,fy_end_month\n# comment\nABC,6\n", encoding="utf-8")
        self.assertEqual(fiscal.load_table(p), {"ABC": 6})
        q = os.path.join(d, "bad.csv")
        Path(q).write_text("ticker,fy_end_month\nABC,13\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            fiscal.load_table(q)


class Windows(unittest.TestCase):
    def test_tmw_fy2568(self):   # AGENTS.md: TMW FY2568 = 1 Apr 2568 - 31 Mar 2569
        self.assertEqual(fiscal.fy_window("TMW", 2568, T), (date(2025, 4, 1), date(2026, 3, 31)))

    def test_tmw_quarters(self):
        self.assertEqual(fiscal.quarter_window("TMW", 1, 2568, T), (date(2025, 4, 1), date(2025, 6, 30)))
        self.assertEqual(fiscal.quarter_window("TMW", 2, 2569, T), (date(2026, 7, 1), date(2026, 9, 30)))
        self.assertEqual(fiscal.quarter_window("TMW", 3, 2568, T), (date(2025, 10, 1), date(2025, 12, 31)))
        self.assertEqual(fiscal.quarter_window("TMW", 4, 2568, T), (date(2026, 1, 1), date(2026, 3, 31)))

    def test_december_unchanged(self):
        self.assertEqual(fiscal.period_end("RJH", "Q3-2569", T), date(2026, 9, 30))
        self.assertEqual(fiscal.period_end("RJH", "FY-2569", T), date(2026, 12, 31))
        self.assertEqual(fiscal.period_end("RJH", "Q1-2569", T), date(2026, 3, 31))

    def test_september(self):
        self.assertEqual(fiscal.fy_window("TFFIF", 2568, T), (date(2025, 10, 1), date(2026, 9, 30)))
        self.assertEqual(fiscal.period_end("TFFIF", "Q1-2568", T), date(2025, 12, 31))

    def test_q4_equals_fy_and_one_report(self):
        for lab in ("Q4-2568", "FY-2568", "2568", "2568Q4"):
            self.assertEqual(fiscal.period_end("TMW", lab, T), date(2026, 3, 31), lab)

    def test_bad_label(self):
        with self.assertRaises(ValueError):
            fiscal.parse_period("H1-2568")


class Lookup(unittest.TestCase):
    def test_quarter_of(self):
        self.assertEqual(fiscal.period_of("TMW", date(2026, 11, 26), T), "Q3-2569")
        self.assertEqual(fiscal.period_of("TMW", date(2026, 2, 1), T), "Q4-2568")
        self.assertEqual(fiscal.period_of("TMW", date(2026, 4, 1), T), "Q1-2569")
        self.assertEqual(fiscal.period_of("RJH", date(2026, 11, 26), T), "Q4-2569")

    def test_is_period_end(self):
        self.assertTrue(fiscal.is_period_end("TMW", date(2026, 3, 31), T))
        self.assertFalse(fiscal.is_period_end("TMW", date(2026, 12, 30), T))

    def test_shift(self):
        self.assertEqual(fiscal.prev_quarter("Q1-2569"), "Q4-2568")
        self.assertEqual(fiscal.next_quarter("Q4-2568"), "Q1-2569")
        self.assertEqual(fiscal.shift("Q2-2569", -4), "Q2-2568")
        self.assertEqual(fiscal.shift("FY-2568", 1), "FY-2569")

    def test_sort_and_same(self):
        labs = ["Q1-2569", "FY-2568", "Q3-2568", "Q4-2568"]
        self.assertEqual(sorted(labs, key=fiscal.sort_key), ["Q3-2568", "Q4-2568", "FY-2568", "Q1-2569"])
        self.assertEqual(fiscal.same_period_labels("FY-2568"), {"Q4-2568", "FY-2568", "2568"})


class Annual(unittest.TestCase):
    def test_december_opens_1_may(self):         # same as the hospital rule
        self.assertEqual(fiscal.annual_open("RJH", 2568, T), date(2026, 5, 1))
        self.assertEqual(fiscal.annual_fy("RJH", date(2026, 4, 30), T), 2567)
        self.assertEqual(fiscal.annual_fy("RJH", date(2026, 5, 1), T), 2568)

    def test_march_opens_1_august(self):
        self.assertEqual(fiscal.annual_open("TMW", 2568, T), date(2026, 8, 1))
        self.assertEqual(fiscal.annual_fy("TMW", date(2026, 11, 26), T), 2568)
        self.assertEqual(fiscal.annual_fy("TMW", date(2026, 7, 31), T), 2567)


class Headers(unittest.TestCase):
    def test_thai_english(self):
        txt = "| ณ วันที่ 30 กันยายน 2568 |\n| สำหรับงวดหกเดือนสิ้นสุดวันที่ 30 กันยายน 2568 |\nAs at 30 September 2025\n"
        self.assertEqual(fiscal.header_end(txt), (date(2025, 9, 30), 3, 1))

    def test_majority_beats_first_line(self):    # old template sheet first (TMW FY-2568 statements.xls)
        txt = "ณ วันที่ 31 มีนาคม 2557\n" + "ณ วันที่ 31 มีนาคม 2569\n" * 3 + "ณ วันที่ 31 มีนาคม 2568\n"
        self.assertEqual(fiscal.header_end(txt)[0], date(2026, 3, 31))

    def test_no_header(self):
        self.assertIsNone(fiscal.header_end("งบแสดงฐานะการเงิน\n"))


@unittest.skipUnless(TMW_LAKE.is_dir(), "TMW lake not on this machine")
class TmwLake(unittest.TestCase):
    """every TMW FS .txt in the lake: name date = fiscal period end = statement header date (L14)"""

    def test_all_periods(self):
        import re
        rx = re.compile(r"^(\d{4}-\d{2}-\d{2})_FS_(Q[1-4]-25\d\d|FY-25\d\d)_(statements|notes|auditor-report)(_en)?\.txt$")
        periods = set()
        for f in sorted(TMW_LAKE.glob("*_FS_*.txt")):
            m = rx.match(f.name)
            self.assertTrue(m, f.name)
            d, per = date.fromisoformat(m.group(1)), m.group(2)
            periods.add(per)
            self.assertEqual(fiscal.period_end("TMW", per), d, f.name)
            h = fiscal.header_end(f.read_text(encoding="utf-8", errors="ignore"))
            self.assertIsNotNone(h, f.name)
            self.assertEqual(h[0], d, f.name)
        self.assertGreaterEqual(len(periods), 20)


if __name__ == "__main__":
    unittest.main()


class Display(unittest.TestCase):                   # memory.md L17
    def test_month_ranges(self):
        self.assertEqual(fiscal.display("TMW", "FY-2568", T), "FY2568 (เม.ย.68–มี.ค.69)")
        self.assertEqual(fiscal.display("TMW", "Q2-2569", T), "Q2/2569 (ก.ค.–ก.ย.69)")
        self.assertEqual(fiscal.display("TMW", "6M-2569", T), "6M/2569 (เม.ย.–ก.ย.69)")
        self.assertEqual(fiscal.from_key("FY2025"), "FY-2568")
        self.assertEqual(fiscal.from_key("2026Q2"), "Q2-2569")
