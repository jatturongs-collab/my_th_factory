r"""bot_handoff_check.py - check files the bot hands over before any factory script reads them (memory.md L44).

    python -X utf8 bot_handoff_check.py <T> moc       # references\leading\*_LEADING_customs-hs*.csv
    python -X utf8 bot_handoff_check.py <T> backlog   # transcripts\*_backlog.csv

my_th_factory owns the data: the bot's "complete" is a claim, this script is the check. One line per file,
PASS / FAIL with reasons; exit 1 when any file fails. Files are never changed or moved here: a FAIL goes to
the owner, who moves it to _rejected\ (never deleted).

Checks
  all      source pdf/docx/xlsx without its .txt twin in place = FAIL (moved to _rejected = named)
           identical content in two files (source columns ignored) = FAIL; all files the same size = NOTE
  moc      source MOC + hs_level 8 on every row (Comtrade 6-digit is fallback only, L40); partner 0 (World)
           present; flow column present and EXPORT rows present (IMPORT rows are allowed, readers filter);
           value_thb filled on EXPORT rows; month <= file date month
  backlog  as_of_date <= deck date (file prefix); per as_of: Transformer = GOV+Export+Service,
           Non-Transformer = the rest, within 1; printed_total vs own sum; check_ok equals the computed result;
           delivery_y1..y3 only on the latest as_of and summing to its backlog (within 1)
"""
import argparse
import csv
import hashlib
import re
import sys
from collections import defaultdict
from pathlib import Path

TOL = 1.0
TRANSFORMER = ("GOV + Local", "Export", "Transformer Service")
SOURCE_COLS = {"source", "source_pdf", "source_url", "fetched_at", "page"}
DATE_RX = re.compile(r"^(\d{4}-\d{2}-\d{2})_")


def _rows(p):
    with p.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _num(s):
    s = (s or "").strip().replace(",", "")
    if s in ("", "-"):
        return None
    try:
        return float(s)
    except ValueError:
        return "bad"


def fingerprint(rows):
    keep = [{k: v for k, v in r.items() if k not in SOURCE_COLS} for r in rows]
    return hashlib.md5(repr(keep).encode("utf-8")).hexdigest()


def file_date(p):
    m = DATE_RX.match(p.name)
    return m.group(1) if m else None


def check_moc(p, rows):
    bad = []
    if not rows:
        return ["empty file"]
    if any(r.get("source") != "MOC" for r in rows):
        bad.append("source not MOC on %d rows" % sum(r.get("source") != "MOC" for r in rows))
    if any(r.get("hs_level") != "8" for r in rows):
        bad.append("hs_level not 8 (Comtrade 6-digit is fallback only, L40)")
    if "flow" not in rows[0]:
        bad.append("no flow column")
    exp = [r for r in rows if (r.get("flow") or "EXPORT").upper() == "EXPORT"]
    if not exp:
        bad.append("no EXPORT rows")
    if not any(r.get("partner_code") == "0" for r in exp):
        bad.append("no partner 0 (World) export rows")
    if any(_num(r.get("value_thb")) in (None, "bad") for r in exp):
        bad.append("value_thb blank/bad on export rows")
    fd = file_date(p)
    if fd and any(r.get("month", "") > fd[:7] for r in rows):
        bad.append("month later than file date %s" % fd)
    return bad


