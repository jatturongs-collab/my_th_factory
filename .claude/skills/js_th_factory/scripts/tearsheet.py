r"""tearsheet.py - one-page financial tearsheet (HTML, A3 landscape) for a FACTORY stock. Add-on to the 10-tab
finance sheet (build_finance_sheet), not a replacement.

    python -X utf8 tearsheet.py TMW                    # latest quarter in financials.json
    python -X utf8 tearsheet.py TMW --quarter Q2-2569  # -> work\TMW\report\TMW_tearsheet_Q2-2569-v<N>.html

Input: work\<T>\report\<T>_financials.json from extract_fs_lake.py only (memory.md L23: never a hospital extractor),
plus company name / industry / last-FY DPS from <T>_assumptions.json. Every number is a fact from that json or
arithmetic on facts (formulas in the footer); each bar / point / cell carries its source in a hover tooltip.
Nothing is estimated: a missing fact shows N/A and goes on the gap list (printed + shown on the page) - the owner
decides what to do about it (memory.md L7). No fair value, target or signal (L20, L24).

Periods are the company's fiscal quarters via fiscal.py (TMW: Q1 = Apr-Jun), shown with month ranges (L17).
Charts are inline SVG built here (no JS library, works offline, prints as vectors).

Layout (top to bottom): header · S1 three tables (P&L, margins, key balance items) · S2 16-quarter bars ·
S3 seasonality by fiscal quarter, 4 fiscal years · S4 margins, operating profit / %OPM, finance cost / ETR ·
S5 business drivers (segments, segment GP%, inventory / receivables / DIO, domestic vs export; backlog and customer
advances when the stock has them) · S6 last 3 fiscal years + YTD · S7 EPS / DPS, quarterly EPS vs interim DPS,
revenue share by quarter · footer (sources, formulas, gaps, data-quality flags).
"""
import argparse, html, json, math, re, sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fiscal  # noqa: E402
import quarter_sources as QS  # noqa: E402
import tiers  # noqa: E402

JS = json.loads((HERE.parent / "js_config.json").read_text(encoding="utf-8"))
WORK = Path(JS["work_root"])
FACTORY_EXTRACTOR = "extract_fs_lake.py"

NAVY, BLUE, LBLUE, ORANGE, GREY, MUSTARD = "#2B547E", "#5B9BD5", "#9DC3E6", "#ED7D31", "#A5A5A5", "#FFC000"
GREEN, RED, HEADER = "#2E9E5B", "#C0392B", "#1B365D"
YEAR_COLORS = [GREY, LBLUE, NAVY, MUSTARD]            # oldest -> current fiscal year (S3)
SEG_COLORS = [LBLUE, ORANGE, GREY, MUSTARD, NAVY]
EXPENSE = {"cogs", "selling", "admin", "fin_cost"}    # shown as positive amounts

# S1 table 3 + S5: items a factory may disclose. Missing in financials.json = N/A + gap (TRT has advances / backlog).
BALANCE_ROWS = [("cust_adv", "เงินรับล่วงหน้าจากลูกค้า"), ("inventory", "สินค้าคงเหลือ"), ("receivables", "ลูกหนี้การค้า"),
                ("payables", "เจ้าหนี้การค้า"), ("cash", "เงินสดและรายการเทียบเท่า"), ("backlog", "Backlog (Oppday, Tier 2)")]
TIER2_KEYS = {"backlog"}
SHARE_LABEL_MIN = 0.10      # % of revenue printed inside a segment bar only from this share up (TMW molds ~2% stay unlabelled)


class Stop(Exception):
    pass


# ------------------------------------------------------------------ periods
def qkey(ce, q):
    return "%dQ%d" % (ce, q)


def key_label(key):
    """json key -> company label (Q2-2569 / FY-2568 / 6M-2569)"""
    return fiscal.from_key(key)


def short_q(key):
    """2026Q2 -> 'Q2/69' (axis); the month range is in the header and in every tooltip"""
    lab = key_label(key)
    return "%s/%s" % (lab[:2], lab[-2:])


def quarters_back(ce, q, n):
    """n fiscal-quarter keys ending at (ce, q), oldest first"""
    out = []
    i = ce * 4 + q - 1
    for j in range(i - n + 1, i + 1):
        out.append(qkey(j // 4, j % 4 + 1))
    return out


def ytd_key(ce, q):
    return qkey(ce, 1) if q == 1 else ("FY%d" % ce if q == 4 else "%dM%d" % (3 * q, ce))


# ------------------------------------------------------------------ facts + gaps
class Data:
    """fact accessor that records every requested-but-missing fact as a gap (item, period)"""

    def __init__(self, fin, ticker):
        self.f, self.t = fin["facts"], ticker
        self.gaps = {}                       # item label -> [period labels]

    def raw(self, key, per):
        x = self.f.get("C|%s|%s" % (key, per))
        return (None, None) if x is None else (x["v"], x["src"])

    def get(self, key, per, label=None, gap=True):
        v, s = self.raw(key, per)
        if v is not None and key in EXPENSE:
            v = abs(v)
        if v is None and gap:
            self.gap(label or key, per)
        return v, s

    def gap(self, label, per):
        lst = self.gaps.setdefault(label, [])
        d = per if not re.match(r"^(\d{4}Q\d|FY\d{4}|[369]M\d{4})$", per) else fiscal.display(self.t, key_label(per))
        if d not in lst:
            lst.append(d)

    # derived lines (formulas in the footer)
    def line(self, item, per, gap=True):
        """value, src for a P&L item or ratio. item in rev cogs gp sga op np fin tax_rate gpm sga_pct opm npm"""
        g = lambda k, lab: self.get(k, per, lab, gap)
        if item == "rev":
            return g("rev_sales", "รายได้จากการขาย")
        if item == "cogs":
            return g("cogs", "ต้นทุนขาย")
        if item == "op":
            return g("op_profit", "กำไรจากการดำเนินงาน")
        if item == "np":
            return g("np", "กำไรสุทธิ")
        if item == "fin":
            return g("fin_cost", "ต้นทุนทางการเงิน")
        if item == "sga":
            (a, sa), (b, sb) = self.get("selling", per, "ค่าใช้จ่ายในการขาย", gap), self.get("admin", per, "ค่าใช้จ่ายในการบริหาร", gap)
            return (None if a is None or b is None else a + b), "selling + admin: %s; %s" % (sa, sb)
        if item == "gp":
            (r, sr), (c, sc) = self.line("rev", per, gap), self.line("cogs", per, gap)
            return (None if r is None or c is None else r - c), "rev_sales − cogs: %s; %s" % (sr, sc)
        if item == "tax_rate":
            (t, st), (p, sp) = self.get("tax", per, "ภาษีเงินได้", gap), self.get("pbt", per, "กำไรก่อนภาษี", gap)
            return ratio(-t if t is not None else None, p), "−tax / pbt: %s; %s" % (st, sp)
        if item == "ebit":                       # before interest and tax: BOI tax relief and interest drop out
            (p, sp), (f, sf) = self.get("pbt", per, "กำไรก่อนภาษี", gap), self.get("fin_cost", per, "ต้นทุนทางการเงิน", gap)
            return (None if p is None or f is None else p + f), "pbt + finance cost: %s; %s" % (sp, sf)
        if item == "core_op":                    # GP − SG&A: also leaves out other income (FX, one-off gains)
            (g, sg), (s, ss) = self.line("gp", per, gap), self.line("sga", per, gap)
            return (None if g is None or s is None else g - s), "gp − sga: %s; %s" % (sg, ss)
        if item.startswith("seggpm:"):          # segment GP% (owner 3 Dec 2569, TRT domestic vs export)
            sk = item.split(":", 1)[1]
            (g, sg), (r, sr) = self.get(sk + "_gp", per, None, gap=False), self.get(sk + "_rev", per, None, gap=False)
            return ratio(g, r), "%s_gp / %s_rev: %s; %s" % (sk, sk, sg, sr)
        base = {"gpm": "gp", "sga_pct": "sga", "opm": "op", "npm": "np", "ebit_m": "ebit", "core_op_m": "core_op"}[item]
        (n, sn), (r, sr) = self.line(base, per, gap), self.line("rev", per, gap)
        return ratio(n, r), "%s / rev_sales: %s; %s" % (base, sn, sr)


def ratio(a, b):
    if a is None or b in (None, 0):
        return None
    return a / b


def chg(cur, prev):
    """% change; n/m when the base is not positive"""
    if cur is None or prev is None:
        return None
    if prev <= 0:
        return "n/m"
    return cur / prev - 1


# ------------------------------------------------------------------ number formats
def f_amt(v, d=0):
    if v is None:
        return "N/A"
    return ("{:,.%df}" % d).format(v)


def f_pct(v, d=1):
    if v is None:
        return "N/A"
    if v == "n/m":
        return "n/m"
    return ("{:.%df}%%" % d).format(v * 100)


def f_eps(v):
    return "N/A" if v is None else "{:,.2f}".format(v)


def nice_ticks(lo, hi, n=4):
    """round axis ticks covering [lo, hi] (always includes 0 when lo<=0<=hi)"""
    if hi == lo:
        hi = lo + 1
    raw = (hi - lo) / n
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    a = math.floor(lo / step) * step
    b = math.ceil(hi / step) * step
    ticks, x = [], a
    while x <= b + step * 1e-9:
        ticks.append(round(x, 10))
        x += step
    return ticks


# ------------------------------------------------------------------ label placement (no overlap)
def text_w(s, size):
    return 0.56 * size * len(s) + 2


class Placer:
    """greedy: a label goes to the first candidate spot that does not hit an earlier label or leave the plot"""

    def __init__(self, box):
        self.box, self.rects = box, []

    @staticmethod
    def hit(a, b):
        return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])

    def try_place(self, cx, ys, w, h):
        """cx centre, ys candidate baselines; returns the baseline used or None"""
        x0, y0, x1, y1 = self.box
        for y in ys:
            r = (cx - w / 2, y - h, cx + w / 2, y + 1)
            if r[0] < x0 - 2 or r[2] > x1 + 2 or r[1] < y0 - 2 or r[3] > y1 + 2:
                continue
            if any(self.hit(r, o) for o in self.rects):
                continue
            self.rects.append(r)
            return y
        return None

    def block(self, rect):
        self.rects.append(rect)


