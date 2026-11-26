r"""oppday_chart_extract.py - quarterly expenses by nature from the Oppday slide "ค่าใช้จ่ายตามลักษณะเทียบรายได้".

    python -X utf8 oppday_chart_extract.py VIH            # writes work\VIH\report\VIH_nature_q.json and prints the checks

Why (memory.md L1, L2, L3, L6): the annual notes give expenses by nature only once a year; the interim notes (TAS 34)
leave them out. Each Oppday deck shows the same table with the latest quarter and the year to date, so the decks in the
lake give a quarterly series. Numbers are read by POSITION (PyMuPDF words: column = nearest header x, row = label y),
never from the unlabelled .txt. Every value is Tier 2 (management slide, not audited) and keeps file + page + x,y.

Reconciliation (L2), a failure is REVIEW (owner decides), never silently fixed:
  (a) Q1 + Q2 (+ Q3) = 6M / 9M from the deck of that quarter (+-1 THB thousand per item from rounding)
  (b) 9M + Q4 = FY (Q4 deck) for the same year
  (c) FY on the slide vs the audited annual note (financials.json C|exp_*|FY); revenue vs C|rev_hosp (statements win)
Columns such as "2567 ตัดผลกระทบออก" (management-adjusted) are skipped.
"""
import glob
import json
import os
import re
import sys
from pathlib import Path

import pymupdf

HERE = Path(__file__).resolve().parent
JS = json.loads((HERE.parent / "js_config.json").read_text(encoding="utf-8"))
CFG = json.loads(Path(r"D:\.AI\mydata_bot\config\config.json").read_text(encoding="utf-8"))
TITLE = "ค่าใช้จ่ายตามลักษณะ"
ROWS = [("rev_hosp", ("รายได้",)), ("exp_staff", ("เงินเดือน",)), ("exp_da", ("ค่าเสื่อม", "ค่าเสืcอม", "ค่าเส")),
        ("exp_doctor", ("ค่าธรรมเนียมแพทย์",)), ("exp_referral", ("ส่งต่อ",)), ("exp_medicine", ("ยา",))]
NUM = re.compile(r"^\(?-?[\d,\.]+\)?$")


def num(s):
    """'2,370.800' on the Q3-2569 slide is 2,370,800 (thousand separator typed as a dot)."""
    s = s.strip("()")
    if re.fullmatch(r"\d{1,3}([,.]\d{3})+", s):
        return float(s.replace(",", "").replace(".", "")), ("." in s)
    try:
        return float(s.replace(",", "")), False
    except ValueError:
        return None, False


def period(label):
    """header words -> period key (CE, like financials.json) or None for adjusted / unknown columns."""
    t = " ".join(label)
    if "ตัดผลกระทบ" in t:
        return None
    y = re.findall(r"25\d\d", t)
    if not y:
        return None
    ce = int(y[-1]) - 543
    m = re.search(r"Q([1-4])", t)
    if m:
        return "%dQ%s" % (ce, m.group(1))
    m = re.search(r"([369])M", t)
    if m:
        return "%sM%d" % (m.group(1), ce)
    return "FY%d" % ce


def headers(words):
    """cluster header words (y < 210, right side) by x into columns."""
    hw = sorted([w for w in words if w[1] < 210 and w[0] > 600 and (re.search(r"25\d\d|Q[1-4]|[369]M|ACTUAL|ตัดผลกระทบ|ออก", w[4]))],
                key=lambda w: w[0])
    cols = []
    for w in hw:
        xc = (w[0] + w[2]) / 2
        if cols and abs(cols[-1]["x"] - xc) < 60:
            c = cols[-1]
            c["words"].append(w[4]); c["x"] = (c["x"] * c["n"] + xc) / (c["n"] + 1); c["n"] += 1
        else:
            cols.append({"x": xc, "n": 1, "words": [w[4]]})
    for c in cols:
        c["period"] = period(c["words"])
    return cols


def read_deck(pdf):
    d = pymupdf.open(pdf)
    for i, p in enumerate(d):
        t = p.get_text()
        if TITLE not in t or "TO REVENUE" not in t:
            continue
        W = p.get_text("words")
        cols = headers(W)
        out, notes = {}, []
        for key, kws in ROWS:
            lab = [w for w in W if w[0] < 600 and any(k in w[4] for k in kws) and "%" not in w[4]]
            if key == "exp_medicine":                       # "ยา" alone also matches other words: take the label starting with ยา
                lab = [w for w in lab if w[4].startswith("ยา")]
            if key == "rev_hosp":
                lab = [w for w in lab if w[4].startswith("รายได้")]
            if not lab:
                notes.append("row %s not found" % key); continue
            y = min(lab, key=lambda w: w[1])[1]
            vals = [w for w in W if w[0] > 600 and abs(w[1] - y) < 14 and NUM.match(w[4]) and "%" not in w[4]]
            for w in vals:
                xc = (w[0] + w[2]) / 2
                c = min(cols, key=lambda c: abs(c["x"] - xc))
                if abs(c["x"] - xc) > 80 or not c["period"]:
                    continue
                v, dotfix = num(w[4])
                if v is None:
                    continue
                src = "%s p.%d (x%d,y%d) Tier 2" % (os.path.basename(pdf), i + 1, xc, w[1])
                if dotfix:
                    notes.append("%s %s: slide shows %r, read as %s (thousand separator typed as '.')" % (key, c["period"], w[4], f"{v:,.0f}"))
                out.setdefault(key, {})[c["period"]] = {"v": v / 1000.0, "src": src}
        return {"file": os.path.basename(pdf), "page": i + 1, "columns": [c["period"] for c in cols], "values": out, "notes": notes}
    return None


