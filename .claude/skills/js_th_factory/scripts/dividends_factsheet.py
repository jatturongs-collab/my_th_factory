r"""dividends_factsheet.py - dividend per share (DPS) for a factory stock from the SET factsheet XD table.

    python -X utf8 dividends_factsheet.py TMW        # -> work\TMW\report\TMW_dividends.json + table on screen

Why (owner 2 Dec 2569): DPS is never in the statements. It is in the lake factsheet
`references\<date>_FACTSHEET_set-data.json` (data.corporate_action[_historical], type XD) = the table
"ประวัติการจ่ายเงินปันผล (Dividend History - XD)". The statements carry only the cash paid (div_paid, THB million).
They are two different numbers and must agree: DPS x listed shares = dividends paid in the cash-flow statement.

  - fiscal period of a dividend = the period of its "รอบผลประกอบการ" end (endOperation), via fiscal.py - never the XD
    date (TMW pays FY2568 (Apr 68 - Mar 69) in Aug 2569)
  - cash check: every XD paid from the fiscal-year start to the end of the pay quarter, x shares, vs the YTD div_paid of
    that quarter; differs by more than TOL -> "DIV MISMATCH" (preflight 13 blocks the analysed quarter)
  - shares: company_highlights_trading listedShare on or before the XD date, else data.info.listedShare (src says which)
"""
import json
import re
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fiscal  # noqa: E402

TOL = 0.01      # 1 % of the expected cash: share-count timing / treasury shares; both numbers are always shown
FS_GLOB = "*_FACTSHEET_set-data.json"


def _d(s):
    return date.fromisoformat(s[:10]) if s else None


def newest_factsheet(lake_tdir):
    fs = sorted((Path(lake_tdir) / "references").glob(FS_GLOB))
    return fs[-1] if fs else None


def records(data):
    """XD rows with a cash dividend, both lists merged, de-duplicated, oldest first."""
    seen, out = set(), []
    for k in ("corporate_action_historical", "corporate_action"):
        for x in data.get(k) or []:
            if x.get("type") != "XD" or x.get("dividend") in (None, ""):
                continue
            key = (x.get("xdate"), float(x["dividend"]), x.get("beginOperation"), x.get("endOperation"))
            if key in seen:
                continue
            seen.add(key)
            out.append({"xdate": _d(x.get("xdate")), "pay": _d(x.get("paymentDate")), "dps": float(x["dividend"]),
                        "op_begin": _d(x.get("beginOperation")), "op_end": _d(x.get("endOperation")),
                        "source": x.get("sourceOfDividend") or ""})
    return sorted(out, key=lambda r: (r["xdate"] or date.min))


def assign(t, recs, table=None):
    for r in recs:
        q, be = fiscal.quarter_of(t, r["op_end"], table) if r["op_end"] else (None, None)
        r["op_period"] = "Q%d-%d" % (q, be) if q else None
        r["fy"] = "FY-%d" % be if be else None
        r["pay_period"] = fiscal.period_of(t, r["pay"], table) if r["pay"] else None
        # TRT (3 Dec 2569): final dividends carry no paymentDate in the factsheet (FY-2568 0.14 XD 8 May 2569, paid
        # 28 May per note 21) -> the XD quarter, flagged in 'how'; a pay date in the next quarter still shows a mismatch
        r["pay_from_xd"] = not r["pay"] and r["xdate"] is not None
        if r["pay_from_xd"]:
            r["pay_period"] = fiscal.period_of(t, r["xdate"], table)
    return recs


def dps_by_fy(recs):
    out = {}
    for r in recs:
        if r["fy"]:
            out[r["fy"]] = round(out.get(r["fy"], 0.0) + r["dps"], 6)
    return out