# ------------------------------------------------------------------ SVG charts
def esc(s):
    return html.escape(str(s), quote=True)


def chart(cats, series, w=372, h=200, lfmt=None, rfmt=None, cat_tips=None, label_size=8):
    """series: dicts name, kind ('bar'|'stack'|'line'), vals, srcs, color, axis ('l'|'r'), fmt, labels (bool), dash.
    cats may contain '\n' (two-line axis labels). cat_tips = full period names for tooltips."""
    lfmt, rfmt = lfmt or (lambda v: f_amt(v)), rfmt or (lambda v: f_pct(v, 0))
    has_r = any(s.get("axis") == "r" for s in series)
    two = any("\n" in c for c in cats)
    ml, mr, mt, mb = 38, (38 if has_r else 8), 12, (34 if two else 22) + 14
    pw, ph = w - ml - mr, h - mt - mb
    n = len(cats)
    band = pw / max(n, 1)
    cat_tips = cat_tips or cats

    def dom(axis):
        vals = [0.0]
        stack_pos, stack_neg = [0.0] * n, [0.0] * n
        for s in series:
            if s.get("axis", "l") != axis:
                continue
            for i, v in enumerate(s["vals"]):
                if v is None:
                    continue
                if s["kind"] == "stack":
                    if v >= 0:
                        stack_pos[i] += v
                    else:
                        stack_neg[i] += v
                else:
                    vals.append(v)
        vals += stack_pos + stack_neg
        lo, hi = min(vals), max(vals)
        if lo == hi:
            hi = lo + 1
        span = hi - lo
        return lo - (0.08 * span if lo < 0 else 0), hi + 0.16 * span

    out = ['<svg viewBox="0 0 %d %d" width="100%%" class="ch" xmlns="http://www.w3.org/2000/svg">' % (w, h)]
    scales = {}
    for axis in ("l", "r") if has_r else ("l",):
        lo, hi = dom(axis)
        t = nice_ticks(lo, hi)
        scales[axis] = (t[0], t[-1], t)
    y_of = lambda axis, v: mt + ph - (v - scales[axis][0]) / (scales[axis][1] - scales[axis][0]) * ph
    # grid + axes
    for v in scales["l"][2]:
        y = y_of("l", v)
        out.append('<line x1="%.1f" x2="%.1f" y1="%.1f" y2="%.1f" stroke="%s" stroke-width="%s"/>'
                   % (ml, ml + pw, y, y, "#888" if v == 0 else "#e4e4e4", 0.8 if v == 0 else 0.6))
        out.append('<text x="%.1f" y="%.1f" class="ax" text-anchor="end">%s</text>' % (ml - 3, y + 3, esc(lfmt(v))))
    if has_r:
        for v in scales["r"][2]:
            out.append('<text x="%.1f" y="%.1f" class="ax">%s</text>' % (ml + pw + 3, y_of("r", v) + 3, esc(rfmt(v))))
    for i, c in enumerate(cats):
        cx = ml + band * (i + 0.5)
        lines = c.split("\n")
        out.append('<text x="%.1f" y="%.1f" class="ax" text-anchor="middle">%s</text>' % (
            cx, mt + ph + 11, "".join('<tspan x="%.1f" dy="%s">%s</tspan>' % (cx, "0" if k == 0 else "1.1em", esc(l))
                                      for k, l in enumerate(lines))))
    place = Placer((ml, mt - 10, ml + pw, mt + ph))
    bars = [s for s in series if s["kind"] == "bar"]
    stacks = [s for s in series if s["kind"] == "stack"]
    groups = len(bars) + (1 if stacks else 0)
    gw = band * (0.74 if groups > 1 else 0.6)
    bw = gw / max(groups, 1)
    labels_later = []

    def bar_label(cx, top, bottom, v, fmt, s, neg):
        txt = fmt(v)
        tw = text_w(txt, label_size)
        if tw <= bw * 1.25 + 2:
            ys = [bottom + label_size + 1] if neg else [top - 2, top - 2 - label_size]
            y = place.try_place(cx, ys, tw, label_size)
            if y is not None:
                labels_later.append('<text x="%.1f" y="%.1f" class="lb" text-anchor="middle">%s</text>' % (cx, y, esc(txt)))
        else:                                   # narrow bar: vertical label above the bar
            y = (bottom + 2) if neg else (top - 2)
            rect = (cx - label_size / 2, y - tw, cx + label_size / 2, y) if not neg else (cx - label_size / 2, y, cx + label_size / 2, y + tw)
            if not any(place.hit(rect, o) for o in place.rects) and rect[1] >= mt - 12:
                place.block(rect)
                anchor = "start" if not neg else "end"
                labels_later.append('<text transform="translate(%.1f %.1f) rotate(-90)" class="lb" text-anchor="%s" dy="0.32em">%s</text>'
                                    % (cx, y, anchor, esc(txt)))

    # stacked bars (one column per category)
    if stacks:
        gi = len(bars)
        for i in range(n):
            cx0 = ml + band * (i + 0.5) - gw / 2 + bw * gi
            pos = neg = 0.0
            tot, any_v = 0.0, False
            for s in stacks:
                v = s["vals"][i]
                if v is None:
                    continue
                any_v = True
                base = pos if v >= 0 else neg
                y1, y2 = y_of("l", base), y_of("l", base + v)
                out.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s"><title>%s</title></rect>'
                           % (cx0, min(y1, y2), bw, abs(y2 - y1), s["color"], esc(tip(s, i, cat_tips[i], v))))
                iv = s["inner_vals"][i] if s.get("inner_vals") else (v if s.get("inner") else None)
                if iv is not None:
                    txt = (s.get("inner_fmt") or s.get("fmt", lfmt))(iv)
                    tw, hh = text_w(txt, label_size - 1), abs(y2 - y1)
                    if hh > label_size + 3 and tw < bw:
                        out.append('<text x="%.1f" y="%.1f" class="lb in" text-anchor="middle">%s</text>'
                                   % (cx0 + bw / 2, (y1 + y2) / 2 + 3, esc(txt)))
                    elif hh > tw + 2 and bw > label_size - 1:
                        out.append('<text transform="translate(%.1f %.1f) rotate(-90)" class="lb in" text-anchor="middle" dy="0.35em">%s</text>'
                                   % (cx0 + bw / 2, (y1 + y2) / 2, esc(txt)))
                if v >= 0:
                    pos += v
                else:
                    neg += v
                tot += v
            if any_v and stacks[0].get("total_label", True):
                bar_label(cx0 + bw / 2, y_of("l", pos), y_of("l", 0), tot, stacks[0].get("fmt", lfmt), stacks[0], False)
            elif not any_v and not stacks[0].get("no_na"):
                out.append('<text x="%.1f" y="%.1f" class="na" text-anchor="middle">N/A</text>' % (cx0 + bw / 2, y_of("l", 0) - 3))
    for gi, s in enumerate(bars):
        fmt = s.get("fmt", lfmt)
        for i, v in enumerate(s["vals"]):
            cx0 = ml + band * (i + 0.5) - gw / 2 + bw * gi
            if v is None:
                if not s.get("no_na"):
                    out.append('<text x="%.1f" y="%.1f" class="na" text-anchor="middle" transform="rotate(-90 %.1f %.1f)">N/A</text>'
                               % (cx0 + bw / 2, y_of(s.get("axis", "l"), 0) - 3, cx0 + bw / 2, y_of(s.get("axis", "l"), 0) - 3)
                               if bw < 14 else
                               '<text x="%.1f" y="%.1f" class="na" text-anchor="middle">N/A</text>' % (cx0 + bw / 2, y_of(s.get("axis", "l"), 0) - 3))
                continue
            ax = s.get("axis", "l")
            y0, y1 = y_of(ax, 0), y_of(ax, v)
            out.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s"><title>%s</title></rect>'
                       % (cx0 + 0.6, min(y0, y1), max(bw - 1.2, 0.8), max(abs(y1 - y0), 0.6), s["color"], esc(tip(s, i, cat_tips[i], v))))
            if s.get("labels", True):
                bar_label(cx0 + bw / 2, min(y0, y1), max(y0, y1), v, fmt, s, v < 0)
    # lines last so their labels avoid the bar labels already placed
    for s in series:
        if s["kind"] != "line":
            continue
        ax, fmt = s.get("axis", "l"), s.get("fmt", rfmt if s.get("axis") == "r" else lfmt)
        pts = [(ml + band * (i + 0.5), None if v is None else y_of(ax, v), v) for i, v in enumerate(s["vals"])]
        seg, path = [], []
        for x, y, v in pts:
            if y is None:
                if len(seg) > 1:
                    path.append(seg)
                seg = []
            else:
                seg.append((x, y))
        if len(seg) > 1:
            path.append(seg)
        dash = ' stroke-dasharray="4 3"' if s.get("dash") else ""
        for sg in path:
            out.append('<polyline fill="none" stroke="%s" stroke-width="1.8"%s points="%s"/>'
                       % (s["color"], dash, " ".join("%.1f,%.1f" % p for p in sg)))
        for i, (x, y, v) in enumerate(pts):
            if y is None:
                continue
            out.append('<circle cx="%.1f" cy="%.1f" r="2.2" fill="%s"><title>%s</title></circle>' % (x, y, s["color"], esc(tip(s, i, cat_tips[i], v))))
            place.block((x - 2.5, y - 2.5, x + 2.5, y + 2.5))
        if s.get("labels", True):
            for i, (x, y, v) in enumerate(pts):
                if y is None:
                    continue
                txt = fmt(v)
                tw = text_w(txt, label_size)
                yy = place.try_place(x, [y - 4, y + label_size + 4, y - 4 - label_size, y + 2 * label_size + 4], tw, label_size)
                if yy is not None:
                    labels_later.append('<text x="%.1f" y="%.1f" class="lb" text-anchor="middle" fill="%s">%s</text>'
                                        % (x, yy, s.get("label_color", "#333"), esc(txt)))
    out += labels_later
    # legend
    lx, ly = ml, h - 5
    for s in series:
        if s.get("legend") is False:
            continue
        if s["kind"] == "line":
            out.append('<line x1="%.1f" x2="%.1f" y1="%.1f" y2="%.1f" stroke="%s" stroke-width="2"%s/>'
                       % (lx, lx + 12, ly - 3, ly - 3, s["color"], ' stroke-dasharray="3 2"' if s.get("dash") else ""))
        else:
            out.append('<rect x="%.1f" y="%.1f" width="9" height="7" fill="%s"/>' % (lx + 1, ly - 7, s["color"]))
        name = s["name"] + (" (แกนขวา)" if s.get("axis") == "r" and any(t.get("axis", "l") == "l" for t in series) else "")
        out.append('<text x="%.1f" y="%.1f" class="lg">%s</text>' % (lx + 15, ly, esc(name)))
        lx += 22 + text_w(name, 8)
    out.append("</svg>")
    return "".join(out)


