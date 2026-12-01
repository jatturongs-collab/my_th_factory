"""Build JSON export, Markdown report, and Dark-Mode Institutional HTML Dashboard for HTECH."""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from schema import REPORTS_DIR, get_connection, utc_now_iso


def _rows_to_dicts(rows: list[Any]) -> list[dict[str, Any]]:
    return [dict(r) for r in rows]


def _compute_scorecard(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Compute the 5 Executive Traffic-Light Scorecard cards from verified DB data only."""
    cards: list[dict[str, Any]] = []

    # 1. Thai HDD & HS 8207 Export Momentum
    customs = data["customs_hs_monthly"]
    has_world = any(r["partner_code"] == "0" and r["value_usd"] is not None for r in customs)
    hdd_by_p: dict[str, dict[str, Any]] = {}
    t8207_by_p: dict[str, float] = defaultdict(float)
    for r in customs:
        if r["flow"] != "EXPORT" or r["value_usd"] is None:
            continue
        if has_world and r["partner_code"] != "0":
            continue
        p = r["period"]
        if r["hs_code"] == "847170":
            if p not in hdd_by_p:
                hdd_by_p[p] = {"period": p, "value_usd": 0.0, "source_status": r["source_status"], "source_url": r["source_url"], "updated_at": r["updated_at"]}
            hdd_by_p[p]["value_usd"] += float(r["value_usd"])
        elif r["hs_code"] in ("820770", "820780", "820750", "820790"):
            t8207_by_p[p] += float(r["value_usd"])

    hdd_series_list = [hdd_by_p[k] for k in sorted(hdd_by_p.keys())]
    scope_lbl = "World" if has_world else "5-Partner Sum"

    if hdd_series_list:
        latest = hdd_series_list[-1]
        p = latest["period"]
        yoy_p = f"{int(p[:4]) - 1}{p[4:]}"
        prev_row = hdd_by_p.get(yoy_p)
        hdd_yoy = round((latest["value_usd"] / prev_row["value_usd"] - 1) * 100, 1) if (prev_row and prev_row["value_usd"]) else None
        t8207_val = t8207_by_p.get(p)
        t8207_prev = t8207_by_p.get(yoy_p)
        t8207_yoy = round((t8207_val / t8207_prev - 1) * 100, 1) if (t8207_val and t8207_prev) else None

        if hdd_yoy is not None and hdd_yoy > 5:
            status = "BULLISH / EXPANSION"
        elif hdd_yoy is not None and hdd_yoy < -5:
            status = "BEARISH / CONTRACTION"
        else:
            status = "NEUTRAL / RECOVERY"

        sec_txt = f"HS 8207 ({scope_lbl}): ${t8207_val / 1e6:,.2f}M" if t8207_val else "HS 8207 N/A"
        if hdd_yoy is not None:
            sec_txt = f"HDD YoY: {hdd_yoy:+.1f}% | " + sec_txt
        if t8207_yoy is not None:
            sec_txt += f" ({t8207_yoy:+.1f}% YoY)"

        cards.append({
            "id": "card_customs",
            "title": "1. Thai HDD & HS 8207 Exports",
            "status": status,
            "primary_value": f"${latest['value_usd'] / 1e6:,.1f}M",
            "primary_label": f"HDD HS 847170 {scope_lbl} ({p})",
            "secondary": sec_txt,
            "source_status": latest["source_status"],
            "source_url": latest["source_url"],
            "updated_at": latest["updated_at"],
        })
    else:
        cards.append({
            "id": "card_customs",
            "title": "1. Thai HDD & HS 8207 Exports",
            "status": "NO DATA / FAILED",
            "primary_value": "NULL",
            "primary_label": "Awaiting Live Fetch / Official CSV Upload",
            "secondary": "TRADEREPORT / UN Comtrade unavailable",
            "source_status": "FAILED",
            "source_url": "https://comtradeapi.un.org/public/v1/preview/C/M/HS",
            "updated_at": data["generated_at"],
        })

    # 2. WDC / STX Nearline Cycle
    hdd_cycle = data["hdd_storage_cycle"]
    wdc_rev = sorted([r for r in hdd_cycle if r["company_ticker"] == "WDC" and r["metric_name"] == "revenue_usd_m" and r["value"] is not None], key=lambda x: x["period"])
    stx_rev = sorted([r for r in hdd_cycle if r["company_ticker"] == "STX" and r["metric_name"] == "revenue_usd_m" and r["value"] is not None], key=lambda x: x["period"])
    wdc_gm = sorted([r for r in hdd_cycle if r["company_ticker"] == "WDC" and r["metric_name"] == "gross_margin_pct" and r["value"] is not None], key=lambda x: x["period"])
    stx_gm = sorted([r for r in hdd_cycle if r["company_ticker"] == "STX" and r["metric_name"] == "gross_margin_pct" and r["value"] is not None], key=lambda x: x["period"])

    if wdc_rev or stx_rev:
        ref = wdc_rev[-1] if wdc_rev else stx_rev[-1]
        yoy_vals = [r["yoy_pct"] for r in (wdc_rev[-1:] + stx_rev[-1:]) if r.get("yoy_pct") is not None]
        avg_yoy = sum(yoy_vals) / len(yoy_vals) if yoy_vals else None
        status = "BULLISH / EXPANSION" if (avg_yoy is not None and avg_yoy > 10) else "BEARISH / CONTRACTION" if (avg_yoy is not None and avg_yoy < -5) else "NEUTRAL / RECOVERY"
        gm_str = []
        if wdc_gm:
            gm_str.append(f"WDC GM {wdc_gm[-1]['value']:.1f}%")
        if stx_gm:
            gm_str.append(f"STX GM {stx_gm[-1]['value']:.1f}%")
        cards.append({
            "id": "card_hdd",
            "title": "2. WDC / STX Nearline Cycle",
            "status": status,
            "primary_value": f"{avg_yoy:+.1f}% YoY" if avg_yoy is not None else f"${ref['value']:,.0f}M",
            "primary_label": f"Avg HDD Rev YoY ({ref['period']})",
            "secondary": " | ".join(gm_str) if gm_str else "Gross Margin N/A",
            "source_status": ref["source_status"],
            "source_url": ref["source_url"],
            "updated_at": ref["updated_at"],
        })
    else:
        cards.append({
            "id": "card_hdd",
            "title": "2. WDC / STX Nearline Cycle",
            "status": "NO DATA / FAILED",
            "primary_value": "NULL",
            "primary_label": "Awaiting Live Fetch / Official CSV Upload",
            "secondary": "SEC EDGAR WDC/STX unavailable",
            "source_status": "FAILED",
            "source_url": "https://data.sec.gov/api/xbrl/companyfacts/",
            "updated_at": data["generated_at"],
        })

    # 3. US Cutting Tool / Mastertech Demand
    us_ind = data["us_demand_indicators"]
    aero = sorted([r for r in us_ind if r["indicator_id"] == "IPG3364S" and r["value"] is not None], key=lambda x: x["period"])
    ipman = sorted([r for r in us_ind if r["indicator_id"] == "IPMAN" and r["value"] is not None], key=lambda x: x["period"])
    ctmr = sorted([r for r in us_ind if r["indicator_id"] == "USCTI_CTMR" and r["value"] is not None], key=lambda x: x["period"])

    if ctmr or aero or ipman:
        ref = ctmr[-1] if ctmr else (aero[-1] if aero else ipman[-1])
        yoy = ref.get("yoy_pct")
        status = "BULLISH / EXPANSION" if (yoy is not None and yoy > 3) else "BEARISH / CONTRACTION" if (yoy is not None and yoy < -3) else "NEUTRAL / RECOVERY"
        sec_parts = []
        if aero and aero[-1].get("yoy_pct") is not None:
            sec_parts.append(f"Aero IP {aero[-1]['yoy_pct']:+.1f}% YoY")
        if ipman and ipman[-1].get("yoy_pct") is not None:
            sec_parts.append(f"US Mfg {ipman[-1]['yoy_pct']:+.1f}% YoY")
        if not ctmr:
            sec_parts.append("CTMR: Awaiting CSV")
        cards.append({
            "id": "card_us",
            "title": "3. US Cutting Tool / Mastertech",
            "status": status,
            "primary_value": f"{yoy:+.1f}% YoY" if yoy is not None else f"{ref['value']:.1f}",
            "primary_label": f"{ref['indicator_id']} ({ref['period']})",
            "secondary": " | ".join(sec_parts),
            "source_status": ref["source_status"],
            "source_url": ref["source_url"],
            "updated_at": ref["updated_at"],
        })
    else:
        cards.append({
            "id": "card_us",
            "title": "3. US Cutting Tool / Mastertech",
            "status": "NO DATA / FAILED",
            "primary_value": "NULL",
            "primary_label": "Awaiting Live Fetch / Official CSV Upload",
            "secondary": "FRED / USCTI unavailable",
            "source_status": "FAILED",
            "source_url": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=IPG3364S",
            "updated_at": data["generated_at"],
        })

    # 4. USD/THB FX Regime
    fx_spot = sorted([r for r in data["thai_auto_fx"] if r["category"] == "FX" and r["metric_name"] == "usd_thb_spot" and r["value"] is not None], key=lambda x: x["period"])
    fx_avg = sorted([r for r in data["thai_auto_fx"] if r["category"] == "FX" and r["metric_name"] == "usd_thb_avg" and r["value"] is not None], key=lambda x: x["period"])
    if fx_spot or fx_avg:
        ref = fx_spot[-1] if fx_spot else fx_avg[-1]
        val = ref["value"]
        if val >= 34.5:
            status = "BULLISH / EXPANSION"
            regime = "Weak THB = Tailwind (Net USD Exporter + Mastertech)"
        elif val < 32.5:
            status = "BEARISH / CONTRACTION"
            regime = "Strong THB = Headwind"
        else:
            status = "NEUTRAL / RECOVERY"
            regime = "Neutral FX Band (32.5–34.5)"
        cards.append({
            "id": "card_fx",
            "title": "4. USD/THB FX Regime",
            "status": status,
            "primary_value": f"{val:.2f} THB",
            "primary_label": f"Spot ({ref['period']})",
            "secondary": regime,
            "source_status": ref["source_status"],
            "source_url": ref["source_url"],
            "updated_at": ref["updated_at"],
        })
    else:
        cards.append({
            "id": "card_fx",
            "title": "4. USD/THB FX Regime",
            "status": "NO DATA / FAILED",
            "primary_value": "NULL",
            "primary_label": "Awaiting Live Fetch / Official CSV Upload",
            "secondary": "Frankfurter FX API unavailable",
            "source_status": "FAILED",
            "source_url": "https://api.frankfurter.app/",
            "updated_at": data["generated_at"],
        })

    # 5. HTECH Raw Material + WIP Inventory Signal
    q_rows = sorted([r for r in data["htech_financials_quarterly"] if r["span_months"] == 3], key=lambda x: x["period_end"])
    if len(q_rows) >= 2:
        curr, prev = q_rows[-1], q_rows[-2]
        rm_wip_curr = (curr["inv_raw_materials_thb"] or 0) + (curr["inv_wip_thb"] or 0) if (curr["inv_raw_materials_thb"] is not None and curr["inv_wip_thb"] is not None) else None
        rm_wip_prev = (prev["inv_raw_materials_thb"] or 0) + (prev["inv_wip_thb"] or 0) if (prev["inv_raw_materials_thb"] is not None and prev["inv_wip_thb"] is not None) else None
        fg_curr, fg_prev = curr["inv_finished_goods_thb"], prev["inv_finished_goods_thb"]

        rm_wip_qoq = round((rm_wip_curr / rm_wip_prev - 1) * 100, 1) if (rm_wip_curr and rm_wip_prev) else None
        fg_qoq = round((fg_curr / fg_prev - 1) * 100, 1) if (fg_curr and fg_prev) else None
        rev_qoq = round((curr["consolidated_rev_thb"] / prev["consolidated_rev_thb"] - 1) * 100, 1) if (curr["consolidated_rev_thb"] and prev["consolidated_rev_thb"]) else None

        if rm_wip_qoq is not None and rm_wip_qoq > 10.0 and (fg_qoq is None or fg_qoq <= 5.0):
            status = "BULLISH / EXPANSION"
            sig = "BULLISH ORDER ACCUMULATION"
        elif fg_qoq is not None and fg_qoq > 10.0 and rev_qoq is not None and rev_qoq < 0:
            status = "BEARISH / CONTRACTION"
            sig = "DELIVERY PUSH-OUT WARNING"
        elif curr["mfg_gpm_pct"] is not None and curr["mfg_gpm_pct"] >= 38.0:
            status = "BULLISH / EXPANSION"
            sig = f"Mfg GPM {curr['mfg_gpm_pct']:.1f}% (>38% Bull) | RM+WIP {rm_wip_qoq:+.1f}% QoQ" if rm_wip_qoq is not None else f"Mfg GPM {curr['mfg_gpm_pct']:.1f}%"
        else:
            status = "NEUTRAL / RECOVERY"
            sig = f"RM+WIP {rm_wip_qoq:+.1f}% QoQ | FG {fg_qoq:+.1f}% QoQ" if (rm_wip_qoq is not None and fg_qoq is not None) else "Parsed from SET Filings"

        cards.append({
            "id": "card_htech_inv",
            "title": "5. HTECH RM+WIP & GPM Signal",
            "status": status,
            "primary_value": f"{rm_wip_curr / 1e6:,.1f}M" if rm_wip_curr else "NULL",
            "primary_label": f"RM+WIP ({curr['period']})",
            "secondary": sig,
            "source_status": curr["source_status"],
            "source_url": curr["source_url"],
            "updated_at": curr["updated_at"],
        })
    else:
        cards.append({
            "id": "card_htech_inv",
            "title": "5. HTECH RM+WIP & GPM Signal",
            "status": "NO DATA / FAILED",
            "primary_value": "NULL",
            "primary_label": "Awaiting SET Filings / CSV Upload",
            "secondary": "Insufficient quarterly filings",
            "source_status": "FAILED",
            "source_url": "file:///mnt/d/data_lake/TH/HTECH/filings/",
            "updated_at": data["generated_at"],
        })

    return cards


def build_all() -> tuple[Path, Path, Path]:
    """Export JSON, Markdown report, and Standalone Interactive HTML Dashboard."""
    conn = get_connection()
    ts = utc_now_iso()
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    data: dict[str, Any] = {
        "ticker": "HTECH",
        "company_name": "Halcyon Technology PCL (SET: HTECH)",
        "generated_at": ts,
        "customs_hs_monthly": _rows_to_dicts(conn.execute("SELECT * FROM customs_hs_monthly ORDER BY period, hs_code, partner_code").fetchall()),
        "hdd_storage_cycle": _rows_to_dicts(conn.execute("SELECT * FROM hdd_storage_cycle ORDER BY period, company_ticker, metric_name").fetchall()),
        "us_demand_indicators": _rows_to_dicts(conn.execute("SELECT * FROM us_demand_indicators ORDER BY period, indicator_id").fetchall()),
        "thai_auto_fx": _rows_to_dicts(conn.execute("SELECT * FROM thai_auto_fx ORDER BY period, category, metric_name").fetchall()),
        "htech_financials_quarterly": _rows_to_dicts(conn.execute("SELECT * FROM htech_financials_quarterly ORDER BY period_end").fetchall()),
        "provenance_log": _rows_to_dicts(conn.execute("SELECT * FROM provenance_log ORDER BY module, indicator_key").fetchall()),
    }
    conn.close()

    has_external = any(
        len(data[k]) > 0
        for k in ("customs_hs_monthly", "hdd_storage_cycle", "us_demand_indicators", "thai_auto_fx")
    )
    banner = (
        "EXTERNAL INDUSTRY DATA — Check against company's own MD&A and audited filings; not company-reported data."
        if has_external
        else "[NO VERIFIED DATA LOADED — DO NOT CITE]"
    )
    data["classification_banner"] = banner
    data["scorecard"] = _compute_scorecard(data)

    json_path = REPORTS_DIR / "htech_leading_data.json"
    json_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    md_path = REPORTS_DIR / "htech_leading_report.md"
    md_lines = [
        f"> **{banner}**",
        "",
        f"# HTECH Leading-Indicator & Supply-Chain Report",
        f"Generated: `{ts}`",
        "",
        "## Executive Traffic-Light Scorecard",
        "| Module | Status | Latest Metric | Context | Source Status |",
        "|---|---|---|---|---|",
    ]
    for c in data["scorecard"]:
        md_lines.append(f"| {c['title']} | **{c['status']}** | `{c['primary_value']}` ({c['primary_label']}) | {c['secondary']} | `{c['source_status']}` |")
    md_lines += [
        "",
        "## Data Provenance & Fetch Log",
        "| Module | Key | Status | Records | Source URL | Updated At | Notes |",
        "|---|---|---|---:|---|---|---|",
    ]
    for p in data["provenance_log"]:
        err = (p["error_message"] or "").replace("|", "/")
        md_lines.append(f"| {p['module']} | `{p['indicator_key']}` | `{p['source_status']}` | {p['records_loaded']} | `{p['source_url']}` | `{p['updated_at']}` | {err} |")
    md_path.write_text("\n".join(md_lines), encoding="utf-8")

    html_path = REPORTS_DIR / "htech_leading_dashboard.html"
    html_path.write_text(_render_html(data), encoding="utf-8")
    return json_path, md_path, html_path


def _render_html(data: dict[str, Any]) -> str:
    """Render standalone dark-mode institutional HTML dashboard with embedded verified JSON."""
    payload_json = json.dumps(data, ensure_ascii=False)
    template = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>HTECH Leading-Indicator & Supply-Chain Dashboard</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.3/dist/chart.umd.min.js"></script>
<style>
  :root {
    --bg: #0b0f17;
    --panel: #121826;
    --panel-2: #182032;
    --border: #253047;
    --text: #e6edf7;
    --muted: #8b9bb4;
    --accent: #38bdf8;
    --bull: #10b981;
    --bull-bg: rgba(16,185,129,0.14);
    --neutral: #f59e0b;
    --neutral-bg: rgba(245,158,11,0.14);
    --bear: #ef4444;
    --bear-bg: rgba(239,68,68,0.14);
    --fail: #94a3b8;
    --fail-bg: rgba(148,163,184,0.14);
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; font-family: 'Inter', 'Segoe UI', system-ui, -apple-system, sans-serif;
    background: var(--bg); color: var(--text); line-height: 1.45;
  }
  .banner {
    background: #1e293b; border-bottom: 2px solid var(--neutral);
    color: #fde68a; padding: 10px 24px; font-size: 13px; font-weight: 700;
    letter-spacing: 0.03em; text-align: center;
  }
  .banner.empty { border-color: var(--bear); color: #fecaca; background: #2b1419; }
  .container { max-width: 1480px; margin: 0 auto; padding: 20px 24px 60px; }
  header {
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center;
    gap: 16px; margin-bottom: 20px; border-bottom: 1px solid var(--border); padding-bottom: 16px;
  }
  h1 { margin: 0; font-size: 22px; font-weight: 700; letter-spacing: -0.01em; }
  .sub { color: var(--muted); font-size: 13px; margin-top: 4px; }
  .scorecard {
    display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
    gap: 14px; margin-bottom: 24px;
  }
  .card {
    background: var(--panel); border: 1px solid var(--border); border-radius: 10px;
    padding: 16px; display: flex; flex-direction: column; gap: 8px;
  }
  .card-title { font-size: 12px; text-transform: uppercase; color: var(--muted); font-weight: 600; letter-spacing: 0.04em; }
  .card-val { font-size: 24px; font-weight: 700; }
  .card-sub { font-size: 12px; color: var(--muted); }
  .badge {
    display: inline-block; padding: 3px 8px; border-radius: 999px;
    font-size: 11px; font-weight: 700; letter-spacing: 0.03em; width: fit-content;
  }
  .badge.bull { color: var(--bull); background: var(--bull-bg); border: 1px solid rgba(16,185,129,0.35); }
  .badge.neutral { color: var(--neutral); background: var(--neutral-bg); border: 1px solid rgba(245,158,11,0.35); }
  .badge.bear { color: var(--bear); background: var(--bear-bg); border: 1px solid rgba(239,68,68,0.35); }
  .badge.fail { color: var(--fail); background: var(--fail-bg); border: 1px solid rgba(148,163,184,0.35); }
  .tabs { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 18px; }
  .tab-btn {
    background: var(--panel); color: var(--muted); border: 1px solid var(--border);
    padding: 8px 14px; border-radius: 8px; cursor: pointer; font-size: 13px; font-weight: 600;
  }
  .tab-btn.active { background: var(--accent); color: #06101d; border-color: var(--accent); }
  .section { display: none; }
  .section.active { display: block; }
  .grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(480px, 1fr)); gap: 16px; margin-bottom: 18px; }
  .panel {
    background: var(--panel); border: 1px solid var(--border); border-radius: 10px;
    padding: 16px; margin-bottom: 16px;
  }
  .panel h3 { margin: 0 0 12px; font-size: 15px; font-weight: 600; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; }
  .chart-wrap { position: relative; height: 320px; width: 100%; }
  select, button.ctrl {
    background: var(--panel-2); color: var(--text); border: 1px solid var(--border);
    padding: 6px 10px; border-radius: 6px; font-size: 12px; cursor: pointer;
  }
  table { width: 100%; border-collapse: collapse; font-size: 12px; }
  th, td { padding: 8px 10px; border-bottom: 1px solid var(--border); text-align: left; }
  th { color: var(--muted); font-weight: 600; background: var(--panel-2); position: sticky; top: 0; }
  td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; }
  .table-scroll { max-height: 360px; overflow: auto; border: 1px solid var(--border); border-radius: 8px; }
  .dropzone {
    border: 2px dashed var(--border); border-radius: 10px; padding: 18px; text-align: center;
    background: var(--panel-2); color: var(--muted); cursor: pointer; margin-bottom: 16px;
  }
  .dropzone.dragover { border-color: var(--accent); color: var(--text); }
  .prov-url { max-width: 260px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; display: inline-block; vertical-align: bottom; color: var(--accent); }
  details { background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 12px 16px; margin-top: 20px; }
  summary { cursor: pointer; font-weight: 700; font-size: 14px; }
  .awaiting { padding: 24px; text-align: center; color: var(--muted); background: var(--panel-2); border-radius: 8px; border: 1px dashed var(--border); }
</style>
</head>
<body>
<div id="top-banner" class="banner"></div>
<div class="container">
  <header>
    <div>
      <h1>HTECH (Halcyon Technology PCL) — Leading-Indicator &amp; Supply-Chain Monitor</h1>
      <div class="sub">Zero-Synthetic-Data Institutional Pipeline | Generated: <span id="gen-ts"></span></div>
    </div>
    <div>
      <button class="ctrl" onclick="exportCurrentJson()">Export Verified JSON</button>
      <button class="ctrl" onclick="clearLocalUploads()">Reset Browser Uploads</button>
    </div>
  </header>

  <div id="scorecard" class="scorecard"></div>

  <div class="dropzone" id="dropzone">
    <strong>Official CSV / JSON Importer (Drag &amp; Drop or Click)</strong><br />
    <span style="font-size:12px;">Upload MOC TRADEREPORT CSV, FTI Auto CSV, USCTI CTMR CSV, or HTECH Financials JSON/CSV. Imported rows are automatically tagged <code>OK_OFFICIAL_FILE</code> with filename provenance.</span>
    <input type="file" id="file-input" accept=".csv,.json" style="display:none" />
  </div>

  <div class="tabs">
    <button class="tab-btn active" onclick="showTab('m1', this)">Module 1: Thai Customs HS</button>
    <button class="tab-btn" onclick="showTab('m2', this)">Module 2: HDD &amp; AI Storage</button>
    <button class="tab-btn" onclick="showTab('m3', this)">Module 3: US Mastertech Demand</button>
    <button class="tab-btn" onclick="showTab('m4', this)">Module 4: Thai Auto &amp; FX</button>
    <button class="tab-btn" onclick="showTab('m5', this)">Module 5: HTECH Filings &amp; Inventory</button>
  </div>

  <!-- Module 1 -->
  <div id="m1" class="section active">
    <div class="panel">
      <h3>
        <span>Thailand HDD Exports (HS 847170) &amp; Cutting Tool Exports (HS 8207) vs HTECH Mfg Revenue</span>
        <span>
          Partner Filter:
          <select id="partner-filter" onchange="renderModule1()">
            <option value="ALL_TARGET" selected>Target 5 Partners (Sum)</option>
            <option value="0">World (Official CSV)</option>
            <option value="842">USA (Mastertech)</option>
            <option value="608">Philippines</option>
            <option value="704">Vietnam</option>
            <option value="702">Singapore</option>
            <option value="458">Malaysia</option>
          </select>
        </span>
      </h3>
      <div class="chart-wrap"><canvas id="chart-m1"></canvas></div>
    </div>
    <div class="panel">
      <h3>Module 1 Row-Level Customs HS Trade Flows (Monthly)</h3>
      <div class="table-scroll" id="table-m1"></div>
    </div>
  </div>

  <!-- Module 2 -->
  <div id="m2" class="section">
    <div class="grid-2">
      <div class="panel">
        <h3>WDC &amp; STX Quarterly Revenue (USD M) &amp; Gross Margin %</h3>
        <div class="chart-wrap"><canvas id="chart-m2-hdd"></canvas></div>
      </div>
      <div class="panel">
        <h3>Hyperscaler Quarterly CapEx (MSFT, META, GOOGL, AMZN - USD M)</h3>
        <div class="chart-wrap"><canvas id="chart-m2-capex"></canvas></div>
      </div>
    </div>
    <div class="panel">
      <h3>Module 2 Storage Cycle &amp; Non-XBRL Earnings Metrics</h3>
      <div id="m2-missing-notice" class="awaiting" style="margin-bottom:12px;"></div>
      <div class="table-scroll" id="table-m2"></div>
    </div>
  </div>

  <!-- Module 3 -->
  <div id="m3" class="section">
    <div class="panel">
      <h3>US Industrial Production: Aerospace (IPG3364S), Manufacturing (IPMAN), Oil &amp; Gas (IPG213111S)</h3>
      <div class="chart-wrap"><canvas id="chart-m3"></canvas></div>
    </div>
    <div class="panel">
      <h3>Module 3 US Demand Indicators (CTMR &amp; ISM PMI Await Official CSV Upload if FAILED)</h3>
      <div class="table-scroll" id="table-m3"></div>
    </div>
  </div>

  <!-- Module 4 -->
  <div id="m4" class="section">
    <div class="panel">
      <h3>USD/THB Monthly Average &amp; FX Sensitivity Regime</h3>
      <div class="chart-wrap"><canvas id="chart-m4"></canvas></div>
    </div>
    <div class="panel">
      <h3>Module 4 FX &amp; Thailand Auto Production (FTI)</h3>
      <div class="table-scroll" id="table-m4"></div>
    </div>
  </div>

  <!-- Module 5 -->
  <div id="m5" class="section">
    <div class="grid-2">
      <div class="panel">
        <h3>HTECH Consolidated GPM % vs Manufacturing GPM % &amp; SG&amp;A/Sales %</h3>
        <div class="chart-wrap"><canvas id="chart-m5-gpm"></canvas></div>
      </div>
      <div class="panel">
        <h3>HTECH Inventory Breakdown: RM + WIP vs Finished Goods (THB M)</h3>
        <div class="chart-wrap"><canvas id="chart-m5-inv"></canvas></div>
      </div>
    </div>
    <div class="panel">
      <h3>Module 5 HTECH Quarterly Financials &amp; Inventory Footnote (SET Filings)</h3>
      <div class="table-scroll" id="table-m5"></div>
    </div>
  </div>

  <details open>
    <summary>Data Provenance &amp; Fetch Audit Log (source_status, source_url, updated_at)</summary>
    <div class="table-scroll" style="margin-top:12px;" id="table-prov"></div>
  </details>
</div>

<script>
const EMBEDDED_DATA = __PAYLOAD_JSON__;
const STORAGE_KEY = "htech_leading_uploaded_v1";
let DATA = JSON.parse(JSON.stringify(EMBEDDED_DATA));
const charts = {};

function badgeClass(status) {
  if (!status) return "fail";
  const s = status.toUpperCase();
  if (s.includes("BULLISH") || s === "OK" || s === "OK_OFFICIAL_FILE") return "bull";
  if (s.includes("NEUTRAL")) return "neutral";
  if (s.includes("BEARISH")) return "bear";
  return "fail";
}

function fmtNum(v, dec=2) {
  if (v === null || v === undefined || Number.isNaN(v)) return "<span style='color:#64748b'>NULL</span>";
  return Number(v).toLocaleString("en-US", { minimumFractionDigits: dec, maximumFractionDigits: dec });
}

function provCells(r) {
  const cls = badgeClass(r.source_status);
  return `<td><span class="badge ${cls}">${r.source_status}</span></td>
          <td><span class="prov-url" title="${r.source_url}">${r.source_url}</span></td>
          <td>${r.updated_at}</td>`;
}

function showTab(id, btn) {
  document.querySelectorAll(".section").forEach(el => el.classList.remove("active"));
  document.querySelectorAll(".tab-btn").forEach(el => el.classList.remove("active"));
  document.getElementById(id).classList.add("active");
  btn.classList.add("active");
}

function loadLocalUploads() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return;
    const extra = JSON.parse(raw);
    ["customs_hs_monthly", "hdd_storage_cycle", "us_demand_indicators", "thai_auto_fx", "htech_financials_quarterly", "provenance_log"].forEach(k => {
      if (Array.isArray(extra[k])) DATA[k] = DATA[k].concat(extra[k]);
    });
  } catch (e) { console.warn("Local upload load failed", e); }
}

function clearLocalUploads() {
  localStorage.removeItem(STORAGE_KEY);
  DATA = JSON.parse(JSON.stringify(EMBEDDED_DATA));
  renderAll();
}

function exportCurrentJson() {
  const blob = new Blob([JSON.stringify(DATA, null, 2)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "htech_leading_verified_export.json";
  a.click();
}

function destroyChart(id) {
  if (charts[id]) { charts[id].destroy(); delete charts[id]; }
}

function renderBannerAndScorecard() {
  const banner = document.getElementById("top-banner");
  const hasExt = ["customs_hs_monthly", "hdd_storage_cycle", "us_demand_indicators", "thai_auto_fx"].some(k => DATA[k].length > 0);
  if (hasExt) {
    banner.textContent = "EXTERNAL INDUSTRY DATA — Check against company's own MD&A and audited filings; not company-reported data.";
    banner.classList.remove("empty");
  } else {
    banner.textContent = "[NO VERIFIED DATA LOADED — DO NOT CITE]";
    banner.classList.add("empty");
  }
  document.getElementById("gen-ts").textContent = DATA.generated_at;

  const sc = document.getElementById("scorecard");
  sc.innerHTML = DATA.scorecard.map(c => `
    <div class="card">
      <div class="card-title">${c.title}</div>
      <span class="badge ${badgeClass(c.status)}">${c.status}</span>
      <div class="card-val">${c.primary_value}</div>
      <div class="card-sub"><strong>${c.primary_label}</strong><br/>${c.secondary}</div>
      <div class="card-sub" style="margin-top:auto; font-size:11px;">Status: <code>${c.source_status}</code></div>
    </div>
  `).join("");
}

function renderModule1() {
  const partner = document.getElementById("partner-filter").value;
  const rows = partner === "ALL_TARGET"
    ? DATA.customs_hs_monthly.filter(r => ["842","608","704","702","458"].includes(r.partner_code))
    : DATA.customs_hs_monthly.filter(r => r.partner_code === partner);
  const periods = [...new Set(rows.map(r => r.period))].sort();

  const hddSeries = periods.map(p => {
    const items = rows.filter(x => x.period === p && x.hs_code === "847170" && x.flow === "EXPORT" && x.value_usd != null);
    return items.length ? items.reduce((a, b) => a + b.value_usd, 0) / 1e6 : null;
  });
  const toolSeries = periods.map(p => {
    const items = rows.filter(x => x.period === p && ["820770", "820780"].includes(x.hs_code) && x.flow === "EXPORT" && x.value_usd != null);
    return items.length ? items.reduce((a, b) => a + b.value_usd, 0) / 1e6 : null;
  });

  destroyChart("m1");
  charts["m1"] = new Chart(document.getElementById("chart-m1"), {
    type: "line",
    data: {
      labels: periods,
      datasets: [
        { label: "TH HDD Exports HS 847170 (USD M)", data: hddSeries, borderColor: "#38bdf8", yAxisID: "y", tension: 0.25 },
        { label: "TH Milling+Turning Tools HS 820770/80 (USD M)", data: toolSeries, borderColor: "#10b981", yAxisID: "y1", tension: 0.25 }
      ]
    },
    options: {
      responsive: true, maintainAspectRatio: false,
      scales: {
        x: { ticks: { color: "#8b9bb4" }, grid: { color: "#1f2937" } },
        y: { position: "left", title: { display: true, text: "HDD Exports (USD M)", color: "#38bdf8" }, ticks: { color: "#8b9bb4" }, grid: { color: "#1f2937" } },
        y1: { position: "right", title: { display: true, text: "HS 820770/80 (USD M)", color: "#10b981" }, ticks: { color: "#8b9bb4" }, grid: { drawOnChartArea: false } }
      },
      plugins: { legend: { labels: { color: "#e6edf7" } } }
    }
  });

  const tbl = document.getElementById("table-m1");
  if (!rows.length) {
    tbl.innerHTML = `<div class="awaiting">Awaiting Live Fetch / Official CSV Upload for selected partner.</div>`;
    return;
  }
  const latestRows = [...rows].sort((a,b) => b.period.localeCompare(a.period)).slice(0, 120);
  tbl.innerHTML = `<table><thead><tr>
    <th>Period</th><th>HS Code</th><th>Flow</th><th>Partner</th><th class="num">Value (USD)</th><th class="num">Value (THB)</th><th class="num">Qty</th><th>Status</th><th>Source URL</th><th>Updated At</th>
  </tr></thead><tbody>${latestRows.map(r => `<tr>
    <td>${r.period}</td><td><code>${r.hs_code}</code></td><td>${r.flow}</td><td>${r.partner_name}</td>
    <td class="num">${fmtNum(r.value_usd, 0)}</td><td class="num">${fmtNum(r.value_thb, 0)}</td><td class="num">${fmtNum(r.quantity, 0)}</td>
    ${provCells(r)}
  </tr>`).join("")}</tbody></table>`;
}

function renderModule2() {
  const rows = DATA.hdd_storage_cycle;
  const hddPeriods = [...new Set(rows.filter(r => ["WDC", "STX"].includes(r.company_ticker)).map(r => r.period))].sort();
  const getVal = (t, m, p) => {
    const r = rows.find(x => x.company_ticker === t && x.metric_name === m && x.period === p);
    return r ? r.value : null;
  };

  destroyChart("m2hdd");
  charts["m2hdd"] = new Chart(document.getElementById("chart-m2-hdd"), {
    type: "bar",
    data: {
      labels: hddPeriods,
      datasets: [
        { label: "WDC Rev (USD M)", data: hddPeriods.map(p => getVal("WDC", "revenue_usd_m", p)), backgroundColor: "rgba(56,189,248,0.6)", yAxisID: "y" },
        { label: "STX Rev (USD M)", data: hddPeriods.map(p => getVal("STX", "revenue_usd_m", p)), backgroundColor: "rgba(16,185,129,0.6)", yAxisID: "y" },
        { type: "line", label: "WDC GM %", data: hddPeriods.map(p => getVal("WDC", "gross_margin_pct", p)), borderColor: "#f59e0b", yAxisID: "y1" },
        { type: "line", label: "STX GM %", data: hddPeriods.map(p => getVal("STX", "gross_margin_pct", p)), borderColor: "#a855f7", yAxisID: "y1" }
      ]
    },
    options: {
      responsive: true, maintainAspectRatio: false,
      scales: {
        x: { ticks: { color: "#8b9bb4" } },
        y: { position: "left", ticks: { color: "#8b9bb4" }, grid: { color: "#1f2937" } },
        y1: { position: "right", ticks: { color: "#f59e0b" }, grid: { drawOnChartArea: false } }
      },
      plugins: { legend: { labels: { color: "#e6edf7" } } }
    }
  });

  const capPeriods = [...new Set(rows.filter(r => ["MSFT", "META", "GOOGL", "AMZN"].includes(r.company_ticker)).map(r => r.period))].sort();
  destroyChart("m2cap");
  charts["m2cap"] = new Chart(document.getElementById("chart-m2-capex"), {
    type: "line",
    data: {
      labels: capPeriods,
      datasets: [
        { label: "MSFT CapEx", data: capPeriods.map(p => getVal("MSFT", "capex_usd_m", p)), borderColor: "#38bdf8" },
        { label: "META CapEx", data: capPeriods.map(p => getVal("META", "capex_usd_m", p)), borderColor: "#10b981" },
        { label: "GOOGL CapEx", data: capPeriods.map(p => getVal("GOOGL", "capex_usd_m", p)), borderColor: "#f59e0b" },
        { label: "AMZN CapEx", data: capPeriods.map(p => getVal("AMZN", "capex_usd_m", p)), borderColor: "#ef4444" }
      ]
    },
    options: {
      responsive: true, maintainAspectRatio: false,
      scales: { x: { ticks: { color: "#8b9bb4" } }, y: { ticks: { color: "#8b9bb4" }, grid: { color: "#1f2937" } } },
      plugins: { legend: { labels: { color: "#e6edf7" } } }
    }
  });

  const hasNearline = rows.some(r => r.metric_name === "nearline_eb");
  document.getElementById("m2-missing-notice").style.display = hasNearline ? "none" : "block";
  document.getElementById("m2-missing-notice").innerHTML = "<strong>Nearline Exabytes (EB), Avg TB/Drive, and Cloud HDD Revenue Split:</strong> <code>FAILED / NULL</code> — Not in SEC XBRL; Awaiting Official Earnings CSV Upload.";

  const latest = [...rows].sort((a,b) => b.period.localeCompare(a.period));
  document.getElementById("table-m2").innerHTML = `<table><thead><tr>
    <th>Period</th><th>Ticker</th><th>Metric</th><th class="num">Value</th><th class="num">YoY %</th><th class="num">QoQ %</th><th>Status</th><th>Source URL</th><th>Updated At</th>
  </tr></thead><tbody>${latest.map(r => `<tr>
    <td>${r.period}</td><td><code>${r.company_ticker}</code></td><td>${r.metric_name}</td>
    <td class="num">${fmtNum(r.value)}</td><td class="num">${fmtNum(r.yoy_pct, 1)}</td><td class="num">${fmtNum(r.qoq_pct, 1)}</td>
    ${provCells(r)}
  </tr>`).join("")}</tbody></table>`;
}

function renderModule3() {
  const rows = DATA.us_demand_indicators;
  const periods = [...new Set(rows.map(r => r.period))].sort();
  const getVal = (id, p) => {
    const r = rows.find(x => x.indicator_id === id && x.period === p);
    return r ? r.value : null;
  };
  destroyChart("m3");
  charts["m3"] = new Chart(document.getElementById("chart-m3"), {
    type: "line",
    data: {
      labels: periods,
      datasets: [
        { label: "Aerospace IP (IPG3364S)", data: periods.map(p => getVal("IPG3364S", p)), borderColor: "#38bdf8" },
        { label: "US Manufacturing (IPMAN)", data: periods.map(p => getVal("IPMAN", p)), borderColor: "#10b981" },
        { label: "Oil & Gas Drilling (IPG213111S)", data: periods.map(p => getVal("IPG213111S", p)), borderColor: "#f59e0b" }
      ]
    },
    options: {
      responsive: true, maintainAspectRatio: false,
      scales: { x: { ticks: { color: "#8b9bb4" } }, y: { ticks: { color: "#8b9bb4" }, grid: { color: "#1f2937" } } },
      plugins: { legend: { labels: { color: "#e6edf7" } } }
    }
  });
  const latest = [...rows].sort((a,b) => b.period.localeCompare(a.period));
  document.getElementById("table-m3").innerHTML = `<table><thead><tr>
    <th>Period</th><th>Indicator</th><th class="num">Value</th><th class="num">YoY %</th><th class="num">MoM %</th><th>Status</th><th>Source URL</th><th>Updated At</th>
  </tr></thead><tbody>${latest.map(r => `<tr>
    <td>${r.period}</td><td><code>${r.indicator_id}</code> (${r.indicator_name})</td>
    <td class="num">${fmtNum(r.value)}</td><td class="num">${fmtNum(r.yoy_pct, 1)}</td><td class="num">${fmtNum(r.mom_pct, 1)}</td>
    ${provCells(r)}
  </tr>`).join("")}</tbody></table>`;
}

function renderModule4() {
  const rows = DATA.thai_auto_fx;
  const fxAvg = rows.filter(r => r.category === "FX" && r.metric_name === "usd_thb_avg").sort((a,b) => a.period.localeCompare(b.period));
  destroyChart("m4");
  charts["m4"] = new Chart(document.getElementById("chart-m4"), {
    type: "line",
    data: {
      labels: fxAvg.map(r => r.period),
      datasets: [{ label: "USD/THB Monthly Average", data: fxAvg.map(r => r.value), borderColor: "#38bdf8", tension: 0.2 }]
    },
    options: {
      responsive: true, maintainAspectRatio: false,
      scales: { x: { ticks: { color: "#8b9bb4" } }, y: { ticks: { color: "#8b9bb4" }, grid: { color: "#1f2937" } } },
      plugins: { legend: { labels: { color: "#e6edf7" } } }
    }
  });
  const latest = [...rows].sort((a,b) => b.period.localeCompare(a.period));
  document.getElementById("table-m4").innerHTML = `<table><thead><tr>
    <th>Period</th><th>Category</th><th>Metric</th><th class="num">Value</th><th>Unit</th><th class="num">YoY %</th><th>Status</th><th>Source URL</th><th>Updated At</th>
  </tr></thead><tbody>${latest.map(r => `<tr>
    <td>${r.period}</td><td>${r.category}</td><td>${r.metric_name}</td>
    <td class="num">${fmtNum(r.value, 4)}</td><td>${r.unit}</td><td class="num">${fmtNum(r.yoy_pct, 1)}</td>
    ${provCells(r)}
  </tr>`).join("")}</tbody></table>`;
}

function renderModule5() {
  const qRows = DATA.htech_financials_quarterly.filter(r => r.span_months === 3).sort((a,b) => a.period_end.localeCompare(b.period_end));
  destroyChart("m5gpm");
  charts["m5gpm"] = new Chart(document.getElementById("chart-m5-gpm"), {
    type: "line",
    data: {
      labels: qRows.map(r => r.period),
      datasets: [
        { label: "Consolidated GPM %", data: qRows.map(r => r.consolidated_gpm_pct), borderColor: "#38bdf8" },
        { label: "Manufacturing GPM %", data: qRows.map(r => r.mfg_gpm_pct), borderColor: "#10b981" },
        { label: "SG&A / Sales %", data: qRows.map(r => r.sga_to_sales_pct), borderColor: "#f59e0b" }
      ]
    },
    options: {
      responsive: true, maintainAspectRatio: false,
      scales: { x: { ticks: { color: "#8b9bb4" } }, y: { ticks: { color: "#8b9bb4" }, grid: { color: "#1f2937" } } },
      plugins: { legend: { labels: { color: "#e6edf7" } } }
    }
  });

  destroyChart("m5inv");
  charts["m5inv"] = new Chart(document.getElementById("chart-m5-inv"), {
    type: "bar",
    data: {
      labels: qRows.map(r => r.period),
      datasets: [
        { label: "Raw Materials (THB M)", data: qRows.map(r => r.inv_raw_materials_thb != null ? r.inv_raw_materials_thb / 1e6 : null), backgroundColor: "rgba(56,189,248,0.7)", stack: "rmwip" },
        { label: "WIP (THB M)", data: qRows.map(r => r.inv_wip_thb != null ? r.inv_wip_thb / 1e6 : null), backgroundColor: "rgba(16,185,129,0.7)", stack: "rmwip" },
        { label: "Finished Goods (THB M)", data: qRows.map(r => r.inv_finished_goods_thb != null ? r.inv_finished_goods_thb / 1e6 : null), backgroundColor: "rgba(245,158,11,0.65)", stack: "fg" }
      ]
    },
    options: {
      responsive: true, maintainAspectRatio: false,
      scales: { x: { ticks: { color: "#8b9bb4" } }, y: { ticks: { color: "#8b9bb4" }, grid: { color: "#1f2937" } } },
      plugins: { legend: { labels: { color: "#e6edf7" } } }
    }
  });

  const desc = [...DATA.htech_financials_quarterly].sort((a,b) => b.period_end.localeCompare(a.period_end));
  document.getElementById("table-m5").innerHTML = `<table><thead><tr>
    <th>Period</th><th>End</th><th class="num">Rev (M)</th><th class="num">GPM %</th><th class="num">Mfg GPM %</th><th class="num">RM (M)</th><th class="num">WIP (M)</th><th class="num">FG (M)</th><th class="num">SG&amp;A %</th><th>Status</th><th>Source URL</th><th>Updated At</th>
  </tr></thead><tbody>${desc.map(r => `<tr>
    <td><strong>${r.period}</strong></td><td>${r.period_end}</td>
    <td class="num">${fmtNum(r.consolidated_rev_thb != null ? r.consolidated_rev_thb/1e6 : null)}</td>
    <td class="num">${fmtNum(r.consolidated_gpm_pct)}</td>
    <td class="num">${fmtNum(r.mfg_gpm_pct)}</td>
    <td class="num">${fmtNum(r.inv_raw_materials_thb != null ? r.inv_raw_materials_thb/1e6 : null)}</td>
    <td class="num">${fmtNum(r.inv_wip_thb != null ? r.inv_wip_thb/1e6 : null)}</td>
    <td class="num">${fmtNum(r.inv_finished_goods_thb != null ? r.inv_finished_goods_thb/1e6 : null)}</td>
    <td class="num">${fmtNum(r.sga_to_sales_pct)}</td>
    ${provCells(r)}
  </tr>`).join("")}</tbody></table>`;
}

function renderProvenance() {
  document.getElementById("table-prov").innerHTML = `<table><thead><tr>
    <th>Module</th><th>Indicator Key</th><th>Status</th><th class="num">Records</th><th>Source URL</th><th>Updated At</th><th>Notes / Error</th>
  </tr></thead><tbody>${DATA.provenance_log.map(p => `<tr>
    <td>${p.module}</td><td><code>${p.indicator_key}</code></td>
    <td><span class="badge ${badgeClass(p.source_status)}">${p.source_status}</span></td>
    <td class="num">${p.records_loaded}</td>
    <td><span class="prov-url" title="${p.source_url}">${p.source_url}</span></td>
    <td>${p.updated_at}</td>
    <td>${p.error_message || ""}</td>
  </tr>`).join("")}</tbody></table>`;
}

function handleFileUpload(file) {
  const reader = new FileReader();
  const ts = new Date().toISOString();
  const srcUrl = `file://${file.name}`;
  reader.onload = (ev) => {
    const txt = ev.target.result;
    let added = 0;
    const store = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
    if (file.name.endsWith(".json")) {
      const parsed = JSON.parse(txt);
      const arr = Array.isArray(parsed) ? parsed : (parsed.rows || []);
      arr.forEach(row => {
        row.source_status = "OK_OFFICIAL_FILE";
        row.source_url = srcUrl;
        row.updated_at = ts;
        if (row.hs_code) { (store.customs_hs_monthly = store.customs_hs_monthly || []).push(row); added++; }
        else if (row.consolidated_rev_thb !== undefined) { (store.htech_financials_quarterly = store.htech_financials_quarterly || []).push(row); added++; }
      });
    } else {
      const lines = txt.trim().split(/\r?\n/);
      const headers = lines[0].split(",").map(h => h.trim());
      for (let i = 1; i < lines.length; i++) {
        const cols = lines[i].split(",").map(c => c.trim());
        const obj = {};
        headers.forEach((h, idx) => obj[h] = cols[idx]);
        obj.source_status = "OK_OFFICIAL_FILE";
        obj.source_url = srcUrl;
        obj.updated_at = ts;
        if (obj.hs_code) {
          obj.value_usd = obj.value_usd ? Number(obj.value_usd) : null;
          obj.value_thb = obj.value_thb ? Number(obj.value_thb) : null;
          obj.quantity = obj.quantity ? Number(obj.quantity) : null;
          obj.partner_code = obj.partner_code || "0";
          obj.partner_name = obj.partner_name || "World";
          (store.customs_hs_monthly = store.customs_hs_monthly || []).push(obj);
          added++;
        } else if (obj.indicator_id) {
          obj.value = obj.value ? Number(obj.value) : null;
          (store.us_demand_indicators = store.us_demand_indicators || []).push(obj);
          added++;
        }
      }
    }
    (store.provenance_log = store.provenance_log || []).push({
      module: "Browser Official Upload", indicator_key: file.name,
      source_status: "OK_OFFICIAL_FILE", source_url: srcUrl,
      records_loaded: added, error_message: null, updated_at: ts
    });
    localStorage.setItem(STORAGE_KEY, JSON.stringify(store));
    DATA = JSON.parse(JSON.stringify(EMBEDDED_DATA));
    loadLocalUploads();
    renderAll();
    alert(`Loaded ${added} rows from ${file.name} (tagged OK_OFFICIAL_FILE).`);
  };
  reader.readAsText(file);
}

const dz = document.getElementById("dropzone");
const fi = document.getElementById("file-input");
dz.addEventListener("click", () => fi.click());
fi.addEventListener("change", (e) => { if (e.target.files[0]) handleFileUpload(e.target.files[0]); });
dz.addEventListener("dragover", (e) => { e.preventDefault(); dz.classList.add("dragover"); });
dz.addEventListener("dragleave", () => dz.classList.remove("dragover"));
dz.addEventListener("drop", (e) => {
  e.preventDefault(); dz.classList.remove("dragover");
  if (e.dataTransfer.files[0]) handleFileUpload(e.dataTransfer.files[0]);
});

function renderAll() {
  renderBannerAndScorecard();
  renderModule1();
  renderModule2();
  renderModule3();
  renderModule4();
  renderModule5();
  renderProvenance();
}

loadLocalUploads();
renderAll();
</script>
</body>
</html>
"""
    return template.replace("__PAYLOAD_JSON__", payload_json)


if __name__ == "__main__":
    jp, mp, hp = build_all()
    print(f"Built:\n  JSON: {jp}\n  MD:   {mp}\n  HTML: {hp}")
