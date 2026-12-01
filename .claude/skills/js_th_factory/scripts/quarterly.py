r"""quarterly.py - Mode 2: the quarterly update report for ONE Thai hospital and ONE quarter (data layer).

    (shared data paths: js_config.json thstock_dir / sector_dir - no AI_ROOT; owner 1 Dec 2569)
    python -X utf8 quarterly.py data --ticker RJH --quarter 2569Q3        # -> work\RJH\report\RJH_quarterly_data_Q3-2569.json

Quarter: 2569Q3 | Q3-2569 | 2026Q3. Stock dir defaults to <work_root>\<T> (js_config.json); run lake_adapter.py first.

Numbers come from snapshot.build_pack (its data layer only; snapshot render is not used) and from the lake notes
(fs_notes.py first, notes_q.py when fs_notes cannot read the layout). Nothing here is estimated.
  §1 sources      quarter_sources.detect  (STOP = FS or MD&A missing -> exit 2, no data pack)
  §2 thesis       kill criteria and expectations parsed from <lake>\references\thesis.md (the AI judges, owner approves)
  §3 headline     single quarter vs same quarter last year (YoY) and vs the quarter before (QoQ), YTD vs YTD
  §4 mix          revenue mix per quarter with its source and tier, margin ladder, QoQ seasonality
  §5 balance      operating leverage, D&A, CFO vs profit, capex, receivables aging, accrued SSO, capital commitments
  §6 oppday       slide charts that carry this quarter, transcript passages with line numbers (Tier 2)
  §8 external     broker / guru / ThaiVI / company-visit items dated after the quarter end (external_sources.scan);
                  the narrative must compare every one (render_quarterly.check, memory.md L12)
  integrity       every quirk found on the way (YTD reconciliation, derived quarters, tax benefit, recon failures ...)
"""
import argparse, json, os, re, statistics, sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import quarter_sources as QS  # noqa: E402
import external_sources as XS  # noqa: E402
import oppday_topics as OT  # noqa: E402

JS = json.loads((HERE.parent / "js_config.json").read_text(encoding="utf-8"))
WORK = Path(JS["work_root"])

# id, label, kind (amt = THB mn, pct = ratio), fact key for the source column (None = computed here)
HEAD = [
    ("rev", "รายได้ค่ารักษาพยาบาล", "amt", "rev_hosp"),
    ("cogs", "ต้นทุนค่ารักษาพยาบาล", "amt", "cogs"),
    ("gp", "กำไรขั้นต้น", "amt", None),
    ("gpm", "อัตรากำไรขั้นต้น (GPM)", "pct", None),
    ("selling", "ค่าใช้จ่ายในการขาย", "amt", "selling"),
    ("admin", "ค่าใช้จ่ายในการบริหาร (รวม ECL)", "amt", "admin"),
    ("ecl", "ECL (งบกระแสเงินสด)", "amt", "cf_ecl"),
    ("admin_x", "ค่าใช้จ่ายบริหาร ก่อน ECL/รายการพิเศษ", "amt", None),
    ("sga", "SG&A รวม", "amt", None),
    ("sga_pct", "SG&A / รายได้", "pct", None),
    ("fin_cost", "ต้นทุนทางการเงิน", "amt", "fin_cost"),
    ("core_pbt", "Core PBT (GP − SG&A − ต้นทุนการเงิน)", "amt", None),
    ("core_pbt_x", "Core PBT ก่อน ECL/รายการพิเศษ", "amt", None),
    ("pbt", "กำไรก่อนภาษี (ตามงบ)", "amt", "pbt"),
    ("tax", "ภาษีเงินได้ (+ = ค่าใช้จ่าย, − = รายได้ภาษี)", "amt", "tax"),
    ("etr", "อัตราภาษีที่แท้จริง (ETR)", "pct", None),
    ("np_owners", "กำไรสุทธิส่วนบริษัทใหญ่", "amt", "np_owners"),
    ("one_off", "รายการพิเศษ (หลังภาษี)", "abs", None),
    ("core_np", "กำไรปกติ (Core NP)", "amt", None),
]
# flows reconciled quarter-by-quarter against the YTD column of the filing
RECON_KEYS = ["rev_hosp", "cogs", "selling", "admin", "fin_cost", "pbt", "tax", "np_owners", "cfo", "cf_da", "cf_ecl", "capex_ppe"]
# expense lines whose sign differs between filings (shown negative in one, positive in another): reconcile on |v|
ABS_KEYS = {"cogs", "selling", "admin", "fin_cost", "capex_ppe", "cf_da"}
TOL = 0.05


def flag(out, code, level, text, src=None):
    out.append({"code": code, "level": level, "text": text, "src": src})


def r6(v):
    return round(v, 6) if isinstance(v, float) else v


