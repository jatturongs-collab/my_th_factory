r"""quarter_sources.py - which sources exist in the lake for ONE ticker and ONE quarter (quarterly report §1).

    python -X utf8 quarter_sources.py RJH 2569Q3            # banner (markdown) to stdout
    python -X utf8 quarter_sources.py VIH Q3-2569 --json     # machine-readable result

Quarter accepted as 2569Q3, Q3-2569, 3Q2569 or 2026Q3 (year >= 2400 = Buddhist era).

Looks only in D:\data_lake\TH\<T>\filings\ and transcripts\ (top level; cv\ is not Oppday). Names follow the
naming standard YYYY-MM-DD_<TYPE>_<PERIOD>[_<subtype>][_vN].<ext>; files are found on disk and cross-checked
against INDEX.csv (a file on disk that the index lacks is still used, flagged not-in-INDEX).
Q4 also accepts FY-<BE> for FS and MD&A.

  FS          needs subtype 'statements' AND 'notes' (auditor-report optional)
  MD&A        rule (same as lake_adapter, so the banner names the file extract_mda reads):
                1 drop an English twin (subtype en, or text < 20% Thai) when a Thai file covers the period
                2 then the highest _vN, then the latest date
  Slides      Oppday subtype 'slides'
  Transcript  Oppday with no subtype as .md, or subtype 'transcript'

Result status:  OK | FLAG (Oppday slides and/or transcript missing: report goes on with a flag) |
                STOP (FS or MD&A missing: exit 2, ask the owner - memory.md L7)
"""
import argparse, csv, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import lake_adapter as la  # noqa: E402  (NAME pattern, is_english - one rule for the whole skill)

LAKE = la.LAKE
SOURCE_EXT = {".pdf", ".docx", ".doc", ".xlsx", ".xls"}

# what the report cannot show without each Oppday part (slides: checked against the last deck that had them)
SLIDE_METRICS = [
    ("occupancy", "อัตราครองเตียง (occupancy)", r"occupancy|ครองเ?ตียง|ครองเตยง"),
    ("opd", "ผู้ป่วยนอก: visits / utilization", r"\bOPD\b|ผู้ป่วยนอก|ผปวยนอก"),
    ("ipd", "ผู้ป่วยใน: วันนอน / admissions", r"\bIPD\b|ผู้ป่วยใน|ผปวยใน|วันนอน"),
    ("sso_members", "จำนวนผู้ประกันตน SSO", r"ผู้ประกันตน|ผประกนตน|insured|registered\s+member"),
    ("per_bill", "รายได้ต่อใบเสร็จ / ต่อครั้ง", r"per\s*bill|ต่อใบเสร็จ|ตอใบเสรจ|per\s*visit|per\s*patient"),
    ("payor_mix", "สัดส่วนรายได้ตามผู้จ่าย (payor mix)", r"payor|payer|ประกันสังคม|ประกนสงคม|\bSSO\b|ต่างชาติ|foreign"),
    ("beds", "จำนวนเตียง / capacity", r"\bbeds?\b|เตียง|เตยง"),
    ("guidance_slide", "เป้าหมาย / guidance บนสไลด์", r"target|guidance|เป้า|เปา"),
]
TRANSCRIPT_INSIGHTS = [
    "คำอธิบายผลประกอบการจากผู้บริหาร (เหตุของการเปลี่ยนแปลงรายได้/มาร์จิ้น)",
    "guidance / เป้าหมายที่พูดด้วยวาจา",
    "Q&A กับนักลงทุน",
    "บริบทรายการพิเศษ / นิยามตัวเลขที่สไลด์ไม่ระบุ (ใช้ยืนยันเท่านั้น - memory.md L5)",
]


# ------------------------------------------------------------------ quarter
def parse_quarter(text):
    """'2569Q3' | 'Q3-2569' | '3Q2569' | '2026Q3' -> dict(be, ce, q, period 'Q3-2569', key '2026Q3')."""
    s = str(text).strip().upper().replace(" ", "").replace("/", "-")
    m = (re.fullmatch(r"(\d{4})-?Q([1-4])", s) or re.fullmatch(r"Q([1-4])-?(\d{4})", s)
         or re.fullmatch(r"([1-4])Q-?(\d{4})", s))
    if not m:
        raise ValueError("quarter not understood: %r (use 2569Q3 or Q3-2569)" % text)
    a, b = m.groups()
    y, q = (int(a), int(b)) if len(a) == 4 else (int(b), int(a))
    be = y if y >= 2400 else y + 543
    ce = be - 543
    return {"be": be, "ce": ce, "q": q, "period": "Q%d-%d" % (q, be), "key": "%dQ%d" % (ce, q)}


