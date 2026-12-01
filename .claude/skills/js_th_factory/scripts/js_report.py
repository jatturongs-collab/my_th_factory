r"""js_report.py - one entry point for both report modes of js_th_hospital.

    (shared data paths: js_config.json thstock_dir / sector_dir - no AI_ROOT; owner 1 Dec 2569)
    python -X utf8 js_report.py --mode quarterly --ticker RJH --quarter 2569Q3 data|check|render|publish
    python -X utf8 js_report.py --mode annual    --ticker RJH data|check|render [--version N] [--force]
    python -X utf8 js_report.py --mode annual    --ticker RJH status          # is an annual report due? (no side effects)
    python -X utf8 js_report.py --mode quarterly --ticker TMW --quarter 2569Q2 plan [--profile auto|lite|medium|full]

Run class (run_profile.py): lite | medium | full decides which AI steps run (S3 NotebookLM, S6 writers, S8 gates).
`plan` prints the recommended class with reasons and the step plan, and saves work\<T>\report\<T>_profile_<Q>.json
(annual: <T>_profile_annual.json). Quarterly `data` prints the plan at the end. --profile auto (default) = take the
recommendation; a lower class is the owner's call (warning, never blocked). Triggers: js_config.json "profiles".

Mode 1 annual  = the 15-section deep-dive (deepdive.py, unchanged). Run on initial coverage, or once a year after
                 the One Report, AGM and annual filings. The cycle opens on fiscal.annual_open(): day 1 of the 5th month
                 after the stock's fiscal year end (December -> 1 May, TMW March -> 1 Aug). Cycle label C = the FY
                 it covers + 1 (FY-<C-1>); for December and March year ends C = the Buddhist year in which it opens.
                   - no DeepDive report yet for the ticker          -> allowed (initial coverage)
                   - reports already exist for the open cycle      -> allowed (new version of this year's report)
                   - open cycle has no report yet                   -> allowed only when the lake holds the One Report
                                                                       and FY statements + notes of year C-1
                 Otherwise STOP (exit 3). --force overrides; the reason is printed.
Mode 2 quarterly = quarterly.py (data / check / render) + publish of the rendered versions to reports\<T>\.
"""
import argparse, json, re, shutil, subprocess, sys
from datetime import date, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
JS = json.loads((HERE.parent / "js_config.json").read_text(encoding="utf-8"))
CFG = json.loads(Path(r"D:\.AI\mydata_bot\config\config.json").read_text(encoding="utf-8"))
WORK, REPORTS, LAKE = Path(JS["work_root"]), Path(JS["reports_root"]), Path(CFG["data_lake_dir"])
import fiscal  # noqa: E402  (annual cycle from the stock's fiscal year end)
import run_profile as RP  # noqa: E402  (quality class lite | medium | full)


# ------------------------------------------------------------------ annual gate (pure: testable)
def open_cycle(today, ticker="", table=None):
    """label of the annual cycle open on `today` = FY covered + 1 (December: 1 May CE y .. 30 Apr CE y+1 -> y+543)."""
    return fiscal.annual_fy(ticker, today, table) + 1


def cycle_open(cycle, ticker="", table=None):
    """day cycle C opened (fiscal.annual_open of FY-<C-1>)"""
    return fiscal.annual_open(ticker, cycle - 1, table)


def next_open(today, ticker="", table=None):
    return cycle_open(open_cycle(today, ticker, table) + 1, ticker, table)


def report_cycles(names, ticker):
    """{BE label: [versions]} from file names <T>_DeepDive_Report_<BE>-v<N>.md"""
    out = {}
    for n in names:
        m = re.fullmatch(r"%s_DeepDive_Report_(\d{4})-v(\d+)\.md" % re.escape(ticker), n)
        if m:
            out.setdefault(int(m.group(1)), []).append(int(m.group(2)))
    return out