# ------------------------------------------------------------------ helpers on quarter keys (CE: 2026Q3)
def qadd(q, n):
    y, k = int(q[:4]), int(q[-1])
    t = y * 4 + (k - 1) + n
    return "%dQ%d" % (t // 4, t % 4 + 1)


def be_label(q):
    return "Q%s/%d" % (q[-1], int(q[:4]) + 543)


def ytd_key(q):
    y, n = int(q[:4]), int(q[-1])
    return "FY%d" % y if n == 4 else "%dM%d" % (3 * n, y)


def pct(a, b):
    """% change; None when the base is 0 or the sign flips (a % of a negative base reads wrong - show the change instead)."""
    if a is None or b is None or b == 0 or (a < 0) != (b < 0):
        return None
    return (a - b) / abs(b)


# ------------------------------------------------------------------ sections
def headline(lines, facts, q, qp, qy, yt, ytp):
    rows = []
    for k, lab, kind, fkey in HEAD:
        def val(per):
            L = lines.get(per) or {}
            if k == "fin_cost":
                co, cp = L.get("core_op"), L.get("core_pbt")
                return co - cp if co is not None and cp is not None else None
            return L.get(k)
        cur, pq, py, y0, y1 = val(q), val(qp), val(qy), val(yt), val(ytp)
        row = {"id": k, "label": lab, "kind": kind, "cur": r6(cur), "pq": r6(pq), "py": r6(py), "ytd": r6(y0), "ytd_py": r6(y1)}
        if kind == "abs":
            row["yoy_abs"] = r6(cur - py) if None not in (cur, py) else None
            row["qoq_abs"] = r6(cur - pq) if None not in (cur, pq) else None
            row["ytd_abs"] = r6(y0 - y1) if None not in (y0, y1) else None
        elif kind == "pct":
            row["yoy_pt"] = r6(cur - py) if None not in (cur, py) else None
            row["qoq_pt"] = r6(cur - pq) if None not in (cur, pq) else None
            row["ytd_pt"] = r6(y0 - y1) if None not in (y0, y1) else None
        else:
            row["yoy"], row["qoq"], row["ytd_yoy"] = r6(pct(cur, py)), r6(pct(cur, pq)), r6(pct(y0, y1))
            row["yoy_abs"] = r6(cur - py) if None not in (cur, py) else None
            row["qoq_abs"] = r6(cur - pq) if None not in (cur, pq) else None
            for k2, a2, b2 in (("yoy", cur, py), ("qoq", cur, pq), ("ytd_yoy", y0, y1)):
                if row[k2] is None and None not in (a2, b2) and b2 != 0:
                    row.setdefault("sign_flip", []).append(k2)
        if fkey:
            row["src"] = {per: (facts.get("C|%s|%s" % (fkey, per)) or {}).get("src") for per in (q, qp, qy, yt, ytp)}
        else:
            row["src"] = "คำนวณจากบรรทัดในงบ (snapshot.period_lines)"
        rows.append(row)
    return rows


def ytd_recon(facts, q, integ):
    """Q1..Qn (single quarters) must add up to the YTD column; a quarter equal to its YTD = YTD bleed-in."""
    y, n = int(q[:4]), int(q[-1])
    yt = ytd_key(q)
    out = []
    for key in RECON_KEYS:
        qs = ["%dQ%d" % (y, k) for k in range(1, n + 1)]
        vals = [facts.get("C|%s|%s" % (key, x)) for x in qs]
        ytd = facts.get("C|%s|%s" % (key, yt))
        derived = [x for x, v in zip(qs, vals) if v and str(v.get("src", "")).startswith("derived")]
        if ytd is None or any(v is None for v in vals):
            miss = [x for x, v in zip(qs, vals) if v is None] + ([yt] if ytd is None else [])
            out.append({"key": key, "status": "n/a", "why": "missing %s" % ", ".join(miss)})
            if any(v is not None for v in vals) or ytd is not None:
                flag(integ, "RECON_NA", "info", "%s: กระทบยอดรายไตรมาสกับ %s ไม่ได้ — ไม่มีค่าในไฟล์งบ: %s" % (key, yt, ", ".join(miss)))
            continue
        signs = {x: (v["v"] > 0) - (v["v"] < 0) for x, v in zip(qs + [yt], vals + [ytd]) if v["v"]}
        mixed = key in ABS_KEYS and len(set(signs.values())) > 1
        f = abs if key in ABS_KEYS else (lambda x: x)
        s = sum(f(v["v"]) for v in vals)
        diff = s - f(ytd["v"])
        cur = vals[-1]
        bleed = n > 1 and abs(cur["v"] - ytd["v"]) < 0.01 and abs(ytd["v"]) > 0.01
        if mixed:
            flag(integ, "SIGN_MIXED", "warn", "%s: เครื่องหมายต่างกันระหว่างไฟล์ (%s) — กระทบยอดด้วยค่าสัมบูรณ์; ตารางใช้ค่าที่ snapshot ปรับเป็นค่าใช้จ่ายบวกแล้ว"
                 % (key, ", ".join("%s %s" % (x, "+" if sg > 0 else "−") for x, sg in signs.items())))
        st = "BLEED" if bleed else ("OK" if abs(diff) <= TOL else "DIFF")
        out.append({"key": key, "status": st, "abs": key in ABS_KEYS, "sum_q": r6(s), "ytd": r6(f(ytd["v"])), "diff": r6(diff),
                    "derived": derived, "only_derived": len(derived) == n - 1 and q in derived,
                    "src_q": cur.get("src"), "src_ytd": ytd.get("src")})
        if st == "BLEED":
            flag(integ, "YTD_BLEED", "stop", "%s %s เท่ากับยอดสะสม %s (%.2f) — ค่ารายไตรมาสอาจเป็นยอดสะสม" % (key, be_label(q), yt, ytd["v"]), cur.get("src"))
        elif st == "DIFF":
            flag(integ, "YTD_RECON", "warn", "%s: Q1..Q%d รวม %.2f ≠ %s %.2f (ต่าง %.2f)" % (key, n, s, yt, ytd["v"], diff), ytd.get("src"))
        if q in derived:
            flag(integ, "DERIVED_QUARTER", "info", "%s %s คำนวณจากยอดสะสม (%s) ไม่ได้อ่านจากคอลัมน์ 3 เดือนโดยตรง" % (key, be_label(q), cur.get("src")), cur.get("src"))
    return out


def seasonality(lines, q, years=5):
    """Usual QoQ move into this quarter-of-year: revenue %, GPM pt, core NP %, median of earlier years."""
    y, n = int(q[:4]), int(q[-1])
    hist = []
    for yy in range(y - years, y):
        a, b = "%dQ%d" % (yy, n), qadd("%dQ%d" % (yy, n), -1)
        La, Lb = lines.get(a), lines.get(b)
        if not La or not Lb:
            continue
        hist.append({"q": a, "rev": r6(pct(La.get("rev"), Lb.get("rev"))),
                     "gpm_pt": r6(La["gpm"] - Lb["gpm"]) if La.get("gpm") is not None and Lb.get("gpm") is not None else None,
                     "core_np": r6(pct(La.get("core_np"), Lb.get("core_np")))})
    def med(k):
        v = [h[k] for h in hist if h[k] is not None]
        return r6(statistics.median(v)) if v else None
    L, P = lines.get(q) or {}, lines.get(qadd(q, -1)) or {}
    now = {"rev": r6(pct(L.get("rev"), P.get("rev"))),
           "gpm_pt": r6(L["gpm"] - P["gpm"]) if L.get("gpm") is not None and P.get("gpm") is not None else None,
           "core_np": r6(pct(L.get("core_np"), P.get("core_np")))}
    m = {k: med(k) for k in ("rev", "gpm_pt", "core_np")}
    def p_(v, pt=False):
        return "n/a" if v is None else ("%+.1f pt" % (v * 100) if pt else "%+.1f%%" % (v * 100))
    note = None
    if hist:
        note = ("ฤดูกาล: QoQ ปกติของ Q%d (ค่ามัธยฐาน %d ปี: %s) — รายได้ %s, GPM %s, กำไรปกติ %s; ไตรมาสนี้ รายได้ %s, GPM %s, กำไรปกติ %s"
                % (n, len(hist), ", ".join(be_label(h["q"]) for h in hist), p_(m["rev"]), p_(m["gpm_pt"], True), p_(m["core_np"]),
                   p_(now["rev"]), p_(now["gpm_pt"], True), p_(now["core_np"])))
    if note and len(hist) < 3:
        note += " — ฐานเปรียบเทียบน้อย (%d ปี) อ่านอย่างระวัง" % len(hist)
    return {"history": hist, "median": m, "now": now, "n": len(hist), "note": note}


def mix_section(p, asm, lines, q, qp, qy, integ, mda=None):
    aq = ((asm.get("revenue_mix") or {}).get("quarterly")) or {}
    mda_q = (((mda or {}).get("revenue_mix") or {}).get("quarterly")) or {}
    recon = p.get("mix_recon") or {}

    def source(per):
        if per in aq:
            s = aq[per].get("src")
            mq = mda_q.get(per) or {}
            same = mq and all(abs((mq.get(k) or 0) - (v or 0)) < 0.01 for k, v in aq[per].items() if isinstance(v, (int, float)))
            if s:
                tier = "T2" if re.search(r"oppday", s, re.I) else "T1"
            elif same and (recon.get(per) or {}).get("type") == "PASS":
                s, tier = "MD&A (extract_mda กระทบยอดผ่าน) = ค่าใน assumptions", "T1"
            else:
                s, tier = "ไม่มี src รายไตรมาส (ดู revenue_mix.source ใน assumptions)", "?"
            return {"from": "assumptions (เจ้าของอนุมัติ)", "tier": tier, "src": s, "mda_recon": (recon.get(per) or {}).get("type")}
        return {"from": "extract_mda", "tier": "T1", "src": "MD&A", "mda_recon": (recon.get(per) or {}).get("type")}
    rows = []
    for r in p.get("mix_rows") or []:
        v = r["vals"]
        cur, pq, py = v.get(q), v.get(qp), v.get(qy)
        rows.append({"id": r["id"], "label": r["label"], "cur": cur, "pq": pq, "py": py, "yoy": r6(pct(cur, py)), "qoq": r6(pct(cur, pq)),
                     "share": r6(cur / lines[q]["rev"]) if cur is not None and r["id"] != "elim" and (lines.get(q) or {}).get("rev") else None})
    sums = {}
    for per in (q, qp, qy):
        parts = [(r["id"], (next(x for x in p["mix_rows"] if x["id"] == r["id"])["vals"]).get(per)) for r in rows]
        if not parts or any(v is None for _, v in parts):
            sums[per] = None
            continue
        tot = sum(-v if i == "elim" else v for i, v in parts)
        rev = (lines.get(per) or {}).get("rev")
        sums[per] = {"mix_total": r6(tot), "statement_rev": r6(rev), "diff": r6(tot - rev) if rev is not None else None}
        if rev is not None and abs(tot - rev) > 1.0:
            flag(integ, "MIX_RECON", "warn", "โครงสร้างรายได้ %s รวม %.2f ≠ รายได้ในงบ %.2f (ต่าง %.2f)" % (be_label(per), tot, rev, tot - rev))
    srcs = {per: source(per) for per in (q, qp, qy)}
    for per, s in srcs.items():
        if s["mda_recon"] == "FAIL":
            flag(integ, "MDA_MIX_EXTRACT_FAIL", "warn" if s["from"].startswith("assumptions") else "stop",
                 "extract_mda อ่านโครงสร้างรายได้ %s ไม่ครบ/กระทบยอดไม่ผ่าน — ใช้ %s (%s)" % (
                     be_label(per), s["from"], s["tier"]) if s["from"].startswith("assumptions") else
                 "extract_mda %s กระทบยอดไม่ผ่าน และไม่มีตัวเลขที่เจ้าของอนุมัติแทน" % be_label(per))
        if s["tier"] == "?":
            flag(integ, "MIX_SRC_UNKNOWN", "info", "โครงสร้างรายได้ %s ใน assumptions ไม่มี src รายไตรมาส — ระบุ tier ไม่ได้" % be_label(per))
        if s["tier"] == "T2":
            flag(integ, "MIX_TIER2", "info", "โครงสร้างรายได้ %s มาจากสไลด์ Oppday (Tier 2): %s" % (be_label(per), s["src"][:160]))
    ladder = []
    for per in (q, qp, qy):
        L = lines.get(per) or {}
        rev = L.get("rev")
        def m(x):
            return r6(L[x] / rev) if L.get(x) is not None and rev else None
        ladder.append({"period": per, "gpm": r6(L.get("gpm")), "core_op_m": m("core_op"), "core_pbt_m": m("core_pbt"),
                       "core_np_m": m("core_np"), "sga_pct": r6(L.get("sga_pct"))})
    return {"rows": rows, "sources": srcs, "totals": sums, "ladder": ladder}


def balance_section(p, lines, facts, q, qp, qy, notes_fs, notes_lake, integ):
    yt = ytd_key(q)
    L, Y = lines.get(q) or {}, lines.get(yt) or {}
    da = [{"q": x, "da": r6((lines.get(x) or {}).get("da")), "src": (facts.get("C|cf_da|%s" % x) or {}).get("src")}
          for x in [qadd(q, -k) for k in range(4, -1, -1)]]
    def ratio(a, b):
        return r6(a / b) if a is not None and b else None
    cash = {"q": {"cfo": r6(L.get("cfo")), "np": r6(L.get("np")), "cfo_np": ratio(L.get("cfo"), L.get("np")),
                  "capex": r6(L.get("capex")), "fcf": r6(L.get("fcf"))},
            "ytd": {"cfo": r6(Y.get("cfo")), "np": r6(Y.get("np")), "cfo_np": ratio(Y.get("cfo"), Y.get("np")),
                    "capex": r6(Y.get("capex")), "fcf": r6(Y.get("fcf"))},
            "src": {k: (facts.get("C|%s|%s" % (k, yt)) or {}).get("src") for k in ("cfo", "capex_ppe", "np")}}
    dso = {per: r6((lines.get(per) or {}).get("dso")) for per in (q, qp, qy)}
    recv = {per: r6((lines.get(per) or {}).get("recv")) for per in (q, qp, qy)}

    # receivables aging / accrued SSO: fs_notes (snapshot's reader) first, the lake reader when it cannot
    ar = None
    rc = (notes_fs or {}).get("receivables")
    ea = p.get("ecl_attrib") or {}
    if rc:
        ar = {"method": "fs_notes", "file": notes_fs.get("file"), "over3": {"cur": r6((ea.get("over3") or (None, None))[0]),
              "prior": r6((ea.get("over3") or (None, None))[1])}, "aging": ea.get("aging"), "ecl_rows": ea.get("rows"),
              "sso_accrued": rc.get("sso_accrued"), "high_cost": None}
    lr = (notes_lake or {}).get("receivables")
    la = (notes_lake or {}).get("accrued")
    if not ar and (lr or la):
        ar = {"method": "notes_q (lake)", "file": notes_lake.get("file"), "over3": lr and lr["over3"], "aging": lr and lr["buckets"],
              "allowance": lr and lr["allowance"], "net": lr and lr["net"], "aging_check": lr and lr["check"],
              "sso_accrued": la and la["sso_total"], "high_cost": la and la["high_cost"], "accrued_net": la and la["net"]}
        flag(integ, "NOTES_FALLBACK", "info", "fs_notes อ่านหมายเหตุลูกหนี้ไม่ได้ (รูปแบบหัวข้อ/หน่วย) — ใช้ notes_q อ่านจากไฟล์ lake", notes_lake.get("file"))
        if lr and not lr["check"]["ok"]:
            flag(integ, "AGING_SUM", "warn", "อายุลูกหนี้รวม %.2f ≠ ยอดรวมในตาราง %.2f" % (lr["check"]["buckets_sum"], lr["check"]["gross"]), lr["src"])
    elif ar and la:
        ar["high_cost"], ar["accrued_net"] = la["high_cost"], la["net"]
    if not ar:
        flag(integ, "AR_NOTE_MISSING", "warn", "อ่านอายุลูกหนี้/รายได้ค้างรับจากหมายเหตุงบไม่ได้ทั้ง fs_notes และ notes_q")

    # capital commitments: lake reader first (cites the lake file), fs_notes as a cross-check
    c_lake = (notes_lake or {}).get("commitments")
    c_fs = (notes_fs or {}).get("commitments")
    com = None
    if c_lake:
        com = dict(c_lake, reader="notes_q (lake)")
    elif c_fs:
        com = dict(c_fs, reader="fs_notes", method="table")
    if c_lake and c_fs and abs(c_lake["cons"] - c_fs["cons"]) > TOL:
        flag(integ, "COMMIT_XCHECK", "warn", "ภาระผูกพันลงทุน: lake %.2f vs fs_notes %.2f" % (c_lake["cons"], c_fs["cons"]), c_lake["src"])
    if not com:
        flag(integ, "COMMIT_MISSING", "warn", "ไม่พบภาระผูกพันรายจ่ายฝ่ายทุนในหมายเหตุงบ (ตาราง หรือ ประโยค)")
    elif com.get("cons_prior") is None:
        flag(integ, "COMMIT_PRIOR", "info", "ภาระผูกพันลงทุน: อ่านยอดสิ้นปีก่อนไม่ได้ครบทุกรายการ", com.get("src"))
    return {"oplev": p.get("oplev"), "da": da, "cash": cash, "dso": dso, "receivables_bs": recv, "ar": ar, "commitments": com}


def ops_section(sdir, ticker, src, qt, p, integ):
    q, qp, qy = qt["key"], qadd(qt["key"], -1), qadd(qt["key"], -4)
    out = {"slides": None, "transcript": None, "named": p.get("ops")}
    S = src["sources"]
    if S["slides"]["found"]:
        f = Path(sdir) / "report" / ("%s_ops_metrics.json" % ticker)
        charts = []
        if f.is_file():
            o = json.loads(f.read_text(encoding="utf-8"))
            tag = "oppday_%d_Q%d_" % (qt["ce"], qt["q"])
            for c in o.get("charts") or []:
                if tag not in (c.get("src") or "") or q not in (c.get("periods") or []):
                    continue
                def three(d):
                    d = d or {}
                    g = lambda k: (d.get(k) or {}).get("v") if isinstance(d.get(k), dict) else d.get(k)
                    return {"cur": g(q), "pq": g(qp), "py": g(qy)}
                charts.append({"page_title": c.get("page_title"), "titles": c.get("titles"), "src": c.get("src"),
                               "bars": three(c.get("bars")), "rate_pct": three(c.get("rate_pct")) if c.get("rate_pct") else None,
                               "metric": c.get("metric")})
        d0 = S["slides"]["docs"][0]
        out["slides"] = {"file": "%s/%s" % (d0["folder"], QS.main_file(d0).name), "charts": charts}
        if not charts:
            flag(integ, "OPS_NOT_READ", "warn", "มีสไลด์ Oppday %s แต่ตัวอ่านกราฟ (oppday_ops) ไม่ได้ค่าของไตรมาสนี้ — ดู memory.md L9" % qt["period"])
        else:
            flag(integ, "OPS_UNVERIFIED", "info", "กราฟสไลด์ %d รูปอ่านตามพิกัด: ชื่อ series ต้องยืนยันด้วยการกระทบยอดก่อนใช้ (memory.md L2/L6) — Tier 2" % len(charts))
    if S["transcript"]["found"]:
        import quarter_docs as QD
        d = S["transcript"]["docs"][0]
        tp = Path(src["lake"]) / d["folder"] / QD_name(d)
        lines = tp.read_text(encoding="utf-8", errors="ignore").split("\n")
        out["transcript"] = {"file": "%s/%s" % (d["folder"], tp.name), "lines": len(lines),
                             "passages": QD.qa_passages(lines, max_chars=8000),
                             "note": "ถอดเสียงอัตโนมัติ (ASR) — ใช้ยืนยัน/เติมบริบทเท่านั้น ห้ามเป็นแหล่งตัวเลขเดียว (memory.md L5); Tier 2 ผู้บริหารกล่าว"}
    out["unavailable"] = src.get("unavailable")
    return out


def QD_name(d):
    return next((f.name for f in d["files"] if f.suffix.lower() == ".md"), d["files"][0].name)


def thesis_section(ticker, lake_tdir, integ):
    f = Path(lake_tdir) / "references" / "thesis.md"
    if not f.is_file():
        flag(integ, "THESIS_MISSING", "warn", "ไม่มี references/thesis.md — §2 ตรวจ kill criteria ไม่ได้")
        return None
    lines = f.read_text(encoding="utf-8").split("\n")
    sec, kills, expects = None, [], []
    for i, ln in enumerate(lines, 1):
        if ln.startswith("## "):
            sec = ln
            continue
        if not ln.startswith("|") or re.match(r"^\|\s*-", ln):
            continue
        c = [x.strip() for x in ln.strip().strip("|").split("|")]
        if sec and sec.startswith("## 3") and re.match(r"^K\d+$", c[0]):
            kills.append({"id": c[0], "what": c[1], "criterion": c[2], "now": c[3] if len(c) > 3 else "",
                          "status": c[4] if len(c) > 4 else "", "src": "references/thesis.md:L%d" % i})
        elif sec and sec.startswith("## 4") and re.match(r"^Q[1-4]/\d{4}", c[0]):
            expects.append({"quarter": c[0], "expectation": c[1], "result": c[2] if len(c) > 2 else "",
                            "held": c[3] if len(c) > 3 else "", "src": "references/thesis.md:L%d" % i})
    head = next((l for l in lines if l.startswith("Last updated")), None)
    return {"file": "references/thesis.md", "last_updated": head, "kill_criteria": kills, "expectations": expects}


# ------------------------------------------------------------------ build
def build(ticker, quarter, sdir=None):
    qt = QS.parse_quarter(quarter)
    src = QS.detect(ticker, qt)
    sdir = Path(sdir) if sdir else WORK / ticker
    pack = {"ticker": ticker, "quarter": qt, "generated": datetime.now().isoformat(timespec="seconds"),
            "mode": "quarterly", "stock_dir": str(sdir), "banner": QS.to_json(src), "banner_md": QS.banner_md(src)}
    if src["status"] == "STOP":
        pack["status"] = "STOP"
        return pack
    import snapshot as S
    import fs_notes as FN
    import notes_q as NQ
    integ = []
    p = S.build_pack(str(sdir), ticker, quarter=qt["key"], quiet=True)
    fin = json.loads((sdir / "report" / ("%s_financials.json" % ticker)).read_text(encoding="utf-8"))
    facts = fin.get("facts") or {}
    asm_p = sdir / "report" / ("%s_assumptions.json" % ticker)
    asm = json.loads(asm_p.read_text(encoding="utf-8")) if asm_p.is_file() else {}
    lines = dict(p["lines"])
    q = qt["key"]
    # earlier quarters for the seasonality footnote: same functions and inputs as the pack, self-checked against it
    fx = S.F(fin, asm)
    oo_pre, _, oo_sga = S.one_off_pretax(asm)
    ecl_line = asm.get("ecl_line", "admin")
    for x in fin.get("quarters") or []:
        if x <= q and x not in lines:
            lines[x] = S.period_lines(fx, x, oo_pre=oo_pre, ecl_line=ecl_line, oo_sga=oo_sga)
    for x, L in p["lines"].items():
        if re.fullmatch(r"\d{4}Q[1-4]", x):
            chk = S.period_lines(fx, x, oo_pre=oo_pre, ecl_line=ecl_line, oo_sga=oo_sga)
            if (chk.get("rev"), chk.get("core_np")) != (L.get("rev"), L.get("core_np")):
                flag(integ, "HISTORY_MISMATCH", "stop", "คำนวณ %s ซ้ำได้ไม่ตรงกับ snapshot (rev/core_np)" % x)
    qp, qy, yt = qadd(q, -1), qadd(q, -4), ytd_key(q)
    ytp = ytd_key(qy)
    if p["q_pq"] != qp or p["q_py"] != qy:
        flag(integ, "PERIOD_KEYS", "stop", "snapshot q_pq/q_py (%s/%s) ไม่ตรงกับ %s/%s" % (p["q_pq"], p["q_py"], qp, qy))

    # §1 quirks of the sources
    for fl in src["flags"]:
        flag(integ, "OPPDAY", "warn", fl)
    for k, s in src["sources"].items():
        for d in s["docs"]:
            for f in sorted(d["flags"]):
                flag(integ, "SOURCE_FILE", "info", "%s: %s" % (QS.main_file(d).name, f))

    # §3 headline + isolation checks
    head = headline(lines, facts, q, qp, qy, yt, ytp)
    recon = ytd_recon(facts, q, integ)
    for r in head:
        if r["kind"] == "amt" and r["id"] in ("selling",) and r["cur"] is None and r["pq"] is None and r["py"] is None:
            flag(integ, "LINE_NOT_REPORTED", "info", "%s ไม่แยกแสดงในงบ (ทุกงวด) — SG&A = ค่าใช้จ่ายบริหารอย่างเดียว" % r["label"])
        elif r["cur"] is None and r["id"] not in ("selling",):
            flag(integ, "LINE_MISSING", "warn", "%s %s ว่าง" % (r["label"], be_label(q)))
    for per in (q, qp, qy):
        t = (lines.get(per) or {}).get("tax")
        if t is not None and t < 0:
            flag(integ, "TAX_BENEFIT", "info", "%s มีรายได้ภาษี %.2f (ETR ติดลบ) — ตรวจเหตุ (เช่น หักบริจาค/ภาษีรอตัดบัญชี)" % (be_label(per), -t),
                 (facts.get("C|tax|%s" % per) or {}).get("src"))
        fc = (facts.get("C|fin_cost|%s" % per) or {}).get("v")
        L = lines.get(per) or {}
        if fc is None and L.get("core_op") is not None and L.get("core_pbt") is not None and abs(L["core_op"] - L["core_pbt"]) < 1e-9:
            flag(integ, "FIN_COST_ZERO", "warn", "%s ไม่พบต้นทุนทางการเงินในงบ — Core PBT ใช้ 0 (ไม่ได้ประมาณ)" % be_label(per))
    for oo in p.get("one_offs") or []:
        if oo.get("period") in (q, qp, qy):
            flag(integ, "ONE_OFF", "info", "%s รายการพิเศษ %+.2f (หลังภาษี): %s" % (be_label(oo["period"]), oo.get("amount_after_tax") or 0, oo.get("label")))
    win = {q, qp, qy, yt, ytp}
    sign_only = {}
    for f in fin.get("flags") or []:
        if not any(w in f for w in win):
            continue
        m = re.match(r"RESTATED\? (\w)\|(\w+)\|(\w+): original (-?[\d.]+) .* vs comparative (-?[\d.]+)", f)
        if m and abs(abs(float(m.group(4))) - abs(float(m.group(5)))) < 0.01:
            sign_only.setdefault(m.group(2), set()).add("%s %s" % (m.group(1), m.group(3)))
            continue
        flag(integ, "EXTRACTOR", "warn", f)
    for k, per in sign_only.items():
        flag(integ, "EXTRACTOR_SIGN_ONLY", "info", "%s: extractor เตือน RESTATED? แต่ต่างกันแค่เครื่องหมาย (%s) — ไม่ใช่การปรับงบย้อนหลัง" % (k, ", ".join(sorted(per))))
    for c in p.get("checks") or []:
        if not c.get("ok"):
            flag(integ, "SNAPSHOT_CHECK", "warn", "%s (%s)" % (c["label"], c.get("detail")))

    # §4
    mda_p = sdir / "report" / ("%s_mda.json" % ticker)
    mda = json.loads(mda_p.read_text(encoding="utf-8")) if mda_p.is_file() else {}
    mix = mix_section(p, asm, lines, q, qp, qy, integ, mda)
    season = seasonality(lines, q)

    # §5
    notes_fs = FN.read_notes(str(sdir), q)
    notes_fs = notes_fs if notes_fs.get("found") else None
    nd = next((d for d in src["sources"]["fs"]["docs"] if d["sub"] == "notes"), None)
    nt = QS.text_of(nd) if nd else None
    notes_lake = NQ.read(nt, "filings/%s" % nt.name) if nt else None
    bal = balance_section(p, lines, facts, q, qp, qy, notes_fs, notes_lake, integ)

    # §6 + §2
    ops = ops_section(sdir, ticker, src, qt, p, integ)
    thesis = thesis_section(ticker, src["lake"], integ)

    # §8 everything outside Tier 1 after the quarter end - found by the script, not chosen by the AI
    ext = XS.scan(src["lake"], qt["ce"], qt["q"])
    for i in ext["unread"]:
        flag(integ, "EXTERNAL_UNREAD", "warn", "%s ไม่มี .txt — อ่านไม่ได้ รอ bot สร้าง .txt แล้วเทียบ (ต้องขึ้น watchlist)" % i)

    pack.update({"status": "FLAG" if src["status"] == "FLAG" else "OK",
                 "periods": {"q": q, "pq": qp, "py": qy, "ytd": yt, "ytd_py": ytp},
                 "headline": head, "ytd_recon": recon, "seasonality": season, "mix": mix, "balance": bal,
                 "ops": ops, "thesis": thesis, "external": ext, "one_offs": [o for o in p.get("one_offs") or [] if o.get("period") in (q, qp, qy)],
                 "integrity": integ})
    pack["oppday_topics"] = OT.pack(pack["stock_dir"], ticker, q)      # §6 by Oppday topic, 8 quarters
    for m in pack["oppday_topics"]["missing"]:
        flag(integ, "TOPICS_MISSING", "warn", "§6 ตามหัวข้อ Oppday: ไม่มี %s" % m)
    for c in pack["oppday_topics"].get("checks") or []:
        flag(integ, "TOPICS_REVIEW", "info", "oppday_topics %s: %s (a=%s b=%s)" % (c["result"], c["check"], c["a"], c["b"]))
    if any(f["level"] == "stop" for f in integ):
        pack["status"] = "STOP"
    return pack


# ------------------------------------------------------------------ digest
def f2(v, d=2):
    return "—" if v is None else ("{:,.%df}" % d).format(v)


def fp(v, pt=False):
    return "—" if v is None else ("%+.1fpt" % (v * 100) if pt else "%+.1f%%" % (v * 100))


def digest(pk):
    w = []
    qt = pk["quarter"]
    w.append("%s %s  status %s" % (pk["ticker"], qt["period"], pk["status"]))
    b = pk["banner"]["sources"]
    w.append("SOURCES " + " | ".join("%s %s" % (b[k]["label"], "Found" if b[k]["found"] else "MISSING") for k in ("fs", "mda", "slides", "transcript")))
    if pk["status"] == "STOP" and "headline" not in pk:
        return "\n".join(w)
    P = pk["periods"]
    w.append("\nHEADLINE (THB mn)              %9s %9s %9s %8s %8s | %9s %8s" % (be_label(P["py"]), be_label(P["pq"]), be_label(P["q"]), "YoY", "QoQ", P["ytd"], "YTD YoY"))
    for r in pk["headline"]:
        pt = r["kind"] == "pct"
        if r["kind"] == "abs":
            w.append("  %-28s %9s %9s %9s %8s %8s | %9s %8s" % (r["id"], f2(r["py"]), f2(r["pq"]), f2(r["cur"]), "Δ" + f2(r["yoy_abs"]), "Δ" + f2(r["qoq_abs"]), f2(r["ytd"]), "Δ" + f2(r["ytd_abs"])))
        elif pt:
            w.append("  %-28s %9s %9s %9s %8s %8s | %9s %8s" % (r["id"], fp(r["py"])[1:], fp(r["pq"])[1:], fp(r["cur"])[1:], fp(r["yoy_pt"], 1), fp(r["qoq_pt"], 1), fp(r["ytd"])[1:], fp(r["ytd_pt"], 1)))
        else:
            ch = lambda k, ka: fp(r[k]) if r.get(k) is not None else ("Δ" + f2(r.get(ka)) if r.get(ka) is not None else "—")
            w.append("  %-28s %9s %9s %9s %8s %8s | %9s %8s" % (r["id"], f2(r["py"]), f2(r["pq"]), f2(r["cur"]), ch("yoy", "yoy_abs"), ch("qoq", "qoq_abs"), f2(r["ytd"]), fp(r["ytd_yoy"])))
    w.append("YTD RECON " + ", ".join("%s:%s" % (x["key"], x["status"]) for x in pk["ytd_recon"]))
    if pk["seasonality"]["note"]:
        w.append(pk["seasonality"]["note"])
    m = pk["mix"]
    w.append("\nMIX                 %9s %9s %9s %8s %8s %7s" % (be_label(P["py"]), be_label(P["pq"]), be_label(P["q"]), "YoY", "QoQ", "share"))
    for r in m["rows"]:
        w.append("  %-17s %9s %9s %9s %8s %8s %7s" % (r["id"], f2(r["py"]), f2(r["pq"]), f2(r["cur"]), fp(r["yoy"]), fp(r["qoq"]), fp(r["share"])[1:] if r["share"] is not None else "—"))
    for per, s in m["sources"].items():
        w.append("  src %s: %s %s (MD&A recon %s)" % (be_label(per), s["from"], s["tier"], s["mda_recon"]))
    bl = pk["balance"]
    c = bl["cash"]
    w.append("\nCASH  Q: CFO %s / NP %s = %s | capex %s   YTD: CFO %s / NP %s = %s | capex %s" % (
        f2(c["q"]["cfo"]), f2(c["q"]["np"]), f2(c["q"]["cfo_np"]), f2(c["q"]["capex"]), f2(c["ytd"]["cfo"]), f2(c["ytd"]["np"]), f2(c["ytd"]["cfo_np"]), f2(c["ytd"]["capex"])))
    w.append("D&A   " + "  ".join("%s %s" % (be_label(x["q"]), f2(x["da"])) for x in bl["da"]))
    ol = bl["oplev"] or {}
    for k in ("yoy", "qoq"):
        if ol.get(k):
            w.append("OPLEV %s incremental GPM %s (%s)" % (k, fp(ol[k].get("igpm"))[1:], ol[k].get("class")))
    ar = bl["ar"]
    if ar:
        w.append("AR    [%s] overdue>3m %s (prior %s) | SSO accrued %s | high-cost/AdjRW>2 %s" % (
            ar["method"], f2((ar.get("over3") or {}).get("cur")), f2((ar.get("over3") or {}).get("prior")),
            f2((ar.get("sso_accrued") or {}).get("cur")), f2((ar.get("high_cost") or {}).get("cur"))))
    cm = bl["commitments"]
    if cm:
        w.append("CAPEX COMMITMENTS [%s/%s] %s (prior %s) src %s" % (cm["reader"], cm.get("method"), f2(cm["cons"]), f2(cm.get("cons_prior")), cm["src"]))
        for it in cm.get("items") or []:
            w.append("   - %s: %s (prior %s)" % (it["label"][:70], f2(it["cons"]), f2(it.get("cons_prior"))))
    o = pk["ops"]
    w.append("\nOPPDAY slides: %s | transcript: %s" % (
        ("%d chart(s) %s" % (len(o["slides"]["charts"]), o["slides"]["file"])) if o["slides"] else "MISSING",
        ("%s (%d lines, %d chars of passages)" % (o["transcript"]["file"], o["transcript"]["lines"], len(o["transcript"]["passages"]))) if o["transcript"] else "MISSING"))
    ot = pk.get("oppday_topics") or {}
    w.append("OPPDAY TOPICS %s..%s: by_hospital %s | by_operation %s | ops %s | nature %s | centre bands %s | not PASS %d of %d checks" % (
        ot.get("quarters", ["?"])[0], ot.get("quarters", ["?"])[-1], "Y" if ot.get("by_hospital") else "-",
        "Y" if ot.get("by_operation") else "-", "Y" if ot.get("ops") else "-", "Y" if ot.get("nature") else "-",
        ",".join((ot.get("centre_bands") or {}).get("quarters") or []) or "-", len(ot.get("checks") or []), ot.get("checks_n") or 0))
    th = pk["thesis"]
    if th:
        w.append("THESIS %d kill criteria, %d expectation rows" % (len(th["kill_criteria"]), len(th["expectations"])))
    ex = pk.get("external") or {"items": []}
    w.append("EXTERNAL %d item(s) after %s: %s" % (len(ex["items"]), ex.get("quarter_end"), ", ".join(
        "%s %d" % (k, sum(1 for x in ex["items"] if x["kind"] == k)) for k in ("broker", "guru", "thaivi", "cv"))))
    w.append("\nINTEGRITY (%d)" % len(pk["integrity"]))
    for f in pk["integrity"]:
        w.append("  [%s] %s: %s" % (f["level"], f["code"], f["text"][:180]))
    return "\n".join(w)


def out_path(pk):
    return Path(pk["stock_dir"]) / "report" / ("%s_quarterly_data_%s.json" % (pk["ticker"], pk["quarter"]["period"]))


def is_factory(ticker, sdir=None):
    """factory model: financials built by extract_fs_lake.py -> quarterly_factory.py (phase 5)"""
    f = (Path(sdir) if sdir else WORK / ticker) / "report" / ("%s_financials.json" % ticker)
    try:
        return json.loads(f.read_text(encoding="utf-8")).get("extractor") == "extract_fs_lake.py"
    except (OSError, ValueError):
        return False


def cmd_data(a):
    T = a.ticker.upper()
    if is_factory(T, a.stock_dir):
        import quarterly_factory as QF
        pk = QF.build(T, a.quarter, a.stock_dir, fetch=True)      # asks the bot for a newer CIPA month first
        print(pk["banner_md"])
        if pk["status"] == "STOP" and "headline" not in pk:
            print("STATUS: STOP (no data pack written)")
            return 2
        op = out_path(pk)
        op.parent.mkdir(parents=True, exist_ok=True)
        op.write_text(json.dumps(pk, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        print(QF.digest(pk))
        print("\n-> %s" % op)
        return 2 if pk["status"] == "STOP" else 0
    pk = build(T, a.quarter, a.stock_dir)
    print(pk["banner_md"])
    if pk["status"] == "STOP" and "headline" not in pk:
        print("STATUS: STOP (no data pack written)")
        return 2
    op = out_path(pk)
    op.parent.mkdir(parents=True, exist_ok=True)
    op.write_text(json.dumps(pk, ensure_ascii=False, indent=1, default=lambda o: sorted(o) if isinstance(o, set) else str(o)), encoding="utf-8")
    print(digest(pk))
    print("\n-> %s" % op)
    return 2 if pk["status"] == "STOP" else 0


PREFLIGHT_SUBSET = (1, 2, 5, 7, 9, 11, 12)  # STALE, MISSING, THESIS, LEDGER, CHARS, FISCAL, FLAGS (price/valuation are Mode 1 checks)


def load_pack(a):
    T = a.ticker.upper()
    qt = QS.parse_quarter(a.quarter)
    sdir = Path(a.stock_dir) if a.stock_dir else WORK / T
    f = sdir / "report" / ("%s_quarterly_data_%s.json" % (T, qt["period"]))
    if not f.is_file():
        sys.exit("no data pack %s — run: quarterly.py data --ticker %s --quarter %s" % (f, T, a.quarter))
    fin = sdir / "report" / ("%s_financials.json" % T)
    if fin.is_file() and fin.stat().st_mtime > f.stat().st_mtime:
        sys.exit("data pack is older than %s — run quarterly.py data again" % fin.name)
    pk = json.loads(f.read_text(encoding="utf-8"))
    if "external" in pk:              # the lake may have gained broker/guru/ThaiVI/CV files after `data` ran
        now = XS.scan(pk["banner"]["lake"], qt["ce"], qt["q"])
        new = sorted({x["id"] for x in now["items"]} - {x["id"] for x in pk["external"]["items"]})
        if new:
            sys.exit("new external source(s) in the lake since the data pack: %s — run quarterly.py data again" % ", ".join(new))
    return pk, sdir


def narrative_path(pk, sdir, explicit=None):
    return Path(explicit) if explicit else sdir / "report" / ("%s_quarterly_narrative_%s.json" % (pk["ticker"], pk["quarter"]["period"]))


def factory_checked(pk, nar):
    """narrative check -> (problems, near passes). Factory: number tolerance from js_config.json
    "number_tolerance" (render_quarterly.tolerance); hospital: exact, unchanged."""
    import render_quarterly as R
    if pk.get("model") != "factory":
        return R.check(pk, nar), []
    import quarterly_factory as QF
    tol, near = R.tolerance(QF.JS), []
    probs = R.check(pk, nar, tol, near, hint=True) + QF.check_extra(pk, nar, tol, near)
    return probs, near


def cmd_check(a):
    import render_quarterly as R
    pk, sdir = load_pack(a)
    np_ = narrative_path(pk, sdir, a.narrative)
    if not np_.is_file():
        print("no narrative %s — render will use labelled automatic placeholders" % np_)
        return 1
    nar = json.loads(np_.read_text(encoding="utf-8"))
    probs, near = factory_checked(pk, nar)
    for x in near:
        print("  ≈ within tolerance: " + x)
    for x in probs:
        print("  - " + x)
    print("RESULT: %s" % ("CLEAN" if not probs else "%d problem(s)" % len(probs)))
    return 0 if not probs else 1


def preflight_subset(T, period):
    import preflight as PF
    keep = PF.CHECKS
    try:
        PF.CHECKS = {k: v for k, v in keep.items() if k in PREFLIGHT_SUBSET}
        return PF.run(T, period, write=False)
    finally:
        PF.CHECKS = keep


def cmd_render(a):
    import render_quarterly as R
    pk, sdir = load_pack(a)
    T, per = pk["ticker"], pk["quarter"]["period"]
    if pk["status"] == "STOP":
        print("\n".join("  [%s] %s: %s" % (f["level"], f["code"], f["text"]) for f in pk.get("integrity") or [] if f["level"] == "stop"))
        sys.exit("STOP: data pack status STOP — ask the owner. Nothing was rendered.")
    ok, text = preflight_subset(T, per)
    (sdir / "report" / ("preflight_quarterly_%s.md" % per)).write_text(text + "\n", encoding="utf-8")
    if not ok:
        print(text)
        sys.exit("STOP: preflight FAIL for %s %s — ask the owner. Nothing was rendered." % (T, per))
    np_ = narrative_path(pk, sdir, a.narrative)
    if np_.is_file() and not a.auto:
        nar = json.loads(np_.read_text(encoding="utf-8"))
        probs, _ = factory_checked(pk, nar)
        if probs:
            print("\n".join("  - " + x for x in probs))
            sys.exit("STOP: narrative check found %d problem(s); fix %s (or --auto for placeholders only)" % (len(probs), np_.name))
    else:
        nar = R.auto_narrative(pk) if pk.get("model") != "factory" else __import__("quarterly_factory").auto_narrative(pk)
    md = R.build_md(pk, nar) if pk.get("model") != "factory" else __import__("quarterly_factory").build_md(pk, nar)
    out = sdir / "report"
    stem = "%s_Quarterly_Report_%s" % (T, per)
    v = int(a.version) if a.version else R.next_version([out, Path(JS["reports_root"]) / T], stem)
    mdp, hp = out / ("%s-v%d.md" % (stem, v)), out / ("%s-v%d.html" % (stem, v))
    if mdp.exists() or hp.exists():
        sys.exit("STOP: %s exists — never overwrite a version" % mdp.name)
    html = R.md_to_html(md, "%s %s" % (T, per))
    ts = None
    if pk.get("model") == "factory":                   # one tearsheet build: its panels go into the report, its page beside it
        QF = __import__("quarterly_factory")
        ts = QF.tearsheet(pk)
        md, html = QF.finish(md, html, pk, parts=ts["parts"], css=ts["css"])
        import tearsheet as TS, report_files as RFILES   # §9 appendix (owner 27 Nov 2569): file list built by script
        tp = TS.next_path(out, T, per)
        md, html = RFILES.fill(md, html, RFILES.rows(T, "quarterly", "%s-v%d" % (stem, v), tp.name, quarter=per,
                                                     cipa_path=(pk.get("cipa_chart") or {}).get("path"), sector=pk.get("sector")))
    mdp.write_text(md, encoding="utf-8")
    hp.write_text(html, encoding="utf-8")
    if ts:
        tp.write_text(ts["page"], encoding="utf-8")
        print("-> %s (tearsheet; N/A cells for the owner:)\n%s" % (tp, TS.gap_text(ts["gaps"])))
    print("preflight (quarterly subset) PASS · narrative %s" % ("AUTO placeholders" if nar.get("_auto") else "CLEAN"))
    print("-> %s\n-> %s" % (mdp, hp))
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("data", "check", "render"):
        s = sub.add_parser(name)
        s.add_argument("--ticker", required=True)
        s.add_argument("--quarter", required=True)
        s.add_argument("--stock-dir")
        if name != "data":
            s.add_argument("--narrative", help="narrative JSON (default work\\<T>\\report\\<T>_quarterly_narrative_<Q>.json)")
        if name == "render":
            s.add_argument("--auto", action="store_true", help="ignore the narrative file, render labelled placeholders")
            s.add_argument("--version", help="force version number (never overwrites)")
    a = ap.parse_args()
    sys.exit({"data": cmd_data, "check": cmd_check, "render": cmd_render}[a.cmd](a))


if __name__ == "__main__":
    main()