def prev_quarter(qt):
    q, be = qt["q"] - 1, qt["be"]
    if q == 0:
        q, be = 4, be - 1
    return parse_quarter("Q%d-%d" % (q, be))


# ------------------------------------------------------------------ files
def load_index(ticker, index_path=None):
    p = Path(index_path) if index_path else LAKE / "INDEX.csv"
    out = {}
    if not p.is_file():
        return out
    with p.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["ticker"] == ticker:
                out["%s/%s" % (r["folder"], r["file"])] = r
    return out


def scan(tdir, folder, index):
    """Every named document in tdir/folder (top level) -> list of docs; pdf/docx/xlsx + .txt twin = one doc."""
    docs = {}
    d = tdir / folder
    if not d.is_dir():
        return []
    for p in sorted(d.iterdir()):
        if not p.is_file():
            continue
        f = la.parse(p)
        if not f:
            continue
        key = (f["type"], f["period"], f["sub"], f["ver"], f["date"])
        if key not in docs:
            docs[key] = dict({k: v for k, v in f.items() if k != "path"}, folder=folder, files=[], exts=set(), flags=set())
        doc = docs[key]
        doc["files"].append(p)
        doc["exts"].add(p.suffix.lower())
        if index and "%s/%s" % (folder, p.name) not in index:
            doc["flags"].add("not-in-INDEX")
    out = []
    for doc in docs.values():
        if doc["exts"] & SOURCE_EXT and ".txt" not in doc["exts"]:
            doc["flags"].add("no-txt-twin")
        out.append(doc)
    return out


def text_of(doc):
    for p in doc["files"]:
        if p.suffix.lower() in (".txt", ".md"):
            return p
    return None


def main_file(doc):
    """The file a reader opens: pdf/docx/xlsx original if any, else the text file."""
    for ext in (".pdf", ".docx", ".xlsx", ".doc", ".xls", ".md", ".txt"):
        for p in doc["files"]:
            if p.suffix.lower() == ext:
                return p
    return doc["files"][0]


def is_english(doc):
    t = text_of(doc)
    if la.EN_SUFFIX.search(doc["sub"] or ""):
        return True
    return bool(t) and la.is_english({"sub": doc["sub"], "path": t})


def periods_for(qt, kind):
    out = {qt["period"]}
    if qt["q"] == 4 and kind in ("FS", "MDA"):
        out.add("FY-%d" % qt["be"])
    return out


# ------------------------------------------------------------------ detection
def pick_fs(cands, sub):
    """one FS part (statements / notes / auditor-report): Thai first (AGENTS.md), then highest _vN, then latest date.
    English twins (<sub>_en, or text < 20% Thai) are used only when no Thai file covers the part. -> (doc|None, log)"""
    log = []
    if not cands:
        return None, log
    eng = [d for d in cands if is_english(d)]
    thai = [d for d in cands if d not in eng]
    pool = thai or eng
    best = max(pool, key=lambda d: (d["ver"], d["date"]))
    for d in eng:
        if thai:
            log.append("ข้าม %s: ฉบับภาษาอังกฤษ (มีฉบับไทย)" % main_file(d).name)
    if best in eng:
        log.append("ใช้ %s: ฉบับภาษาอังกฤษ เพราะไม่มีฉบับไทยของ FS %s งวดนี้" % (main_file(best).name, sub))
    best["lang"] = "en" if best in eng else "th"
    return best, log


def pick_mda(cands):
    """lake_adapter rule. -> (chosen doc or None, log lines)."""
    log = []
    if not cands:
        return None, log
    eng = [d for d in cands if is_english(d)]
    thai = [d for d in cands if d not in eng]
    pool = thai or eng
    for d in eng:
        if thai:
            why = "subtype en" if la.EN_SUFFIX.search(d["sub"] or "") else "เนื้อหาภาษาไทย < 20%"
            log.append("ข้าม %s: ฉบับภาษาอังกฤษ (%s) เพราะมีฉบับไทยในงวดเดียวกัน" % (main_file(d).name, why))
    best = max(pool, key=lambda d: (d["ver"], d["date"]))
    for d in pool:
        if d is not best:
            log.append("ข้าม %s: มีฉบับที่ใหม่กว่า (v%d, %s)" % (main_file(d).name, best["ver"], best["date"]))
    lang = "en" if best in eng else "th"
    log.append("เลือก %s (v%d, %s, ภาษา %s) — กฎ: ตัดฉบับอังกฤษถ้ามีไทย → v สูงสุด → วันที่ล่าสุด (ตรงกับ lake_adapter/extract_mda)"
               % (main_file(best).name, best["ver"], best["date"], lang))
    best["lang"] = lang
    return best, log


