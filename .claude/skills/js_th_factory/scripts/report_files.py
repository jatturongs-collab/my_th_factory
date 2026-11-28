r"""report_files.py - "Appendix — ไฟล์ที่เกี่ยวข้อง" of the factory reports (owner 27 Nov 2569).

The owner cannot remember where each file of a stock lives, so both factory reports end with a table the SCRIPT builds:
name | status | full path | link. Paths point at reports\<T>\ (where publish puts things) and the lake; a file that is not
there yet is listed as "ยังไม่มี", never hidden. The AI never writes this list by hand.

    Mode 1 (render_deepdive_factory.write)  -> section 10
    Mode 2 (quarterly.py render, factory)   -> section 9

The md gets the table with full paths; the html gets the same table with file:/// links (tearsheet.swap at MARK % "files").
Hospital reports do not call this module.
"""
import html as H
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
JS = json.loads((HERE.parent / "js_config.json").read_text(encoding="utf-8"))
CFG = json.loads(Path(r"D:\.AI\mydata_bot\config\config.json").read_text(encoding="utf-8"))
REPORTS, WORK, LAKE = Path(JS["reports_root"]), Path(JS["work_root"]), Path(CFG["data_lake_dir"])
KEY = "files"                                  # tearsheet.MARK % KEY = the paragraph swapped for the html table

HAVE, MISSING, THIS = "มี", "ยังไม่มี", "ฉบับนี้ — อยู่ที่นี่หลัง publish"


def _qkey(name):
    """(BE year, quarter) from a ...Q2-2569... file name; (0, 0) when none"""
    m = re.search(r"Q([1-4])-(25\d\d)", name)
    return (int(m.group(2)), int(m.group(1))) if m else (0, 0)


def _vkey(name):
    m = re.search(r"-v(\d+)\.\w+$", name) or re.search(r"_v(\d+)\.\w+$", name)
    return int(m.group(1)) if m else 0


def newest(folder, pattern, key=None):
    """newest file matching pattern: by quarter in the name, then version, then name (timestamps sort as text)"""
    files = [p for p in Path(folder).glob(pattern) if p.is_file()] if Path(folder).is_dir() else []
    if not files:
        return None
    return max(files, key=key or (lambda p: (_qkey(p.name), _vkey(p.name), p.name)))


def _row(label, path, this=False, note="", folder=None, pattern=None):
    """path None -> 'ยังไม่มี' with the folder + pattern it was looked for in (the owner sees where it would be)"""
    if path is None:
        return {"label": label, "name": pattern or "", "path": str(Path(folder) / (pattern or "")) if folder else "",
                "status": MISSING, "link": None, "note": note}
    path = Path(path)
    ok = path.is_file()
    return {"label": label, "name": path.name, "path": str(path), "link": path.as_uri() if ok or this else None,
            "status": HAVE if ok else (THIS if this else MISSING), "note": note}


def _pick(label, folder, pattern, note=""):
    return _row(label, newest(folder, pattern), note=note, folder=folder, pattern=pattern)