def tip(s, i, cat, v):
    """hover text: series · period: value — source file:line"""
    fmt = s.get("tipfmt") or s.get("fmt") or (lambda x: f_amt(x, 2))
    srcs = s.get("srcs")
    src = srcs[i] if srcs and i < len(srcs) and srcs[i] else ""
    return "%s · %s: %s%s" % (s["name"], cat, fmt(v), (" — " + src) if src else "")


def pie(parts, w=372, h=200):
    """parts: [(label, share 0..1, color, tooltip)]"""
    cx, cy, r = w * 0.36, h / 2, min(w, h) * 0.38
    out = ['<svg viewBox="0 0 %d %d" width="100%%" class="ch" xmlns="http://www.w3.org/2000/svg">' % (w, h)]
    a = -math.pi / 2
    tot = sum(p[1] for p in parts) or 1
    for k, (lab, sh, col, tp) in enumerate(parts):
        b = a + 2 * math.pi * sh / tot
        x1, y1, x2, y2 = cx + r * math.cos(a), cy + r * math.sin(a), cx + r * math.cos(b), cy + r * math.sin(b)
        large = 1 if b - a > math.pi else 0
        out.append('<path d="M%.1f %.1f L%.1f %.1f A%.1f %.1f 0 %d 1 %.1f %.1f Z" fill="%s" stroke="#fff"><title>%s</title></path>'
                   % (cx, cy, x1, y1, r, r, large, x2, y2, col, esc(tp)))
        m = (a + b) / 2
        out.append('<text x="%.1f" y="%.1f" class="pl" text-anchor="middle">%s</text>'
                   % (cx + r * 0.62 * math.cos(m), cy + r * 0.62 * math.sin(m) + 3, esc("%s %s" % (lab, f_pct(sh / tot, 0)))))
        out.append('<rect x="%.1f" y="%.1f" width="9" height="9" fill="%s"/><text x="%.1f" y="%.1f" class="lg">%s</text>'
                   % (w * 0.72, 30 + k * 16, col, w * 0.72 + 13, 38 + k * 16, esc(tp.split(":")[0])))
        a = b
    out.append("</svg>")
    return "".join(out)


