"""quarterly report (factory): tearsheet panels and the CIPA chart page embedded in the html (owner 27 Nov 2569)"""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import quarterly_factory as QF  # noqa: E402
import tearsheet as TS  # noqa: E402


def _touch(d, name):
    (d / name).write_bytes(b"%PDF-1.4")


def test_cipa_chart_picks_newest_and_flags_stale(tmp_path):
    _touch(tmp_path, "2026-08-31_CIPA_dsc-chart.pdf")
    _touch(tmp_path, "2026-09-30_CIPA_dsc-chart.pdf")
    _touch(tmp_path, "2026-10-31_CIPA_dsc.pdf")                 # table file, not the chart
    c = QF.cipa_chart(tmp_path, today=date(2026, 11, 27))
    assert c["file"] == "2026-09-30_CIPA_dsc-chart.pdf" and c["month"] == "2026-09" and c["stale"] is None
    c = QF.cipa_chart(tmp_path, today=date(2027, 1, 5))
    assert c["stale"] and "cipa.py --apply" in c["stale"]


def test_cipa_chart_none_without_file(tmp_path):
    assert QF.cipa_chart(tmp_path) is None
    assert QF.cipa_chart(tmp_path / "missing") is None


def test_finish_swaps_every_marker():
    md = "\n".join(["## 3", QF.TS_MARK % "summary", "## 4", QF.TS_MARK % "seg", "## 5", QF.TS_MARK % "inv", "## 7"])
    html = "<html><head></head><body>%s</body></html>" % "".join("<p>%s</p>" % (QF.TS_MARK % k) for k in ("summary", "seg", "inv"))
    parts = {"summary": "<b>SUM</b>", "seg_rev": "<i>REV</i>", "seg_gp": "<i>GP</i>", "inv": "<u>INV</u>"}
    md2, html2 = QF.finish(md, html, {"cipa_chart": None}, parts=parts, css=".ts .x{}")
    assert "⟦" not in md2 and "⟦" not in html2
    assert "tearsheet" in md2
    for s in ("SUM", "REV", "GP", "INV", ".ts .x{}"):
        assert s in html2
    assert html2.index("SUM") < html2.index("REV") < html2.index("INV")


def test_finish_without_cipa_file_leaves_no_marker():
    md = "## 7\n" + QF.TS_MARK % "cipa"
    md2, html2 = QF.finish(md, "<p>%s</p>" % (QF.TS_MARK % "cipa"), {"cipa_chart": None}, parts={}, css=None)
    assert "⟦" not in md2 + html2


def test_embed_css_is_scoped():
    css = TS.embed_css(".ts")
    rules = [r for r in css.split("\n") if r.strip()]
    assert all(r.startswith(".ts") for r in rules)
    assert "@page" not in css and ".page{" not in css and "body{" not in css


def test_cipa_fetch_reads_bot_output(tmp_path):
    bot = tmp_path / "cipa.py"
    bot.write_text('print("fetched https://x/dw-202610_e.pdf -> dw-202610_e.pdf")\nprint("done: 3")\n', encoding="utf-8")
    r = QF.cipa_fetch(bot)
    assert r["status"] == "ok" and r["new"] == ["dw-202610_e.pdf"]


def test_cipa_fetch_error_is_reported_not_raised(tmp_path):
    bot = tmp_path / "cipa.py"
    bot.write_text('import sys\nprint("PermissionError: cipa_monthly.csv")\nsys.exit(1)\n', encoding="utf-8")
    r = QF.cipa_fetch(bot)
    assert r["status"] == "error" and "PermissionError" in r["text"] and r["new"] == []
    assert QF.cipa_fetch(tmp_path / "missing.py")["status"] == "error"
