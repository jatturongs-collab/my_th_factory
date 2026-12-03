r"""leading_trt.py - stock-only leading indicators of TRT (owner 3 Dec 2569; AGENTS.md references\leading\, memory.md L40).

    python -X utf8 leading_trt.py TRT                  # -> reports\TRT\TRT_leading_<last Q>.md + work\TRT\report\TRT_leading_<Q>.json
    python -X utf8 leading_trt.py TRT --print          # print only, write nothing

Inputs (all Tier 3, D:\data_lake\TH\TRT\references\leading\, written by mydata_bot unless noted):
  Thai transformer exports, MOC tradereport 8-digit, value THB (newest *_LEADING_customs-hs<code>.csv):
    85042100 / 85042200 / 85042300 (liquid dielectric, <=650 kVA / 650 kVA-10 MVA / >10 MVA = LPT)
    85043300 / 85043400 (other transformers 16-500 kVA / >500 kVA); partner 0 = World, 842 = USA, 702 = Singapore.
  FRED PCU335311335311 US PPI power/distribution/specialty transformers (*_LEADING_fred-ppi-transformer.csv: month,value).
  (PDP grid plan dropped by the owner 3 Dec 2569: the margin lead is export transformers.)
  SEC Form 59-2 insider trades from aioMax (*_LEADING_aiomax-insider-59-2.csv; owner 3 Dec 2569: 15 of 100 records, Tier 3).
What it does: monthly -> TRT quarters (fiscal.py, December year end); YoY per full quarter; nowcast of the open quarter;
LPT destinations (USA / Singapore / rest); TRT export-segment revenue (Tier 1, segment note 'ต่างประเทศ') beside total
Thai transformer exports with a backtest (n stated); PPI by quarter; insider buy/sell by quarter. Raw numbers only - no
BULLISH/BEARISH (memory.md L24). Comtrade 6-digit files are never mixed in (L40).
"""
import argparse, csv, json, sys
from datetime import date, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fiscal  # noqa: E402
import leading_cipa as LC  # noqa: E402  (quarterize, yoy, seg_series, beta_through_origin)
import leading_htech as LH  # noqa: E402  (newest, folder, p1, m1, STALE_MONTHS, WORK, REPORTS)
import leading_tog as LT  # noqa: E402  (by_partner, quarter_rows)

WORK, REPORTS = LH.WORK, LH.REPORTS
SEGMENT = ("seg2", "ส่วนงานต่างประเทศ (รายได้รวมรายการระหว่างส่วนงาน)", "หมายเหตุส่วนงานในงบ (Tier 1)")
SERIES = [("dt_small", "หม้อแปลงน้ำมัน ≤ 650 kVA (HS 85042100)", "85042100"),
          ("dt_mid", "หม้อแปลงน้ำมัน 650 kVA–10 MVA (HS 85042200)", "85042200"),
          ("lpt", "หม้อแปลงน้ำมัน > 10 MVA / LPT (HS 85042300)", "85042300"),
          ("oth_mid", "หม้อแปลงอื่น 16–500 kVA (HS 85043300)", "85043300"),
          ("oth_big", "หม้อแปลงอื่น > 500 kVA (HS 85043400)", "85043400")]
LEAD_NAME = "ส่งออกหม้อแปลงไทย HS 8504.21–8504.34 รวม"
DEST = [("842", "สหรัฐฯ"), ("702", "สิงคโปร์")]
PPI_GLOB, INS_GLOB = "*_LEADING_fred-ppi-transformer.csv", "*_LEADING_aiomax-insider-59-2.csv"


def _newest(fdir, pattern):
    fs = sorted(fdir.glob(pattern))
    return fs[-1] if fs else None


def _monthly(path, key="value"):
    out = {}
    with path.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get(key) not in ("", None) and r.get("month"):
                out[r["month"][:7]] = float(r[key])     # FRED gives YYYY-MM-DD
    return out


def ppi_rows(t, path, last, table=None):
    """quarter average of the monthly index, YoY of the averages; partial quarters skipped"""
    mon = _monthly(path)
    q = LC.quarterize(t, mon, table)
    avg = {lab: (v[0] / v[1], v[1]) for lab, v in q.items()}
    rows = []
    for lab in sorted(avg, key=fiscal.sort_key):
        if avg[lab][1] != 3 or fiscal.sort_key(lab) > fiscal.sort_key(last):
            continue
        prev = avg.get(fiscal.shift(lab, -4))
        rows.append({"q": lab, "value": avg[lab][0],
                     "yoy": (avg[lab][0] / prev[0] - 1) * 100 if prev and prev[1] == 3 and prev[0] else None})
    return rows, (max(mon) if mon else None)


