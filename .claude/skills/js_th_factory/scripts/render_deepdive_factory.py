r"""render_deepdive_factory.py - Mode 1 (annual deep-dive) narrative check + Markdown/HTML for FACTORY stocks.
deepdive.py check / render dispatch here when the financials come from extract_fs_lake.py; hospital stocks never do.

Data pack: work\<T>\report\<T>_deepdive_data.json (deepdive_factory.build_pack). Narrative (written by the S6 writers):
work\<T>\report\<T>_deepdive_narrative.json, schema references\factory_narrative_schema.md.

Owner decisions (27 Nov 2569, references/factory_playbook.md): sections follow priorities 1-5; no K. Pop phase names
(the guru in assumptions `phase_lens` gives the view); no peers when `peers` is empty; current multiples only until
valuation.approved (memory.md L20, L24); every company period carries its month range (memory.md L17).
"""
import json
import os
import re
from datetime import datetime
from pathlib import Path

import fiscal
import render_quarterly as R
import tearsheet as TS                    # the factory skill's only chart engine (owner 27 Nov 2569)
import report_files as RFILES             # §10 appendix: file list built by script (owner 27 Nov 2569)
import tiers

HERE = Path(__file__).resolve().parent
JS = json.loads((HERE.parent / "js_config.json").read_text(encoding="utf-8"))

AUTO = "⚙️ ร่างอัตโนมัติ — ยังไม่มี narrative (ไม่ใช่ความเห็นของนักวิเคราะห์ ตัวเลขจาก data pack เท่านั้น)"
REQUIRED = ("headline", "summary", "verdict", "profit_engine", "raw_materials", "sga", "capacity", "market")
GURU_VERDICT = ("confirmed", "differs", "not_in_filings", "opinion")
CONFLICT_VERDICT = ("conflict", "definition", "outdated", "consistent", "unverifiable")
RE_FAIR = re.compile(r"มูลค่าเหมาะสม|ราคาเป้าหมาย|ราคาเหมาะสม|fair\s*value|target\s*price", re.I)    # = preflight.RE_FAIR
RE_PHASE = re.compile(r"\b(Investment|Cost\s*peak|Late\s*harvest|Harvest|Saturation)\b|จุดต้นทุนพีค|ระยะเก็บเกี่ยว|ระยะอิ่มตัว|"
                      r"ระยะลงทุน|ช่วงเก็บเกี่ยว|ช่วงอิ่มตัว", re.I)
_MON = "|".join(re.escape(m) for m in fiscal.TH_ABBR)
RE_RANGE = re.compile(r"\((?:[^()]*?(?:%s)[^()]*)\)" % _MON)
RE_LABEL = re.compile(r"(?<![\w/])(FY\s?-?25\d\d|Q[1-4][/-]25\d\d|[369]M[/-]25\d\d)(?![\d])")
RE_CE_KEY = re.compile(r"(?<![\w/])(FY20\d\d|20\d\dQ[1-4]|[369]M20\d\d)(?!\d)")
RE_LINEREF = re.compile(r"\bL\d+(?:\s*[–-]\s*L?\d+)?")
PCT = {"gpm", "sga_pct", "ebit_m", "npm", "ebitda_m", "roe", "roa", "roic", "payout_cash", "share", "gpm_chg", "gp_share",
       "rev_g", "gp_g", "pbt_g", "sga_g", "incr_gpm", "cagr", "cagr3", "gpm_trend_3y", "da_minus_rev_cagr3",
       "corenp_minus_rev_cagr3", "ytd_gpm_chg", "div_yield", "change"}
SKIP_PACK = ("sources", "roots", "analyst_notes", "papers", "sector", "sector_data", "generated", "stock_dir", "raw_candidates",
             "watch_candidates", "cap_candidates", "target_candidates")
TEXT_SKIP = ("src", "second_src", "primary_src", "external", "who", "tier")


# ------------------------------------------------------------------ numbers a narrative may quote
def pack_numbers(p):
    amounts, pcts = set(), set()

    def add(pool, x):
        for d in (0, 1, 2):
            pool.add((d, round(abs(x), d)))

    def walk(o, key="", pct=False):
        if isinstance(o, dict):
            for k, v in o.items():
                walk(v, k, pct or k in PCT or k.endswith("_g") or k.endswith("_chg"))
        elif isinstance(o, list):
            for v in o:
                walk(v, key, pct)
        elif isinstance(o, (int, float)) and not isinstance(o, bool):
            if pct:
                add(pcts, o * 100)
            add(amounts, o)
    walk({k: v for k, v in p.items() if k not in SKIP_PACK + ("leading",)})
    ld = p.get("leading") or {}
    for x in ld.get("pairs") or []:                       # leading_cipa.py writes YoY already in percent
        for k in ("seg_yoy", "cipa_yoy"):
            if x.get(k) is not None:
                add(pcts, x[k])
    for k in ("beta", "n", "hits"):
        if ld.get(k) is not None:
            add(amounts, ld[k])
    for x in ((ld.get("nowcast") or {}).get("series") or []):
        if x.get("yoy") is not None:
            add(pcts, x["yoy"])
    for c in (p.get("scorecard") or {}).get("components") or []:
        if c.get("value") is not None:
            add(pcts, c["value"] * 100)
    sd = p.get("sector_data") or {}                       # sector_paper.py: amounts raw, percentages already in percent
    for x in sd.get("amts") or []:
        add(amounts, x)
    for x in (sd.get("nums") or {}).get("values") or []:
        add(pcts, x * 100)
    return amounts, pcts


