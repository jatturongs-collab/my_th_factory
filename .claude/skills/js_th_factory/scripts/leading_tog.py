r"""leading_tog.py - stock-only leading indicators of TOG (owner 1 Dec 2569; AGENTS.md references\leading\).

    python -X utf8 leading_tog.py TOG                  # -> reports\TOG\TOG_leading_<last Q>.md + work\TOG\report\TOG_leading_<Q>.json
    python -X utf8 leading_tog.py TOG --print          # print only, write nothing

Inputs (Tier 3, D:\data_lake\TH\TOG\references\leading\, written by mydata_bot):
  Thai exports, MOC tradereport 8-digit, value THB (newest *_LEADING_customs-hs<code>.csv):
    90015000 = spectacle lenses of other materials (plastic) - TOG's main product (owner 1 Dec 2569)
    90014000 = spectacle lenses of glass
  partner 0 = World; the other partner rows = destinations the owner named (US, Poland/Europe, Australia/NZ, Asia).
  UN Comtrade 6-digit files are never mixed with MOC (memory.md L40).
What it does: monthly -> TOG quarters (fiscal.py); YoY per full quarter; nowcast of the open quarter; destination groups;
TOG lens-segment revenue (Tier 1, segment note) beside Thai exports with the ratio (not a market share: TOG revenue
includes its US / Poland subsidiaries' resale and ~3% domestic sales); backtest export YoY vs segment-1 revenue YoY
with n stated. Raw numbers only - no BULLISH/BEARISH (memory.md L24). The r = -0.29 in the owner's Tier 3 playbook is
NOT used: the script computes its own figures from the files.
Not available yet (flagged LEADING_MISSING): monomer / machinery imports - the owner has not named the HS codes.
"""
import argparse, csv, json, sys
from datetime import date, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fiscal  # noqa: E402
import leading_cipa as LC  # noqa: E402  (quarterize, yoy, seg_series, beta_through_origin)
import leading_htech as LH  # noqa: E402  (newest, load_csv, p1, m1, folder, STALE_MONTHS)

WORK, REPORTS = LH.WORK, LH.REPORTS
SEGMENT = ("seg1", "เลนส์พลาสติกและเลนส์กระจก (กำไรขั้นต้น 84–94% ของบริษัท)", "หมายเหตุส่วนงานในงบ (Tier 1)")
SERIES = [("plastic", "ส่งออกเลนส์แว่นตาพลาสติก (HS 90015000)", "90015000"),
          ("glass", "ส่งออกเลนส์แว่นตาแก้ว (HS 90014000)", "90014000")]
# destination groups named by the owner (1 Dec 2569); ISO numeric partner codes as the bot stores them
GROUPS = [("อเมริกาเหนือ (สหรัฐฯ + แคนาดา)", ["842", "124"]),
          ("ยุโรป (โปแลนด์ เยอรมนี สหราชอาณาจักร ฝรั่งเศส อิตาลี เนเธอร์แลนด์)", ["616", "276", "826", "251", "380", "528"]),
          ("ออสเตรเลีย + นิวซีแลนด์", ["36", "554"]),
          ("เอเชีย (ญี่ปุ่น จีน มาเลเซีย สิงคโปร์ ยูเออี)", ["392", "156", "458", "702", "784"])]
NAMES = {"842": "สหรัฐฯ", "124": "แคนาดา", "616": "โปแลนด์", "276": "เยอรมนี", "826": "สหราชอาณาจักร", "251": "ฝรั่งเศส",
         "380": "อิตาลี", "528": "เนเธอร์แลนด์", "36": "ออสเตรเลีย", "554": "นิวซีแลนด์", "392": "ญี่ปุ่น", "156": "จีน",
         "458": "มาเลเซีย", "702": "สิงคโปร์", "784": "ยูเออี"}
MIN_BASE = 1e6        # THB: no YoY / outlier test on a base below 1 million baht (glass lenses ~0.2-6 mn a quarter)
MISSING_ALWAYS = ["นำเข้าโมโนเมอร์ / เครื่องจักร: ยังไม่มีไฟล์ใน references\\leading\\ (เจ้าของยังไม่ระบุพิกัด HS)"]