# ------------------------------------------------------------------ series helpers
def ser(D, item, pers, name, kind, color, **kw):
    """series for a P&L item / ratio over period keys; src per point goes into the tooltip"""
    vals, srcs = [], []
    gl = kw.pop("gap_label", None) or item
    for p in pers:
        if p is None:
            vals.append(None)
            srcs.append(None)
            continue
        v, s = D.line(item, p) if item in LINE_ITEMS or item.startswith("seggpm:") else D.get(item, p, gl)
        vals.append(v)
        srcs.append(s)
    return dict(name=name, kind=kind, vals=vals, srcs=srcs, color=color, **kw)


LINE_ITEMS = {"rev", "cogs", "gp", "sga", "op", "np", "fin", "tax_rate", "gpm", "sga_pct", "opm", "npm",
              "ebit", "ebit_m", "core_op", "core_op_m"}


def rolling_avg(vals, n=4):
    """average of the last n quarters (None until n consecutive values exist)"""
    out = []
    for i in range(len(vals)):
        w = vals[max(0, i - n + 1):i + 1]
        out.append(sum(w) / n if len(w) == n and all(v is not None for v in w) else None)
    return out


def gp_share(D, segs, pers):
    """per segment: share of total segment gross profit per period (None when any segment GP is missing)"""
    out = {sk: [] for sk in segs}
    for p in pers:
        g = {sk: D.get(sk + "_gp", p, gap=False)[0] for sk in segs}
        tot = sum(v for v in g.values() if v is not None)
        ok = all(v is not None for v in g.values()) and tot > 0
        for sk in segs:
            out[sk].append(g[sk] / tot if ok else None)
    return out


