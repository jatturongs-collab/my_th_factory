r"""render_quarterly.py - narrative check + Markdown/HTML for the quarterly report (Mode 2). Called by quarterly.py.

Narrative file (written by the AI, optional): work\<T>\report\<T>_quarterly_narrative_<Q>.json
schema: references\quarterly_narrative_schema.md.  Without it the AI sections are filled with clearly labelled
automatic placeholders (no judgement, numbers from the data pack only).
"""
import html as H
import json
import re
from datetime import datetime
from pathlib import Path

AUTO = "⚙️ ร่างอัตโนมัติ — ยังไม่มี narrative ที่ผ่าน check (ไม่ใช่ความเห็นของนักวิเคราะห์)"
STATUSES = ("OK", "Watch", "Breached", "n/a")
EXT_ENTRY = ("compared", "no_claim", "same_as", "unread")          # §8 one entry per external item (memory.md L12)
EXT_CLAIM = {"confirmed": "✓ ยืนยัน", "differs": "≠ ต่าง", "unverified": "? ยังยืนยันไม่ได้", "gap": "＋ รายงาน/thesis ยังไม่มี"}
EXT_KIND = {"broker": "โบรกเกอร์ (Tier 3)", "guru": "guru (Tier 3 ความเห็น)", "thaivi": "ThaiVI (Tier 3)", "cv": "Company visit (Tier 2)"}   # tiers.py
NUM_RE = re.compile(r"(?<![\w.])[-+−]?\d[\d,]*(?:\.\d+)?\s*%?")
PERIOD_RE = re.compile(r"(Q[1-4]|[1-4]Q|[369]M|12M|FY)\s*[-/ ]?\s*\d{2,4}|\d{4}Q[1-4]|[369]M\d{4}|FY\d{4}", re.I)
TH_DATE_RE = re.compile(r"\d{1,2}\s*[ก-ฮ]{1,2}\.\s*[ก-ฮ]{1,2}\.(\s*\d{2,4})?")
CTRL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")
PCT_KEYS = {"yoy", "qoq", "ytd_yoy", "yoy_pt", "qoq_pt", "ytd_pt", "share", "gpm", "gpm_pt", "core_op_m", "core_pbt_m",
            "core_np_m", "sga_pct", "igpm", "gpm_avg", "da_share_of_dcogs", "etr", "cfo_np"}


# ------------------------------------------------------------------ formatting
def be(q):
    if re.fullmatch(r"\d{4}Q[1-4]", q):
        return "Q%s/%d" % (q[-1], int(q[:4]) + 543)
    m = re.fullmatch(r"(\d+M|FY)(\d{4})", q)
    return "%s/%d" % (m.group(1), int(m.group(2)) + 543) if m else q


def n2(v, d=2):
    return "—" if v is None else ("{:,.%df}" % d).format(v)


def p1(v, sign=False):
    return "—" if v is None else (("%+.1f%%" if sign else "%.1f%%") % (v * 100))


def pt(v):
    return "—" if v is None else "%+.1f pt" % (v * 100)


def esc_md(s):
    return str(s).replace("|", "/").replace("\n", " ")


# ------------------------------------------------------------------ numbers a narrative may quote
def pack_numbers(pk):
    amounts, pcts = set(), set()

    def add(pool, x):
        for d in (0, 1, 2):
            pool.add((d, round(abs(x), d)))

    def walk(o, key="", pct_ctx=False):
        if isinstance(o, dict):
            ctx = pct_ctx or o.get("kind") == "pct"
            for k, v in o.items():
                walk(v, k, ctx or k in ("seasonality", "history", "median", "now", "ladder"))
        elif isinstance(o, list):
            for v in o:
                walk(v, key, pct_ctx)
        elif isinstance(o, (int, float)) and not isinstance(o, bool):
            if key in PCT_KEYS or (pct_ctx and key not in ("n", "mix_total", "statement_rev", "diff")):
                add(pcts, o * 100)
            add(amounts, o)
    walk({k: v for k, v in pk.items() if k not in ("banner", "banner_md", "external")})   # external excerpts are claims, not facts
    # absolute changes of every headline / mix amount (the report shows them as Δ)
    for r in pk.get("headline") or []:
        for a, b in (("cur", "py"), ("cur", "pq"), ("ytd", "ytd_py")):
            if r.get(a) is not None and r.get(b) is not None:
                add(amounts, r[a] - r[b])
                if r["kind"] == "pct":
                    add(pcts, (r[a] - r[b]) * 100)
    for r in (pk.get("mix") or {}).get("rows") or []:
        for b in ("py", "pq"):
            if r.get("cur") is not None and r.get(b) is not None:
                add(amounts, r["cur"] - r[b])
    return amounts, pcts


def tolerance(js):
    """js_config.json "number_tolerance" -> {"amt_rel", "pct_pt"} or None (= exact match, the default).
    amt_rel 0.01 = an amount within 1% of a pack / FACTS number passes; pct_pt 0.1 = a percentage within 0.1 point.
    Factory entry points only (quarterly.py / deepdive.py factory path); the hospital path stays exact."""
    t = (js or {}).get("number_tolerance") or {}
    if not t or t.get("enabled") is False:
        return None
    return {"amt_rel": float(t.get("amt_rel") or 0), "pct_pt": float(t.get("pct_pt") or 0)}


def _nearest(v, pool, tol, is_pct):
    """closest pool value (2-decimal entries) within the tolerance, else None"""
    best = None
    for d, x in pool:
        if d != 2:
            continue
        lim = tol["pct_pt"] if is_pct else tol["amt_rel"] * abs(x)
        if lim > 0 and abs(x - v) <= lim and (best is None or abs(x - v) < abs(best - v)):
            best = x
    return best


def nearest_hint(tok, amounts, pcts):
    """' (nearest in pack: 1,236.40, -0.2%)' for a failed token: lets the writer fix it in one step without
    re-reading files. A hint, not a pass - the number still fails."""
    s = str(tok).replace(",", "").replace("−", "-").strip()
    is_pct = s.endswith("%")
    try:
        v = abs(float(s.rstrip("%").strip()))
    except ValueError:
        return ""
    vals = [x for d, x in (pcts if is_pct else amounts) if d == 2]
    if not vals:
        return ""
    x = min(vals, key=lambda y: abs(y - v))
    diff = ("%+.2f pt" % (v - x)) if is_pct else ("%+.1f%%" % ((v - x) / x * 100) if x else "")
    return " (nearest in pack: %s%s, %s)" % ("{:,.2f}".format(x), "%" if is_pct else "", diff)


