import sys
import unittest
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import PatternFill

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import deepdive_workbook as W  # noqa: E402


class Stripe(unittest.TestCase):
    def test_zebra_per_table_keeps_fills_and_greys_yoy(self):
        wb = Workbook(); ws = wb.active
        ws.append(["ล้านบาท", "Q1", "Q2"]); ws["A1"].fill = PatternFill("solid", fgColor="1F3864")  # header
        ws.append(["รายได้", 1.0, 2.0])
        ws.append(["YoY", 0.1, "=C2/B2-1"])
        ws.append(["กำไร", 3.0, 4.0])
        ws.append([None])                                   # gap -> next table counts from 1 again
        ws.append(["ต้นทุน", 5.0, 6.0])
        ws.append(["GP", 7.0, 8.0])
        W.stripe(wb)
        tinted = lambda r: ws.cell(r, 1).fill.fill_type == "solid" and ws.cell(r, 1).fill.fgColor.rgb.endswith(W.ZEBRA)
        self.assertEqual([tinted(r) for r in (2, 3, 4, 6, 7)], [False, True, False, False, True])
        self.assertTrue(ws["A1"].fill.fgColor.rgb.endswith("1F3864"))
        self.assertTrue(ws["B3"].font.italic)
        self.assertEqual(ws["C3"].value, "=C2/B2-1")


if __name__ == "__main__":
    unittest.main()
