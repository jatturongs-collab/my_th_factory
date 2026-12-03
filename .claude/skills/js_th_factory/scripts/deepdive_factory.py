r"""deepdive_factory.py - S2 data pack + digest for FACTORY stocks (deepdive.py data dispatches here when
report\<T>_financials.json comes from extract_fs_lake.py). Hospital stocks never reach this file.

Every number comes from work\<T>\report\<T>_financials.json (extract_fs_lake + fs_notes_factory + mda_fx, Tier 1)
through build_finance_sheet.Facts in factory mode (revenue = sales, one-off = FX after tax, capex = cash paid, L19),
plus the owner's market block in <T>_assumptions.json. Nothing is estimated here.

Owner decisions (27 Nov 2569, references/factory_playbook.md) shape the digest:
  - the digest follows the owner's priorities 1-5: profit contribution by product + its leading indicator (CIPA for
    TMW magnesium), raw-material cost, SG&A trend, capacity / utilization, competitors / customers / substitutes
  - no K. Pop phase thresholds for factories: no phase name, raw metrics + the owner-chosen guru (`phase_lens`)
  - no quality score; valuation = current multiples only until valuation.approved = true (memory.md L20)
  - peers / sector folders = only what the owner lists in assumptions `peers` (+ `peers_note`) / `sectors`
Periods are the company's fiscal periods, always shown with their month range (fiscal.display, memory.md L17).
"""
import glob, os, re
from datetime import datetime, timedelta
from pathlib import Path

import snapshot as S   # shared helpers (load_json, F, LINE_DEFS, period_lines, market_info, roots): 34 uses; restored 1 Dec 2569 after commit 1344c14 removed it and broke Mode 1 (memory.md L38)
import fiscal
import build_finance_sheet as BF

PENDING_PHASE = "รอเจ้าของ: ยังไม่เลือก guru ที่ใช้แทนเกณฑ์ phase (assumptions `phase_lens`)"
NO_SCORE = "ไม่ให้คะแนน — ใช้ลำดับความสำคัญ 1-5 ใน references/factory_playbook.md (เจ้าของ 27 พ.ย. 2569)"
PLAYBOOK = "references/factory_playbook.md"
RAW_RX = r"วัตถุดิบ|ราคาวัตถุดิบ|ต้นทุนวัตถุดิบ|raw material"
WATCH_RX = r"คู่แข่ง|คู่ค้า|ลูกค้ารายใหญ่|ลูกค้าหลัก|สินค้าทดแทน|competitor"


def phase_text(asm):
    """no K. Pop phase for factories (owner 27 Nov 2569): name the guru whose view replaces it"""
    g = asm.get("phase_lens")
    if not g:
        return PENDING_PHASE
    return ("ไม่ใช้เกณฑ์ phase ของ K. Pop กับหุ้นโรงงาน (เจ้าของ 27 พ.ย. 2569) — มุมมอง phase / วัฏจักร: guru %s "
            "(Tier 3, โน้ตใน REFERENCE ANALYST; ตัวเลขของ guru เทียบกับงบเสมอ)" % g)


def words_rx(base, words):
    return base + "".join("|" + re.escape(w) for w in words or [])


def raw_rx(words):
    """price / cost words NEAR a raw-material name (a bare 'แมกนีเซียม' is every segment line, not a cost line)"""
    names = "|".join(["วัตถุดิบ", "raw material"] + [re.escape(w) for w in words or []])
    return r"(ราคา|ต้นทุน|price|cost).{0,40}(%s)|(%s).{0,25}(ราคา|ต้นทุน|price|cost)" % (names, names)
CAP_RX = (r"กำลังการผลิต|อัตราการใช้กำลัง|U-?rate|utili[sz]ation|capacity|สายการผลิต|เครื่องจักร|เครื่องฉีด|"
          r"โรงงานแห่ง|ขยายโรงงาน|(ตัน|ชิ้น)\s*(ต่อ|/)\s*(ปี|เดือน|วัน)")
TGT_RX = r"เป้าหมาย|ตั้งเป้า|คาดว่า.*(ปี|เติบโต)|guidance|target|แผนการลงทุน|งบลงทุน|capex"
CAP_GOOD = r"กำลังการผลิต|อัตราการใช้กำลัง|utili|U-?rate|ยอดขาย|รายได้|แมกนีเซียม|พลาสติก|แม่พิมพ์|เป้า|target|guidance"
CAP_BAD = (r"ESG|คาร์บอน|ก๊าซเรือนกระจก|พลังงานไฟฟ้า|กรรมการ|พนักงาน|ฝึกอบรม|เกณฑ์การประเมิน|ความยั่งยืน|วิสัยทัศน์|"
           r"นโยบาย|ชิ้นงานเสีย|บรรลุเป้าหมาย|กำกับดูแล|ก ำกับดูแล|ก ากับดูแล|เป้าหมายของประเทศ")
# notes the writer must read before writing "ไม่เปิดเผย" (memory.md L33: UTP BOI tax effect, no foreign revenue,
# key-management pay, related-party balances, capital commitments were all in the notes but not in the digest)
NOTE_TOPICS = [
    ("tax_boi", "ภาษี / สิทธิประโยชน์ BOI", r"ส่งเสริมการลงทุน|ยกเว้นภาษี|ผลกระทบทางภาษี|investment promotion|tax exemption|"
                                         r"effective tax|tax effect"),
    ("geo", "เขตภูมิศาสตร์ / รายได้ต่างประเทศ", r"เขตภูมิศาสตร์|ข้อมูลตามภูมิศาสตร์|รายได้จากลูกค้า.{0,25}(ในประเทศ|ต่างประเทศ)|"
                                             r"geographic"),
    ("key_mgmt", "ค่าตอบแทนผู้บริหารสำคัญ", r"ค่าตอบแทน.{0,25}ผู้บริหาร|ผลประโยชน์.{0,25}ผู้บริหาร|ผู้บริหารสำคัญ|"
                                         r"ผู้บริหารส\s?[าำ]คัญ|key management personnel (compensation|benefit)|management benefit"),
    ("related", "ยอดคงค้างกิจการที่เกี่ยวข้องกัน", r"(ลูกหนี้|เจ้าหนี้).{0,30}(กิจการ|บุคคล).{0,10}เกี่ยวข้อง|"
                                               r"(receivable|payable).{0,40}related part"),
    ("commit", "ภาระผูกพันรายจ่ายฝ่ายทุน", r"ภาระผูกพัน.{0,25}(รายจ่ายฝ่ายทุน|ลงทุน|สัญญา|ซื้อ)|capital commitment|"
                                         r"commitments?.{0,40}(capital|purchase|machine|construction)"),
]
ETR_FLAG_PT = 0.03          # effective tax rate move that needs the tax / BOI note (L33)


