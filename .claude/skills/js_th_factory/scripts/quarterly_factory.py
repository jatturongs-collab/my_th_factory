r"""quarterly_factory.py - Mode 2 for FACTORY stocks: data pack + report body (quarterly.py dispatches here when the
financials come from extract_fs_lake.py).

    python -X utf8 quarterly.py data   --ticker TMW --quarter Q2-2569     # -> work\TMW\report\TMW_quarterly_data_Q2-2569.json
    python -X utf8 quarterly.py check  --ticker TMW --quarter Q2-2569     # narrative check (render_quarterly.check + factory keys)
    python -X utf8 quarterly.py render --ticker TMW --quarter Q2-2569     # -> TMW_Quarterly_Report_Q2-2569-v<N>.md/.html

Every number comes from work\<T>\report\<T>_financials.json (extract_fs_lake + fs_notes_factory + mda_fx, Tier 1),
the leading-indicator json (leading_cipa.py, Tier 3), thesis.md and external_sources.scan. Periods are the company's
fiscal quarters (fiscal.py) and are shown with month ranges (memory.md L17). Nothing is estimated here.
  §1 sources + data-quality flags   §2 verdict + kill criteria (thesis.md; Now by thesis_kpi.py)   §3 P&L YoY / QoQ / YTD
  §4 segments + margin ladder + GP bridge   §5 cash, inventory, working capital, capex   §6 Oppday (Tier 2)
  §7 leading indicator (CIPA, Tier 3) + watchlist   §8 external items after the quarter end (memory.md L12)
Narrative keys = references/quarterly_narrative_schema.md, plus `segment_notes` (§4) and `leading_notes` (§7);
`mix_notes` is accepted as an alias of `segment_notes`.
"""
import json, re, sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fiscal  # noqa: E402
import quarter_sources as QS  # noqa: E402
import external_sources as XS  # noqa: E402
import thesis_kpi as TK  # noqa: E402

JS = json.loads((HERE.parent / "js_config.json").read_text(encoding="utf-8"))
WORK, REPORTS = Path(JS["work_root"]), Path(JS["reports_root"])

# id, label, kind, fact key (None = computed), abs (show expense as positive)
HEAD = [
    ("rev", "รายได้จากการขาย", "amt", "rev_sales", False),
    ("cogs", "ต้นทุนขาย", "amt", "cogs", True),
    ("gp", "กำไรขั้นต้น", "amt", None, False),
    ("gpm", "อัตรากำไรขั้นต้น (GPM)", "pct", None, False),
    ("other_income", "รายได้อื่น", "amt", "other_income", False),
    ("selling", "ค่าใช้จ่ายในการขาย", "amt", "selling", True),
    ("admin", "ค่าใช้จ่ายในการบริหาร", "amt", "admin", True),
    ("sga", "SG&A รวม", "amt", None, False),
    ("sga_pct", "SG&A / รายได้จากการขาย", "pct", None, False),
    ("ebit", "กำไรจากการดำเนินงาน (ตามงบ)", "amt", "op_profit", False),
    ("fin_cost", "ต้นทุนทางการเงิน", "amt", "fin_cost", True),
    ("pbt", "กำไรก่อนภาษี", "amt", "pbt", False),
    ("tax", "ภาษีเงินได้", "amt", "tax", True),
    ("etr", "อัตราภาษีที่แท้จริง (ETR)", "pct", None, False),
    ("np", "กำไรสุทธิ", "amt", "np", False),
    ("fx", "FX ที่ตัดออก ก่อนภาษี (MD&A เมื่อมี / งบกระแสเงินสด)", "amt", "fx_core_pl", False),
    ("core_np", "กำไรปกติ (NP − FX − เพลิงไหม้ หลังภาษี)", "amt", "core_np", False),
    ("core_np_m", "อัตรากำไรปกติ", "pct", None, False),
    ("eps", "กำไรต่อหุ้น (บาท)", "amt", "eps", False),
]


FACTORY_SLIDE_METRICS = ["อัตราการใช้กำลังการผลิต (U-rate) แยกโรงงาน / ส่วนงาน", "ปริมาณขาย (ชิ้น) แยกส่วนงาน",
                         "สัดส่วนลูกค้า / แบรนด์กล้อง", "การปรับราคาขายและต้นทุนวัตถุดิบ (เม็ดพลาสติก, แมกนีเซียม)",
                         "แผนลงทุน / สายการผลิตใหม่ (ชิ้นส่วนแมกนีเซียมยานยนต์)", "เป้าหมาย / guidance บนสไลด์"]


def flag(out, code, level, text, src=None):
    out.append({"code": code, "level": level, "text": text, "src": src})


def pct(a, b):
    return None if a is None or b in (None, 0) else a / b - 1


class F:
    def __init__(self, fin):
        self.f = fin["facts"]

    def v(self, key, per):
        x = self.f.get("C|%s|%s" % (key, per))
        return None if x is None else x["v"]

    def s(self, key, per):
        x = self.f.get("C|%s|%s" % (key, per))
        return None if x is None else x["src"]


def periods(qt):
    """json keys: cur, previous quarter, same quarter last year, YTD, YTD last year, last FY end (balance comparative)"""
    lab = qt["period"]
    k = lambda l: "%dQ%s" % (int(l[-4:]) - 543, l[1])
    q, be = qt["q"], qt["be"]
    ytd = lambda b: ("%dQ1" % (b - 543)) if q == 1 else ("FY%d" % (b - 543) if q == 4 else "%dM%d" % (3 * q, b - 543))
    return {"cur": k(lab), "pq": k(fiscal.prev_quarter(lab)), "py": k(fiscal.shift(lab, -4)),
            "ytd": ytd(be), "ytd_py": ytd(be - 1), "fy_prev": "FY%d" % (be - 1 - 543)}


def line_values(F_, key, per, absval):
    v = F_.v(key, per)
    return None if v is None else (abs(v) if absval else v)


