r"""lake_adapter.py (S0) - build work\<T>\ in the folder layout the hospital scripts expect, lake first.

    python -X utf8 lake_adapter.py RJH            # build / refresh work\RJH\  (only changed files are copied)
    python -X utf8 lake_adapter.py RJH --dry      # show what would be copied
    python -X utf8 lake_adapter.py RJH --publish  # copy new report versions work\RJH\report -> reports\RJH\ (never overwrite)

Sources (read only; nothing in them is changed):
  lake    = <data_lake_dir>\TH\<T>\           (config.json)  - filings T1, transcripts T2, references (broker, ThaiVI, guru) T3 - tiers.py
  thstock = <thstock_dir>\<T>\                (config.json)  - seed for what the lake does not hold yet
            (set\ factsheet + Oppday PDFs, md\quarter, md\analyst_notes, md\second_source, report\*.json assumptions ...)
Lake overlays (generated; the lake wins where both exist):
  md\raw\combined_fs_lake_all.md   lake FS statements+notes+auditor per period (adds the newest quarters)
  md\raw\combined_mda_all.md       every lake MD&A, newest version per period, as '# DOCUMENT: MDA_Year<BE>_Q<q>'
  PDF\<One-Report>.txt             Thai One Reports (beds, capacity, guidance are searched here)
  md\analyst_notes\guru_<name>__*  guru texts + DIGEST.md (opinion; read DIGEST first)
work\<T>\_ADAPTER.json records where every file came from; work\<T>\_LAKE_GAP.md lists per document kind what still
came from outside the lake (lake_gap.py) - the S0 ledger shows it to the owner.
"""
import argparse, json, os, re, shutil, sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import lake_gap as GAP  # noqa: E402
import intake_user_inputs as INTAKE  # noqa: E402
CFG = json.loads(Path(r"D:\.AI\mydata_bot\config\config.json").read_text(encoding="utf-8"))
JS = json.loads((HERE.parent / "js_config.json").read_text(encoding="utf-8"))
LAKE, THSTOCK = Path(CFG["data_lake_dir"]), Path(CFG["thstock_dir"])
WORK, REPORTS = Path(JS["work_root"]), Path(JS["reports_root"])

SEED_DIRS = ["md", "set/factsheet", "set/oppday", "set/oppday_t", "set/fs3", "factsheet", "paper", "fetch_thaivi", "0_readme"]
SEED_SKIP = re.compile(r"(^|/)(~\$|__pycache__|\.tmp)|\.(xlsx?|jpe?g|png|pptx?)$", re.I)
SEED_MAX = 40 * 1024 * 1024
MDA_REBUILT = {"md/raw/combined_mda_all.md"}           # replaced by the lake version when the lake has MD&A
# subtype may not be a bare 'vN' (else '..._Q3-2569_v2' parsed as subtype 'v2', version 1)
NAME = re.compile(r"^(\d{4}-\d{2}-\d{2})_([A-Za-z-]+)_(Q[1-4]-25\d\d|FY-25\d\d|25\d\d)(?:_(?!v\d+$)(.+?))?(?:_v(\d+))?$")


def parse(p):
    m = NAME.match(p.stem)
    if not m:
        return None
    d, typ, per, sub, ver = m.groups()
    return {"date": d, "type": typ, "period": per, "sub": sub or "", "ver": int(ver or 1), "path": p}


def newest(items, key):
    best = {}
    for it in items:
        k = key(it)
        if k not in best or (it["ver"], it["date"]) > (best[k]["ver"], best[k]["date"]):
            best[k] = it
    return best


def be_q(period):
    """Q3-2569 -> (2569, 3); FY-2568 -> (2568, 4)."""
    y = int(period[-4:])
    return y, (4 if period.startswith("FY") else int(period[1]))


class Job:
    def __init__(self, dry):
        self.dry, self.log, self.n = dry, {}, 0

    def copy(self, src, dst, origin):
        self.log[dst.relative_to(self.root).as_posix()] = origin
        # a newer work file is ours (narrative, lanes, rebuilt json): never replace it with an older seed copy
        if dst.exists() and dst.stat().st_mtime >= src.stat().st_mtime:
            return
        self.n += 1
        if self.dry:
            print("  copy  %s" % dst.relative_to(self.root)); return
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)

    def write(self, dst, text, origin):
        self.log[dst.relative_to(self.root).as_posix()] = origin
        if dst.exists() and dst.read_text(encoding="utf-8", errors="ignore") == text:
            return
        self.n += 1
        if self.dry:
            print("  build %s" % dst.relative_to(self.root)); return
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(text, encoding="utf-8", newline="\n")


