r"""leading_htech.py - stock-only leading indicators of HTECH (owner 1 Dec 2569; AGENTS.md references\leading\).

    python -X utf8 leading_htech.py HTECH                 # -> reports\HTECH\HTECH_leading_<last Q>.md + work json
    python -X utf8 leading_htech.py HTECH --print         # print only, write nothing

Inputs (Tier 3, all under D:\data_lake\TH\HTECH\references\leading\, written by mydata_bot):
  1 Thai exports, MOC tradereport 8-digit, partner 0 = World, value in THB (newest *_LEADING_customs-hs<code>.csv):
    84717020 = HDD; 82075000/82077000/82078000/82079000 = interchangeable cutting tools (summed as "HS 8207").
    UN Comtrade 6-digit files are a fallback only when the MOC file is missing, never summed with MOC.
  2 WDC / STX quarterly revenue YoY + gross margin from the dashboard snapshot htech_leading_data.json
    (period labels kept exactly as the dashboard stored them; not aligned to HTECH quarters -> no backtest).
What it does: monthly exports -> HTECH fiscal quarters (fiscal.py); YoY per full quarter; nowcast of the first quarter
after the last reported one; backtest of HDD export YoY vs segment-1 revenue YoY (financials.json, Tier 1) with the
sample size stated. Raw numbers only - no BULLISH/BEARISH labels (thresholds are not owner-approved, memory.md L24).
"""
import argparse, csv, json, re, sys
from datetime import date, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fiscal  # noqa: E402
import leading_cipa as LC  # noqa: E402  (quarterize, yoy, seg_series, beta_through_origin)

JS = json.loads((HERE.parent / "js_config.json").read_text(encoding="utf-8"))
CFG = json.loads(Path(r"D:\.AI\mydata_bot\config\config.json").read_text(encoding="utf-8"))
WORK, REPORTS = Path(JS["work_root"]), Path(JS["reports_root"])
LAKE = Path(CFG["data_lake_dir"]) / "TH"

# segment the HDD exports lead: business fact from the filing. Add a stock only with a filing reference.
STOCKS = {"HTECH": ("seg1", "เครื่องมือตัดที่ผลิตเอง (ลูกค้า HDD & Digital Storage = 49% ของยอดขายบริษัทใหญ่ปี 2568)",
                    "One Report 2568 L645-656, L1505-1515")}
SERIES = [("hdd", "ส่งออก HDD (HS 84717020)", ["84717020"], "847170"),
          ("tools", "ส่งออกเครื่องมือตัด (HS 8207: 50/70/80/90)", ["82075000", "82077000", "82078000", "82079000"],
           None)]
COMTRADE = {"tools": ["820750", "820770", "820780", "820790"]}
STALE_MONTHS = 2


def folder(ticker):
    return LAKE / ticker / "references" / "leading"


def newest(fdir, code):
    fs = sorted(fdir.glob("*_LEADING_customs-hs%s.csv" % code))
    return fs[-1] if fs else None


def load_csv(path, world_only=True):
    """{'YYYY-MM': value} - MOC: partner 0 value_thb; Comtrade (no World rows): sum of partners value_usd"""
    out, meta = {}, {"file": path.name, "source": None, "url": None, "fetched": None, "unit": None}
    with path.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    moc = [r for r in rows if r["source"] == "MOC" and r["partner_code"] == "0" and r["value_thb"] not in ("", None)]
    if moc:
        use, col, meta["unit"] = moc, "value_thb", "THB"
    else:
        use = [r for r in rows if r["value_usd"] not in ("", None)]
        col, meta["unit"] = "value_usd", "USD (5 ประเทศ ไม่ใช่ทั้งโลก)"
    for r in use:
        out[r["month"]] = out.get(r["month"], 0.0) + float(r[col])
        meta.update(source=r["source"], url=r["source_url"], fetched=max(meta["fetched"] or "", r["fetched_at"]))
    return out, meta