def by_partner(path):
    """{partner: {'YYYY-MM': THB}} from the MOC rows of one file (partner '0' = World)"""
    out = {}
    with path.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["source"] != "MOC" or r["value_thb"] in ("", None):
                continue
            if (r.get("flow") or "EXPORT").upper() != "EXPORT":      # TRT files carry IMPORT rows too (3 Dec 2569)
                continue
            out.setdefault(r["partner_code"], {})[r["month"]] = float(r["value_thb"])
    return out


def quarter_rows(t, mon, last, table=None):
    q = LC.quarterize(t, mon, table)
    small = lambda lab: (q.get(fiscal.shift(lab, -4)) or (0.0,))[0] < MIN_BASE     # glass lenses: a few hundred thousand baht
    rows = [{"q": lab, "value": q[lab][0], "yoy": None if small(lab) else LC.yoy(q, lab)} for lab in sorted(q, key=fiscal.sort_key)
            if fiscal.sort_key(lab) <= fiscal.sort_key(last) and q[lab][1] == 3]
    nxt = fiscal.shift(last, 1)
    now = None
    if q.get(nxt):
        mos = q[nxt][2]
        prior = ["%d-%s" % (int(m[:4]) - 1, m[5:]) for m in mos]
        if all(p in mon for p in prior) and sum(mon[p] for p in prior) >= MIN_BASE:
            now = {"q": nxt, "months": mos, "value": sum(mon[m] for m in mos),
                   "yoy": (sum(mon[m] for m in mos) / sum(mon[p] for p in prior) - 1) * 100}
    return q, rows, now