def insider_rows(t, path, table=None):
    """{quarter: {'buy': shares, 'sell': shares, 'transfer': shares, 'n': rows}} - every row as listed, no netting"""
    out = {}
    with path.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            m = r["trade_date"][:7]
            lab = next(iter(LC.quarterize(t, {m: 1.0}, table)))
            d = out.setdefault(lab, {"buy": 0.0, "sell": 0.0, "transfer": 0.0, "n": 0})
            d[r["action"] if r["action"] in d else "transfer"] += float(r["shares"] or 0)
            d["n"] += 1
    return [{"q": k, **v} for k, v in sorted(out.items(), key=lambda kv: fiscal.sort_key(kv[0]))]


def build(ticker, fin, last=None, fdir=None, today=None, table=None):
    t = ticker.upper()
    if t != "TRT":
        raise SystemExit("STOP: leading_trt.py is TRT only")
    fdir = Path(fdir) if fdir else LH.folder(t)
    today = today or date.today()
    seg = LC.seg_series(fin, SEGMENT[0])
    last = last or max(seg, key=fiscal.sort_key)
    data = {"ticker": t, "last_reported": last, "folder": str(fdir), "tier": 3, "lead_name": LEAD_NAME,
            "segment": {"key": SEGMENT[0], "name": SEGMENT[1], "ref": SEGMENT[2]},
            "generated": datetime.now().isoformat(timespec="seconds"), "series": {}, "missing": [], "stale": [],
            "destinations": None, "ppi": None, "insider": None}
    total, parts = {}, {}
    for key, name, code in SERIES:
        p = LH.newest(fdir, code)
        if p is None:
            data["missing"].append("%s: ไม่มีไฟล์ MOC HS %s (ไม่ใช้ Comtrade 6 หลักแทนโดยไม่บอก, L40)" % (name, code))
            continue
        bp = LT.by_partner(p)
        parts[key] = bp
        mon = bp.get("0", {})
        for k, v in mon.items():
            total[k] = total.get(k, 0.0) + v
        _, rows, now = LT.quarter_rows(t, mon, last, table)
        vals = sorted(r["value"] for r in rows)
        med = vals[len(vals) // 2] if vals else None
        for r in rows:
            if med and med >= LT.MIN_BASE and r["value"] > 2 * med:
                data["stale"].append({"code": "LEADING_OUTLIER", "text": "%s %s = %.1f ล้านบาท > 2 เท่าของค่ากลาง %.1f — ตรวจรายเดือนก่อนตีความ"
                                      % (name, fiscal.display(t, r["q"]), r["value"] / 1e6, med / 1e6)})
        latest = max(mon) if mon else None
        if latest:
            y, m = map(int, latest.split("-"))
            if (today.year - y) * 12 + today.month - m > LH.STALE_MONTHS + 1:
                data["stale"].append({"code": "LEADING_STALE", "text": "%s ข้อมูลล่าสุด %s" % (name, latest)})
        data["series"][key] = {"name": name, "unit": "THB", "latest": latest, "rows": rows, "nowcast": now,
                               "first": min(mon) if mon else None,
                               "sources": [{"file": p.name, "source": "MOC", "url": "https://tradereport.moc.go.th/th/stat/reporthscodeexport01"}]}
    if len(parts) == len(SERIES):           # the total only when every code is there (a partial sum would understate)
        _, rows, now = LT.quarter_rows(t, total, last, table)
        data["series"]["total"] = {"name": LEAD_NAME, "unit": "THB", "latest": max(total), "rows": rows, "nowcast": now,
                                   "first": min(total), "sources": []}
    # LPT destinations, last reported quarter
    if "lpt" in parts:
        bp = parts["lpt"]
        wq = LC.quarterize(t, bp.get("0", {}), table)
        rows = []
        for code, nm in DEST:
            gq = LC.quarterize(t, bp.get(code, {}), table)
            cur = gq.get(last)
            if cur and cur[1] == 3:
                rows.append({"code": code, "name": nm, "value": cur[0], "yoy": LC.yoy(gq, last),
                             "share": cur[0] / wq[last][0] * 100 if wq.get(last) and wq[last][0] else None})
        data["destinations"] = {"q": last, "rows": rows}
    # backtest: total Thai transformer exports vs TRT export segment
    tr = {r["q"]: r for r in data["series"].get("total", {}).get("rows", [])}
    bt, pairs = [], []
    for lab in sorted(seg, key=fiscal.sort_key):
        if lab not in tr or fiscal.sort_key(lab) > fiscal.sort_key(last):
            continue
        prev = fiscal.shift(lab, -4)
        sy = (seg[lab][0] / seg[prev][0] - 1) * 100 if prev in seg and seg[prev][0] else None
        bt.append({"q": lab, "export_mn": tr[lab]["value"] / 1e6, "export_yoy": tr[lab]["yoy"], "seg_mn": seg[lab][0],
                   "seg_yoy": sy, "seg_src": seg[lab][1]})
        if tr[lab]["yoy"] is not None and sy is not None:
            pairs.append((tr[lab]["yoy"], sy))
    data["backtest"], data["n"] = bt, len(pairs)
    data["hits"] = sum(1 for x, y in pairs if (x >= 0) == (y >= 0))
    data["beta"] = LC.beta_through_origin(pairs) if pairs else None
    data["nowcast"] = data["series"].get("total", {}).get("nowcast") or {}
    p = _newest(fdir, PPI_GLOB)
    if p is None:
        data["missing"].append("US PPI หม้อแปลง (FRED PCU335311335311): ไม่มีไฟล์")
    else:
        rows, lt = ppi_rows(t, p, last, table)
        data["ppi"] = {"file": p.name, "latest": lt, "rows": rows,
                       "url": "https://fred.stlouisfed.org/series/PCU335311335311"}
    p = _newest(fdir, INS_GLOB)
    if p is None:
        data["missing"].append("แบบ 59-2 (การซื้อขายหุ้นของผู้บริหาร): ไม่มีไฟล์")
    else:
        data["insider"] = {"file": p.name, "rows": insider_rows(t, p, table),
                           "note": "aioMax ส่งมา 15 จาก 100 รายการ (เจ้าของ 3 ธ.ค. 2569) — ข้อมูลไม่ครบ, Tier 3"}
    return data


def head_md(d):
    s = d["segment"]
    return ["ตัวชี้นำเฉพาะ TRT (Tier 3, ข้อมูลภายนอก ไม่ใช่ตัวเลขของบริษัท) · ส่วนงานที่ผูก: %s — %s" % (s["name"], s["ref"])]


def md_body(d):
    t, p1, m1 = d["ticker"], LH.p1, LH.m1
    L = []
    for key, s in d["series"].items():
        L += ["**%s** — หน่วย ล้านบาท · ข้อมูล %s ถึง %s (ส่งออกทั้งหมดของไทย ทุกผู้ผลิต)" % (s["name"], s["first"] or "–", s["latest"] or "–"), "",
              "| ไตรมาส | มูลค่า | YoY |", "|---|---:|---:|"]
        for r in s["rows"][-6:]:
            L.append("| %s | %s | %s |" % (fiscal.display(t, r["q"]), m1(r["value"]), p1(r["yoy"])))
        if s["nowcast"]:
            n = s["nowcast"]
            L.append("| %s (%d เดือน: %s) | %s | %s |" % (fiscal.display(t, n["q"]), len(n["months"]), ", ".join(n["months"]),
                                                       m1(n["value"]), p1(n["yoy"])))
        L.append("")
        for m in s["sources"]:
            L.append("- ที่มา: `%s` (%s) %s — Tier 3" % (m["file"], m["source"], m["url"]))
        L.append("")
    ds = d.get("destinations")
    if ds and ds["rows"]:
        L += ["**ปลายทางส่งออก LPT (HS 85042300) — %s**" % fiscal.display(t, ds["q"]), "",
              "| ปลายทาง | มูลค่า (ล้านบาท) | YoY | สัดส่วนของทั้งหมด |", "|---|---:|---:|---:|"]
        for r in ds["rows"]:
            L.append("| %s | %s | %s | %s |" % (r["name"], m1(r["value"]), p1(r["yoy"]),
                                               "–" if r["share"] is None else "%.1f%%" % r["share"]))
        L.append("")
    L += ["**รายได้ส่วนงานต่างประเทศของ TRT (Tier 1) เทียบ%s** — n (YoY คู่) = %d, บวก/ลบตรงกัน %d, beta %s%s" % (
        LEAD_NAME, d["n"], d["hits"], "–" if d["beta"] is None else "%.2f" % d["beta"],
        " (ตัวอย่างน้อยกว่า 8 ไตรมาส ยังสรุปความสัมพันธ์ไม่ได้)" if d["n"] < 8 else ""), "",
          "| ไตรมาส | ส่งออกไทย (ล้านบาท) | YoY | รายได้ส่วนงานต่างประเทศ TRT (ล้านบาท) | YoY |", "|---|---:|---:|---:|---:|"]
    for r in d["backtest"]:
        L.append("| %s | %s | %s | %s | %s |" % (fiscal.display(t, r["q"]), "{:,.1f}".format(r["export_mn"]), p1(r["export_yoy"]),
                                               "{:,.1f}".format(r["seg_mn"]), p1(r["seg_yoy"])))
    L += ["", "- รายได้ส่วนงานรวมรายการระหว่างส่วนงาน และรับรู้ตามการส่งมอบ ส่วนยอดส่งออกเป็นราคา FOB ของทุกผู้ผลิตในไทย — เทียบทิศทาง ไม่ใช่ส่วนแบ่งตลาด", ""]
    pp = d.get("ppi")
    if pp:
        L += ["**US PPI หม้อแปลง (FRED PCU335311335311, ค่าเฉลี่ยรายไตรมาส)** — ข้อมูลล่าสุด %s" % (pp["latest"] or "–"), "",
              "| ไตรมาส | ดัชนี | YoY |", "|---|---:|---:|"]
        for r in pp["rows"][-6:]:
            L.append("| %s | %.1f | %s |" % (fiscal.display(t, r["q"]), r["value"], p1(r["yoy"])))
        L += ["", "- ที่มา: `%s` %s — Tier 3" % (pp["file"], pp["url"]), ""]
    ins = d.get("insider")
    if ins:
        L += ["**แบบ 59-2 ผู้บริหารซื้อขายหุ้น (หุ้น)** — %s" % ins["note"], "", "| ไตรมาส | ซื้อ | ขาย | โอน | รายการ |", "|---|---:|---:|---:|---:|"]
        for r in ins["rows"]:
            L.append("| %s | {:,.0f} | {:,.0f} | {:,.0f} | %d |".format(r["buy"], r["sell"], r["transfer"]) % (fiscal.display(t, r["q"]), r["n"]))
        L += ["", "- ที่มา: `%s` — Tier 3" % ins["file"], ""]
    for x in d["stale"]:
        L.append("**[FLAG: %s]** %s" % (x["code"], x["text"]))
    for m in d["missing"]:
        L.append("**[FLAG: LEADING_MISSING]** %s" % m)
    return L


def numbers(d):
    amts, pcts = [], []
    for s in d["series"].values():
        for r in s["rows"]:
            amts.append(r["value"] / 1e6)
            if r["yoy"] is not None:
                pcts.append(r["yoy"])
        if s["nowcast"]:
            amts.append(s["nowcast"]["value"] / 1e6)
            pcts.append(s["nowcast"]["yoy"])
    for r in (d.get("destinations") or {}).get("rows", []):
        amts.append(r["value"] / 1e6)
        pcts += [v for v in (r["yoy"], r["share"]) if v is not None]
    for r in d["backtest"]:
        amts += [r["export_mn"], r["seg_mn"]]
        pcts += [v for v in (r["export_yoy"], r["seg_yoy"]) if v is not None]
    for r in (d.get("ppi") or {}).get("rows", []):
        amts.append(r["value"])
        if r["yoy"] is not None:
            pcts.append(r["yoy"])
    for r in (d.get("insider") or {}).get("rows", []):
        amts += [r["buy"], r["sell"], r["transfer"]]
    return amts, pcts


def render(d):
    return "\n".join(["# %s — ตัวชี้นำ %s" % (d["ticker"], fiscal.display(d["ticker"], d["last_reported"])), ""] + head_md(d) + [""] + md_body(d))


def write(d):
    t, q = d["ticker"], d["last_reported"]
    (REPORTS / t).mkdir(parents=True, exist_ok=True)
    (WORK / t / "report").mkdir(parents=True, exist_ok=True)
    md = REPORTS / t / ("%s_leading_%s.md" % (t, q))
    js = WORK / t / "report" / ("%s_leading_%s.json" % (t, q))      # the name deepdive_factory.leading() reads
    md.write_text(render(d) + "\n", encoding="utf-8")
    js.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    return md, js


def for_report(ticker, fin, last, save=True, fdir=None, today=None):
    """called by quarterly_factory: None for other stocks"""
    if ticker.upper() != "TRT":
        return None
    d = build(ticker, fin, last, fdir, today)
    md = js = None
    if save:
        md, js = write(d)
    amts, pcts = numbers(d)
    return {"head": head_md(d), "body": md_body(d), "stale": d["stale"], "missing": d["missing"], "file": str(md) if md else None,
            "json": str(js) if js else None, "nums": {"kind": "pct", "values": [p / 100 for p in pcts]}, "amts": amts, "data": d}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ticker")
    ap.add_argument("--quarter")
    ap.add_argument("--print", action="store_true")
    a = ap.parse_args(argv)
    t = a.ticker.upper()
    fin = json.loads((WORK / t / "report" / ("%s_financials.json" % t)).read_text(encoding="utf-8"))
    d = build(t, fin, a.quarter)
    if a.print:
        print(render(d))
        return 0
    md, js = write(d)
    for s in d["stale"]:
        print("FLAG %s: %s" % (s["code"], s["text"]))
    for m in d["missing"]:
        print("FLAG LEADING_MISSING: %s" % m)
    print("wrote %s\n      %s" % (md, js))
    return 0


if __name__ == "__main__":
    sys.exit(main())