def headline(F_, P):
    rows, by = [], {}
    cols = ("cur", "pq", "py", "ytd", "ytd_py")
    for rid, lab, kind, key, absval in HEAD:
        r = {"id": rid, "label": lab, "kind": kind}
        for c in cols:
            per = P[c]
            if key:
                r[c] = line_values(F_, key, per, absval)
            else:
                g = lambda x: by[x].get(c)
                try:
                    r[c] = {"gp": lambda: g("rev") - g("cogs"), "gpm": lambda: (g("rev") - g("cogs")) / g("rev"),
                            "sga": lambda: g("selling") + g("admin"), "sga_pct": lambda: (g("selling") + g("admin")) / g("rev"),
                            "etr": lambda: g("tax") / g("pbt"), "core_np_m": lambda: g("core_np") / g("rev")}[rid]()
                except (TypeError, ZeroDivisionError):
                    r[c] = None
        if kind == "pct":
            r["qoq_pt"] = None if r["cur"] is None or r["pq"] is None else r["cur"] - r["pq"]
            r["yoy_pt"] = None if r["cur"] is None or r["py"] is None else r["cur"] - r["py"]
            r["ytd_pt"] = None if r["ytd"] is None or r["ytd_py"] is None else r["ytd"] - r["ytd_py"]
        else:
            r["qoq"], r["yoy"], r["ytd_yoy"] = pct(r["cur"], r["pq"]), pct(r["cur"], r["py"]), pct(r["ytd"], r["ytd_py"])
        r["src"] = F_.s(key, P["cur"]) if key else "คำนวณจากแถวในตาราง"
        rows.append(r)
        by[rid] = r
    return rows


def segments(F_, P, names):
    rows, total_gp = [], {}
    segs = sorted(names, key=lambda s: int(s[3:]))
    for c in ("cur", "pq", "py", "ytd", "ytd_py"):
        total_gp[c] = sum(F_.v("%s_gp" % s, P[c]) or 0 for s in segs)
    for s in segs:
        r = {"id": s, "label": names[s].replace("ส่วนงานผลิตและจำหน่าย", ""), "kind": "amt"}
        for c in ("cur", "pq", "py", "ytd", "ytd_py"):
            rev, gp = F_.v("%s_rev" % s, P[c]), F_.v("%s_gp" % s, P[c])
            r[c] = rev
            r["gp_" + c] = gp
            r["gpm_" + c] = None if rev in (None, 0) or gp is None else gp / rev
        tot = F_.v("rev_sales", P["cur"])
        r["share"] = None if not tot or r["cur"] is None else r["cur"] / tot
        r["gp_share"] = None if not total_gp["cur"] or r["gp_cur"] is None else r["gp_cur"] / total_gp["cur"]
        r["yoy"], r["qoq"], r["ytd_yoy"] = pct(r["cur"], r["py"]), pct(r["cur"], r["pq"]), pct(r["ytd"], r["ytd_py"])
        r["gpm_pt"] = None if r["gpm_cur"] is None or r["gpm_py"] is None else r["gpm_cur"] - r["gpm_py"]
        # GP bridge YoY: volume effect = Δrevenue × last year's GPM, margin effect = ΔGPM × this year's revenue
        if None not in (r["cur"], r["py"], r["gpm_py"], r["gpm_cur"]):
            r["bridge_volume"] = (r["cur"] - r["py"]) * r["gpm_py"]
            r["bridge_margin"] = (r["gpm_cur"] - r["gpm_py"]) * r["cur"]
            r["bridge_total"] = r["gp_cur"] - r["gp_py"]
        r["src"] = F_.s("%s_rev" % s, P["cur"])
        rows.append(r)
    return {"rows": rows, "total_gp": total_gp}


def seasonality(F_, qt, seg, years=4):
    """share of this fiscal quarter in its fiscal year's segment revenue, last full years"""
    out = []
    for back in range(1, years + 1):
        be = qt["be"] - back
        fy = F_.v("%s_rev" % seg, "FY%d" % (be - 543))
        qv = F_.v("%s_rev" % seg, "%dQ%d" % (be - 543, qt["q"]))
        if fy and qv is not None:
            out.append({"fy": "FY-%d" % be, "share": qv / fy, "q": qv, "fy_total": fy})
    return out


def balance(F_, P):
    b = {}
    for c in ("cur", "fy_prev", "py"):
        per = P[c]
        g = lambda k: F_.v(k, per)
        cash, st = g("cash"), g("st_invest") or 0
        lease = (g("lease_cur") or 0) + (g("lease_lt") or 0)
        debt = sum(g(k) or 0 for k in ("st_debt", "lt_debt_cur", "lt_debt"))
        b[c] = {"cash": cash, "st_invest": st, "cash_total": None if cash is None else cash + st, "lease": lease, "debt": debt,
                "net_cash": None if cash is None else cash + st - lease - debt, "inventory": g("inventory"),
                "inv_rm": g("inv_rm"), "inv_wip": g("inv_wip"), "inv_fg": g("inv_fg"), "inv_nrv": g("inv_total_nrv"),
                "receivables": g("receivables"), "payables": g("payables"), "total_equity": g("total_equity")}
    for c in ("cur", "py"):                         # days on the quarter's flows, annualised x4
        per = P[c]
        rev, cogs = F_.v("rev_sales", per), F_.v("cogs", per)
        x = b[c]
        if rev and cogs:
            x["dso"] = x["receivables"] / (rev * 4) * 365 if x["receivables"] else None
            x["dio"] = x["inventory"] / (abs(cogs) * 4) * 365 if x["inventory"] else None
            x["dpo"] = x["payables"] / (abs(cogs) * 4) * 365 if x["payables"] else None
            x["ccc"] = None if None in (x["dso"], x["dio"], x["dpo"]) else x["dso"] + x["dio"] - x["dpo"]
            x["wip_fg_days"] = None if None in (x["inv_wip"], x["inv_fg"]) else (x["inv_wip"] + x["inv_fg"]) / (abs(cogs) * 4) * 365
    cf = {}
    for c in ("cur", "ytd", "py", "ytd_py"):
        per = P[c]
        g = lambda k: F_.v(k, per)
        capex = sum(abs(g(k) or 0) for k in ("capex_ppe", "capex_intang", "capex_mold"))
        cfo = g("cfo")
        cf[c] = {"cfo": cfo, "capex": capex, "fcf": None if cfo is None else cfo - capex, "div_paid": abs(g("div_paid") or 0),
                 "da": g("cf_da"), "np": g("np"), "cfo_np": None if cfo is None or not g("np") else cfo / g("np")}
    return {"bs": b, "cf": cf}