def seed(job, src_root, lake_has_mda):
    if not src_root.is_dir():
        print("  (no Thstock seed folder %s - lake only)" % src_root); return
    for d in SEED_DIRS:
        base = src_root / d
        if not base.is_dir():
            continue
        for p in base.rglob("*"):
            if not p.is_file():
                continue
            rel = p.relative_to(src_root).as_posix()
            if SEED_SKIP.search(rel) or p.stat().st_size > SEED_MAX or (lake_has_mda and rel in MDA_REBUILT):
                continue
            job.copy(p, job.root / rel, "thstock:" + rel)
    for p in (src_root / "report").glob("*.json"):                      # assumptions, hospitals, project, data packs
        own = REPORTS / job.root.name / p.name                           # owner-approved copy in reports\<T>\ wins
        if p.name.endswith("_assumptions.json") and own.is_file():
            continue
        job.copy(p, job.root / "report" / p.name, "thstock:report/" + p.name)
    for own in (REPORTS / job.root.name).glob("*_assumptions.json"):
        shutil.copy2(own, job.root / "report" / own.name)
        print("  assumptions from reports\\%s\\%s (owner-approved, overrides Thstock)" % (job.root.name, own.name))


THAI = re.compile(r"[฀-๿]")
LETTER = re.compile(r"[A-Za-z฀-๿]")


EN_SUFFIX = re.compile(r"(?:^|_)(?:en|eng|english)$", re.I)


def thai_sub(sub):
    """subtype without its English marker: 'statements_en' -> 'statements', 'en' -> '' (TMW FS: <sub>_en)"""
    return EN_SUFFIX.sub("", sub or "")


def is_english(f):
    """English twin of a Thai filing: subtype 'en' or '<sub>_en' (TMW FS statements_en / notes_en / auditor-report_en),
    or a text that is under 20% Thai letters.
    The bot used to name the English MD&A '_v2' when its name clashed with the Thai one (RJH MDA_Q3-2569_v2)."""
    if EN_SUFFIX.search(f["sub"] or ""):
        return True
    head = f["path"].read_text(encoding="utf-8", errors="ignore")[:6000]
    letters = len(LETTER.findall(head))
    return letters > 200 and len(THAI.findall(head)) / letters < 0.2


def overlay(job, lake):
    files = [x for x in (parse(p) for p in (lake / "filings").glob("*.txt")) if x]
    # drop an English twin only when a Thai file covers the same type/period/subtype (never lose a period)
    def slot(f):
        return (f["type"], f["period"], thai_sub(f["sub"]))
    eng = [f for f in files if f["type"] in ("FS", "MDA", "One-Report") and is_english(f)]
    thai_slots = {slot(f) for f in files if f not in eng}
    english = [f for f in eng if slot(f) in thai_slots]
    for f in english:
        print("  skip English twin: filings/%s" % f["path"].name)
    files = [f for f in files if f not in english]
    # FS: one block per period, in the iDisc combined format the extractor reads
    # key on the Thai subtype: an English-only part (no Thai twin, so not dropped above) still fills its slot
    fs = newest([f for f in files if f["type"] == "FS"], lambda f: (f["period"], thai_sub(f["sub"])))
    periods = sorted({f["period"] for f in fs.values()}, key=be_q)
    out = []
    for per in periods:
        out.append("# PERIOD: lake_%s_%s\n- SOURCE: data_lake filings (Tier 1)\n\n---\n" % (per, fs.get((per, "statements"), {}).get("date", "")))
        for sub, fname in (("auditor-report", "AUDITOR_REPORT"), ("statements", "FINANCIAL_STATEMENTS"), ("notes", "NOTES")):
            f = fs.get((per, sub))
            if f:
                out.append("\n## FILE: %s.md\n<!-- lake: filings/%s -->\n\n%s\n" % (fname, f["path"].name, f["path"].read_text(encoding="utf-8", errors="ignore")))
    if out:
        job.write(job.root / "md/raw/combined_fs_lake_all.md", "".join(out), "lake:filings/*_FS_*")
    # MD&A: newest version per period
    mda = newest([f for f in files if f["type"] == "MDA"], lambda f: f["period"])
    if mda:
        parts = []
        for per in sorted(mda, key=be_q):
            y, q = be_q(per)
            parts.append("# DOCUMENT: MDA_Year%d_Q%d.pdf\n<!-- lake: filings/%s -->\n\n%s\n" % (y, q, mda[per]["path"].name,
                         mda[per]["path"].read_text(encoding="utf-8", errors="ignore")))
        job.write(job.root / "md/raw/combined_mda_all.md", "\n".join(parts), "lake:filings/*_MDA_*")
    # One Report (Thai base only)
    for f in files:
        if f["type"] == "One-Report" and not f["sub"]:
            job.copy(f["path"], job.root / "PDF" / f["path"].name, "lake:filings/" + f["path"].name)
    # Oppday slide PDFs -> set/oppday/oppday_<CE>_Q<q>_lake.pdf (the name oppday_ops.py reads), only for quarters the
    # Thstock seed has no deck for (RJH 18 Nov 2569: Q3-2569 slides sat in the lake, ops metrics stopped at Q2)
    od = job.root / "set" / "oppday"
    for p in sorted((lake / "transcripts").glob("*_Oppday_Q[1-4]-25[0-9][0-9]_slides.pdf")):
        m = re.search(r"_Oppday_Q([1-4])-(25\d\d)_slides\.pdf$", p.name)
        ce, q = int(m.group(2)) - 543, m.group(1)
        if not list(od.glob("oppday_%d_Q%s_*.pdf" % (ce, q))) or (od / ("oppday_%d_Q%s_lake.pdf" % (ce, q))).exists():
            job.copy(p, od / ("oppday_%d_Q%s_lake.pdf" % (ce, q)), "lake:transcripts/" + p.name)
    # gurus -> analyst_notes (text only; DIGEST.md first)
    for g in sorted((lake / "references" / "guru").glob("*")) if (lake / "references" / "guru").is_dir() else []:
        for p in sorted(g.glob("*")):
            if p.is_file() and p.suffix.lower() in (".md", ".txt"):
                job.copy(p, job.root / "md/analyst_notes" / ("guru_%s__%s" % (g.name, p.name)), "lake:references/guru/%s/%s" % (g.name, p.name))
    # broker papers in the lake -> work\paper (Tier 3; owner 1 Dec 2569: TOG DAOL papers were invisible to Mode 1)
    for p in sorted((lake / "references").glob("*_BROKER_*")):
        if p.is_file() and p.suffix.lower() in (".pdf", ".txt", ".md"):
            job.copy(p, job.root / "paper" / p.name, "lake:references/" + p.name)
    # fresh SET / Jitta factsheets fetched by mydata_bot (staging) - newer than the Thstock seed, so copy() takes them
    fsd = Path(CFG["mydata_dir"]) / "data" / "staging" / job.root.name / "md" / "factsheets"
    for p in sorted(fsd.glob("factsheet_*_%s.*" % job.root.name)) if fsd.is_dir() else []:
        job.copy(p, job.root / "set/factsheet" / p.name, "mydata_bot:staging/%s/md/factsheets/%s" % (job.root.name, p.name))
    return len(mda), len(periods)