def rows(ticker, mode, report_stem, tearsheet_name=None, quarter=None, cipa_path=None,
         reports=None, work=None, lake=None, criteria=None, sector=None):
    """-> list of rows for the appendix.
    mode: 'annual' | 'quarterly'; report_stem = '<T>_DeepDive_Report_2568-v3' (no extension);
    tearsheet_name = the tearsheet written beside this report (None = not built);
    quarter = 'Q2-2569' for Mode 2 (Mode 1: newest quarter-labelled file, = the quarter preflight ran for);
    cipa_path = the CIPA chart this report used (Mode 2) - Mode 1 lists the newest one in the lake, not embedded."""
    T = ticker.upper()
    R = Path(reports or REPORTS) / T
    W = Path(work or WORK) / T / "report"
    L = Path(lake or LAKE) / "TH" / T
    q = quarter
    out = [_row("รายงานฉบับนี้ (.md)", R / (report_stem + ".md"), this=True),
           _row("รายงานฉบับนี้ (.html)", R / (report_stem + ".html"), this=True)]
    if tearsheet_name:
        out.append(_row("tearsheet คู่กัน (หน้าเดียว)", R / tearsheet_name, this=True))
    else:
        out.append(_row("tearsheet คู่กัน (หน้าเดียว)", None, folder=R, pattern="%s_tearsheet_*.html" % T,
                        note="render สร้าง tearsheet ไม่ได้ — ดู [FLAG: TEARSHEET] ในรายงาน"))
    if mode == "quarterly":
        out.append(_pick("รายงาน Mode 1 (ประจำปี) ฉบับล่าสุด", R, "%s_DeepDive_Report_*.html" % T))
    else:
        out.append(_pick("รายงาน Mode 2 (ไตรมาส) ฉบับล่าสุด", R, "%s_Quarterly_Report_*.html" % T))
    out.append(_row("FACTS (ตัวเลขกลาง S5)", R / ("%s-FACTS.md" % T)))
    cipa = T in __import__("leading_cipa").SEGMENT     # CIPA rows only for stocks it leads (UTP: none, 28 Nov 2569)
    for label, pat in (("ใบรายการแหล่งข้อมูล (ledger)", "sources_used_%s.md"), ("ผล preflight", "preflight_%s.md"),
                       ("ตัวชี้นำ CIPA (Tier 3)", T + "_leading_%s.md"))[:3 if cipa else 2]:
        if q:
            out.append(_row(label + " " + q, R / (pat % q)))
        else:
            out.append(_pick(label + " (ไตรมาสล่าสุด)", R, pat % "Q?-25??"))
    xl = newest(R, "%s_finance_model_v*.xlsx" % T)
    if xl:
        out.append(_row("finance model (.xlsx) ล่าสุด", xl))
    else:
        wx = newest(W, "%s_finance_model_v*.xlsx" % T)
        out.append(_row("finance model (.xlsx) ล่าสุด", wx, folder=R, pattern="%s_finance_model_v*.xlsx" % T,
                        note="ยังไม่ได้ publish ไป reports — ไฟล์อยู่ใน work" if wx else ""))
    if mode == "quarterly":
        out.append(_pick("narrative json (publish ล่าสุด)", R, "%s_quarterly_narrative_%s_*.json" % (T, q)))
    else:
        out.append(_pick("narrative json (publish ล่าสุด)", R, "%s_deepdive_narrative_*.json" % T))
    out.append(_row("thesis.md (lake, เจ้าของอนุมัติ)", L / "references" / "thesis.md"))
    out.append(_row("kill criteria json (เกณฑ์ที่ thesis_kpi.py อ่าน)", Path(criteria) if criteria else R / ("%s_kill_criteria.json" % T)))
    if not cipa:
        pass
    elif cipa_path and mode != "quarterly":
        out.append(_row("กราฟ CIPA ล่าสุดใน lake (Tier 3)", cipa_path, note="Mode 1 ไม่ได้ฝังกราฟนี้"))
    elif cipa_path:
        out.append(_row("กราฟ CIPA ที่ใช้ (Tier 3)", cipa_path))
    elif mode == "quarterly":
        out.append(_row("กราฟ CIPA ที่ใช้ (Tier 3)", None, note="ไม่มีไฟล์ *_CIPA_dsc-chart.pdf"))
    if sector:                                         # sector_paper.for_report() result (UTP: MOC + OIE, owner 29 Nov 2569)
        out.append(_row("ข้อมูลอุตสาหกรรม MOC + OIE (Tier 3, sector_paper.py)", Path(sector["file"]) if sector.get("file") else None,
                        note="" if sector.get("file") else "sector_paper.py ไม่ได้เขียนไฟล์ (ไม่มีข้อมูลใน lake)"))
        for name in (sector.get("files") or {}).values():
            out.append(_row("ข้อมูลที่ sector_paper.py อ่าน (Tier 3)", Path(sector["folder"]) / name))
    return out


def lake_cipa_newest():
    """Mode 1 does not embed the CIPA chart: list the newest one in the lake (same folder as leading_cipa.py)"""
    folder = __import__("leading_cipa").CIPA_CSV.parent
    return newest(folder, "????-??-??_CIPA_dsc-chart.pdf", key=lambda p: p.name)


def md_table(rs):
    L = ["| รายการ | ชื่อไฟล์ | สถานะ | full path |", "|---|---|---|---|"]
    for r in rs:
        st = r["status"] + (" — " + r["note"] if r["note"] else "")
        L.append("| %s | %s | %s | %s |" % (r["label"], ("`%s`" % r["name"]) if r["name"] else "—", st,
                                          ("`%s`" % r["path"]) if r["path"] else "—"))
    return "\n".join(L)


def html_table(rs):
    e = lambda s: H.escape(s or "", quote=True)
    out = ['<table class="files"><tr><th>รายการ</th><th>ชื่อไฟล์</th><th>สถานะ</th><th>full path</th><th>เปิด</th></tr>']
    for r in rs:
        st = e(r["status"]) + (" — " + e(r["note"]) if r["note"] else "")
        link = '<a href="%s">เปิด</a>' % e(r["link"]) if r["link"] else "—"
        out.append("<tr><td>%s</td><td><code>%s</code></td><td>%s</td><td><code>%s</code></td><td>%s</td></tr>"
                   % (e(r["label"]), e(r["name"]) or "—", st, e(r["path"]) or "—", link))
    out.append("</table>")
    return "".join(out)


def section(num):
    """md lines of the appendix heading + the marker (filled by fill())"""
    return ["## %d. Appendix — ไฟล์ที่เกี่ยวข้อง" % num, "",
            "<sub>สคริปต์ `report_files.py` สร้างรายการนี้ตอน render (ไม่ได้เขียนมือ) · ตำแหน่ง = ที่ publish ไปแล้วใน "
            "reports และ lake · \"ยังไม่มี\" = ยังไม่มีไฟล์ในตำแหน่งนั้น</sub>", "", __import__("tearsheet").MARK % KEY, ""]


def fill(md, html, rs):
    """md: the table with full paths; html: the same table with file:/// links"""
    import tearsheet as TS
    return TS.swap(md, html, {KEY: html_table(rs)}, {KEY: md_table(rs)})