def _numbers_ok(text, amounts, pcts, tol=None, near=None):
    """-> tokens not traceable to the pack. tol (see tolerance()) lets near numbers pass; each such pass is
    appended to `near` as 'token ≈ value' so check can show it (never silent)."""
    bad = []
    t = re.sub(r"\[[^\]]*\]", "", text)            # [คำนวณ: ...] formulas restate inputs
    t = PERIOD_RE.sub("", t)
    t = TH_DATE_RE.sub("", t)
    t = re.sub(r"\b25\d\d\b|\b20\d\d\b", "", t)    # years
    for m in NUM_RE.finditer(t):
        tok = m.group(0)
        s = tok.replace(",", "").replace("−", "-").strip()
        is_pct = s.endswith("%") or bool(re.match(r"\s*(pt|จุด)\b", t[m.end():]))   # "+10.8 pt" = percentage points
        s = s.rstrip("%").strip()
        try:
            v = abs(float(s))
        except ValueError:
            continue
        dec = len(s.split(".")[1]) if "." in s else 0
        if not is_pct and dec == 0 and v <= 12:
            continue
        pool = pcts if is_pct else amounts
        if (dec, round(v, dec)) in pool:
            continue
        if dec == 0 and any((1, round(x, 1)) in pool for x in (v - 0.5, v - 0.25, v, v + 0.25, v + 0.4)):
            continue
        if tol:
            hit = _nearest(v, pool, tol, is_pct)
            if hit is not None:
                if near is not None:
                    near.append("%s ≈ %s%s" % (tok.strip(), "{:,.2f}".format(hit), "%" if is_pct else ""))
                continue
        bad.append(tok.strip())
    return bad


def _items(x):
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


def _text(it):
    return it.get("text", "") if isinstance(it, dict) else str(it)


def all_strings(o):
    """every string in a JSON value, keys included (memory.md L26)"""
    if isinstance(o, str):
        yield o
    elif isinstance(o, list):
        for x in o:
            yield from all_strings(x)
    elif isinstance(o, dict):
        for k, x in o.items():
            yield str(k)
            yield from all_strings(x)


def check(pk, nar, tol=None, near=None, hint=False):
    """-> list of problems (empty = CLEAN). tol / near: see _numbers_ok; hint: add nearest_hint (factory only)."""
    P = []
    if not isinstance(nar, dict):
        return ["narrative is not a JSON object"]
    if nar.get("ticker") and nar["ticker"] != pk["ticker"]:
        P.append("ticker %s ≠ data pack %s" % (nar["ticker"], pk["ticker"]))
    if nar.get("quarter") != pk["quarter"]["period"]:
        P.append("quarter must be \"%s\" (narrative says %r)" % (pk["quarter"]["period"], nar.get("quarter")))
    if any(CTRL.search(x) for x in all_strings(nar)):      # not json.dumps: it escapes  to  (memory.md L26)
        P.append("control characters in the narrative (broken Windows path? memory.md L11)")
    if not _text(nar.get("verdict") or "").strip():
        P.append("verdict is empty")
    amounts, pcts = pack_numbers(pk)

    def visit(it, path):
        if isinstance(it, dict):
            if it.get("src") or it.get("external"):
                return
            it = it.get("text", "")
        for tok in _numbers_ok(str(it), amounts, pcts, tol, near):
            P.append("%s: '%s' not in data pack — add \"src\" (file + page/line) or [คำนวณ: ...]%s"
                     % (path, tok, nearest_hint(tok, amounts, pcts) if hint else ""))
    for key in ("verdict", "pl_notes", "mix_notes", "balance_flags"):
        for i, it in enumerate(_items(nar.get(key))):
            visit(it, "%s[%d]" % (key, i))
    # §2 thesis: every kill criterion judged, none blank
    th = pk.get("thesis") or {}
    ids = [k["id"] for k in th.get("kill_criteria") or []]
    got = {}
    for i, k in enumerate(nar.get("thesis_check") or []):
        if not isinstance(k, dict) or k.get("id") not in ids:
            P.append("thesis_check[%d]: id must be one of %s" % (i, ", ".join(ids) or "(no kill criteria in thesis.md)"))
            continue
        got[k["id"]] = k
        if k.get("status") not in STATUSES:
            P.append("thesis_check %s: status must be one of %s" % (k["id"], "/".join(STATUSES)))
        if k.get("status") != "n/a" and not (k.get("actual") and k.get("src")):
            P.append("thesis_check %s: needs \"actual\" (what this quarter shows) and \"src\"" % k["id"])
    for k in ids:
        if k not in got:
            P.append("thesis_check: %s not judged (none may be left blank; use status n/a + why)" % k)
    # §6 Oppday: only sources that exist, every item cited
    S = pk["banner"]["sources"]
    have = [d["file"] for k in ("slides", "transcript") for d in S[k]["docs"]]
    if S["slides"]["found"]:                 # the chart reader's work copy of the same deck
        have.append("oppday_%d_Q%d_" % (pk["quarter"]["ce"], pk["quarter"]["q"]))
    op = nar.get("oppday") or {}
    for part in ("metrics", "guidance", "qa"):
        for i, it in enumerate(_items(op.get(part))):
            src = it.get("src") if isinstance(it, dict) else None
            if not src:
                P.append("oppday.%s[%d]: Tier 2 item needs src (slides page or transcript line)" % (part, i))
            elif not any(h in src or Path(h).stem.split("_slides")[0] in src for h in have):
                P.append("oppday.%s[%d]: src %r is not this quarter's Oppday file (%s)" % (part, i, src, ", ".join(have) or "none in the lake"))
    topics = op.get("topics") or {}
    if not isinstance(topics, dict):
        P.append("oppday.topics must be an object {\"6.1\": [...], ..., \"6.6\": [...]}")
        topics = {}
    for key, its in topics.items():
        if key not in ("6.1", "6.2", "6.3", "6.4", "6.5", "6.6"):
            P.append("oppday.topics: unknown key %r (use 6.1 .. 6.6)" % key)
        for i, it in enumerate(_items(its)):
            if not (isinstance(it, dict) and it.get("src")):
                P.append("oppday.topics.%s[%d]: needs src (deck page, transcript line or the topics json)" % (key, i))
    for i, w in enumerate(nar.get("watchlist") or []):
        if not (isinstance(w, dict) and w.get("trigger") and w.get("threshold")):
            P.append("watchlist[%d]: needs trigger and threshold (a measurable test)" % i)
        else:
            visit({"text": "%s %s" % (w.get("why", ""), w.get("threshold", ""))} if not w.get("src") else w, "watchlist[%d]" % i)
    if not nar.get("watchlist"):
        P.append("watchlist is empty")
    P.extend(check_external(pk, nar))
    return P


def _watch_refs(nar):
    out = set()
    for w in nar.get("watchlist") or []:
        if isinstance(w, dict):
            out.update(_items(w.get("ext")))
    return out


