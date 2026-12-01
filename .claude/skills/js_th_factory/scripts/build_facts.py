r"""build_facts.py (S5) - central fact table FACTS.md from the extracted statements (no AI tokens).

    python -X utf8 build_facts.py RJH                 # -> reports\RJH\RJH-FACTS.md   (rebuilt each run)
    python -X utf8 build_facts.py RJH --years 4 --quarters 5

Rows: | # | item | value | unit | period | source (file:line) | tier |   consolidated (C) only, THB mn.
Tier: 1 = filing line, 2 = Jitta / compiled, D = derived by the extractor (Q4 = FY - 9M etc.; method in source).
The AI appends NotebookLM rows by hand under "## เพิ่มจาก NotebookLM (Tier 3 until checked)" - that block is kept on rebuild.
Writers (S6) read numbers ONLY from here, the deepdive digest and nlm_qa.md.

Factory mode (financials from extract_fs_lake.py, owner OK 27 Nov 2569): FACTORY_ITEMS (segments, selling, raw material,
inventory, domestic/export, CAPEX = cash paid only - memory.md L19), periods shown with month ranges via fiscal.display
(L17), default 5 years + 6 quarters, extractor flags NOTE TIE (L18) / CORE FX (L21) listed. Hospital output unchanged.
"""
import argparse, json, re, sys
from pathlib import Path

import fiscal

HERE = Path(__file__).resolve().parent
JS = json.loads((HERE.parent / "js_config.json").read_text(encoding="utf-8"))
WORK, REPORTS = Path(JS["work_root"]), Path(JS["reports_root"])

ITEMS = [("rev_hosp", "รายได้ค่ารักษาพยาบาล"), ("total_rev", "รายได้รวม"), ("cogs", "ต้นทุนค่ารักษาพยาบาล"),
         ("admin", "ค่าใช้จ่ายในการบริหาร"), ("other_income", "รายได้อื่น"), ("fin_cost", "ต้นทุนทางการเงิน"),
         ("np_owners", "กำไรสุทธิส่วนของบริษัทใหญ่"), ("cf_da", "ค่าเสื่อมราคาและค่าตัดจำหน่าย (งบกระแสเงินสด)"),
         ("cfo", "เงินสดจากการดำเนินงาน"), ("capex_ppe", "ซื้อที่ดิน อาคาร อุปกรณ์"), ("receivables", "ลูกหนี้การค้า"),
         ("cash", "เงินสด"), ("shares_out", "จำนวนหุ้น")]
FACTORY_ITEMS = [("rev_sales", "รายได้จากการขาย"), ("cogs", "ต้นทุนขาย"),
                 ("seg*_rev", "รายได้ส่วนงาน"), ("seg*_gp", "กำไรขั้นต้นส่วนงาน"),
                 ("selling", "ค่าใช้จ่ายในการขาย"), ("admin", "ค่าใช้จ่ายในการบริหาร"),
                 ("exp_rm", "วัตถุดิบใช้ไป"), ("exp_staff", "ค่าใช้จ่ายพนักงาน"), ("exp_tech_fee", "ค่าบริการทางเทคนิค"),
                 ("pbt", "กำไรก่อนภาษี"), ("tax", "ภาษีเงินได้"), ("np_owners", "กำไรสุทธิ"),
                 ("core_np", "กำไรปกติ (core, คำนวณโดย extractor)"),
                 ("cfo", "เงินสดจากการดำเนินงาน"), ("cf_da", "ค่าเสื่อมราคาและค่าตัดจำหน่าย (งบกระแสเงินสด)"),
                 ("capex_ppe", "CAPEX: ที่ดิน อาคารและอุปกรณ์"), ("capex_intang", "CAPEX: สินทรัพย์ไม่มีตัวตน"),
                 ("capex_mold", "CAPEX: ค่าแม่พิมพ์รอตัดจ่าย"),
                 ("inventory", "สินค้าคงเหลือ (งบฐานะ)"), ("inv_rm", "สินค้าคงเหลือ: วัตถุดิบ"),
                 ("inv_wip", "สินค้าคงเหลือ: งานระหว่างทำ"), ("inv_fg", "สินค้าคงเหลือ: สินค้าสำเร็จรูป"),
                 ("receivables", "ลูกหนี้การค้า"), ("payables", "เจ้าหนี้การค้า"),
                 ("cash", "เงินสด"), ("st_invest", "เงินลงทุนระยะสั้น / เงินฝากประจำ"),
                 ("rev_dom", "รายได้ในประเทศ"), ("rev_exp", "รายได้ส่งออก"), ("shares_out", "จำนวนหุ้น")]
FACTORY_FLAGS = ("CONFLICT", "RESTATED", "TIE FAIL", "NOTE TIE", "CORE FX")
# group filer (HTECH, financials.json group: true): NCI split shown so owners' profit is never compared with group-wide core
GROUP_LABELS = {"np_owners": "กำไรสุทธิส่วนของบริษัทใหญ่",
                "core_np": "กำไรปกติทั้งกลุ่ม ก่อนหัก NCI (core, คำนวณโดย extractor; ไม่เทียบกับกำไรส่วนบริษัทใหญ่)"}