# ------------------------------------------------------------------ the page
def build(ticker, quarter=None, fin=None, assumptions=None, today=None):
    """-> (html, gaps dict, meta). fin/assumptions injectable for tests."""
    ticker = ticker.upper()
    rdir = WORK / ticker / "report"
    if fin is None:
        p = rdir / ("%s_financials.json" % ticker)
        if not p.is_file():
            raise Stop("ไม่มี %s — รัน extract_fs_lake.py ก่อน" % p)
        fin = json.loads(p.read_text(encoding="utf-8"))
    if fin.get("extractor") != FACTORY_EXTRACTOR:
        raise Stop("financials.json ของ %s ไม่ได้มาจาก %s (extractor=%r) — tearsheet ใช้กับหุ้นโรงงานเท่านั้น (memory.md L23)"
                   % (ticker, FACTORY_EXTRACTOR, fin.get("extractor")))
    import leading_htech, notes_extra                  # customer advances from the notes (owner 3 Dec 2569, TRT)
    fdir = leading_htech.folder(ticker).parent.parent / "filings"
    if fdir.is_dir():
        notes_extra.apply(fin, fdir)
    import backlog                                     # order backlog by quarter-end, Tier 2 (owner 3 Dec 2569)
    backlog.apply(fin, rdir, ticker)
    if assumptions is None:
        ap = rdir / ("%s_assumptions.json" % ticker)
        assumptions = json.loads(ap.read_text(encoding="utf-8")) if ap.is_file() else {}
        import dividends_factsheet                     # DPS from the factsheet XD table (owner 2 Dec 2569)
        dividends_factsheet.apply(fin, assumptions, rdir, ticker)
    today = today or date.today()
    qkeys = sorted(fin.get("quarters") or [])
    if not qkeys:
        raise Stop("financials.json ไม่มีรายการไตรมาส")
    qt = QS.parse_quarter(quarter or qkeys[-1])
    ce, q = qt["ce"], qt["q"]
    cur, py, ytd, ytd_py, fy_prev = qkey(ce, q), qkey(ce - 1, q), ytd_key(ce, q), ytd_key(ce - 1, q), "FY%d" % (ce - 1)
    D = Data(fin, ticker)
    disp = lambda k: fiscal.display(ticker, key_label(k))
    tipc = lambda keys: [disp(k) for k in keys]

    # ---- S1 tables
    pl_rows = [("rev", "Revenue (รายได้จากการขาย)"), ("cogs", "COGS"), ("sga", "SG&A"), ("op", "Operating profit"),
               ("np", "Net income")]
    t1 = []
    for item, lab in pl_rows:
        vals = [D.line(item, k) for k in (cur, py, ytd, ytd_py)]
        t1.append((lab, vals, chg(vals[0][0], vals[1][0]), chg(vals[2][0], vals[3][0])))
    m_rows = [("gpm", "%GPM"), ("sga_pct", "%SG&A"), ("opm", "%OPM"), ("npm", "%NPM"), ("tax_rate", "Tax rate (ETR)")]
    seg_m = [("seggpm:" + sk, "%GPM " + re.sub(r"^ส่วนงาน(ผลิตและจำหน่าย)?", "", nm).strip())
             for sk, nm in sorted((fin.get("segments") or {}).items()) if "ตัดบัญชี" not in nm]
    m_rows = m_rows[:1] + seg_m + m_rows[1:]
    t2 = [(lab, [D.line(item, k) for k in (cur, py, fy_prev)]) for item, lab in m_rows]
    t3 = []
    for key, lab in BALANCE_ROWS:
        a, b = D.get(key, cur, lab), D.get(key, fy_prev, lab)
        t3.append((lab, a, b, chg(a[0], b[0]), key in TIER2_KEYS))

    # ---- S2 16 quarters
    q16 = quarters_back(ce, q, 16)
    xq, tq = [short_q(k) for k in q16], tipc(q16)
    s2 = [("REVENUE", [ser(D, "rev", q16, "Revenue", "bar", NAVY)]),
          ("COGS", [ser(D, "cogs", q16, "COGS", "bar", NAVY)]),
          ("SG&A", [ser(D, "sga", q16, "SG&A", "bar", NAVY)]),
          ("NET PROFIT", [ser(D, "np", q16, "Net profit", "bar", NAVY)])]

    # ---- S3 seasonality: 4 fiscal years, Q1..Q4 of each (future quarters of the current FY are not gaps)
    fys = [ce - 3, ce - 2, ce - 1, ce]
    qcats = []
    for k in range(1, 5):
        s, e = fiscal.quarter_window(ticker, k, ce + fiscal.BE)
        qcats.append("Q%d\n%s–%s" % (k, fiscal.TH_ABBR[s.month - 1], fiscal.TH_ABBR[e.month - 1]))
    s3 = []
    for item, title in (("rev", "REVENUE by quarter"), ("cogs", "COGS by quarter"), ("sga", "SG&A by quarter"), ("np", "NET PROFIT by quarter")):
        ss = []
        for j, y in enumerate(fys):
            pers = [qkey(y, k) if (y, k) <= (ce, q) else None for k in range(1, 5)]
            sr = ser(D, item, pers, "FY%d" % (y + fiscal.BE), "bar", YEAR_COLORS[j], labels=True)
            sr["no_na"] = y == ce
            ss.append(sr)
        s3.append((title, ss))

    # ---- S4
    s4a = [ser(D, "gpm", q16, "%GPM", "line", GREEN, fmt=f_pct, labels=True),
           ser(D, "sga_pct", q16, "%SG&A", "line", ORANGE, fmt=f_pct),
           ser(D, "npm", q16, "%NPM", "line", NAVY, fmt=f_pct)]
    # own chart: %GPM total vs each segment, 16 quarters (owner 3 Dec 2569, TRT domestic vs export)
    s4s = [ser(D, "gpm", q16, "%GPM รวม", "line", GREEN, fmt=f_pct, labels=True)]
    seg_cols = [LBLUE, ORANGE, GREY]
    for j, (sk, nm) in enumerate(sorted((fin.get("segments") or {}).items())):
        if "ตัดบัญชี" not in nm:
            s4s.append(ser(D, "seggpm:" + sk, q16, "%GPM " + re.sub(r"^ส่วนงาน(ผลิตและจำหน่าย)?", "", nm).strip(),
                           "line", seg_cols[j % len(seg_cols)], fmt=f_pct, labels=True))
    s4b = [ser(D, "op", q16, "Operating profit", "bar", ORANGE), ser(D, "opm", q16, "%OPM", "line", HEADER, axis="r", fmt=f_pct)]
    s4c = [ser(D, "fin", q16, "Finance cost", "bar", GREY, fmt=lambda v: f_amt(v, 1)),
           ser(D, "tax_rate", q16, "Tax rate (ETR)", "line", RED, axis="r", fmt=f_pct)]

    # ---- S5 drivers
    segs = fin.get("segments") or {}
    short = lambda nm: re.sub(r"^ส่วนงาน(ผลิตและจำหน่าย)?", "", nm).strip() or nm
    s5a, s5b = [], []
    for j, (sk, nm) in enumerate(sorted(segs.items())):
        vals, gps, rss, gss = [], [], [], []
        for k in q16:
            r, rs = D.get(sk + "_rev", k, "รายได้ส่วนงาน " + short(nm))
            g, gs = D.get(sk + "_gp", k, "กำไรขั้นต้นส่วนงาน " + short(nm))
            vals.append(r)
            gps.append(ratio(g, r))
            rss.append(rs)
            gss.append("%s ÷ %s" % (gs, rs))
        col = SEG_COLORS[j % len(SEG_COLORS)]
        rev_tot = [D.line("rev", k, gap=False)[0] for k in q16]
        share = [ratio(r, t) for r, t in zip(vals, rev_tot)]
        s5a.append(dict(name=short(nm), kind="stack", vals=vals, srcs=rss, color=col, fmt=f_amt,
                        inner_vals=[x if x is not None and x >= SHARE_LABEL_MIN else None for x in share],
                        inner_fmt=lambda v: f_pct(v, 0)))
        s5b.append(dict(name="GP% " + short(nm), kind="line", vals=gps, srcs=gss, color=col, fmt=f_pct))
    if not segs:
        D.gap("ข้อมูลส่วนงาน (segments)", "ทุกงวด")
    inv_parts = [("inv_rm", "วัตถุดิบ", LBLUE), ("inv_wip", "งานระหว่างทำ", BLUE), ("inv_fg", "สินค้าสำเร็จรูป", NAVY),
                 ("inv_transit", "ระหว่างทาง", GREY)]
    s5c = []
    for key, nm, col in inv_parts:
        got = [D.get(key, k, "สินค้าคงเหลือ " + nm) for k in q16]
        if any(v is not None for v, _ in got):
            s5c.append(dict(name=nm, kind="stack", vals=[v for v, _ in got], srcs=[x for _, x in got], color=col, fmt=f_amt))
    adv = [D.get("cust_adv", k, "เงินรับล่วงหน้าจากลูกค้า", gap=False)[0] for k in q16]
    if any(v is not None for v in adv):
        s5c.append(dict(name="เงินรับล่วงหน้า", kind="bar", vals=adv, color=ORANGE, fmt=f_amt))
    s5c.append(ser(D, "receivables", q16, "ลูกหนี้การค้า", "line", MUSTARD, fmt=f_amt, labels=False, gap_label="ลูกหนี้การค้า"))
    dio = []
    for k in q16:
        inv, c = D.get("inventory", k, "สินค้าคงเหลือ")[0], D.line("cogs", k)[0]
        dio.append(None if inv is None or not c else inv / c * 91.25)
    s5c.append(dict(name="DIO (วัน)", kind="line", vals=dio, color=RED, axis="r", fmt=lambda v: "%.0f" % v, dash=True, labels=False))
    # domestic vs export: annual (BOI note) unless quarterly exists
    fy6 = ["FY%d" % y for y in range(ce - 6, ce)]
    dom = [D.get("rev_dom", k, "รายได้ในประเทศ", gap=False)[0] for k in fy6]
    exp = [D.get("rev_exp", k, "รายได้ส่งออก", gap=False)[0] for k in fy6]
    keep = [i for i in range(len(fy6)) if dom[i] is not None or exp[i] is not None]
    if keep:
        fy6 = fy6[keep[0]:]
        dom, exp = dom[keep[0]:], exp[keep[0]:]
        for i, k in enumerate(fy6):
            if dom[i] is None:
                D.gap("รายได้ในประเทศ (หมายเหตุ BOI)", k)
            if exp[i] is None:
                D.gap("รายได้ส่งออก (หมายเหตุ BOI)", k)
    else:
        D.gap("รายได้ในประเทศ / ส่งออก", "ทุกงวด")
    exp_share = [ratio(e, (d or 0) + (e or 0)) if e is not None else None for d, e in zip(dom, exp)]
    s5d = [dict(name="ในประเทศ", kind="stack", vals=dom, color=LBLUE, fmt=f_amt),
           dict(name="ส่งออก", kind="stack", vals=exp, color=ORANGE, fmt=f_amt),
           dict(name="%ส่งออก", kind="line", vals=exp_share, color=NAVY, axis="r", fmt=f_pct)]
    backlog = [D.get("backlog", k, "Backlog (Oppday, Tier 2)", gap=False)[0] for k in q16]
    has_backlog = any(v is not None for v in backlog)
    if not has_backlog:
        D.gap("Backlog (Oppday, Tier 2)", "ไม่มีใน financials.json")
    # backlog chart (Tier 2, owner 3 Dec 2569): stacked by customer group + coverage = backlog / TTM revenue x 12
    s5e = []
    if has_backlog:
        for key, nm, col in (("backlog_gov", "GOV+Local", LBLUE), ("backlog_export", "ส่งออก", ORANGE),
                             ("backlog_other", "บริการ+ไม่ใช่หม้อแปลง", GREY)):
            got = [D.get(key, k, gap=False) for k in q16]
            if any(v is not None for v, _ in got):
                s5e.append(dict(name=nm, kind="stack", vals=[v for v, _ in got], srcs=[x for _, x in got], color=col, fmt=f_amt))
        q19 = quarters_back(ce, q, 19)
        cov = []
        for i, k in enumerate(q16):
            revs = [D.line("rev", x, gap=False)[0] for x in q19[i:i + 4]]
            cov.append(None if backlog[i] is None or None in revs or not sum(revs) else backlog[i] / sum(revs) * 12)
        s5e.append(dict(name="Backlog รวม", kind="line", vals=backlog, color=NAVY, fmt=f_amt))
        s5e.append(dict(name="ครอบคลุม (เดือน)", kind="line", vals=cov, color=RED, axis="r", dash=True,
                        fmt=lambda v: "%.1f" % v, labels=False))

    # ---- S6 annual: last 3 FY + YTD
    ann = ["FY%d" % y for y in (ce - 3, ce - 2, ce - 1)] + ([ytd] if q != 4 else [])
    if q == 4:
        ann = ["FY%d" % y for y in (ce - 2, ce - 1, ce)]
    xa = [disp(k).replace(" (", "\n(") for k in ann]
    s6 = [("REVENUE (annual)", [ser(D, "rev", ann, "Revenue", "bar", LBLUE)]),
          ("COGS / %GPM", [ser(D, "cogs", ann, "COGS", "bar", LBLUE), ser(D, "gpm", ann, "%GPM", "line", GREEN, axis="r", fmt=f_pct)]),
          ("SG&A / %SG&A", [ser(D, "sga", ann, "SG&A", "bar", LBLUE), ser(D, "sga_pct", ann, "%SG&A", "line", GREEN, axis="r", fmt=f_pct)]),
          ("NET PROFIT / %NPM", [ser(D, "np", ann, "Net profit", "bar", LBLUE), ser(D, "npm", ann, "%NPM", "line", GREEN, axis="r", fmt=f_pct)])]

    # ---- S7 dividends
    mk = assumptions.get("market") or {}
    last_full = ce if q == 4 else ce - 1                   # Q4 closes the year: the annual report's tearsheet ends there
    fy5 = ["FY%d" % y for y in range(last_full - 4, last_full + 1)]
    eps_a = [D.get("eps", k, "EPS")[0] for k in fy5]
    # DPS per fiscal year = C|dps|FY<ce> from dividends_factsheet.apply (factsheet XD table, by operation period);
    # without it: assumptions `dps_last_fy` for the newest fiscal year only (dps_note names it); never shifted
    dps_fy = "FY%d" % max(fin.get("years") or [last_full])
    dps_a = []
    for k in fy5:
        v = D.get("dps", k, gap=False)[0]
        if v is None and k == dps_fy and mk.get("dps_last_fy") is not None:
            v = float(mk["dps_last_fy"])
        dps_a.append(v)
        if v is None:
            D.gap("DPS รายปี (ไม่มี XD ใน factsheet / ไม่มี <T>_dividends.json)", k)
    payout = [ratio(d, e) if d is not None and e and e > 0 else None for d, e in zip(dps_a, eps_a)]
    s7a = [dict(name="EPS", kind="bar", vals=eps_a, color=LBLUE, fmt=f_eps),
           dict(name="DPS", kind="bar", vals=dps_a, color=GREEN, fmt=f_eps),
           dict(name="Payout", kind="line", vals=payout, color=ORANGE, axis="r", fmt=f_pct)]
    qcur = [qkey(ce, k) for k in range(1, q + 1)]
    eps_q = [D.get("eps", k, "EPS รายไตรมาส")[0] for k in qcur]
    # interim DPS sits in the quarter its operations end (factsheet XD; none declared = blank, not a gap)
    dps_q = [D.get("dps_interim", k, gap=False)[0] for k in qcur]
    if not any(k.startswith("C|dps|") for k in fin.get("facts", {})):
        for k in qcur:
            D.gap("DPS ระหว่างกาล (interim) รายไตรมาส", k)
    s7b = [dict(name="EPS (ไตรมาส)", kind="bar", vals=eps_q, color=LBLUE, fmt=f_eps),
           dict(name="Interim DPS", kind="bar", vals=dps_q, color=GREEN, fmt=f_eps)]
    # revenue share by fiscal quarter, average over the last 3 complete fiscal years
    full = [y for y in range(last_full, last_full - 7, -1) if all(D.get("rev_sales", qkey(y, k), gap=False)[0] is not None for k in range(1, 5))][:3]
    shares = []
    for k in range(1, 5):
        sh = [D.get("rev_sales", qkey(y, k), gap=False)[0] / sum(D.get("rev_sales", qkey(y, j), gap=False)[0] for j in range(1, 5)) for y in full]
        shares.append(sum(sh) / len(sh) if sh else 0)
    pie_parts = [("Q%d" % k, shares[k - 1], [NAVY, ORANGE, GREY, MUSTARD][k - 1],
                  "%s: เฉลี่ย %s" % (qcats[k - 1].replace("\n", " "), f_pct(shares[k - 1]))) for k in range(1, 5)]
    pie_years = ", ".join("FY%d" % (y + fiscal.BE) for y in sorted(full))

    # ---- render
    comp = assumptions.get("company") or {}
    first_q = q16[0]
    meta = dict(ticker=ticker, quarter=qt["period"], cur=cur, py=py, ytd=ytd, ytd_py=ytd_py, fy_prev=fy_prev, q16=q16,
                annual=ann, fys=fys, pie_years=full)
    fq = ["Q%d = %s–%s" % (k, *(fiscal.TH_ABBR[d.month - 1] for d in fiscal.quarter_window(ticker, k, ce + fiscal.BE))) for k in range(1, 5)]
    head_sub = "%s | %s" % (comp.get("name_th") or ticker, assumptions.get("industry") or "")
    head_meta = ("หน่วย: ล้านบาท (EPS/DPS บาท) | ข้อมูล %s – %s | รอบบัญชีสิ้นสุดเดือน %s: %s | งบเดี่ยว/รวมตามที่บริษัทยื่น | สร้าง %s"
                 % (disp(first_q), disp(cur), fiscal.TH_ABBR[fiscal.fy_end_month(ticker) - 1], ", ".join(fq),
                    "%d %s %d" % (today.day, fiscal.TH_ABBR[today.month - 1], today.year + fiscal.BE)))

    def cell(vs, f=f_amt, d=1):
        v, s = vs
        return '<td title="%s">%s</td>' % (esc(s or "ไม่มีข้อมูล"), esc(f(v, d) if f is f_amt else f(v)))

    def chgcell(c):
        cls = "" if c in (None, "n/m") else (" class=\"pos\"" if c >= 0 else " class=\"neg\"")
        return "<td%s>%s</td>" % (cls, f_pct(c))

    T = []
    T.append('<table class="t"><tr><th>รายการ</th><th>%s</th><th>%s</th><th>%%CHG YoY</th><th>%s</th><th>%s</th><th>%%CHG YTD</th></tr>'
             % tuple(esc(x) for x in (disp(cur), disp(py), disp(ytd), disp(ytd_py))))
    for lab, vals, c1, c2 in t1:
        T.append("<tr><td class=\"k\">%s</td>%s%s%s%s%s%s</tr>" % (esc(lab), cell(vals[0]), cell(vals[1]), chgcell(c1), cell(vals[2]), cell(vals[3]), chgcell(c2)))
    T.append("</table>")
    T2 = ['<table class="t"><tr><th>อัตรากำไร</th><th>%s</th><th>%s</th><th>%s</th></tr>' % tuple(esc(x) for x in (disp(cur), disp(py), disp(fy_prev)))]
    for lab, vals in t2:
        T2.append("<tr><td class=\"k\">%s</td>%s</tr>" % (esc(lab), "".join(cell(v, f_pct) for v in vals)))
    T2.append("</table>")
    T3 = ['<table class="t"><tr><th>งบดุล (ล้านบาท)</th><th>%s</th><th>สิ้นปี %s</th><th>%%CHG</th></tr>' % (esc(disp(cur)), esc(disp(fy_prev)))]
    for lab, a, b, c, t2flag in t3:
        T3.append("<tr><td class=\"k\">%s</td>%s%s%s</tr>" % (esc(lab), cell(a), cell(b), chgcell(c)))
    T3.append("</table>")

    def panel(title, svg, span=1, note=""):
        return '<div class="p s%d"><div class="pt">%s</div>%s%s</div>' % (span, esc(title), svg, ('<div class="pn">%s</div>' % esc(note)) if note else "")

    def C(series, pers, cats, **kw):
        return chart(cats, series, cat_tips=[disp(p) if p else c for p, c in zip(pers, cats)], **kw)

    body = []
    seg_keys = sorted(segs)
    no_seg = bool(fin.get("single_segment")) or not seg_keys    # one segment = no split by product to chart

    def share_series(pers):
        """one labelled line per segment: segment GP ÷ total segment GP (owner 27 Nov 2569)"""
        sh = gp_share(D, seg_keys, pers)
        return [dict(name=short(segs[sk]), kind="line", vals=sh[sk], color=SEG_COLORS[j % len(SEG_COLORS)], fmt=lambda v: f_pct(v, 0),
                     srcs=["%s_gp ÷ รวม GP ส่วนงาน: %s" % (sk, D.raw(sk + "_gp", p)[1]) for p in pers])
                for j, sk in enumerate(seg_keys)]
    # panels shared with the quarterly report (quarterly_factory.finish; owner 27 Nov 2569)
    parts = {
        "summary": '<div class="sec">สรุปผลประกอบการล่าสุด — %s</div>\n<div class="tables">%s%s%s</div>'
                   % (esc(disp(cur)), "".join(T), "".join(T2), "".join(T3)),
        "seg_rev": panel("REVENUE BY SEGMENT (ล้านบาท)", C(s5a, q16, xq, w=752) if s5a else '<div class="nab">N/A — ไม่มีข้อมูลส่วนงาน</div>', span=2),
        "seg_gp": panel("GP% BY SEGMENT / ส่วนแบ่งกำไรขั้นต้นตามสินค้า",
                        C(share_series(q16), q16, xq, lfmt=lambda v: f_pct(v, 0)) if seg_keys else '<div class="nab">N/A</div>',
                        note="กำไรขั้นต้นส่วนงาน ÷ กำไรขั้นต้นรวมทุกส่วนงาน (หมายเหตุส่วนงาน, Tier 1) — ไม่ใช่กำไรสุทธิ "
                             "เพราะงบไม่ได้ปันค่าใช้จ่ายขายและบริหารหรือภาษีลงแต่ละส่วนงาน"),
        "inv": panel("INVENTORY (แท่ง) vs ลูกหนี้การค้า / DIO", C(s5c, q16, xq, rfmt=lambda v: "%.0f" % v),
                     note="เงินรับล่วงหน้าจากลูกค้า: " + ("แสดงเป็นแท่งสีส้ม" if any(v is not None for v in adv) else "N/A (ไม่มีในงบ)")),
    }
    parts["backlog"] = panel("BACKLOG ณ สิ้นไตรมาส (Tier 2: สไลด์ Oppday) / ครอบคลุมกี่เดือน",
                             C(s5e, q16, xq, w=752, rfmt=lambda v: "%.0f" % v), span=2,
                             note="ข้อมูลจากสไลด์บริษัท (Tier 2) ไม่ใช่งบ · deck ล่าสุดที่แสดงวันที่นั้นชนะ · "
                                  "ครอบคลุม = backlog ÷ รายได้จากการขาย 4 ไตรมาสล่าสุด × 12 [คำนวณ]") if s5e else ""
    parts["annual"] = "\n".join(panel(title, C(ss, ann, xa)) for title, ss in s6)
    parts["div"] = panel("DIVIDEND: EPS vs DPS / PAYOUT", C(s7a, fy5, [disp(k).replace(" (", "\n(") for k in fy5], lfmt=f_eps),
                         note="DPS: %s" % (mk.get("dps_note") or "N/A"))
    if no_seg:
        # single-segment company (UTP: 'ดำเนินกิจการในส่วนงานเดียว'): segment charts do not apply - one note, no empty
        # panels (owner 28 Nov 2569); the report md gets the same note instead of the chart pointer
        why = ("บริษัทรายงานส่วนงานเดียว (%s)" % fin["single_segment"]) if fin.get("single_segment") else "ไม่มีหมายเหตุส่วนงานใน financials.json"
        note = ("ไม่แสดงกราฟ REVENUE BY SEGMENT และ GP%% BY SEGMENT: %s — หมายเหตุส่วนงานไม่แยกรายได้หรือกำไรขั้นต้น"
                "ตามสินค้า จึงไม่มีข้อมูลที่ใช้ได้" % why)
        parts["seg_rev"] = panel("ส่วนงาน: ไม่เกี่ยวข้อง", '<div class="nab">%s</div>' % esc(note), span=2)
        parts["seg_gp"] = ""
        parts["seg_md"] = "*(หมายเหตุ: %s)*" % note
    meta["parts"] = parts
    body.append('<div class="hd"><div class="tk">%s</div><div class="hx"><div class="h1">%s</div><div class="h2">%s</div></div></div>'
                % (esc(ticker), esc(head_sub), esc(head_meta)))
    body.append(parts["summary"])
    body.append('<div class="sec">กำไรขาดทุนรายไตรมาส 16 ไตรมาส (ล้านบาท)</div><div class="g">')
    for title, ss in s2:
        body.append(panel(title, C(ss, q16, xq)))
    body.append('</div><div class="sec">เทียบไตรมาสเดียวกันข้ามปี (seasonality) — ไตรมาสตามรอบบัญชีบริษัท</div><div class="g">')
    for title, ss in s3:
        for s in ss:
            s["tipfmt"] = f_amt
        body.append(panel(title, chart(qcats, ss, label_size=7, cat_tips=[c.replace("\n", " ") for c in qcats])))
    body.append('</div><div class="sec">อัตรากำไรและประสิทธิภาพ</div><div class="g">')
    body.append(panel("%GPM / %SG&A / %NPM", C(s4a, q16, xq, w=752, lfmt=lambda v: f_pct(v, 0)), span=2))
    if len(s4s) > 2:                                 # at least two operating segments
        body.append(panel("%GPM รวม vs แยกส่วนงาน", C(s4s, q16, xq, w=752, lfmt=lambda v: f_pct(v, 0)), span=2))
    body.append(panel("OPERATING PROFIT / %OPM", C(s4b, q16, xq, w=752), span=2))
    body.append('</div><div class="sec">ตัวขับเคลื่อนธุรกิจ: %s</div><div class="g">'
                % ("ส่วนงาน, สินค้าคงเหลือ/ลูกหนี้" if not no_seg else "สินค้าคงเหลือ/ลูกหนี้ (ส่วนงานเดียว)"))
    body += [x for x in (parts["seg_rev"], parts["seg_gp"], parts["inv"], parts["backlog"]) if x]
    body.append('</div><div class="sec">ภาพรายปี — 3 ปีบัญชีล่าสุด + YTD</div><div class="g">')
    body.append(parts["annual"])
    body.append('</div><div class="sec">ปันผล ฤดูกาล ต้นทุนการเงินและภาษี</div><div class="g">')
    body.append(parts["div"])
    body.append(panel("%s QUARTERLY: EPS vs INTERIM DPS" % ("FY%d" % (ce + fiscal.BE)), C(s7b, qcur, [disp(k).replace(" (", "\n(") for k in qcur], lfmt=f_eps)))
    body.append(panel("SEASONAL: สัดส่วนรายได้ตามไตรมาส (เฉลี่ย %s)" % pie_years, pie(pie_parts) if full else '<div class="nab">N/A</div>'))
    body.append(panel("FINANCE COST (แท่ง) / EFFECTIVE TAX RATE (เส้น)", C(s4c, q16, xq, lfmt=lambda v: f_amt(v, 1))))
    body.append("</div>")
    flags = fin.get("flags") or []
    body.append(
        '<div class="ft"><b>แหล่งที่มา:</b> %s — %s, extractor %s (%s), ไฟล์งบ %d ฉบับ; ชี้เมาส์ที่ตัวเลข/แท่ง/จุดเพื่อดูไฟล์และบรรทัด. '
        'DPS ปีล่าสุด: %s. ไม่มีตัวเลข Tier 3 ในหน้านี้; ไม่มีมูลค่าเหมาะสม/คำแนะนำ (L20). '
        '<b>สูตร:</b> Revenue = รายได้จากการขาย · GP = Revenue − COGS · SG&A = ค่าใช้จ่ายในการขาย + บริหาร · '
        '%%GPM %%SG&A %%OPM %%NPM = ÷ Revenue · Operating profit = ตามงบ · ETR = ภาษีเงินได้ ÷ กำไรก่อนภาษี · '
        'ส่วนแบ่งกำไรขั้นต้น = GP ส่วนงาน ÷ GP รวมทุกส่วนงาน · %% ในแท่งรายได้ส่วนงาน = รายได้ส่วนงาน ÷ รายได้จากการขาย (แสดงเมื่อ ≥ 10%%) · '
        'DIO = สินค้าคงเหลือ ÷ COGS ไตรมาส × 91.25 ·Payout = DPS ÷ EPS · Q4 = ปี − 9 เดือน (ดู src) · %%CHG ฐานติดลบ = n/m. '
        '<b>ข้อสังเกตคุณภาพข้อมูล:</b> %d รายการใน financials.json (RESTATED? / NOTE TIE / CORE FX) — ดู finance model.</div>'
        % (esc("%s_financials.json" % ticker), esc(tiers.LABEL_TH[tiers.T1]), esc(fin.get("extractor")), esc(fin.get("generated", "")),
           len(fin.get("source_files") or []), esc(mk.get("source") or "N/A"), len(flags)))
    page = TEMPLATE.replace("{{TITLE}}", esc("%s tearsheet %s" % (ticker, qt["period"]))).replace("{{BODY}}", "\n".join(body))
    return page, D.gaps, meta


