r"""thesis_kpi.py - compute "Now" and the status of each kill criterion from the financials json (memory.md L22).

    python -X utf8 thesis_kpi.py TMW Q2-2569            # print the result
    python -X utf8 thesis_kpi.py TMW Q2-2569 --json     # machine-readable

Criteria are DATA, not parsed from the Thai table in thesis.md: reports\<T>\<T>_kill_criteria.json (owner approves;
"approved": false = draft, every result is labelled so). Values come only from work\<T>\report\<T>_financials.json
(Tier 1, facts "C|<key>|<period>") and every computed value lists the src (file:line) of every fact it used.
A missing fact = n/a, never a guess; only a term marked "absent": "zero" (an owner rule, e.g. no loans on the balance
sheet) counts as 0, and the result says so. Periods go through fiscal.py and are shown with month ranges (L17).

Criterion file:
  {"ticker": "TMW", "approved": false, "criteria": [
     {"id": "K1", "kind": "manual", "check": "..."},                                   # event, no number -> "manual"
     {"id": "K2", "kind": "metric", "metric": {"type": "ttm_yoy", "facts": ["seg2_rev"]},
      "op": "<", "threshold": -0.15, "consecutive": 2, "text": "..."},
     {"metric": {"type": "ratio", "num": ["seg2_gp"], "den": ["seg2_rev"]}, ...},        # quarterly ratio
     {"metric": {"type": "level", "terms": [{"fact": "cash", "sign": 1}, {"fact": "lease_cur", "sign": -1, "absent": "zero"}]}, ...},
     {"metric": {"type": "yoy", "facts": ["inv_wip", "inv_fg"]}, ..., "and": [{"metric": {...}, "op": "<=", "threshold": 0}]}]}
  metric types: yoy (sum of facts vs 4 quarters earlier), ttm_yoy (4-quarter sum vs the 4 before), ratio, level.
  A quarter trips when the metric meets op/threshold AND every "and" condition holds.

Status (render_quarterly.STATUSES): Breached = tripped in each of the last <consecutive> quarters; Watch = the latest
quarter tripped but not all of them yet; OK = the latest quarter did not trip; n/a = a value the rule needs is missing;
manual = no number (the narrative judges it).
"""
import argparse, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fiscal  # noqa: E402

JS = json.loads((HERE.parent / "js_config.json").read_text(encoding="utf-8"))
WORK, REPORTS = Path(JS["work_root"]), Path(JS["reports_root"])
OPS = {"<": lambda a, b: a < b, "<=": lambda a, b: a <= b, ">": lambda a, b: a > b, ">=": lambda a, b: a >= b}
RANK = {"OK": 0, "Watch": 1, "Breached": 2}


def criteria_path(ticker):
    return REPORTS / ticker / ("%s_kill_criteria.json" % ticker)


def load_criteria(ticker, path=None):
    p = Path(path) if path else criteria_path(ticker)
    if not p.is_file():
        return None
    d = json.loads(p.read_text(encoding="utf-8"))
    d["file"] = str(p)
    for c in d.get("criteria") or []:
        if c.get("kind", "metric") == "metric":
            if c.get("op") not in OPS or not isinstance(c.get("threshold"), (int, float)):
                raise ValueError("%s %s: op must be one of %s and threshold a number" % (p.name, c.get("id"), "/".join(OPS)))
    return d


def key(label):
    """Q2-2569 -> 2026Q2 (financials json key)"""
    kind, q, be = fiscal.parse_period(label)
    if kind != "Q":
        raise ValueError("quarter label expected, got %r" % label)
    return "%dQ%d" % (be - fiscal.BE, q)


class Facts:
    def __init__(self, fin):
        self.f = fin["facts"]

    def get(self, fact, label):
        return self.f.get("C|%s|%s" % (fact, key(label)))


def _sum(F, facts, label, absent=None):
    """sum of facts at one quarter -> (value or None, srcs, missing)"""
    tot, srcs, miss = 0.0, [], []
    for fk in facts:
        x = F.get(fk, label)
        if x is None:
            miss.append("%s %s" % (fk, label))
            continue
        tot += x["v"]
        srcs.append("%s %s: %s" % (fk, label, x["src"]))
    return (None if miss else tot), srcs, miss


