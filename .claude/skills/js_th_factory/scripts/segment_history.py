r"""segment_history.py - product mix and GPM mix by fiscal year (factory reports §4b; owner 26 Nov 2569).

    python -X utf8 segment_history.py TMW            # print the table (markdown)
    python -X utf8 segment_history.py TMW --svg out.svg

Data: work\<T>\report\<T>_financials.json (fs_notes_factory segment note + statements, Tier 1) for every fiscal
year in the lake, plus the trailing four quarters (TTM). Years before the first annual notes in the lake are not
shown (no outside figures fill them in).
Chart (dataviz skill): three small multiples on one shared year axis - never a dual axis:
  A revenue by segment (stacked = product mix) · B gross profit by segment (stacked = GP mix) · C GPM by segment (lines,
  company GPM dashed). Colours = reference palette slots 1-3 in fixed entity order, validated (light: all pass, one
  contrast WARN -> the table and direct labels are the relief). Every mark carries a <title> tooltip.
"""
import argparse, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fiscal  # noqa: E402

JS = json.loads((HERE.parent / "js_config.json").read_text(encoding="utf-8"))
WORK = Path(JS["work_root"])
# fixed entity -> slot (never by rank): seg2 magnesium = slot 1 blue, seg1 plastic = slot 2 orange, seg3 mould = slot 3 aqua
SLOT = {"seg2": 1, "seg1": 2, "seg3": 3}
LIGHT = {1: "#2a78d6", 2: "#eb6834", 3: "#1baf7a"}
DARK = {1: "#3987e5", 2: "#d95926", 3: "#199e70"}


def short(name):
    return name.replace("ส่วนงานผลิตและจำหน่าย", "").replace("ผลิตภัณฑ์", "").strip()


def history(fin, ticker):
    f = fin["facts"]
    v = lambda k, p: (f.get("C|%s|%s" % (k, p)) or {}).get("v")
    segs = sorted(fin.get("segments") or {}, key=lambda s: SLOT.get(s, 9))
    years = sorted({int(m.group(1)) for k in f for m in [re.fullmatch(r"C\|seg\d+_rev\|FY(\d{4})", k)] if m})
    cols = [("FY%d" % y, fiscal.display(ticker, "FY-%d" % (y + 543))) for y in years]
    qs = sorted({k.split("|")[2] for k in f if re.fullmatch(r"C\|seg\d+_rev\|\d{4}Q[1-4]", k)})
    ttm = qs[-4:] if len(qs) >= 4 else []
    out = {"segments": [{"id": s, "name": short(fin["segments"][s]), "slot": SLOT.get(s)} for s in segs], "cols": []}

    def total(key, pers):
        vals = [v(key, p) for p in pers]
        return None if any(x is None for x in vals) else sum(vals)
    for key, label in cols + ([("TTM", "TTM %s–%s" % (fiscal.display(ticker, fiscal.from_key(ttm[0])).split(" ")[0],
                                                        fiscal.display(ticker, fiscal.from_key(ttm[-1])).split(" ")[0]))] if ttm else []):
        pers = ttm if key == "TTM" else [key]
        c = {"key": key, "label": label, "rev": total("rev_sales", pers), "np": total("np", pers), "seg": {}}
        cogs = total("cogs", pers)
        c["gpm"] = None if c["rev"] in (None, 0) or cogs is None else (c["rev"] - abs(cogs)) / c["rev"]
        c["npm"] = None if c["rev"] in (None, 0) or c["np"] is None else c["np"] / c["rev"]
        gp_tot = 0.0
        for s in segs:
            r, g = total("%s_rev" % s, pers), total("%s_gp" % s, pers)
            c["seg"][s] = {"rev": r, "gp": g, "gpm": None if not r or g is None else g / r,
                           "share": None if not r or not c["rev"] else r / c["rev"]}
            gp_tot += g or 0
        for s in segs:
            g = c["seg"][s]["gp"]
            c["seg"][s]["gp_share"] = None if g is None or not gp_tot else g / gp_tot
        c["src"] = "TTM = %s" % "+".join(ttm) if key == "TTM" else "หมายเหตุส่วนงาน + งบกำไรขาดทุน %s" % key
        out["cols"].append(c)
    return out


def _n(x, d=0):
    return "–" if x is None else ("{:,.%df}" % d).format(x)


def _p(x):
    return "–" if x is None else "%.1f%%" % (x * 100)


