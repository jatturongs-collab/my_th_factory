r"""backlog.py - order backlog by quarter-end from Oppday slides (Tier 2), owner 3 Dec 2569 (TRT).

    python -X utf8 backlog.py <T>     -> work\<T>\report\<T>_backlog.json + .md

Sources, all in the lake transcripts\ folder:
  1. <deck>_backlog.csv written by the bot from OCR (must pass bot_handoff_check.py, memory.md L44)
  2. the text layer <deck>_slides.txt: the "Backlog as of dd/mm/yyyy" table (GOV + Local, Export, Transformer
     Service, Total Transformer, Total Non-Transformer, Total)
Rules: the newest deck that shows a date wins (companies restate); an older deck's different value is kept as
`earlier` and flagged RESTATED. Totals not printed = sum of parts, marked calc. Segment sums must tie (within 1)
or the row is flagged NO TIE. Tier 2: never a statement figure.
"""
import csv
import json
import re
import sys
from datetime import date
from pathlib import Path

import fiscal

NUM = r"(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)"
LABELS = [("gov", r"GOV\s*\+\s*Local"), ("export", r"Export"), ("service", r"Transformer\s+Service"),
          ("transformer", r"Total\s+transformer"), ("non", r"Total\s+non\s*-?\s*transformer"),
          ("total", r"(?<![A-Za-z-])Total(?!\s+(?:non|transformer))")]
HDR = re.compile(r"Backlog\s+as\s+of\s*(?:\n\s*)?(\d{1,2})/(\d{1,2})/(\d{4})", re.I)
TOL = 1.0


def _f(s):
    return float(s.replace(",", ""))


def from_text(path):
    """{as_of: {key: (value, 'file:Lnn')}} from the first backlog table of a slides.txt"""
    lines = path.read_text(encoding="utf-8").splitlines()
    deck = path.name[:10]
    for i in range(len(lines)):
        m = HDR.match(chr(10).join(lines[i:i + 2]).strip()) or HDR.match(lines[i].strip())
        if not m:
            continue
        try:
            d = date(int(m.group(3)), int(m.group(2)), int(m.group(1))).isoformat()
        except ValueError:
            continue
        if d > deck:                                 # a garbled header can never be after the deck date
            continue
        block = lines[i:i + 60]
        text = "\n".join(block)
        out = {}
        for key, rx in LABELS:
            mm = re.search(rx + r"[^\d\n]*\n?\s*" + NUM, text, re.I)
            if mm:
                ln_no = i + 1 + text[:mm.start()].count("\n")
                out[key] = (_f(mm.group(mm.lastindex)), "%s:L%d" % (path.name, ln_no))
        if "gov" in out and "export" in out:
            return {d: out}
    return {}


SEG = {"GOV + Local": "gov", "Export": "export", "Transformer Service": "service"}


def from_csv(path):
    out = {}
    with path.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if not r["backlog"]:
                continue
            d = out.setdefault(r["as_of_date"], {})
            k = SEG.get(r["segment"], "non_" + re.sub(r"\W+", "_", r["segment"]).lower())
            d[k] = (float(r["backlog"].replace(",", "")), "%s (%s p.%s)" % (path.name, r["source_pdf"], r["page"]))
    for d in out.values():                          # non-transformer total = sum of its segments
        parts = [v for k, (v, _) in d.items() if k.startswith("non_")]
        if parts:
            d["non"] = (sum(parts), "calc")
    return out


def finish(vals):
    """add transformer / total when not printed; tie check"""
    flags = []
    tr_calc = sum(vals[k][0] for k in ("gov", "export", "service") if k in vals)
    if "transformer" not in vals:
        vals["transformer"] = (tr_calc, "calc")
    elif abs(vals["transformer"][0] - tr_calc) > TOL:
        flags.append("NO TIE transformer %s vs parts %s" % (vals["transformer"][0], tr_calc))
    if "non" in vals:
        tot = vals["transformer"][0] + vals["non"][0]
        if "total" not in vals:
            vals["total"] = (tot, "calc")
        elif abs(vals["total"][0] - tot) > TOL:
            flags.append("NO TIE total %s vs %s" % (vals["total"][0], tot))
    return flags