def integrity(fin, P, qt):
    out = []
    keep = set(P.values())
    for fl in fin.get("flags") or []:
        per = re.findall(r"\b(\d{4}Q[1-4]|[369]M\d{4}|FY\d{4})\b", fl)
        if any(p in keep for p in per) or fl.startswith(("NOTE TIE", "MDA FX")) and any(p in fl for p in keep):
            flag(out, fl.split(" ")[0], "warn", fl)
    for fl in fin.get("flags") or []:
        if fl.startswith("CORE FX mixed") and any(p in fl for p in keep):
            flag(out, "CORE_FX_MIXED", "warn", fl)
    if fin.get("tieout"):
        flag(out, "TIEOUT", "stop", "tie-out failures in financials.json: %s" % "; ".join(fin["tieout"][:5]))
    return out


def leading(ticker, lab):
    p = WORK / ticker / "report" / ("%s_leading_%s.json" % (ticker, lab))
    if not p.is_file():
        return None
    d = json.loads(p.read_text(encoding="utf-8"))
    d["file"] = "reports/%s/%s_leading_%s.md" % (ticker, ticker, lab)
    for r in d.get("backtest") or []:              # percentages as fractions so pack_numbers treats them as %
        for k in ("seg_yoy", "cipa_yoy"):
            if r.get(k) is not None:
                r[k + "_f"] = r[k] / 100
    return d


def build(ticker, quarter, sdir=None, fetch=False):
    import quarterly as Q
    qt = QS.parse_quarter(quarter)
    sdir = Path(sdir) if sdir else WORK / ticker
    src = QS.detect(ticker, qt)
    sl = (src.get("unavailable") or {}).get("slides")
    if sl is not None:                              # factory list, not the hospital one (occupancy, SSO, beds)
        sl["metrics"] = FACTORY_SLIDE_METRICS
        sl["reference"] = sl.get("reference")
    pk = {"ticker": ticker, "model": "factory", "quarter": qt, "generated": datetime.now().isoformat(timespec="seconds"),
          "mode": "quarterly", "stock_dir": str(sdir), "banner": QS.to_json(src), "banner_md": QS.banner_md(src),
          "status": src["status"]}
    if src["status"] == "STOP":
        return pk
    fin = json.loads((sdir / "report" / ("%s_financials.json" % ticker)).read_text(encoding="utf-8"))
    F_ = F(fin)
    P = periods(qt)
    lab = lambda key: fiscal.display(ticker, fiscal.from_key(key))
    pk["group"] = bool(fin.get("group"))             # HTECH = consolidated; header text follows the data (memory.md L35)
    pk["periods"] = P
    pk["labels"] = {c: lab(k) for c, k in P.items()}
    pk["headline"] = headline(F_, P)
    pk["mix"] = segments(F_, P, fin.get("segments") or {})
    main_seg = "seg2" if "seg2" in (fin.get("segments") or {}) else None
    pk["seasonality"] = seasonality(F_, qt, main_seg) if main_seg else []
    pk["balance"] = balance(F_, P)
    import segment_history as SH                     # §4b product mix / GPM mix by fiscal year (owner 26 Nov 2569)
    pk["history"] = SH.history(fin, ticker)
    integ = integrity(fin, P, qt)
    for f_ in src.get("flags") or []:
        flag(integ, "OPPDAY", "warn", f_)
    pk["uses_cipa"] = uses_cipa(ticker)
    if fetch and pk["uses_cipa"]:                    # every data run asks the bot for a newer CIPA month (owner 27 Nov 2569)
        res = cipa_fetch()
        pk["cipa_fetch"] = res
        if res["status"] == "error":
            flag(integ, "CIPA_FETCH", "warn", "ดึง CIPA ไม่สำเร็จ: %s" % res["text"])
        elif res["new"]:
            flag(integ, "CIPA_UPDATED", "warn", "bot ดึง CIPA เดือนใหม่แล้ว (%s) — รัน leading_cipa.py %s ใหม่ก่อน render "
                                                 "เพื่อให้ §7 ใช้ข้อมูลล่าสุด" % (", ".join(res["new"]), ticker))
    pk["leading"] = leading(ticker, qt["period"])
    pk["cipa_chart"] = cipa_chart() if pk["uses_cipa"] else None
    # paper-packaging industry data (MOC + OIE, Tier 3) for the stocks sector_paper.STOCKS lists (owner 29 Nov 2569: UTP)
    import sector_paper as SP
    pk["sector"] = SP.for_report(ticker, fin, qt["period"], "Q")
    for x in (pk["sector"] or {}).get("stale") or []:
        flag(integ, x["code"], "warn", x["text"])
    for m in (pk["sector"] or {}).get("missing") or []:
        flag(integ, "SECTOR_MISSING", "warn", "ไม่มีไฟล์ %s ใน %s" % (m, pk["sector"]["folder"]))
    import leading_htech as LH                       # stock-only leading data, references\leading\ (owner 1 Dec 2569: HTECH)
    pk["leading_stock"] = LH.for_report(ticker, fin, qt["period"])
    import backlog as BL                             # order backlog (Tier 2, TRT only - owner 3 Dec 2569)
    pk["backlog"] = BL.report_lines(ticker, WORK / ticker / "report", LH.folder(ticker).parent.parent / "transcripts")
    if pk["leading_stock"] is None:
        import leading_tog as LT                     # TOG: Thai customs HS 9001.50/9001.40 + destinations (owner 1 Dec 2569)
        pk["leading_stock"] = LT.for_report(ticker, fin, qt["period"])
    if pk["leading_stock"] is None:
        import leading_trt as LTR                    # TRT: Thai transformer exports + PPI + 59-2 (owner 3 Dec 2569)
        pk["leading_stock"] = LTR.for_report(ticker, fin, qt["period"])
    for x in (pk["leading_stock"] or {}).get("stale") or []:
        flag(integ, x["code"], "warn", x["text"])
    for m in (pk["leading_stock"] or {}).get("missing") or []:
        flag(integ, "LEADING_MISSING", "warn", m)
    if pk["sector"] or pk["leading_stock"]:
        pass                                         # the leading indicator is the industry / stock-only data, not CIPA
    elif not pk["uses_cipa"]:
        flag(integ, "LEADING_NONE", "warn", "%s: CIPA ไม่เกี่ยวกับธุรกิจนี้ (leading_cipa.SEGMENT ไม่มี %s) — เจ้าของยังไม่เลือกตัวชี้นำ"
             % (ticker, ticker))
    elif pk["cipa_chart"] is None:
        flag(integ, "CIPA_CHART_MISSING", "warn", "ไม่มีไฟล์ *_CIPA_dsc-chart.pdf ใน %s" % CIPA_DIR)
    elif pk["cipa_chart"]["stale"]:
        flag(integ, "CIPA_STALE", "warn", pk["cipa_chart"]["stale"])
    if pk["leading"] is None and pk["uses_cipa"]:
        flag(integ, "LEADING_MISSING", "warn", "ไม่มีผลตัวชี้นำ (leading_cipa.py %s) ของ %s" % (ticker, qt["period"]))
    pk["thesis"] = Q.thesis_section(ticker, Path(src["lake"]), integ)
    # kill criteria computed by script over every quarter the rule needs (memory.md L22); None = no criterion file
    pk["thesis_kpi"] = TK.evaluate(ticker, fin, qt["period"])
    if pk["thesis_kpi"] is None:
        flag(integ, "KPI_CRITERIA_MISSING", "warn", "ไม่มี %s — §2 ไม่มีค่า Now ที่สคริปต์คำนวณ" % TK.criteria_path(ticker).name)
    else:
        if pk["thesis_kpi"].get("note"):
            flag(integ, "KPI_DRAFT", "warn", pk["thesis_kpi"]["note"])
        for m in TK.id_mismatch(pk["thesis_kpi"], pk["thesis"]):
            flag(integ, "KPI_IDS", "warn", m)
    pk["external"] = XS.scan(src["lake"], qt["ce"], qt["q"])
    pk["integrity"] = integ
    # ratios kept under keys the generic number check does not know -> listed once as percentages (check traces them)
    vals = [r[k] for r in pk["mix"]["rows"] for k in r if (k.startswith("gpm_") or k in ("share", "gp_share")) and isinstance(r[k], float)]
    vals += [s["share"] for s in pk["seasonality"]]
    for c in (pk.get("history") or {}).get("cols") or []:
        vals += [x for x in (c["gpm"], c["npm"]) if x is not None]
        vals += [sv[k] for sv in c["seg"].values() for k in ("gpm", "share", "gp_share") if sv.get(k) is not None]
    vals += [r[k] for r in ((pk["leading"] or {}).get("backtest") or []) for k in ("cipa_yoy_f", "seg_yoy_f") if r.get(k) is not None]
    vals += ((pk["leading_stock"] or {}).get("nums") or {}).get("values") or []
    pk["pct_values"] = {"kind": "pct", "values": vals}
    if any(x["level"] == "stop" for x in integ):
        pk["status"] = "STOP"
    return pk


