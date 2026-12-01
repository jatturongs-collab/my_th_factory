"""phase 3c: build_finance_sheet factory mode on the real TMW lake (skipped when the lake is not on this machine)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_finance_sheet as B  # noqa: E402
import extract_fs_lake as X  # noqa: E402

TMW_LAKE = Path(r"D:\data_lake\TH\TMW")
FACTSHEET = TMW_LAKE / "references" / "2026-10-14_FACTSHEET_set-data.json"


@unittest.skipUnless(TMW_LAKE.is_dir() and FACTSHEET.is_file(), "TMW lake not on this machine")
class TmwWorkbook(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ex, files = X.extract("TMW", TMW_LAKE)
        cls.fin = X.build_json(ex, files)
        d = Path(tempfile.mkdtemp())
        fp, ap = d / "TMW_financials.json", d / "TMW_assumptions.json"
        fp.write_text(json.dumps(cls.fin, ensure_ascii=False), encoding="utf-8")
        B.init_assumptions(cls.fin, str(FACTSHEET), str(ap))
        cls.asm = json.loads(ap.read_text(encoding="utf-8"))
        cls.xlsx, cls.md, cls.errors, cls.meta, cls.model, cls.calc = B.build(cls.fin, cls.asm, str(d))

    def test_factory_tabs_only(self):
        names = [ws.title for ws in self.model.wb.worksheets]
        self.assertNotIn("งบเฉพาะกิจการ (Separate)", names)
        self.assertNotIn("งบบริษัทย่อย (Subsidiaries)", names)
        for n in ("งบการเงิน (Statements)", "ส่วนงาน (Segments)", "สินค้าคงเหลือ (Inventory)", "ค่าใช้จ่ายตามลักษณะ (Nature)"):
            self.assertIn(n, names)

    def test_checks_pass_and_no_formula_errors(self):
        self.assertEqual(self.errors, [])
        cov = self.model.tabs["COVER"]
        res = {lab: self.calc.get(cov.name, addr) for lab, addr in self.model.cover_checks}
        self.assertGreaterEqual(len(res), 10)
        self.assertTrue(all("PASS" in str(v) for v in res.values()), res)
        self.assertEqual(self.meta["gaps"], "ไม่มี")

    def test_headers_have_month_ranges(self):              # memory.md L17
        C = self.model.tabs["C"]
        labels = [c.label for c in C.cols]
        self.assertIn("Q2/2569 (ก.ค.–ก.ย.69)", labels)
        A = self.model.tabs["A"]
        self.assertIn("FY2568 (เม.ย.68–มี.ค.69)", [c.label for c in A.cols])

    def test_rows_read_the_statements(self):
        C = self.model.tabs["C"]
        col = next(c for c in C.cols if c.per == "2026Q2").letter
        g = lambda rid: self.calc.get(C.name, f"{col}{C.rowmap[rid]}")
        self.assertAlmostEqual(g("rev_hosp"), 988.994)                         # Q2-2569 statements L89
        self.assertAlmostEqual(g("ebit"), 136.901, places=3)                   # = reported operating profit
        self.assertAlmostEqual(g("np_owners"), 111.3, places=3)
        self.assertAlmostEqual(g("core_np"), self.fin["facts"]["C|core_np|2026Q2"]["v"], places=4)

    def test_no_valuation_without_owner_approval(self):
        V = self.model.tabs["VAL"]
        self.assertTrue(self.model.val_partial)
        for rid in ("fair_v", "upside", "verdict", "ke", "m_pe"):
            self.assertNotIn(rid, V.rowmap)
        self.assertFalse(any("มูลค่าเหมาะสม" in lab for lab, _, _ in self.model.cover_kpi_rows))

    def test_capex_excludes_payables_for_assets(self):
        f = self.fin["facts"]
        A = self.model.tabs["A"]
        col = next(c for c in A.cols if c.per == "FY2025").letter
        want = -(f["C|capex_ppe|FY2025"]["v"] + f["C|capex_intang|FY2025"]["v"] + f["C|capex_mold|FY2025"]["v"])
        self.assertAlmostEqual(self.calc.get(A.name, f"{col}{A.rowmap['capex']}"), want, places=4)


if __name__ == "__main__":
    unittest.main()


class GroupFilerRows(unittest.TestCase):
    """HTECH: consolidated statements - NCI rows kept, FX loss + goodwill impairment inside EBIT (memory.md L28)."""
    def test_group_rows_and_ebit(self):
        import build_finance_sheet as B
        g = {s["id"]: s for s in B.factory_rows(group=True) if isinstance(s, dict)}
        single = {s["id"] for s in B.factory_rows() if isinstance(s, dict)}
        self.assertIn("eq_nci", g)
        self.assertNotIn("eq_nci", single)
        self.assertIn("บริษัทใหญ่", g["np_owners"]["label"])
        self.assertIn("-N([fx_exp])-N([gw_imp])", g["ebit"]["f"])