def check_backlog(p, rows):
    bad = []
    if not rows:
        return ["empty file"]
    fd = file_date(p)
    dates = sorted({r["as_of_date"] for r in rows})
    if fd and dates[-1] > fd:
        bad.append("as_of %s after deck date %s" % (dates[-1], fd))
    by = defaultdict(list)
    for r in rows:
        by[r["as_of_date"]].append(r)
    for d, rs in by.items():
        seg = {r["segment"]: _num(r["backlog"]) for r in rs}
        if "bad" in seg.values():
            bad.append("%s: non-numeric backlog" % d)
            continue
        tr = sum(v for k, v in seg.items() if k in TRANSFORMER and v is not None)
        nt = sum(v for k, v in seg.items() if k not in TRANSFORMER and k != "Total" and v is not None)
        calc = {"Transformer": tr, "Non-Transformer": nt, "Total": tr + nt}
        for r in rs:
            pt, ct = _num(r.get("printed_total")), _num(r.get("calc_total"))
            grp = r.get("group")
            if ct not in (None, "bad") and grp in calc and r.get("segment") == "Total" and abs(ct - calc[grp]) > TOL:
                bad.append("%s %s calc_total %s != own sum %s" % (d, grp, ct, calc[grp]))
            if pt not in (None, "bad") and ct not in (None, "bad"):
                want = "true" if abs(pt - ct) <= TOL else "false"
                if (r.get("check_ok") or "").lower() != want:
                    bad.append("%s %s check_ok=%s but computed %s" % (d, r.get("segment"), r.get("check_ok"), want))
            elif (r.get("check_ok") or "").lower() == "true":
                bad.append("%s %s check_ok=true with nothing to compare" % (d, r.get("segment")))
        for r in rs:
            dl = [_num(r.get("delivery_y%d" % i)) for i in (1, 2, 3)]
            if any(x is not None for x in dl):
                if d != dates[-1]:
                    bad.append("%s %s: delivery columns on an older as_of date" % (d, r["segment"]))
                elif "bad" in dl:
                    bad.append("%s %s: non-numeric delivery" % (d, r["segment"]))
                else:
                    b = _num(r["backlog"])
                    if b not in (None, "bad") and abs(sum(x or 0 for x in dl) - b) > TOL:
                        bad.append("%s %s: delivery %s != backlog %s" % (d, r["segment"], sum(x or 0 for x in dl), b))
    return bad


def check_twins(tdir):
    """every source pdf/docx/xlsx in filings/ and transcripts/ keeps its same-name .txt twin in place
    (AGENTS.md naming standard). A twin moved to _rejected/ or deleted = FAIL."""
    bad = []
    for sub in ("filings", "transcripts"):
        d = Path(tdir) / sub
        if not d.is_dir():
            continue
        for src in sorted(x for ext in ("pdf", "docx", "xlsx") for x in d.glob("*." + ext)):
            if src.suffix == ".xlsx" and (d / (src.stem + ".pdf")).exists():
                continue
            if not (d / (src.stem + ".txt")).exists():
                where = d / "_rejected" / (src.stem + ".txt")
                bad.append("%s/%s: no .txt twin%s" % (sub, src.name, " (found in _rejected/)" if where.exists() else ""))
    return bad


KINDS = {"moc": ("references/leading", "*_LEADING_customs-hs????????.csv", check_moc),
         "backlog": ("transcripts", "*_backlog.csv", check_backlog)}


def run(tdir, kind, out=print):
    sub, pat, fn = KINDS[kind]
    files = sorted((Path(tdir) / sub).glob(pat))
    if not files:
        out("FAIL no files %s\\%s" % (sub, pat))
        return 1
    res, fps = {}, defaultdict(list)
    for p in files:
        rows = _rows(p)
        res[p] = fn(p, rows)
        fps[fingerprint(rows)].append(p)
    for group in fps.values():
        if len(group) > 1:
            for p in group:
                res[p].append("same content as %s" % ", ".join(q.name for q in group if q != p))
    sizes = {p.stat().st_size for p in files}
    nfail = 0
    for p in files:
        out("%s %s%s" % ("FAIL" if res[p] else "PASS", p.name, (" — " + "; ".join(res[p])) if res[p] else ""))
        nfail += bool(res[p])
    if len(files) > 2 and len(sizes) == 1:
        out("NOTE all %d files have the same size — check they are not copies" % len(files))
    tw = check_twins(tdir)
    for x in tw:
        out("FAIL source twin " + x)
    out("RESULT: %s (%d of %d files fail%s)" % ("FAIL" if nfail or tw else "PASS", nfail, len(files),
                                                 ", %d source twins missing" % len(tw) if tw else ""))
    return 1 if nfail or tw else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("ticker")
    ap.add_argument("kind", choices=sorted(KINDS))
    ap.add_argument("--lake", help="ticker folder (default: data lake TH\\<T>)")
    a = ap.parse_args(argv)
    if a.lake:
        tdir = Path(a.lake)
    else:
        import leading_htech
        tdir = leading_htech.folder(a.ticker.upper()).parent.parent
    return run(tdir, a.kind)


if __name__ == "__main__":
    sys.exit(main())