def etr_flags(fin, fys, lab=lambda x: x):
    """ETR = tax / PBT per fiscal year from financials.json; a move > 3 pt between adjacent years -> flag (L33)"""
    f, out, prev = fin.get("facts") or {}, [], None
    for per in fys:
        t, b = f.get("C|tax|%s" % per), f.get("C|pbt|%s" % per)
        etr = abs(t["v"]) / b["v"] if t and b and b["v"] > 0 else None
        if etr is not None and prev is not None and abs(etr - prev[1]) > ETR_FLAG_PT:
            out.append({"id": "etr_%s" % per, "change": etr - prev[1],
                        "text": "ETR %s %.2f%% เทียบ %s %.2f%% (%+.1f pt) — อ่านหมายเหตุภาษี / BOI ก่อนอธิบาย (%s; %s)" % (
                            lab(per), etr * 100, lab(prev[0]), prev[1] * 100, (etr - prev[1]) * 100, t["src"], b["src"])})
        prev = (per, etr) if etr is not None else None
    return out


def note_candidates(fin, fy_key):
    """file:line pointers per NOTE_TOPICS in the newest annual notes (lake .txt from financials.json source_files)"""
    be = int(fy_key[2:]) + 543
    files = [x for x in fin.get("source_files") or [] if re.search(r"_FS_FY-%d_notes(_en)?\.txt$" % be, x.replace("\\", "/"))]
    files = [x for x in files if not x.endswith("_en.txt")] or files          # Thai first (AGENTS.md)
    out = {}
    for tid, _, rx in NOTE_TOPICS:
        hits, r = [], re.compile(rx, re.I)
        for fp in files:
            try:
                lines = Path(fp).read_text(encoding="utf-8", errors="replace").split("\n")
            except OSError:
                continue
            for i, ln in enumerate(lines, 1):
                t = ln.replace("‌", "").strip()
                if t and len(t) < 400 and r.search(t):
                    hits.append({"file": Path(fp).name, "line": i, "doc": "notes", "text": t[:160]})
        out[tid] = hits[:12]
    return out


FLOW = ("rev", "gp", "np_owners", "core_np", "da", "ebitda", "sga", "capex", "cfo")
LINES_FY = [
    ("rev", "รายได้จากการขาย"), ("total_rev", "รายได้รวม"), ("gp", "กำไรขั้นต้น"), ("gpm", "อัตรากำไรขั้นต้น (GPM)"),
    ("sga", "SG&A"), ("sga_pct", "% SG&A ต่อรายได้จากการขาย"), ("ebit", "EBIT (รวมรายได้อื่น)"), ("ebit_m", "EBIT Margin"),
    ("np_owners", "กำไรสุทธิ"), ("npm", "อัตรากำไรสุทธิ (NPM)"), ("one_off", "FX หลังภาษี + รายการพิเศษ (ตัดออก)"),
    ("core_np", "กำไรปกติ (NP − FX − เพลิงไหม้ หลังภาษี)"), ("da", "ค่าเสื่อมราคาและค่าตัดจำหน่าย"), ("ebitda", "EBITDA"),
    ("ebitda_m", "EBITDA Margin"), ("cash_total", "เงินสด + เงินลงทุนระยะสั้น"), ("debt_lease", "หนี้มีดอกเบี้ย + สัญญาเช่า"),
    ("net_cash", "เงินสดสุทธิ"), ("liab", "หนี้สินรวม"), ("tot_equity", "ส่วนของผู้ถือหุ้นรวม"), ("de", "หนี้สินรวม/ทุน (เท่า)"),
    ("roe", "ROE"), ("roa", "ROA"), ("roic", "ROIC (EBIT×(1−ETR) / (ทุน+หนี้+สัญญาเช่า−เงินสด))"), ("dso", "ระยะเวลาเก็บหนี้ (วัน)"),
    ("dio", "ระยะเวลาขายสินค้า (วัน, สินค้าคงเหลือ/ต้นทุนขาย)"), ("cfo", "กระแสเงินสดจากการดำเนินงาน"),
    ("capex", "รายจ่ายลงทุน (เงินสดจ่ายจริง, L19)"), ("capex_da", "Capex / ค่าเสื่อม (เท่า)"), ("fcf", "กระแสเงินสดอิสระ (FCF)"),
    ("cfo_ebitda", "CFO / EBITDA (เท่า)"), ("eps", "EPS (บาท)"), ("divp", "เงินปันผลจ่าย (งบกระแสเงินสด)"),
    ("payout_cash", "เงินปันผลจ่าย / กำไรสุทธิ (ฐานเงินสด ไม่ใช่ DPS)"),
]
PCTK = {"gpm", "sga_pct", "ebit_m", "npm", "ebitda_m", "roe", "roa", "roic", "payout_cash", "share", "gpm_chg"}
RATIO = {"de", "capex_da", "cfo_ebitda"}
INV = [("inv_rm", "วัตถุดิบ"), ("inv_wip", "งานระหว่างทำ"), ("inv_fg", "สินค้าสำเร็จรูป"), ("inv_transit", "สินค้าระหว่างทาง"),
       ("inv_total", "รวมสินค้าคงเหลือ (หมายเหตุ)")]


def is_factory(sdir, ticker):
    fin = S.load_json(os.path.join(sdir, "report", "%s_financials.json" % ticker))
    asm = S.load_json(os.path.join(sdir, "report", "%s_assumptions.json" % ticker))
    return bool(fin) and BF.is_factory(fin, asm)


def label(ticker, key):
    """json key -> 'FY2568 (เม.ย.68–มี.ค.69)' (memory.md L17)"""
    return fiscal.display(ticker, fiscal.from_key(key))


def short(key):
    """json key -> column head 'FY2568' / '6M/2569' (the month ranges are printed once under the table)"""
    return fiscal.from_key(key).replace("FY-", "FY").replace("-", "/")


def q_end(ticker, qkey):
    return fiscal.period_end(ticker, fiscal.from_key(qkey))


def analyst_of(path):
    """guru_<name>__<file> (lake_adapter S0) names the analyst; an `analyst:` line in the file wins"""
    who = S.note_analyst(path)
    if who != S.DEFAULT_ANALYST:
        return who
    m = re.match(r"guru_([^_]+(?:_[^_]+)*)__", os.path.basename(path))
    return m.group(1) if m else who


def reference_notes(sdir, ticker, q_last, max_posts=25):
    """deepdive.reference_notes with the fiscal quarter end (TMW Q2 = 30 Sep, not 30 Jun) and the guru name"""
    d = os.path.join(sdir, "md", "analyst_notes")
    out = {"notes": [], "posts": [], "more": 0, "shared": 0, "undated": 0, "index": None}
    if not os.path.isdir(d):
        return out
    y, q = S.qsplit(q_last)
    last_tag = "%dQ%d" % (y + 543, q)
    hi = (q_end(ticker, q_last) + timedelta(days=135)).strftime("%Y-%m-%d")
    for f in sorted(os.listdir(d)):
        if not f.endswith(".md"):
            continue
        m = re.search(r"(\d{4})Q([1-4])", f)
        if m and m.group(0) > last_tag:
            continue
        out["notes"].append({"file": os.path.join(d, f), "period": m.group(0) if m else None, "who": analyst_of(os.path.join(d, f))})
    idx = os.path.join(d, "fb", "index.json")
    if os.path.isfile(idx):
        allp = S.load_json(idx) or []
        out["index"] = idx
        own = [e for e in allp if e.get("kind") == "own" and e.get("chars", 0) >= 150]
        out["shared"] = sum(1 for e in allp if e.get("kind") != "own")
        out["undated"] = sum(1 for e in own if not e.get("date"))
        sel = sorted((e for e in own if e.get("date") and e["date"] <= hi), key=lambda e: e["date"], reverse=True)
        out["more"] = max(0, len(sel) - max_posts)
        out["posts"] = [{"file": os.path.join(d, "fb", e["file"]), "date": e["date"], "period": e.get("quarter_hint"),
                         "title": (e.get("title") or "")[:70], "chars": e.get("chars")} for e in sel[:max_posts]]
    return out


