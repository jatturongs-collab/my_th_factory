r"""preflight.py - data checks for ONE stock before render / workbook (memory.md L7, doc\AI_LIMITS.md §5).

    python -X utf8 preflight.py RJH Q3-2569     # check RJH against period Q3-2569
    python -X utf8 preflight.py RJH             # period = newest FS / MD&A / Oppday period of RJH in INDEX.csv

Checks only the ticker given (never all hospitals). Fail-closed: an error inside a check is a FAIL.
`deepdive.py render` and `deepdive_workbook.py` call gate() and refuse to run on FAIL.

  1 STALE      every dataset reaches the newest period that has documents of its kind in D:\data_lake\INDEX.csv
               (factory = extract_fs_lake financials: segment + inventory notes instead of mda.json / revenue mix)
  2 MISSING    a row blank for every period while that period's source text has its keywords
  3 PRICE      price used by the report is not older than the newest SET factsheet on disk (work + mydata_bot staging),
               and the narrative text quotes no other price of this stock ('ราคา x บาท' within ±25% of it)
  4 VALUATION  FY1 profit >= 9M actual; downside profit <= FY1 profit
               (factory, L20: until valuation.approved = true there must be no fair value / scenario in the deep-dive
               data pack or the narratives; approved -> the same checks)
  5 THESIS     "?" / "ต้องถาม" in thesis.md while nlm_brief.md / nlm_qa.md mention the topic; no thesis.md = FAIL,
               except before the stock's first DeepDive report (Mode 1 initial coverage) = NOTE, not blocking (L29)
  6 WORK<PUB   work file older than (and different from) its published copy in reports\<T>\
  7 LEDGER     source_ledger.py <T> <Q> --check is OK
  8 ORIGIN     every file in reports\<T>\ comes from a known script / pattern (factory: + finance_model_vN;
               no hospital SSO workbook pattern)
  9 CHARS      no control characters in source_notes.md, thesis.md, the narrative, assumptions (broken Windows paths)
                 a stray carriage return inside a line counts too (memory.md L11 case 2); also the project rule files
                 AGENTS.md and memory.md, where a TAB counts too ('scripts\tiers.py' -> 'scripts<TAB>iers.py', L11)
  10 GURU      every guru text in the lake (references\guru\<name>\*.md|*.txt, DIGEST.md first) has an identical
               copy in work\<T>\md\analyst_notes\guru_<name>__<file> - the writers read only work\ (memory.md L13);
               and every guru_ copy in work\ still has its lake file (reclassified after S0 = orphan, L30)
  11 FISCAL    every FS file of the stock in filings\: name date = fiscal.period_end(PERIOD) (fiscal_year_end.csv), and
               the statement header date (most frequent 'ณ วันที่ / สิ้นสุดวันที่ / As at') = name date; statements and
               notes need a readable .txt with a header date (memory.md L14)
  12 FLAGS     factory: extractor flags of the analysed period block the run until fixed or waived - NOTE TIE (a note
               table that does not tie to the statement, L18), YTD DECREASE (a cash payment whose YTD fell, L32),
               RECLASS? (comparative-only row skipped, L39); and financials.json "group" must match the statement
               header of that period (consolidated + separate columns = group filer, L39)
  13 DIVIDEND  factory: an XD in the SET factsheet for the analysed quarter needs <T>_dividends.json (dividends_factsheet.py,
               from the newest factsheet); its DPS x shares must match div_paid in the cash flow (DIV MISMATCH blocks); a match only with the
               factsheet share count after the XD date = NOTE "OK SHARES ASSUMED" (owner 2 Dec 2569), not blocking

Only the OWNER waives a failure, in reports\<T>\waivers.md (the AI never writes it; a Claude Code hook blocks it):
    - Q3-2569 | 8 | RJH_SSO_insured_by_hospital_v3.xlsx | why | owner, date
  fields: period (or *) | check number | text that must appear in the failure line (or *) | reason | who/when
Errors inside a check cannot be waived.  Result also goes to reports\<T>\preflight_<Q>.md.
"""
import argparse, csv, json, os, re, subprocess, sys, traceback
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fiscal  # noqa: E402  (every period / date calculation - memory.md L14)
PROJECT = HERE.parents[3]                           # D:\.AI\my_project\my_th_factory
RULE_FILES = [PROJECT / "AGENTS.md", PROJECT / "memory.md"]
CFG = json.loads(Path(r"D:\.AI\mydata_bot\config\config.json").read_text(encoding="utf-8"))
JS = json.loads((HERE.parent / "js_config.json").read_text(encoding="utf-8"))
LAKE, WORK, REPORTS = Path(CFG["data_lake_dir"]), Path(JS["work_root"]), Path(JS["reports_root"])
STAGING = Path(CFG["mydata_dir"]) / "data" / "staging"
INDEX = LAKE / "INDEX.csv"

NAMES = {1: "STALE", 2: "MISSING", 3: "PRICE", 4: "VALUATION", 5: "THESIS", 6: "WORK<PUB", 7: "LEDGER", 8: "ORIGIN",
         9: "CHARS", 10: "GURU", 11: "FISCAL", 12: "FLAGS", 13: "DIVIDEND"}