def check_external(pk, nar):
    """§8: every item the script found after the quarter end is compared, claim by claim (memory.md L12)."""
    ex = pk.get("external")
    if ex is None:
        return []
    P, items = [], {x["id"]: x for x in ex.get("items") or []}
    watched, seen = _watch_refs(nar), set()
    for i, e in enumerate(_items(nar.get("external"))):
        where = "external[%d]" % i
        if not isinstance(e, dict) or not e.get("ref"):
            P.append("%s: needs {\"ref\": <id from the data pack>, ...} (old free-text items are not accepted)" % where)
            continue
        ref, st = e["ref"], e.get("status") or ("compared" if e.get("claims") else None)
        where = "external %s" % ref
        if ref not in items:
            P.append("%s: not an item of this data pack (run quarterly.py data; ids: external_sources.py)" % where)
            continue
        if ref in seen:
            P.append("%s: listed twice" % where)
        seen.add(ref)
        if st not in EXT_ENTRY:
            P.append("%s: status must be one of %s" % (where, "/".join(EXT_ENTRY)))
            continue
        if st in ("no_claim", "same_as") and not e.get("note"):
            P.append("%s: %s needs a note (why nothing to compare)" % (where, st))
        if st == "same_as" and e.get("same_as") not in items:
            P.append("%s: same_as must name another item of this data pack" % where)
        if st == "unread":
            if items[ref]["readable"]:
                P.append("%s: the file is readable — compare it (unread is only for files without text)" % where)
            if ref not in watched:
                P.append("%s: unread item needs a watchlist row with \"ext\": [\"%s\"]" % (where, ref))
        if st != "compared":
            continue
        claims = _items(e.get("claims"))
        if not claims:
            P.append("%s: compared but no claims" % where)
        for j, c in enumerate(claims):
            cw = "%s claim %d" % (where, j + 1)
            if not isinstance(c, dict) or not c.get("text") or c.get("status") not in EXT_CLAIM:
                P.append("%s: needs text and status (%s)" % (cw, "/".join(EXT_CLAIM)))
                continue
            if c["status"] in ("confirmed", "differs") and not (c.get("ours") and c.get("src")):
                P.append("%s: %s needs \"ours\" (our number/fact) and \"src\" (Tier 1/3 file + line/page)" % (cw, c["status"]))
            if c["status"] == "unverified" and ref not in watched:
                P.append("%s: unverified needs a watchlist row with \"ext\": [\"%s\"]" % (cw, ref))
            if c["status"] == "gap" and not c.get("action"):
                P.append("%s: gap needs \"action\" (where it goes: §2 / §7 / propose thesis.md change)" % cw)
    for ref in items:
        if ref not in seen:
            P.append("external %s: found in the lake after the quarter end but not compared (memory.md L12)" % ref)
    for r in sorted(watched - set(items)):
        P.append("watchlist ext %r: not an item of this data pack" % r)
    return P


# ------------------------------------------------------------------ automatic placeholders
def auto_narrative(pk):
    h = {r["id"]: r for r in pk["headline"]}
    rev, cnp, gpm = h["rev"], h["core_np"], h["gpm"]
    v = ("รายได้ค่ารักษา %s ลบ. (%s YoY, %s QoQ), GPM %s (%s YoY), กำไรปกติ %s ลบ. (%s YoY, %s QoQ). "
         "ยังไม่มีการตีความ — นักวิเคราะห์ต้องเขียน verdict ใน narrative" % (
             n2(rev["cur"]), p1(rev["yoy"], 1), p1(rev["qoq"], 1), p1(gpm["cur"]), pt(gpm["yoy_pt"]), n2(cnp["cur"]), p1(cnp["yoy"], 1), p1(cnp["qoq"], 1)))
    th = pk.get("thesis") or {}
    return {"_auto": True, "ticker": pk["ticker"], "quarter": pk["quarter"]["period"], "verdict": v,
            "thesis_check": [{"id": k["id"], "status": "ยังไม่ประเมิน", "actual": "—"} for k in th.get("kill_criteria") or []],
            "watchlist": [{"trigger": "%s: %s" % (k["id"], k["what"]), "threshold": k["criterion"], "why": "จาก kill criteria ใน thesis.md",
                           "src": k["src"]} for k in th.get("kill_criteria") or []]}


# ------------------------------------------------------------------ markdown
def _it_md(it, tier2=False):
    t = _text(it)
    tags = []
    if isinstance(it, dict):
        if it.get("src"):
            tags.append("`%s`" % it["src"])
        if it.get("external"):
            tags.append("ภายนอก")
    if tier2:
        tags.append("ผู้บริหารกล่าว — Tier 2")
    return "- %s%s" % (t, (" — " + " · ".join(tags)) if tags else "")


