r"""guru_digest.py (S4) - say which guru DIGEST.md is stale, so the AI re-reads a guru only when his files changed.

    python -X utf8 guru_digest.py RJH                 # status per guru: OK (read DIGEST only) / STALE (re-digest) / NEW
    python -X utf8 guru_digest.py RJH --stamp eaw     # after the AI wrote DIGEST.md: record the source hashes in it

DIGEST.md lives in <lake>\TH\<T>\references\guru\<name>\DIGEST.md:
  first line  <!-- sources: <sha12> -->   (written by --stamp)
  then <= 60 lines: claims with file:line, labelled ความเห็น (opinion), one line each, newest first;
  sections: กรอบคิด / ตัวเลขที่เขาใช้ (ต้องเทียบงบ) / ตัวชี้นำที่เขาติดตาม / ธงแดง / คำถามที่เขาตั้ง
"""
import argparse, hashlib, json, re, sys
from pathlib import Path

CFG = json.loads(Path(r"D:\.AI\mydata_bot\config\config.json").read_text(encoding="utf-8"))
TEXT = (".md", ".txt")


def sources(g):
    return sorted(p for p in g.iterdir() if p.is_file() and p.suffix.lower() in TEXT and p.name != "DIGEST.md")


def sha(files):
    h = hashlib.sha256()
    for p in files:
        h.update(p.name.encode()); h.update(p.read_bytes())
    return h.hexdigest()[:12]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("ticker"); ap.add_argument("--stamp"); ap.add_argument("--market", default="TH")
    a = ap.parse_args()
    root = Path(CFG["data_lake_dir"]) / a.market / a.ticker.upper() / "references" / "guru"
    gurus = sorted(p for p in root.iterdir() if p.is_dir()) if root.is_dir() else []
    if not gurus:                               # say it plainly - a reclassified guru must not vanish silently (L30)
        print("no guru for %s (%s has no guru folder) - nothing to digest" % (a.ticker.upper(), root))
        return
    for g in gurus:
        files, dg = sources(g), g / "DIGEST.md"
        now = sha(files)
        if a.stamp == g.name:
            if not dg.exists():
                sys.exit("write %s first" % dg)
            body = re.sub(r"^<!-- sources: \w+ -->\n", "", dg.read_text(encoding="utf-8"))
            dg.write_text("<!-- sources: %s -->\n%s" % (now, body), encoding="utf-8")
            print("stamped %s %s" % (g.name, now)); continue
        m = re.match(r"<!-- sources: (\w+) -->", dg.read_text(encoding="utf-8")) if dg.exists() else None
        state = "NEW" if not dg.exists() else ("OK" if m and m.group(1) == now else "STALE")
        print("%-6s %-5s %d text file(s), %d KB  %s" % (state, g.name, len(files), sum(p.stat().st_size for p in files) // 1024,
              "-> read DIGEST.md only" if state == "OK" else "-> read sources, write DIGEST.md, then --stamp %s" % g.name))
        if state != "OK":
            for p in files:
                print("         %s (%d KB)" % (p.name, p.stat().st_size // 1024))


if __name__ == "__main__":
    main()
