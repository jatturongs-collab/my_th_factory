r"""leading_cipa.py - CIPA camera shipments as a leading indicator of a camera-parts segment (owner 26 Nov 2569).

    python -X utf8 leading_cipa.py TMW                          # -> reports\TMW\TMW_leading_<last Q>.md + work json
    python -X utf8 leading_cipa.py TMW --scenario -20 -10 0     # CIPA YoY assumptions (%) for the next quarters
    python -X utf8 leading_cipa.py TMW --print                  # print only, write nothing

What it does (all numbers from files, nothing typed in):
  1 CIPA monthly (D:\data_lake\etc\sectors\Digital-camera\cipa\cipa_monthly.csv, Tier 3) summed into the stock's
    FISCAL quarters with fiscal.py (TMW: Apr-Jun, Jul-Sep, Oct-Dec, Jan-Mar); a quarter counts only with all 3 months.
  2 Backtest: CIPA YoY vs the segment's revenue YoY (work\<T>\report\<T>_financials.json, notes Tier 1) per quarter;
    sign hit rate, and beta = least-squares slope through the origin (segment YoY = beta x CIPA YoY).
  3 Nowcast: the first quarter not yet reported - CIPA months already published vs the same months a year earlier.
  4 Hypotheses for the next 1-2 quarters: base = the segment's revenue in the same quarter a year earlier;
    segment = base x (1 + beta x CIPA YoY assumption). Assumptions: --scenario, else DEFAULT = latest full quarter
    YoY, CIPA year-to-date YoY and 0% (labelled DEFAULT - the owner sets them).
Tier 3 by construction: the output is a lead for thesis.md section 4/5 and the quarterly report's leading-indicator
section, never a table figure. Small samples (n < 8) are stated in the output.
"""
import argparse, csv, json, re, sys
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fiscal  # noqa: E402

JS = json.loads((HERE.parent / "js_config.json").read_text(encoding="utf-8"))
CFG = json.loads(Path(r"D:\.AI\mydata_bot\config\config.json").read_text(encoding="utf-8"))
WORK, REPORTS = Path(JS["work_root"]), Path(JS["reports_root"])
CIPA_CSV = Path(CFG["data_lake_dir"]) / "etc" / "sectors" / "Digital-camera" / "cipa" / "cipa_monthly.csv"

# which segment a camera indicator leads (business fact from the filings: TMW Mg segment = camera body frames,
# One Report 2568 L1142-1148). Add a stock here only with a filing reference.
SEGMENT = {"TMW": ("seg2", "แมกนีเซียม (โครงกล้อง)", "One Report 2568 L1142-1148")}
SERIES = [("ilc", "shipment_world", "กล้องเปลี่ยนเลนส์ได้ ทั่วโลก"), ("ilc_mirrorless", "shipment_world", "mirrorless ทั่วโลก"),
          ("ilc", "shipment_ex_japan", "กล้องเปลี่ยนเลนส์ได้ ไม่รวมญี่ปุ่น"), ("ilc", "shipment_china", "กล้องเปลี่ยนเลนส์ได้ จีน"),
          ("dsc_total", "shipment_world", "กล้องดิจิทัลรวม ทั่วโลก"), ("builtin_lens", "shipment_world", "กล้องเลนส์ติดตัว ทั่วโลก")]
MAIN = ("ilc", "shipment_world")
MEASURES = (("units", "จำนวนเครื่อง"), ("value_kjpy", "มูลค่าเยน"))


# ------------------------------------------------------------------ data
def load_cipa(path=CIPA_CSV):
    """{(product, flow, measure): {'YYYY-MM': value}} monthly rows only"""
    out = defaultdict(dict)
    with Path(path).open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["span"] == "month" and r["value"] not in ("", None):
                out[(r["product"], r["flow"], r["measure"])][r["month"]] = float(r["value"])
    return out


def quarterize(ticker, monthly, table=None):
    """{'YYYY-MM': v} -> {label 'Q2-2569': (sum, months, [month list])} by the stock's fiscal quarters"""
    acc = defaultdict(lambda: [0.0, []])
    for mo, v in monthly.items():
        y, m = map(int, mo.split("-"))
        lab = fiscal.period_of(ticker, date(y, m, 1), table)
        acc[lab][0] += v
        acc[lab][1].append(mo)
    return {k: (v[0], len(v[1]), sorted(v[1])) for k, v in acc.items()}


