r"""merge_lanes.py (S6) - merge the wave writers' partial narratives into report\<T>_deepdive_narrative.json.

    python -X utf8 merge_lanes.py RJH            # reads work\RJH\report\_lane_A.json _lane_B.json _lane_C.json _lane_P.json
A key written by two lanes stops the merge (contradiction to resolve), unless both values are equal.
`external` and `conflicts` lists are concatenated. The previous narrative is kept as *_narrative.prev.json.
"""
import json, shutil, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
JS = json.loads((HERE.parent / "js_config.json").read_text(encoding="utf-8"))
CONCAT = {"external", "conflicts", "pending", "explanations"}


def main():
    t = sys.argv[1].upper()
    rep = Path(JS["work_root"]) / t / "report"
    merged, owner = {}, {}
    for lane in "ABCP":
        p = rep / ("_lane_%s.json" % lane)
        if not p.exists():
            print("  (no lane %s)" % lane); continue
        for k, v in json.loads(p.read_text(encoding="utf-8")).items():
            if k in merged and k in CONCAT and isinstance(v, list):
                merged[k] = merged[k] + v
            elif k in merged and merged[k] != v:
                sys.exit("STOP: key %r written by lane %s and lane %s - resolve before merging" % (k, owner[k], lane))
            else:
                merged[k], owner[k] = v, lane
    out = rep / ("%s_deepdive_narrative.json" % t)
    if out.exists():
        shutil.copy2(out, rep / ("%s_deepdive_narrative.prev.json" % t))
    out.write_text(json.dumps(merged, ensure_ascii=False, indent=1), encoding="utf-8")
    print("merged %d keys -> %s" % (len(merged), out))


if __name__ == "__main__":
    main()