TEMPLATE = """<!doctype html><html lang="th"><head><meta charset="utf-8"><title>{{TITLE}}</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Sarabun:wght@400;600;700&display=swap" rel="stylesheet">
<style>
@page{size:A3 landscape;margin:6mm}
*{box-sizing:border-box}body{margin:0;background:#f3f4f6;font-family:Sarabun,'Leelawadee UI',Leelawadee,Tahoma,sans-serif;color:#222}
.page{width:1540px;margin:10px auto;background:#fff;padding:10px 12px;transform-origin:top left}
.hd{display:flex;background:#E3E8F2;height:54px}.tk{background:#1B365D;color:#fff;font:700 30px/54px Sarabun,'Leelawadee UI',sans-serif;width:150px;text-align:center}
.hx{padding:5px 10px;overflow:hidden}.h1{font-weight:700;color:#1B365D;font-size:14px;white-space:nowrap}.h2{font-size:10.5px;color:#555;font-style:italic;margin-top:3px}
.sec{background:#2B547E;color:#fff;font-weight:600;font-size:12px;padding:2px 8px;margin:7px 0 4px}
.tables{display:grid;grid-template-columns:1.55fr 1fr 0.95fr;gap:14px;align-items:start}
table.t{border-collapse:collapse;width:100%;font-size:10.5px}table.t th{background:#1B365D;color:#fff;font-weight:600;padding:2px 4px;font-size:9.5px}
table.t td{border:1px solid #d6d9de;padding:1px 5px;text-align:right}table.t td.k{background:#E3E8F2;text-align:left;font-weight:600}
td.pos{background:#d6f0dc}td.neg{background:#f8d7d5}
.g{display:grid;grid-template-columns:repeat(4,1fr);gap:6px}.p{border:1px solid #dde1e6;padding:2px 3px 0}.p.s2{grid-column:span 2}.p.s3{grid-column:span 3}.p.s4{grid-column:span 4}
.pt{text-align:center;font-weight:700;font-size:12px;color:#222}.pn{font-size:9px;color:#666;text-align:center;margin-top:-2px}
.nab{color:#999;text-align:center;padding:70px 0;font-size:13px}
svg.ch{display:block}svg .ax{font-size:8px;fill:#555}svg .lb{font-size:8px;fill:#333}svg .lb.in{fill:#fff;font-size:7px}
svg .lg{font-size:8px;fill:#444}svg .na{font-size:7px;fill:#b00}svg .pl{font-size:9px;fill:#fff;font-weight:600}
svg text{font-family:Sarabun,'Leelawadee UI',Tahoma,sans-serif}
.gp ul{margin:4px 0 0 0;padding-left:16px;font-size:9.5px;line-height:1.35}.gp li{margin-bottom:2px}
.ft{font-size:9px;color:#555;margin-top:6px;line-height:1.4}
@media print{body{background:#fff}.page{margin:0;padding:0}}
</style>
<script>
// fit the page onto one A3 landscape sheet (406 x 285 mm printable at 96 dpi)
function fit(){var p=document.querySelector('.page');p.style.transform='';var W=406*96/25.4,H=285*96/25.4;
var s=Math.min(1,W/p.offsetWidth,H/p.offsetHeight);p.style.transform='scale('+s+')';}
window.addEventListener('beforeprint',fit);window.addEventListener('afterprint',function(){document.querySelector('.page').style.transform='';});
</script></head><body><div class="page">
{{BODY}}
</div></body></html>"""


