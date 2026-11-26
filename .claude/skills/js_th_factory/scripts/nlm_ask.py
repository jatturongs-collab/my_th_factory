r"""nlm_ask.py (S3) - ask the stock's NotebookLM notebook a list of questions, max 3 in flight, append each answer at once.

    python -X utf8 nlm_ask.py RJH questions.json        # [{"id": "L0-1", "layer": "L0", "q": "..."} ...]
Output: reports\<T>\nlm_qa.md (appended; never rewritten). Questions already answered there (same id) are skipped.
Notebook id comes from <lake>\TH\<T>\nlm_status.json. A failure is written as FAILED (no silent skip).
"""
import json, subprocess, sys, threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
JS = json.loads((HERE.parent / "js_config.json").read_text(encoding="utf-8"))
CFG = json.loads(Path(r"D:\.AI\mydata_bot\config\config.json").read_text(encoding="utf-8"))
LOCK = threading.Lock()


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
    qs = [q for q in json.loads(qfile.read_text(encoding="utf-8")) if "### %s " % q["id"] not in done]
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
            with out.open("a", encoding="utf-8") as f:
                f.write(block)
        return q["id"], status

    with ThreadPoolExecutor(max_workers=JS.get("nlm_max_parallel", 3)) as ex:
        for fut in as_completed([ex.submit(run, q) for q in qs]):
            print("  %s %s" % fut.result())
    print("-> %s" % out)


if __name__ == "__main__":
    main()
