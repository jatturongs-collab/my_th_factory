r"""lake_gap.py (S0) - what the skill takes from outside the data lake, per document kind (owner decision 2026-11-25).

    python -X utf8 lake_gap.py VIH          # write work\VIH\_LAKE_GAP.md + .json and print the summary
    (lake_adapter.py runs it at the end of every S0)

Lake first: D:\data_lake\TH\<T>\ (and D:\data_lake\etc\sectors\Hospital\) is the source. Anything the scripts still read
from the Thstock seed or from a sector_dir outside the lake is listed here, so the owner sees it in the S0 ledger and
can fix the fetch chain (mydata_bot) instead of the AI searching other places.

Kinds compared (by period or by paper id, not by file name):
  fs        Thstock set\fs3\FS3_Year<BE>_Annual          vs lake filings\*_FS_FY-<label>_*  (SET folder year = BE year the
            fiscal year ENDS; label from fiscal.py: TMW FS3_Year2569_Annual = 31 Mar 2569 = FY-2568, memory.md L14)
  mda       Thstock md\mda\MDA_<BE>_Q<q>.md               vs lake filings\*_MDA_Q<q>-<BE>* (FY = Q4)
  slides    Thstock set\oppday\oppday_<CE>_Q<q>_*.pdf     vs lake transcripts\*_Oppday_Q<q>-<BE>_slides.*
  transcript Thstock set\oppday_t\oppday_<CE>_Q<q>_*      vs lake transcripts\*_Oppday_Q<q>-<BE>[_transcript].(md|txt)
  broker    Thstock paper\*  vs lake references\*_BROKER_*  (matched on a 5+ digit id or yyyymmdd in the name), both ways
  thaivi    Thstock fetch_thaivi\*_posts_data.json        vs lake references\*_THAIVI_posts.json (which is newer)
  guru      Thstock md\analyst_notes\* (not fb\)          - the lake holds guru texts only in references\guru\<name>\
  sector    <sector_dir>\Hospital\*                      vs lake etc\sectors\Hospital\*  (papers both ways; data files; none when sector_dir IS the lake)
Work products (report\*.json financials / assumptions) are not documents and are not listed.
"""
import calendar, json, os, re, sys
from datetime import date, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fiscal  # noqa: E402
CFG = json.loads(Path(r"D:\.AI\mydata_bot\config\config.json").read_text(encoding="utf-8"))
JS = json.loads((HERE.parent / "js_config.json").read_text(encoding="utf-8"))
LAKE, THSTOCK, WORK = Path(CFG["data_lake_dir"]), Path(CFG["thstock_dir"]), Path(JS["work_root"])
import data_roots as DR  # noqa: E402  (owner 1 Dec 2569: sector_dir in js_config.json, C:\ai retired)
SECTOR_ROOT = Path(DR.roots()["sector_dir"] or LAKE / "etc" / "sectors")


def owner_sectors(t):
    """L41 (pending — retro S2): Add unit test for owner_sectors / papers_gap pairing.
    Current: owner_sectors() reads <T>_assumptions.json sectors list; papers_gap() finds which broker/sector papers to skip.
    Test: Verify (1) sectors list is read correctly, (2) papers_gap skips non-matching papers, (3) no duplicate papers.
    """
    for f in (Path(JS["reports_root"]) / t / ("%s_assumptions.json" % t), WORK / t / "report" / ("%s_assumptions.json" % t)):
        if f.is_file():
            return list(json.loads(f.read_text(encoding="utf-8")).get("sectors") or [])
    return []


LAKE_RX = re.compile(r"^\d{4}-\d{2}-\d{2}_(FS|MDA|Oppday)_(Q[1-4]|FY)-(25\d\d)(?:_(.+?))?(?:_v\d+)?$")
SECTOR_DATA = ("sector_trend.json", "sector_trend.md", "sector_analysis_*.md", "industry_notes.md", "payor_events.json",
               "hospital_subsidiaries.json", "juristic_ids.json")


def _stems(folder, pattern="*"):
    return [p for p in folder.glob(pattern) if p.is_file()] if folder.is_dir() else []


def lake_periods(lake):
    """{kind: {(BE, q)}} from lake file names; FY counts as Q4."""
    out = {"fs": set(), "mda": set(), "slides": set(), "transcript": set()}
    for sub in ("filings", "transcripts"):
        for p in _stems(lake / sub):
            m = LAKE_RX.match(p.stem)
            if not m:
                continue
            typ, q, be, rest = m.group(1), m.group(2), int(m.group(3)), (m.group(4) or "").lower()
            key = (be, 4 if q == "FY" else int(q[1]))
            if typ == "FS":
                out["fs"].add(key if q != "FY" else (be, "FY"))
                if q == "FY":
                    out["fs"].add(key)
            elif typ == "MDA":
                out["mda"].add(key)
            elif "slides" in rest:
                out["slides"].add(key)
            elif p.suffix.lower() in (".md", ".txt") and rest in ("", "transcript"):
                out["transcript"].add(key)
    return out


