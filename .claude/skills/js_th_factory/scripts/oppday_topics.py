r"""oppday_topics.py - quarterly series for the Oppday topics the owner reads (owner request 25 Nov 2569). Script only.

    python -X utf8 oppday_topics.py VIH                  # work\VIH\report\VIH_oppday_topics.json + checks
    python -X utf8 oppday_topics.py VIH --images         # also render image-only pages to PNG + the values template
    python -X utf8 oppday_topics.py VIH --check-images   # reconcile the values the AI read from the PNGs

Topics (one deck shows the quarter and the same quarter last year, plus the year to date; the decks in the lake together
give a quarterly series):
  by_hospital    "Individual Company's ... Financial Performance": revenue, cost, GP, SG&A, EBITDA, EBIT, interest,
                 EBT, tax, net profit for each hospital and consolidated (THB m)
  by_operation   "Revenue by Operation": self-pay & insurance, mobile check-up, heart centre, SSO (+ the total panel
                 when a deck has one) - the top of a stacked bar is the panel total, the rest are kept as parts
  centre_trend   "Revenue Trends" pages whose numbers are images: rendered to PNG; the AI reads them into
                 <T>_oppday_image_values.json ("Tier 2 read from image", owner checks)
Already elsewhere: OPD / IPD volume, rates and revenue per bill (oppday_ops.py -> <T>_ops_metrics.json), expenses by
nature (oppday_chart_extract.py -> <T>_nature_q.json).

Read by POSITION (memory.md L6): a value belongs to the nearest column of its row / panel or it is dropped. Every value
is Tier 2 (scripts/tiers.py) with file + page + x,y. Derived quarters (Q4 = FY - 9M, Q2 = 6M - Q1, Q3 = 9M - 6M) are
marked "derived". Reconciliation (L2; a failure is REVIEW for the owner, never fixed silently):
  (a) the same period from two decks (this year in one deck = last year in a later deck): restated if they differ;
      the owner's pick in report/<T>_oppday_topics_owner.json {"restated": [{"check", "use", "decided"}]} is used and
      the check becomes OWNER (closed, still listed)
  (b) consolidated revenue vs the statements (C|rev_hosp); Om Noi vs the separate statements (S|rev_hosp)
  (c) sum of the four hospitals - consolidated = eliminations (shown, not a failure)
  (d) self-pay & insurance + check-up + heart = MD&A non-capitation (OPD + IPD); SSO = MD&A SSO line
"""
import argparse
import glob
import json
import os
import re
import sys
from pathlib import Path

import pymupdf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from oppday_chart_extract import CFG, JS, deck_quarter, num  # noqa: E402

HOSPITALS = [("omnoi", "อ้อมน้อย"), ("nongkhaem", "หนองแขม"), ("samutsakhon", "สมุทรสาคร"), ("yaekfaichai", "แยกไฟฉาย")]
UNITS = [h for h, _ in HOSPITALS] + ["consolidated"]
ITEMS = [("rev", ("รายได้จากการบริการ",)), ("cost", ("COST",)), ("gp", ("GP",)), ("sga", ("SG&A",)),
         ("ebitda", ("EBITDA",)), ("ebit", ("EBIT",)), ("interest", ("INTEREST",)), ("ebt", ("EBT",)),
         ("tax", ("TAX",)), ("np", ("NET",))]
PANELS = [("selfpay_ins", ("Self-pay",)), ("checkup", ("ตรวจสุขภาพ",)), ("heart", ("ศูนย์หัวใจ",)),
          ("sso", ("ประกันสังคม",)), ("total", ("รายได้จากการดำเนินกิจการ",))]
IMAGE_TITLES = ("Revenue Trends",)
VAL = re.compile(r"^-?[\d,]*\d\.\d+$|^-?\d{1,3}(,\d{3})+$")


def per_key(tok, year):
    """('Q3', '2569') -> '2026Q3'; ('9M', '2569') -> '9M2026'; (None, '2568') -> 'FY2025'."""
    ce = int(year) - 543
    if tok and tok[0] == "Q":
        return "%dQ%s" % (ce, tok[1])
    if tok and tok[1:] == "M":
        return "%s%d" % (tok, ce)
    return "FY%d" % ce