def build_md(pk, nar, problems=()):
    auto = bool(nar.get("_auto"))
    T, qt, P = pk["ticker"], pk["quarter"], pk["periods"]
    q, qp, qy, yt, ytp = P["q"], P["pq"], P["py"], P["ytd"], P["ytd_py"]
    w = []
    w.append("# %s — รายงานรายไตรมาส %s" % (T, be(q)))
    w.append("")
    w.append("Mode 2 (quarterly update) · สร้าง %s · หน่วย ล้านบาท (ลบ.) ยกเว้นระบุ · งบรวม · Tier 1 = งบ/MD&A, Tier 2 = Oppday/company visit (ผู้บริหารกล่าว), Tier 3 = โบรกเกอร์/ThaiVI/guru" % datetime.now().strftime("%Y-%m-%d %H:%M"))
    w.append("")
    w.append("> เอกสารนี้เป็นการจัดข้อมูลเพื่อการวิเคราะห์ ไม่ใช่คำแนะนำซื้อขาย เจ้าของเป็นผู้ตัดสินใจ")
    if auto:
        w.append(">\n> **%s**" % AUTO)
    w.append("")

    # §1
    w.append(pk["banner_md"].rstrip())
    integ = pk.get("integrity") or []
    hard = [f for f in integ if f["level"] in ("stop", "warn")]
    soft = [f for f in integ if f["level"] == "info"]
    w.append("")
    w.append("**คุณภาพข้อมูล (สคริปต์ตรวจ):** %d เตือน · %d ข้อสังเกต" % (len(hard), len(soft)))
    if hard:
        w.append("")
        w.append("| ระดับ | รหัส | รายละเอียด |")
        w.append("|---|---|---|")
        for f in hard:
            w.append("| %s | %s | %s%s |" % ("⛔" if f["level"] == "stop" else "⚠️", f["code"], esc_md(f["text"]), (" `%s`" % f["src"]) if f.get("src") else ""))
    if soft:
        w.append("")
        w.append("<details><summary>ข้อสังเกต (%d)</summary>\n" % len(soft))
        for f in soft:
            w.append("- %s: %s" % (f["code"], esc_md(f["text"])))
        w.append("\n</details>")
    ex = pk.get("external")
    if ex is not None:
        its = ex.get("items") or []
        w.append("")
        w.append("**แหล่งภายนอกหลังสิ้นงวด (%s ถึง %s, สคริปต์หาเอง):** %d รายการ — %s; เทียบทีละข้อใน §8%s" % (
            ex.get("quarter_end"), ex.get("today"), len(its),
            ", ".join("%s %d" % (EXT_KIND[k], n) for k in EXT_KIND for n in [sum(1 for x in its if x["kind"] == k)] if n) or "ไม่มี",
            (" · ⚠️ อ่านไม่ได้ %d ไฟล์ (ไม่มี .txt)" % len(ex.get("unread") or [])) if ex.get("unread") else ""))
    w.append("")

    # §2
    w.append("## 2. สรุปผู้บริหาร และการตรวจ thesis / kill criteria")
    w.append("")
    for it in _items(nar.get("verdict")):
        w.append(_text(it) + ((" `%s`" % it["src"]) if isinstance(it, dict) and it.get("src") else ""))
        w.append("")
    th = pk.get("thesis")
    w.append("")
    if th:
        jc = {k["id"]: k for k in nar.get("thesis_check") or [] if isinstance(k, dict)}
        w.append("Thesis: `%s` (%s)" % (th["file"], th.get("last_updated") or ""))
        w.append("")
        w.append("| # | ถ้าเกิดแปลว่า thesis ผิด | เกณฑ์ | ค่าใน thesis.md | ไตรมาสนี้ | สถานะ |")
        w.append("|---|---|---|---|---|---|")
        for k in th["kill_criteria"]:
            j = jc.get(k["id"], {})
            w.append("| %s | %s | %s | %s | %s%s | %s |" % (k["id"], esc_md(k["what"]), esc_md(k["criterion"]), esc_md(k["now"]),
                                                        esc_md(j.get("actual", "—")), (" `%s`" % j["src"]) if j.get("src") else "", j.get("status", "—")))
        if th.get("expectations"):
            w.append("")
            w.append("| ไตรมาส | ความคาดหวัง (เขียนก่อนงบ) | ผล | Held? |")
            w.append("|---|---|---|---|")
            ec = {e.get("quarter"): e for e in nar.get("expectation_check") or [] if isinstance(e, dict)}
            for e in th["expectations"]:
                x = ec.get(e["quarter"], {})
                w.append("| %s | %s | %s | %s |" % (e["quarter"], esc_md(e["expectation"]), esc_md(x.get("text") or e["result"] or "—"), x.get("held") or e["held"] or "—"))
        w.append("")
        w.append("_การแก้ thesis.md / kill criteria เป็นการตัดสินใจของเจ้าของ (S9) — รายงานนี้แค่ตรวจเทียบ_")
    else:
        w.append("_ไม่มี references/thesis.md_")
    w.append("")

    # §3
    w.append("## 3. งบกำไรขาดทุน: %s เทียบ YoY และ QoQ" % be(q))
    w.append("")
    w.append("| รายการ | %s | %s | %s | YoY | QoQ | %s | %s | YTD YoY |" % (be(qy), be(qp), be(q), be(ytp), be(yt)))
    w.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in pk["headline"]:
        if r["kind"] == "pct":
            vals = [p1(r[k]) for k in ("py", "pq", "cur")]
            ch = [pt(r["yoy_pt"]), pt(r["qoq_pt"])]
            y = [p1(r["ytd_py"]), p1(r["ytd"]), pt(r["ytd_pt"])]
        else:
            vals = [n2(r[k]) for k in ("py", "pq", "cur")]
            def c(k, ka):
                if r.get(k) is not None:
                    return p1(r[k], 1)
                return ("Δ %s" % n2(r[ka])) if r.get(ka) is not None else "—"
            ch = [c("yoy", "yoy_abs"), c("qoq", "qoq_abs")]
            y = [n2(r["ytd_py"]), n2(r["ytd"]), c("ytd_yoy", "ytd_abs")]
        bold = r["id"] in ("rev", "gp", "core_pbt", "core_np")
        lab = "**%s**" % r["label"] if bold else r["label"]
        w.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (lab, *vals, *ch, *y))
    s = pk.get("seasonality") or {}
    w.append("")
    notes = ["ไตรมาสเดี่ยวเทียบไตรมาสเดี่ยว (3 เดือน); CFO/D&A/ECL/capex รายไตรมาส = ยอดสะสมหักงวดก่อน (งบกระแสเงินสดระหว่างกาลมีแต่ยอดสะสม)",
             "กระทบยอด Q1..Q%s = %s: %s" % (q[-1], be(yt), ", ".join("%s %s" % (x["key"], x["status"]) for x in pk.get("ytd_recon") or [])),
             "% ที่ฐานติดลบหรือเป็นศูนย์แสดงเป็น Δ ลบ."]
    if s.get("note"):
        notes.insert(0, "**%s**" % s["note"])
    for x in notes:
        w.append("<sub>%s</sub>  " % x)
    w.append("")
    for it in _items(nar.get("pl_notes")):
        w.append(_it_md(it))
    if auto:
        w.append("- _%s: คำอธิบายสาเหตุ (MD&A) ยังไม่ได้เขียน_" % AUTO)
    w.append("")

    # §4
    m = pk["mix"]
    w.append("## 4. โครงสร้างรายได้ และบันไดมาร์จิ้น (YoY / QoQ)")
    w.append("")
    w.append("| กลุ่ม | %s | %s | %s | YoY | QoQ | สัดส่วน %s |" % (be(qy), be(qp), be(q), be(q)))
    w.append("|---|---:|---:|---:|---:|---:|---:|")
    for r in m["rows"]:
        w.append("| %s | %s | %s | %s | %s | %s | %s |" % (r["label"], n2(r["py"]), n2(r["pq"]), n2(r["cur"]), p1(r["yoy"], 1), p1(r["qoq"], 1), p1(r["share"]) if r["share"] is not None else "—"))
    tots = m.get("totals") or {}
    if all(tots.get(x) for x in (qy, qp, q)):
        w.append("| _รวม (เทียบรายได้ในงบ)_ | %s | %s | %s | | | |" % tuple(
            "%s (%s)" % (n2(tots[x]["mix_total"]), "ตรง" if abs(tots[x]["diff"] or 0) <= 1 else "ต่าง %s" % n2(tots[x]["diff"])) for x in (qy, qp, q)))
    w.append("")
    for per in (q, qp, qy):
        sx = m["sources"][per]
        w.append("<sub>ที่มา %s: %s · **%s** · MD&A recon %s — %s</sub>  " % (be(per), sx["from"], sx["tier"], sx["mda_recon"] or "—", esc_md(sx["src"])[:220]))
    w.append("")
    w.append("| มาร์จิ้น | %s | %s | %s |" % (be(qy), be(qp), be(q)))
    w.append("|---|---:|---:|---:|")
    lad = {x["period"]: x for x in m["ladder"]}
    for k, lab in (("gpm", "กำไรขั้นต้น / รายได้"), ("sga_pct", "SG&A / รายได้"), ("core_op_m", "กำไรจากการดำเนินงานหลัก / รายได้"),
                   ("core_pbt_m", "Core PBT / รายได้"), ("core_np_m", "กำไรปกติ / รายได้")):
        w.append("| %s | %s | %s | %s |" % (lab, p1(lad[qy][k]), p1(lad[qp][k]), p1(lad[q][k])))
    if s.get("note"):
        w.append("")
        w.append("<sub>QoQ ข้างบนต้องอ่านคู่กับฤดูกาล: %s</sub>" % s["note"])
    w.append("")
    for it in _items(nar.get("mix_notes")):
        w.append(_it_md(it))
    if auto:
        w.append("- _%s: เหตุของการเปลี่ยน mix (MD&A) ยังไม่ได้เขียน_" % AUTO)
    w.append("")

    # §5
    b = pk["balance"]
    w.append("## 5. Operating leverage, กระแสเงินสด และสัญญาณเตือนในงบดุล")
    w.append("")
    w.append("| D&A รายไตรมาส | " + " | ".join(be(x["q"]) for x in b["da"]) + " |")
    w.append("|---|" + "---:|" * len(b["da"]))
    w.append("| ค่าเสื่อมราคาและค่าตัดจำหน่าย | " + " | ".join(n2(x["da"]) for x in b["da"]) + " |")
    w.append("")
    ol = b.get("oplev") or {}
    for k, lab in (("yoy", "YoY"), ("qoq", "QoQ")):
        o = ol.get(k)
        if o:
            w.append("- Incremental GP margin %s: ΔGP %s / Δรายได้ %s = **%s** (GPM เฉลี่ย %s) — %s" % (
                lab, n2(o.get("d_gp")), n2(o.get("d_rev")), p1(o.get("igpm")), p1(o.get("gpm_avg")), o.get("class")))
    c = b["cash"]
    w.append("- CFO / กำไรสุทธิ: ไตรมาส %s / %s = **%s** · %s %s / %s = **%s**" % (
        n2(c["q"]["cfo"]), n2(c["q"]["np"]), n2(c["q"]["cfo_np"]), be(yt), n2(c["ytd"]["cfo"]), n2(c["ytd"]["np"]), n2(c["ytd"]["cfo_np"])))
    w.append("- Capex (เงินสดจ่ายซื้อ PPE): ไตรมาส %s · %s %s · FCF %s %s" % (n2(c["q"]["capex"]), be(yt), n2(c["ytd"]["capex"]), be(yt), n2(c["ytd"]["fcf"])))
    w.append("- ลูกหนี้การค้า (งบดุล) %s / %s / %s · วันเก็บหนี้ (DSO, ×4) %s / %s / %s วัน (%s / %s / %s)" % (
        n2(b["receivables_bs"][qy]), n2(b["receivables_bs"][qp]), n2(b["receivables_bs"][q]),
        n2(b["dso"][qy], 1), n2(b["dso"][qp], 1), n2(b["dso"][q], 1), be(qy), be(qp), be(q)))
    ar = b.get("ar")
    if ar:
        o3 = ar.get("over3") or {}
        w.append("- อายุลูกหนี้ [%s, `%s`]: ค้างเกิน 3 เดือน %s (สิ้นปีก่อน %s)" % (ar["method"], ar.get("file"), n2(o3.get("cur")), n2(o3.get("prior"))))
        if ar.get("sso_accrued"):
            x = ar["sso_accrued"]
            w.append("- รายได้ประกันสังคมค้างรับ %s (สิ้นปีก่อน %s) `%s`" % (n2(x["cur"]), n2(x["prior"]), x.get("src")))
        if ar.get("high_cost"):
            x = ar["high_cost"]
            w.append("- ในนั้น ค่ารักษาโรคค่าใช้จ่ายสูง (AdjRW>2) ค้างรับ %s (สิ้นปีก่อน %s) `%s`" % (n2(x["cur"]), n2(x["prior"]), x.get("src")))
    cm = b.get("commitments")
    if cm:
        w.append("- ภาระผูกพันรายจ่ายฝ่ายทุน %s (สิ้นปีก่อน %s) [%s/%s] `%s`" % (n2(cm["cons"]), n2(cm.get("cons_prior")), cm["reader"], cm.get("method"), cm["src"]))
        for it in cm.get("items") or []:
            w.append("  - %s: %s (สิ้นปีก่อน %s)" % (esc_md(it["label"])[:90], n2(it["cons"]), n2(it.get("cons_prior"))))
    else:
        w.append("- ภาระผูกพันรายจ่ายฝ่ายทุน: ไม่พบในหมายเหตุงบ")
    w.append("")
    for it in _items(nar.get("balance_flags")):
        w.append(_it_md(it))
    if auto:
        w.append("- _%s: การตีความสัญญาณเตือนยังไม่ได้เขียน_" % AUTO)
    w.append("")

    # §6
    o = pk["ops"]
    w.append("## 6. Oppday ตามหัวข้อในสไลด์ (Tier 2)")
    w.append("")
    w += topics_md(pk, nar)
    w.append("### 6.7 ตัวเลขดำเนินงาน, guidance และ Q&A")
    w.append("")
    for fl in pk["banner"]["flags"]:
        w.append("> **%s** — ดูรายการที่ขาดใน §1" % fl)
        w.append("")
    if o.get("slides"):
        ch = o["slides"]["charts"]
        w.append("กราฟจากสไลด์ `%s` ที่มีค่าของ %s (อ่านตามพิกัด — ชื่อ series ต้องกระทบยอดก่อนใช้, memory.md L2/L6):" % (o["slides"]["file"], be(q)))
        w.append("")
        w.append("| หน้า | หัวกราฟ | %s | %s | %s | อัตรา (%%) %s |" % (be(qy), be(qp), be(q), be(q)))
        w.append("|---|---|---:|---:|---:|---:|")
        for c2 in ch:
            bb, rr = c2.get("bars") or {}, c2.get("rate_pct") or {}
            names = [x for x in [c2.get("page_title")] + list(c2.get("titles") or []) if x]
            names = list(dict.fromkeys(names))[:3]
            w.append("| `%s` | %s | %s | %s | %s | %s |" % (c2["src"], esc_md(" / ".join(names)),
                                                       n2(bb.get("py")), n2(bb.get("pq")), n2(bb.get("cur")), n2(rr.get("cur"), 1) if rr else "—"))
        w.append("")
    if o.get("transcript"):
        w.append("คำบรรยาย: `%s` (%d บรรทัด) — %s" % (o["transcript"]["file"], o["transcript"]["lines"], o["transcript"]["note"]))
        w.append("")
    op = nar.get("oppday") or {}
    for part, lab in (("metrics", "ตัวเลขดำเนินงาน"), ("guidance", "Guidance / เป้าหมาย"), ("qa", "Q&A")):
        its = _items(op.get(part))
        if its:
            w.append("**%s**" % lab)
            w.append("")
            for it in its:
                w.append(_it_md(it, tier2=True))
            w.append("")
    if not o.get("slides") and not o.get("transcript"):
        w.append("_ไม่มีข้อมูล Oppday ของไตรมาสนี้ใน lake — ไม่มีตัวเลขดำเนินงาน / guidance / Q&A (ดูรายการใน §1)_")
        w.append("")
    elif auto:
        w.append("- _%s: สรุปตัวเลขดำเนินงาน / guidance / Q&A ยังไม่ได้เขียน_" % AUTO)
        w.append("")

    # §7
    w.append("## 7. สิ่งที่ต้องติดตามไตรมาสหน้า")
    w.append("")
    w.append("| สิ่งที่ติดตาม | เกณฑ์ที่วัดได้ | เหตุผล | ที่มา |")
    w.append("|---|---|---|---|")
    for x in nar.get("watchlist") or []:
        w.append("| %s | %s | %s | %s |" % (esc_md(x.get("trigger", "")), esc_md(x.get("threshold", "")), esc_md(x.get("why", "")), ("`%s`" % x["src"]) if x.get("src") else ""))
    if auto:
        w.append("")
        w.append("_%s: รายการข้างบนคัดมาจาก kill criteria โดยไม่ได้ปรับ_" % AUTO)
    w.append("")
    if problems:
        w.append("## ปัญหาจาก check")
        for x in problems:
            w.append("- " + x)
        w.append("")
    w.extend(external_md(pk, nar, auto))
    w.append("---")
    w.append("<sub>data pack `%s_quarterly_data_%s.json` (%s) · narrative: %s</sub>" % (T, qt["period"], pk["generated"], "อัตโนมัติ" if auto else "ผ่าน check"))
    return "\n".join(w) + "\n"