def last_seen_slides(docs, qt, limit=8):
    """Newest Oppday slides before this quarter -> (doc, metric ids found in its text)."""
    def order(d):
        y, q = la.be_q(d["period"])
        return (y, q, d["ver"], d["date"])
    cur = (qt["be"], qt["q"])
    prev = [d for d in docs if d["type"] == "Oppday" and d["sub"] == "slides" and la.be_q(d["period"]) < cur]
    for d in sorted(prev, key=order, reverse=True)[:limit]:
        t = text_of(d)
        if not t:
            continue
        txt = t.read_text(encoding="utf-8", errors="ignore")
        hits = [mid for mid, _, rx in SLIDE_METRICS if re.search(rx, txt, re.I)]
        if hits:
            return d, hits
    return None, []


def detect(ticker, quarter, lake=None, index_path=None):
    qt = parse_quarter(quarter) if isinstance(quarter, str) else quarter
    lake = Path(lake) if lake else LAKE
    tdir = lake / "TH" / ticker
    if not tdir.is_dir():
        raise FileNotFoundError("no lake folder %s" % tdir)
    index = load_index(ticker, index_path or lake / "INDEX.csv")
    docs = scan(tdir, "filings", index) + scan(tdir, "transcripts", index)

    def of(kind, sub=None, folder=None):
        pers = periods_for(qt, kind)
        return [d for d in docs if d["type"] == kind and d["period"] in pers and (folder is None or d["folder"] == folder)
                and (sub is None or (sub(d["sub"]) if callable(sub) else d["sub"] == sub))]

    src = {}
    # FS
    fs, fs_log = {}, []
    for sub in ("statements", "notes", "auditor-report"):
        fs[sub], lg = pick_fs(of("FS", lambda x, s=sub: la.thai_sub(x) == s, "filings"), sub)
        fs_log += lg
    need = [s for s in ("statements", "notes") if not fs[s]]
    src["fs"] = {"label": "งบการเงิน (FS + หมายเหตุ)", "tier": "T1", "found": not need,
                 "docs": [d for d in fs.values() if d], "missing_parts": need, "log": fs_log}
    # MD&A
    mda, log = pick_mda(of("MDA", None, "filings"))
    src["mda"] = {"label": "MD&A", "tier": "T1", "found": mda is not None, "docs": [mda] if mda else [],
                  "missing_parts": [] if mda else ["MD&A"], "log": log}
    # Oppday slides
    sl = of("Oppday", "slides", "transcripts")
    sl = max(sl, key=lambda d: (d["ver"], d["date"])) if sl else None
    src["slides"] = {"label": "Oppday slides", "tier": "T2", "found": sl is not None, "docs": [sl] if sl else [],
                     "missing_parts": [] if sl else ["slides"], "log": []}
    # Oppday transcript
    tr = [d for d in of("Oppday", None, "transcripts")
          if (d["sub"] == "" and ".md" in d["exts"]) or "transcript" in d["sub"].lower()]
    tr = max(tr, key=lambda d: (d["ver"], d["date"])) if tr else None
    src["transcript"] = {"label": "Oppday transcript", "tier": "T2", "found": tr is not None, "docs": [tr] if tr else [],
                         "missing_parts": [] if tr else ["transcript"], "log": []}

    flags, unavailable = [], {}
    if not src["slides"]["found"] and not src["transcript"]["found"]:
        flags.append("[FLAG: Missing Oppday]")
    elif not src["slides"]["found"]:
        flags.append("[FLAG: Missing Oppday Slides]")
    elif not src["transcript"]["found"]:
        flags.append("[FLAG: Missing Oppday Transcript]")
    if not src["slides"]["found"]:
        ref, hits = last_seen_slides(docs, qt)
        names = {mid: lab for mid, lab, _ in SLIDE_METRICS}
        unavailable["slides"] = {"reference": main_file(ref).name if ref else None,
                                 "reference_period": ref["period"] if ref else None,
                                 "metrics": [names[h] for h in hits] if ref else [lab for _, lab, _ in SLIDE_METRICS]}
    if not src["transcript"]["found"]:
        unavailable["transcript"] = {"insights": TRANSCRIPT_INSIGHTS}

    stop = [k for k in ("fs", "mda") if not src[k]["found"]]
    status = "STOP" if stop else ("FLAG" if flags else "OK")
    return {"ticker": ticker, "quarter": qt, "status": status, "stop": stop, "flags": flags,
            "sources": src, "unavailable": unavailable, "lake": str(tdir)}