# ------------------------------------------------------------------ text
def n2(v, d=2):
    return "–" if v is None else ("{:,.%df}" % d).format(v)


def p1(v, sign=True):
    return "–" if v is None else (("%+.1f%%" if sign else "%.1f%%") % (v * 100))


def pt(v):
    return "–" if v is None else "%+.1f pt" % (v * 100)


def digest(pk):
    L = ["FACTORY data pack %s %s  status %s" % (pk["ticker"], pk["labels"]["cur"], pk["status"]), "headline (cur | YoY | QoQ | YTD YoY):"]
    for r in pk["headline"]:
        if r["kind"] == "pct":
            L.append("  %-40s %s  yoy %s  qoq %s  ytd %s" % (r["label"], p1(r["cur"], False), pt(r["yoy_pt"]), pt(r["qoq_pt"]), pt(r["ytd_pt"])))
        else:
            L.append("  %-40s %s  yoy %s  qoq %s  ytd %s" % (r["label"], n2(r["cur"]), p1(r["yoy"]), p1(r["qoq"]), p1(r["ytd_yoy"])))
    L.append("segments:")
    for r in pk["mix"]["rows"]:
        L.append("  %-30s rev %s (%s YoY) GP %s GPM %s (%s) bridge vol %s margin %s" % (
            r["label"], n2(r["cur"]), p1(r["yoy"]), n2(r["gp_cur"]), p1(r["gpm_cur"], False), pt(r["gpm_pt"]),
            n2(r.get("bridge_volume")), n2(r.get("bridge_margin"))))
    b = pk["balance"]
    L.append("balance cur: net cash %s, inventory %s (WIP %s FG %s RM %s), CCC %s days, CFO ytd %s capex ytd %s" % (
        n2(b["bs"]["cur"]["net_cash"]), n2(b["bs"]["cur"]["inventory"]), n2(b["bs"]["cur"]["inv_wip"]), n2(b["bs"]["cur"]["inv_fg"]),
        n2(b["bs"]["cur"]["inv_rm"]), n2(b["bs"]["cur"].get("ccc"), 0), n2(b["cf"]["ytd"]["cfo"]), n2(b["cf"]["ytd"]["capex"])))
    for c in (pk.get("thesis_kpi") or {}).get("criteria") or []:
        L.append("KPI %s [%s] %s" % (c["id"], c["status"], c["now"][:160]))
    for x in pk["integrity"]:
        L.append("INTEGRITY [%s] %s: %s" % (x["level"], x["code"], x["text"][:160]))
    sc = pk.get("sector")
    if sc:                                           # the same tables the report prints in §7 (script-computed, Tier 3)
        L.append("SECTOR (MOC + OIE, Tier 3 lead, never a company figure) -> %s" % sc["file"])
        for k in ("p1", "p2", "p4", "p5"):
            L += ["  " + x for x in sc["parts"][k] if x.strip()]
    ls = pk.get("leading_stock")
    if ls:
        L.append("LEADING (stock-only, Tier 3 lead, never a company figure) -> %s" % ls["file"])
        L += ["  " + x for x in ls["body"] if x.strip()]
    L.append("external items: %s" % ", ".join(x["id"] for x in pk["external"]["items"]) or "none")
    return "\n".join(L)


def _it(it):
    if isinstance(it, dict):
        t = it.get("text", "")
        return t + (" *(ที่มา: %s)*" % it["src"] if it.get("src") else "")
    return str(it)


def _items(x):
    return [] if x is None else (x if isinstance(x, list) else [x])


