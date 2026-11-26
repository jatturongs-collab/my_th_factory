r"""build_facts.py (S5) - central fact table FACTS.md from the extracted statements (no AI tokens).

    python -X utf8 build_facts.py RJH                 # -> reports\RJH\RJH-FACTS.md   (rebuilt each run)
    python -X utf8 build_facts.py RJH --years 4 --quarters 5

Rows: | # | item | value | unit | period | source (file:line) | tier |   consolidated (C) only, THB mn.
Tier: 1 = filing line, 2 = Jitta / compiled, D = derived by the extractor (Q4 = FY - 9M etc.; method in source).
The AI appends NotebookLM rows by hand under "## เพิ่มจาก NotebookLM (Tier 3 until checked)" - that block is kept on rebuild.
Writers (S6) read numbers ONLY from here, the deepdive digest and nlm_qa.md.
"""
import argparse, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
JS = json.loads((HERE.parent / "js_config.json").read_text(encoding="utf-8"))
WORK, REPORTS = Path(JS["work_root"]), Path(JS["reports_root"])

ITEMS = [("rev_hosp", "รายได้ค่ารักษาพยาบาล"), ("total_rev", "รายได้รวม"), ("cogs", "ต้นทุนค่ารักษาพยาบาล"),
         ("admin", "ค่าใช้จ่ายในการบริหาร"), ("other_income", "รายได้อื่น"), ("fin_cost", "ต้นทุนทางการเงิน"),
         ("np_owners", "กำไรสุทธิส่วนของบริษัทใหญ่"), ("cf_da", "ค่าเสื่อมราคาและค่าตัดจำหน่าย (งบกระแสเงินสด)"),
         ("cfo", "เงินสดจากการดำเนินงาน"), ("capex_ppe", "ซื้อที่ดิน อาคาร อุปกรณ์"), ("receivables", "ลูกหนี้การค้า"),
         ("cash", "เงินสด"), ("shares_out", "จำนวนหุ้น")]
KEEP = "## เพิ่มจาก NotebookLM"


def be(p):
    m = re.fullmatch(r"(\d{4})Q([1-4])", p)
    if m:
        return "Q%s/%d" % (m.group(2), int(m.group(1)) + 543)
    m = re.fullmatch(r"FY(\d{4})", p)
    return "FY%d" % (int(m.group(1)) + 543) if m else p


def tier(src):
    s = src.lower()
    if s.startswith("jitta"):
        return "2"
    if s.startswith("derived") or "derived" in s:
        return "D"
    return "1" if re.search(r":L\d+", src) else "2"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("ticker")
    ap.add_argument("--years", type=int, default=4); ap.add_argument("--quarters", type=int, default=5)
    a = ap.parse_args(); t = a.ticker.upper()
    fin = WORK / t / "report" / ("%s_financials.json" % t)
    if not fin.is_file():
        sys.exit("STOP: %s missing - run lake_adapter.py then deepdive.py data first" % fin)
    d = json.loads(fin.read_text(encoding="utf-8"))
    facts = d["facts"]
    periods = ["FY%d" % y for y in d["years"][-a.years:]] + d["quarters"][-a.quarters:]
    rows, gaps = [], []
    for key, label in ITEMS:
        for p in periods:
            f = facts.get("C|%s|%s" % (key, p))
            if f is None:
                gaps.append("%s %s" % (label, be(p))); continue
            unit = "ล้านหุ้น" if key == "shares_out" else "ล้านบาท"
            rows.append((label, f["v"], unit, be(p), f["src"].replace("|", "/"), tier(f["src"])))
    out_dir = REPORTS / t; out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / ("%s-FACTS.md" % t)
    kept = ""
    if out.exists():
        old = out.read_text(encoding="utf-8")
        if KEEP in old:
            kept = old[old.index(KEEP):]
    lines = ["# %s - FACTS (งบรวม, ล้านบาท)" % t, "",
             "สร้างโดย build_facts.py จาก `%s` (%s) · แหล่งงบ: data lake + Thstock seed · ห้ามแก้ตารางนี้ด้วยมือ" % (fin.name, d.get("generated", "")), "",
             "| # | รายการ | ค่า | หน่วย | งวด | แหล่ง (file:line) | tier |", "|---|---|---:|---|---|---|---|"]
    for i, (lab, v, u, p, s, tr) in enumerate(rows, 1):
        lines.append("| %d | %s | %s | %s | %s | %s | %s |" % (i, lab, "{:,.2f}".format(v), u, p, s, tr))
    lines += ["", "## ช่องว่าง (หาไม่พบในงบ)", ""] + (["- " + g for g in gaps] or ["- ไม่มี"])
    flags = [f for f in d.get("flags", []) if any(k in f for k in ("CONFLICT", "RESTATED", "TIE FAIL"))]
    if flags:
        lines += ["", "## ธงจาก extractor (ตรวจก่อนใช้)", ""] + ["- " + f for f in flags[:25]]
    lines += ["", kept or (KEEP + " (Tier 3 until checked)\n\n| # | รายการ | ค่า | หน่วย | งวด | แหล่ง | tier |\n|---|---|---:|---|---|---|---|\n")]
    out.write_text("\n".join(lines), encoding="utf-8")
    print("FACTS: %d rows, %d gaps, %d flags -> %s" % (len(rows), len(gaps), len(flags), out))


if __name__ == "__main__":
    main()