def lake_dir():
    import json
    cfg = json.loads(Path(r"D:\.AI\mydata_bot\config\config.json").read_text(encoding="utf-8"))
    return Path(cfg["data_lake_dir"])


def sectors(asm, lake=None):
    r"""owner-chosen sector folders under <lake>\etc\sectors\ (Tier 3 papers only). None chosen = say so."""
    names = asm.get("sectors") or []
    out = {"chosen": names, "folders": []}
    if not names:
        return out
    base = Path(lake or lake_dir()) / "etc" / "sectors"
    for e in names:
        n, role, note = (e, "main", "") if isinstance(e, str) else (e.get("name"), e.get("role", "main"), e.get("note", ""))
        skip = set(() if isinstance(e, str) else e.get("exclude") or [])     # sub-folders the owner keeps out (UTP: utp)
        d = base / n
        if not d.is_dir():
            out["folders"].append({"name": n, "role": role, "note": note, "path": str(d), "missing": True, "cards": [], "files": 0})
            continue
        files = [f for f in d.rglob("*") if f.is_file() and not skip & set(f.relative_to(d).parts[:-1])]
        cards = sorted(str(f) for f in files if f.name.endswith(".card.md"))
        out["folders"].append({"name": n, "role": role, "note": note, "path": str(d), "missing": False, "cards": cards,
                               "files": len(files), "exclude": sorted(skip)})
    out["chosen"] = [f["name"] for f in out["folders"]]
    return out


def lake_papers(ticker, lake=None):
    """Tier 3 material on this stock in the lake: broker digest + ThaiVI digest index (context only, never a figure)"""
    ref = Path(lake or lake_dir()) / "TH" / ticker / "references"
    out = []
    for pat in ("broker_research.md", "*_THAIVI_digest-index.md", "*BROKER*"):
        out += sorted(str(p) for p in ref.glob(pat) if p.is_file())
    return list(dict.fromkeys(out))


def leading(sdir, ticker, q_last):
    """leading_cipa.py output for the last reported quarter (Tier 3 lead, never a table figure). Hypotheses that use
    DEFAULT scenarios are not copied: they are the owner's assumptions to set."""
    lab = fiscal.from_key(q_last)
    p = os.path.join(sdir, "report", "%s_leading_%s.json" % (ticker, lab))
    d = S.load_json(p)
    if not d:
        return {"file": None, "quarter": lab}
    # leading_cipa: 'cipa_yoy'; leading_tog (owner 1 Dec 2569): 'export_yoy' (Thai customs) - same role in the digest
    lead = lambda r: r.get("cipa_yoy", r.get("export_yoy"))
    bt = [r for r in d.get("backtest") or [] if r.get("seg_yoy") is not None and lead(r) is not None]
    return {"file": p, "report": "reports/%s/%s_leading_%s.md" % (ticker, ticker, lab), "quarter": lab, "segment": (d.get("segment") or {}).get("name") if isinstance(d.get("segment"), dict) else d.get("segment"),
            "n": d.get("n"), "hits": d.get("hits"), "beta": d.get("beta"),
            "pairs": [{"q": r["q"], "seg_yoy": r["seg_yoy"], "cipa_yoy": lead(r)} for r in bt[-6:]],
            "nowcast": d.get("nowcast") or {},
            "lead_name": d.get("lead_name") or ("CIPA" if any("cipa_yoy" in r for r in d.get("backtest") or []) else "ส่งออกไทย HS 90015000")}


def peer_rows(asm, ticker):
    """owner-listed peers only (assumptions `peers`), from their own factory financials.json under work_root"""
    import deepdive as D
    root = S._js_work_root()
    rows, missing = [], []
    for t in asm.get("peers") or []:
        fp = os.path.join(root or "", t, "report", "%s_financials.json" % t)
        pf = S.load_json(fp) if root else {}
        if not pf or not BF.is_factory(pf, {}):
            missing.append(t)
            continue
        pfx = S.F(pf, {})
        ys = sorted(y for y in pf.get("years", []) if pfx.get("rev_hosp", "FY%d" % y) is not None)
        if not ys:
            missing.append(t)
            continue
        prv = D.fy_lines(pfx, "FY%d" % (ys[-1] - 1)) if len(ys) > 1 else None
        pl = D.fy_lines(pfx, "FY%d" % ys[-1], prv)
        rows.append({"ticker": t, "fy": "FY%d" % ys[-1], "rev": pl.get("rev"), "gpm": pl.get("gpm"), "npm": pl.get("npm"),
                     "roe": pl.get("roe"), "de": pl.get("de"), "net_cash": pl.get("net_cash"), "src": fp})
    return rows, missing


def candidate_files(sdir):
    """deepdive.candidates' file set without the One-Report archive copy (same text twice)"""
    files = (glob.glob(os.path.join(sdir, "md", "raw", "*.md")) + glob.glob(os.path.join(sdir, "PDF", "*.txt")) +
             glob.glob(os.path.join(sdir, "md", "*.md")) + glob.glob(os.path.join(sdir, "*.md")))
    return [f for f in files if not f.endswith("_archive.md")]


class OpsF:
    """TRT (sales + service + construction contract): the digest's 'rev' / 'cogs' / 'gp' = all operating lines, so GP ties to
    the segment note and EBIT to the statement's operating profit (FY2568 202.06). The workbook keeps its own rows."""
    REV, COST = ("rev_sales", "rev_service", "rev_contract"), ("cogs", "cogs_service", "cost_contract")

    def __init__(self, fx):
        self.fx, self.facts, self.src = fx, fx.facts, fx.src

    def get(self, key, per, ent="C"):
        if key not in ("rev_hosp", "cogs"):
            return self.fx.get(key, per, ent)
        keys = self.REV if key == "rev_hosp" else self.COST
        got = [(k, self.facts.raw(ent, k, per)) for k in keys]
        if got[0][1][0] is None:
            return None
        v = sum(abs(x) if key == "cogs" else x for _, (x, _) in got if x is not None)
        self.src["%s|%s" % (key, per)] = " + ".join("%s: %s" % (k, s) for k, (x, s) in got if x)
        return v