def embed_css(scope=".ts"):
    """the tearsheet's own rules, prefixed with `scope`, for pages that embed its panels (quarterly report)"""
    css = TEMPLATE.split("<style>", 1)[1].split("</style>", 1)[0]
    out = []
    for rule in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        sel, body = rule[0].strip(), rule[1]
        if sel.startswith("@") or sel in ("*", "body") or sel.startswith(".page") or sel.startswith(".hd") or sel.startswith(".tk"):
            continue
        out.append("%s{%s}" % (",".join("%s %s" % (scope, x.strip()) for x in sel.split(",")), body))
    return "\n".join(out) + "\n%s{font-family:Sarabun,'Leelawadee UI',Tahoma,sans-serif;max-width:1540px}%s .g{grid-template-columns:1fr}%s .p{grid-column:auto}%s .p.s1 svg{max-width:760px;margin:0 auto}%s .g.two{grid-template-columns:repeat(2,1fr)}" % (scope, scope, scope, scope, scope)


def for_stock(stock_dir, ticker, quarter):
    """build from <stock_dir>/report (financials + assumptions) for a report that embeds the panels
    -> {"page", "parts", "css", "gaps", "quarter"}; Stop when the financials are not a factory's"""
    rdir = Path(stock_dir) / "report"
    fp = rdir / ("%s_financials.json" % ticker)
    if not fp.is_file():
        raise Stop("ไม่มี %s" % fp)
    fin = json.loads(fp.read_text(encoding="utf-8"))
    ap = rdir / ("%s_assumptions.json" % ticker)
    asm = json.loads(ap.read_text(encoding="utf-8")) if ap.is_file() else {}
    import dividends_factsheet                         # DPS from the factsheet XD table (owner 2 Dec 2569)
    dividends_factsheet.apply(fin, asm, rdir, ticker)
    page, gaps, meta = build(ticker, quarter, fin=fin, assumptions=asm)
    return {"page": page, "parts": meta["parts"], "css": embed_css(".ts"), "gaps": gaps, "quarter": meta["quarter"]}