def annual_inputs(filing_names, prior_be):
    """What the lake holds for year prior_be: One Report (main book, Thai or English), FY statements + notes, AGM."""
    has = lambda rx: any(re.fullmatch(rx, n) for n in filing_names)
    return {"one_report": has(r"\d{4}-\d{2}-\d{2}_One-Report_%d(_en)?(_v\d+)?\.(pdf|txt)" % prior_be),
            "fs_statements": has(r"\d{4}-\d{2}-\d{2}_FS_FY-%d_statements(_v\d+)?\.(xlsx|xls|txt|pdf)" % prior_be),
            "fs_notes": has(r"\d{4}-\d{2}-\d{2}_FS_FY-%d_notes(_v\d+)?\.(docx|doc|txt|pdf)" % prior_be),
            "agm": has(r"\d{4}-\d{2}-\d{2}_AGM_.*%d.*" % (prior_be + 1)) or has(r"\d{4}-\d{2}-\d{2}_AGM_.*%d.*" % prior_be)}


def annual_gate(ticker, today, report_names, filing_names, table=None):
    """-> (allowed, cycle, reason lines)."""
    cyc = open_cycle(today, ticker, table)
    have = report_cycles(report_names, ticker)
    why = []
    if not have:
        return True, cyc, ["ยังไม่เคยมีรายงาน DeepDive ของ %s — initial coverage" % ticker]
    if cyc in have:
        return True, cyc, ["รอบ %d เปิดอยู่และมีรายงานแล้ว (v%s) — ออกเวอร์ชันใหม่ของรอบนี้ได้; รอบถัดไป %d เปิด %s"
                           % (cyc, max(have[cyc]), cyc + 1, next_open(today, ticker, table).isoformat())]
    last = max(have)
    inp = annual_inputs(filing_names, cyc - 1)
    miss = [k for k in ("one_report", "fs_statements", "fs_notes") if not inp[k]]
    if last >= cyc:
        return False, cyc, ["มีรายงานรอบ %d ซึ่งใหม่กว่ารอบที่เปิดอยู่ (%d) — ตรวจชื่อไฟล์" % (last, cyc)]
    if miss:
        return False, cyc, ["รอบ %d เปิดแล้ว (ตั้งแต่ %s) แต่ lake ยังขาดเอกสารปี %d: %s" % (
                                cyc, cycle_open(cyc, ticker, table).isoformat(), cyc - 1, ", ".join(miss)),
                            "รอให้ bot ดึง One Report / งบปี %d ก่อน หรือใช้ --force (เจ้าของสั่ง)" % (cyc - 1)]
    why.append("รอบ %d เปิดแล้ว และ lake มี One Report + งบปี %d ครบ" % (cyc, cyc - 1))
    if not inp["agm"]:
        why.append("หมายเหตุ: ไม่พบเอกสาร AGM ใน lake (ไม่บังคับ) — DBD ไม่ได้อยู่ใน lake ตรวจเอง")
    return True, cyc, why


# ------------------------------------------------------------------ helpers
def names_in(d, pattern="*"):
    d = Path(d)
    return [p.name for p in d.glob(pattern)] if d.is_dir() else []


def run(cmd):
    print("$ " + " ".join(str(c) for c in cmd))
    return subprocess.call([str(c) for c in cmd])


def publish_quarterly(ticker, period):
    src, dst = WORK / ticker / "report", REPORTS / ticker
    dst.mkdir(parents=True, exist_ok=True)
    n = 0
    for p in sorted(src.glob("%s_Quarterly_Report_%s-v*.*" % (ticker, period))) +              sorted(src.glob("%s_tearsheet_%s-v*.html" % (ticker, period))):          # factory one-pager (tearsheet.py)
        if p.suffix not in (".md", ".html") or (dst / p.name).exists():
            continue
        shutil.copy2(p, dst / p.name)
        n += 1
        print("  published %s" % p.name)
    nar = src / ("%s_quarterly_narrative_%s.json" % (ticker, period))
    prev = sorted(dst.glob("%s_quarterly_narrative_%s_*.json" % (ticker, period)))
    if nar.is_file() and not (prev and prev[-1].read_bytes() == nar.read_bytes()):   # unchanged: no new copy
        d = dst / ("%s_quarterly_narrative_%s_%s.json" % (ticker, period, datetime.now().strftime("%Y%m%d-%H%M")))
        shutil.copy2(nar, d)
        n += 1
        print("  published %s" % d.name)
    print("published %d file(s) -> %s (never overwrites)" % (n, dst))
    return 0


