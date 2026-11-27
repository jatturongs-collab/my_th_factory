r"""segment_history.py - product mix and GPM mix by fiscal year (factory reports §4b; owner 26 Nov 2569).

    python -X utf8 segment_history.py TMW            # print the table (markdown)

Data: work\<T>\report\<T>_financials.json (fs_notes_factory segment note + statements, Tier 1) for every fiscal
year in the lake, plus the trailing four quarters (TTM). Years before the first annual notes in the lake are not
shown (no outside figures fill them in).
Charts: none here (owner 27 Nov 2569) - every factory chart comes from tearsheet.py; this module keeps the
fiscal-year table only.
"""
import argparse, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fiscal  # noqa: E402

JS = json.loads((HERE.parent / "js_config.json").read_text(encoding="utf-8"))
WORK = Path(JS["work_root"])
# fixed entity -> slot (never by rank): seg2 magnesium = slot 1 blue, seg1 plastic = slot 2 orange, seg3 mould = slot 3 aqua
SLOT = {"seg2": 1, "seg1": 2, "seg3": 3}       # fixed entity order of the table (Mg first)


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


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ticker")
    a = ap.parse_args(argv)
    t = a.ticker.upper()
    fin = json.loads((WORK / t / "report" / ("%s_financials.json" % t)).read_text(encoding="utf-8"))
    h = history(fin, t)
    print(table_md(h))
    return 0


if __name__ == "__main__":
    sys.exit(main())