def _xc(w):
    return (w[0] + w[2]) / 2


# ------------------------------------------------------------------ by hospital
def hospital_page(W, src):
    """One 'Individual Company' table -> {unit: {item: {LY|CY: v}}}, period keys, notes."""
    notes = []
    head = [w for w in W if w[4] in [n for _, n in HOSPITALS] + ["CONSOLIDATED"]]
    if len(head) < 5:
        return None, None, ["hospital header not found"]
    hy = max(w[1] for w in head if w[4] == "CONSOLIDATED")
    yrs = [w for w in W if re.fullmatch(r"25\d\d", w[4]) and hy < w[1] < hy + 90]
    toks = [w[4] for w in W if re.fullmatch(r"Q[1-4]|[369]M", w[4]) and hy < w[1] < hy + 90]
    years = sorted({w[4] for w in yrs})
    if len(years) != 2:
        return None, None, ["period header not found (%s)" % years]
    kind = toks[0] if toks else None
    if kind and kind[0] == "Q" and len(set(toks)) > 1:
        notes.append("mixed period tokens %s" % sorted(set(toks)))
    periods = {"LY": per_key(kind, years[0]), "CY": per_key(kind, years[1])}
    rev_lab = [w for w in W if w[4].startswith("รายได้จากการบริการ") and w[1] > hy]
    if not rev_lab:
        return None, None, ["revenue row not found"]
    ry = rev_lab[0][1]
    tmpl = sorted([w for w in W if VAL.match(w[4]) and ry - 6 <= w[1] <= ry + 14 and w[0] > rev_lab[0][2]], key=_xc)
    if len(tmpl) != 11:                             # 4 x (LY, CY) + consolidated (LY, CY, CHG); % columns are not numbers here
        return None, None, ["revenue row has %d amounts, expected 11" % len(tmpl)]
    cols = [_xc(w) for w in tmpl]
    role = []                                       # (unit, LY/CY) per column index; None = the change column
    for h in range(4):
        role += [(UNITS[h], "LY"), (UNITS[h], "CY")]
    role += [("consolidated", "LY"), ("consolidated", "CY"), None]
    out = {}
    lab_x = rev_lab[0][2]
    for key, kws in ITEMS:
        if key == "ebit":
            lab = [w for w in W if w[4] == "EBIT" and w[1] > hy]
        elif key == "ebitda":
            lab = [w for w in W if w[4].startswith("EBITDA") and w[1] > hy]
        else:
            lab = [w for w in W if w[1] > hy and w[0] < lab_x and any(w[4] == k or w[4].startswith(k) for k in kws)]
        if key == "gp":
            lab = [w for w in lab if w[4] == "GP"]
        if not lab:
            notes.append("row %s not found" % key); continue
        y = lab[0][1]
        for w in W:
            if not (y - 8 <= w[1] <= y + 12 and w[0] > lab_x - 5 and (VAL.match(w[4]) or w[4] == "-")):
                continue
            i = min(range(len(cols)), key=lambda k: abs(cols[k] - _xc(w)))
            if abs(cols[i] - _xc(w)) > (25 if w[4] == "-" else 32) or role[i] is None:
                continue
            v = 0.0 if w[4] == "-" else num(w[4])[0]
            unit, side = role[i]
            out.setdefault(unit, {}).setdefault(key, {})[side] = {"v": v, "src": "%s (x%d,y%d) Tier 2" % (src, _xc(w), w[1])}
    return out, periods, notes


