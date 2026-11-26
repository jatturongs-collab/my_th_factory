r"""source_ledger.py - which lake documents exist for a period, and which ones the run used (memory.md L4).

    python -X utf8 source_ledger.py RJH Q3-2569           # build / refresh reports\RJH\sources_used_Q3-2569.md
    python -X utf8 source_ledger.py RJH Q3-2569 --check   # gate: exit 1 while any row has an empty 'use'

The list comes from the bot's D:\data_lake\INDEX.csv (not from AI globbing), plus a disk scan that flags
lake files the index does not know yet. One row per document (pdf + txt twin + .card.md = one row).

In scope for period P (e.g. Q3-2569):
  - every file whose INDEX period = P   (Q4 also takes FY-<year> and One-Report <year>)
  - every file dated after the quarter end up to the next quarter end (references, CV, Oppday, broker ...)
  - context files without a date prefix in references\ (thesis.md, source_notes.md ...)

The run fills 'use' (Y used / N skipped / ~ skimmed) plus 'how' and 'why' per row. Re-running keeps those
three columns for rows that still exist, so the owner can see what was used, skimmed or skipped.
"""
import argparse, csv, json, re, sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tiers import KIND, ORDER  # noqa: E402
import fiscal  # noqa: E402  (period dates - never a December year end by default)
import lake_adapter as la  # noqa: E402  (NAME, is_english, thai_sub - one Thai-before-English rule for the skill)

HERE = Path(__file__).resolve().parent
CFG = json.loads(Path(r"D:\.AI\mydata_bot\config\config.json").read_text(encoding="utf-8"))
JS = json.loads((HERE.parent / "js_config.json").read_text(encoding="utf-8"))
LAKE, REPORTS, WORK = Path(CFG["data_lake_dir"]), Path(JS["reports_root"]), Path(JS["work_root"])
INDEX = LAKE / "INDEX.csv"

TIER = {k: KIND[k] for k in ("filings", "transcripts", "references")}   # tiers.py: T1 / T2 / T3
SOURCE_EXT = {".pdf", ".docx", ".doc", ".xlsx", ".xls"}
SKIP_DIRS = {"_nlm_staged"}
DATED = re.compile(r"^(\d{4}-\d{2}-\d{2})_")
COLS = ["#", "tier", "folder", "document", "formats", "period", "flags", "use", "how", "why"]


def quarter_window(period, ticker=""):
    """(end of the quarter, end of the next quarter) from the stock's fiscal year (fiscal.py).
    December: Q3-2569 -> (2026-09-30, 2026-12-31); TMW (March): Q2-2569 -> (2026-09-30, 2026-12-31),
    Q4-2568 -> (2026-03-31, 2026-06-30)."""
    return fiscal.period_end(ticker, period), fiscal.period_end(ticker, fiscal.next_quarter(period))


def periods_for(period):
    out = {period}
    if period.startswith("Q4-"):
        be = period[-4:]
        out |= {f"FY-{be}", be}
    return out


def doc_key(rel):
    """filings/x.pdf, filings/x.txt, references/x.card.md -> filings/x"""
    s = rel.replace("\\", "/")
    for suf in (".card.md",):
        if s.endswith(suf):
            return s[: -len(suf)], "card"
    p = Path(s)
    return str(p.with_suffix("")).replace("\\", "/"), p.suffix.lower().lstrip(".")


def load_index(ticker):
    rows = {}
    with INDEX.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["ticker"] == ticker:
                rows[f'{r["folder"]}/{r["file"]}'.replace("\\", "/")] = r
    return rows


def scan_disk(tdir):
    out = []
    for p in tdir.rglob("*"):
        if p.is_file() and not (set(p.relative_to(tdir).parts) & SKIP_DIRS):
            out.append(p.relative_to(tdir).as_posix())
    return out


def in_window(name, start, end):
    m = DATED.match(Path(name).name)
    if not m:
        return False
    try:
        d = date.fromisoformat(m.group(1))
    except ValueError:
        return False
    return start < d <= end


def build(ticker, period):
    tdir = LAKE / "TH" / ticker
    if not tdir.is_dir():
        sys.exit(f"no lake folder {tdir}")
    idx = load_index(ticker)
    disk = scan_disk(tdir)
    start, end = quarter_window(period, ticker)
    pers = periods_for(period)

    docs = {}
    for rel in disk:
        top = rel.split("/")[0]
        if top not in TIER:
            continue
        r = idx.get(rel)
        name = Path(rel).name
        is_context = top == "references" and "/" not in rel[len(top) + 1:] and not DATED.match(name) and name.endswith(".md")
        hit = (r and r["period"] in pers) or in_window(rel, start, end) or is_context
        if not hit:
            continue
        key, fmt = doc_key(rel)
        d = docs.setdefault(key, {"folder": top, "formats": set(), "period": "", "flags": set(),
                                  "sha": {}, "context": is_context})
        d["formats"].add(fmt)
        if r:
            d["period"] = d["period"] or r["period"]
            d["sha"][fmt] = r["sha256"]
        elif not is_context:
            d["flags"].add("not-in-INDEX")

    # flags
    sha_seen = {}
    for key, d in docs.items():
        fm = d["formats"]
        if fm & {e.lstrip(".") for e in SOURCE_EXT} and "txt" not in fm:
            d["flags"].add("no-txt-twin")
        if re.search(r"_v\d+$", key):
            base = re.sub(r"_v\d+$", "", key)
            d["flags"].add("has-base" if base in docs else "version")
        if "/oppday_text/" in key:
            d["flags"].add("derived:oppday-readable(bot)")
        if "txt" in d["sha"]:
            other = sha_seen.get(d["sha"]["txt"])
            if other:
                d["flags"].add(f"dup-of:{Path(other).name}")
            else:
                sha_seen[d["sha"]["txt"]] = key
    mark_english_twins(tdir, docs)
    return docs, (start, end)