def build(tdir):
    tdir = Path(tdir)
    decks = {}
    for p in sorted(tdir.glob("*_slides.txt")):
        decks.setdefault(p.name[:10], {}).update(from_text(p))
    for p in sorted(tdir.glob("*_backlog.csv")):
        decks.setdefault(p.name[:10], {}).update(from_csv(p))     # OCR of the same deck wins over a garbled text layer
    rows = {}
    for deck in sorted(decks):                                       # newest deck last = wins
        for d, vals in decks[deck].items():
            flags = finish(vals)
            if d in rows and abs(rows[d]["vals"].get("total", (0,))[0] - vals.get("total", (0,))[0]) > TOL:
                flags.append("RESTATED: deck %s said total %s" % (rows[d]["deck"], rows[d]["vals"]["total"][0]))
                vals["earlier"] = (rows[d]["vals"]["total"][0], rows[d]["vals"]["total"][1])
            rows[d] = {"deck": deck, "vals": vals, "flags": flags}
    return dict(sorted(rows.items()))


def render(t, rows):
    f = lambda x: "–" if x is None else "{:,.0f}".format(x)
    L = ["# %s — Backlog ณ สิ้นไตรมาส (Tier 2: สไลด์ Oppday)" % t, "",
         "หน่วย ล้านบาท · สร้างโดย `backlog.py` · deck ล่าสุดที่แสดงวันที่นั้นชนะ · calc = ไม่พิมพ์ในสไลด์ คำนวณจากส่วนย่อย", "",
         "| ณ วันที่ | GOV+Local | ส่งออก | บริการ | หม้อแปลง | ไม่ใช่หม้อแปลง | รวมกลุ่ม | เปลี่ยน QoQ | deck | หมายเหตุ |",
         "|---|---:|---:|---:|---:|---:|---:|---:|---|---|"]
    prev = None
    for d, r in rows.items():
        v = r["vals"]
        g = lambda k: v[k][0] if k in v else None
        tot = g("total")
        ch = "–" if tot is None or prev is None else "{:+,.0f}".format(tot - prev)
        calc = [k for k in ("transformer", "non", "total") if k in v and v[k][1] == "calc"]
        note = "; ".join(r["flags"] + (["calc: " + ", ".join(calc)] if calc else []))
        L.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (d, f(g("gov")), f(g("export")), f(g("service")),
                 f(g("transformer")), f(g("non")), f(tot), ch, r["deck"], note))
        prev = tot if tot is not None else prev
    L += ["", "ที่มารายบรรทัดอยู่ใน `%s_backlog.json` (file:line ต่อค่า)" % t]
    return "\n".join(L) + "\n"


def apply(fin, rdir, ticker, warn=print):
    """add C|backlog|<YYYYQn> (and FY<YYYY> for Q4) from <T>_backlog.json when financials.json has none (Tier 2)"""
    p = Path(rdir) / ("%s_backlog.json" % ticker)
    facts = fin.setdefault("facts", {})
    if not p.is_file() or any(k.split("|")[1] == "backlog" for k in facts):
        return 0
    n = 0
    for d, r in json.loads(p.read_text(encoding="utf-8")).items():
        if "total" not in r["vals"]:
            continue
        v, src = r["vals"]["total"]
        dd = date.fromisoformat(d)
        if not fiscal.is_period_end(ticker, dd):
            continue
        q, be = fiscal.quarter_of(ticker, dd)
        f = {"v": v, "src": "Tier 2 %s (%s)" % (src, p.name)}
        facts["C|backlog|%dQ%d" % (be - fiscal.BE, q)] = f
        if q == 4:
            facts["C|backlog|FY%d" % (be - fiscal.BE)] = f
        n += 1
    if n:
        warn("backlog: %d quarter-ends from %s (Tier 2)" % (n, p.name))
    return n


def main(argv=None):
    argv = argv or sys.argv[1:]
    t = argv[0].upper()
    import leading_htech
    tdir = leading_htech.folder(t).parent.parent / "transcripts"
    rows = build(tdir)
    import json as _j
    cfg = _j.loads((Path(__file__).resolve().parents[1] / "js_config.json").read_text(encoding="utf-8"))
    out = Path(cfg["work_root"]) / t / "report"
    (out / ("%s_backlog.json" % t)).write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    md = render(t, rows)
    (out / ("%s_backlog.md" % t)).write_text(md, encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