def facts_numbers(path):
    """FACTS.md table values (build_facts.py, incl. the NotebookLM block) -> (amounts, pcts)"""
    amounts, pcts = set(), set()
    if not path or not os.path.isfile(path):
        return amounts, pcts
    for ln in open(path, encoding="utf-8"):
        c = [x.strip() for x in ln.strip().strip("|").split("|")]
        if len(c) < 4 or not re.fullmatch(r"[-−]?[\d,]+(\.\d+)?%?", c[2]):
            continue
        s = c[2].replace(",", "").replace("−", "-")
        pool = pcts if s.endswith("%") or c[3] in ("%", "ร้อยละ") else amounts
        v = abs(float(s.rstrip("%")))
        for d in (0, 1, 2):
            pool.add((d, round(v, d)))
    return amounts, pcts


def facts_path(ticker):
    return os.path.join(JS["reports_root"], ticker, "%s-FACTS.md" % ticker)


def bad_numbers(text, amounts, pcts, tol=None, near=None):
    t = RE_RANGE.sub("", str(text))
    t = RE_LINEREF.sub("", t)
    return R._numbers_ok(t, amounts, pcts, tol, near)


# ------------------------------------------------------------------ check
def _items(x):
    return [] if x is None else (x if isinstance(x, list) else [x])


def _text(it):
    return it.get("text", "") if isinstance(it, dict) else str(it)


def _strings(o, path):
    """every narrative string except sources / verdict codes -> (path, text)"""
    if isinstance(o, str):
        yield path, o
    elif isinstance(o, list):
        for i, x in enumerate(o):
            yield from _strings(x, "%s[%d]" % (path, i))
    elif isinstance(o, dict):
        for k, x in o.items():
            if k not in TEXT_SKIP:
                yield from _strings(x, "%s.%s" % (path, k))


def _all_strings(o):
    """every string incl. keys and src (control characters hide in paths, memory.md L11)"""
    if isinstance(o, str):
        yield "", o
    elif isinstance(o, list):
        for x in o:
            yield from _all_strings(x)
    elif isinstance(o, dict):
        for k, x in o.items():
            yield "", str(k)
            yield from _all_strings(x)


def period_problems(text, path, ticker):
    """memory.md L17: a company period label shows its month range the first time an item uses it; json CE keys never"""
    P = [("%s: '%s' is a json key - write the company label (fiscal.display, e.g. FY2568 (เม.ย.68–มี.ค.69))" % (path, m.group(1)))
         for m in RE_CE_KEY.finditer(text)]
    if fiscal.fy_end_month(ticker) == 12:
        return P
    seen = set()
    for m in RE_LABEL.finditer(text):
        lab = re.sub(r"\s|-", "", m.group(1)).replace("FY", "FY")
        if lab in seen:
            continue
        seen.add(lab)
        if not RE_RANGE.match(text[m.end():].lstrip()):
            P.append("%s: '%s' needs its month range on first use, e.g. %s (memory.md L17)" % (path, m.group(1), _example(ticker, lab)))
    return P


def _example(ticker, lab):
    try:
        return fiscal.display(ticker, lab.replace("FY", "FY-").replace("/", "-"))
    except Exception:
        return "FY2568 (เม.ย.68–มี.ค.69)"