def plan(mode, ticker, period, requested, sdir):
    """recommend + choose the run class, print it, save it beside the work report. -> 0"""
    rep_dir = Path(sdir) / "report"
    if mode == "quarterly":
        f = rep_dir / ("%s_quarterly_data_%s.json" % (ticker, period))
        pack = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else None
        out = rep_dir / ("%s_profile_%s.json" % (ticker, period))
    else:
        pack, out = None, rep_dir / ("%s_profile_annual.json" % ticker)
    c = RP.choose(requested, RP.recommend(mode, pack, RP.load_cfg(JS)))
    print(RP.plan_text(c))
    RP.save(out, c, {"ticker": ticker, "mode": mode, "quarter": period, "saved": datetime.now().isoformat(timespec="seconds")})
    print("  saved %s" % out)
    return 0


# ------------------------------------------------------------------ CLI
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", required=True, choices=("annual", "quarterly"))
    ap.add_argument("--ticker", required=True)
    ap.add_argument("--quarter", help="quarterly: 2569Q3 | Q3-2569 | 2026Q3")
    ap.add_argument("--stock-dir")
    ap.add_argument("--narrative")
    ap.add_argument("--version")
    ap.add_argument("--auto", action="store_true")
    ap.add_argument("--force", action="store_true", help="annual: run although the gate says not due (owner's call)")
    ap.add_argument("--allow-issues", action="store_true",
                    help="annual factory render: render although check has issues (listed in section 9) - owner's call")
    ap.add_argument("--profile", default="auto", choices=("auto",) + RP.ORDER,
                    help="run class: auto (recommended) | lite | medium | full - see run_profile.py")
    ap.add_argument("cmd", choices=("data", "check", "render", "publish", "status", "plan"))
    a = ap.parse_args(argv)
    T = a.ticker.upper()
    sdir = Path(a.stock_dir) if a.stock_dir else WORK / T

    if a.mode == "quarterly":
        if not a.quarter:
            ap.error("--mode quarterly needs --quarter")
        import quarter_sources as QS
        per = QS.parse_quarter(a.quarter)["period"]
        if a.cmd == "status":
            res = QS.detect(T, a.quarter)
            print(QS.banner_md(res))
            print("STATUS: %s" % res["status"])
            return 2 if res["status"] == "STOP" else 0
        if a.cmd == "publish":
            return publish_quarterly(T, per)
        if a.cmd == "plan":
            return plan("quarterly", T, per, a.profile, sdir)
        cmd = [sys.executable, "-X", "utf8", HERE / "quarterly.py", a.cmd, "--ticker", T, "--quarter", a.quarter, "--stock-dir", sdir]
        if a.cmd != "data" and a.narrative:
            cmd += ["--narrative", a.narrative]
        if a.cmd == "render":
            cmd += (["--auto"] if a.auto else []) + (["--version", a.version] if a.version else [])
        rc = run(cmd)
        if a.cmd == "data" and rc == 0:
            plan("quarterly", T, per, a.profile, sdir)
        return rc

    # annual
    if a.cmd == "publish":
        return run([sys.executable, "-X", "utf8", HERE / "lake_adapter.py", T, "--publish"])
    reports = names_in(REPORTS / T, "%s_DeepDive_Report_*" % T) + names_in(sdir / "report", "%s_DeepDive_Report_*" % T)
    ok, cyc, why = annual_gate(T, date.today(), reports, names_in(LAKE / "TH" / T / "filings"))
    print("ANNUAL GATE %s: cycle %d — %s" % (T, cyc, "OPEN" if ok else "NOT DUE"))
    for w in why:
        print("  " + w)
    if a.cmd == "status":
        return 0 if ok else 3
    if a.cmd == "plan":
        plan("annual", T, None, a.profile, sdir)
        return 0 if ok else 3
    if not ok and not a.force:
        print("STOP: Mode 1 not due. Use --mode quarterly, or --force if the owner asks for an annual run now.")
        return 3
    if not ok:
        print("  --force: owner override")
    cmd = [sys.executable, "-X", "utf8", HERE / "deepdive.py", a.cmd, "--stock-dir", sdir, "--ticker", T]
    if a.cmd != "data" and a.narrative:
        cmd += ["--narrative", a.narrative]
    if a.cmd == "render":
        cmd += (["--auto"] if a.auto else []) + (["--version", a.version] if a.version else [])
        cmd += ["--allow-issues"] if a.allow_issues else []
    return run(cmd)


if __name__ == "__main__":
    sys.exit(main())