def yoy(q, lab):
    """% change vs the same fiscal quarter a year earlier; None unless both quarters have 3 months"""
    prev = fiscal.shift(lab, -4)
    if lab in q and prev in q and q[lab][1] == 3 and q[prev][1] == 3 and q[prev][0]:
        return (q[lab][0] / q[prev][0] - 1) * 100
    return None


def seg_series(fin, seg):
    """{label: revenue} of the segment, quarterly keys only"""
    out = {}
    for k, v in fin["facts"].items():
        e, key, p = k.split("|")
        if key == "%s_rev" % seg and re.fullmatch(r"\d{4}Q[1-4]", p):
            out[fiscal.from_key(p)] = (v["v"], v["src"])
    return out


def beta_through_origin(pairs):
    sxx = sum(x * x for x, _ in pairs)
    return sum(x * y for x, y in pairs) / sxx if sxx else None


# ------------------------------------------------------------------ analysis
def backtest(ticker, cipa, seg, table=None):
    rows, pairs = [], []
    sq = {k: v for k, v in quarterize(ticker, cipa.get(MAIN + ("units",), {}), table).items()}
    for lab in sorted(seg, key=fiscal.sort_key):
        prev = fiscal.shift(lab, -4)
        sy = (seg[lab][0] / seg[prev][0] - 1) * 100 if prev in seg and seg[prev][0] else None
        cy = yoy(sq, lab)
        if lab not in sq:                               # no CIPA month in this quarter: nothing to compare
            continue
        row = {"q": lab, "seg": seg[lab][0], "seg_yoy": sy, "cipa_units": sq.get(lab, (None,))[0], "cipa_yoy": cy}
        for (p, fl, _), in ((s,) for s in SERIES):
            for m, _ in MEASURES:
                row["%s|%s|%s" % (p, fl, m)] = yoy(quarterize(ticker, cipa.get((p, fl, m), {}), table), lab)
        rows.append(row)
        if cy is not None and sy is not None:
            pairs.append((cy, sy))
    hits = sum(1 for x, y in pairs if (x >= 0) == (y >= 0))
    return rows, pairs, hits


def nowcast(ticker, cipa, seg, table=None):
    """first quarter after the last reported segment quarter: CIPA months already out vs same months a year ago"""
    last = max(seg, key=fiscal.sort_key)
    nxt = fiscal.next_quarter(last)
    out = []
    for p, fl, name in SERIES[:4]:
        mon = cipa.get((p, fl, "units"), {})
        s, e = fiscal.quarter_window(ticker, *_qbe(nxt), table)
        months = [m for m in sorted(mon) if s <= date(*map(int, m.split("-")), 1) <= e]
        prior = ["%d-%s" % (int(m[:4]) - 1, m[5:]) for m in months]
        if months and all(x in mon for x in prior):
            out.append((name, months, (sum(mon[m] for m in months) / sum(mon[x] for x in prior) - 1) * 100))
        else:
            out.append((name, months, None))
    return nxt, out


def _qbe(lab):
    kind, q, be = fiscal.parse_period(lab)
    return q, be


def default_scenarios(ticker, cipa, table=None):
    """latest full fiscal quarter YoY, calendar year-to-date YoY of the latest month, 0 - labelled DEFAULT"""
    mon = cipa.get(MAIN + ("units",), {})
    q = quarterize(ticker, mon, table)
    full = [k for k in q if yoy(q, k) is not None]
    last_q = max(full, key=fiscal.sort_key) if full else None
    last_m = max(mon) if mon else None
    ytd = None
    if last_m:
        y, m = map(int, last_m.split("-"))
        cur = sum(mon.get("%d-%02d" % (y, i), 0) for i in range(1, m + 1))
        prv = sum(mon.get("%d-%02d" % (y - 1, i), 0) for i in range(1, m + 1))
        ytd = (cur / prv - 1) * 100 if prv else None
    out = []
    if last_q:
        out.append((round(yoy(q, last_q), 1), "DEFAULT = CIPA %s (ไตรมาสล่าสุดที่ครบ 3 เดือน)" % fiscal.display(ticker, last_q, table)))
    if ytd is not None:
        out.append((round(ytd, 1), "DEFAULT = CIPA ม.ค.–%s %d YoY" % (fiscal.TH_ABBR[int(last_m[5:]) - 1], int(last_m[:4]) + 543)))
    out.append((0.0, "DEFAULT = ทรงตัว"))
    return out