def check(p, nar, facts=None, tol=None, near=None, hint=True):
    """-> list of problems (empty = CLEAN). facts = (amounts, pcts) from FACTS.md (default: reports\\<T>\\<T>-FACTS.md).
    tol / near: number tolerance (render_quarterly.tolerance(JS)); near collects 'token ≈ value' passes."""
    if not isinstance(nar, dict):
        return ["narrative is not a JSON object"]
    t = p["ticker"]
    P = []
    if any(R.CTRL.search(s) for _, s in _all_strings(nar)):
        P.append("control characters in the narrative (broken Windows path? memory.md L11)")
    for k in REQUIRED:
        if not nar.get(k):
            P.append("`%s` is missing (references/factory_narrative_schema.md)" % k)
    amounts, pcts = pack_numbers(p)
    fa, fp = facts if facts is not None else facts_numbers(facts_path(t))
    amounts, pcts = amounts | fa, pcts | fp

    # 1. numbers: plain text must be in the data pack or FACTS; otherwise the item carries src / external
    def visit(o, path):
        if isinstance(o, dict) and (o.get("src") or o.get("external")):
            return                                       # a sourced item or row (capacity.rows): the src is the check
        if isinstance(o, dict) and "text" in o:
            o = o["text"]
        if isinstance(o, str):
            for tok in bad_numbers(o, amounts, pcts, tol, near):
                P.append("%s: '%s' not in data pack / FACTS — add \"src\" or [คำนวณ: ...]%s"
                         % (path, tok, R.nearest_hint(tok, amounts, pcts) if hint else ""))
        elif isinstance(o, list):
            for i, x in enumerate(o):
                visit(x, "%s[%d]" % (path, i))
        elif isinstance(o, dict):
            for k, x in o.items():
                if k not in TEXT_SKIP:
                    visit(x, "%s.%s" % (path, k))
    visit({k: v for k, v in nar.items() if k not in ("conflicts", "external", "guru_view", "_auto")}, "narrative")
    if isinstance(nar.get("capacity"), dict):
        for i, r in enumerate(nar["capacity"].get("rows") or []):
            if not (isinstance(r, dict) and r.get("src")):
                P.append("capacity.rows[%d] has no src — capacity / utilization must come from a document" % i)
    for i, it in enumerate(_items((nar.get("profit_engine") or {}).get("leading") if isinstance(nar.get("profit_engine"), dict) else None)):
        if not (isinstance(it, dict) and it.get("src")):
            P.append("profit_engine.leading[%d] needs a src (leading indicator file, e.g. reports/%s/%s_leading_<Q>.md)" % (i, t, t))

    # 2. periods (L17) on every text, sourced or not
    for path, s in _strings({k: v for k, v in nar.items() if k != "_auto"}, "narrative"):
        P.extend(period_problems(s, path, t))

    # 3. tiers
    def tier(o, path):
        if isinstance(o, list):
            for i, x in enumerate(o):
                tier(x, "%s[%d]" % (path, i))
        elif isinstance(o, dict):
            if o.get("src") and not path.startswith(("narrative.conflicts", "narrative.guru_view")):
                tr = tiers.tier_of(o["src"])
                if tr == tiers.T3 and not o.get("external"):
                    P.append("%s cites a Tier 3 source (%s) but is not marked \"external\": true" % (path, o["src"]))
                if tr == tiers.T2 and not (o.get("external") or o.get("tier") == 2 or "Tier 2" in json.dumps(o, ensure_ascii=False)):
                    P.append("%s cites a Tier 2 source (company words) — add \"tier\": 2 or say Tier 2 in the text" % path)
            for k, x in o.items():
                if k not in TEXT_SKIP:
                    tier(x, "%s.%s" % (path, k))
    tier(nar, "narrative")

    # 4-6. owner decisions: no fair value before approval, no K. Pop phase, no peers when the owner said none
    approved = bool((p.get("val_block") or {}).get("approved"))
    for path, s in _strings({k: v for k, v in nar.items() if k not in ("guru_view", "conflicts", "_auto")}, "narrative"):
        if not approved and RE_FAIR.search(s):
            P.append("%s: '%s' before valuation.approved (memory.md L20/L24) — current multiples only" % (path, RE_FAIR.search(s).group(0)))
        if RE_PHASE.search(s):
            P.append("%s: K. Pop phase name '%s' — factories use the guru view (`guru_view`), not phases (owner 27 Nov 2569)" % (
                path, RE_PHASE.search(s).group(0)))
    if not p.get("peers_chosen") and nar.get("peers_notes"):
        P.append("`peers_notes` present but the owner chose no peers (assumptions `peers` = []) — use the leading indicator")

    # 7. guru view, pivot, pending, conflicts, flag explanations
    an = p.get("analyst_notes") or {}
    gurus = sorted({n.get("who") for n in an.get("notes") or [] if n.get("who")})
    gv = nar.get("guru_view") or []
    if gurus and not gv and not nar.get("_auto"):
        P.append("the stock has guru notes (%s) but the narrative has no `guru_view`" % ", ".join(gurus))
    have = set()
    cfs = [c for c in nar.get("conflicts") or [] if isinstance(c, dict)]
    for i, it in enumerate(gv):
        if not (isinstance(it, dict) and it.get("text")):
            P.append("guru_view[%d] must be an object with who, text, src and verdict" % i)
            continue
        have.add(it.get("who") or (gurus[0] if len(gurus) == 1 else None))
        if "analyst_notes" not in str(it.get("src", "")).replace("\\", "/"):
            P.append("guru_view[%d].src must point into md/analyst_notes/<file>" % i)
        if it.get("verdict") not in GURU_VERDICT:
            P.append("guru_view[%d].verdict must be one of %s" % (i, ", ".join(GURU_VERDICT)))
        if it.get("verdict") == "differs" and not any("analyst_notes" in str(c.get("second_src", "")).replace("\\", "/") for c in cfs):
            P.append("guru_view[%d] says the filings differ: add a `conflicts` row with second_src in md/analyst_notes/" % i)
    if gv:
        for g in gurus:
            if g not in have:
                P.append("guru %s has notes but no row in `guru_view` (set `who`)" % g)
    pv = nar.get("pivot")
    if pv and not (isinstance(pv, dict) and pv.get("title") and pv.get("if_fails") and pv.get("if_works")):
        P.append("pivot needs title, if_fails and if_works")
    for i, q in enumerate(nar.get("pending") or []):
        if not (isinstance(q, dict) and q.get("question") and q.get("why")):
            P.append("pending[%d] needs question and why" % i)
    for i, c in enumerate(cfs):
        miss = [k for k in ("topic", "second", "second_src", "primary", "primary_src") if not c.get(k)]
        if miss:
            P.append("conflicts[%d] is missing %s" % (i, ", ".join(miss)))
        if c.get("verdict") and c["verdict"] not in CONFLICT_VERDICT:
            P.append("conflicts[%d].verdict must be one of %s" % (i, ", ".join(CONFLICT_VERDICT)))
    expl = nar.get("explanations") or {}
    if not nar.get("_auto"):
        for fid in sorted({f["id"] for f in p.get("flags") or []} - set(expl)):
            P.append("flag '%s' has no explanation" % fid)
    for fid, e in expl.items():
        if not (isinstance(e, dict) and e.get("src")):
            P.append("explanation '%s' has no src" % fid)
    return P