def publish(t):
    src, dst = WORK / t / "report", REPORTS / t
    dst.mkdir(parents=True, exist_ok=True)
    n = 0
    for p in sorted(src.glob("%s_DeepDive_Report_*" % t)) + sorted(src.glob("%s_Deepdive_*_v*.xlsx" % t)) + \
             sorted(src.glob("%s_tearsheet_Q4-*-v*.html" % t)) + \
             [q for q in (src / ("%s_deepdive_narrative.json" % t),) if q.exists()]:
        d = dst / p.name
        if d.exists() and not p.name.endswith("narrative.json"):
            continue
        if p.name.endswith("narrative.json"):
            prev = sorted(dst.glob("%s_deepdive_narrative_*.json" % t))
            if prev and prev[-1].read_bytes() == p.read_bytes():      # unchanged since the last publish: no new copy
                continue
            d = dst / ("%s_deepdive_narrative_%s.json" % (t, datetime.now().strftime("%Y%m%d-%H%M")))
        shutil.copy2(p, d); n += 1; print("  published %s" % d.name)
    print("published %d file(s) -> %s" % (n, dst))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ticker"); ap.add_argument("--market", default="TH")
    ap.add_argument("--dry", action="store_true"); ap.add_argument("--publish", action="store_true")
    a = ap.parse_args()
    t = a.ticker.upper()
    if a.publish:
        return publish(t)

    # S0 Step 0: Auto-intake user inputs (optional files)
    print("== Checking user inputs for %s\n" % t)
    intake_results = INTAKE.intake_user_inputs(t, a.market)
    for file_type, status in intake_results.items():
        print("   %s  %s" % (f"{file_type:20}", status))
    print()

    lake = LAKE / a.market / t
    if not lake.is_dir():
        sys.exit("STOP: %s is not in the data lake. Ask the owner." % lake)
    job = Job(a.dry); job.root = WORK / t
    lake_has_mda = any((lake / "filings").glob("*_MDA_*.txt"))
    print("== lake_adapter %s | %s\n   lake    %s\n   thstock %s\n   work    %s" % (t, "DRY" if a.dry else "APPLY", lake, THSTOCK / t, job.root))
    seed(job, THSTOCK / t, lake_has_mda)
    n_mda, n_fs = overlay(job, lake)
    if not a.dry:
        job.root.mkdir(parents=True, exist_ok=True)
        (job.root / "_ADAPTER.json").write_text(json.dumps({"ticker": t, "built": datetime.now().isoformat(timespec="seconds"),
            "lake": str(lake), "thstock": str(THSTOCK / t), "files": job.log}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("   %d file(s) changed | %d tracked | lake MD&A periods %d | lake FS periods %d" % (job.n, len(job.log), n_mda, n_fs))
    rows = GAP.scan(t, a.market)                                       # lake first: list what came from elsewhere
    where = GAP.write(t, rows, a.market) if not a.dry else "(dry: not written)"
    print("   LAKE GAP: %d item(s) from outside the lake (%s) -> %s" % (len(rows), GAP.summary(rows), where))
    if rows:
        print("   show the owner (the S0 ledger prints it) before writing; the owner fixes the fetch chain")
    print("   next: deepdive.py data --stock-dir \"%s\" --ticker %s" % (job.root, t))


if __name__ == "__main__":
    main()
