r"""mda_fx.py - FX gain / loss levels stated in the lake MD&A texts (owner 26 Nov 2569: core profit uses MD&A FX when
the MD&A states it; otherwise the unrealised FX line of the cash flow).

    python -X utf8 mda_fx.py TMW          # list what each MD&A states and where it lands

Only a LEVEL is taken, never a change:
  'ขาดทุนจากอัตราแลกเปลี่ยน ... จำนวนเงิน 28.85 ล้านบาท'          -> -28.85   (TMW MD&A Q2-2567)
  'กำไรจากอัตราแลกเปลี่ยน 16.38 ล้านบาท'                         -> +16.38   (Q2-2566)
  'กำไร/ขาดทุน จากอัตราแลกเปลี่ยน 13.41 ล้านบาท' (in other income) -> +13.41  (Q3-2566, flagged: sign from context)
  '... แลกเปลี่ยนเพิ่มขึ้น 13.94 ล้านบาท รวม 16.36 ล้านบาท'          -> +16.36   (Q1-2566, the 'รวม' total)
  '... อัตราแลกเปลี่ยนลดลง 10.58 ล้านบาท'                          -> skipped (a change, not a level)
Period = the MD&A's year to date (Q1 -> 3M, Q2 -> 6M, Q3 -> 9M, FY -> FY), checked against the statements: a gain must
fit inside other income of that period, a loss inside administrative expenses; otherwise flagged and not used.
Facts: C|fx_mda|<period> in THB million (+ gain / - loss), src = MD&A file:line.
"""
import re, sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import extract_fs_lake as X  # noqa: E402
import lake_adapter as la  # noqa: E402

# PDF text drops / splits 'ำ' ('ก าไร', 'จ านวน'): fold before matching
FOLD = lambda s: re.sub(r"\s+", " ", s.replace("ํา", "ำ").replace(" า", "ำ").replace(" ำ", "ำ"))
NUM = r"([\d,]+\.\d+|[\d,]+)"
LEVEL = [
    # (regex, sign rule) - sign rule: +1 gain, -1 loss, 0 = from the word in group 'kind'
    (re.compile(r"(?P<kind>กำไร|ขาดทุน)(?:/\s*ขาดทุน)?\s*จากอัตราแลกเปลี่ยน[^0-9]{0,80}?จำนวนเงิน\s*" + NUM + r"\s*ล้านบาท"), 0),
    (re.compile(r"แลกเปลี่ยน(?:เพิ่มขึ้น|ลดลง)\s*[\d,.]+\s*ล้านบาท\s*รวม\s*" + NUM + r"\s*ล้านบาท"), +1),
    (re.compile(r"(?P<kind>กำไร|ขาดทุน)(?P<both>/\s*ขาดทุน)?\s*จากอัตราแลกเปลี่ยน\s*" + NUM + r"\s*ล้านบาท"), 0),
]
YTD = {"Q1": 3, "Q2": 6, "Q3": 9, "FY": 12}


def mda_files(tdir):
    """{period: path} one Thai MD&A per period: highest _vN, then latest date (lake_adapter rule)"""
    by = defaultdict(list)
    for p in sorted((Path(tdir) / "filings").glob("*_MDA_*.txt")):
        f = la.parse(p)
        if f and f["type"] == "MDA":
            by[f["period"]].append(f)
    out = {}
    for per, fs in by.items():
        thai = [f for f in fs if not la.is_english(f)]
        out[per] = max(thai or fs, key=lambda f: (f["ver"], f["date"]))["path"]
    return out


def ytd_key(period):
    """MD&A label -> json key of its year to date: Q2-2566 -> 6M2023, Q1-2566 -> 2023Q1, FY-2568 -> FY2025"""
    kind, be = period.split("-")
    n = YTD[kind]
    lab = {3: "Q1-%s", 6: "6M-%s", 9: "9M-%s", 12: "FY-%s"}[n] % be
    return X.ce_key(lab)


def levels(text):
    """[(value, char_pos, note)] FX levels in one MD&A text (folded)"""
    t = FOLD(text)
    out, used = [], []
    for rx, sign in LEVEL:
        for m in rx.finditer(t):
            if any(a <= m.start() < b for a, b in used):
                continue
            used.append((m.start(), m.end()))
            v = float(m.groups()[-1].replace(",", ""))
            note = ""
            if sign == 0:
                kind = m.group("kind")
                both = "both" in rx.groupindex and m.group("both")
                if both:
                    note = "sign from context: 'กำไร/ขาดทุน' listed in other income -> gain"
                v = -v if kind == "ขาดทุน" and not both else v
            out.append((v, m.start(), note))
    return out


def line_of(text, folded_pos):
    """approximate source line of a folded position (folding only shrinks whitespace)"""
    acc = 0
    for i, ln in enumerate(text.split("\n"), 1):
        acc += len(FOLD(ln)) + 1
        if acc > folded_pos:
            return i
    return None


def _with_fx(ex, line, fx, key):
    """the line an FX level may sit in; a restated statement that shows FX on its own row (L43, HTECH 2024 in the 2025
    comparatives) -> that row counts too, so the MD&A level is not wrongly skipped"""
    a, b = ex.facts.get("C|%s|%s" % (line, key)), ex.facts.get("C|%s|%s" % (fx, key))
    if a is None or b is None:
        return a
    return {"v": abs(a["v"]) + abs(b["v"]) if line == "admin" else a["v"] + b["v"]}


def run(ex, tdir):
    """put C|fx_mda|<ytd> facts into the Extractor; returns [(period, value, src, status)]"""
    report = []
    for per, path in sorted(mda_files(tdir).items()):
        text = path.read_text(encoding="utf-8", errors="ignore")
        found = levels(text)
        if not found:
            continue
        key = ytd_key(per)
        for v, pos, note in found:
            src = "%s:L%s MD&A%s" % (path.name, line_of(text, pos), " (%s)" % note if note else "")
            oi = _with_fx(ex, "other_income", "fx_gain", key)
            ad = _with_fx(ex, "admin", "fx_loss", key)
            if v >= 0 and (oi is None or v > oi["v"] + 0.01):
                status = "SKIP gain %.2f > other income %s of %s" % (v, oi and round(oi["v"], 2), key)
            elif v < 0 and (ad is None or -v > abs(ad["v"]) + 0.01):
                status = "SKIP loss %.2f > admin %s of %s" % (v, ad and round(ad["v"], 2), key)
            elif "C|fx_mda|%s" % key in ex.facts:
                status = "SKIP second FX level in the same MD&A"
            else:
                ex.facts["C|fx_mda|%s" % key] = {"v": v, "src": src, "rank": 0}
                status = "used"
            if status != "used":
                ex.flags.append("MDA FX %s %s: %s" % (per, src, status))
            report.append((per, key, v, src, status))
    return report


if __name__ == "__main__":
    t = (sys.argv[1] if len(sys.argv) > 1 else "TMW").upper()
    ex, _ = X.extract(t, la.LAKE / "TH" / t)
    for per, key, v, src, status in getattr(ex, "mda_fx", []):
        print("%-8s -> %-7s %8.2f  %-6s %s" % (per, key, v, status[:60], src))
    for k in sorted(k for k in ex.facts if "|fx_mda|" in k or "|fx_core_pl|" in k):
        print(k, round(ex.facts[k]["v"], 3), ex.facts[k]["src"][:110])
