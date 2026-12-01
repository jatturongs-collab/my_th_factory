r"""nlm_ask.py (S3) - ask the stock's NotebookLM notebook a list of questions, max 3 in flight, append each answer at once.

    python -X utf8 nlm_ask.py RJH questions.json        # [{"id": "L0-1", "layer": "L0", "q": "..."} ...]
Output: reports\<T>\nlm_qa.md (appended; never rewritten). Questions already answered there (same id) are skipped.
Notebook id comes from <lake>\TH\<T>\nlm_status.json. A failure is written as FAILED (no silent skip).
One run per ticker (memory.md L31): reports\<T>\nlm_ask.lock is held for the whole run; a second run STOPs.
A lock older than LOCK_STALE_H hours (crashed run) is taken over with a warning. Before each append the file is re-read:
an id already answered (by any run) is not written again.
"""
import json, os, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
JS = json.loads((HERE.parent / "js_config.json").read_text(encoding="utf-8"))
CFG = json.loads(Path(r"D:\.AI\mydata_bot\config\config.json").read_text(encoding="utf-8"))
LOCK = threading.Lock()
LOCK_STALE_H = 3          # 22 questions x 300 s / 3 in flight < 40 min; older = a crashed run


def acquire(lock_path, now=None, stale_h=LOCK_STALE_H):
    """create lock_path exclusively -> (True, note) or (False, why). Pure enough to test with a temp dir."""
    now = time.time() if now is None else now
    lock_path = Path(lock_path)
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    for attempt in (1, 2):
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write("pid %d started %s\n" % (os.getpid(), time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now))))
            return True, "" if attempt == 1 else "WARNING: took over a stale lock (older than %d h)" % stale_h
        except FileExistsError:
            age_h = (now - lock_path.stat().st_mtime) / 3600
            held = lock_path.read_text(encoding="utf-8", errors="replace").strip()
            if age_h < stale_h or attempt == 2:
                return False, "STOP: another nlm_ask run holds %s (%s, %.1f h ago) - wait for it to finish" % (lock_path, held, age_h)
            lock_path.unlink()
    return False, "STOP: could not take %s" % lock_path


def answered(text, qid):
    return "### %s " % qid in text


TITLES = {}
# answers without this ran 10-40 KB each (RJH v11: 340 KB for 21 questions) - too big for the writers
BRIEF = " (ตอบกระชับไม่เกิน 15 บรรทัด เน้นตัวเลข หน่วย งวด และชื่อเอกสาร+หน้า ไม่ต้องอธิบายพื้นหลัง)"


def load_titles(nb):
    p = subprocess.run(["nlm", "source", "list", nb, "--json"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    try:
        TITLES.update({s["id"]: s["title"] for s in json.loads(p.stdout)})
    except (ValueError, KeyError, TypeError):
        pass


def ask(nb, q):
    p = subprocess.run(["nlm", "notebook", "query", nb, q, "--json", "--timeout", "240", "--new-conversation"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    if p.returncode != 0:
        raise RuntimeError((p.stderr or p.stdout).strip()[:300])
    try:
        d = json.loads(p.stdout)
    except ValueError:
        return p.stdout.strip(), []
    ans = d.get("answer") or d.get("response") or d.get("text") or json.dumps(d, ensure_ascii=False)[:4000]
    cites = d.get("citations") or {}
    refs = ["[%s] %s" % (n, TITLES.get(sid, sid)) for n, sid in sorted(cites.items(), key=lambda x: int(x[0]) if str(x[0]).isdigit() else 0)]
    return ans, refs


def main():
    t, qfile = sys.argv[1].upper(), Path(sys.argv[2])
    nb = json.loads((Path(CFG["data_lake_dir"]) / "TH" / t / "nlm_status.json").read_text(encoding="utf-8"))["notebook_id"]
    out = Path(JS["reports_root"]) / t / "nlm_qa.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    done = out.read_text(encoding="utf-8") if out.exists() else "# %s - NotebookLM Q&A (Tier 3 until checked)\n" % t
    if not out.exists():
        out.write_text(done, encoding="utf-8")
    lock = out.parent / "nlm_ask.lock"
    ok, note = acquire(lock)
    if not ok:
        sys.exit(note)
    if note:
        print(note)
    try:
        _run_all(t, nb, out, done, qfile)
    finally:
        lock.unlink(missing_ok=True)


def _run_all(t, nb, out, done, qfile):
    qs = [q for q in json.loads(qfile.read_text(encoding="utf-8")) if not answered(done, q["id"])]
    load_titles(nb)
    print("notebook %s | %d sources | %d question(s) to ask" % (nb, len(TITLES), len(qs)))

    def run(q):
        try:
            ans, refs = ask(nb, q["q"] + BRIEF)
            status = "notebook"
        except Exception as e:                       # noqa: BLE001
            ans, refs, status = "FAILED: %s" % e, [], "FAILED"
        src = "; ".join(refs)[:800] if refs else "(ไม่มีอ้างอิง)"
        block = "\n### %s [%s] %s\n\n%s\n\n- แหล่ง: %s\n- วันที่: %s\n- ผ่าน: %s\n" % (q["id"], q["layer"], q["q"], ans.strip(), src,
                                                                                 date.today().isoformat(), status)
        with LOCK:
            if answered(out.read_text(encoding="utf-8"), q["id"]):      # written meanwhile (L31): never twice
                return q["id"], "skipped (already in nlm_qa.md)"
            with out.open("a", encoding="utf-8") as f:
                f.write(block)
        return q["id"], status

    with ThreadPoolExecutor(max_workers=JS.get("nlm_max_parallel", 3)) as ex:
        for fut in as_completed([ex.submit(run, q) for q in qs]):
            print("  %s %s" % fut.result())
    print("-> %s" % out)


if __name__ == "__main__":
    main()