def auto_narrative(pk):
    return {"_auto": True, "ticker": pk["ticker"], "quarter": pk["quarter"]["period"],
            "verdict": "⚙️ ร่างอัตโนมัติ — ยังไม่มี narrative ที่ผ่าน check (ไม่ใช่ความเห็นของนักวิเคราะห์)",
            "thesis_check": [{"id": k["id"], "status": "n/a", "actual": "ยังไม่ได้ประเมิน (ร่างอัตโนมัติ)"} for k in (pk.get("thesis") or {}).get("kill_criteria") or []],
            "watchlist": [{"trigger": "รอ narrative", "threshold": "-"}]}


ENTITY_TEXT = {False: "งบเฉพาะกิจการ (บริษัทไม่มีบริษัทย่อย)", True: "งบการเงินรวม (ส่วนของผู้ถือหุ้นบริษัทใหญ่)"}


def build_md(pk, nar):
    T, Lb, auto = pk["ticker"], pk["labels"], nar.get("_auto")
    hd = {r["id"]: r for r in pk["headline"]}
    fye = fiscal.fy_window(T, fiscal.parse_period(pk["quarter"]["period"])[2])[1]
    L = ["# %s — รายงานไตรมาส %s" % (T, Lb["cur"]), "",            # year-end from fiscal.py (UTP = 31 ธ.ค., TMW = 31 มี.ค.)
         "%s · หน่วย ล้านบาท · ปีบัญชีสิ้นสุด %d %s (ป้ายงวดของบริษัท + ช่วงเดือน) · "
         "สร้าง %s จาก `%s_quarterly_data_%s.json` · ไม่ใช่คำแนะนำซื้อขาย — เจ้าของเป็นผู้ตัดสินใจ"
         % (ENTITY_TEXT[bool(pk.get("group"))], fye.day, fiscal.TH_ABBR[fye.month - 1], pk["generated"][:16], T, pk["quarter"]["period"]), ""]
    if auto:
        L += ["> ⚙️ narrative อัตโนมัติ (placeholder) — ข้อความวิเคราะห์ยังไม่ได้เขียน", ""]
    # §1
    L += ["## 1. แหล่งข้อมูลและคุณภาพข้อมูล", "", pk["banner_md"].replace("## 1. ความครบของข้อมูล", "### แหล่งข้อมูลของงวด"), ""]
    if pk["integrity"]:
        L += ["**ข้อสังเกตด้านข้อมูล**", ""] + ["- [%s] %s" % (x["level"], x["text"]) for x in pk["integrity"]] + [""]
    L += ["- Ledger แหล่งข้อมูล: `reports/%s/sources_used_%s.md`" % (T, pk["quarter"]["period"]), ""]
    # §2
    L += ["## 2. สรุปและ kill criteria", ""] + ["> " + _it(x) for x in _items(nar.get("verdict"))] + [""]
    th = pk.get("thesis") or {}
    judged = {k["id"]: k for k in nar.get("thesis_check") or [] if isinstance(k, dict)}
    kpi = {c["id"]: c for c in (pk.get("thesis_kpi") or {}).get("criteria") or []}
    if th.get("kill_criteria"):
        L += ["| # | เกณฑ์ (thesis.md) | ไตรมาสนี้ | สถานะ | สคริปต์ (thesis_kpi) |", "|---|---|---|---|---|"]
        for k in th["kill_criteria"]:
            j = judged.get(k["id"], {})
            c = kpi.get(k["id"])
            sk = "–" if c is None else ("%s — %s" % (c["status"], c["now"]) if c["status"] != "manual" else "manual (ไม่มีตัวเลข)")
            L.append("| %s | %s — %s | %s | %s | %s |" % (k["id"], k["what"], k["criterion"], _it({"text": j.get("actual", "–"), "src": j.get("src")}).replace("|", "/"),
                                                     j.get("status", "–"), sk.replace("|", "/")))
        L.append("")
        tk = pk.get("thesis_kpi")
        if tk:
            L += ["*สคริปต์: `thesis_kpi.py` จาก `%s` (Tier 1 financials.json; ที่มารายไตรมาสอยู่ใน data pack `thesis_kpi`)%s*" % (
                Path(tk["file"]).name, " — **%s**" % tk["note"] if tk.get("note") else ""), ""]
    ex = nar.get("expectation_check")
    if ex:
        L += ["**ความคาดหวังที่เขียนไว้ก่อนงบ:** %s — %s (%s)" % (ex.get("quarter", ""), ex.get("text", ""), ex.get("held", "")), ""]
    # §3
    L += ["## 3. งบกำไรขาดทุน", "", "| รายการ | %s | %s | YoY | %s | QoQ | %s | %s | YTD YoY |" % (Lb["cur"], Lb["py"], Lb["pq"], Lb["ytd"], Lb["ytd_py"]),
          "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in pk["headline"]:
        if r["kind"] == "pct":
            L.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (r["label"], p1(r["cur"], False), p1(r["py"], False), pt(r["yoy_pt"]),
                                                                    p1(r["pq"], False), pt(r["qoq_pt"]), p1(r["ytd"], False), p1(r["ytd_py"], False), pt(r["ytd_pt"])))
        else:
            d = 3 if r["id"] == "eps" else 2
            L.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (r["label"], n2(r["cur"], d), n2(r["py"], d), p1(r["yoy"]), n2(r["pq"], d),
                                                                    p1(r["qoq"]), n2(r["ytd"], d), n2(r["ytd_py"], d), p1(r["ytd_yoy"])))
    L += ["", "*ที่มา: งบกำไรขาดทุน %s (Tier 1); FX: %s*" % (hd["rev"]["src"] or "", hd["fx"]["src"] or "–"), ""]
    L += [TS_MARK % "summary", ""]
    L += ["- " + _it(x) for x in _items(nar.get("pl_notes"))] + [""]
    # §4
    mx = pk["mix"]
    L += ["## 4. ส่วนงานและบันไดกำไร", "", "| ส่วนงาน | รายได้ %s | YoY | QoQ | สัดส่วนรายได้ | กำไรขั้นต้น | GPM | GPM YoY | สัดส่วน GP | YTD YoY |" % Lb["cur"],
          "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in mx["rows"]:
        L.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (r["label"], n2(r["cur"]), p1(r["yoy"]), p1(r["qoq"]), p1(r["share"], False),
                                                                  n2(r["gp_cur"]), p1(r["gpm_cur"], False), pt(r["gpm_pt"]), p1(r["gp_share"], False), p1(r["ytd_yoy"])))
    L += ["", "**สะพานกำไรขั้นต้น YoY (ผลจากยอดขาย = Δรายได้ × GPM ปีก่อน; ผลจาก margin = ΔGPM × รายได้ปีนี้)**", "",
          "| ส่วนงาน | ผลจากยอดขาย | ผลจาก margin | ΔGP รวม |", "|---|---:|---:|---:|"]
    for r in mx["rows"]:
        L.append("| %s | %s | %s | %s |" % (r["label"], n2(r.get("bridge_volume")), n2(r.get("bridge_margin")), n2(r.get("bridge_total"))))
    L += ["", "*ที่มา: หมายเหตุข้อมูลทางการเงินจำแนกตามส่วนงาน (Tier 1) — %s*" % (mx["rows"][0]["src"] if mx["rows"] else "–"), ""]
    L += [TS_MARK % "seg", ""]
    if pk.get("seasonality"):
        L += ["**ฤดูกาล (สัดส่วนไตรมาส %d ต่อรายได้ทั้งปีของส่วนงานหลัก)**: " % pk["quarter"]["q"] +
              " · ".join("%s %s" % (fiscal.display(T, s["fy"]), p1(s["share"], False)) for s in pk["seasonality"]), ""]
    L += ["- " + _it(x) for x in _items(nar.get("segment_notes") or nar.get("mix_notes"))] + [""]
    if pk.get("history"):
        import segment_history as SH
        L += ["### 4b. product mix และ GPM mix รายปีบัญชี", "", SH.table_md(pk["history"]), "",
              "*ที่มา: หมายเหตุข้อมูลทางการเงินจำแนกตามส่วนงาน + งบกำไรขาดทุน (Tier 1); NPM = กำไรสุทธิ / รายได้จากการขาย; "
              "ปีก่อน FY2563 ไม่อยู่ใน lake จึงไม่แสดง*", ""]
    # §5
    b, c = pk["balance"]["bs"], pk["balance"]["cf"]
    L += ["## 5. เงินสด สินค้าคงเหลือ และเงินทุนหมุนเวียน", "", "| รายการ | %s | %s | %s |" % (Lb["cur"], Lb["fy_prev"], Lb["py"]), "|---|---:|---:|---:|"]
    for k, lab in (("cash", "เงินสด"), ("st_invest", "เงินฝากประจำ / สินทรัพย์ทางการเงินหมุนเวียน"), ("lease", "หนี้สินตามสัญญาเช่า"),
                   ("debt", "เงินกู้ยืม"), ("net_cash", "เงินสดสุทธิ"), ("inventory", "สินค้าคงเหลือ"), ("inv_rm", "  วัตถุดิบ"),
                   ("inv_wip", "  งานระหว่างทำ"), ("inv_fg", "  สินค้าสำเร็จรูป"), ("receivables", "ลูกหนี้การค้าและอื่น"), ("payables", "เจ้าหนี้การค้าและอื่น")):
        L.append("| %s | %s | %s | %s |" % (lab, n2(b["cur"].get(k)), n2(b["fy_prev"].get(k)), n2(b["py"].get(k))))
    L += ["", "| วัน (ไตรมาส × 4) | %s | %s |" % (Lb["cur"], Lb["py"]), "|---|---:|---:|"]
    for k, lab in (("dso", "DSO"), ("dio", "DIO"), ("dpo", "DPO"), ("ccc", "วงจรเงินสด"), ("wip_fg_days", "งานระหว่างทำ + สินค้าสำเร็จรูป (วัน)")):
        L.append("| %s | %s | %s |" % (lab, n2(b["cur"].get(k), 0), n2(b["py"].get(k), 0)))
    L += ["", "| กระแสเงินสด | %s | %s | %s | %s |" % (Lb["cur"], Lb["py"], Lb["ytd"], Lb["ytd_py"]), "|---|---:|---:|---:|---:|"]
    for k, lab in (("cfo", "CFO"), ("capex", "CAPEX เงินสด (PPE + สินทรัพย์ไม่มีตัวตน + แม่พิมพ์)"), ("fcf", "FCF"), ("da", "ค่าเสื่อมราคาและค่าตัดจำหน่าย"),
                   ("div_paid", "เงินปันผลจ่าย"), ("cfo_np", "CFO / กำไรสุทธิ (เท่า)")):
        L.append("| %s | %s | %s | %s | %s |" % (lab, *(n2(c[x].get(k)) for x in ("cur", "py", "ytd", "ytd_py"))))
    L += ["", "*ที่มา: งบฐานะการเงิน งบกระแสเงินสด หมายเหตุสินค้าคงเหลือ (Tier 1); รายการไตรมาสของงบกระแสเงินสด = ผลต่างงบสะสม*", ""]
    L += [TS_MARK % "inv", ""]
    L += ["- " + _it(x) for x in _items(nar.get("balance_flags"))] + [""]
    # §6
    op = nar.get("oppday") or {}
    L += ["## 6. Oppday (Tier 2)", ""]
    if not pk["banner"]["sources"]["slides"]["found"] and not pk["banner"]["sources"]["transcript"]["found"]:
        L += ["**[FLAG: Missing Oppday]** — lake ไม่มีสไลด์หรือคำบรรยายของงวดนี้; ไม่มีคำอธิบายผู้บริหาร / guidance / Q&A", ""]
    for part, lab in (("metrics", "ตัวเลข"), ("guidance", "เป้าหมาย"), ("qa", "Q&A")):
        for it in _items(op.get(part)):
            L.append("- %s: %s — ผู้บริหารกล่าว (Tier 2)" % (lab, _it(it)))
    # §7
    ld = pk.get("leading")
    sc = pk.get("sector")
    if sc:                                           # UTP: government industry data (sector_paper.py, owner 29 Nov 2569)
        L += ["", "## 7. ตัวชี้นำอุตสาหกรรม (MOC + OIE, Tier 3) และ watchlist", ""] + sc["head"] + [""]
        for k, lab in (("p1", "7a. ความต้องการกล่องและแผ่นลูกฟูก (leading indicator)"), ("p2", "7b. ราคานำเข้าวัตถุดิบและกระดาษ"),
                       ("p4", "7c. อัตราการใช้กำลังการผลิต"), ("p5", "7d. ใครส่งกระดาษและกล่องเข้าไทย")):
            L += ["### " + lab, ""] + sc["parts"][k] + [""]
        L += ["รายละเอียดรายปีและไฟล์ที่ใช้: `%s`" % sc["file"], ""] if sc.get("file") else []
    elif pk.get("leading_stock"):                     # HTECH: Thai customs + WDC/STX (leading_htech.py, owner 1 Dec 2569)
        ls = pk["leading_stock"]
        L += ["", "## 7. ตัวชี้นำ (ศุลกากร + WDC/STX, Tier 3) และ watchlist", ""] + ls["head"] + [""] + ls["body"]
        L += ["รายละเอียด: `%s`" % ls["file"], ""] if ls.get("file") else []
    if pk.get("backlog"):                             # TRT: order backlog = leading indicator of revenue (Tier 2)
        L += ["### Backlog (งานในมือ, Tier 2) — ตัวชี้นำรายได้ 1–2 ปี", ""] + pk["backlog"] + ["", TS_MARK % "backlog", ""]
    elif pk.get("uses_cipa", True):
        L += ["", "## 7. ตัวชี้นำ (CIPA, Tier 3) และ watchlist", ""]
    else:                                            # UTP 28 Nov 2569: camera statistics are not a paper maker's indicator
        L += ["", "## 7. ตัวชี้นำ และ watchlist", "",
              "ตัวชี้นำ: เจ้าของยังไม่เลือก — CIPA (ยอดส่งออกกล้อง) ใช้กับหุ้นที่ทำชิ้นส่วนกล้องเท่านั้น ไม่เกี่ยวกับธุรกิจนี้", ""]
    cs = pk.get("cipa_chart")
    if cs:
        L += ["**กราฟ CIPA ล่าสุดใน lake:** `%s` (ข้อมูลถึง %s, Tier 3) · หน้า 1 อยู่ในไฟล์ .html ฉบับเดียวกัน" % (cs["file"], cs["month_th"]), ""]
        if cs.get("stale"):
            L += ["**[FLAG: CIPA_STALE]** %s" % cs["stale"], ""]
        L += [TS_MARK % "cipa", ""]
    if ld:
        L += ["ทดสอบย้อนหลัง %d ไตรมาส: บวก/ลบตรงกัน %d · beta %s · รายละเอียด `%s`" % (ld["n"], ld["hits"], n2(ld["beta"]), ld["file"]), "",
              "| ไตรมาส | CIPA กล้องเปลี่ยนเลนส์ได้ YoY | รายได้ส่วนงาน YoY |", "|---|---:|---:|"]
        for r in (ld.get("backtest") or [])[-4:]:
            L.append("| %s | %s | %s |" % (fiscal.display(T, r["q"]), p1(r.get("cipa_yoy_f")), p1(r.get("seg_yoy_f"))))
        L += ["", "| สมมติฐาน | CIPA YoY | รายได้ส่วนงาน | ที่มาของสมมติฐาน |", "|---|---:|---:|---|"]
        for h in ld.get("hypotheses") or []:
            L.append("| %s | %s | %s | %s |" % (fiscal.display(T, h["q"]), p1(None if h["cipa_yoy"] is None else h["cipa_yoy"] / 100), n2(h["seg"]), h["why"]))
        L.append("")
    L += ["- " + _it(x) for x in _items(nar.get("leading_notes"))] + [""]
    L += ["| สิ่งที่ติดตาม | เกณฑ์ | เหตุผล |", "|---|---|---|"]
    for w in nar.get("watchlist") or []:
        L.append("| %s | %s | %s |" % (w.get("trigger", ""), w.get("threshold", ""), _it({"text": w.get("why", ""), "src": w.get("src")})))
    # §8
    import render_quarterly as R
    L += ["", "## 8. เทียบแหล่งภายนอกหลังสิ้นงวด (หลัง %s)" % pk["external"]["quarter_end"], ""]
    items = {x["id"]: x for x in pk["external"]["items"]}
    for e in nar.get("external") or []:
        x = items.get(e.get("ref"), {})
        L.append("**%s** — %s · %s" % (e.get("ref"), R.EXT_KIND.get(x.get("kind"), x.get("kind", "")), x.get("date", "")))
        if e.get("note"):
            L.append("- %s" % e["note"])
        for cl in e.get("claims") or []:
            L.append("- %s: \"%s\"%s%s" % (R.EXT_CLAIM.get(cl.get("status"), cl.get("status")), cl.get("text", ""),
                                          " · ของเรา: %s" % cl["ours"] if cl.get("ours") else "", " *(ที่มา: %s)*" % cl["src"] if cl.get("src") else ""))
        L.append("")
    if not items:
        L += ["ไม่มีเอกสารภายนอกหลังสิ้นงวด", ""]
    L += __import__("report_files").section(9)      # §9 appendix: file list filled at render by report_files.fill()
    L += ["---", "ป้ายแหล่ง: Tier 1 = งบ หมายเหตุ MD&A One Report · Tier 2 = Oppday / AGM / company visit · Tier 3 = %s, guru, ThaiVI, โบรกเกอร์ (เบาะแสเท่านั้น)"
          % ("MOC/OIE (ข้อมูลอุตสาหกรรม)" if pk.get("sector") else "ศุลกากร MOC + WDC/STX" if pk.get("leading_stock") else "CIPA")]
    return "\n".join(L) + "\n"