# ------------------------------------------------------------------ revenue by operation
def operation_page(W, src):
    """Panels with a period-label row under the bars -> {panel: {period: {v, parts, src}}}."""
    labs = sorted([w for w in W if re.fullmatch(r"Q[1-4]|[369]M", w[4])], key=lambda w: (round(w[1]), w[0]))
    rows = {}
    for w in labs:
        rows.setdefault(round(w[1] / 6), []).append(w)
    panels, notes = [], []
    for ws in rows.values():
        ws = sorted(ws, key=lambda w: w[0])
        groups = [[ws[0]]]
        for w in ws[1:]:
            if w[0] - groups[-1][-1][0] < 200:
                groups[-1].append(w)
            else:
                groups.append([w])
        for g in groups:
            cols = []
            for t in g:
                yr = [w for w in W if re.fullmatch(r"25\d\d", w[4]) and abs(w[1] - t[1]) < 4 and 0 < w[0] - t[2] < 30]
                if yr:
                    cols.append({"x": (t[0] + yr[0][2]) / 2, "p": per_key(t[4], yr[0][4])})
            if cols:
                panels.append({"y": g[0][1], "cols": cols, "x0": cols[0]["x"] - 60, "x1": cols[-1]["x"] + 60})
    titles = [(k, w) for k, kws in PANELS for w in W if any(w[4].startswith(x) for x in kws)]
    out = {}
    for pn in panels:
        cx = (pn["x0"] + pn["x1"]) / 2
        cand = [(k, w) for k, w in titles if w[1] < pn["y"] - 40 and abs(_xc(w) - cx) < 260]
        if not cand:
            notes.append("panel at y%d x%d has no title" % (pn["y"], cx)); continue
        key, tw = max(cand, key=lambda kw: kw[1][1])
        top = max([p["y"] for p in panels if p["y"] < pn["y"] and abs((p["x0"] + p["x1"]) / 2 - cx) < 260] + [tw[1]])
        for c in pn["cols"]:
            vals = [w for w in W if VAL.match(w[4]) and top < w[1] < pn["y"] and abs(_xc(w) - c["x"]) < 45]
            vals = [w for w in vals if not any(abs(_xc(w) - d["x"]) < abs(_xc(w) - c["x"]) for d in pn["cols"] if d is not c)]
            if not vals:
                continue
            tot = min(vals, key=lambda w: w[1])                      # top of the bar = the panel total
            out.setdefault(key, {})[c["p"]] = {
                "v": num(tot[4])[0], "src": "%s (x%d,y%d) Tier 2" % (src, _xc(tot), tot[1]),
                "parts": sorted(num(w[4])[0] for w in vals if w is not tot)}
    return out, notes


# ------------------------------------------------------------------ series
def assemble(decks, kind):
    """decks: [{quarter, periods/values}] -> series[unit][item][period] (own-deck values win; others kept for (a))."""
    series, seen = {}, []
    for d in sorted(decks, key=lambda d: d["quarter"]):
        for unit, items in d["values"].items():
            for item, per in items.items():
                for p, val in per.items():
                    own = p == d["quarter"] or p.startswith("FY") or (p[1] == "M" and p.endswith(d["quarter"][:4]))
                    slot = series.setdefault(unit, {}).setdefault(item, {})
                    seen.append((unit, item, p, val["v"], val["src"]))
                    if p not in slot or (own and not slot[p].get("own")):
                        slot[p] = dict(val, own=own)
    return series, seen


def derive(series):
    for unit, items in series.items():
        for item, s in items.items():
            years = sorted({p[:4] for p in s if re.fullmatch(r"\d{4}Q[1-4]", p)} | {p[2:] for p in s if p[:2] in ("6M", "9M", "FY")})
            g = lambda p: s[p]["v"] if p in s else None
            for y in years:
                q1, q2, q3 = g(y + "Q1"), g(y + "Q2"), g(y + "Q3")
                if q2 is None and g("6M" + y) is not None and q1 is not None:
                    s[y + "Q2"] = {"v": round(g("6M" + y) - q1, 2), "src": "6M%s - Q1 [derived]" % y, "derived": True}
                if g(y + "Q3") is None and g("9M" + y) is not None and g("6M" + y) is not None:
                    s[y + "Q3"] = {"v": round(g("9M" + y) - g("6M" + y), 2), "src": "9M%s - 6M [derived]" % y, "derived": True}
                nine = g("9M" + y)
                if nine is None and None not in (g(y + "Q1"), g(y + "Q2"), g(y + "Q3")):
                    nine = g(y + "Q1") + g(y + "Q2") + g(y + "Q3")
                if g(y + "Q4") is None and g("FY" + y) is not None and nine is not None:
                    s[y + "Q4"] = {"v": round(g("FY" + y) - nine, 2), "src": "FY%s - 9M [derived]" % y, "derived": True}