def build_pack(sdir, ticker, root=None):
    import deepdive as D
    fin_p = os.path.join(sdir, "report", "%s_financials.json" % ticker)
    asm_p = os.path.join(sdir, "report", "%s_assumptions.json" % ticker)
    fin, asm = S.load_json(fin_p), S.load_json(asm_p)
    if fin.get("extractor") == "extract_fs_lake.py":    # DPS = factsheet XD table (owner 2 Dec 2569)
        import dividends_factsheet
        dividends_factsheet.apply(fin, asm, os.path.join(sdir, "report"), ticker)
    if fin.get("extractor") != "extract_fs_lake.py":
        raise SystemExit("STOP: %s is not from extract_fs_lake.py - run extract_fs_lake.py %s first (the hospital "
                         "extractors never run for a factory stock)" % (fin_p, ticker))
    fx = S.F(fin, asm)
    ops = bool(getattr(fx.facts, "multi_rev", False))
    if ops:
        fx = OpsF(fx)
    rev_lab = "รายได้จากการดำเนินงาน (ขาย + บริการ + สัญญาก่อสร้าง)" if ops else "รายได้จากการขาย"
    g = fx.get
    years = sorted(y for y in fin.get("years", []) if g("rev_hosp", "FY%d" % y) is not None)[-6:]
    if not years:
        raise RuntimeError("no annual sales revenue in %s" % fin_p)
    L, prev = {}, None
    for y in [years[0] - 1] + years:
        per = "FY%d" % y
        if g("rev_hosp", per) is None and y != years[0] - 1:
            continue
        L[per] = D.fy_lines(fx, per, prev)
        prev = L[per]
    L.pop("FY%d" % (years[0] - 1), None)
    fys = ["FY%d" % y for y in years]

    quarters = sorted(q for q in fin.get("quarters", []) if g("rev_hosp", q) is not None)
    q_last = quarters[-1]
    y, qn = S.qsplit(q_last)
    ytd = ytd_py = None
    if qn < 4:                                   # fiscal YTD: the keys are the company's fiscal quarters
        ytd, ytd_py = "%dM%d" % (3 * qn, y), "%dM%d" % (3 * qn, y - 1)
        for p, pv in ((ytd, "FY%d" % (y - 1)), (ytd_py, "FY%d" % (y - 2))):
            L[p] = D.fy_lines(fx, p, L.get(pv), ann=4 / qn)
            qq = ["%sQ%d" % (p[-4:], k) for k in range(1, qn + 1)]
            ql = {q: S.period_lines(fx, q) for q in qq}
            for k in S.FLOW_LINES:
                if L[p].get(k) is None and all(ql[q].get(k) is not None for q in qq):
                    L[p][k] = sum(ql[q][k] for q in qq)
            if L[p].get("gp") is not None and L[p].get("rev"):
                L[p]["gpm"] = L[p]["gp"] / L[p]["rev"]
    cols = fys + ([ytd_py, ytd] if ytd else [])
    for per in cols:                            # factory-only lines
        Lp = L[per]
        inv, cogs = g("inv_total", per) if per.startswith("FY") else None, Lp.get("cogs")
        Lp["inv_total"] = inv
        Lp["dio"] = inv / cogs * 365 if inv is not None and cogs else None
        Lp["payout_cash"] = (Lp["divp"] / Lp["np_owners"]) if Lp.get("divp") and Lp.get("np_owners") and Lp["np_owners"] > 0 else None
    for i, per in enumerate(fys[1:], 1):
        p0 = L[fys[i - 1]]
        for k in FLOW:
            L[per][k + "_g"] = S.pct(L[per].get(k), p0.get(k))
        L[per]["gpm_chg"] = (L[per]["gpm"] - p0["gpm"]) if L[per].get("gpm") is not None and p0.get("gpm") is not None else None
        dr = (L[per].get("rev") or 0) - (p0.get("rev") or 0)
        L[per]["incr_gpm"] = ((L[per]["gp"] - p0["gp"]) / dr) if L[per].get("gp") is not None and p0.get("gp") is not None \
            and abs(dr) > 0.01 * (p0.get("rev") or 1) else None
    if ytd:
        for k in FLOW:
            L[ytd][k + "_g"] = S.pct(L[ytd].get(k), L[ytd_py].get(k))
        L[ytd]["gpm_chg"] = (L[ytd]["gpm"] - L[ytd_py]["gpm"]) if L[ytd].get("gpm") is not None and L[ytd_py].get("gpm") is not None else None

    n = len(fys) - 1
    cagrs = {k: D.cagr(L[fys[0]].get(k), L[fys[-1]].get(k), n) for k in ("rev", "gp", "np_owners", "core_np", "ebitda", "tot_equity", "da")}
    # trend base: 3 fiscal years back, no year skipped (the hospital COVID rule is not applied; owner may set
    # assumptions `trend_base` = "FY2022" to choose another base)
    base = asm.get("trend_base") if asm.get("trend_base") in fys[:-1] else fys[max(0, len(fys) - 4)]
    n3 = fys.index(fys[-1]) - fys.index(base)
    cagr3 = {k: D.cagr(L[base].get(k), L[fys[-1]].get(k), n3) for k in ("rev", "gp", "np_owners", "core_np", "ebitda", "da")}

    # segments (note 'ข้อมูลทางการเงินจำแนกตามส่วนงาน', tied to sales by fs_notes_factory) + domestic / export
    seg_names = fin.get("segments") or {}
    seg_rows = []
    gp_tot = {per: sum(g("%s_gp" % s, per) or 0 for s in seg_names) for per in cols}
    for s in sorted(seg_names, key=lambda x: int(x[3:])):
        r = {"id": s, "label": seg_names[s].replace("ส่วนงานผลิตและจำหน่าย", ""), "rev": {}, "gp": {}, "gpm": {}, "share": {}, "gp_share": {},
             "rev_g": {}, "gp_g": {}}
        for i, per in enumerate(cols):
            rv, gp = g("%s_rev" % s, per), g("%s_gp" % s, per)
            r["rev"][per], r["gp"][per] = rv, gp
            r["gpm"][per] = gp / rv if rv and gp is not None else None
            r["share"][per] = rv / L[per]["rev"] if rv is not None and L[per].get("rev") else None
            r["gp_share"][per] = gp / gp_tot[per] if gp is not None and gp_tot.get(per) else None
        for i, per in enumerate(fys[1:], 1):
            r["rev_g"][per] = S.pct(r["rev"].get(per), r["rev"].get(fys[i - 1]))
            r["gp_g"][per] = S.pct(r["gp"].get(per), r["gp"].get(fys[i - 1]))
        if ytd:
            r["rev_g"][ytd] = S.pct(r["rev"].get(ytd), r["rev"].get(ytd_py))
            r["gp_g"][ytd] = S.pct(r["gp"].get(ytd), r["gp"].get(ytd_py))
        seg_rows.append(r)
    # priority one = the product that contributes the most gross profit in the latest year (not the highest margin)
    top = max(seg_rows, key=lambda r: r["gp"].get(fys[-1]) or 0)["id"] if seg_rows else None
    geo_rows = []
    for k, lab in (("rev_dom", "ในประเทศ"), ("rev_exp", "ส่งออก")):
        vals = {p: g(k, p) for p in cols}
        if any(v is not None for v in vals.values()):
            geo_rows.append({"id": k, "label": lab, "vals": vals,
                             "share": {p: vals[p] / L[p]["rev"] if vals[p] is not None and L[p].get("rev") else None for p in cols}})
    nature = []
    for _, lab, k in BF.FACTORY_NATURE:
        vals = {p: g(k, p) for p in fys}
        vals = {p: abs(v) if v is not None and k != "exp_chg_inv" else v for p, v in vals.items()}
        if any(v is not None for v in vals.values()):
            nature.append({"id": k, "label": lab, "vals": vals,
                           "share": {p: vals[p] / L[p]["rev"] if vals[p] is not None and L[p].get("rev") else None for p in fys}})
    inventory = []
    for k, lab in INV:
        vals = {p: g(k, p) for p in fys}
        if any(v is not None for v in vals.values()):
            inventory.append({"id": k, "label": lab, "vals": vals})

    # cost-cycle and operating-leverage METRICS (no phase name: thresholds are the owner's open decision)
    last2 = fys[-2:]
    cd = [L[p].get("capex_da") for p in last2 if L[p].get("capex_da") is not None]
    lifecycle = {"phase": phase_text(asm), "capex_da_avg_2y": sum(cd) / len(cd) if cd else None,
                 "gpm_trend_3y": (L[fys[-1]]["gpm"] - L[base]["gpm"]) if L[fys[-1]].get("gpm") is not None and L[base].get("gpm") is not None else None,
                 "da_minus_rev_cagr3": (cagr3["da"] - cagr3["rev"]) if None not in (cagr3.get("da"), cagr3.get("rev")) else None,
                 "corenp_minus_rev_cagr3": (cagr3["core_np"] - cagr3["rev"]) if None not in (cagr3.get("core_np"), cagr3.get("rev")) else None,
                 "ytd_gpm_chg": L[ytd].get("gpm_chg") if ytd else None, "base": base}
    lev_rows = []
    for i, per in enumerate(fys[1:], 1):
        p0, p1 = L[fys[i - 1]], L[per]
        rg, pg = S.pct(p1.get("rev"), p0.get("rev")), S.pct(p1.get("core_pbt"), p0.get("core_pbt"))
        lev_rows.append({"fy": per, "rev_g": rg, "pbt_g": pg, "pbt_key": "core_pbt",
                         "mult": pg / rg if rg is not None and pg is not None and rg > 0.005 else None,
                         "incr_gpm": p1.get("incr_gpm"), "gpm": p1.get("gpm"), "sga_g": p1.get("sga_g"), "capex_da": p1.get("capex_da")})
    lifecycle_pop = {"rows": lev_rows, "phase": phase_text(asm), "flag": "", "shown": phase_text(asm), "note": ""}

    last = L[fys[-1]]
    cc = [L[p].get("cfo_ebitda") for p in fys[-3:] if L[p].get("cfo_ebitda") is not None]
    comp = [{"name": "ROE ปีล่าสุด", "value": last.get("roe")},
            {"name": "รายได้ CAGR %d ปี จาก %s" % (n3, short(base)), "value": cagr3.get("rev")},
            {"name": "D/E (เท่า)", "value": last.get("de")}, {"name": "เงินสดสุทธิ (ลบ.)", "value": last.get("net_cash")},
            {"name": "CFO/EBITDA เฉลี่ย 3 ปี (เท่า)", "value": sum(cc) / len(cc) if cc else None},
            {"name": "ROIC ปีล่าสุด", "value": last.get("roic")}, {"name": "GPM เปลี่ยนจาก %s (pt)" % short(base), "value": lifecycle["gpm_trend_3y"]}]

    flags = []
    p1, p0 = fys[-1], fys[-2] if len(fys) > 1 else None
    if p0:
        for k in ("rev", "gp", "sga", "np_owners", "core_np", "da", "capex", "recv", "cash_total", "cfo", "inv_total"):
            c = S.pct(L[p1].get(k), L[p0].get(k))
            if c is not None and abs(c) > 0.15 and abs((L[p1].get(k) or 0) - (L[p0].get(k) or 0)) >= 5:
                lab = (rev_lab if k == "rev" else dict(LINES_FY).get(k)) or dict(S.LINE_DEFS).get(k, k if k != "inv_total" else "สินค้าคงเหลือ")
                flags.append({"id": "fy_%s" % k, "change": c, "text": "%s %s %+.1f%% (%s → %s ลบ.)" % (
                    lab, label(ticker, p1), c * 100, "{:,.2f}".format(L[p0][k]), "{:,.2f}".format(L[p1][k]))})
        for r in nature:
            a, b = r["share"].get(p1), r["share"].get(p0)
            if a is not None and b is not None and abs(a - b) >= 0.01:
                flags.append({"id": "nature_%s" % r["id"], "change": a - b, "text": "%s/รายได้ %s %.1f%% เทียบ %.1f%% (%+.1f pt)" % (
                    r["label"], label(ticker, p1), a * 100, b * 100, (a - b) * 100)})
        for r in seg_rows:
            a, b = r["gpm"].get(p1), r["gpm"].get(p0)
            if a is not None and b is not None and abs(a - b) >= 0.03:
                flags.append({"id": "seg_gpm_%s" % r["id"], "change": a - b, "text": "GPM %s %s %.1f%% เทียบ %.1f%% (%+.1f pt)" % (
                    r["label"], label(ticker, p1), a * 100, b * 100, (a - b) * 100)})

    flags += etr_flags(fin, fys, lambda x: label(ticker, x))

    checks = []
    for per in fys:
        a_, l_, e_ = L[per].get("assets"), L[per].get("liab"), L[per].get("tot_equity")
        if None not in (a_, l_, e_):
            checks.append({"label": "สมการงบดุล A = L + E (%s)" % short(per), "ok": abs(a_ - l_ - e_) < 0.5, "detail": "%.2f" % (a_ - l_ - e_)})
    for per in cols:
        sv = [r["rev"].get(per) for r in seg_rows]
        if seg_rows and all(v is not None for v in sv) and L[per].get("rev") is not None:
            d = sum(sv) - L[per]["rev"]
            checks.append({"label": "รายได้ส่วนงาน = %s ±1 ลบ. (%s)" % (rev_lab, short(per)), "ok": abs(d) <= 1, "detail": "%.2f" % d})
    for per in fys:
        it, bs = g("inv_total", per), g("inventory", per)
        if it is not None and bs is not None:
            checks.append({"label": "สินค้าคงเหลือ หมายเหตุ = งบ (%s)" % short(per), "ok": abs(it - bs) < 0.5, "detail": "%.2f" % (it - bs)})

    # market: current multiples only (memory.md L20); the owner's market block, refreshed by a newer SET factsheet
    mk = S.market_info(sdir, ticker, asm)
    ql = {}

    def QL(q):
        if q not in ql:
            ql[q] = S.period_lines(fx, q)
        return ql[q]
    np1 = S._ttm(QL, q_last, "core_np")
    price, sh = mk.get("price"), mk.get("shares_mn")
    eq_last = QL(q_last).get("tot_equity")
    mult = {"price": price, "as_of": mk.get("as_of"), "shares_mn": sh, "mcap": price * sh if price and sh else None,
            "core_np_ttm": np1, "pe_core_ttm": price * sh / np1 if price and sh and np1 and np1 > 0 else None,
            "pbv": price * sh / eq_last if price and sh and eq_last else None, "equity_q": q_last,
            "dps_last_fy": mk.get("dps_last_fy"), "div_yield": mk["dps_last_fy"] / price if mk.get("dps_last_fy") and price else None,
            "ev_ebitda": None}
    if mult["mcap"] and L[fys[-1]].get("net_cash") is not None and L[fys[-1]].get("ebitda"):
        mult["ev_ebitda"] = (mult["mcap"] - L[fys[-1]]["net_cash"]) / L[fys[-1]]["ebitda"]
        mult["ev_basis"] = "EV = มูลค่าตลาด − เงินสดสุทธิ %s; EBITDA %s" % (short(fys[-1]), short(fys[-1]))
    v = asm.get("valuation") or {}
    val_block = {"ok": False, "approved": bool(v.get("approved")),
                 "why": ("ยังไม่มีสมมติฐานมูลค่าที่เจ้าของอนุมัติ (valuation.approved) — ไม่ประเมินมูลค่า (memory.md L20)"
                         if not v.get("approved") else "เจ้าของอนุมัติสมมติฐานแล้ว แต่การคำนวณมูลค่าโรงงานอยู่ใน phase 4 — ยังไม่คำนวณ")}

    peers, peer_missing = peer_rows(asm, ticker)
    comp_name = asm.get("company") or {}
    pack = {
        "model": "factory", "roots": {"thstock_root": S.thstock_root(sdir), "sector_root": S.sector_root(sdir), "work_root": S._js_work_root()},
        "analyst_notes": reference_notes(sdir, ticker, q_last), "papers": {"lake": lake_papers(ticker)}, "sector": sectors(asm),
        "ticker": ticker, "stock_dir": os.path.abspath(sdir), "generated": datetime.now().isoformat(timespec="seconds"),
        "company": {"name_th": comp_name.get("name_th"), "name_en": comp_name.get("name_en")}, "industry": asm.get("industry"),
        "fys": fys, "trend_base": base, "trend_years": n3, "ytd": ytd, "ytd_py": ytd_py, "q_last": q_last,
        "labels": {p: label(ticker, p) for p in cols + [q_last]},
        "lines": L, "cagr": cagrs, "cagr3": cagr3, "n_years": n,
        "nature": nature, "segments": seg_rows, "geo_rows": geo_rows, "inventory": inventory,
        "lifecycle": lifecycle, "lifecycle_pop": lifecycle_pop,
        "scorecard": {"score": None, "pending": NO_SCORE, "components": comp},
        "top_segment": top, "leading": leading(sdir, ticker, q_last), "phase_lens": asm.get("phase_lens"),
        # paper-packaging industry data (MOC + OIE, Tier 3) for sector_paper.STOCKS (owner 29 Nov 2569: UTP) - None otherwise
        "sector_data": __import__("sector_paper").for_report(ticker, fin, fiscal.from_key(q_last), "FY"),
        "peers_note": asm.get("peers_note"),
        "raw_candidates": D.candidates(sdir, raw_rx(asm.get("raw_materials")), 30, files=candidate_files(sdir),
                                       good=CAP_GOOD, bad=CAP_BAD),
        "watch_candidates": text_hits(sdir, words_rx(WATCH_RX, asm.get("watch_names")), 30,
                                      prefer="|".join(re.escape(w) for w in asm.get("watch_names") or []) or None),
        "flags": flags, "checks": checks, "peers": peers, "peer_missing": peer_missing, "peers_chosen": asm.get("peers") or [],
        "one_offs": asm.get("one_offs") or [], "market": mk, "multiples": mult, "val_block": val_block,
        "cap_candidates": D.candidates(sdir, CAP_RX, 30, files=candidate_files(sdir), good=CAP_GOOD, bad=CAP_BAD),
        "note_candidates": note_candidates(fin, fys[-1]),
        "target_candidates": D.candidates(sdir, TGT_RX, 30, files=candidate_files(sdir), good=CAP_GOOD, bad=CAP_BAD),
        "sources": {"financials": fin_p, "assumptions": asm_p if os.path.isfile(asm_p) else None,
                    "fact_src": {k: v for k, v in fx.src.items() if k.split("|")[1] in cols}},
        "data_gaps": [],
    }
    if not any(L[p].get("dps") for p in fys):
        pack["data_gaps"].append("ไม่มี DPS ใน financials.json — แสดงเงินปันผลจ่ายตามงบกระแสเงินสด / กำไร (ฐานเงินสด) แทน; "
                                 "DPS ล่าสุดมาจาก market block (รัน dividends_factsheet.py %s เพื่อใช้ตาราง XD ของ SET factsheet)" % ticker)
    import backlog as BL, leading_htech as LH          # order backlog, Tier 2 (TRT only - owner 3 Dec 2569)
    pack["backlog"] = BL.report_lines(ticker, os.path.join(sdir, "report"), LH.folder(ticker).parent.parent / "transcripts", n=99)
    return pack