def table_md(h):
    cols = h["cols"]
    L = ["| ล้านบาท | " + " | ".join(c["label"] for c in cols) + " |", "|---|" + "---:|" * len(cols),
         "| รายได้จากการขาย | " + " | ".join(_n(c["rev"]) for c in cols) + " |"]
    for s in h["segments"]:
        L.append("| รายได้ %s | " % s["name"] + " | ".join(_n(c["seg"][s["id"]]["rev"]) for c in cols) + " |")
    for s in h["segments"]:
        L.append("| สัดส่วนรายได้ %s | " % s["name"] + " | ".join(_p(c["seg"][s["id"]]["share"]) for c in cols) + " |")
    L.append("| GPM บริษัท | " + " | ".join(_p(c["gpm"]) for c in cols) + " |")
    for s in h["segments"]:
        L.append("| GPM %s | " % s["name"] + " | ".join(_p(c["seg"][s["id"]]["gpm"]) for c in cols) + " |")
    for s in h["segments"]:
        L.append("| สัดส่วนกำไรขั้นต้น %s | " % s["name"] + " | ".join(_p(c["seg"][s["id"]]["gp_share"]) for c in cols) + " |")
    L.append("| กำไรสุทธิ | " + " | ".join(_n(c["np"]) for c in cols) + " |")
    L.append("| NPM | " + " | ".join(_p(c["npm"]) for c in cols) + " |")
    return "\n".join(L)