def owner_picks(rep, t):
    """the owner's decisions on restated values: {check name: {use, decided}} (written only on the owner's word)."""
    fp = Path(rep) / ("%s_oppday_topics_owner.json" % t)
    return {r["check"]: r for r in json.loads(fp.read_text(encoding="utf-8")).get("restated") or []} if fp.exists() else {}


def apply_picks(h_series, seen, picks):
    """put the owner's value (and the deck it came from) into the series."""
    for unit, item, p, v, src in seen:
        r = picks.get("%s %s %s restated between decks" % (unit, item, p))
        if r and abs(v - r["use"]) <= 0.005 and p in h_series.get(unit, {}).get(item, {}):
            h_series[unit][item][p] = {"v": v, "src": src, "own": True, "owner": r.get("decided")}


def checks_for(t, hosp_seen, op_series, h_series, rep, picks=None):
    out = []
    picks = picks or {}

    def chk(name, a, b, tol, kind="REVIEW"):
        ok = a is not None and b is not None and abs(a - b) <= tol
        out.append({"check": name, "a": a, "b": b, "diff": None if a is None or b is None else round(a - b, 2),
                    "result": "PASS" if ok else ("MISSING" if a is None or b is None else kind)})
    # (a) restatements: every (unit, item, period) seen in more than one deck
    by = {}
    for unit, item, p, v, src in hosp_seen:
        by.setdefault((unit, item, p), []).append((v, src))
    for (unit, item, p), vs in sorted(by.items()):
        if len(vs) > 1 and max(v for v, _ in vs) - min(v for v, _ in vs) > 0.02:
            name = "%s %s %s restated between decks" % (unit, item, p)
            r = picks.get(name)
            c = {"check": name, "a": vs[0][0], "b": vs[-1][0], "diff": round(vs[-1][0] - vs[0][0], 2),
                 "result": "REVIEW", "src": [s for _, s in vs]}
            if r and any(abs(v - r["use"]) <= 0.005 for v, _ in vs):
                c.update(result="OWNER", use=r["use"], decided=r.get("decided"))
            out.append(c)
    fp = rep / ("%s_financials.json" % t)
    fin = json.loads(fp.read_text(encoding="utf-8"))["facts"] if fp.exists() else {}
    con = (h_series.get("consolidated") or {}).get("rev") or {}
    for p, v in sorted(con.items()):
        f = fin.get("C|rev_hosp|%s" % p)
        if f and not v.get("derived"):
            chk("consolidated revenue %s vs statements (C|rev_hosp)" % p, v["v"], f["v"], 0.02)
    om = (h_series.get("omnoi") or {}).get("rev") or {}
    for p, v in sorted(om.items()):
        f = fin.get("S|rev_hosp|%s" % p)
        if f and not v.get("derived"):
            chk("Om Noi revenue %s vs separate statements (S|rev_hosp)" % p, v["v"], f["v"], 0.02)
    mp = rep / ("%s_mda.json" % t)
    mda = ((json.loads(mp.read_text(encoding="utf-8")).get("revenue_mix") or {}).get("quarterly") or {}) if mp.exists() else {}
    g = lambda k, p: ((op_series.get(k) or {}).get(p) or {}).get("v")
    for p, m in sorted(mda.items()):
        parts = [g(k, p) for k in ("selfpay_ins", "checkup", "heart")]
        if None not in parts and m.get("opd") is not None:
            chk("by-operation %s: self-pay+check-up+heart vs MD&A OPD+IPD (non-capitation)" % p, round(sum(parts), 2),
                round(m["opd"] + m["ipd"], 2), 0.12)      # three rounded slide bars + rounded MD&A lines
        if g("sso", p) is not None and m.get("sso") is not None:
            chk("by-operation %s: SSO vs MD&A SSO line" % p, g("sso", p), m["sso"], 0.05)
    return out