def shares_on(data, d, after=False):
    """-> (shares, src, assumed). Default: the factsheet row on or before the XD date (assumed False).
    after=True, or no row before: the nearest row after the XD date, else data.info.listedShare (current) -
    assumed True, the src says so (owner 2 Dec 2569: no share history -> use the factsheet and flag the source)."""
    rows = [(x.get("date", "")[:10], x.get("listedShare")) for x in data.get("company_highlights_trading") or []
            if x.get("listedShare")]
    rows = sorted(r for r in rows if r[0])
    before = [r for r in rows if d and r[0] <= d.isoformat()]
    later = [r for r in rows if d and r[0] > d.isoformat()]
    if before and not after:
        return float(before[-1][1]), "company_highlights_trading %s" % before[-1][0], False
    if later:
        return float(later[0][1]), "ASSUMED company_highlights_trading %s (after XD %s)" % (later[0][0], d), True
    v = (data.get("info") or {}).get("listedShare")
    if v:
        return float(v), "ASSUMED info.listedShare (current, XD %s)" % d, True
    return None, "no listedShare", True


def _fact(fin, item, key):
    facts = fin.get("facts") or {}
    for pre in ("C", "S"):
        f = facts.get("%s|%s|%s" % (pre, item, key))
        if f is not None:
            return f["v"], f.get("src", "")
    return None, ""


def ytd_key(label):
    """Q2-2569 -> '6M2026' (json YTD key of that quarter: Q1 -> 2026Q1, Q4 -> FY2026)"""
    _, q, be = fiscal.parse_period(label)
    y = be - 543
    return {1: "%dQ1", 2: "6M%d", 3: "9M%d", 4: "FY%d"}[q] % y


def cross_check(recs, fin, data, t=None, table=None):
    out = []
    for per in sorted({r["pay_period"] for r in recs if r["pay_period"]}, key=fiscal.sort_key):
        _, q, be = fiscal.parse_period(per)
        paid = [r for r in recs if r["pay_period"] and fiscal.parse_period(r["pay_period"])[2] == be
                and fiscal.parse_period(r["pay_period"])[1] <= q]
        k = ytd_key(per)
        cash, csrc = _fact(fin, "div_paid", k)
        row = None
        # k = 0: share count known at each XD; k > 0: the newest k XDs use the factsheet count after the XD (flagged)
        for k_after in range(len(paid) + 1):
            exp, parts, assumed = 0.0, [], False
            for i, r in enumerate(paid):
                n, ssrc, asm_ = shares_on(data, r["xdate"], after=i >= len(paid) - k_after)
                if n is None:
                    exp = None
                    break
                assumed |= asm_
                exp += r["dps"] * n / 1e6
                parts.append("%.4g x %.0f (%s)%s" % (r["dps"], n, ssrc,
                                                     " [no pay date: XD %s quarter]" % r["xdate"] if r.get("pay_from_xd") else ""))
            cand = {"pay_period": per, "ytd_key": k, "expected": None if exp is None else round(exp, 3),
                    "cash": cash, "cash_src": csrc, "how": " + ".join(parts), "shares_assumed": assumed}
            if exp is None:
                cand["status"] = "NO SHARES"
            elif cash is None:
                cand["status"] = "NO CASH FIGURE"
            elif abs(abs(cash) - exp) <= TOL * max(exp, 1e-9):
                cand["status"] = "OK SHARES ASSUMED" if assumed else "OK"
            else:
                cand["status"] = "DIV MISMATCH"
            if row is None or (row["status"] != "OK" and cand["status"].startswith("OK")):
                row = cand
            if row["status"].startswith("OK"):
                break
        out.append(row)
    return out


def build(t, lake_tdir, fin, table=None):
    fs = newest_factsheet(lake_tdir)
    if fs is None:
        return None
    data = json.loads(fs.read_text(encoding="utf-8"))["data"]
    recs = assign(t, records(data), table)
    src = "%s data.corporate_action[_historical] type XD" % fs.name
    return {"ticker": t, "factsheet": fs.name, "tier": "T1 (SET factsheet)", "tol": TOL,
            "records": [dict(r, xdate=str(r["xdate"]), pay=str(r["pay"]), op_begin=str(r["op_begin"]),
                             op_end=str(r["op_end"]), src=src) for r in recs],
            "dps_fy": dps_by_fy(recs), "cash_check": cross_check(recs, fin, data, t, table)}