def hypotheses(ticker, seg, beta, scenarios, n_ahead=2, table=None):
    last = max(seg, key=fiscal.sort_key)
    out = []
    lab = last
    for _ in range(n_ahead):
        lab = fiscal.next_quarter(lab)
        base_lab = fiscal.shift(lab, -4)
        base = seg.get(base_lab)
        for pct, why in scenarios:
            v = base[0] * (1 + beta * pct / 100) if (base and beta is not None) else None
            out.append({"q": lab, "base_q": base_lab, "base": base[0] if base else None, "base_src": base[1] if base else None,
                        "cipa_yoy": pct, "why": why, "beta": beta, "seg": v})
    return out


# ------------------------------------------------------------------ report
def fmt(v, p="%.1f%%"):
    return "–" if v is None else (p % v)


def render(ticker, fin, cipa, scenarios=None, table=None):
    seg_key, seg_name, seg_ref = SEGMENT[ticker]
    seg = seg_series(fin, seg_key)
    rows, pairs, hits = backtest(ticker, cipa, seg, table)
    beta = beta_through_origin(pairs)
    nxt, now = nowcast(ticker, cipa, seg, table)
    scen = [(float(s), "เจ้าของกำหนด") for s in scenarios] if scenarios else default_scenarios(ticker, cipa, table)
    hyp = hypotheses(ticker, seg, beta, scen, 2, table)
    last = max(seg, key=fiscal.sort_key)
    D = lambda lab: fiscal.display(ticker, lab, table)
    L = ["# %s — ตัวชี้นำจาก CIPA (Tier 3) หลังงบ %s" % (ticker, D(last)), "",
         "สร้างโดย `leading_cipa.py` %s | CIPA: `%s` (Tier 3) | ส่วนงาน: %s (`%s`, %s) จาก `%s_financials.json` (หมายเหตุส่วนงาน, Tier 1)"
         % (datetime.now().strftime("%Y-%m-%d %H:%M"), CIPA_CSV, seg_name, seg_key, seg_ref, ticker),
         "ใช้เป็นเบาะแสและสมมติฐานเท่านั้น ห้ามใส่ในตารางตัวเลขของงบ; ไตรมาสรวมตามรอบบัญชีของบริษัท (fiscal.py)", "",
         "## 1. ทดสอบย้อนหลัง: CIPA กล้องเปลี่ยนเลนส์ได้ (จำนวนเครื่อง ทั่วโลก) vs รายได้ส่วนงาน", "",
         "| ไตรมาส | CIPA (พันเครื่อง) | CIPA YoY | รายได้ส่วนงาน (ล้านบาท) | ส่วนงาน YoY | บวก/ลบตรงกัน |", "|---|---:|---:|---:|---:|:---:|"]
    for r in rows:
        ok = "–" if r["cipa_yoy"] is None or r["seg_yoy"] is None else ("✓" if (r["cipa_yoy"] >= 0) == (r["seg_yoy"] >= 0) else "✗")
        L.append("| %s | %s | %s | %.1f | %s | %s |" % (D(r["q"]), fmt(r["cipa_units"] and r["cipa_units"] / 1000, "%.0f"),
                                                      fmt(r["cipa_yoy"]), r["seg"], fmt(r["seg_yoy"]), ok))
    n = len(pairs)
    L += ["", "- ไตรมาสที่เทียบได้ %d ไตรมาส: บวก/ลบตรงกัน %d (%s)%s" % (
              n, hits, fmt(100 * hits / n if n else None, "%.0f%%"), " — **ตัวอย่างน้อย (n < 8) ใช้บอกทิศทางเท่านั้น**" if n < 8 else ""),
          "- beta (ส่วนงาน YoY ≈ beta × CIPA YoY, ผ่านจุดศูนย์): %s" % fmt(beta, "%.2f"),
          "- CIPA เพิ่ม Kenko Tokina เข้าสถิติตั้งแต่ ม.ค. 2569 (`2026-11-01_CIPA_members.txt`) — YoY ตั้งแต่ ม.ค. 69 รวมผลการขยายความครอบคลุม", "",
          "### 1b. ชุดข้อมูลอื่น (YoY รายไตรมาส)", ""]
    cols = [(p, fl, nm, m, mn) for p, fl, nm in SERIES for m, mn in MEASURES
            if any(r["%s|%s|%s" % (p, fl, m)] is not None for r in rows)]
    empty = ["%s (%s)" % (nm, mn) for p, fl, nm in SERIES for m, mn in MEASURES
             if not any(r["%s|%s|%s" % (p, fl, m)] is not None for r in rows)]
    L += ["| ไตรมาส | " + " | ".join("%s (%s)" % (nm, mn) for _, _, nm, _, mn in cols) + " | ส่วนงาน YoY |",
          "|---|" + "---:|" * (len(cols) + 1)]
    for r in rows:
        L.append("| %s | " % D(r["q"]) + " | ".join(fmt(r["%s|%s|%s" % (p, fl, m)]) for p, fl, _, m, _ in cols)
                 + " | %s |" % fmt(r["seg_yoy"]))
    if empty:
        L += ["", "- ยังไม่มีประวัติรายเดือนพอคำนวณ YoY รายไตรมาส: " + ", ".join(empty)
              + " (cipa_monthly.csv มีเฉพาะเดือนในรายงานที่เก็บแล้ว — จะครบเมื่อสะสมรายงานรายเดือนครบ 15 เดือน)"]
    L += ["", "## 2. ไตรมาสที่ยังไม่มีงบ: %s — CIPA เดือนที่ออกแล้ว" % D(nxt), "",
          "| ชุดข้อมูล | เดือนที่มี | YoY ของเดือนที่มี |", "|---|---|---:|"]
    for name, months, v in now:
        L.append("| %s | %s | %s |" % (name, ", ".join(months) if months else "ยังไม่มี (CIPA ออกช้ากว่าเดือนจริงราว 1 เดือน)", fmt(v)))
    L += ["", "## 3. สมมติฐาน 1–2 ไตรมาสข้างหน้า (ต้องเขียนลง thesis.md ส่วนที่ 4 ก่อนงบออก)", "",
          "สูตร: รายได้ส่วนงาน = ฐานไตรมาสเดียวกันปีก่อน × (1 + beta × CIPA YoY ที่สมมติ); beta = %s จากข้อ 1" % fmt(beta, "%.2f"), "",
          "| ไตรมาส | ฐาน (ไตรมาสเดียวกันปีก่อน) | CIPA YoY ที่สมมติ | ที่มาของสมมติฐาน | รายได้ส่วนงานตามสมมติฐาน | เทียบฐาน |", "|---|---|---:|---|---:|---:|"]
    for h in hyp:
        chg = None if h["seg"] is None or not h["base"] else (h["seg"] / h["base"] - 1) * 100
        L.append("| %s | %s = %s | %s | %s | %s | %s |" % (D(h["q"]), D(h["base_q"]), fmt(h["base"], "%.1f"), fmt(h["cipa_yoy"]),
                                                         h["why"], fmt(h["seg"], "%.1f"), fmt(chg)))
    L += ["", "- สมมติฐาน DEFAULT เป็นค่าตั้งต้นจากข้อมูลล่าสุด ไม่ใช่ความเห็น — เจ้าของกำหนดด้วย `--scenario`",
          "- ผลจริงต้องบันทึกใน thesis.md ส่วนที่ 4 (ถูก/พลาด) ทุกไตรมาส เพื่อสะสมประวัติความแม่นของตัวชี้นี้"]
    data = {"ticker": ticker, "segment": seg_key, "last_reported": last, "backtest": rows, "n": n, "hits": hits, "beta": beta,
            "nowcast": {"quarter": nxt, "series": [{"name": a, "months": b, "yoy": c} for a, b, c in now]}, "hypotheses": hyp}
    return "\n".join(L) + "\n", data, last


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ticker")
    ap.add_argument("--scenario", nargs="+", type=float, help="CIPA YoY assumptions in percent, e.g. -20 -10 0")
    ap.add_argument("--print", action="store_true")
    a = ap.parse_args(argv)
    t = a.ticker.upper()
    if t not in SEGMENT:
        sys.exit("STOP: no camera segment mapping for %s (add it to SEGMENT with a filing reference)" % t)
    fin = json.loads((WORK / t / "report" / ("%s_financials.json" % t)).read_text(encoding="utf-8"))
    md, data, last = render(t, fin, load_cipa(), a.scenario)
    if a.print:
        print(md)
        return 0
    (REPORTS / t).mkdir(parents=True, exist_ok=True)
    out = REPORTS / t / ("%s_leading_%s.md" % (t, last))
    out.write_text(md, encoding="utf-8")
    js = WORK / t / "report" / ("%s_leading_%s.json" % (t, last))
    js.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote %s\n      %s" % (out, js))
    return 0


if __name__ == "__main__":
    sys.exit(main())