# ------------------------------------------------------------------ §6 by Oppday topic (oppday_topics.pack)
def _cell(c, d=2):
    if c.get("v") is None:
        return "—"
    v = "{:,.{d}f}".format(c["v"], d=d)
    return v + ("ᶜ" if c.get("derived") else "")


def _yoy(c, pct=False):
    y = c.get("yoy")
    if y is None:
        return "—"
    return ("%+.2f pt" % y) if pct else ("%+.1f%%" % (y * 100))


def _series_table(qs, rows, d=2, pct=False):
    """rows: [(label, cells)] -> a value row and a YoY row per series."""
    w = ["| รายการ | " + " | ".join(be(q) for q in qs) + " |", "|---|" + "---:|" * len(qs)]
    for lab, cells in rows:
        w.append("| %s | %s |" % (lab, " | ".join(_cell(c, d) for c in cells)))
        w.append("| &nbsp;&nbsp;YoY | %s |" % " | ".join(_yoy(c, pct) for c in cells))
    return w


def _whys(rows):
    ws = sorted({c["why"] for _, cells in rows for c in cells if c.get("v") is None and c.get("why")})
    return ["", "_— = %s_" % "; ".join(ws)] if ws else []


def _topic_notes(nar, key):
    its = _items(((nar.get("oppday") or {}).get("topics") or {}).get(key))
    return [_it_md(it) for it in its] + ([""] if its else [])    # our reading of Tier 2 data, not a management quote