TS_MARK = __import__("tearsheet").MARK   # html-only blocks swapped in by finish(); the md keeps a one-line pointer
TS_MD = {"summary": "*(ตาราง \"สรุปผลประกอบการล่าสุด\" จาก tearsheet อยู่ในไฟล์ .html ฉบับเดียวกัน)*",
         "seg": "*(กราฟ REVENUE BY SEGMENT และ GP% BY SEGMENT จาก tearsheet อยู่ในไฟล์ .html ฉบับเดียวกัน)*",
         "inv": "*(กราฟ INVENTORY vs ลูกหนี้การค้า / DIO จาก tearsheet อยู่ในไฟล์ .html ฉบับเดียวกัน)*",
         "backlog": "*(กราฟ BACKLOG 16 ไตรมาส + ครอบคลุมกี่เดือน จาก tearsheet อยู่ในไฟล์ .html ฉบับเดียวกัน)*",
         "cipa": ""}
CIPA_DIR = __import__("leading_cipa").CIPA_CSV.parent     # one path for the CIPA folder (leading_cipa.py)


def uses_cipa(ticker):
    """CIPA leads only the segments listed in leading_cipa.SEGMENT (TMW magnesium = camera bodies); other stocks: none"""
    return ticker.upper() in __import__("leading_cipa").SEGMENT