# ------------------------------------------------------------------ render
def full(p, key):
    """json key or Q1-2568 -> label + month range (memory.md L17)"""
    return fiscal.display(p["ticker"], key if re.fullmatch(r"(Q[1-4]|FY|[369]M)-25\d\d", key) else fiscal.from_key(key))


def short(key):
    return fiscal.from_key(key).replace("FY-", "FY").replace("-", "/")


def n2(v, d=2):
    return "—" if v is None else ("{:,.%df}" % d).format(v)


def pc(v, sign=False):
    return R.p1(v, sign)


def item_md(it):
    if isinstance(it, dict):
        txt, src = R.esc_md(it.get("text", "")), it.get("src")
        if it.get("external"):
            return "🔴 %s <sub>(ภายนอก — %s%s)</sub>" % (txt, tiers.LABEL_TH.get(tiers.tier_of(src), "Tier 3 (คนนอก)"),
                                                     (": `%s`" % src) if src else "")
        if src:
            tr = tiers.tier_of(src)
            return "%s <sub>[%s`%s`]</sub>" % (txt, "Tier 2 · " if tr == tiers.T2 or it.get("tier") == 2 else "", src)
        return txt
    return R.esc_md(it)


def bullets(out, items, empty=None):
    items = _items(items)
    if not items:
        if empty:
            out.append("_%s_" % empty)
        return
    out.extend("- " + item_md(x) for x in items)


def table(out, head, rows, align=None):
    out.append("| " + " | ".join(head) + " |")
    out.append("|" + "|".join(("---:" if a == "r" else "---") for a in (align or ["l"] + ["r"] * (len(head) - 1))) + "|")
    for r in rows:
        out.append("| " + " | ".join(R.esc_md(c) for c in r) + " |")


def legend(out, p, cols):
    out.append("<sub>ช่วงเดือน (memory.md L17): %s</sub>" % "; ".join(p["labels"][c] for c in cols if c in p["labels"]))


SECTOR_TITLE = {"p1": "ความต้องการกล่องและแผ่นลูกฟูก (leading indicator)", "p2": "ราคานำเข้าวัตถุดิบและกระดาษ",
                "p4": "อัตราการใช้กำลังการผลิตของอุตสาหกรรม", "p5": "ใครส่งกระดาษและกล่องเข้าไทย"}


def sector_block(out, p, key, head=False):
    """sector_paper.py tables (MOC + OIE, Tier 3, fiscal years) for one priority; nothing for stocks it does not cover"""
    sd = p.get("sector_data")
    if not sd:
        return False
    out += ["", "### ข้อมูลอุตสาหกรรม: %s (MOC + OIE, Tier 3 — เบาะแส ไม่ใช่ตัวเลขของบริษัท)" % SECTOR_TITLE[key], ""]
    if head:
        out += sd["head"] + [""]
    out += sd["parts"][key]
    if head and sd.get("file"):
        out += ["", "รายไตรมาสและไฟล์ที่ใช้: `%s`" % sd["file"]]
    return True


def auto_narrative(p):
    top = next((r for r in p["segments"] if r["id"] == p.get("top_segment")), None)
    fy = p["fys"][-1]
    s = ["%s: ส่วนงานที่ให้กำไรขั้นต้นมากที่สุดคือ %s (%s ของกำไรขั้นต้น)" % (p["labels"][fy], top["label"], pc(top["gp_share"].get(fy)))] if top else []
    return {"_auto": True, "headline": AUTO, "summary": s, "verdict": [AUTO]}