def fs3_label(ticker, end_be):
    """SET annual folder year (BE year in which the fiscal year ends) -> company FY label (BE year it starts)"""
    m = fiscal.fy_end_month(ticker)
    end = date(end_be - 543, m, calendar.monthrange(end_be - 543, m)[1])
    return fiscal.quarter_of(ticker, end)[1]


def seed_periods(seed):
    out = {"fs": {}, "mda": {}, "slides": {}, "transcript": {}}
    for p in (seed / "set" / "fs3").glob("FS3_Year*_Annual") if (seed / "set" / "fs3").is_dir() else []:
        m = re.search(r"Year(25\d\d)", p.name)
        if m:
            out["fs"][(fs3_label(seed.name, int(m.group(1))), "FY")] = "set/fs3/" + p.name
    for p in _stems(seed / "md" / "mda", "MDA_*.md"):
        m = re.match(r"MDA_(25\d\d)_Q([1-4])", p.stem)
        if m:
            out["mda"][(int(m.group(1)), int(m.group(2)))] = "md/mda/" + p.name
    for kind, sub, rx in (("slides", "set/oppday", r"oppday_(20\d\d)_Q([1-4])_.*\.pdf$"),
                          ("transcript", "set/oppday_t", r"oppday_(20\d\d)_Q([1-4])_.*\.md$")):
        for p in _stems(seed / sub):
            m = re.match(rx, p.name)
            if m and "_lake" not in p.name:
                out[kind][(int(m.group(1)) + 543, int(m.group(2)))] = sub + "/" + p.name
    return out


def _ids(name):
    """Tokens that identify a paper across naming schemes: 5+ digit runs, normalised yyyymmdd / yymmdd dates."""
    toks = set(re.findall(r"\d{5,}", name))
    for t in list(toks):
        if len(t) == 8 and t.startswith("20"):
            toks.add(t[2:])          # 20251105 -> 251105
    for y, m, d in re.findall(r"(20\d\d)-(\d\d)-(\d\d)", name):
        toks.discard(y + m + d)      # the lake date prefix is the fetch date, not an id
    return toks


def papers_gap(seed_files, lake_files):
    """Seed papers with no lake twin, and lake papers with no seed twin (match on shared id tokens)."""
    lake_ids = {f: _ids(Path(f).stem.split("_", 1)[-1]) for f in lake_files}
    seed_ids = {f: _ids(Path(f).stem) for f in seed_files}
    base = lambda f: Path(f).name.split(".")[0]                       # same file name = same paper (TOG DAOL, no id)
    lb, sb = {base(f) for f in lake_files}, {base(f) for f in seed_files}
    only_seed = [f for f, ids in seed_ids.items() if base(f) not in lb and not any(ids & v for v in lake_ids.values())]
    only_lake = [f for f, ids in lake_ids.items() if base(f) not in sb and not any(ids & v for v in seed_ids.values())]
    return sorted(only_seed), sorted(only_lake)


def _uniq_papers(files):
    """One entry per paper: drop .txt/.card.md twins of a .pdf (or .msg)."""
    keep = {}
    for f in files:
        stem = re.sub(r"(\.card)?\.(pdf|txt|md|msg|docx)$", "", f, flags=re.I)
        keep.setdefault(stem, f)
    return list(keep.values())