def _band_rank(b):
    """'up >100%' -> 100, 'down >30%' -> -30 (for sorting)."""
    n = int(re.sub(r"\D", "", b) or 0)
    return n if b.startswith("up") else -n


def topics_md(pk, nar):
    ot = pk.get("oppday_topics") or {}
    qs = ot.get("quarters") or []
    src = ot.get("sources") or {}
    w = ["ทุกตารางย้อนหลัง %d ไตรมาส อ่านจากสไลด์ Oppday ตามพิกัด (`oppday_topics.py`, `oppday_ops.py`, `oppday_chart_extract.py`) — "
         "Tier 2 คำของบริษัท ไม่ผ่านผู้สอบบัญชี; ᶜ = คำนวณ (Q4 = ทั้งปี − 9 เดือน, Q2 = 6 เดือน − Q1); งบการเงินชนะเมื่อขัดกัน" % len(qs), ""]
    for m in ot.get("missing") or []:
        w += ["> ไม่มีข้อมูล: %s" % m, ""]
    # 6.1
    cb = ot.get("centre_bands")
    w += ["### 6.1 ศูนย์แพทย์เฉพาะทาง: กลุ่มที่โตและกลุ่มที่ลดลง", ""]
    if cb:
        cq = cb["quarters"]
        w += ["สไลด์แสดงเป็น **ช่วงการเติบโตต่อคลินิก ไม่มีจำนวนเงิน** มีเฉพาะ deck ที่ระบุ — อ่านจากภาพโดย AI (สถานะ: %s) · ที่มา %s" % (
            ", ".join(x or "?" for x in cb["status"]), ", ".join("`%s`" % s for s in cb["src"])), "",
              "| คลินิก / ศูนย์ | " + " | ".join(be(q) for q in cq) + " |", "|---|" + "---|" * len(cq)]
        rows = sorted(cb["bands"].items(), key=lambda kv: [-_band_rank(kv[1][q]) if q in kv[1] else 0 for q in reversed(cq)])
        for name, b in rows:
            w.append("| %s | %s |" % (name, " | ".join((("▲ " if b[q].startswith("up") else "▼ ") + b[q].split(" ", 1)[1]) if q in b else "·" for q in cq)))
        w += ["", "_· = ไม่อยู่ในสไลด์ไตรมาสนั้น (ไม่ได้แปลว่าไม่เปลี่ยน); ฐานเทียบไม่ได้ระบุบนสไลด์ (อ่านว่า YoY — รอยืนยัน)_", ""]
    else:
        w += ["_ยังไม่ได้อ่านภาพ_", ""]
    w += _topic_notes(nar, "6.1")
    # 6.2
    bh = ot.get("by_hospital") or {}
    hn = dict(ot.get("hospitals") or {}, consolidated="รวม (งบรวม)")
    w += ["### 6.2 ผลประกอบการรายโรงพยาบาล (ล้านบาท)", ""]
    for u in ("omnoi", "nongkhaem", "samutsakhon", "yaekfaichai", "consolidated"):
        if u not in bh:
            continue
        it = bh[u]
        gpm = [{"v": (g["v"] / r["v"] * 100) if g.get("v") is not None and r.get("v") else None,
                "derived": g.get("derived") or r.get("derived"), "why": g.get("why")} for g, r in zip(it["gp"], it["rev"])]
        for i, c in enumerate(gpm):
            c["yoy"] = (c["v"] - gpm[i - 4]["v"]) if i >= 4 and c["v"] is not None and gpm[i - 4]["v"] is not None else None
        rows = [("รายได้", it["rev"]), ("กำไรขั้นต้น", it["gp"]), ("SG&A", it["sga"]), ("EBITDA", it["ebitda"]), ("กำไรสุทธิ", it["np"])]
        w += ["**%s**" % hn.get(u, u), ""] + _series_table(qs, rows)
        w += ["| GPM (%%) | %s |" % " | ".join(_cell(c) for c in gpm), "| &nbsp;&nbsp;YoY | %s |" % " | ".join(_yoy(c, True) for c in gpm)]
        w += _whys(rows) + [""]
    w += ["_อ้อมน้อย = งบเฉพาะกิจการ ไม่รวมเงินปันผลจากบริษัทย่อย (หมายเหตุบนสไลด์); ผลรวม 4 โรงพยาบาล − งบรวม = รายการระหว่างกัน_",
          "", "ที่มา: " + ", ".join("`%s`" % s for s in src.get("by_hospital") or []), ""]
    w += _topic_notes(nar, "6.2")
    # 6.3
    bo = ot.get("by_operation") or {}
    labs = (("selfpay_ins", "Self-pay & ประกัน"), ("checkup", "ตรวจสุขภาพเคลื่อนที่"), ("heart", "ศูนย์หัวใจวิชัยเวชฯ (คู่สัญญาภาครัฐ)"),
            ("sso", "ประกันสังคม"))
    rows = [(lab, bo[k]) for k, lab in labs if k in bo]
    w += ["### 6.3 รายได้ตามกลุ่มลูกค้า — Revenue by Operation (ล้านบาท)", ""] + _series_table(qs, rows) + _whys(rows)
    w += ["", "กระทบยอด: Self-pay & ประกัน + ตรวจสุขภาพ + ศูนย์หัวใจ = รายได้กลุ่มลูกค้าทั่วไป (OPD + IPD) ใน MD&A; ประกันสังคม = บรรทัด SSO ใน MD&A "
          "(ผลตรวจรายไตรมาสอยู่ใน `%s_oppday_topics.json`)" % pk["ticker"],
          "", "ที่มา: " + ", ".join("`%s`" % s for s in src.get("by_operation") or []), ""]
    w += _topic_notes(nar, "6.3")
    # 6.4
    op = ot.get("ops") or {}
    rows = [(lab, op[k]) for k, lab in (("opd_visits", "ผู้ป่วยนอก (ครั้ง)"), ("ipd_days", "วันนอนผู้ป่วยใน")) if k in op]
    rates = [(lab, op[k]) for k, lab in (("opd_utilization_pct", "อัตราการใช้บริการ OPD (%)"), ("occupancy_pct", "อัตราครองเตียง (%)")) if k in op]
    w += ["### 6.4 ผู้ป่วยนอก ผู้ป่วยใน และอัตราการใช้บริการ", ""] + _series_table(qs, rows, d=0) + _whys(rows) + [""]
    w += _series_table(qs, rates, pct=True) + _whys(rates)
    w += ["", "_อัตราครองเตียงขึ้นกับจำนวนเตียงที่ใช้เป็นฐาน — ดู `derived` / `base_checks` ใน `%s_ops_metrics.json` ก่อนอ่านว่า demand ลด_" % pk["ticker"], ""]
    w += _topic_notes(nar, "6.4")
    # 6.5
    bills = [(lab, op[k]) for k, lab in (("per_bill_opd_baht", "OPD (บาทต่อใบเสร็จ)"), ("per_bill_ipd_baht", "IPD (บาทต่อใบเสร็จ)")) if k in op]
    w += ["### 6.5 ค่าใช้จ่ายต่อใบเสร็จ (รายได้ต่อบิล)", ""] + _series_table(qs, bills, d=0) + _whys(bills)
    w += ["", "_เทียบไตรมาสเดียวกันปีก่อนเท่านั้น (ฤดูกาล) — analysis_rules §3e_", ""]
    w += _topic_notes(nar, "6.5")
    # 6.6
    nat = ot.get("nature") or {}
    nl = (("exp_staff", "เงินเดือนและผลประโยชน์พนักงาน"), ("exp_da", "ค่าเสื่อมราคา"), ("exp_doctor", "ค่าธรรมเนียมแพทย์"),
          ("exp_referral", "ค่ารักษาพยาบาลส่งต่อ"), ("exp_medicine", "ยา เวชภัณฑ์และวัสดุ"))
    rows = [(lab + " (% รายได้)", nat[k]) for k, lab in nl if k in nat]
    w += ["### 6.6 ค่าใช้จ่ายตามลักษณะเทียบรายได้ (%)", ""] + _series_table(qs, rows, pct=True) + _whys(rows)
    w += ["", "_ตัวหาร = รายได้บนสไลด์เดียวกัน; จำนวนเงินและการกระทบยอดกับงบอยู่ในแท็บ Nature รายไตรมาส ของ workbook_", ""]
    w += _topic_notes(nar, "6.6")
    bad = ot.get("checks") or []
    if bad:
        w += ["**ผลกระทบยอดที่ไม่ผ่าน (%d จาก %d) — เจ้าของตัดสิน:**" % (len(bad), ot.get("checks_n") or 0), ""]
        w += ["- %s %s: a=%s b=%s" % (c["result"], esc_md(c["check"]), c["a"], c["b"]) for c in bad] + [""]
    own = ot.get("owner") or []
    if own:
        w += ["**เจ้าของตัดสินแล้ว (%d):**" % len(own), ""]
        w += ["- %s: a=%s b=%s → ใช้ %s (%s)" % (esc_md(c["check"]), c["a"], c["b"], c["use"], c.get("decided") or "owner")
              for c in own] + [""]
    return w