def text_hits(sdir, rx, limit=25, files=None, prefer=None):
    """file:line hits WITHOUT the digit requirement of deepdive.candidates (customer / competitor names are words)"""
    # Factory: no Thai diacritical folding (extract_mda is hospital-only); use regex as-is
    fold = lambda x: x
    r = re.compile(fold(rx), re.I)
    hits = []
    for f in sorted(set(files or candidate_files(sdir))):
        try:
            with open(f, encoding="utf-8", errors="replace") as fh:
                doc = ""
                for i, ln in enumerate(fh, 1):
                    if ln.startswith("# DOCUMENT:"):
                        doc = ln.split(":", 1)[1].strip()[:40]
                    t = ln.replace("‌", "").strip()
                    if 8 <= len(t) < 400 and r.search(fold(t)):
                        hits.append({"file": os.path.relpath(f, sdir), "line": i, "doc": doc, "text": t[:160]})
        except OSError:
            pass

    def yr(h):
        m = re.search(r"(25\d\d|20\d\d)", h["doc"] + h["file"])
        return int(m.group(1)) if m else 0
    pr = re.compile(fold(prefer), re.I) if prefer else None      # e.g. customer brand names first
    hits.sort(key=lambda h: (0 if pr and pr.search(fold(h["text"])) else 1, -yr(h), h["file"], h["line"]))
    return hits[:limit]