def write(t, lake_tdir=None, fin=None, out_dir=None, table=None):
    import preflight as P
    t = t.upper()
    lake_tdir = Path(lake_tdir) if lake_tdir else P.LAKE / "TH" / t
    out_dir = Path(out_dir) if out_dir else P.WORK / t / "report"
    fin = fin if fin is not None else P.load(out_dir / ("%s_financials.json" % t))
    res = build(t, lake_tdir, fin, table)
    if res is None:
        return None, None
    p = out_dir / ("%s_dividends.json" % t)
    p.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return p, res


def apply(fin, asm, rep_dir, t=None, table=None, warn=print):
    """Readers' one entry point (workbook, tearsheet, deep-dive pack): put the factsheet DPS into the in-memory data.
    fin["facts"] gets C|dps|FY<ce> (annual, by operation period) and C|dps_interim|<ce>Q<n> (operations ending
    before the fiscal year end); asm["market"] dps_last_fy / dps_note = newest COMPLETE fiscal year (a dividend whose
    operations end on the fiscal year end). Factsheet wins over the assumptions value (warns when they differ).
    No <T>_dividends.json -> nothing changes (returns False)."""
    t = (t or fin.get("ticker", "")).upper()
    p = Path(rep_dir) / ("%s_dividends.json" % t)
    if not p.is_file():
        return False
    res = json.loads(p.read_text(encoding="utf-8"))
    facts = fin.setdefault("facts", {})
    fy_tot, done = {}, set()
    for r in res.get("records", []):
        if not r.get("fy"):
            continue
        be = int(r["fy"][3:])
        k = "FY%d" % (be - 543)
        v, s = fy_tot.get(k, (0.0, []))
        fy_tot[k] = (v + r["dps"], s + ["%.4g XD %s" % (r["dps"], r["xdate"])])
        fy_end = fiscal.fy_window(t, be, table)[1].isoformat()
        if r["op_end"] == fy_end:
            done.add(k)
        else:
            _, q, qbe = fiscal.parse_period(r["op_period"])
            facts["C|dps_interim|%dQ%d" % (qbe - 543, q)] = {"v": r["dps"], "src": "%s; XD %s" % (r["src"], r["xdate"])}
    for k, (v, s) in fy_tot.items():
        if k not in done:          # year still open (interim only): no annual DPS yet - interim row carries it
            continue
        facts["C|dps|%s" % k] = {"v": round(v, 6), "src": "%s: %s" % (res["factsheet"], " + ".join(s))}
    if done:
        last = max(done, key=lambda k: int(k[2:]))
        mk = asm.setdefault("market", {})
        new = round(fy_tot[last][0], 6)
        old = mk.get("dps_last_fy")
        if old is not None and abs(float(old) - new) > 1e-9:
            warn("WARNING %s: assumptions dps_last_fy %s -> %s from %s (factsheet wins)" % (t, old, new, res["factsheet"]))
        mk["dps_last_fy"] = new
        mk["dps_note"] = "รวมปันผลจากผลประกอบการ %s (SET factsheet %s)" % (
            fiscal.display(t, fiscal.from_key(last), table), res["factsheet"][:10])
    return True


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    p, res = write(argv[1])
    if p is None:
        print("STOP: no %s in the lake references of %s - ask the owner (fetch chain)" % (FS_GLOB, argv[1].upper()))
        return 1
    print("%s  (from %s)" % (p, res["factsheet"]))
    print("DPS by fiscal year:", ", ".join("%s %.4g" % kv for kv in sorted(res["dps_fy"].items())))
    for c in res["cash_check"]:
        print("  %-8s %-14s expected %s  cash %s  [%s]" % (c["pay_period"], c["status"], c["expected"], c["cash"], c["ytd_key"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
