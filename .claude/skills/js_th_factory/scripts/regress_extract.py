r"""regress_extract.py - re-run extract_fs_lake on the stocks already done and compare with their saved financials.json
(memory.md L28: a change made for a new stock's statement layout must leave every finished stock unchanged).

    python -X utf8 regress_extract.py                 # TMW UTP HTECH (DONE below)
    python -X utf8 regress_extract.py TMW UTP         # only these

Nothing is written. Per stock: tie-out failures, facts changed / added / removed vs work\<T>\report\<T>_financials.json
(values rounded to 6 places as saved). Exit 1 when any stock has a tie-out failure or a changed / removed fact:
fix the extractor, or - when the change is a deliberate correction - the owner approves and the json is rebuilt.
Added facts are listed but do not fail (a new row the old code missed, e.g. lease_lt for UTP, L39).
"""
import json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import extract_fs_lake as X  # noqa: E402

DONE = ["TMW", "UTP", "HTECH"]     # stocks with a finished retro - add each new one after its own retro


def compare(saved, new):
    """-> (changed, added, removed) lists of fact keys"""
    s, n = saved.get("facts") or {}, new.get("facts") or {}
    changed = [k for k in sorted(set(s) & set(n)) if abs(s[k]["v"] - n[k]["v"]) > 1e-6]
    return changed, sorted(set(n) - set(s)), sorted(set(s) - set(n))


def regress(t):
    saved_p = X.WORK / t / "report" / ("%s_financials.json" % t)
    saved = json.loads(saved_p.read_text(encoding="utf-8"))
    ex, files = X.extract(t, X.la.LAKE / "TH" / t)
    new = json.loads(json.dumps(X.build_json(ex, files)))
    changed, added, removed = compare(saved, new)
    return {"ticker": t, "tieout": new["tieout"], "changed": changed, "added": added, "removed": removed,
            "saved": saved.get("facts") or {}, "new": new["facts"]}


def main(argv):
    bad = False
    for t in [a.upper() for a in argv] or DONE:
        r = regress(t)
        fail = bool(r["tieout"] or r["changed"] or r["removed"])
        bad |= fail
        print("%-6s %s  tie-out failed %d · changed %d · removed %d · added %d" % (
            t, "FAIL" if fail else "OK  ", len(r["tieout"]), len(r["changed"]), len(r["removed"]), len(r["added"])))
        for k in r["changed"][:20]:
            print("   changed %s  %.6f -> %.6f" % (k, r["saved"][k]["v"], r["new"][k]["v"]))
        for k in r["removed"][:10]:
            print("   removed %s" % k)
        for k in r["added"][:10]:
            print("   added   %s  %.6f" % (k, r["new"][k]["v"]))
        for x in r["tieout"][:10]:
            print("   TIEOUT %s" % x)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