GROUP_AFTER = {"np_owners": [("np", "กำไรสุทธิทั้งกลุ่ม (รวม NCI)"), ("np_nci", "กำไรส่วนของ NCI")],
               "exp_rm": [("exp_purchase_fg", "ซื้อสินค้าสำเร็จรูป (ค่าใช้จ่ายตามลักษณะ; ต้นทุนหลักของส่วนงานนำเข้า)")],
               "core_np": [("impairment", "ด้อยค่าค่าความนิยม ก่อนภาษี (ตัดออกจาก core เต็มจำนวน)")],
               "cash": [("equity_owners", "ส่วนของผู้ถือหุ้นบริษัทใหญ่"), ("equity_nci", "ส่วนได้เสียที่ไม่มีอำนาจควบคุม (NCI)"),
                        ("div_paid", "เงินปันผลจ่าย (บริษัท)"), ("div_nci", "เงินปันผลจ่ายให้ NCI โดยบริษัทย่อย")]}
HOSPITAL_FLAGS = ("CONFLICT", "RESTATED", "TIE FAIL")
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


def is_factory(d):
    return d.get("extractor") == "extract_fs_lake.py"


def items_for(d):
    if not is_factory(d):
        return ITEMS
    out = []
    for key, label in FACTORY_ITEMS:
        if key.startswith("seg*"):
            for sid, name in sorted(d.get("segments", {}).items()):
                out.append((sid + key[4:], "%s: %s" % (label, re.sub(r"^ส่วนงาน(ผลิตและจำหน่าย)?", "", name))))
        else:
            out.append((key, GROUP_LABELS.get(key, label) if d.get("group") else label))
            if d.get("group"):
                out += GROUP_AFTER.get(key, [])
    return out


def build_text(d, t, years=None, quarters=None, kept=""):
    """financials dict -> (FACTS.md text, rows, gaps, flags)"""
    fac = is_factory(d)
    years = years or (5 if fac else 4)
    quarters = quarters or (6 if fac else 5)
    label = (lambda p: fiscal.display(t, fiscal.from_key(p))) if fac else be
    facts = d["facts"]
    periods = ["FY%d" % y for y in d["years"][-years:]] + d["quarters"][-quarters:]
    rows, gaps = [], []
    for key, lab in items_for(d):
        for p in periods:
            f = facts.get("C|%s|%s" % (key, p))
            if f is None:
                gaps.append("%s %s" % (lab, label(p))); continue
            unit = "ล้านหุ้น" if key == "shares_out" else "ล้านบาท"
            rows.append((lab, f["v"], unit, label(p), f["src"].replace("|", "/"), tier(f["src"])))
    src_note = "data lake (extract_fs_lake.py)" if fac else "data lake + Thstock seed"
    lines = ["# %s - FACTS (งบรวม, ล้านบาท)" % t, "",
             "สร้างโดย build_facts.py จาก `%s_financials.json` (%s) · แหล่งงบ: %s · ห้ามแก้ตารางนี้ด้วยมือ" % (t, d.get("generated", ""), src_note), "",
             "| # | รายการ | ค่า | หน่วย | งวด | แหล่ง (file:line) | tier |", "|---|---|---:|---|---|---|---|"]
    for i, (lab, v, u, p, s, tr) in enumerate(rows, 1):
        lines.append("| %d | %s | %s | %s | %s | %s | %s |" % (i, lab, "{:,.2f}".format(v), u, p, s, tr))
    lines += ["", "## ช่องว่าง (หาไม่พบในงบ)", ""] + (["- " + g for g in gaps] or ["- ไม่มี"])
    want = FACTORY_FLAGS if fac else HOSPITAL_FLAGS
    flags = [f for f in d.get("flags", []) if any(k in f for k in want)]
    if flags:
        lines += ["", "## ธงจาก extractor (ตรวจก่อนใช้)", ""] + ["- " + f for f in flags[:25]]
    lines += ["", kept or (KEEP + " (Tier 3 until checked)\n\n| # | รายการ | ค่า | หน่วย | งวด | แหล่ง | tier |\n|---|---|---:|---|---|---|---|\n")]
    return "\n".join(lines), len(rows), len(gaps), len(flags)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("ticker")
    ap.add_argument("--years", type=int); ap.add_argument("--quarters", type=int)
    a = ap.parse_args(); t = a.ticker.upper()
    fin = WORK / t / "report" / ("%s_financials.json" % t)
    if not fin.is_file():
        sys.exit("STOP: %s missing - run lake_adapter.py then deepdive.py data first" % fin)
    d = json.loads(fin.read_text(encoding="utf-8"))
    out_dir = REPORTS / t; out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / ("%s-FACTS.md" % t)
    kept = ""
    if out.exists():
        old = out.read_text(encoding="utf-8")
        if KEEP in old:
            kept = old[old.index(KEEP):]
    text, n, g, fl = build_text(d, t, a.years, a.quarters, kept)
    out.write_text(text, encoding="utf-8")
    print("FACTS: %d rows, %d gaps, %d flags -> %s" % (n, g, fl, out))


if __name__ == "__main__":
    main()