def metric_value(F, m, label):
    """-> {"value", "parts", "src", "missing", "notes", "kind"}"""
    t = m["type"]
    out = {"src": [], "missing": [], "notes": [], "parts": {}, "kind": "amt" if t == "level" else "pct", "signed": t != "ratio"}
    if t in ("yoy", "ttm_yoy"):
        n = 4 if t == "ttm_yoy" else 1
        cur_q = [fiscal.shift(label, -i) for i in range(n)]
        base_q = [fiscal.shift(q, -4) for q in cur_q]
        vals = {}
        for name, qs in (("cur", cur_q), ("base", base_q)):
            tot = 0.0
            for q in qs:
                v, s, miss = _sum(F, m["facts"], q)
                out["src"] += s
                out["missing"] += miss
                tot = None if v is None or tot is None else tot + v
            vals[name] = tot
        out["parts"] = {"cur": vals["cur"], "base": vals["base"], "cur_quarters": cur_q, "base_quarters": base_q}
        ok = vals["cur"] is not None and vals["base"] not in (None, 0)
        out["value"] = vals["cur"] / vals["base"] - 1 if ok else None
    elif t == "ratio":
        num, s1, m1 = _sum(F, m["num"], label)
        den, s2, m2 = _sum(F, m["den"], label)
        out["src"], out["missing"] = s1 + s2, m1 + m2
        out["parts"] = {"num": num, "den": den}
        out["value"] = None if num is None or den in (None, 0) else num / den
    elif t == "level":
        tot = 0.0
        for term in m["terms"]:
            x = F.get(term["fact"], label)
            if x is None:
                if term.get("absent") == "zero":
                    out["notes"].append("%s %s ไม่มีในงบ → 0 (กติกา absent=zero)" % (term["fact"], label))
                    out["parts"][term["fact"]] = 0.0
                    continue
                out["missing"].append("%s %s" % (term["fact"], label))
                tot = None
                continue
            out["parts"][term["fact"]] = x["v"]
            out["src"].append("%s %s: %s" % (term["fact"], label, x["src"]))
            if tot is not None:
                tot += term.get("sign", 1) * x["v"]
        out["value"] = tot
    else:
        raise ValueError("unknown metric type %r" % t)
    if out["value"] is None and not out["missing"]:
        out["missing"].append("ฐานเป็นศูนย์ / ไม่มีค่า (%s)" % label)
    return out


def quarter_row(ticker, F, c, label):
    r = metric_value(F, c["metric"], label)
    row = {"q": label, "label": fiscal.display(ticker, label), "kind": r["kind"], "signed": r["signed"], "value": r["value"], "parts": r["parts"],
           "src": r["src"], "missing": r["missing"], "notes": r["notes"], "and": []}
    hit = None if r["value"] is None else OPS[c["op"]](r["value"], c["threshold"])
    for cond in c.get("and") or []:
        a = metric_value(F, cond["metric"], label)
        ah = None if a["value"] is None else OPS[cond["op"]](a["value"], cond["threshold"])
        row["and"].append({"text": cond.get("text", ""), "kind": a["kind"], "signed": a["signed"], "value": a["value"], "parts": a["parts"], "holds": ah,
                           "src": a["src"], "missing": a["missing"]})
        row["src"] += a["src"]
        row["missing"] += a["missing"]
        hit = None if hit is None or ah is None else (hit and ah)
    row["tripped"] = hit
    return row


def fmt(v, kind, signed=True):
    if v is None:
        return "n/a"
    if kind == "pct":
        return ("%+.1f%%" if signed else "%.1f%%") % (v * 100)
    return "{:,.1f}".format(v)


def evaluate_one(ticker, F, c, quarter):
    out = {"id": c["id"], "kind": c.get("kind", "metric"), "text": c.get("text") or c.get("check", "")}
    if out["kind"] == "manual":
        out.update({"status": "manual", "now": "ไม่มีตัวเลข — ต้องประเมินเอง: %s" % c.get("check", ""), "rows": []})
        return out
    n = int(c.get("consecutive", 1))
    out.update({"op": c["op"], "threshold": c["threshold"], "consecutive": n, "metric": c["metric"]})
    rows = [quarter_row(ticker, F, c, fiscal.shift(quarter, -i)) for i in range(n)][::-1]   # oldest first
    out["rows"] = rows
    latest = rows[-1]
    if latest["tripped"] is None:
        status, why = "n/a", "ข้อมูลไม่ครบ: %s" % ", ".join(latest["missing"]) if latest["missing"] else "ข้อมูลไม่ครบ"
    elif not latest["tripped"]:
        status, why = "OK", "ไตรมาสล่าสุดไม่เข้าเกณฑ์"
    elif all(r["tripped"] for r in rows):
        status, why = "Breached", "เข้าเกณฑ์ %d ไตรมาสติด" % n if n > 1 else "เข้าเกณฑ์"
    elif any(r["tripped"] is None for r in rows):
        miss = [m for r in rows for m in r["missing"]]
        status, why = "n/a", "ไตรมาสล่าสุดเข้าเกณฑ์ แต่ไตรมาสก่อนข้อมูลไม่ครบ: %s" % ", ".join(miss)
    else:
        k = 0
        for r in reversed(rows):
            if not r["tripped"]:
                break
            k += 1
        status, why = "Watch", "เข้าเกณฑ์ %d จาก %d ไตรมาสติดที่ต้องการ" % (k, n)
    out["status"], out["why"] = status, why
    if status == "Breached" and c.get("manual_condition"):
        out["why"] += " — ตรวจเงื่อนไขข้อความ: %s" % c["manual_condition"]
    parts = []
    for r in rows:
        s = "%s %s" % (r["label"], fmt(r["value"], r["kind"], r["signed"]))
        if r["and"]:
            s += " (" + "; ".join("%s %s" % (a["text"].split(" (")[0], fmt(a["value"], a["kind"], a["signed"])) for a in r["and"]) + ")"
        parts.append(s)
    out["now"] = "; ".join(parts)
    out["src"] = [s for r in rows for s in r["src"]]
    return out