def _esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def svg(h, ticker):
    cols, segs = h["cols"], h["segments"]
    W, PH, top, left, right = 820, 190, 26, 64, 150
    n = len(cols)
    step = (W - left - right) / max(n, 1)
    bw = min(34, step * 0.5)
    x0 = lambda i: left + step * i + (step - bw) / 2
    css = (".viz-root{--surface-1:#fcfcfb;--text-primary:#0b0b0b;--text-secondary:#52514e;--grid:#e4e2dd;%s}"
           "@media (prefers-color-scheme: dark){:root:where(:not([data-theme=\"light\"])) .viz-root{--surface-1:#1a1a19;--text-primary:#f0efec;--text-secondary:#c3c2b7;--grid:#3a3936;%s}}"
           ":root[data-theme=\"dark\"] .viz-root{--surface-1:#1a1a19;--text-primary:#f0efec;--text-secondary:#c3c2b7;--grid:#3a3936;%s}"
           ".viz-root text{font:12px system-ui,'Noto Sans Thai',sans-serif;fill:var(--text-secondary)}"
           ".viz-root .t{fill:var(--text-primary);font-weight:600;font-size:13px}.viz-root rect.m:hover,.viz-root circle.m:hover{opacity:.75}") % tuple(
        ";".join("--series-%d:%s" % (k, c) for k, c in P.items()) for P in (LIGHT, DARK, DARK))
    out = ['<figure class="viz-root" style="margin:1em 0;background:var(--surface-1);padding:8px;border-radius:8px">',
           "<style>%s</style>" % css,
           '<svg viewBox="0 0 %d %d" width="100%%" role="img" aria-label="%s รายได้ กำไรขั้นต้น และ GPM แยกส่วนงาน รายปีบัญชี">' % (W, 3 * (PH + top) + 40, ticker)]

    def axis(y0, ymax, fmt, ticks):
        for t in ticks:
            yy = y0 + PH - PH * t / ymax
            out.append('<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="var(--grid)" stroke-width="1"/>' % (left, W - right, yy, yy))
            out.append('<text x="%d" y="%.1f" text-anchor="end">%s</text>' % (left - 6, yy + 4, fmt(t)))

    def stacked(panel, title, key):
        y0 = top + panel * (PH + top)
        tot = [sum((c["seg"][s["id"]][key] or 0) for s in segs) for c in cols]
        ymax = max(tot) * 1.12 or 1
        stepv = 1000 if ymax > 2500 else 500
        out.append('<text class="t" x="%d" y="%d">%s</text>' % (left, y0 - 8, _esc(title)))
        axis(y0, ymax, lambda t: "{:,.0f}".format(t), [k * stepv for k in range(int(ymax // stepv) + 1)])
        for i, c in enumerate(cols):
            base = y0 + PH
            for s in segs:
                val = c["seg"][s["id"]][key]
                if not val:
                    continue
                hgt = PH * val / ymax
                gap = 2 if base < y0 + PH else 0                      # 2px surface gap between stacked fills
                out.append('<rect class="m" x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="2" fill="var(--series-%d)">'
                           '<title>%s · %s: %s ล้านบาท (%s)</title></rect>' % (
                               x0(i), base - hgt, bw, max(hgt - gap, 0.5), s["slot"], _esc(c["label"]), _esc(s["name"]), _n(val, 1),
                               _p(c["seg"][s["id"]]["share" if key == "rev" else "gp_share"])))
                base -= hgt
            out.append('<text x="%.1f" y="%.1f" text-anchor="middle">%s</text>' % (x0(i) + bw / 2, base - 4, _n(tot[i])))
        # direct labels at the last column (share)
        c = cols[-1]
        base = y0 + PH
        for s in segs:
            val = c["seg"][s["id"]][key] or 0
            hgt = PH * val / ymax
            sh = c["seg"][s["id"]]["share" if key == "rev" else "gp_share"]
            if hgt > 12:
                out.append('<text x="%.1f" y="%.1f">%s %s</text>' % (x0(n - 1) + bw + 6, base - hgt / 2 + 4, _esc(s["name"]), _p(sh)))
            base -= hgt

    def lines(panel, title):
        y0 = top + panel * (PH + top)
        ymax = 0.45
        out.append('<text class="t" x="%d" y="%d">%s</text>' % (left, y0 - 8, _esc(title)))
        axis(y0, ymax, lambda t: "%d%%" % round(t * 100), [0, 0.1, 0.2, 0.3, 0.4])
        series = [(s["name"], "var(--series-%d)" % s["slot"], [c["seg"][s["id"]]["gpm"] for c in cols], "") for s in segs]
        series.append(("บริษัท", "var(--text-secondary)", [c["gpm"] for c in cols], ' stroke-dasharray="5 4"'))
        ends = []
        for name, col, vals, dash in series:
            pts = [(x0(i) + bw / 2, y0 + PH - PH * v / ymax) for i, v in enumerate(vals) if v is not None]
            out.append('<polyline fill="none" stroke="%s" stroke-width="2"%s points="%s"/>' % (col, dash, " ".join("%.1f,%.1f" % p for p in pts)))
            for (px, py), v, c in zip(pts, [v for v in vals if v is not None], [c for c, v in zip(cols, vals) if v is not None]):
                out.append('<circle class="m" cx="%.1f" cy="%.1f" r="4" fill="%s" stroke="var(--surface-1)" stroke-width="2">'
                           '<title>%s · GPM %s: %s</title></circle>' % (px, py, col, _esc(c["label"]), _esc(name), _p(v)))
            if pts:
                ends.append([pts[-1][1] + 4, pts[-1][0] + 10, "%s %s" % (name, _p(vals[-1]))])
        ends.sort()                                     # end labels: keep >= 14px apart (no collisions)
        for k in range(1, len(ends)):
            ends[k][0] = max(ends[k][0], ends[k - 1][0] + 14)
        for yy, xx, txt in ends:
            out.append('<text x="%.1f" y="%.1f">%s</text>' % (xx, yy, _esc(txt)))

    stacked(0, "A · รายได้จากการขายแยกส่วนงาน (ล้านบาท) — product mix", "rev")
    stacked(1, "B · กำไรขั้นต้นแยกส่วนงาน (ล้านบาท) — GP mix", "gp")
    lines(2, "C · อัตรากำไรขั้นต้น (GPM) แยกส่วนงาน — เส้นประ = ทั้งบริษัท")
    yb = 3 * (PH + top) + 6
    for i, c in enumerate(cols):
        out.append('<text x="%.1f" y="%d" text-anchor="middle">%s</text>' % (x0(i) + bw / 2, yb, _esc(c["label"].split(" ")[0])))
    lx = left
    for s in segs:
        out.append('<rect x="%d" y="%d" width="12" height="12" rx="2" fill="var(--series-%d)"/><text x="%d" y="%d">%s</text>' % (
            lx, yb + 14, s["slot"], lx + 16, yb + 24, _esc(s["name"])))
        lx += 130
    out.append("</svg>")
    out.append('<figcaption style="font-size:.85em;color:var(--text-secondary)">ที่มา: หมายเหตุข้อมูลทางการเงินจำแนกตามส่วนงาน + งบกำไรขาดทุน (Tier 1); '
               'ปีบัญชีเม.ย.–มี.ค.; TTM = 4 ไตรมาสล่าสุด; ตารางด้านบนคือข้อมูลชุดเดียวกัน</figcaption></figure>')
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ticker")
    ap.add_argument("--svg")
    a = ap.parse_args(argv)
    t = a.ticker.upper()
    fin = json.loads((WORK / t / "report" / ("%s_financials.json" % t)).read_text(encoding="utf-8"))
    h = history(fin, t)
    print(table_md(h))
    if a.svg:
        Path(a.svg).write_text("<!doctype html><meta charset=utf-8><body>" + svg(h, t), encoding="utf-8")
        print("-> %s" % a.svg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