# ------------------------------------------------------------------ periods
def be_to_key(p):
    """Q3-2569 -> 2026Q3; FY-2568 / 2568 -> 2025Q4; None if not a period"""
    m = re.fullmatch(r"Q([1-4])-(25\d\d)", p or "")
    if m:
        return "%dQ%s" % (int(m.group(2)) - 543, m.group(1))
    m = re.fullmatch(r"(?:FY-)?(25\d\d)", p or "")
    return "%dQ4" % (int(m.group(1)) - 543) if m else None


def key_to_be(k):
    return "Q%s-%d" % (k[-1], int(k[:4]) + 543)


def qkey(k):
    """any period key -> comparable 'YYYYQn' (FY2025 -> 2025Q4, 9M2026 -> 2026Q3, 6M -> Q2)"""
    m = re.fullmatch(r"(\d{4})Q([1-4])", k)
    if m:
        return k
    m = re.fullmatch(r"FY(\d{4})", k)
    if m:
        return m.group(1) + "Q4"
    m = re.fullmatch(r"([369])M(\d{4})", k)
    if m:
        return "%sQ%d" % (m.group(2), int(m.group(1)) // 3)
    return None


def index_rows(t):
    with INDEX.open(encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r["ticker"] == t]


def newest_doc(rows, types, cap=None):
    ks = [be_to_key(r["period"]) for r in rows if r["type"] in types]
    ks = [k for k in ks if k and (cap is None or k <= cap)]
    return max(ks) if ks else None


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


# ------------------------------------------------------------------ checks (each returns a list of failure lines)
def c1_stale(t, q, ctx):
    rows, rep, out = ctx["index"], ctx["rep"], []
    fin = load(rep / ("%s_financials.json" % t))
    asm = ctx["asm"]
    need_fs, need_mda = newest_doc(rows, {"FS"}, q), newest_doc(rows, {"MDA"}, q)
    need_opp = newest_doc(rows, {"Oppday"}, q)
    have = max(fin.get("quarters") or ["-"])
    if need_fs and have < need_fs:
        out.append("financials.json ends %s, FS documents reach %s (rerun extract_financials)" % (have, need_fs))
    if is_factory(fin):
        return out + factory_stale(fin, need_fs)
    mda_p = rep / ("%s_mda.json" % t)
    if need_mda:
        if not mda_p.is_file():
            out.append("no %s although MD&A %s is in the lake" % (mda_p.name, key_to_be(need_mda)))
        else:
            hv = max([k for k in (qkey(x) for x in load(mda_p).get("periods", {})) if k] or ["-"])
            if hv < need_mda:
                out.append("mda.json ends %s, MD&A documents reach %s (rerun extract_mda)" % (hv, need_mda))
    mix = (asm.get("revenue_mix") or {}).get("quarterly") or {}
    if mda_p.is_file():
        mix = {**((load(mda_p).get("revenue_mix") or {}).get("quarterly") or {}), **mix}
    need_mix = max([k for k in (need_fs, need_opp) if k] or ["-"])
    hv = max(mix or ["-"])
    if need_mix != "-" and hv < need_mix:
        out.append("revenue_mix (assumptions + mda.json) ends %s, documents reach %s" % (hv, need_mix))
    if need_opp:
        op = rep / ("%s_ops_metrics.json" % t)
        if not op.is_file():
            out.append("no %s although Oppday %s is in the lake" % (op.name, key_to_be(need_opp)))
        else:
            o = load(op)
            # decks actually READ (a chart or metric came out of them), not decks merely opened ("sources")
            srcs = [c.get("src", "") for c in o.get("charts") or []] + \
                   [x.get("src", "") for s in (o.get("metrics") or {}).values() if isinstance(s, dict) for x in s.values() if isinstance(x, dict)]
            got = []
            for s in srcs:
                m = re.search(r"oppday_(\d{4})_Q([1-4])", s) or re.search(r"Oppday_(Q[1-4]-25\d\d)", s)
                if m:
                    got.append("%sQ%s" % m.groups() if len(m.groups()) == 2 else be_to_key(m.group(1)))
            hv = max(got or ["-"])
            if hv < need_opp:
                out.append("ops_metrics.json read Oppday up to %s, Oppday %s is in the lake (rerun oppday_ops)" % (hv, key_to_be(need_opp)))
    return out


def is_factory(fin):
    """factory model = financials built by extract_fs_lake.py (phase 3); MD&A text is read by the report itself"""
    return fin.get("extractor") == "extract_fs_lake.py"


def factory_stale(fin, need_fs):
    """factory: segment and inventory note data must reach the newest FS quarter (fs_notes_factory, tied to statements)"""
    out, facts = [], fin.get("facts") or {}
    if not need_fs:
        return out
    for key, what in (("seg1_rev", "segment note"), ("inv_total", "inventory note")):
        if key == "seg1_rev" and fin.get("single_segment"):
            continue        # the note says one reportable segment (UTP) - no segment table to keep fresh (memory.md L28)
        ks = [k.split("|")[2] for k in facts if k.split("|")[1] == key and re.fullmatch(r"\d{4}Q[1-4]", k.split("|")[2])]
        hv = max(ks or ["-"])
        if hv < need_fs:
            out.append("%s (%s) ends %s, FS documents reach %s (rerun extract_fs_lake.py)" % (key, what, hv, need_fs))
    return out


MISSING_ROWS_FACTORY = [   # factory nature lines (fs_notes_factory.NATURE) the annual notes of TMW disclose
    ("expenses by nature", ["exp_rm", "exp_staff", "exp_da", "exp_utilities"],
     r"ค่าใช้จ่ายตามลักษณะ|แยกตามลักษณะ|ค่าใช้จ่ายตามธรรมชาติ|expenses by nature", "*_FS_FY-%d_notes*.txt"),
]
MISSING_ROWS = [   # (label, fact keys, keyword regex, lake file glob per FY BE year)
    ("expenses by nature", ["exp_staff", "exp_doctor", "exp_medicine", "exp_da", "exp_referral"],
     r"ค่าใช้จ่ายตามลักษณะ|แยกตามลักษณะ|ค่าใช้จ่ายตามธรรมชาติ|expenses by nature", "*_FS_FY-%d_notes*.txt"),
]


def nature_has(text, key_rx, section_rx):
    """True when a table row inside the expenses-by-nature note matches key_rx"""
    lines = text.split("\n")
    for i, ln in enumerate(lines):
        if not ln.startswith("|") and section_rx.search(ln) and re.match(r"^\s*\d{1,2}\s*\.", ln):
            for nxt in lines[i + 1:i + 60]:
                if not nxt.startswith("|") and re.match(r"^\s*\d{1,2}\s*\.\s*\S", nxt):
                    break
                if nxt.startswith("|") and re.search(key_rx, nxt.split("|")[1] if nxt.count("|") > 1 else ""):
                    return True
    return False


def c2_missing(t, q, ctx):
    fin, out = load(ctx["rep"] / ("%s_financials.json" % t)), []
    facts = fin.get("facts") or {}
    years = [y for y in fin.get("years") or [] if "%dQ4" % y <= q][-6:]
    filings = LAKE / "TH" / t / "filings"
    for label, keys, kw, pat in (MISSING_ROWS_FACTORY if is_factory(fin) else MISSING_ROWS):
        rx = re.compile(kw, re.I)
        hits = []
        for y in years:
            for f in sorted(filings.glob(pat % (y + 543))):
                if rx.search(f.read_text(encoding="utf-8", errors="ignore")):
                    hits.append("FY%d (%s)" % (y, f.name)); break
        if not hits:
            continue
        texts = None
        if is_factory(fin):          # factory: only a line the company's own nature note has (UTP has no utilities line, L28)
            import fs_notes_factory as NF
            rxk = dict(NF.NATURE)
            texts = [f.read_text(encoding="utf-8", errors="ignore") for y in years for f in sorted(filings.glob(pat % (y + 543)))]
        for k in keys:
            if texts is not None and k in rxk and not any(nature_has(t_, rxk[k], rx) for t_ in texts):
                continue
            if not any("C|%s|FY%d" % (k, y) in facts for y in years):
                out.append("%s: %s blank FY%d-FY%d but notes have the table: %s" % (label, k, years[0], years[-1], ", ".join(hits[:2])))
    return out


def c3_price(t, q, ctx):
    import data_roots as DR
    if DR.missing():
        return ["ERROR %s not found (snapshot.py needs it) - fix thstock_dir / sector_dir in js_config.json "
                "(D:/data_lake/TH, D:/data_lake/etc/sectors)" % ", ".join(DR.missing())]
    sys.path.insert(0, str(HERE))
    import snapshot as S
    mk = S.market_info(str(WORK / t), t, ctx["asm"])
    best = {}
    for d in (WORK / t, STAGING / t):
        fs = S.set_factsheet_price(str(d), t)
        if fs.get("as_of", "") > best.get("as_of", ""):
            best = dict(fs, where=str(d))
    used = str(mk.get("as_of", ""))
    if not used:
        return ["no price date in market block"]
    if best and best["as_of"] > used:
        return ["price as_of %s older than SET factsheet %s in %s (rerun lake_adapter S0)" % (used, best["as_of"], best["where"])]
    # narrative text must quote the same price the tables use (RJH v16: text said 18.35, tables 18.20)
    nar_p = ctx["rep"] / ("%s_deepdive_narrative.json" % t)
    if not nar_p.is_file():
        return []
    return ["narrative %s says price %s, report tables use %.2f (as_of %s) - update the text" % (path, v, float(mk["price"]), used)
            for path, v in narrative_prices(load(nar_p), float(mk["price"]))]


RE_PRICE_TXT = re.compile(r"ราคา(?:หุ้น|ปิด|ตลาด)?\s*(\d{1,4}(?:\.\d{1,2})?)\s*บาท")


def narrative_prices(nar, price):
    """(json path, quoted price) for every 'ราคา <x> บาท' within ±25% of the current price that is not the current price.
    A stale quote of this stock sits close to today's price; other prices (a share sale at 9.50, IPO, par) fall outside."""
    out = []

    def walk(o, path):
        if isinstance(o, dict):
            for k, v in o.items():
                walk(v, "%s.%s" % (path, k) if path else k)
        elif isinstance(o, list):
            for i, v in enumerate(o):
                walk(v, "%s[%d]" % (path, i))
        elif isinstance(o, str) and not path.endswith("src"):
            for m in RE_PRICE_TXT.finditer(o):
                if 0.005 < abs(float(m.group(1)) - price) <= 0.25 * price:
                    out.append((path, m.group(1)))
    walk(nar, "")
    return out


def factory_ctx(t, ctx):
    """factory stock? (financials from extract_fs_lake.py, or assumptions sector 'factory'); no financials = not factory"""
    f = ctx["rep"] / ("%s_financials.json" % t)
    return (f.is_file() and is_factory(load(f))) or ctx["asm"].get("sector") == "factory"


RE_FAIR = re.compile(r"มูลค่าเหมาะสม|ราคาเป้าหมาย|ราคาเหมาะสม|fair\s*value|target\s*price", re.I)


def factory_valuation(t, q, ctx):
    """factory (memory.md L20): no owner-approved valuation = no fair value anywhere the writers read; the data pack
    carries current multiples only. Approved -> the same checks as a hospital (fiscal keys: Q3 = 9M of the fiscal year)."""
    v = ctx["asm"].get("valuation") or {}
    if v.get("approved"):
        return None                                    # fall through to the generic checks
    out, rep = [], ctx["rep"]
    dd = rep / ("%s_deepdive_data.json" % t)
    if dd.is_file():
        vb = load(dd).get("val_block") or {}
        if vb.get("ok") or vb.get("scenarios") or vb.get("end_state"):
            out.append("%s has valuation scenarios but valuation.approved is not true (L20) - rerun deepdive.py data" % dd.name)
    for nar in [rep / ("%s_deepdive_narrative.json" % t), rep / ("%s_quarterly_narrative_%s.json" % (t, key_to_be(q)))]:
        if nar.is_file():
            hits = sorted(set(m.group(0) for m in RE_FAIR.finditer(nar.read_text(encoding="utf-8", errors="ignore"))))
            if hits:
                out.append("%s mentions %s but valuation.approved is not true (L20) - remove it or the owner approves "
                           "the assumptions" % (nar.name, ", ".join(hits)))
    return out


def c4_valuation(t, q, ctx):
    if factory_ctx(t, ctx):
        res = factory_valuation(t, q, ctx)
        if res is not None:
            return res
    v, out = ctx["asm"].get("valuation") or {}, []
    fy1 = (((v.get("forecast") or {}).get("fy1")) or {}).get("np")
    if fy1 is None:
        return ["no valuation.forecast.fy1.np in assumptions"]
    facts = load(ctx["rep"] / ("%s_financials.json" % t)).get("facts") or {}
    if q.endswith("Q3"):
        ytd = (facts.get("C|np_owners|9M%s" % q[:4]) or facts.get("C|np|9M%s" % q[:4]) or {}).get("v")
        if ytd is None:
            out.append("9M%s profit not in financials.json" % q[:4])
        elif fy1 < ytd:
            out.append("FY1 np %.2f < 9M%s actual %.2f" % (fy1, q[:4], ytd))
    dn = (v.get("downside") or {}).get("np")
    if dn is not None and dn > fy1:
        out.append("downside np %.2f > FY1 np %.2f" % (dn, fy1))
    return out


STOP = {"ทุกไตรมาส", "เมื่อมีข่าว", "ตามนโยบาย", "Oppday", "MD&A"}


def c5_thesis(t, q, ctx):
    th = LAKE / "TH" / t / "references" / "thesis.md"
    if not th.is_file():
        if not list((REPORTS / t).glob("%s_DeepDive_Report_*.md" % t)):
            # first coverage (Mode 1): the thesis is the owner's S9, written after this report (memory.md L29)
            return ["NOTE no thesis.md yet - first deep-dive of %s; the owner writes it at S9" % t]
        return ["no thesis.md at %s" % th]
    paras = []                                        # 3-line windows: a hit must sit close together
    for name in ("nlm_brief.md", "nlm_qa.md"):
        p = REPORTS / t / name
        if p.is_file():
            ls = p.read_text(encoding="utf-8", errors="ignore").splitlines()
            paras += [(name, i + 1, " ".join(ls[i:i + 3])) for i in range(len(ls)) if ls[i].strip()]
    out = []
    for i, line in enumerate(th.read_text(encoding="utf-8").split("\n"), 1):
        cells = [c.strip() for c in line.strip().strip("|").split("|")] if line.strip().startswith("|") else []
        open_q = (cells and cells[-1].startswith("?")) or "ต้องถาม" in line
        if not open_q:
            continue
        topic = cells[0] if cells else line
        nums = [n for n in re.findall(r"\d[\d,]*\d", topic) if len(n.replace(",", "")) >= 3]
        words = [w for w in re.split(r"[\s/(),:;·?≥≤<>=*`]+", topic) if len(w) >= 3 and w not in STOP and not re.fullmatch(r"[\d,.%]+", w)]
        for name, ln0, txt in paras:
            nh = [n for n in nums if n in txt or n.replace(",", "") in txt]
            wh = [w for w in words if w in txt]
            if (nh and wh) or len(set(wh)) >= 2:
                out.append("thesis.md:L%d '%s' is open (?) but %s:L%d mentions %s - answer it or ask the owner" % (
                    i, topic[:60], name, ln0, ", ".join((nh + wh)[:4])))
                break
    return out


def c6_work(t, q, ctx):
    rep, pub, out = ctx["rep"], REPORTS / t, []
    w = rep / ("%s_deepdive_narrative.json" % t)
    stamps = sorted(pub.glob("%s_deepdive_narrative_*.json" % t))
    if w.is_file() and stamps:
        p = stamps[-1]
        if w.read_bytes() != p.read_bytes() and w.stat().st_mtime < p.stat().st_mtime:
            out.append("work %s is older than published %s and differs (S0 overwrote it? restore from reports)" % (w.name, p.name))
    wa, pa = rep / ("%s_assumptions.json" % t), pub / ("%s_assumptions.json" % t)
    if pa.is_file():
        if not wa.is_file():
            out.append("work has no %s (run lake_adapter S0)" % wa.name)
        elif load(wa) != load(pa):
            out.append("work %s differs from the owner-approved reports copy (edit reports\\%s, then run S0)" % (wa.name, t))
    return out


def c7_ledger(t, q, ctx):
    p = subprocess.run([sys.executable, "-X", "utf8", str(HERE / "source_ledger.py"), t, key_to_be(q), "--check"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    if p.returncode != 0:
        return ["source_ledger --check: " + " | ".join((p.stdout + p.stderr).strip().splitlines()[-4:])]
    return []


def known_patterns(t, factory=False):
    T = re.escape(t)
    if factory:      # factory outputs; the hospital-only ad hoc SSO workbook pattern does not apply
        return [p for p in known_patterns(t) if "SSO" not in p[0]] + [
            (r"%s_finance_model_v\d+\.(md|xlsx)" % T, "build_finance_sheet.py (factory model) + publish"),
        ]
    return [
        (r"%s-FACTS\.md" % T, "build_facts.py"),
        (r"%s_DeepDive_Report_\d{4}-v\d+\.(md|html)" % T, "deepdive.py render + lake_adapter --publish"),
        (r"%s_Deepdive_\d{4}_v\d+\.xlsx" % T, "deepdive_workbook.py + lake_adapter --publish"),
        (r"%s_deepdive_narrative_\d{8}-\d{4}\.json" % T, "lake_adapter --publish"),
        (r"%s_Quarterly_Report_Q[1-4]-25\d\d-v\d+\.(md|html)" % T, "quarterly.py render + js_report.py publish (Mode 2)"),
        (r"%s_quarterly_narrative_Q[1-4]-25\d\d_\d{8}-\d{4}\.json" % T, "js_report.py publish (Mode 2)"),
        (r"%s_tearsheet_Q[1-4]-25\d\d-v\d+\.html" % T, "tearsheet.py via quarterly/deepdive render + publish (factory charts)"),
        (r"%s_assumptions\.json" % T, "owner-approved assumptions"),
        (r"sources_used_Q[1-4]-25\d\d\.md", "source_ledger.py"),
        (r"preflight_Q[1-4]-25\d\d\.md", "preflight.py"),
        (r"nlm_qa\.md", "nlm_ask.py"), (r"nlm_brief\.md", "S3 condensed brief"), (r"questions_v\d+\.json", "S3 question list"),
        (r"%s_nlm_questions\.md" % T, "owner's S3 question set (nlm_questions.py -> questions_vN.json)"),
        (r"%s_leading_Q[1-4]-25\d\d\.md" % T, "leading_cipa.py (CIPA leading indicator, Tier 3)"),
        (r"%s_sector_Q[1-4]-25\d\d\.md" % T, "sector_paper.py (MOC + OIE paper-packaging industry data, Tier 3)"),
        (r"%s_kill_criteria\.json" % T, "owner-approved kill criteria (thesis_kpi.py, memory.md L22)"),
        (r"digest\.txt", "S2 digest copy"), (r"_writer_brief\.md", "S6 writer prompt"), (r"gate-[a-z]+(-v\d+)?\.md", "S8 gates"),
        (r"waivers\.md", "owner"),
        # owner-requested ad hoc workbook (owner confirmed 18 Nov 2569): RJH v3 built by Claude session 42fd43f6 on
        # 17 Nov 2569 from v2 (G: drive) + Oppday Q3-2569 slides / MD&A Q3 / transcript, scratchpad scripts sso_v3*.py
        (r"%s_SSO_insured_by_hospital_v\d+\.xlsx" % T, "owner-requested SSO insured workbook (ad hoc, no skill script)"),
    ]


def c8_origin(t, q, ctx):
    pats = [re.compile(p) for p, _ in known_patterns(t, factory_ctx(t, ctx))]
    out = []
    for f in sorted((REPORTS / t).iterdir()):
        if f.is_dir() or f.name.startswith("~$"):        # ~$ = Excel lock file while a workbook is open
            continue
        if not any(p.fullmatch(f.name) for p in pats):
            out.append("unknown origin: %s (move it out, or the owner adds a pattern / waiver)" % f.name)
    return out


RE_CTRL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")
RE_CTRL_TAB = re.compile("[\x00-\x09\x0b\x0c\x0e-\x1f\x7f-\x9f]")   # rule files: a TAB is a broken '\t' path too


def c9_chars(t, q, ctx, rule_files=None):
    """control characters in hand/AI-written text files (memory.md L11: '\\202' in a Python string = U+0082)"""
    files = [LAKE / "TH" / t / "references" / "source_notes.md", LAKE / "TH" / t / "references" / "thesis.md",
             ctx["rep"] / ("%s_deepdive_narrative.json" % t), REPORTS / t / ("%s_assumptions.json" % t)]
    rules = RULE_FILES if rule_files is None else [Path(x) for x in rule_files]
    out = []
    for f in files + rules:
        if not f.is_file():
            if f in rules:
                out.append("%s missing - project rule file not found" % f)
            continue
        rx = RE_CTRL_TAB if f in rules else RE_CTRL
        # split on "\n" only: splitlines() also breaks on a stray "\r" (VIH 25 Nov 2569: "work\VIH\report" written
        # in a non-raw string became "VIH<CR>eport"), so the check never saw it. A "\r" not just before "\n" is a fault.
        raw = f.read_bytes().decode("utf-8", errors="replace")
        for i, line in enumerate(raw.split("\n"), 1):
            line = line[:-1] if line.endswith("\r") else line
            if "\r" in line:
                out.append("%s:L%d stray carriage return near %r - a Windows path written in a non-raw Python string ('\\r')?" % (
                    f.name, i, line[max(0, line.index("\r") - 15):line.index("\r") + 10]))
                continue
            for m in rx.finditer(line):
                out.append("%s:L%d control char U+%04X near %r - a Windows path written in a non-raw Python string?" % (
                    f.name, i, ord(m.group()), line[max(0, m.start() - 15):m.end() + 10]))
                break
    return out


def c10_guru(t, q, ctx):
    """guru texts in the lake that S0 has not (re)copied into work/ (memory.md L13: guru intake or a new DIGEST after S0)."""
    gdir, notes = LAKE / "TH" / t / "references" / "guru", WORK / t / "md" / "analyst_notes"
    out = []
    for g in sorted(gdir.glob("*")) if gdir.is_dir() else []:
        for f in sorted(g.glob("*")):
            if not f.is_file() or f.suffix.lower() not in (".md", ".txt"):
                continue
            w = notes / ("guru_%s__%s" % (g.name, f.name))
            if not w.is_file():
                out.append("guru/%s/%s not in work - rerun lake_adapter.py %s (never copy by hand)" % (g.name, f.name, t))
            elif w.read_bytes() != f.read_bytes():
                out.append("guru/%s/%s differs from its work copy - rerun lake_adapter.py %s" % (g.name, f.name, t))
    for w in sorted(notes.glob("guru_*__*")) if notes.is_dir() else []:
        # a guru file moved / reclassified in the lake after S0 leaves an orphan the writers still read (L30)
        name, _, fname = w.name[5:].partition("__")
        if not (gdir / name / fname).is_file():
            out.append("work copy %s has no lake file guru/%s/%s any more - rerun lake_adapter.py %s" % (w.name, name, fname, t))
    return out


FS_NAME = re.compile(r"^(\d{4}-\d{2}-\d{2})_FS_(Q[1-4]-25\d\d|FY-25\d\d)(?:_(?!v\d+$)(.+?))?(?:_v(\d+))?$")
FS_NEED_HEADER = ("statements", "notes")        # must show their date; auditor-report is checked when it has one


def c11_fiscal(t, q, ctx, lake_tdir=None, table=None):
    """FS name date / PERIOD / statement header must agree with the stock's fiscal year (memory.md L14)."""
    fdir = (Path(lake_tdir) if lake_tdir else LAKE / "TH" / t) / "filings"
    if not fdir.is_dir():
        return ["no filings folder %s" % fdir]
    docs = {}
    for f in sorted(fdir.iterdir()):
        if f.is_file() and FS_NAME.match(f.stem):
            docs.setdefault(f.stem, []).append(f)
    if not docs:
        return ["no FS file in %s" % fdir]
    month, out = fiscal.fy_end_month(t, table), []
    for stem, files in sorted(docs.items()):
        d, per, sub = FS_NAME.match(stem).group(1, 2, 3)
        base = re.sub(r"_(en|eng|english)$", "", sub or "", flags=re.I)
        want = fiscal.period_end(t, per, table)
        if d != want.isoformat():
            out.append("%s: name date %s but %s ends %s (year-end month %d, fiscal_year_end.csv)" % (stem, d, per, want, month))
        txt = next((x for x in files if x.suffix.lower() == ".txt"), None)
        if txt is None:
            if base in FS_NEED_HEADER:
                out.append("%s: no .txt twin - header date unread" % stem)
            continue
        h = fiscal.header_end(txt.read_text(encoding="utf-8", errors="ignore"))
        if h is None:
            if base in FS_NEED_HEADER:
                out.append("%s.txt: no 'ณ วันที่ / สิ้นสุดวันที่ / As at' date found" % stem)
            continue
        if h[0].isoformat() != d:
            out.append("%s.txt:L%d header says %s (seen %dx) but the name says %s (%s)" % (stem, h[2], h[0], h[1], d, per))
    return out


FLAG_KINDS = ("NOTE TIE", "YTD DECREASE", "RECLASS?", "RESTATED?")
NOTE_KINDS = ("RESTATED ", "MIXED VINTAGE")    # owner 2 Dec 2569 (L43): latest filing used - shown, not blocking
GROUP_HDR = re.compile(r"(ข้อมูลทางการเงิน|งบการเงิน)รวม|consolidated", re.I)
COMPANY_HDR = re.compile(r"เฉพาะกิจการ|separate", re.I)


def period_tags(qk):
    """2026Q2 -> tags that name it in a flag: the quarter key, its YTD key and the file PERIOD label"""
    y, n = int(qk[:4]), int(qk[-1])
    tags = [qk, key_to_be(qk), {2: "6M%d", 3: "9M%d", 4: "FY%d"}.get(n, "%dQ1") % y]
    if n == 4:
        tags.append("FY-%d" % (y + 543))
    return tags


def c12_flags(t, q, ctx, fin=None, lake_tdir=None):
    """factory only: extractor flags of the analysed period + group/single entity vs the statement header (L18 L32 L39)."""
    fin = fin if fin is not None else load(ctx["rep"] / ("%s_financials.json" % t))
    if not is_factory(fin):
        return []
    tags, out = period_tags(q), []
    for f in fin.get("flags") or []:
        if f.startswith(FLAG_KINDS) and any(tg in f for tg in tags):
            out.append(f)
        elif f.startswith(NOTE_KINDS) and any(tg in f.split(":")[0] for tg in tags):
            out.append("NOTE " + f)
    fdir = (Path(lake_tdir) if lake_tdir else LAKE / "TH" / t) / "filings"
    lbl = key_to_be(q) if not q.endswith("Q4") else "FY-%d" % (int(q[:4]) + 543)
    st = sorted(fdir.glob("*_FS_%s_statements.txt" % lbl)) if fdir.is_dir() else []
    if st:
        txt = st[0].read_text(encoding="utf-8", errors="ignore")
        hdr = bool(GROUP_HDR.search(txt) and COMPANY_HDR.search(txt))
        if hdr != bool(fin.get("group")):
            out.append("%s: header says %s but financials.json group = %s (rerun extract_fs_lake.py)" % (
                st[0].name, "group filer (consolidated + separate)" if hdr else "single entity", fin.get("group")))
    return out


def c13_dividend(t, q, ctx, fin=None, lake_tdir=None, table=None):
    """factory only: an XD of the analysed quarter (paid in it, or for operations ending in it) needs
    <T>_dividends.json from the newest factsheet, and its cash check must not be DIV MISMATCH (owner 2 Dec 2569)."""
    import dividends_factsheet as DV
    fin = fin if fin is not None else load(ctx["rep"] / ("%s_financials.json" % t))
    if not is_factory(fin):
        return []
    lake_tdir = Path(lake_tdir) if lake_tdir else LAKE / "TH" / t
    fs = DV.newest_factsheet(lake_tdir)
    if fs is None:
        return ["NOTE no %s in %s\\references - DPS unchecked" % (DV.FS_GLOB, lake_tdir)]
    lbl = key_to_be(q)
    recs = DV.assign(t, DV.records(json.loads(fs.read_text(encoding="utf-8"))["data"]), table)
    if not any(lbl in (r["pay_period"], r["op_period"]) for r in recs):
        return []
    p = Path(ctx["rep"]) / ("%s_dividends.json" % t)
    if not p.is_file():
        return ["XD in %s but no %s - run dividends_factsheet.py %s" % (lbl, p.name, t)]
    res = load(p)
    if res.get("factsheet") != fs.name:
        return ["%s built from %s, newest factsheet is %s - run dividends_factsheet.py %s" % (p.name, res.get("factsheet"), fs.name, t)]
    return [("NOTE " if c["status"] == "OK SHARES ASSUMED" else "") +
            "%s %s: DPS x shares %s vs cash div_paid %s [%s] (%s)" % (c["status"], lbl, c["expected"], c["cash"], c["ytd_key"], c["how"])
            for c in res.get("cash_check", []) if c["pay_period"] == lbl and c["status"] != "OK"]


CHECKS = {1: c1_stale, 2: c2_missing, 3: c3_price, 4: c4_valuation, 5: c5_thesis, 6: c6_work, 7: c7_ledger, 8: c8_origin,
          9: c9_chars, 10: c10_guru, 11: c11_fiscal, 12: c12_flags, 13: c13_dividend}


# ------------------------------------------------------------------ waivers + runner
def load_waivers(t):
    p = REPORTS / t / "waivers.md"
    out = []
    if p.is_file():
        for line in p.read_text(encoding="utf-8").split("\n"):
            if line.strip().startswith("- ") and line.count("|") >= 3:
                f = [x.strip() for x in line.strip()[2:].split("|")]
                if f[1].isdigit():
                    out.append({"q": f[0], "n": int(f[1]), "match": f[2], "why": f[3] if len(f) > 3 else "", "line": line.strip()})
    return out


def waived(w, n, qbe, item):
    if item.startswith("ERROR"):
        return None
    for x in w:
        if x["n"] == n and x["q"] in ("*", qbe) and (x["match"] == "*" or x["match"] in item):
            return x
    return None


def run(t, q=None, write=True):
    """-> (ok, text). q = 'Q3-2569' or None (newest FS/MD&A/Oppday period in INDEX.csv)."""
    t = t.upper()
    rows = index_rows(t)
    qk = be_to_key(q) if q else newest_doc(rows, {"FS", "MDA", "Oppday"})
    if not qk:
        return False, "preflight %s: no FS / MD&A / Oppday period for %s in %s - FAIL" % (t, t, INDEX)
    qbe = key_to_be(qk)
    rep = WORK / t / "report"
    ctx = {"index": rows, "rep": rep}
    try:
        ctx["asm"] = load(rep / ("%s_assumptions.json" % t))
    except Exception as e:
        ctx["asm"] = {}
        ctx["asm_err"] = "ERROR cannot read work assumptions: %s" % e
    waivers = load_waivers(t)
    lines = ["# preflight %s %s  (%s)" % (t, qbe, datetime.now().strftime("%Y-%m-%d %H:%M")), "",
             "| # | check | result | detail |", "|---|---|---|---|"]
    ok = True
    for n, fn in CHECKS.items():
        try:
            items = fn(t, qk, ctx)
            if ctx.get("asm_err") and n in (1, 3, 4):
                items = [ctx["asm_err"]] + items
        except BaseException as e:                    # fail-closed: a crash (even sys.exit) is a FAIL
            items = ["ERROR %s: %s" % (type(e).__name__, str(e)[:200] or traceback.format_exc(limit=1).strip())]
        if not items:
            lines.append("| %d | %s | PASS | |" % (n, NAMES[n]))
            continue
        res = []
        for it in items:
            if it.startswith("NOTE ") and not it.startswith("NOTE TIE"):   # shown, does not block (L29); NOTE TIE = L18 flag, blocks
                res.append(("NOTE", it[5:]))
                continue
            w = waived(waivers, n, qbe, it)
            res.append(("WAIVED", it + " (waiver: %s)" % w["why"]) if w else ("FAIL", it))
        status = "FAIL" if any(r == "FAIL" for r, _ in res) else "WAIVED"
        ok &= status != "FAIL"
        for k, (r, it) in enumerate(res):
            lines.append("| %s | %s | %s | %s |" % (n if k == 0 else "", NAMES[n] if k == 0 else "", r, it.replace("|", "/")))
    lines += ["", "RESULT: %s" % ("PASS" if ok else "FAIL - stop and ask the owner (fix the data, or the owner writes reports\\%s\\waivers.md)" % t)]
    text = "\n".join(lines)
    if write:
        try:
            (REPORTS / t).mkdir(parents=True, exist_ok=True)
            (REPORTS / t / ("preflight_%s.md" % qbe)).write_text(text + "\n", encoding="utf-8")
        except Exception as e:
            text += "\n(could not write report file: %s)" % e
    return ok, text


def gate(t, q=None):
    """called by deepdive.py render and deepdive_workbook.py: print the result and exit 1 on FAIL"""
    try:
        ok, text = run(t, q)
    except BaseException as e:
        ok, text = False, "preflight crashed: %s: %s" % (type(e).__name__, e)
    print(text)
    if not ok:
        sys.exit("STOP: preflight FAIL for %s - ask the owner. Nothing was rendered." % t.upper())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ticker")
    ap.add_argument("period", nargs="?", help="Q1..Q4-25XX (default: newest in INDEX.csv)")
    a = ap.parse_args()
    if a.period and not re.fullmatch(r"Q[1-4]-25\d\d", a.period):
        sys.exit("period must look like Q3-2569")
    try:
        ok, text = run(a.ticker, a.period)
    except BaseException as e:
        ok, text = False, "preflight crashed: %s: %s\nRESULT: FAIL" % (type(e).__name__, e)
    print(text)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