# ------------------------------------------------------------------------------------------ digest
def f2(v, pctv=False, d=2):
    return S.f2(v, pctv, d)


def _cands(w, title, hits, n=15):
    w(title)
    for h in hits[:n]:
        w("  %s:%d [%s] %s" % (h["file"], h["line"], h["doc"], h["text"][:110]))
    if not hits:
        w("  (ไม่พบในเอกสารของ work\\ — บันทึกเป็นช่องว่างของข้อมูล ห้ามเดา)")


def digest(p):
    out = []
    w = out.append
    t, fys, L = p["ticker"], p["fys"], p["lines"]
    cols = fys + ([p["ytd_py"], p["ytd"]] if p["ytd"] else [])

    def row(d, pc=False):
        return " ".join("%s %s" % (short(c), f2(d.get(c), pc)) for c in cols if c in d)
    w("%s %s | โรงงาน: %s | %s–%s + %s vs %s" % (t, p["company"].get("name_th") or "", p.get("industry") or "-",
                                                short(fys[0]), short(fys[-1]), short(p["ytd"]) if p["ytd"] else "-",
                                                short(p["ytd_py"]) if p["ytd_py"] else "-"))
    w("PERIODS (ปีบัญชีของบริษัท, memory.md L17): " + "; ".join(p["labels"][c] for c in cols) + "; ล่าสุด " + p["labels"][p["q_last"]])
    rt = p.get("roots") or {}
    sec = p.get("sector") or {}
    w("ROOTS: sector dir=%s | work root=%s | peers=%s | sector folders=%s" % (
        rt.get("sector_root") or "NOT FOUND", rt.get("work_root"),
        ",".join(p.get("peers_chosen") or []) or (p.get("peers_note") or "ยังไม่เลือก (รอเจ้าของ)"),
        ",".join(sec.get("chosen") or []) or "ยังไม่เลือก (รอเจ้าของ)"))
    w("READ ORDER: ลำดับความสำคัญของเจ้าของ 1-5 (%s) — 1 สินค้าที่ทำกำไรมากที่สุด + leading indicator, 2 วัตถุดิบ, "
      "3 SG&A, 4 กำลังการผลิต, 5 คู่แข่ง/คู่ค้า/สินค้าทดแทน" % PLAYBOOK)
    for gap in p.get("data_gaps") or []:
        w("  ⚠ DATA GAP: " + gap)
    an = p.get("analyst_notes") or {}
    if an.get("notes") or an.get("posts"):
        names = sorted({n.get("who") for n in an.get("notes") or []} or {S.DEFAULT_ANALYST})
        lens = " — ใช้แทนเกณฑ์ phase (phase_lens)" if p.get("phase_lens") in names else ""
        w("\nREFERENCE ANALYST (%s)%s — Tier 3 (guru): read for the view and the questions; every figure is checked "
          "against the filings, a difference goes to `conflicts`." % (", ".join(names), lens))
        for n in an.get("notes") or []:
            w("  REFERENCE NOTE%s [%s]: %s" % (" %s" % n["period"] if n.get("period") else "", n.get("who"), n["file"]))
        for n in an.get("posts") or []:
            w("  REFERENCE POST %s [%s, %s chars] %s — %s" % (n["date"], n.get("period") or "-", n.get("chars"), n.get("title"), n["file"]))

    w("\n%-12s " % "THB mn" + " ".join("%10s" % short(c) for c in cols))
    for k, _ in LINES_FY:
        vals = []
        for c in cols:
            v = L.get(c, {}).get(k)
            vals.append(f2(v, k in PCTK) if k not in RATIO else ("%.2f" % v if v is not None else "·"))
        w("%-12s " % k + " ".join("%10s" % x for x in vals))
    w("growth YoY (rev/gp/core_np): " + "; ".join("%s %s/%s/%s" % (short(c), f2(L[c].get("rev_g"), True), f2(L[c].get("gp_g"), True),
                                                                   f2(L[c].get("core_np_g"), True)) for c in cols if L.get(c, {}).get("rev_g") is not None))
    w("CAGR %d-year: " % p["n_years"] + "; ".join("%s %s" % (k, f2(v, True)) for k, v in p["cagr"].items()) +
      " | %d-year from %s: " % (p["trend_years"], short(p["trend_base"])) +
      "; ".join("%s %s" % (k, f2(v, True)) for k, v in p["cagr3"].items()))

    # ---- priority 1: the product that contributes the most profit, then its leading indicator
    top = p.get("top_segment")
    w("\nPRIORITY 1 — สินค้าที่ทำกำไรให้บริษัทมากที่สุด (ส่วนแบ่งกำไรขั้นต้น ไม่ใช่ margin สูงสุด; หมายเหตุส่วนงาน Tier 1):")
    for r in sorted(p["segments"], key=lambda r: r["id"] != top):
        w("  %s %s%s" % (r["id"], r["label"], ("  ← กำไรขั้นต้นมากที่สุด %s" % short(fys[-1])) if r["id"] == top else ""))
        w("    rev       " + row(r["rev"]))
        w("    rev share " + row(r["share"], True))
        w("    GP        " + row(r["gp"]))
        w("    GP share  " + row(r["gp_share"], True))
        w("    GPM       " + row(r["gpm"], True))
        w("    rev YoY   " + row(r["rev_g"], True) + " | GP YoY " + row(r["gp_g"], True))
    for r in p["geo_rows"]:
        w("  GEO %-8s " % r["label"] + " ".join("%s %s (%s)" % (short(c), f2(r["vals"].get(c)), f2(r["share"].get(c), True))
                                              for c in cols if r["vals"].get(c) is not None))
    ld = p.get("leading") or {}
    if ld.get("file"):
        w("  LEADING (Tier 3 lead, never a table figure) %s -> %s" % (ld["file"], ld["report"]))
        ln = ld.get("lead_name") or "CIPA"
        w("    segment %s vs %s: backtest n=%s, direction hits %s/%s, beta %s (segment YoY ≈ beta × lead YoY)%s" % (
            ld.get("segment"), ln, ld.get("n"), ld.get("hits"), ld.get("n"), f2(ld.get("beta")),
            " — sample < 8, small" if (ld.get("n") or 0) < 8 else ""))
        w("    pairs " + "; ".join("%s seg %+.1f%% / %s %+.1f%%" % (x["q"], x["seg_yoy"], ln, x["cipa_yoy"]) for x in ld["pairs"]))
        nc = ld.get("nowcast") or {}
        if "series" not in nc and nc.get("yoy") is not None:      # leading_tog: one series {q, months, value, yoy}
            nc = {"quarter": nc.get("q"), "series": [{"name": ln, "yoy": nc["yoy"], "months": nc.get("months")}]}
        got = [x for x in nc.get("series") or [] if x.get("yoy") is not None]
        w("    nowcast %s: %s" % (nc.get("quarter") or "-", "; ".join(
            "%s %+.1f%% (%s)" % (x["name"], x["yoy"], ",".join(x.get("months") or [])) for x in got) or "ยังไม่มีเดือนของ CIPA ที่ประกาศแล้ว"))
        if ln == "CIPA":
            w("    scenarios of leading_cipa.py are DEFAULT assumptions - the owner sets them; not copied here")
    elif p.get("sector_data"):
        w("  LEADING: อุตสาหกรรม MOC + OIE (Tier 3, sector_paper.py) แทน CIPA — ดู SECTOR DATA ด้านล่าง")
    else:
        w("  LEADING: ไม่มี %s_leading_%s.json — run leading_cipa.py %s (ต้องมีก่อนเขียน priority 1)" % (t, ld.get("quarter"), t))
    if p.get("backlog"):                             # TRT order backlog (Tier 2: company slides, may enter tables labelled T2)
        w("  BACKLOG (Tier 2, backlog.py):")
        for x in p["backlog"]:
            if x.startswith("|") or x.startswith("แผนส่งมอบ"):
                w("    " + x)
    for f in sec.get("folders") or []:
        w("  SECTOR %s [%s] (Tier 3, context only)%s: %s" % (
            f["name"], f.get("role", "main"), (" — " + f["note"]) if f.get("note") else "",
            "MISSING " + f["path"] if f["missing"] else "%d files, %d cards -> %s" % (f["files"], len(f["cards"]), f["path"])))
        for c in f["cards"][:6]:
            w("    CARD %s" % c)
    if not sec.get("folders"):
        w("  SECTOR: ยังไม่เลือกโฟลเดอร์ใน etc\\sectors (assumptions `sectors`, รอเจ้าของ)")
    sd = p.get("sector_data")
    if sd:                                           # the tables the report prints in §1/§2/§4/§5 (script-computed)
        w("  SECTOR DATA (MOC + OIE, Tier 3 lead, never a company figure) -> %s" % sd["file"])
        for x in sd["head"][1:]:
            w("    " + x)
        for k, lab in (("p1", "priority 1 demand"), ("p2", "priority 2 import prices"), ("p4", "priority 4 cap util"),
                       ("p5", "priority 5 imports by country")):
            w("    [%s]" % lab)
            for x in sd["parts"][k]:
                if x.strip():
                    w("    " + x)

    # ---- priority 2: raw materials
    w("\nPRIORITY 2 — ต้นทุนวัตถุดิบ (ความผันผวนกระทบ GPM):")
    for r in p["nature"]:
        if r["id"] in ("exp_rm", "exp_chg_inv"):
            w("  NATURE %-12s " % r["id"] + " ".join("%s %s (%s)" % (short(c), f2(r["vals"].get(c)), f2(r["share"].get(c), True)) for c in fys))
    for r in p["inventory"]:
        w("  INVENTORY %-11s " % r["id"] + " ".join("%s %s" % (short(c), f2(r["vals"].get(c))) for c in fys))
    w("  GPM total " + " ".join("%s %s" % (short(c), f2(L[c].get("gpm"), True)) for c in cols) +
      " | DIO " + " ".join("%s %s" % (short(c), f2(L[c].get("dio"), d=0)) for c in fys))
    _cands(w, "  RAW MATERIAL candidates (ราคา / ต้นทุนวัตถุดิบใน MD&A, One Report):", p.get("raw_candidates") or [])

    # ---- priority 3: SG&A
    w("\nPRIORITY 3 — แนวโน้ม SG&A:")
    for k, lab in (("selling", "ค่าใช้จ่ายขาย"), ("admin", "ค่าใช้จ่ายบริหาร"), ("sga", "SG&A"), ("sga_pct", "SG&A / รายได้"),
                   ("sga_g", "SG&A YoY")):
        w("  %-16s " % lab + " ".join("%s %s" % (short(c), f2(L[c].get(k), k in ("sga_pct", "sga_g"))) for c in cols if k in L[c]))
    for r in p["nature"]:
        if r["id"] in ("exp_staff", "exp_freight", "exp_tech_fee", "exp_directors", "exp_utilities", "exp_da", "exp_mold"):
            w("  NATURE %-14s " % r["id"] + " ".join("%s %s (%s)" % (short(c), f2(r["vals"].get(c)), f2(r["share"].get(c), True)) for c in fys))

    # ---- priority 4: capacity
    lc = p["lifecycle"]
    w("\nPRIORITY 4 — กำลังการผลิตและอัตราการใช้กำลังการผลิต:")
    w("  COST CYCLE metrics: capex/D&A 2y %s | GPM since %s %s pt | D&A−rev CAGR %s | coreNP−rev CAGR %s | YTD GPM %s pt" % (
        f2(lc["capex_da_avg_2y"]), short(lc["base"]), f2((lc["gpm_trend_3y"] or 0) * 100 if lc["gpm_trend_3y"] is not None else None),
        f2(lc["da_minus_rev_cagr3"], True), f2(lc["corenp_minus_rev_cagr3"], True),
        f2(lc["ytd_gpm_chg"] * 100 if lc["ytd_gpm_chg"] is not None else None)))
    w("  OPERATING LEVERAGE metrics (core PBT growth ÷ revenue growth): " + "; ".join("%s rev %s core_pbt %s x%s incrGPM %s capex/D&A %s" % (
        short(r["fy"]), f2(r["rev_g"], True), f2(r["pbt_g"], True), f2(r["mult"], d=1), f2(r["incr_gpm"], True),
        f2(r["capex_da"])) for r in p["lifecycle_pop"]["rows"]))
    w("  PHASE: " + lc["phase"])
    _cands(w, "  CAPACITY candidates (กำลังการผลิต / U-rate / สายการผลิต — every figure needs a src):", p["cap_candidates"], 20)

    # ---- notes to read before writing "ไม่เปิดเผย" (memory.md L33)
    for tid, name, _ in NOTE_TOPICS:
        _cands(w, "  NOTES %s (%s) — อ่านก่อนเขียนว่าไม่เปิดเผย:" % (tid, name), (p.get("note_candidates") or {}).get(tid) or [], 6)

    # ---- priority 5: competitors, customers, substitutes
    w("\nPRIORITY 5 — คู่แข่ง คู่ค้า สินค้าทดแทน:")
    if p["peers"]:
        w("  PEERS (owner-listed, own financials.json): " + "; ".join("%s %s rev %s GPM %s ROE %s D/E %s" % (
            r["ticker"], short(r["fy"]), f2(r["rev"], d=0), f2(r["gpm"], True), f2(r["roe"], True),
            ("%.2f" % r["de"]) if r.get("de") is not None else "·") for r in p["peers"]))
    w("  PEERS: %s" % (("missing data " + ", ".join(p["peer_missing"])) if p["peer_missing"] else
                       (p.get("peers_note") or ("-" if p["peers_chosen"] else "ยังไม่เลือก peer (assumptions `peers`, รอเจ้าของ)"))))
    _cands(w, "  CUSTOMER / COMPETITOR / SUBSTITUTE candidates:", p.get("watch_candidates") or [], 20)

    # ---- the rest: market, checks, flags, guidance
    m = p["multiples"]
    w("\nMULTIPLES (current, no fair value): price %s บาท (%s) | mcap %s ลบ. | core NP TTM to %s %s ลบ. | P/E core TTM %s | "
      "P/BV %s | EV/EBITDA %s | DPS ล่าสุด %s → yield %s" % (
          f2(m["price"]), m["as_of"], f2(m["mcap"], d=0), short(p["q_last"]), f2(m["core_np_ttm"]), f2(m["pe_core_ttm"], d=1),
          f2(m["pbv"]), f2(m["ev_ebitda"], d=1), f2(m["dps_last_fy"]), f2(m["div_yield"], True)))
    w("VALUATION: " + p["val_block"]["why"])
    sc = p["scorecard"]
    w("BASICS (%s): " % sc["pending"] + "; ".join(
        "%s %s" % (c["name"], f2(c["value"], c["name"].startswith(("ROE", "รายได้", "ROIC")))) for c in sc["components"]))
    for c in p["checks"]:
        if not c["ok"]:
            w("CHECK ❌ %s (diff %s)" % (c["label"], c["detail"]))
    w("CHECKS ok %d / %d" % (sum(1 for c in p["checks"] if c["ok"]), len(p["checks"])))
    w("FLAGS needing a sourced explanation:")
    for fl in p["flags"]:
        w("  %s: %s" % (fl["id"], fl["text"]))
    if p["one_offs"]:
        w("ONE-OFFS (owner): " + "; ".join("%s %+.2f %s" % (o["period"], o["amount_after_tax"], o.get("label", "")[:60]) for o in p["one_offs"]))
    _cands(w, "TARGET/GUIDANCE candidates:", p["target_candidates"], 20)
    if (p.get("papers") or {}).get("lake"):
        w("\nRESEARCH (Tier 3 — context and leads only; target prices and ratings are never used):")
        for f in p["papers"]["lake"]:
            w("  %s" % f)
    return "\n".join(out)