def build_md(p, nar, problems=()):
    auto = not nar or nar.get("_auto")
    if auto:
        nar = auto_narrative(p)
    t, fys, L = p["ticker"], p["fys"], p["lines"]
    cols = fys + ([p["ytd_py"], p["ytd"]] if p.get("ytd") else [])
    o = []
    w = o.append
    name = p["company"].get("name_th") or p["company"].get("name_en") or t
    w("# 🏭 รายงานวิเคราะห์เชิงลึกประจำปี (Mode 1) — %s" % t)
    w("**%s** | %s" % (name, p.get("industry") or "-"))
    w("")
    w("- **ช่วงข้อมูล:** %s ถึง %s + %s เทียบ %s" % (p["labels"][fys[0]], p["labels"][fys[-1]], p["labels"].get(p.get("ytd"), "-"),
                                                p["labels"].get(p.get("ytd_py"), "-")))
    w("- **สร้างเมื่อ:** %s · ที่มาของตัวเลข: `%s` (Tier 1, extract_fs_lake) + FACTS.md; ข้อความที่มีตัวเลขนอกงบมีแหล่งอ้างอิงทุกข้อ" % (
        datetime.now().strftime("%Y-%m-%d %H:%M"), os.path.basename(p["sources"].get("financials") or "-")))
    w("- **ลำดับรายงาน:** ลำดับความสำคัญของเจ้าของ 1–5 (references/factory_playbook.md, 27 พ.ย. 2569) · %s" % tiers.LADDER_TH)
    w("- **มูลค่า:** %s" % ("ประเมินตามสมมติฐานที่เจ้าของอนุมัติ" if p["val_block"].get("approved") else p["val_block"]["why"]))
    if auto:
        w("")
        w("> %s" % AUTO)
    ok = all(c["ok"] for c in p.get("checks") or [])
    w("")
    w("> การตรวจสอบตัวเลข: %s (%d รายการ — §9)" % ("ผ่านทั้งหมด ✅" if ok else "มีรายการไม่ผ่าน ❌", len(p.get("checks") or [])))

    # §0
    w("\n## 0. สรุป")
    w("**%s**" % R.esc_md(_text(nar.get("headline", ""))))
    w("")
    bullets(o, nar.get("summary"))
    w("\n### ข้อสรุป (verdict)")
    bullets(o, nar.get("verdict"))
    m = p["multiples"]
    w("\n### ราคาปัจจุบันสะท้อนอะไร")
    w("ราคา %s บาท (ณ %s) · มูลค่าตลาด %s ลบ. · P/E กำไรปกติ TTM %s เท่า · P/BV %s เท่า · ปันผลตอบแทน %s · EV/EBITDA %s เท่า" % (
        n2(m.get("price")), m.get("as_of") or "-", n2(m.get("mcap")), n2(m.get("pe_core_ttm")), n2(m.get("pbv")), pc(m.get("div_yield")),
        n2(m.get("ev_ebitda"))))
    w("")
    bullets(o, nar.get("expectation"))
    pv = nar.get("pivot") or {}
    if pv:
        w("\n### 🎯 จุดชี้ชะตา: %s" % R.esc_md(pv.get("title", "")))
        for k, lab in (("if_fails", "ถ้าพลาด"), ("if_works", "ถ้าสำเร็จ"), ("watch", "สิ่งที่ต้องดู")):
            if pv.get(k):
                w("**%s**" % lab)
                bullets(o, pv[k])
    w("\nคำถามที่ยังไม่มีคำตอบ: %d ข้อ (§9)" % len(nar.get("pending") or []))

    # §1 profit engine + leading
    top = p.get("top_segment")
    w("\n## 1. สินค้าที่ทำกำไรให้บริษัทมากที่สุด (ส่วนแบ่งกำไรขั้นต้น)")
    rows = []
    for r in sorted(p["segments"], key=lambda r: r["id"] != top):
        mark = " ⭐" if r["id"] == top else ""
        rows += [["**%s%s** รายได้" % (r["label"], mark)] + [n2(r["rev"].get(c)) for c in cols],
                 ["  สัดส่วนรายได้"] + [pc(r["share"].get(c)) for c in cols],
                 ["  กำไรขั้นต้น"] + [n2(r["gp"].get(c)) for c in cols],
                 ["  ส่วนแบ่งกำไรขั้นต้น"] + [pc(r["gp_share"].get(c)) for c in cols],
                 ["  GPM"] + [pc(r["gpm"].get(c)) for c in cols],
                 ["  กำไรขั้นต้น YoY"] + [pc(r["gp_g"].get(c), True) for c in cols]]
    if rows:
        table(o, ["ล้านบาท (หมายเหตุส่วนงาน, Tier 1)"] + [short(c) for c in cols], rows)
        legend(o, p, cols)
    else:
        w("_ไม่มีข้อมูลส่วนงานใน financials.json_")
    if p.get("geo_rows"):
        w("")
        table(o, ["ในประเทศ / ส่งออก"] + [short(c) for c in fys],
              [[r["label"]] + ["%s (%s)" % (n2(r["vals"].get(c)), pc(r["share"].get(c))) for c in fys] for r in p["geo_rows"]])
    pe = nar.get("profit_engine") or {}
    pe = pe if isinstance(pe, dict) else {"notes": pe}
    w("")
    w(TS.MARK % "summary")                       # P&L / margins incl. GPM by segment / balance (owner 3 Dec 2569)
    w("")
    w(TS.MARK % "seg")
    w("\n### แนวโน้มที่ผ่านมา")
    bullets(o, pe.get("notes"), "ยังไม่มีบทวิเคราะห์")
    w("\n### อนาคต: leading indicator ของตลาดปลายทาง (Tier 3 — เบาะแส ไม่ใช่ตัวเลขในตาราง)")
    ld = p.get("leading") or {}
    if ld.get("file"):
        ln = ld.get("lead_name") or "CIPA"        # leading_tog (owner 1 Dec 2569): Thai customs HS 90015000, not CIPA
        w("ทดสอบย้อนหลัง %s เทียบ %s: n = %s, ทิศทางตรง %s/%s, beta %s%s · รายงาน `%s`" % (
            ld.get("segment"), ln, ld.get("n"), ld.get("hits"), ld.get("n"), n2(ld.get("beta")),
            " (ตัวอย่างน้อยกว่า 8)" if (ld.get("n") or 0) < 8 else "", ld.get("report")))
        w("")
        table(o, ["ไตรมาส", "ส่วนงาน YoY (Tier 1)", "%s YoY (Tier 3)" % ln],
              [[full(p, x["q"]), "%+.1f%%" % x["seg_yoy"], "%+.1f%%" % x["cipa_yoy"]] for x in ld.get("pairs") or []])
    elif not sector_block(o, p, "p1", head=True):
        w("_ยังไม่มีไฟล์ leading indicator (`leading_cipa.py %s`)_" % t)
    w("")
    bk = p.get("backlog")
    if bk:                                       # TRT: order backlog (Tier 2, owner 3 Dec 2569)
        w("\n### งานในมือ (backlog) — ตัวชี้นำรายได้ 1–2 ปี (Tier 2)")
        for x in bk:
            w(x)
        w("")
        w(TS.MARK % "backlog")
        w("")
    bullets(o, pe.get("leading"))
    bullets(o, pe.get("future"))

    # §2 raw materials
    w("\n## 2. ต้นทุนวัตถุดิบ")
    nat = {r["id"]: r for r in p.get("nature") or []}
    rows = [[nat[k]["label"]] + ["%s (%s)" % (n2(nat[k]["vals"].get(c)), pc(nat[k]["share"].get(c))) for c in fys]
            for k in ("exp_rm", "exp_chg_inv") if k in nat]
    rows += [["สินค้าคงเหลือ: " + r["label"]] + [n2(r["vals"].get(c)) for c in fys] for r in p.get("inventory") or []]
    rows += [["GPM รวม"] + [pc(L[c].get("gpm")) for c in fys], ["DIO (วัน)"] + [n2(L[c].get("dio"), 0) for c in fys]]
    table(o, ["ล้านบาท (% ต่อรายได้)"] + [short(c) for c in fys], rows)
    legend(o, p, fys)
    sector_block(o, p, "p2")
    w("")
    w(TS.MARK % "inv")
    w("")
    bullets(o, nar.get("raw_materials"), "ยังไม่มีบทวิเคราะห์")

    # §3 SG&A
    w("\n## 3. แนวโน้ม SG&A")
    rows = [[lab] + [(pc(L[c].get(k), k == "sga_g") if k in ("sga_pct", "sga_g") else n2(L[c].get(k))) for c in cols]
            for k, lab in (("selling", "ค่าใช้จ่ายขาย"), ("admin", "ค่าใช้จ่ายบริหาร"), ("sga", "SG&A"), ("sga_pct", "SG&A / รายได้"),
                           ("sga_g", "SG&A YoY")) if any(k in L[c] for c in cols)]
    table(o, ["ล้านบาท"] + [short(c) for c in cols], rows)
    legend(o, p, cols)
    oth = [r for r in p.get("nature") or [] if r["id"] not in ("exp_rm", "exp_chg_inv")]
    if oth:
        w("")
        table(o, ["ค่าใช้จ่ายตามลักษณะ (% ต่อรายได้)"] + [short(c) for c in fys],
              [[r["label"]] + ["%s (%s)" % (n2(r["vals"].get(c)), pc(r["share"].get(c))) for c in fys] for r in oth])
    w("")
    bullets(o, nar.get("sga"), "ยังไม่มีบทวิเคราะห์")

    # §4 capacity
    w("\n## 4. กำลังการผลิตและอัตราการใช้กำลังการผลิต")
    lp = (p.get("lifecycle_pop") or {}).get("rows") or []
    if lp:
        table(o, ["ปีบัญชี", "รายได้ YoY", "กำไรปกติก่อนภาษี YoY", "เท่าของ", "GPM ส่วนเพิ่ม", "Capex/ค่าเสื่อม"],
              [[full(p, r["fy"]), pc(r["rev_g"], True), pc(r["pbt_g"], True), n2(r["mult"], 1), pc(r["incr_gpm"]), n2(r["capex_da"])] for r in lp])
        w("<sub>%s</sub>" % R.esc_md(p["lifecycle"]["phase"]))
    cap = nar.get("capacity") or {}
    cap = cap if isinstance(cap, dict) else {"notes": cap}
    if cap.get("rows"):
        w("")
        table(o, ["โรงงาน / สายการผลิต", "สินค้า", "กำลังการผลิต", "อัตราการใช้", "หมายเหตุ", "แหล่ง"],
              [[r.get("plant", ""), r.get("product", ""), r.get("capacity", "ไม่เปิดเผย"), r.get("utilization", "ไม่เปิดเผย"),
                r.get("note", ""), "`%s`" % r.get("src", "")] for r in cap["rows"] if isinstance(r, dict)], align=["l"] * 6)
    sector_block(o, p, "p4")
    w("")
    bullets(o, cap.get("notes"), "ยังไม่มีบทวิเคราะห์")

    # §5 market
    w("\n## 5. คู่แข่ง คู่ค้า และสินค้าทดแทน")
    if not p.get("peers_chosen"):
        w("_%s_" % (p.get("peers_note") or "ไม่มี peer ที่เจ้าของเลือก"))
    sector_block(o, p, "p5")
    mk = nar.get("market") or {}
    mk = mk if isinstance(mk, dict) else {"notes": mk}
    for k, lab in (("customers", "ลูกค้า / คู่ค้า"), ("competitors", "คู่แข่ง"), ("substitutes", "สินค้าทดแทน"), ("notes", "อื่น ๆ")):
        if mk.get(k):
            w("\n**%s**" % lab)
            bullets(o, mk[k])

    # §6 guru view
    w("\n## 6. มุมมอง guru (%s) — แทนเกณฑ์ phase ของ K. Pop" % (p.get("phase_lens") or "ยังไม่เลือก"))
    w("<sub>Tier 3 ความเห็น: ใช้เป็นมุมมองและคำถาม ตัวเลขของ guru เทียบกับงบทุกตัว (ต่างกัน = ตาราง conflicts §9)</sub>")
    gv = [g for g in nar.get("guru_view") or [] if isinstance(g, dict)]
    VER = {"confirmed": "✓ งบยืนยัน", "differs": "≠ งบต่าง", "not_in_filings": "? งบยังไม่มี", "opinion": "ความเห็น"}
    if gv:
        table(o, ["guru", "ประเด็น", "เทียบงบ", "แหล่ง"],
              [[g.get("who") or p.get("phase_lens") or "", g.get("text", ""), VER.get(g.get("verdict"), g.get("verdict", "")),
                "`%s`" % os.path.basename(str(g.get("src", "")))] for g in gv], align=["l"] * 4)
    else:
        w("_ยังไม่มีแถว guru_view_")

    # §7 financials
    w("\n## 7. งบการเงินหลายปี เงินสด การลงทุน และปันผล")
    import deepdive_factory as DF
    rows = []
    for k, lab in DF.LINES_FY:
        if not any(L[c].get(k) is not None for c in cols):
            continue
        fmt = (lambda v: pc(v)) if k in DF.PCTK else (lambda v: n2(v))
        rows.append([lab] + [fmt(L[c].get(k)) for c in cols])
    table(o, ["ล้านบาท"] + [short(c) for c in cols], rows)
    legend(o, p, cols)
    w("")
    w("CAGR %d ปี: %s · %d ปีจาก %s: %s" % (p["n_years"], ", ".join("%s %s" % (k, pc(v)) for k, v in p["cagr"].items()),
                                         p["trend_years"], full(p, p["trend_base"]), ", ".join("%s %s" % (k, pc(v)) for k, v in p["cagr3"].items())))
    w("")
    w(TS.MARK % "annual")
    w("")
    bullets(o, nar.get("financial_notes"))

    # §8 multiples only
    w("\n## 8. ค่าทวีคูณปัจจุบัน (ไม่ประเมินมูลค่า)")
    table(o, ["รายการ", "ค่า"], [["ราคา (บาท)", n2(m.get("price"))], ["ณ", m.get("as_of") or "-"], ["จำนวนหุ้น (ล้าน)", n2(m.get("shares_mn"))],
                                 ["มูลค่าตลาด (ลบ.)", n2(m.get("mcap"))], ["กำไรปกติ TTM (ลบ.)", n2(m.get("core_np_ttm"))],
                                 ["P/E กำไรปกติ TTM (เท่า)", n2(m.get("pe_core_ttm"))], ["P/BV (เท่า)", n2(m.get("pbv"))],
                                 ["DPS ปีล่าสุด (บาท, SET factsheet)", n2(m.get("dps_last_fy"))], ["ปันผลตอบแทน", pc(m.get("div_yield"))],
                                 ["EV/EBITDA (เท่า)", n2(m.get("ev_ebitda"))]])
    if m.get("ev_basis"):
        w("<sub>%s</sub>" % R.esc_md(m["ev_basis"]))
    w("")
    w("> %s" % (p["val_block"]["why"] if not p["val_block"].get("approved") else "สมมติฐานมูลค่าเจ้าของอนุมัติแล้ว"))

    # §9 verification
    w("\n## 9. ตรวจสอบ คำถามค้าง และข้อขัดแย้ง")
    w("**การตรวจในสคริปต์**")
    o.extend("- %s %s (%s)" % ("✅" if c["ok"] else "❌", c["label"], c["detail"]) for c in p.get("checks") or [])
    expl = nar.get("explanations") or {}
    if p.get("flags"):
        w("\n**สัญญาณที่สคริปต์ตั้ง (flag)**")
        for f in p["flags"]:
            e = expl.get(f["id"])
            w("- 🚩 %s — %s" % (R.esc_md(f["text"]), item_md(e) if e else "**ยังไม่มีคำอธิบาย**"))
    cfs = [c for c in nar.get("conflicts") or [] if isinstance(c, dict)]
    if cfs:
        w("\n**ข้อขัดแย้งระหว่างแหล่ง**")
        table(o, ["ผล", "ประเด็น", "แหล่งรอง", "เอกสาร SET", "หมายเหตุ"],
              [[c.get("verdict", ""), c.get("topic", ""), "%s `%s`" % (c.get("second", ""), c.get("second_src", "")),
                "%s `%s`" % (c.get("primary", ""), c.get("primary_src", "")), c.get("note", "")] for c in cfs], align=["l"] * 5)
    pend = [q for q in nar.get("pending") or [] if isinstance(q, dict)]
    if pend:
        w("\n**คำถามที่ยังไม่มีคำตอบ**")
        table(o, ["คำถาม", "ทำไมสำคัญ", "ดูที่"], [[q.get("question", ""), q.get("why", ""), q.get("where", "")] for q in pend], align=["l"] * 3)
    ext = [x for x in nar.get("external") or [] if isinstance(x, dict)]
    if ext:
        w("\n**แหล่งภายนอกที่ใช้**")
        table(o, ["รายการ", "ค่า", "แหล่ง", "สถานะ"], [[x.get("item", ""), x.get("value", ""), x.get("source", ""), x.get("status", "")] for x in ext],
              align=["l"] * 4)
    w("\n**ผล check ของ narrative:** %s" % ("CLEAN ✅" if not problems else "%d ข้อ" % len(problems)))
    o.extend("- ⚠ %s" % R.esc_md(x) for x in problems)
    # §10 appendix: the file list is built by report_files.py at write() (owner 27 Nov 2569)
    w("")
    o.extend(RFILES.section(10))
    w("---\n<sub>ไม่ใช่คำแนะนำการลงทุน — เจ้าของเป็นผู้ตัดสินใจ (AGENTS.md)</sub>")
    return "\n".join(o) + "\n"