EN_SKIP = ("N", "", "ข้าม (มีฉบับไทย)")       # AGENTS.md: English FS / MD&A / One-Report twin of a Thai file


def mark_english_twins(tdir, docs):
    """flag 'en-twin' + pre-fill use N / 'ข้าม (มีฉบับไทย)' on an English filing whose Thai twin is in the ledger too."""
    parsed = {}
    for key, d in docs.items():
        if d["folder"] != "filings":
            continue
        m = la.NAME.match(Path(key).name)
        if not m or m.group(2) not in ("FS", "MDA", "One-Report"):
            continue
        sub = m.group(4) or ""
        txt = tdir / (key + ".txt")
        eng = la.is_english({"sub": sub, "path": txt}) if txt.is_file() else bool(la.EN_SUFFIX.search(sub))
        parsed[key] = ((m.group(2), m.group(3), la.thai_sub(sub)), eng)
    thai_slots = {slot for slot, eng in parsed.values() if not eng}
    for key, (slot, eng) in parsed.items():
        if eng and slot in thai_slots:
            docs[key]["flags"].add("en-twin")
            docs[key]["auto"] = EN_SKIP


def load_prev(path):
    prev = {}
    if not path.exists():
        return prev
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("| ") or line.startswith("| #") or line.startswith("|---"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == len(COLS):
            row = dict(zip(COLS, cells))
            prev[f'{row["folder"]}/{row["document"].strip("`")}'] = row
    return prev


def render(ticker, period, docs, window, prev):
    order = ORDER
    keys = sorted(docs, key=lambda k: (docs[k]["context"], order[TIER[docs[k]["folder"]]], k))
    lines = [f"# {ticker} — sources {period}", "",
             f"generated {date.today()} by `source_ledger.py` from `INDEX.csv` + disk scan | "
             f"window {window[0]} < date <= {window[1]} | use: Y used, ~ skimmed, N skipped (why required)", "",
             "| " + " | ".join(COLS) + " |", "|" + "---|" * len(COLS)]
    for i, k in enumerate(keys, 1):
        d = docs[k]
        doc = k.split("/", 1)[1]
        p = prev.get(k, {})
        row = [str(i), "context" if d["context"] else TIER[d["folder"]], d["folder"], f"`{doc}`",
               ",".join(sorted(d["formats"])), d["period"], " ".join(sorted(d["flags"])),
               *(([p.get("use", ""), p.get("how", ""), p.get("why", "")]) if p.get("use") else
                 list(d.get("auto") or ("", "", "")))]
        lines.append("| " + " | ".join(row) + " |")
    gone = [k for k in prev if k not in docs]
    if gone:
        lines += ["", "Rows dropped since last run (file left the lake or the window): " + ", ".join(gone)]
    lines += gap_section(ticker)
    return "\n".join(lines) + "\n"


def gap_section(ticker):
    """What S0 still took from outside the lake (lake_gap.py -> work/<T>/_LAKE_GAP.json), grouped by kind and note."""
    p = WORK / ticker / "_LAKE_GAP.json"
    out = ["", "## Lake gaps - read from outside `D:/data_lake` (owner fixes the fetch chain; the AI searches nowhere else)", ""]
    if not p.exists():
        return out + ["_no `_LAKE_GAP.json`: run `lake_adapter.py %s` (S0) first_" % ticker]
    g = json.loads(p.read_text(encoding="utf-8"))
    rows = g.get("rows") or []
    if not rows:
        return out + ["_none: S0 %s took everything from the lake_" % g.get("built", "")]
    by = {}
    for r in rows:
        by.setdefault((r["kind"], r["note"]), []).append(r["item"])
    out += ["S0 %s: %d item(s); full list `work/%s/_LAKE_GAP.md`" % (g.get("built", ""), len(rows), ticker), "",
            "| kind | n | note | items |", "|---|---|---|---|"]
    for (kind, note), items in by.items():
        shown = ", ".join("`%s`" % i for i in items[:4]) + (" +%d more" % (len(items) - 4) if len(items) > 4 else "")
        out.append("| %s | %d | %s | %s |" % (kind, len(items), note.replace("|", "/"), shown))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ticker")
    ap.add_argument("period", help="Q1..Q4-25XX")
    ap.add_argument("--check", action="store_true", help="exit 1 if any row has no 'use'")
    a = ap.parse_args()
    t, per = a.ticker.upper(), a.period
    if not re.fullmatch(r"Q[1-4]-25\d\d", per):
        sys.exit("period must look like Q3-2569")
    out = REPORTS / t / f"sources_used_{per}.md"

    if a.check:
        prev = load_prev(out)
        if not prev:
            sys.exit(f"FAIL no ledger at {out}; build it first")
        empty = [r["document"] for r in prev.values() if r["use"] not in ("Y", "N", "~")]
        noreason = [r["document"] for r in prev.values() if r["use"] == "N" and not r["why"]]
        for name, lst in (("no use", empty), ("N without why", noreason)):
            for d in lst:
                print(f"  {name}: {d}")
        if empty or noreason:
            sys.exit(f"FAIL {len(empty)} rows without use, {len(noreason)} skipped without reason")
        print(f"OK {len(prev)} rows all marked")
        return

    docs, window = build(t, per)
    prev = load_prev(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(t, per, docs, window, prev), encoding="utf-8")
    flagged = sum(1 for d in docs.values() if d["flags"])
    print(f"{out}  rows={len(docs)} flagged={flagged} kept_marks={sum(1 for k in docs if k in prev)}")


if __name__ == "__main__":
    main()