def render_images(t, decks_pdf, rep):
    img = rep / "img"
    img.mkdir(parents=True, exist_ok=True)
    vp = rep / ("%s_oppday_image_values.json" % t)
    have = json.loads(vp.read_text(encoding="utf-8")) if vp.exists() else {"pages": []}
    known = {(x["file"], x["page"]) for x in have["pages"]}
    for pdf in decks_pdf:
        d = pymupdf.open(pdf)
        for i, p in enumerate(d):
            if not any(k in p.get_text() for k in IMAGE_TITLES):
                continue
            name = os.path.basename(pdf)
            png = img / ("%s_p%d.png" % (Path(name).stem, i + 1))
            if not png.exists():
                p.get_pixmap(dpi=110).save(str(png))
            if (name, i + 1) not in known:
                have["pages"].append({"file": name, "page": i + 1, "quarter": deck_quarter(name), "png": str(png),
                                      "read_by": None, "status": "to read", "values": []})
    have["note"] = ("values = [{series, period, v, unit}] read by the AI from the PNG; Tier 2 read from image; "
                    "owner checks before use")
    vp.write_text(json.dumps(have, ensure_ascii=False, indent=1), encoding="utf-8")
    return vp, have


# ------------------------------------------------------------------ pack for the quarterly report (§6)
OPS_KEYS = [("opd_visits", "ผู้ป่วยนอก (ครั้ง)"), ("opd_utilization_pct", "อัตราการใช้บริการ OPD (%)"),
            ("ipd_days", "วันนอนผู้ป่วยใน"), ("occupancy_pct", "อัตราครองเตียง (%)"),
            ("per_bill_opd_baht", "ค่าใช้จ่ายต่อใบเสร็จ OPD (บาท)"), ("per_bill_ipd_baht", "ค่าใช้จ่ายต่อใบเสร็จ IPD (บาท)")]
NATURE_KEYS = [("exp_staff", "เงินเดือนและผลประโยชน์พนักงาน"), ("exp_da", "ค่าเสื่อมราคาและค่าตัดจำหน่าย"),
               ("exp_doctor", "ค่าธรรมเนียมแพทย์"), ("exp_referral", "ค่ารักษาพยาบาลส่งต่อ"), ("exp_medicine", "ยา เวชภัณฑ์และวัสดุ")]
HOSP_ITEMS = [("rev", "รายได้จากการบริการ"), ("gp", "กำไรขั้นต้น"), ("sga", "SG&A"), ("ebitda", "EBITDA"), ("np", "กำไรสุทธิ")]
OP_KEYS = [("selfpay_ins", "Self-pay & Insurance"), ("checkup", "ตรวจสุขภาพเคลื่อนที่"), ("heart", "ศูนย์หัวใจวิชัยเวชฯ"),
           ("sso", "ประกันสังคม")]
NONE_WHY = {"by_operation": "deck Q4 ไม่มีหน้า Revenue by Operation และหน้าในไตรมาสอื่นไม่มีตัวเลขทั้งปี — คำนวณ Q4 ไม่ได้",
            "per_bill": "ค่าเฉลี่ยต่อใบเสร็จเป็นอัตรา ใช้ FY − 9M หา Q4 ไม่ได้ (สไลด์ Q4 แสดงเฉพาะทั้งปี)",
            "before": "ก่อน deck แรกที่มีหน้านี้ใน lake"}