def stem(p):
    last = p["fys"][-1]
    return "%s_DeepDive_Report_%d" % (p["ticker"], int(last[-4:]) + 543)


TS_MD = {"summary": "*(ตารางสรุปผลประกอบการ มาร์จิ้น (รวม %GPM แยกส่วนงาน) และรายการงบดุลจาก tearsheet อยู่ในไฟล์ .html ฉบับเดียวกัน)*",
         "seg": "*(กราฟ REVENUE BY SEGMENT และ GP% BY SEGMENT 16 ไตรมาสจาก tearsheet อยู่ในไฟล์ .html ฉบับเดียวกัน)*",
         "inv": "*(กราฟ INVENTORY vs ลูกหนี้การค้า / DIO จาก tearsheet อยู่ในไฟล์ .html ฉบับเดียวกัน)*",
         "backlog": "*(กราฟ BACKLOG 16 ไตรมาสถึงไตรมาสล่าสุด + ครอบคลุมกี่เดือน จาก tearsheet อยู่ในไฟล์ .html ฉบับเดียวกัน)*",
         "annual": "*(กราฟรายปี 3 ปีบัญชีและปันผลจาก tearsheet อยู่ในไฟล์ .html ฉบับเดียวกัน)*"}


def annual_quarter(p):
    """the tearsheet of an annual report ends at Q4 of the last full fiscal year (FY2025 -> Q4-2568)"""
    return "Q4-%d" % (int(p["fys"][-1][-4:]) + 543)