CIPA_LAG_MONTHS = 2          # CIPA posts month M around the end of M+1: older than today - 2 months = stale


def cipa_chart(folder=CIPA_DIR, today=None):
    """newest <month end>_CIPA_dsc-chart.pdf in the lake (date from the make_name() prefix) + stale check.
    None when the folder has no chart. Fetching is the bot's job (mydata_bot/scripts/cipa.py); this only reports."""
    from datetime import date
    today = today or date.today()
    files = sorted(Path(folder).glob("????-??-??_CIPA_dsc-chart.pdf")) if Path(folder).is_dir() else []
    if not files:
        return None
    f = files[-1]
    y, m = int(f.name[:4]), int(f.name[5:7])
    lim_y, lim_m = divmod(today.year * 12 + today.month - 1 - CIPA_LAG_MONTHS, 12)
    stale = None
    if (y, m) < (lim_y, lim_m + 1):
        stale = ("ไฟล์ล่าสุดเป็นข้อมูล %s %d แต่ควรมีถึง %s %d แล้ว — ให้ดึงไฟล์ CIPA ใหม่ แล้วรัน mydata_bot/scripts/cipa.py --apply "
                 "และ leading_cipa.py ก่อนออกรายงาน" % (fiscal.TH_ABBR[m - 1], y + fiscal.BE, fiscal.TH_ABBR[lim_m], lim_y + fiscal.BE))
    return {"file": f.name, "path": str(f), "month": "%04d-%02d" % (y, m),
            "month_th": "%s %d" % (fiscal.TH_ABBR[m - 1], y + fiscal.BE), "stale": stale}