def series(ticker, fdir):
    """{key: (monthly, [meta], missing codes)}"""
    out = {}
    for key, name, codes, _ in SERIES:
        mon, metas, missing = {}, [], []
        for c in codes:
            p = newest(fdir, c)
            if p is None:
                missing.append(c)
                continue
            m, meta = load_csv(p)
            metas.append(meta)
            for k, v in m.items():
                mon[k] = mon.get(k, 0.0) + v
        if len(missing) == len(codes):           # MOC absent -> Comtrade fallback, never mixed
            mon, metas, missing2 = {}, [], []
            for c in COMTRADE.get(key, [SERIES[[s[0] for s in SERIES].index(key)][3]]):
                p = newest(fdir, c)
                if p is None:
                    missing2.append(c)
                    continue
                m, meta = load_csv(p)
                metas.append(meta)
                for k, v in m.items():
                    mon[k] = mon.get(k, 0.0) + v
            missing = missing + missing2 if not mon else missing
        elif missing:                            # partial MOC set: do not report a half sum
            mon = {}
        out[key] = (mon, metas, missing)
    return out


def wdc_stx(fdir):
    p = fdir / "htech_leading_data.json"
    if not p.is_file():
        return None
    d = json.loads(p.read_text(encoding="utf-8"))
    rows = [r for r in d.get("hdd_storage_cycle") or [] if r["company_ticker"] in ("WDC", "STX") and r["value"] is not None
            and r["metric_name"] in ("revenue_usd_m", "gross_margin_pct")]
    last = {}
    for r in sorted(rows, key=lambda r: r["period"]):
        last.setdefault(r["company_ticker"], {})[r["metric_name"]] = r
    return {"file": p.name, "generated_at": d.get("generated_at"), "last": last,
            "history": sorted([r for r in rows if r["metric_name"] == "revenue_usd_m"], key=lambda r: (r["period"], r["company_ticker"]))}