def external_md(pk, nar, auto):
    ex = pk.get("external")
    if ex is None:
        return []
    items = ex.get("items") or []
    w = ["## 8. เทียบกับแหล่งหลังสิ้นงวด (company visit Tier 2 · โบรกเกอร์/ThaiVI/guru Tier 3)", "",
         "สคริปต์หาทุกไฟล์ที่ลงวันที่หลัง %s · ไม่ใช้ราคาเป้า คำแนะนำ หรือ upside · ประมาณการของภายนอกเป็นความคาดหวัง ไม่ใช่ข้อเท็จจริง" % ex.get("quarter_end"), ""]
    if not items:
        return w + ["_ไม่มีแหล่งภายนอกหลังสิ้นงวด_", ""]
    ent = {e["ref"]: e for e in _items(nar.get("external")) if isinstance(e, dict) and e.get("ref")}
    w += ["| แหล่ง | ข้อกล่าวอ้าง | สถานะ | ของเรา | ที่มาของเรา |", "|---|---|---|---|---|"]
    n = {k: 0 for k in EXT_CLAIM}
    for x in items:
        who = "%s %s%s" % (x["date"], EXT_KIND[x["kind"]], (" · %s%s" % (x.get("author"), " ⭐" if x.get("trusted") else "")) if x.get("author") else "")
        lab = "%s · `%s`" % (who, x["file"])
        e = ent.get(x["id"])
        if not e:
            w.append("| %s | — | %s | — | — |" % (lab, ("_%s: ยังไม่ได้เทียบ_" % AUTO) if auto else "ยังไม่ได้เทียบ"))
            continue
        st = e.get("status") or "compared"
        if st != "compared":
            txt = {"no_claim": "ไม่มีข้อกล่าวอ้างให้เทียบ", "same_as": "ซ้ำกับ `%s`" % e.get("same_as"),
                   "unread": "⚠️ อ่านไม่ได้ (ไม่มี .txt) — อยู่ใน watchlist"}.get(st, st)
            w.append("| %s | %s | %s | — | — |" % (lab, esc_md(e.get("note", "")), txt))
            continue
        for j, c in enumerate(_items(e.get("claims"))):
            n[c.get("status")] = n.get(c.get("status"), 0) + 1
            extra = (" → %s" % c["action"]) if c.get("action") else ""
            w.append("| %s | %s | %s%s | %s | %s |" % (lab if j == 0 else "″", esc_md(c.get("text", "")), EXT_CLAIM.get(c.get("status"), "?"), esc_md(extra),
                                                    esc_md(c.get("ours", "")), ("`%s`" % c["src"]) if c.get("src") else ""))
    w += ["", "สรุป: " + " · ".join("%s %d" % (EXT_CLAIM[k], n.get(k, 0)) for k in EXT_CLAIM), ""]
    return w