def evaluate(ticker, fin, quarter, crit=None):
    """-> {"file", "approved", "quarter", "criteria": [...]} or None when the ticker has no criterion file"""
    crit = crit if crit is not None else load_criteria(ticker)
    if crit is None:
        return None
    F = Facts(fin)
    res = [evaluate_one(ticker, F, c, quarter) for c in crit.get("criteria") or []]
    return {"file": crit.get("file"), "approved": bool(crit.get("approved")), "quarter": quarter,
            "label": fiscal.display(ticker, quarter), "criteria": res,
            "note": None if crit.get("approved") else "เกณฑ์เป็นร่าง — เจ้าของยังไม่อนุมัติ (%s)" % Path(crit.get("file") or "").name}


def contradictions(kpi, thesis_check):
    """narrative thesis_check vs script: a judgement weaker than the script's (OK while Breached, ...) or n/a while the
    script has a number = problem. Stricter judgements (Watch while OK) are allowed; manual / script n/a not checked."""
    P = []
    if not kpi:
        return P
    got = {k.get("id"): k for k in thesis_check or [] if isinstance(k, dict)}
    for c in kpi["criteria"]:
        s = c["status"]
        if s not in RANK or c["id"] not in got:
            continue
        ns = got[c["id"]].get("status")
        if ns == "n/a":
            P.append("thesis_check %s: narrative n/a แต่ thesis_kpi คำนวณได้ = %s (%s)" % (c["id"], s, c["now"]))
        elif ns in RANK and RANK[ns] < RANK[s]:
            P.append("thesis_check %s: narrative '%s' ขัดกับ thesis_kpi '%s' — %s; %s" % (c["id"], ns, s, c["why"], c["now"]))
    return P


def id_mismatch(kpi, thesis):
    """ids in the criterion file vs the K table of thesis.md"""
    if not kpi or not thesis:
        return []
    a = {c["id"] for c in kpi["criteria"]}
    b = {k["id"] for k in thesis.get("kill_criteria") or []}
    out = []
    if b - a:
        out.append("thesis.md มี %s แต่ไฟล์เกณฑ์ไม่มี" % ", ".join(sorted(b - a)))
    if a - b:
        out.append("ไฟล์เกณฑ์มี %s แต่ thesis.md ไม่มี" % ", ".join(sorted(a - b)))
    return out


def text(kpi):
    L = ["thesis_kpi %s — %s" % (kpi["label"], kpi["file"])]
    if kpi.get("note"):
        L.append("  ! " + kpi["note"])
    for c in kpi["criteria"]:
        L.append("%s [%s] %s" % (c["id"], c["status"], c["text"]))
        L.append("    Now: %s" % c["now"])
        if c.get("why"):
            L.append("    why: %s" % c["why"])
        for r in c.get("rows") or []:
            for n_ in r["notes"]:
                L.append("    note: %s" % n_)
        for s in c.get("src") or []:
            L.append("    src: %s" % s)
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("ticker")
    ap.add_argument("quarter", help="Q2-2569")
    ap.add_argument("--criteria", help="criterion json (default reports/<T>/<T>_kill_criteria.json)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    T = a.ticker.upper()
    crit = load_criteria(T, a.criteria)
    if crit is None:
        sys.exit("no criterion file %s — write it (owner approves) first" % criteria_path(T))
    fin = json.loads((WORK / T / "report" / ("%s_financials.json" % T)).read_text(encoding="utf-8"))
    kpi = evaluate(T, fin, a.quarter, crit)
    print(json.dumps(kpi, ensure_ascii=False, indent=1) if a.json else text(kpi))
    return 0


if __name__ == "__main__":
    sys.exit(main())