BOT_CIPA = Path(__import__("leading_cipa").CFG["mydata_dir"]) / "scripts" / "cipa.py"     # the bot (config.json mydata_dir)


def cipa_fetch(script=BOT_CIPA, timeout=300):
    """run the bot: `cipa.py --fetch --apply` (newest GRAPH + month table from www.cipa.jp/e/stats/dc.html when the lake
    lacks that month; rename, .txt twin, cipa_monthly.csv). -> {"status": ok|error, "new": [cipa file names], "text"}"""
    import subprocess
    try:
        r = subprocess.run([sys.executable, "-X", "utf8", str(script), "--fetch", "--apply"], cwd=str(Path(script).parent),
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    except Exception as e:
        return {"status": "error", "new": [], "text": str(e)}
    out = (r.stdout or "") + (r.stderr or "")
    if r.returncode != 0:
        return {"status": "error", "new": [], "text": out.strip().splitlines()[-1] if out.strip() else "exit %d" % r.returncode}
    return {"status": "ok", "new": re.findall(r"^fetched \S+ -> (\S+)$", out, re.M), "text": out.strip()[-300:]}


def cipa_png(path, zoom=1.6):
    """page 1 of the CIPA chart pdf -> base64 png (embedded so the published html stays one file)"""
    import base64, pymupdf
    with pymupdf.open(path) as doc:
        pix = doc[0].get_pixmap(matrix=pymupdf.Matrix(zoom, zoom))
        return base64.b64encode(pix.tobytes("png")).decode("ascii")


def tearsheet(pk):
    """one tearsheet build per render (owner 27 Nov 2569: tearsheet.py is the factory skill's only chart engine)"""
    import tearsheet as TS
    return TS.for_stock(pk["stock_dir"], pk["ticker"], pk["quarter"]["period"])


def finish(md, html, pk, parts=None, css=None):
    """swap the TS markers: tearsheet panels / CIPA page into the html, a pointer into the md (the md stays plain text)"""
    import tearsheet as TS
    if parts is None and any(TS_MARK % k in md for k in ("summary", "seg", "inv", "backlog")):
        ts = tearsheet(pk)
        parts, css = ts["parts"], ts["css"]
    parts = parts or {}
    blocks = {"summary": parts.get("summary", ""),
              "seg": '<div class="g">%s%s</div>' % (parts.get("seg_rev", ""), parts.get("seg_gp", "")) if parts else "",
              "inv": '<div class="g">%s</div>' % parts.get("inv", "") if parts else "",
              "backlog": '<div class="g">%s</div>' % parts.get("backlog", "") if parts and parts.get("backlog") else ""}
    cs = pk.get("cipa_chart")
    if cs and TS_MARK % "cipa" in md:
        try:
            blocks["cipa"] = ('<figure class="cipa"><img alt="CIPA %s page 1" style="max-width:100%%;border:1px solid #ccc" '
                              'src="data:image/png;base64,%s"><figcaption>CIPA %s หน้า 1 (Tier 3) — %s</figcaption></figure>'
                              % (cs["month"], cipa_png(cs["path"]), cs["month_th"], cs["file"]))
        except Exception as e:                     # unreadable pdf: say so in the report, never hide it
            blocks["cipa"] = "<p><b>[FLAG: CIPA_CHART]</b> เปิด %s ไม่ได้: %s</p>" % (cs["file"], e)
    ptr = dict(TS_MD, **({"seg": parts["seg_md"]} if parts.get("seg_md") else {}))   # single segment: note, not a chart pointer
    return TS.swap(md, html, blocks, ptr, css)


def check_extra(pk, nar, tol=None, near=None, hint=True):
    """factory keys the generic check does not visit: segment_notes, leading_notes (numbers traced the same way);
    thesis_check statuses weaker than the thesis_kpi result (memory.md L22)"""
    import render_quarterly as R
    amounts, pcts = R.pack_numbers(pk)
    P = TK.contradictions(pk.get("thesis_kpi"), nar.get("thesis_check"))    # memory.md L22
    for key in ("segment_notes", "leading_notes"):
        for i, it in enumerate(_items(nar.get(key))):
            if isinstance(it, dict) and (it.get("src") or it.get("external")):
                continue
            for tok in R._numbers_ok(it.get("text", "") if isinstance(it, dict) else str(it), amounts, pcts, tol, near):
                P.append("%s[%d]: '%s' not in data pack — add \"src\" or [คำนวณ: ...]%s"
                         % (key, i, tok, R.nearest_hint(tok, amounts, pcts) if hint else ""))
    return P