# ------------------------------------------------------------------ html (small Markdown subset used above)
CSS = """
:root{--bg:#fbfaf7;--fg:#1f2328;--muted:#5d646b;--line:#d9d6cf;--head:#f0ede6;--warn:#fff4d6;--accent:#1d5c8f;--code:#efece5;--zebra:#f3f1ec;--hover:#e8eef5;--sel:#cfe0f3}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#16181b;--fg:#e6e3dd;--muted:#a3a8ad;--line:#33373c;--head:#202327;--warn:#3a3320;--accent:#7fb3e0;--code:#24272b;--zebra:#1c1f23;--hover:#222a33;--sel:#2b3d52}}
:root[data-theme=dark]{--bg:#16181b;--fg:#e6e3dd;--muted:#a3a8ad;--line:#33373c;--head:#202327;--warn:#3a3320;--accent:#7fb3e0;--code:#24272b;--zebra:#1c1f23;--hover:#222a33;--sel:#2b3d52}
body{background:var(--bg);color:var(--fg);font:15px/1.6 "Sarabun","Noto Sans Thai",system-ui,sans-serif;margin:0;padding:24px 16px}
main{max-width:1100px;margin:0 auto}h1{font-size:1.6em;margin:.2em 0}h2{font-size:1.25em;border-bottom:2px solid var(--line);padding-bottom:4px;margin-top:2em;color:var(--accent)}
table{border-collapse:collapse;width:100%;margin:.6em 0;font-size:.92em;display:block;overflow-x:auto}th,td{border:1px solid var(--line);padding:4px 8px;vertical-align:top}
th{background:var(--head);text-align:left}td.r{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
blockquote{background:var(--warn);border-left:4px solid #c9a227;margin:.8em 0;padding:.4em 1em}code{background:var(--code);padding:0 3px;border-radius:3px;font-size:.85em}
sub{color:var(--muted);font-size:.82em}details{margin:.5em 0}summary{cursor:pointer;color:var(--muted)}ul{padding-left:1.3em}
tr:nth-child(even) td{background:var(--zebra)}tr:hover td{background:var(--hover)}tr td{cursor:pointer}tr.sel td{background:var(--sel)}
tr.yoy td{color:var(--muted);font-size:.9em}tr.yoy td:first-child{padding-left:1.6em}
"""


# click a table row to highlight it (click again to clear); several rows may stay highlighted
JS_ROWS = "document.addEventListener('click',function(e){var r=e.target.closest('tr');if(r&&r.querySelector('td'))r.classList.toggle('sel')});"


def _inline(t):
    t = H.escape(t, quote=False).replace("&amp;nbsp;", "&nbsp;")
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"(?<![\w*])_([^_]+)_(?![\w*])", r"<i>\1</i>", t)
    for tag in ("sub", "details", "summary"):
        t = t.replace("&lt;%s&gt;" % tag, "<%s>" % tag).replace("&lt;/%s&gt;" % tag, "</%s>" % tag)
    return t


def md_to_html(md, title):
    out, i, L = [], 0, md.split("\n")
    while i < len(L):
        ln = L[i]
        if ln.startswith("|"):
            rows = []
            while i < len(L) and L[i].startswith("|"):
                rows.append([c.strip() for c in L[i].strip().strip("|").split("|")])
                i += 1
            align = rows[1] if len(rows) > 1 and all(re.fullmatch(r":?-+:?", c) for c in rows[1]) else None
            body = rows[2:] if align else rows[1:]
            out.append("<table><tr>%s</tr>" % "".join("<th>%s</th>" % _inline(c) for c in rows[0]))
            for r in body:
                out.append("<tr%s>%s</tr>" % (' class="yoy"' if r and r[0].replace("&nbsp;", "").strip() == "YoY" else "", "".join('<td%s>%s</td>' % (' class="r"' if align and k < len(align) and align[k].endswith(":") else "", _inline(c)) for k, c in enumerate(r))))
            out.append("</table>")
            continue
        if ln.startswith("> ") or ln == ">":
            buf = []
            while i < len(L) and (L[i].startswith(">")):
                buf.append(L[i][1:].strip())
                i += 1
            out.append("<blockquote>%s</blockquote>" % "<br>".join(_inline(x) for x in buf if x))
            continue
        if re.match(r"^\s*- ", ln):
            out.append("<ul>")
            while i < len(L) and re.match(r"^\s*- ", L[i]):
                out.append("<li>%s</li>" % _inline(re.sub(r"^\s*- ", "", L[i])))
                i += 1
            out.append("</ul>")
            continue
        m = re.match(r"^(#{1,3}) (.*)", ln)
        if m:
            out.append("<h%d>%s</h%d>" % (len(m.group(1)), _inline(m.group(2)), len(m.group(1))))
        elif ln.strip() == "---":
            out.append("<hr>")
        elif ln.strip():
            out.append("<p>%s</p>" % _inline(ln.rstrip()))
        i += 1
    return ("<!doctype html><html lang=\"th\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            "<title>%s</title><style>%s</style></head><body><main>%s</main><script>%s</script></body></html>\n" % (H.escape(title), CSS, "\n".join(out), JS_ROWS))


def next_version(dirs, stem):
    n = 0
    for d in dirs:
        for f in Path(d).glob(stem + "-v*.md"):
            m = re.search(r"-v(\d+)\.md$", f.name)
            if m:
                n = max(n, int(m.group(1)))
    return n + 1