def tearsheet_blocks(p):
    """-> (blocks, css, ts or None); a tearsheet that cannot be built leaves a visible flag, never a silent gap"""
    try:
        ts = TS.for_stock(p["stock_dir"], p["ticker"], annual_quarter(p))
    except TS.Stop as e:
        flag = "<p><b>[FLAG: TEARSHEET]</b> %s</p>" % R.esc_md(str(e))
        return {k: flag for k in TS_MD}, None, None
    pt = dict(ts["parts"])
    import backlog as BL                          # backlog chart runs to the newest deck's quarter, not the FY end (owner 3 Dec 2569)
    bq = BL.latest_quarter(p["ticker"], os.path.join(p["stock_dir"], "report"))
    if bq and bq != ts["quarter"]:
        try:
            pt["backlog"] = TS.for_stock(p["stock_dir"], p["ticker"], bq)["parts"].get("backlog", "")
        except TS.Stop as e:
            pt["backlog"] = "<p><b>[FLAG: TEARSHEET %s]</b> %s</p>" % (bq, R.esc_md(str(e)))
    return ({"summary": pt["summary"], "seg": '<div class="g">%s%s</div>' % (pt["seg_rev"], pt["seg_gp"]), "inv": '<div class="g">%s</div>' % pt["inv"], "backlog": '<div class="g">%s</div>' % pt["backlog"] if pt.get("backlog") else "",
             "annual": '<div class="g two">%s%s</div>' % (pt["annual"], pt["div"])}, ts["css"], ts)