def _qadd(q, n):
    y, k = int(q[:4]), int(q[-1]) - 1 + n
    return "%dQ%d" % (y + k // 4, k % 4 + 1)


def _row(s, qs, why=None, pct=False):
    """one series over the window: [{v, yoy, derived, src}] (+ the reason for an empty cell)."""
    cells = []
    for q in qs:
        c = s.get(q)
        if not isinstance(c, dict) or c.get("v") is None:
            cells.append({"v": None, "why": why(q) if callable(why) else why}); continue
        b = s.get(_qadd(q, -4))
        bv = b.get("v") if isinstance(b, dict) else None
        yoy = None if bv is None else ((c["v"] - bv) if pct else ((c["v"] / bv - 1) if bv else None))
        cells.append({"v": c["v"], "yoy": yoy, "derived": bool(c.get("derived")), "src": c.get("src")})
    return cells


def pack(sdir, ticker, q, n=8):
    """§6 data: every Oppday topic over the n quarters ending q (CE key like 2026Q3)."""
    rep = Path(sdir) / "report"
    ld = lambda name: json.loads((rep / name).read_text(encoding="utf-8")) if (rep / name).exists() else None
    tp, img, ops, nat = (ld("%s_oppday_topics.json" % ticker), ld("%s_oppday_image_values.json" % ticker),
                         ld("%s_ops_metrics.json" % ticker), ld("%s_nature_q.json" % ticker))
    qs = [_qadd(q, -k) for k in range(n - 1, -1, -1)]
    out = {"quarters": qs, "missing": [], "sources": {}}
    if tp:
        bh = tp.get("by_hospital") or {}
        out["by_hospital"] = {u: {it: _row((bh.get(u) or {}).get(it) or {}, qs, NONE_WHY["before"]) for it, _ in HOSP_ITEMS}
                              for u in UNITS if u in bh}
        bo = tp.get("by_operation") or {}
        first = min([p for s in bo.values() for p in s if re.fullmatch(r"\d{4}Q[1-4]", p)] or [q])
        why_op = lambda p: NONE_WHY["before"] if p < first else NONE_WHY["by_operation"]
        out["by_operation"] = {k: _row(bo.get(k) or {}, qs, why_op) for k, _ in OP_KEYS}
        out["sources"]["by_hospital"] = [d["src"] for d in tp["decks"]["by_hospital"]]
        out["sources"]["by_operation"] = [d["src"] for d in tp["decks"]["by_operation"]]
        out["checks"] = [c for c in tp.get("checks") or [] if c["result"] not in ("PASS", "OWNER")]
        out["owner"] = [c for c in tp.get("checks") or [] if c["result"] == "OWNER"]
        out["checks_n"] = len(tp.get("checks") or [])
        out["hospitals"] = dict(HOSPITALS)
    else:
        out["missing"].append("oppday_topics.json (run oppday_topics.py %s)" % ticker)
    if ops:
        m = ops.get("metrics") or {}
        why_ops = lambda k: (lambda p: NONE_WHY["per_bill"] if k.startswith("per_bill") and p.endswith("Q4") else NONE_WHY["before"])
        out["ops"] = {k: _row(m.get(k) or {}, qs, why_ops(k), pct=k.endswith("_pct")) for k, _ in OPS_KEYS}
        out["sources"]["ops"] = ops.get("sources")
    else:
        out["missing"].append("ops_metrics.json (oppday_ops.py)")
    if nat:
        se = nat.get("series") or {}
        rev = se.get("rev_hosp") or {}
        out["nature"] = {}
        for k, _ in NATURE_KEYS:
            s = se.get(k) or {}
            ratio = {p: {"v": s[p]["v"] / rev[p]["v"] * 100, "src": s[p]["src"]} for p in s if p in rev and rev[p]["v"]}
            out["nature"][k] = _row(ratio, qs, NONE_WHY["before"], pct=True)
        out["sources"]["nature"] = [d["file"] + " p.%s" % d["page"] for d in nat.get("decks") or []]
    else:
        out["missing"].append("nature_q.json (oppday_chart_extract.py)")
    if img:
        bands = {}
        for pg in img.get("pages") or []:
            for v in pg.get("values") or []:
                bands.setdefault(v["series"], {})[v["period"]] = v.get("band")
        out["centre_bands"] = {"quarters": sorted({pg["quarter"] for pg in img["pages"]}), "bands": bands,
                               "status": sorted({pg.get("status") for pg in img["pages"]}),
                               "src": ["%s p.%d" % (pg["file"], pg["page"]) for pg in img["pages"]],
                               "note": img.get("note")}
    else:
        out["missing"].append("oppday_image_values.json (oppday_topics.py --images, then the AI reads the PNGs)")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ticker"); ap.add_argument("--images", action="store_true"); ap.add_argument("--check-images", action="store_true")
    a = ap.parse_args()
    t = a.ticker.upper()
    lake = Path(CFG["data_lake_dir"]) / "TH" / t / "transcripts"
    rep = Path(JS["work_root"]) / t / "report"
    pdfs = sorted(glob.glob(str(lake / "*_Oppday_Q[1-4]-25[0-9][0-9]_slides.pdf")))
    hosp, ops, notes = [], [], []
    for pdf in pdfs:
        name, dq = os.path.basename(pdf), deck_quarter(os.path.basename(pdf))
        for i, p in enumerate(pymupdf.open(pdf)):
            txt = p.get_text()
            src = "%s p.%d" % (name, i + 1)
            if "CONSOLIDATED" in txt and "SG&A" in txt:
                vals, periods, n = hospital_page(p.get_text("words"), src)
                notes += ["%s: %s" % (src, x) for x in n]
                if vals:
                    hosp.append({"quarter": dq, "src": src, "periods": periods, "values": {
                        u: {it: {periods[s]: v for s, v in sides.items()} for it, sides in items.items()} for u, items in vals.items()}})
            if "Revenue by Operation" in txt:
                vals, n = operation_page(p.get_text("words"), src)
                notes += ["%s: %s" % (src, x) for x in n]
                if vals:
                    ops.append({"quarter": dq, "src": src, "values": {"group": vals}})
    h_series, h_seen = assemble(hosp, "hosp")
    picks = owner_picks(rep, t)
    apply_picks(h_series, h_seen, picks)
    derive(h_series)
    o_series, o_seen = assemble(ops, "ops")
    derive(o_series)
    o_series = o_series.get("group", {})          # one 'unit' (the group) per by-operation page
    checks = checks_for(t, h_seen + [("op:" + u, i, p, v, s) for u, i, p, v, s in o_seen], {k: v for k, v in o_series.items()},
                        h_series, rep, picks)
    out = {"ticker": t, "unit": "THB million", "tier": 2,
           "source": "Oppday slides read by position (oppday_topics.py); derived quarters marked",
           "decks": {"by_hospital": [{k: d[k] for k in ("quarter", "src", "periods")} for d in hosp],
                     "by_operation": [{k: d[k] for k in ("quarter", "src")} for d in ops]},
           "hospitals": dict(HOSPITALS), "by_hospital": h_series, "by_operation": o_series, "checks": checks, "notes": notes}
    path = rep / ("%s_oppday_topics.json" % t)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    qs = lambda s: sorted({p for it in s.values() for p in it if re.fullmatch(r"\d{4}Q[1-4]", p)})
    print("by_hospital: %d tables -> quarters %s" % (len(hosp), ", ".join(qs(h_series.get("consolidated", {})))))
    print("by_operation: %d pages -> quarters %s" % (len(ops), ", ".join(qs(o_series))))
    for n in notes:
        print("  note", n)
    bad = [c for c in checks if c["result"] not in ("PASS", "OWNER")]
    own = [c for c in checks if c["result"] == "OWNER"]
    print("checks %d, PASS %d, OWNER %d, REVIEW/MISSING %d" % (len(checks), len(checks) - len(bad) - len(own), len(own), len(bad)))
    for c in own:
        print("  OWNER %s  use=%s (%s)" % (c["check"], c["use"], c["decided"]))
    for c in bad:
        print("  %s %s  a=%s b=%s diff=%s" % (c["result"], c["check"], c["a"], c["b"], c["diff"]))
    print("->", path)
    if a.images or a.check_images:
        vp, have = render_images(t, pdfs, rep)
        todo = [x for x in have["pages"] if not x["values"]]
        print("image pages %d (%d still to read) -> %s" % (len(have["pages"]), len(todo), vp))
        for x in todo:
            print("  read %s" % x["png"])


if __name__ == "__main__":
    main()