def build(ticker, fin, last=None, fdir=None, today=None, table=None):
    t = ticker.upper()
    if t not in STOCKS:
        raise SystemExit("STOP: no stock-only leading mapping for %s (STOCKS needs a filing reference)" % t)
    fdir = Path(fdir) if fdir else folder(t)
    today = today or date.today()
    seg_key, seg_name, seg_ref = STOCKS[t]
    seg = LC.seg_series(fin, seg_key)
    last = last or max(seg, key=fiscal.sort_key)
    S = series(t, fdir)
    data = {"ticker": t, "last_reported": last, "folder": str(fdir), "segment": {"key": seg_key, "name": seg_name, "ref": seg_ref},
            "generated": datetime.now().isoformat(timespec="seconds"), "series": {}, "missing": [], "stale": [], "tier": 3}
    for key, name, _, _ in SERIES:
        mon, metas, missing = S[key]
        if missing:
            data["missing"].append("%s: ไม่มีไฟล์ HS %s" % (name, ", ".join(missing)))
        q = LC.quarterize(t, mon, table)
        rows = []
        for lab in sorted(q, key=fiscal.sort_key):
            if fiscal.sort_key(lab) > fiscal.sort_key(last) or q[lab][1] != 3:
                continue
            rows.append({"q": lab, "value": q[lab][0], "yoy": LC.yoy(q, lab)})
        nxt = fiscal.shift(last, 1)
        part = q.get(nxt)
        now = None
        if part:
            mos = part[2]
            prior = ["%d-%s" % (int(m[:4]) - 1, m[5:]) for m in mos]
            if all(p in mon for p in prior) and sum(mon[p] for p in prior):
                now = {"q": nxt, "months": mos, "yoy": (sum(mon[m] for m in mos) / sum(mon[p] for p in prior) - 1) * 100}
        vals = sorted(r["value"] for r in rows)
        med = vals[len(vals) // 2] if vals else None
        for r in rows:                           # a quarter > 2x the median quarter: check the bot's month rows first
            if med and r["value"] > 2 * med:
                data["stale"].append({"code": "LEADING_OUTLIER", "text": "%s %s = %.1f ล้าน > 2 เท่าของค่ากลาง %.1f ล้าน — ตรวจข้อมูลรายเดือนก่อนตีความ"
                                      % (name, fiscal.display(t, r["q"]), r["value"] / 1e6, med / 1e6)})
        latest = max(mon) if mon else None
        if latest:
            y, m = map(int, latest.split("-"))
            if (today.year - y) * 12 + today.month - m > STALE_MONTHS + 1:
                data["stale"].append({"code": "LEADING_STALE", "text": "%s ข้อมูลล่าสุด %s" % (name, latest)})
        data["series"][key] = {"name": name, "unit": metas[0]["unit"] if metas else None, "latest": latest, "rows": rows,
                               "nowcast": now, "sources": metas}
    # backtest: HDD export YoY vs segment revenue YoY (same maths as leading_cipa)
    hq = {r["q"]: r["yoy"] for r in data["series"]["hdd"]["rows"]}
    bt, pairs = [], []
    for lab in sorted(seg, key=fiscal.sort_key):
        if lab not in hq or fiscal.sort_key(lab) > fiscal.sort_key(last):
            continue
        prev = fiscal.shift(lab, -4)
        sy = (seg[lab][0] / seg[prev][0] - 1) * 100 if prev in seg and seg[prev][0] else None
        bt.append({"q": lab, "export_yoy": hq[lab], "seg_yoy": sy, "seg_src": seg[lab][1]})
        if hq[lab] is not None and sy is not None:
            pairs.append((hq[lab], sy))
    data["backtest"] = bt
    data["n"] = len(pairs)
    data["hits"] = sum(1 for x, y in pairs if (x >= 0) == (y >= 0))
    data["beta"] = LC.beta_through_origin(pairs) if pairs else None
    data["wdc_stx"] = wdc_stx(fdir)
    if data["wdc_stx"] is None:
        data["missing"].append("ไม่มี htech_leading_data.json (WDC/STX)")
    return data


def p1(v):
    return "–" if v is None else "%+.1f%%" % v


def m1(v):
    return "–" if v is None else "{:,.1f}".format(v / 1e6)


def head_md(d):
    s = d["segment"]
    return ["ตัวชี้นำเฉพาะ HTECH (Tier 3, ข้อมูลภายนอก ไม่ใช่ตัวเลขของบริษัท) · ส่วนงานที่ผูก: %s — %s" % (s["name"], s["ref"])]


def md_body(d):
    t = d["ticker"]
    L = []
    for key, s in d["series"].items():
        L += ["**%s** — หน่วย ล้าน%s · ข้อมูลถึง %s" % (s["name"], s["unit"] or "", s["latest"] or "–"), "",
              "| ไตรมาส | มูลค่า | YoY |", "|---|---:|---:|"]
        for r in s["rows"][-6:]:
            L.append("| %s | %s | %s |" % (fiscal.display(t, r["q"]), m1(r["value"]), p1(r["yoy"])))
        if s["nowcast"]:
            n = s["nowcast"]
            L.append("| %s (%d เดือน: %s) | – | %s |" % (fiscal.display(t, n["q"]), len(n["months"]), ", ".join(n["months"]), p1(n["yoy"])))
        L.append("")
        for m in s["sources"]:
            L.append("- ที่มา: `%s` (%s, ดึง %s) %s — Tier 3" % (m["file"], m["source"], m["fetched"], m["url"]))
        L.append("")
    L += ["**ทดสอบย้อนหลัง: ส่งออก HDD YoY เทียบรายได้ส่วนงาน 1 YoY** — n = %d, บวก/ลบตรงกัน %d, beta %s%s" % (
        d["n"], d["hits"], "–" if d["beta"] is None else "%.2f" % d["beta"],
        " (ตัวอย่างน้อยกว่า 8 ไตรมาส ยังสรุปความสัมพันธ์ไม่ได้)" if d["n"] < 8 else ""), "",
          "| ไตรมาส | ส่งออก HDD YoY | รายได้ส่วนงาน 1 YoY (Tier 1) |", "|---|---:|---:|"]
    for r in d["backtest"]:
        L.append("| %s | %s | %s |" % (fiscal.display(t, r["q"]), p1(r["export_yoy"]), p1(r["seg_yoy"])))
    L.append("")
    w = d.get("wdc_stx")
    if w:
        L += ["**WDC / STX (ลูกค้าปลายทางกลุ่ม HDD)** — snapshot `%s` (%s); ป้ายงวดตามที่ dashboard บันทึก ไม่ได้เทียบกับไตรมาส HTECH" % (
            w["file"], w["generated_at"]), "", "| บริษัท | งวด (ตาม dashboard) | รายได้ USD m | YoY | GM |", "|---|---|---:|---:|---:|"]
        for c in ("WDC", "STX"):
            x = w["last"].get(c) or {}
            rv, gm = x.get("revenue_usd_m"), x.get("gross_margin_pct")
            if rv:
                L.append("| %s | %s | %s | %s | %s |" % (c, rv["period"], "{:,.0f}".format(rv["value"]), p1(rv.get("yoy_pct")),
                                                         "–" if not gm else "%.1f%%" % gm["value"]))
        L += ["", "- ที่มา: SEC EDGAR XBRL ผ่าน dashboard (%s) — Tier 3" % ", ".join(
            sorted({(w["last"][c]["revenue_usd_m"]["source_url"]) for c in w["last"] if "revenue_usd_m" in w["last"][c]})), ""]
    for x in d["stale"]:
        L.append("**[FLAG: %s]** %s" % (x["code"], x["text"]))
    for m in d["missing"]:
        L.append("**[FLAG: LEADING_MISSING]** %s" % m)
    return L


def numbers(d):
    """values for the report's number check: amounts (ล้าน) and percentages"""
    amts, pcts = [], []
    for s in d["series"].values():
        for r in s["rows"]:
            amts.append(r["value"] / 1e6)
            if r["yoy"] is not None:
                pcts.append(r["yoy"])
        if s["nowcast"] and s["nowcast"]["yoy"] is not None:
            pcts.append(s["nowcast"]["yoy"])
    for r in d["backtest"]:
        pcts += [v for v in (r["export_yoy"], r["seg_yoy"]) if v is not None]
    for c in (d.get("wdc_stx") or {}).get("last", {}).values():
        if c.get("revenue_usd_m"):
            amts.append(c["revenue_usd_m"]["value"])
            if c["revenue_usd_m"].get("yoy_pct") is not None:
                pcts.append(c["revenue_usd_m"]["yoy_pct"])
        if c.get("gross_margin_pct"):
            pcts.append(c["gross_margin_pct"]["value"])
    return amts, pcts


def render(d):
    return "\n".join(["# %s — ตัวชี้นำ %s" % (d["ticker"], fiscal.display(d["ticker"], d["last_reported"])), ""] + head_md(d) + [""] + md_body(d))


def write(d):
    t, q = d["ticker"], d["last_reported"]
    (REPORTS / t).mkdir(parents=True, exist_ok=True)
    (WORK / t / "report").mkdir(parents=True, exist_ok=True)
    md = REPORTS / t / ("%s_leading_%s.md" % (t, q))
    js = WORK / t / "report" / ("%s_leading_htech_%s.json" % (t, q))
    md.write_text(render(d) + "\n", encoding="utf-8")
    js.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    return md, js


def for_report(ticker, fin, last, save=True, fdir=None, today=None):
    """called by quarterly_factory: None for stocks outside STOCKS"""
    t = ticker.upper()
    if t not in STOCKS:
        return None
    d = build(t, fin, last, fdir, today)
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