def deck_quarter(name):
    m = re.search(r"_Oppday_Q([1-4])-(25\d\d)_slides\.pdf$", name)
    return ("%dQ%s" % (int(m.group(2)) - 543, m.group(1))) if m else None


def main():
    t = sys.argv[1].upper()
    lake = Path(CFG["data_lake_dir"]) / "TH" / t / "transcripts"
    rep = Path(JS["work_root"]) / t / "report"
    decks = []
    for pdf in sorted(glob.glob(str(lake / "*_Oppday_Q[1-4]-25[0-9][0-9]_slides.pdf"))):
        r = read_deck(pdf)
        if r:
            r["quarter"] = deck_quarter(os.path.basename(pdf)); decks.append(r)
    # the deck of quarter q is the source for q and its YTD; FY from the newest deck that shows it
    series = {}
    for r in decks:
        q = r["quarter"]
        for key, per in r["values"].items():
            for p, v in per.items():
                own = p == q or (p[1] == "M" and p.endswith(q[:4])) or p.startswith("FY")
                if own and (p not in series.get(key, {}) or p.startswith("FY")):
                    series.setdefault(key, {})[p] = v
    fin = json.loads((rep / ("%s_financials.json" % t)).read_text(encoding="utf-8"))["facts"]
    checks = []

    def chk(name, a, b, tol):
        ok = a is not None and b is not None and abs(a - b) <= tol
        checks.append({"check": name, "a": a, "b": b, "diff": None if a is None or b is None else round(a - b, 3),
                       "result": "PASS" if ok else ("MISSING" if a is None or b is None else "REVIEW")})

    years = sorted({p[:4] for s in series.values() for p in s if re.fullmatch(r"\d{4}Q[1-4]", p)})
    for key, s in series.items():
        g = lambda p: s.get(p, {}).get("v")
        for y in years:
            q = [g("%sQ%d" % (y, i)) for i in (1, 2, 3, 4)]
            if g("6M" + y) is not None:
                chk("%s Q1+Q2 = 6M%s" % (key, y), (q[0] or 0) + (q[1] or 0) if None not in q[:2] else None, g("6M" + y), 0.002)
            if g("9M" + y) is not None:
                chk("%s Q1+Q2+Q3 = 9M%s" % (key, y), sum(q[:3]) if None not in q[:3] else None, g("9M" + y), 0.003)
            if g("FY" + y) is not None and g("9M" + y) is not None and q[3] is not None:
                chk("%s 9M + Q4 = FY%s" % (key, y), g("9M" + y) + q[3], g("FY" + y), 0.002)
            fy = fin.get("C|%s|FY%s" % (key, y))
            if fy and g("FY" + y) is not None:
                chk("%s FY%s slide vs annual note/statements" % (key, y), g("FY" + y), fy["v"], 0.01)
        if key == "rev_hosp":
            for p, v in s.items():
                f = fin.get("C|rev_hosp|%s" % p)
                if f and re.fullmatch(r"\d{4}Q[1-4]", p):
                    chk("rev_hosp %s slide vs statements" % p, v["v"], f["v"], 0.01)
        if key == "exp_da":                                # D&A on the slide vs cash-flow D&A (quarter derived from YTD)
            for p, v in s.items():
                f = fin.get("C|cf_da|%s" % p)
                if f:
                    chk("exp_da %s slide vs cash flow" % p, v["v"], f["v"], 0.5)
    out = {"ticker": t, "unit": "THB million (slide in THB thousand / 1000)", "tier": 2,
           "source": "Oppday slide 'ค่าใช้จ่ายตามลักษณะเทียบรายได้' read by position (oppday_chart_extract.py)",
           "decks": [{k: r[k] for k in ("file", "page", "quarter", "columns", "notes")} for r in decks],
           "series": series, "checks": checks}
    p = rep / ("%s_nature_q.json" % t)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    qs = sorted({k for s in series.values() for k in s if re.fullmatch(r"\d{4}Q[1-4]", k)})
    print("decks %d | quarters %s" % (len(decks), ", ".join(qs)))
    for r in decks:
        for n in r["notes"]:
            print("  note %s: %s" % (r["file"], n))
    bad = [c for c in checks if c["result"] != "PASS"]
    print("checks %d, PASS %d, REVIEW/MISSING %d" % (len(checks), len(checks) - len(bad), len(bad)))
    for c in bad:
        print("  %s %s  a=%s b=%s diff=%s" % (c["result"], c["check"], c["a"], c["b"], c["diff"]))
    print("->", p)


if __name__ == "__main__":
    main()