MARK = "⟦ts:%s⟧"          # a paragraph of its own in the report md; swap() puts the html block there


def swap(md, html, blocks, pointers, css=None):
    """replace MARK % key: html gets <div class="ts">block</div> (nothing when the block is empty), md gets pointers[key]"""
    for k in set(blocks) | set(pointers):
        mark = MARK % k
        md = md.replace(mark, pointers.get(k, ""))
        b = blocks.get(k)
        html = html.replace("<p>%s</p>" % mark, '<div class="ts">%s</div>' % b if b else "")
    if css and "</head>" in html:
        html = html.replace("</head>", "<style>\n%s\n</style></head>" % css, 1)
    return md, html


def next_path(rdir, ticker, period):
    n = 1
    while (rdir / ("%s_tearsheet_%s-v%d.html" % (ticker, period, n))).exists():
        n += 1
    return rdir / ("%s_tearsheet_%s-v%d.html" % (ticker, period, n))


def gap_text(gaps):
    if not gaps:
        return "ไม่มีช่องว่าง"
    return "\n".join("  - %s: %s" % (k, ", ".join(v)) for k, v in gaps.items())


def main(argv=None):
    ap = argparse.ArgumentParser(description="one-page financial tearsheet (factory stocks)")
    ap.add_argument("ticker")
    ap.add_argument("--quarter", help="e.g. Q2-2569 (default: latest quarter in financials.json)")
    ap.add_argument("--out", help="output html path (default work/<T>/report/<T>_tearsheet_<Q>-v<N>.html)")
    a = ap.parse_args(argv)
    try:
        page, gaps, meta = build(a.ticker, a.quarter)
    except Stop as e:
        print("STOP:", e)
        return 2
    out = Path(a.out) if a.out else next_path(WORK / meta["ticker"] / "report", meta["ticker"], meta["quarter"])
    out.write_text(page, encoding="utf-8")
    print("tearsheet:", out)
    print("ช่องที่ไม่มีข้อมูล (N/A) — ให้เจ้าของตัดสิน:")
    print(gap_text(gaps))
    return 0


if __name__ == "__main__":
    sys.exit(main())