def scan(t, market="TH"):
    lake, seed = LAKE / market / t, THSTOCK / t
    rows = []

    def row(kind, item, where, note):
        rows.append({"kind": kind, "item": item, "from": where, "note": note})

    lp, sp = lake_periods(lake), seed_periods(seed)
    label = lambda k: ("FY-%d" % k[0]) if k[1] == "FY" else ("Q%d-%d" % (k[1], k[0]))
    for kind in ("fs", "mda", "slides", "transcript"):
        for k, f in sorted(sp[kind].items(), key=lambda x: (x[0][0], str(x[0][1]))):
            if k not in lp[kind]:
                row(kind, label(k), "thstock:" + f, "lake has no %s for this period" % kind)
    # broker papers
    seed_p = _uniq_papers([p.name for d in (seed / "paper", WORK / t / "paper") for p in _stems(d)
                           if p.suffix.lower() in (".pdf", ".txt")])
    lake_p = _uniq_papers([p.name for p in _stems(lake / "references", "*_BROKER_*")])
    only_seed, only_lake = papers_gap(seed_p, lake_p)
    for f in only_seed:
        row("broker", f, "thstock:paper/" + f, "not in lake references\\ (bot chain)")
    for f in only_lake:
        row("broker", f, "lake:references/" + f, "in lake but not in work\\paper - Mode 1 does not see it (Mode 2 §8 does)")
    # ThaiVI
    sj = sorted(_stems(seed / "fetch_thaivi", "*_posts_data.json"), key=lambda p: p.stat().st_mtime)
    lj = sorted(_stems(lake / "references", "*_THAIVI_posts.json"))
    if sj:
        s_date = datetime.fromtimestamp(sj[-1].stat().st_mtime).strftime("%Y-%m-%d")
        l_date = lj[-1].name[:10] if lj else None
        if not l_date:
            row("thaivi", sj[-1].name, "thstock:fetch_thaivi/" + sj[-1].name, "lake has no *_THAIVI_posts.json")
        elif s_date > l_date:
            row("thaivi", sj[-1].name, "thstock:fetch_thaivi/" + sj[-1].name, "seed scrape %s newer than lake %s" % (s_date, l_date))
        else:
            row("thaivi", sj[-1].name, "thstock:fetch_thaivi/" + sj[-1].name,
                "Mode 1 reads this seed scrape (%s); lake has %s - point Mode 1 at the lake" % (s_date, lj[-1].name))
    # guru notes kept only in the seed
    an = seed / "md" / "analyst_notes"
    norm = lambda n: re.sub(r"[^a-z0-9]", "", n.lower())          # pop_2568Q3 ~ 2026-09-29_GURU_pop-notes-pop-2568Q3
    gdir = lake / "references" / "guru"
    lake_guru = [norm(x.stem) for x in gdir.rglob("*") if x.is_file()] if gdir.is_dir() else []
    for p in sorted(an.glob("*")) if an.is_dir() else []:
        if p.is_file() and p.suffix.lower() in (".md", ".txt") and not any(norm(p.stem) in g for g in lake_guru):
            row("guru", p.name, "thstock:md/analyst_notes/" + p.name, "guru note not in lake references\\guru\\")
    # sector: only the folders the owner chose in reports\<T>\<T>_assumptions.json `sectors` (owner 1 Dec 2569:
    # a factory stock never gets the Hospital papers); none chosen = no sector rows
    for SECTOR in owner_sectors(t):
        cs, ls = SECTOR_ROOT / SECTOR, LAKE / "etc" / "sectors" / SECTOR
        c_p = _uniq_papers([p.name for p in _stems(cs) if p.suffix.lower() in (".pdf", ".msg", ".txt")])
        l_p = _uniq_papers([p.name for p in _stems(ls) if p.suffix.lower() in (".pdf", ".txt", ".md")])
        only_c, only_l = papers_gap(c_p, l_p)
        for f in only_c:
            row("sector", f, "sector_dir:%s/%s" % (SECTOR, f), "sector paper not in lake etc\\sectors\\")
        for f in only_l:
            row("sector", f, "lake:etc/sectors/%s/%s" % (SECTOR, f), "in lake but scripts read sector_dir - not seen")
        for pat in SECTOR_DATA:
            for p in sorted(cs.glob(pat)) if cs.is_dir() else []:
                if not (ls / p.name).is_file():
                    row("sector-data", p.name, "sector_dir:%s/%s" % (SECTOR, p.name), "data file the scripts read; not in lake")
    return rows


def write(t, rows, market="TH"):
    out = WORK / t
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().isoformat(timespec="seconds")
    (out / "_LAKE_GAP.json").write_text(json.dumps({"ticker": t, "built": stamp, "rows": rows}, ensure_ascii=False, indent=1),
                                        encoding="utf-8")
    L = ["# %s — lake gaps (S0, %s)" % (t, stamp), "",
         "สิ่งที่ skill ยังอ่านจากนอก `D:\\data_lake` (Thstock seed / sector_dir นอก lake) แยกตามประเภทเอกสาร — "
         "เจ้าของแก้สายดึงข้อมูลใน mydata_bot แล้วรัน S0 ซ้ำ; AI ไม่ค้นแหล่งอื่นเพิ่ม", ""]
    if not rows:
        L.append("_ไม่มี: ทุกอย่างมาจาก lake_")
    else:
        L += ["| # | ประเภท | รายการ | มาจาก | หมายเหตุ |", "|---|---|---|---|---|"]
        for i, r in enumerate(rows, 1):
            L.append("| %d | %s | `%s` | `%s` | %s |" % (i, r["kind"], r["item"], r["from"], r["note"]))
    (out / "_LAKE_GAP.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")
    return out / "_LAKE_GAP.md"


def summary(rows):
    by = {}
    for r in rows:
        by[r["kind"]] = by.get(r["kind"], 0) + 1
    return ", ".join("%s %d" % kv for kv in sorted(by.items())) or "none"


def main():
    t = sys.argv[1].upper()
    rows = scan(t)
    p = write(t, rows)
    print("LAKE GAP %s: %d item(s) read from outside the lake (%s) -> %s" % (t, len(rows), summary(rows), p))
    print("  show the owner before writing; the owner fixes the fetch chain (memory.md / AGENTS.md lake first)")


if __name__ == "__main__":
    main()