# ------------------------------------------------------------------ output
def _doc_json(d):
    return {"file": "%s/%s" % (d["folder"], main_file(d).name), "text": ("%s/%s" % (d["folder"], text_of(d).name)) if text_of(d) else None,
            "type": d["type"], "period": d["period"], "sub": d["sub"], "ver": d["ver"], "date": d["date"],
            "lang": d.get("lang"), "flags": sorted(d["flags"])}


def to_json(res):
    out = dict(res)
    out["sources"] = {k: dict(v, docs=[_doc_json(d) for d in v["docs"]]) for k, v in res["sources"].items()}
    return out


def banner_md(res):
    qt, S = res["quarter"], res["sources"]
    w = []
    w.append("## 1. ความครบของข้อมูล — %s %s" % (res["ticker"], qt["period"]))
    w.append("")
    w.append("| แหล่ง | Tier | สถานะ | ไฟล์ | หมายเหตุ |")
    w.append("|---|---|---|---|---|")
    for k in ("fs", "mda", "slides", "transcript"):
        s = S[k]
        st = "✅ Found" if s["found"] else "⚠️ Missing"
        files = "<br>".join("`%s/%s`" % (d["folder"], main_file(d).name) for d in s["docs"]) or "—"
        notes = []
        if s["missing_parts"] and s["docs"]:
            notes.append("ขาด: " + ", ".join(s["missing_parts"]))
        for d in s["docs"]:
            if d["flags"]:
                notes.append("%s: %s" % (d["sub"] or d["type"], ", ".join(sorted(d["flags"]))))
        w.append("| %s | %s | %s | %s | %s |" % (s["label"], s["tier"], st, files, "; ".join(notes) or ""))
    if S["fs"].get("log"):
        w.append("")
        w.append("**การเลือกงบการเงิน (ไทยก่อนอังกฤษ):**")
        for line in S["fs"]["log"]:
            w.append("- " + line)
    if S["mda"]["log"]:
        w.append("")
        w.append("**การเลือก MD&A:**")
        for line in S["mda"]["log"]:
            w.append("- " + line)
    if res["status"] == "STOP":
        w.append("")
        w.append("> **STOP:** ขาด %s ของงวด %s — ไม่สร้างรายงาน ให้เจ้าของตัดสินใจก่อน (memory.md L7)"
                 % (" และ ".join(S[k]["label"] for k in res["stop"]), qt["period"]))
    for fl in res["flags"]:
        w.append("")
        w.append("> **%s**" % fl)
        u = res["unavailable"]
        if "slides" in u:
            ref = u["slides"]["reference"]
            w.append("> ตัวเลขดำเนินงานที่ไม่มีในไตรมาสนี้%s:" % (
                " (รายการที่เคยอยู่ในสไลด์ %s `%s`)" % (u["slides"]["reference_period"], ref) if ref else " (ไม่เคยมีสไลด์ใน lake: รายการมาตรฐาน)"))
            for m in u["slides"]["metrics"]:
                w.append("> - " + m)
        if "transcript" in u:
            w.append("> สิ่งที่ไม่มีเพราะไม่มีคำบรรยาย:")
            for m in u["transcript"]["insights"]:
                w.append("> - " + m)
    return "\n".join(w) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ticker")
    ap.add_argument("quarter")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--lake")
    a = ap.parse_args()
    res = detect(a.ticker.upper(), a.quarter, lake=a.lake)
    if a.json:
        print(json.dumps(to_json(res), ensure_ascii=False, indent=1, default=sorted))
    else:
        print(banner_md(res))
        print("STATUS: %s" % res["status"])
    sys.exit(2 if res["status"] == "STOP" else 0)


if __name__ == "__main__":
    main()
