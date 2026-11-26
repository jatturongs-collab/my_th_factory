r"""external_sources.py - everything outside Tier 1 that appeared after a quarter end (quarterly report §8, memory.md L12).

    python -X utf8 external_sources.py RJH 2569Q3          # list to stdout
    python -X utf8 external_sources.py VIH 2569Q3 --json

The script finds the sources; the AI does not choose them. Window: quarter end < date <= today.
  broker   references\YYYY-MM-DD_BROKER_*        one item per paper (card.md > txt > pdf)    Tier 3
  guru     references\guru\<name>\*_GURU_*        one item per file (DIGEST.md skipped)       Tier 3 (opinion)
  thaivi   references\*_THAIVI_posts.json (latest) one item per post                          Tier 3 (news reposts = lead only)
  cv       transcripts\cv\*                        one item per file, whatever PERIOD its name  Tier 2
           carries (a company visit in October is Q3 context even when named Q4)
An item without readable text (pdf/jpg with no same-name .txt) is readable=False -> EXTERNAL_UNREAD flag.
"""
import argparse, json, re, sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import quarter_sources as QS  # noqa: E402
from tiers import KIND  # noqa: E402
import fiscal  # noqa: E402  (quarter end from the stock's fiscal year - memory.md L12 factory note)

DATE_RX = re.compile(r"^(\d{4}-\d{2}-\d{2})_")
TEXT_EXT = {".txt", ".md"}
TRUSTED = Path(r"D:\.AI\mydata_bot\config\thaivi_trusted_authors.txt")
TIER = {k: KIND[k] for k in ("broker", "guru", "thaivi", "cv")}     # tiers.py: cv T2, the rest T3


def quarter_end(ce, q, ticker=""):
    """end of fiscal quarter Q<q>-<ce+543> of the stock (fiscal.py; TMW Q2-2569 = 2026-09-30). ce = BE label - 543."""
    return fiscal.quarter_window(ticker, q, ce + 543)[1]


def _d(name):
    m = DATE_RX.match(name)
    try:
        return date.fromisoformat(m.group(1)) if m else None
    except ValueError:
        return None


def trusted_authors(path=TRUSTED):
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return set()
    return {x.strip().lower() for x in lines if x.strip() and not x.startswith("#")}


def _item(kind, ref_id, d, file, readable, **kw):
    it = {"id": ref_id, "kind": kind, "tier": TIER[kind], "date": d.isoformat(), "file": file, "readable": readable,
          "flags": [] if readable else ["no-txt-twin"]}
    it.update(kw)
    return it


def _papers(folder, rx):
    """group files of one document (x.pdf, x.txt, x.card.md) -> {stem: set(names)}"""
    out = {}
    for f in sorted(folder.glob("*")):
        if f.is_file() and rx.search(f.name):
            stem = f.name[:-len(".card.md")] if f.name.endswith(".card.md") else f.stem
            out.setdefault(stem, set()).add(f.name)
    return out


def _pick(stem, names):
    for ext in (".card.md", ".txt", ".md"):
        if stem + ext in names:
            return stem + ext, True
    return sorted(names)[0], False


def scan(lake_tdir, ce, q, today=None, trusted=None):
    t = Path(lake_tdir)
    qe, today = quarter_end(ce, q, t.name.upper()), today or date.today()   # lake folder name = ticker
    trusted = trusted_authors() if trusted is None else trusted
    ok = lambda d: d is not None and qe < d <= today
    items = []
    ref = t / "references"
    if ref.is_dir():
        for stem, names in _papers(ref, re.compile(r"^\d{4}-\d{2}-\d{2}_BROKER_")).items():
            d = _d(stem)
            if ok(d):
                f, rd = _pick(stem, names)
                items.append(_item("broker", "broker:" + stem, d, "references/" + f, rd))
        gdir = ref / "guru"
        for g in sorted(p for p in gdir.glob("*") if p.is_dir()) if gdir.is_dir() else []:
            for stem, names in _papers(g, re.compile(r"_GURU_")).items():
                d = _d(stem)
                if ok(d):
                    f, rd = _pick(stem, names)
                    items.append(_item("guru", "guru:%s/%s" % (g.name, stem), d, "references/guru/%s/%s" % (g.name, f), rd, author=g.name))
        snaps = sorted(ref.glob("*_THAIVI_posts.json"))
        if snaps:
            sp = snaps[-1]
            posts = json.loads(sp.read_text(encoding="utf-8"))
            posts = posts.get("posts", posts) if isinstance(posts, dict) else posts
            for p in posts:
                try:
                    d = date.fromisoformat(str(p.get("datetime") or "")[:10])
                except ValueError:
                    continue
                if ok(d):
                    text = (p.get("content") or "").strip()
                    items.append(_item("thaivi", "thaivi:%s" % p.get("post_num"), d, "references/%s#post_num=%s" % (sp.name, p.get("post_num")),
                                       True, author=p.get("author"), trusted=str(p.get("author") or "").lower() in trusted,
                                       likes=p.get("likes"), empty=not text, excerpt=text[:240], snapshot=sp.name[:10]))
    cv = t / "transcripts" / "cv"
    if cv.is_dir():
        for stem, names in _papers(cv, re.compile(r"_CV_")).items():
            d = _d(stem)
            if ok(d):
                f, rd = _pick(stem, names)
                items.append(_item("cv", "cv:" + stem, d, "transcripts/cv/" + f, rd))
    items.sort(key=lambda x: (x["date"], x["kind"], x["id"]))
    return {"quarter_end": qe.isoformat(), "today": today.isoformat(), "items": items,
            "unread": [x["id"] for x in items if not x["readable"]]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ticker")
    ap.add_argument("quarter")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    qt = QS.parse_quarter(a.quarter)
    r = scan(QS.LAKE / "TH" / a.ticker.upper(), qt["ce"], qt["q"])
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return
    print("external sources after %s (to %s): %d" % (r["quarter_end"], r["today"], len(r["items"])))
    for x in r["items"]:
        print("  %s  %-6s %-8s %s%s" % (x["date"], x["kind"], x["tier"], x["id"], "" if x["readable"] else "   [UNREAD: no .txt]"))


if __name__ == "__main__":
    main()
