r"""sector_paper.py - Thai paper-packaging industry data (MOC trade + OIE production, Tier 3) for UTP (owner 29 Nov 2569).

    python -X utf8 sector_paper.py UTP                    # -> reports\UTP\UTP_sector_<last Q>.md + work json
    python -X utf8 sector_paper.py UTP --quarter Q4-2568  # cap the "last reported quarter" (Mode 1 of FY2568)
    python -X utf8 sector_paper.py UTP --print            # print only, write nothing

Reads only <lake>\etc\sectors\Paper-packaging\moc\ (prepared by mydata_bot; newest file per series by date prefix):
  <date>_MOC_<import|export>-hs<code>-monthly-2021-2026.json   rows {code, year, month, country, value_thb, qty, unit=KGM}
  <date>_OIE_isic-1701-1702-monthly-2021-2026.csv               production / domestic sales / cap util / MPI by month
Never the summary card, NotebookLM answers or the utp\ subfolder (AGY dashboard) - those are views, not sources.

Rules (owner 29 Nov 2569):
  - months summed into the stock's FISCAL quarters / years with fiscal.py; a quarter counts only with all 3 months
  - price = sum(value_thb) / sum(qty) over the period (volume weighted), THB/kg
  - OIE product cap util = sum(production) / sum(capacity); ISIC cap util and MPI = mean of OIE's own monthly figures
    (OIE weights product rates by MPI); tonnes are never added across stages (1701 = pulp + paper made from it)
  - the open quarter / year shows the months already published vs the same months a year earlier
  - stale: MOC latest month older than today - 1 month, OIE older than today - 2 months (like CIPA_STALE)
Tier 3 industry data by construction: context and leads, never a company figure. Every row names its file.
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
SECTOR_DIR = Path(CFG["data_lake_dir"]) / "etc" / "sectors" / "Paper-packaging" / "moc"
MOC_LAG_MONTHS, OIE_LAG_MONTHS = 1, 2
TIER = "Tier 3"

# stocks this industry data describes (owner request 29 Nov 2569: UTP only)
STOCKS = {"UTP": "กระดาษคราฟท์สำหรับทำกล่องลูกฟูก (ผู้ซื้อ = โรงงานกล่อง/แผ่นลูกฟูก)"}

HS = {"470710": "OCC เศษกระดาษลัง", "480411": "Kraftliner", "480519": "Fluting กระดาษลอน",
      "480524": "Testliner ≤150 g/m²", "480525": "Testliner >150 g/m²", "481910": "กล่องลูกฟูก"}
PRICE_CODES = ("470710", "480411", "480519", "480524", "480525")      # priority 2 (imports)
COMPETE_CODES = ("480519", "480524", "480525", "481910")              # priority 5 (imports by country)
# id: (label, unit, kind, oie selector) - kind: sum | mean | ratio (a/b x 100); delta: pct change or pt change
OIE = {
    "box_prod": ("กล่องลูกฟูก: ผลิต", "kt", "sum", ("product", "17020", "020", "production_tons", None)),
    "box_dom": ("กล่องลูกฟูก: ขายในประเทศ", "kt", "sum", ("product", "17020", "020", "domestic_sales_tons", None)),
    "board_prod": ("แผ่นลูกฟูก: ผลิต", "kt", "sum", ("product", "17020", "010", "production_tons", None)),
    "board_dom": ("แผ่นลูกฟูก: ขายในประเทศ", "kt", "sum", ("product", "17020", "010", "domestic_sales_tons", None)),
    "mpi_1702": ("MPI ISIC 1702 (กล่อง+แผ่นลูกฟูก)", "index", "mean", ("isic", "1702", "", "mpi_index", None)),
    "kraft_prod": ("กระดาษคราฟท์: ผลิต", "kt", "sum", ("product", "17012", "020", "production_tons", None)),
    "cu_kraft": ("cap util กระดาษคราฟท์ 17012/020", "%", "ratio", ("product", "17012", "020", "production_tons", "capacity_tons")),
    "cu_1701": ("cap util ISIC 1701 (เยื่อ+กระดาษ)", "%", "mean", ("isic", "1701", "", "cap_util_pct", None)),
    "cu_1702": ("cap util ISIC 1702 (กล่อง+แผ่นลูกฟูก)", "%", "mean", ("isic", "1702", "", "cap_util_pct", None)),
}
P1 = ("box_prod", "box_dom", "board_prod", "board_dom", "mpi_1702", "exp_481910")
P4 = ("cu_kraft", "kraft_prod", "cu_1701", "cu_1702")
TOP_N = 5
MIN_KT = 0.1          # country % change only when the year-earlier volume is at least 0.1 kt (as the summary card)


# ------------------------------------------------------------------ files
def newest(folder, pattern):
    """newest file by its YYYY-MM-DD prefix (make_name()); None when there is none"""
    fs = sorted(Path(folder).glob(pattern), key=lambda p: p.name[:10]) if Path(folder).is_dir() else []
    return fs[-1] if fs else None


def moc_file(folder, flow, code):
    return newest(folder, "????-??-??_MOC_%s-hs%s-monthly-*.json" % (flow, code))


def oie_file(folder):
    return newest(folder, "????-??-??_OIE_isic-1701-1702-monthly-*.csv")


def mkey(y, m):
    return "%04d-%02d" % (int(y), int(m))


def load_moc(path):
    """-> {country: {'YYYY-MM': (value_thb, qty_kg)}} ('World' = total)"""
    out = defaultdict(dict)
    for r in json.loads(Path(path).read_text(encoding="utf-8")):
        if r.get("unit") not in (None, "KGM"):
            raise ValueError("%s: unit %r, expected KGM" % (Path(path).name, r.get("unit")))
        k = mkey(r["year"], r["month"])
        v, q = float(r.get("value_thb") or 0), float(r.get("qty") or 0)
        a, b = out[r["country"]].get(k, (0.0, 0.0))
        out[r["country"]][k] = (a + v, b + q)
    return dict(out)


def load_oie(path):
    with Path(path).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def oie_series(rows, sel):
    """selector (level, code, product_code, column a, column b) -> {'YYYY-MM': (a, b)}"""
    level, code, pc, ca, cb = sel
    out = {}
    for r in rows:
        if r["level"] != level:
            continue
        if level == "isic" and r["isic_code"] != code:
            continue
        if level == "product" and (r["tsic_code"] != code or r["product_code"] != pc):
            continue
        if r.get(ca) in ("", None) or (cb and r.get(cb) in ("", None)):
            continue
        out[r["year_month"]] = (float(r[ca]), float(r[cb]) if cb else 1.0)
    return out


# ------------------------------------------------------------------ periods
def agg(kind, parts):
    if not parts:
        return None
    if kind == "sum":
        return sum(a for a, _ in parts)
    if kind == "mean":
        return sum(a for a, _ in parts) / len(parts)
    b = sum(b for _, b in parts)
    if not b:
        return None
    return sum(a for a, _ in parts) / b * (100 if kind == "ratio" else 1)


def scale(kind, unit, monthly):
    """display units: kt from tonnes (OIE) or kg (MOC); prices and ratios stay as they are"""
    if unit != "kt":
        return monthly
    if kind == "moc_kt":                     # MOC (value_thb, qty_kg) -> (kt, 1): volume is the qty column
        return {k: (b / 1e6, 1.0) for k, (a, b) in monthly.items()}
    return {k: (a / 1e3, b) for k, (a, b) in monthly.items()}


def period_label(ticker, mo, span, table=None):
    y, m = map(int, mo.split("-"))
    q, be = fiscal.quarter_of(ticker, date(y, m, 1), table)
    return "Q%d-%d" % (q, be) if span == "Q" else "FY-%d" % be


def bucket(ticker, monthly, span, table=None):
    """{'YYYY-MM': (a, b)} -> {label: [months]}"""
    out = defaultdict(list)
    for mo in monthly:
        out[period_label(ticker, mo, span, table)].append(mo)
    return {k: sorted(v) for k, v in out.items()}


def change(kind, cur, prev):
    """pct change for levels, pt change for % series"""
    if cur is None or prev is None:
        return None
    if kind == "pt":
        return cur - prev
    return (cur / prev - 1) * 100 if prev else None


def series_periods(ticker, s, table=None):
    """s = {kind, unit, months} -> {"Q": {lab: {v, n, chg}}, "FY": {...}} (chg only when both periods are complete)"""
    kind = s["kind"]
    dk = "pt" if s["unit"] == "%" else "pct"
    out = {}
    for span, need in (("Q", 3), ("FY", 12)):
        per = {}
        for lab, mos in bucket(ticker, s["months"], span, table).items():
            per[lab] = {"v": agg(kind, [s["months"][m] for m in mos]), "n": len(mos), "months": mos}
        for lab, x in per.items():
            prev = per.get(fiscal.shift(lab, -4 if span == "Q" else -1))
            x["chg"] = change(dk, x["v"], prev["v"]) if x["n"] == need and prev and prev["n"] == need else None
        out[span] = per
    return out


def partial(ticker, s, lab, table=None):
    """months already out in an open period vs the same months a year earlier"""
    start, end = fiscal.window(ticker, lab, table)
    mos = [m for m in sorted(s["months"]) if start <= date(*map(int, m.split("-")), 1) <= end]
    prior = [mkey(int(m[:4]) - 1, m[5:]) for m in mos]
    dk = "pt" if s["unit"] == "%" else "pct"
    if not mos:
        return {"months": [], "v": None, "prev": None, "chg": None}
    v = agg(s["kind"], [s["months"][m] for m in mos])
    pv = agg(s["kind"], [s["months"][m] for m in prior]) if all(m in s["months"] for m in prior) else None
    return {"months": mos, "v": v, "prev": pv, "chg": change(dk, v, pv)}


# ------------------------------------------------------------------ company side (Tier 1)
def company(fin):
    """UTP revenue from sales / GP / GP% by quarter and fiscal year from financials.json (statements, Tier 1)"""
    f = fin["facts"]
    out = {"Q": {}, "FY": {}}
    for k, v in f.items():
        e, key, p = k.split("|")
        if e != "C" or key != "rev_sales":
            continue
        span = "Q" if re.fullmatch(r"\d{4}Q[1-4]", p) else "FY" if re.fullmatch(r"FY\d{4}", p) else None
        cg = f.get("C|cogs|%s" % p)
        if not span or cg is None:
            continue
        rev, gp = v["v"], v["v"] + cg["v"]          # cogs is stored negative
        out[span][fiscal.from_key(p)] = {"rev": rev, "gp": gp, "gpm": gp / rev * 100 if rev else None, "src": v["src"]}
    for span, back in (("Q", -4), ("FY", -1)):
        for lab, x in out[span].items():
            pr = out[span].get(fiscal.shift(lab, back))
            x["rev_chg"] = change("pct", x["rev"], pr["rev"]) if pr else None
            x["gp_chg"] = change("pct", x["gp"], pr["gp"]) if pr else None
            x["gpm_chg"] = change("pt", x["gpm"], pr["gpm"]) if pr and x["gpm"] is not None and pr["gpm"] is not None else None
    return out


# ------------------------------------------------------------------ build
def months_back(today, lag):
    y, m = divmod(today.year * 12 + today.month - 1 - lag, 12)
    return mkey(y, m + 1)


def th_month(mo):
    return "%s %d" % (fiscal.TH_ABBR[int(mo[5:]) - 1], int(mo[:4]) + fiscal.BE)


def th_range(mos):
    """['2026-01', ..., '2026-10'] -> 'ม.ค.–ต.ค. 2569'; one month -> 'ต.ค. 2569'"""
    a, b = mos[0], mos[-1]
    if a == b:
        return th_month(a)
    if a[:4] == b[:4]:
        return "%s–%s" % (fiscal.TH_ABBR[int(a[5:]) - 1], th_month(b))
    return "%s–%s" % (th_month(a), th_month(b))


def build(ticker, fin, last=None, folder=SECTOR_DIR, today=None, table=None):
    """-> data dict (json-able). last = last reported quarter label (default: newest quarter in financials.json)."""
    t = ticker.upper()
    if t not in STOCKS:
        raise SystemExit("STOP: no paper-packaging mapping for %s (owner decides which stocks use it: STOCKS)" % t)
    today = today or date.today()
    files, missing, series = {}, [], {}
    for flow, codes in (("import", PRICE_CODES + ("481910",)), ("export", ("481910",))):
        for code in dict.fromkeys(codes):
            p = moc_file(folder, flow, code)
            if not p:
                missing.append("MOC %s hs%s" % (flow, code))
                continue
            files["%s_%s" % (flow, code)] = p.name
            data = load_moc(p)
            w = data.get("World", {})
            tag = "%s_%s" % ("imp" if flow == "import" else "exp", code)
            series[tag + "_kt"] = {"label": "%s %s %s" % ("นำเข้า" if flow == "import" else "ส่งออก", code, HS[code]),
                                   "unit": "kt", "kind": "sum", "src": p.name, "months": scale("moc_kt", "kt", w)}
            if flow == "import":
                series[tag + "_px"] = {"label": "ราคานำเข้า %s %s" % (code, HS[code]), "unit": "THB/kg", "kind": "price",
                                       "src": p.name, "months": w}
                if code in COMPETE_CODES:
                    series[tag + "_kt"]["countries"] = {c: scale("moc_kt", "kt", m) for c, m in data.items() if c != "World"}
    op = oie_file(folder)
    if op:
        files["oie"] = op.name
        rows = load_oie(op)
        for sid, (lab, unit, kind, sel) in OIE.items():
            series[sid] = {"label": lab, "unit": unit, "kind": kind, "src": op.name, "months": scale(kind, unit, oie_series(rows, sel))}
    else:
        missing.append("OIE isic-1701-1702")
    if "exp_481910_kt" in series:
        series["exp_481910"] = series.pop("exp_481910_kt")
        series["exp_481910"]["label"] = "ส่งออกกล่องลูกฟูก 481910"

    comp = company(fin)
    qs = sorted(comp["Q"], key=fiscal.sort_key)
    if last:
        qs = [q for q in qs if fiscal.sort_key(q) <= fiscal.sort_key(last)]
    last = qs[-1] if qs else last
    open_q = fiscal.next_quarter(last) if last else None
    fy_last = "FY-%d" % fiscal.parse_period(last)[2] if last and fiscal.parse_period(last)[1] == 4 else (
        "FY-%d" % (fiscal.parse_period(last)[2] - 1) if last else None)
    open_fy = fiscal.shift(fy_last, 1) if fy_last else None

    per = {sid: series_periods(t, s, table) for sid, s in series.items()}
    latest = {}
    for src_kind, ids, lag in (("MOC", [k for k in series if k.startswith(("imp_", "exp_"))], MOC_LAG_MONTHS),
                               ("OIE", [k for k in series if k in OIE], OIE_LAG_MONTHS)):
        ends = [max(series[k]["months"]) for k in ids if series[k]["months"]]
        if not ends:
            continue
        latest[src_kind] = {"month": min(ends), "newest": max(ends), "expected": months_back(today, lag), "lag": lag}
    stale = []
    for k, x in latest.items():
        if x["month"] < x["expected"]:
            stale.append({"code": "%s_STALE" % k, "text": "%s ล่าสุดเป็นข้อมูล %s แต่ควรมีถึง %s แล้ว (ช้ากว่าเดือนจริงราว %d เดือน) — "
                          "ให้ mydata_bot ดึงไฟล์ใหม่ก่อนออกรายงาน" % (k, th_month(x["month"]), th_month(x["expected"]), x["lag"])})
        if x["newest"] != x["month"]:
            stale.append({"code": "%s_UNEVEN" % k, "text": "%s บางชุดถึง %s บางชุดถึง %s — ใช้ไม่ครบเดือนเท่ากัน"
                          % (k, th_month(x["month"]), th_month(x["newest"]))})

    def row(sid, lab, span):
        x = per[sid][span].get(lab)
        need = 3 if span == "Q" else 12
        return {"v": x["v"], "chg": x["chg"]} if x and x["n"] == need else None

    shown_q = [q for q in qs if any(row(s, q, "Q") for s in per)][-8:]
    fys = sorted([f for f in comp["FY"] if (not fy_last or fiscal.sort_key(f) <= fiscal.sort_key(fy_last))
                  and any(row(s, f, "FY") for s in per)], key=fiscal.sort_key)

    hits = {}
    for sid in P1:
        if sid not in per:
            continue
        pairs = [(per[sid]["Q"][q]["chg"], comp["Q"][q]["rev_chg"]) for q in qs
                 if q in per[sid]["Q"] and per[sid]["Q"][q]["chg"] is not None and comp["Q"][q]["rev_chg"] is not None]
        hits[sid] = {"n": len(pairs), "hits": sum(1 for a, b in pairs if (a >= 0) == (b >= 0)),
                     "first": None, "last": None}
        ok = [q for q in qs if q in per[sid]["Q"] and per[sid]["Q"][q]["chg"] is not None and comp["Q"][q]["rev_chg"] is not None]
        if ok:
            hits[sid]["first"], hits[sid]["last"] = ok[0], ok[-1]

    def top(sid, lab, span):
        s = series.get(sid)
        if not s or "countries" not in s:
            return None
        if span == "open":
            mos = partial(t, s, lab, table)["months"]
        else:
            start, end = fiscal.window(t, lab, table)
            mos = [m for m in sorted(s["months"]) if start <= date(*map(int, m.split("-")), 1) <= end]
            if len(mos) != (3 if span == "Q" else 12):
                return None
        prior = [mkey(int(m[:4]) - 1, m[5:]) for m in mos]
        tot = sum(s["months"][m][0] for m in mos if m in s["months"])
        tot_p = sum(s["months"][m][0] for m in prior if m in s["months"])
        rows = []
        for c, mon in s["countries"].items():
            v = sum(mon[m][0] for m in mos if m in mon)
            pv = sum(mon[m][0] for m in prior if m in mon)
            if v > 0:
                rows.append({"country": c, "kt": v, "share": v / tot * 100 if tot else None,
                             "chg": change("pct", v, pv) if pv >= MIN_KT else None,           # tiny base: no % change
                             "share_prev": pv / tot_p * 100 if tot_p else None})
        rows.sort(key=lambda r: -r["kt"])
        return {"period": lab, "months": mos, "total": tot, "total_chg": change("pct", tot, tot_p) if tot_p else None,
                "rows": rows[:TOP_N], "others": max(tot - sum(r["kt"] for r in rows[:TOP_N]), 0.0)}

    data = {
        "ticker": t, "made": datetime.now().strftime("%Y-%m-%d %H:%M"), "tier": TIER, "folder": str(folder), "files": files,
        "missing": missing, "latest": latest, "stale": stale, "business": STOCKS[t],
        "last_reported": last, "open_q": open_q, "fy_last": fy_last, "open_fy": open_fy,
        "series": {sid: {k: s[k] for k in ("label", "unit", "kind", "src")} for sid, s in series.items()},
        "quarters": shown_q, "fys": fys, "hits": hits,
        "q": {sid: {q: row(sid, q, "Q") for q in shown_q} for sid in per},
        "fy": {sid: {f: row(sid, f, "FY") for f in fys} for sid in per},
        "open": {sid: {"q": partial(t, series[sid], open_q, table) if open_q else None,
                       "fy": partial(t, series[sid], open_fy, table) if open_fy else None} for sid in per},
        "company": {"q": {q: comp["Q"][q] for q in shown_q}, "fy": {f: comp["FY"].get(f) for f in fys}},
        "compete": {code: {"q": top("imp_%s_kt" % code, last, "Q") if last else None,
                           "fy": top("imp_%s_kt" % code, fys[-1], "FY") if fys else None,
                           "fy_prev": top("imp_%s_kt" % code, fys[-2], "FY") if len(fys) > 1 else None,
                           "open_fy": top("imp_%s_kt" % code, open_fy, "open") if open_fy else None}
                    for code in COMPETE_CODES},
    }
    return data


# ------------------------------------------------------------------ numbers a narrative may quote
PCT_KEYS = ("chg", "share", "share_prev", "gpm", "total_chg", "rev_chg", "gp_chg", "gpm_chg")


def numbers(data):
    """-> (amounts, pcts) as raw floats; % series values (cap util) count as percentages"""
    amounts, pcts = [], []
    units = {sid: s["unit"] for sid, s in (data.get("series") or {}).items()}

    def walk(o, key="", sid=None):
        if isinstance(o, dict):
            for k, v in o.items():
                walk(v, k, k if k in units else sid)
        elif isinstance(o, list):
            for v in o:
                walk(v, key, sid)
        elif isinstance(o, (int, float)) and not isinstance(o, bool):
            if key in PCT_KEYS or (key in ("v", "prev") and units.get(sid) == "%"):
                pcts.append(o)
            else:
                amounts.append(o)
    walk({k: data.get(k) for k in ("q", "fy", "open", "company", "compete", "hits")})
    for sid, h in (data.get("hits") or {}).items():
        if h.get("n"):
            pcts.append(h["hits"] / h["n"] * 100)
    return amounts, pcts


# ------------------------------------------------------------------ markdown
def f_(v, d=1):
    return "–" if v is None else "{:,.{d}f}".format(v, d=d)


def p_(v, pt=False):
    return "–" if v is None else ("%+.1f pt" % v if pt else "%+.1f%%" % v)


def cell(x, unit):
    if not x:
        return "–"
    d = 2 if unit == "THB/kg" else 1
    return "%s (%s)" % (f_(x["v"], d), p_(x["chg"], unit == "%"))


def _src(data, sids):
    return ", ".join(sorted({"`%s`" % data["series"][s]["src"] for s in sids if s in data["series"]}))


def _table(head, rows):
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(r) + " |" for r in rows]


def _open_lines(data, sids, key):
    """the open quarter / year: months already published vs a year earlier"""
    lab = data["open_q"] if key == "q" else data["open_fy"]
    if not lab:
        return []
    out = []
    for s in sids:
        if s not in data["series"]:
            continue
        o = (data["open"].get(s) or {}).get(key)
        u = data["series"][s]["unit"]
        if o and o["months"]:
            out.append("%s %s: %s%s (%s)" % (data["series"][s]["label"], th_range(o["months"]),
                                           f_(o["v"], 2 if u == "THB/kg" else 1), u if u == "%" else " " + u, p_(o["chg"], u == "%")))
        else:
            out.append("%s: ยังไม่มีเดือนที่ประกาศแล้ว" % data["series"][s]["label"])
    return ["", "**%s ที่ยังไม่มีงบ — เดือนที่ประกาศแล้ว เทียบเดือนเดียวกันปีก่อน:** " % fiscal.display(data["ticker"], lab)
            + " · ".join(out)]


def flags_md(data):
    out = []
    for m in data.get("missing") or []:
        out.append("**[FLAG: SECTOR_MISSING]** ไม่มีไฟล์ %s ใน `%s`" % (m, data["folder"]))
    for s in data.get("stale") or []:
        out.append("**[FLAG: %s]** %s" % (s["code"], s["text"]))
    return out


def head_md(data):
    lt = data.get("latest") or {}
    return ["<sub>%s ข้อมูลอุตสาหกรรมจากหน่วยงานรัฐ ไม่ใช่ตัวเลขของบริษัท — %s · MOC ถึง %s · OIE ถึง %s · สร้างโดย `sector_paper.py` %s · "
            "ไตรมาส/ปีตามรอบบัญชีของบริษัท (fiscal.py) · ราคา = มูลค่ารวม ÷ ปริมาณรวม (บาท/กก.)</sub>"
            % (TIER, STOCKS[data["ticker"]], th_month(lt["MOC"]["month"]) if "MOC" in lt else "–",
               th_month(lt["OIE"]["month"]) if "OIE" in lt else "–", data["made"])] + flags_md(data)


def md_parts(data, span="Q"):
    """-> {"p1"|"p2"|"p4"|"p5": [markdown lines]}; span Q = quarterly (Mode 2), FY = fiscal years (Mode 1)"""
    T = data["ticker"]
    D = lambda lab: fiscal.display(T, lab)
    cols = data["quarters"] if span == "Q" else data["fys"]
    vals = data["q"] if span == "Q" else data["fy"]
    co = data["company"]["q" if span == "Q" else "fy"]
    okey = "q" if span == "Q" else "fy"
    yo = "YoY" if span == "Q" else "เทียบปีก่อน"
    out = {}
    # priority 1: demand
    sids = [s for s in P1 if s in data["series"]]
    rows = [[D(c)] + [cell(vals[s].get(c), data["series"][s]["unit"]) for s in sids]
            + [p_((co.get(c) or {}).get("rev_chg")), p_((co.get(c) or {}).get("gp_chg")),
               "%s (%s)" % (f_((co.get(c) or {}).get("gpm")), p_((co.get(c) or {}).get("gpm_chg"), True))] for c in cols]
    L = _table(["งวด"] + ["%s %s (%s)" % (data["series"][s]["label"], data["series"][s]["unit"], yo) for s in sids]
               + ["UTP รายได้ขาย %s" % yo, "UTP กำไรขั้นต้น %s" % yo, "UTP GP% (เปลี่ยน)"], rows)
    hl = ["%s %d/%d" % (data["series"][s]["label"], h["hits"], h["n"]) for s, h in data["hits"].items() if h["n"]]
    L += ["", "<sub>ที่มา: %s (%s) · UTP: งบการเงิน (`financials.json`, Tier 1)</sub>" % (_src(data, sids), TIER)]
    if hl and span == "Q":
        q0 = next((h["first"] for h in data["hits"].values() if h["first"]), None)
        L += ["", "ทิศทาง YoY ตรงกับรายได้ขายของ UTP (ทุกไตรมาสที่เทียบได้ตั้งแต่ %s): %s%s" % (
            D(q0) if q0 else "–", " · ".join(hl),
            " — ตัวอย่างน้อย (n < 8) ใช้บอกทิศทางเท่านั้น" if min(h["n"] for h in data["hits"].values() if h["n"]) < 8 else "")]
    L += _open_lines(data, sids, okey)
    out["p1"] = L
    # priority 2: raw-material import prices
    sids = ["imp_%s_px" % c for c in PRICE_CODES if "imp_%s_px" % c in data["series"]]
    rows = [[D(c)] + [cell(vals[s].get(c), "THB/kg") for s in sids]
            + ["%s (%s)" % (f_((co.get(c) or {}).get("gpm")), p_((co.get(c) or {}).get("gpm_chg"), True))] for c in cols]
    L = _table(["งวด"] + ["%s บาท/กก. (%s)" % (data["series"][s]["label"].replace("ราคานำเข้า ", ""), yo) for s in sids]
               + ["UTP GP% (เปลี่ยน)"], rows)
    L += ["", "<sub>ราคานำเข้าเฉลี่ยถ่วงปริมาณ (มูลค่ารวม ÷ ปริมาณรวม) — ที่มา: %s (%s); ราคานำเข้าไม่ใช่ราคาที่ UTP ซื้อหรือขายจริง</sub>"
          % (_src(data, sids), TIER)]
    L += _open_lines(data, sids, okey)
    out["p2"] = L
    # priority 4: capacity utilization
    sids = [s for s in P4 if s in data["series"]]
    rows = [[D(c)] + [cell(vals[s].get(c), data["series"][s]["unit"]) for s in sids] for c in cols]
    L = _table(["งวด"] + ["%s%s (%s)" % (data["series"][s]["label"], "" if data["series"][s]["unit"] == "%" else " " + data["series"][s]["unit"], yo)
                         for s in sids], rows)
    L += ["", "<sub>cap util รายสินค้า = ผลิตรวม ÷ กำลังการผลิตรวม; ISIC = ค่าเฉลี่ยของตัวเลขรายเดือนที่ OIE ประกาศ (OIE ถ่วงด้วย MPI) · "
          "ไม่รวมตันข้ามขั้นการผลิต · ที่มา: %s (%s)</sub>" % (_src(data, sids), TIER)]
    L += _open_lines(data, sids, okey)
    out["p4"] = L
    # priority 5: who ships into Thailand
    L = []
    keys = ("q",) if span == "Q" else ("fy", "open_fy")
    for code in COMPETE_CODES:
        c = data["compete"].get(code) or {}
        for k in keys:
            t_ = c.get(k)
            if not t_:
                continue
            ttl = D(t_["period"]) if k != "open_fy" else "%s %s" % (t_["period"].replace("FY-", "FY"), th_range(t_["months"]))
            L += ["", "**นำเข้า %s %s — %s: รวม %s kt (%s)**" % (code, HS[code], ttl, f_(t_["total"]), p_(t_["total_chg"]))]
            L += _table(["ประเทศ", "kt", "ส่วนแบ่ง", "ส่วนแบ่งปีก่อน", "kt %s" % yo],
                        [[r["country"], f_(r["kt"]), "%s%%" % f_(r["share"]), "%s%%" % f_(r["share_prev"]) if r["share_prev"] is not None else "–",
                          p_(r["chg"])] for r in t_["rows"]] + [["อื่น ๆ", f_(t_["others"]), "", "", ""]])
    src = sorted({data["series"]["imp_%s_kt" % c]["src"] for c in COMPETE_CODES if "imp_%s_kt" % c in data["series"]})
    L += ["", "<sub>ส่วนแบ่งปีก่อน = เดือนเดียวกันของปีก่อน · ที่มา: %s (%s)</sub>" % (", ".join("`%s`" % s for s in src), TIER)]
    out["p5"] = L
    return out


def render(data):
    T = data["ticker"]
    D = lambda lab: fiscal.display(T, lab)
    L = ["# %s — ข้อมูลอุตสาหกรรมกระดาษและบรรจุภัณฑ์ (MOC + OIE, %s) หลังงบ %s" % (T, TIER, D(data["last_reported"])), ""]
    L += head_md(data) + ["", "ไฟล์ที่ใช้ (`%s`): " % data["folder"] + ", ".join("`%s`" % f for f in data["files"].values()), ""]
    for span, title in (("Q", "รายไตรมาส"), ("FY", "รายปีบัญชี")):
        P = md_parts(data, span)
        for k, lab in (("p1", "1. ความต้องการ / leading indicator"), ("p2", "2. ราคานำเข้าวัตถุดิบและกระดาษ"),
                       ("p4", "4. อัตราการใช้กำลังการผลิต"), ("p5", "5. ใครส่งกระดาษและกล่องเข้าไทย")):
            L += ["## %s — %s" % (lab, title), ""] + P[k] + [""]
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------ entry points for the reports
def md_path(ticker, last):
    return REPORTS / ticker / ("%s_sector_%s.md" % (ticker, last))


def write(data):
    T = data["ticker"]
    (REPORTS / T).mkdir(parents=True, exist_ok=True)
    md = md_path(T, data["last_reported"])
    md.write_text(render(data), encoding="utf-8")
    js = WORK / T / "report" / ("%s_sector_%s.json" % (T, data["last_reported"]))
    js.parent.mkdir(parents=True, exist_ok=True)
    js.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return md, js


def for_report(ticker, fin, last, span, folder=SECTOR_DIR, today=None, save=True):
    """called by quarterly_factory / deepdive_factory: None for stocks outside STOCKS; else build (+ write md/json) ->
    {"parts", "head", "flags", "stale", "missing", "file", "files", "folder", "nums": {"kind": "pct", "values"}, "amts"}"""
    t = ticker.upper()
    if t not in STOCKS:
        return None
    data = build(t, fin, last, folder, today)
    md = js = None
    if save and data["files"]:
        md, js = write(data)
    amts, pcts = numbers(data)
    return {"parts": md_parts(data, span), "head": head_md(data), "stale": data["stale"], "missing": data["missing"],
            "file": str(md) if md else None, "json": str(js) if js else None, "files": data["files"], "folder": data["folder"],
            "last_reported": data["last_reported"], "latest": data["latest"],
            "nums": {"kind": "pct", "values": [p / 100 for p in pcts]}, "amts": amts}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ticker")
    ap.add_argument("--quarter", help="last reported quarter to use, e.g. Q4-2568 (default: newest in financials.json)")
    ap.add_argument("--print", action="store_true")
    a = ap.parse_args(argv)
    t = a.ticker.upper()
    fin = json.loads((WORK / t / "report" / ("%s_financials.json" % t)).read_text(encoding="utf-8"))
    data = build(t, fin, a.quarter)
    if a.print:
        print(render(data))
        return 0
    md, js = write(data)
    for s in data["stale"]:
        print("FLAG %s: %s" % (s["code"], s["text"]))
    for m in data["missing"]:
        print("FLAG SECTOR_MISSING: %s" % m)
    print("wrote %s\n      %s" % (md, js))
    return 0


if __name__ == "__main__":
    sys.exit(main())
