r"""nlm_questions.py (S3) - owner's question set (markdown) -> the JSON list nlm_ask.py reads.

    python -X utf8 nlm_questions.py TMW              # reports\TMW\TMW_nlm_questions.md -> reports\TMW\questions_v<N>.json
    python -X utf8 nlm_questions.py TMW --dry        # print what would be written
    then: python -X utf8 nlm_ask.py TMW D:\.AI\my_project\my_th_factory\reports\TMW\questions_v<N>.json

Input = reports\<T>\<T>_nlm_questions.md, written / approved by the owner (owner decision 26 Nov 2569: the question set
lives in reports\, not in the lake - it is a research plan, not a source document). Each question is a heading
'### คำถามที่ <n>: <title>' followed by quoted lines ('> ...') after '**Prompt ยิงถาม NLM:**'.
Output ids Q<n>, layer 'OWNER' (+ title); never overwrites: next free questions_v<N>.json. nlm_ask.py skips ids already
answered in nlm_qa.md, so re-running after adding questions asks only the new ones.
"""
import argparse, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
JS = json.loads((HERE.parent / "js_config.json").read_text(encoding="utf-8"))
REPORTS = Path(JS["reports_root"])
HEAD = re.compile(r"^###\s*คำถามที่\s*(\d+)\s*[:：]\s*(.+?)\s*$")


def parse(text):
    """-> [{"id": "Q1", "layer": "OWNER", "title": ..., "q": ...}] in file order; raises on a duplicate or empty question"""
    out, cur = [], None
    for line in text.split("\n"):
        m = HEAD.match(line)
        if m:
            cur = {"id": "Q%s" % m.group(1), "layer": "OWNER", "title": m.group(2), "lines": []}
            out.append(cur)
            continue
        if cur is None:
            continue
        if line.startswith("#"):                       # next section (e.g. 'Key metrics') ends the question
            cur = None
            continue
        if line.startswith(">"):
            s = line[1:].strip()
            if s and not s.startswith("**Prompt"):
                cur["lines"].append(s)
    ids = [q["id"] for q in out]
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        raise ValueError("duplicate question ids: %s" % dup)
    for q in out:
        body = "\n".join(q.pop("lines")).strip()
        if len(body) >= 2 and body[0] in "\"“" and body[-1] in "\"”":
            body = body[1:-1].strip()
        if not body:
            raise ValueError("%s has no prompt text" % q["id"])
        q["q"] = body
    return out


def next_path(rdir):
    vs = [int(m.group(1)) for p in rdir.glob("questions_v*.json") for m in [re.fullmatch(r"questions_v(\d+)\.json", p.name)] if m]
    return rdir / ("questions_v%d.json" % (max(vs, default=0) + 1))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ticker")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args(argv)
    t = a.ticker.upper()
    src = REPORTS / t / ("%s_nlm_questions.md" % t)
    if not src.is_file():
        sys.exit("STOP: no %s - the owner writes the question set first" % src)
    qs = parse(src.read_text(encoding="utf-8"))
    for q in qs:
        print("%-4s %s (%d chars)" % (q["id"], q["title"], len(q["q"])))
    if a.dry:
        return 0
    out = next_path(REPORTS / t)
    out.write_text(json.dumps(qs, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote %s (%d questions)\nnext: python -X utf8 nlm_ask.py %s %s" % (out, len(qs), t, out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
