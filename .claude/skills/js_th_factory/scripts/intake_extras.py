r"""intake_extras.py - copy company-visit (CV) and guru material into the data lake with standard names.

    python -X utf8 intake_extras.py RJH cv   --date 2026-10-10 --period Q4-2569 FILE [FILE ...]      # dry run
    python -X utf8 intake_extras.py RJH cv   --date 2026-10-12 --period Q4-2569 --chat FILE --apply  # live-chat questions, names removed
    python -X utf8 intake_extras.py RJH guru --name eaw FILE_OR_DIR [...] --apply

Rules (AGENTS.md): copy only, never move/delete/overwrite. Names come from mydata_bot naming.make_name().
- cv   -> <lake>\TH\<T>\transcripts\cv\YYYY-MM-DD_CV_<PERIOD>_partNN.<ext>   (Tier 2 management claims; NotebookLM via packer)
- guru -> <lake>\TH\<T>\references\guru\<name>\YYYY-MM-DD_GURU_<name>-<stem>.<ext>   (opinion; never NotebookLM)
          date = the file's modified date (the guru gave no date); a folder (e.g. _pack) is copied as-is under the guru folder.
- --chat: YouTube live-chat export. Each viewer name (the line before "Unverified") becomes "ผู้ชม-NN"; host lines kept.
"""
import argparse, json, re, shutil, sys
from datetime import date
from pathlib import Path

CFG = json.loads(Path(r"D:\.AI\mydata_bot\config\config.json").read_text(encoding="utf-8"))
sys.path.insert(0, str(Path(CFG["mydata_dir"]) / "scripts"))
import naming  # noqa: E402

HOSTS = {"ThaiVI CV"}


def anonymise_chat(text):
    lines, ids, out = text.splitlines(), {}, []
    for i, ln in enumerate(lines):
        nxt = lines[i + 1].strip() if i + 1 < len(lines) else ""
        name = ln.strip()
        if nxt == "Unverified" and name and name not in HOSTS:
            ids.setdefault(name, "ผู้ชม-%02d" % (len(ids) + 1))
            out.append(ids[name])
        else:
            out.append(ln)
    return "\n".join(out) + "\n", len(ids)


def plan_cv(a, tdir):
    dest = tdir / "transcripts" / "cv"
    jobs = []
    for i, f in enumerate(a.files, 1):
        f = Path(f)
        slug = "qa" if a.chat else ("part%02d" % i if len(a.files) > 1 else None)
        jobs.append((f, dest / naming.make_name(a.date, "CV", a.period, slug=slug, ext=f.suffix), a.chat))
    return jobs


def plan_guru(a, tdir):
    dest = tdir / "references" / "guru" / a.name
    jobs = []
    for f in map(Path, a.files):
        if f.is_dir():
            for q in sorted(f.rglob("*")):
                if q.is_file():
                    jobs.append((q, dest / f.name / q.relative_to(f), False))
            continue
        if f.name.startswith("~$"):
            continue
        d = date.fromtimestamp(f.stat().st_mtime)
        stem = re.sub(r"^%s[_-]+" % re.escape(a.name), "", f.stem, flags=re.I) or f.stem
        dst = dest / naming.make_name(d, "GURU", slug="%s-%s" % (a.name, stem), ext=f.suffix)
        jobs.append((f, dst, False))
        twin = f.parent / "_pack" / (f.stem + ".pages.txt")      # .txt twin for a pdf/pptx from its _pack text
        if f.suffix.lower() in (".pdf", ".pptx", ".docx") and twin.is_file():
            jobs.append((twin, dst.with_suffix(".txt"), False))
    return jobs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ticker")
    ap.add_argument("kind", choices=["cv", "guru"])
    ap.add_argument("files", nargs="+")
    ap.add_argument("--date"); ap.add_argument("--period"); ap.add_argument("--name")
    ap.add_argument("--chat", action="store_true"); ap.add_argument("--apply", action="store_true")
    ap.add_argument("--market", default="TH")
    a = ap.parse_args()
    tdir = Path(CFG["data_lake_dir"]) / a.market / a.ticker.upper()
    if not tdir.is_dir():
        sys.exit("STOP: %s not in the data lake. Ask the owner (new_stock.py first)." % tdir)
    if a.kind == "cv" and not (a.date and a.period):
        sys.exit("cv needs --date and --period")
    if a.kind == "guru" and not (a.name and re.fullmatch(r"[a-z0-9-]+", a.name)):
        sys.exit("guru needs --name in lower-case English, e.g. eaw")
    jobs = plan_cv(a, tdir) if a.kind == "cv" else plan_guru(a, tdir)
    for src, dst, chat in jobs:
        state = "EXISTS-skip" if dst.exists() else ("COPY" if a.apply else "would copy")
        print("%-11s %s -> %s" % (state, src.name, dst.relative_to(tdir)))
        if dst.exists() or not a.apply:
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        if chat:
            text, n = anonymise_chat(src.read_text(encoding="utf-8", errors="replace"))
            dst.write_text(text, encoding="utf-8")
            print("            %d viewer names replaced" % n)
        else:
            shutil.copy2(src, dst)
    if not a.apply:
        print("\n(dry run) add --apply to copy")


if __name__ == "__main__":
    main()