def write(p, nar, outdir, problems=(), version=None):
    s = stem(p)
    v = int(version) if version else R.next_version([outdir, os.path.join(JS["reports_root"], p["ticker"])], s)
    md_p, html_p = os.path.join(outdir, "%s-v%d.md" % (s, v)), os.path.join(outdir, "%s-v%d.html" % (s, v))
    if os.path.exists(md_p) or os.path.exists(html_p):
        raise SystemExit("STOP: %s already exists - versions are never overwritten" % md_p)
    md = build_md(p, nar, list(problems))
    html = R.md_to_html(md, "%s Deep-Dive %s" % (p["ticker"], short(p["fys"][-1])))
    blocks, css, ts = tearsheet_blocks(p)
    ptr = dict(TS_MD, **({"seg": ts["parts"]["seg_md"]} if ts and ts["parts"].get("seg_md") else {}))
    md, html = TS.swap(md, html, blocks, ptr, css)
    tp = TS.next_path(Path(outdir), p["ticker"], ts["quarter"]) if ts else None
    T = p["ticker"]
    cipa = RFILES.lake_cipa_newest() if RFILES.newest(Path(JS["reports_root"]) / T, "%s_leading_Q?-25??.md" % T) else None
    md, html = RFILES.fill(md, html, RFILES.rows(T, "annual", "%s-v%d" % (s, v), tp.name if tp else None, cipa_path=cipa,
                                                 sector=p.get("sector_data")))
    open(md_p, "w", encoding="utf-8").write(md)
    open(html_p, "w", encoding="utf-8").write(html)
    if ts:                                           # the one-page tearsheet of the same fiscal year, beside the report
        tp.write_text(ts["page"], encoding="utf-8")
        print("-> %s (tearsheet)" % tp)
    return md_p, html_p