def build(ticker, fin, last=None, fdir=None, today=None, table=None):
    t = ticker.upper()
    if t != "TOG":
        raise SystemExit("STOP: leading_tog.py is TOG only")
    fdir = Path(fdir) if fdir else LH.folder(t)
    today = today or date.today()
    seg = LC.seg_series(fin, SEGMENT[0])
    last = last or max(seg, key=fiscal.sort_key)
    data = {"ticker": t, "last_reported": last, "folder": str(fdir), "tier": 3,
            "segment": {"key": SEGMENT[0], "name": SEGMENT[1], "ref": SEGMENT[2]},
            "generated": datetime.now().isoformat(timespec="seconds"), "series": {}, "missing": list(MISSING_ALWAYS),
            "stale": [], "destinations": None}
    parts = {}
    for key, name, code in SERIES:
        p = LH.newest(fdir, code)
        if p is None:
            data["missing"].append("%s: ไม่มีไฟล์ MOC HS %s (ไม่ใช้ Comtrade 6 หลักแทนโดยไม่บอก, L40)" % (name, code))
            continue
        bp = by_partner(p)
        parts[key] = bp
        mon = bp.get("0", {})
        _, rows, now = quarter_rows(t, mon, last, table)
        vals = sorted(r["value"] for r in rows)
        med = vals[len(vals) // 2] if vals else None
        for r in rows:
            if med and med >= MIN_BASE and r["value"] > 2 * med:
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
    # destinations of the plastic-lens exports, last reported quarter and the same quarter a year earlier
    if "plastic" in parts:
        bp = parts["plastic"]
        world_q = LC.quarterize(t, bp.get("0", {}), table)
        prev = fiscal.shift(last, -4)
        rows = []
        for gname, codes in GROUPS:
            mon = {}
            for c in codes:
                for k, v in bp.get(c, {}).items():
                    mon[k] = mon.get(k, 0.0) + v
            gq = LC.quarterize(t, mon, table)
            cur = gq.get(last)
            if not cur or cur[1] != 3:
                continue
            rows.append({"group": gname, "codes": codes, "value": cur[0], "yoy": LC.yoy(gq, last),
                         "share": cur[0] / world_q[last][0] * 100 if world_q.get(last) and world_q[last][0] else None,
                         "countries": [{"code": c, "name": NAMES.get(c, c),
                                        "value": LC.quarterize(t, bp.get(c, {}), table).get(last, (None,))[0]} for c in codes]})
        data["destinations"] = {"q": last, "prev": prev, "rows": rows}
    # TOG lens-segment revenue beside Thai exports (ratio, not market share)
    pr = {r["q"]: r for r in data["series"].get("plastic", {}).get("rows", [])}
    bt, pairs = [], []
    for lab in sorted(seg, key=fiscal.sort_key):
        if lab not in pr or fiscal.sort_key(lab) > fiscal.sort_key(last):
            continue
        prev = fiscal.shift(lab, -4)
        sy = (seg[lab][0] / seg[prev][0] - 1) * 100 if prev in seg and seg[prev][0] else None
        ratio = seg[lab][0] / (pr[lab]["value"] / 1e6) * 100 if pr[lab]["value"] else None
        bt.append({"q": lab, "export_mn": pr[lab]["value"] / 1e6, "export_yoy": pr[lab]["yoy"], "seg_mn": seg[lab][0],
                   "seg_yoy": sy, "ratio_pct": ratio, "seg_src": seg[lab][1]})
        if pr[lab]["yoy"] is not None and sy is not None:
            pairs.append((pr[lab]["yoy"], sy))
    data["backtest"] = bt
    data["n"] = len(pairs)
    data["hits"] = sum(1 for x, y in pairs if (x >= 0) == (y >= 0))
    data["beta"] = LC.beta_through_origin(pairs) if pairs else None
    data["nowcast"] = data["series"].get("plastic", {}).get("nowcast") or {}
    return data


def head_md(d):
    s = d["segment"]
    return ["ตัวชี้นำเฉพาะ TOG (Tier 3, ข้อมูลภายนอก ไม่ใช่ตัวเลขของบริษัท) · ส่วนงานที่ผูก: %s — %s" % (s["name"], s["ref"])]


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
        L += ["**ปลายทางส่งออก HS 90015000 — %s** (กลุ่มประเทศตามที่เจ้าของระบุ; ส่วนที่เหลือ = ประเทศอื่น)" % fiscal.display(t, ds["q"]), "",
              "| กลุ่ม | มูลค่า (ล้านบาท) | YoY | สัดส่วนของทั้งหมด | รายประเทศ (ล้านบาท) |", "|---|---:|---:|---:|---|"]
        for r in ds["rows"]:
            L.append("| %s | %s | %s | %s | %s |" % (r["group"], m1(r["value"]), p1(r["yoy"]),
                                                    "–" if r["share"] is None else "%.1f%%" % r["share"],
                                                    ", ".join("%s %s" % (c["name"], m1(c["value"])) for c in r["countries"])))
        L.append("")
    L += ["**รายได้ส่วนงานเลนส์ของ TOG (Tier 1) เทียบส่งออก HS 90015000 ของไทย** — n (YoY คู่) = %d, บวก/ลบตรงกัน %d, beta %s%s" % (
        d["n"], d["hits"], "–" if d["beta"] is None else "%.2f" % d["beta"],
        " (ตัวอย่างน้อยกว่า 8 ไตรมาส ยังสรุปความสัมพันธ์ไม่ได้)" if d["n"] < 8 else ""), "",
          "| ไตรมาส | ส่งออกไทย (ล้านบาท) | YoY | รายได้เลนส์ TOG (ล้านบาท) | YoY | TOG ÷ ส่งออกไทย |", "|---|---:|---:|---:|---:|---:|"]
    for r in d["backtest"]:
        L.append("| %s | %s | %s | %s | %s | %s |" % (fiscal.display(t, r["q"]), "{:,.1f}".format(r["export_mn"]), p1(r["export_yoy"]),
                                                    "{:,.1f}".format(r["seg_mn"]), p1(r["seg_yoy"]),
                                                    "–" if r["ratio_pct"] is None else "%.1f%%" % r["ratio_pct"]))
    L += ["", "- อัตราส่วน TOG ÷ ส่งออกไทย ไม่ใช่ส่วนแบ่งตลาด: รายได้ส่วนงานเลนส์รวมยอดขายในประเทศ (~3%) และยอดขายต่อของบริษัทย่อยใน"
          "สหรัฐฯ / โปแลนด์ (ราคาขายปลายทาง) ส่วนยอดส่งออกเป็นราคา FOB ของทุกผู้ผลิตในไทย", ""]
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
        amts += [c["value"] / 1e6 for c in r["countries"] if c["value"] is not None]
    for r in d["backtest"]:
        amts += [r["export_mn"], r["seg_mn"]]
        pcts += [v for v in (r["export_yoy"], r["seg_yoy"], r["ratio_pct"]) if v is not None]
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
    if ticker.upper() != "TOG":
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
