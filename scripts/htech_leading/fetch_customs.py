"""Module 1: Thai Customs / UN Comtrade Monthly HS Code Trade Flow Fetcher."""
from __future__ import annotations

import time
from typing import Any

import requests

from schema import USER_AGENT, get_connection, log_provenance, utc_now_iso

COMTRADE_PREVIEW_URL = "https://comtradeapi.un.org/public/v1/preview/C/M/HS"
TRADEREPORT_URL = "https://tradereport.moc.go.th/"

# Thailand reporter code in UN Comtrade = 764
THAILAND_CODE = "764"

# Target partners: World + Mastertech USA + ASEAN peers
PARTNERS = {
    "0": "World",
    "842": "USA",
    "608": "Philippines",
    "704": "Vietnam",
    "702": "Singapore",
    "458": "Malaysia",
}

EXPORT_HS = {
    "820770": ("Tools for milling (PCD/PCBN end mills)", "FINISHED_EXPORT"),
    "820780": ("Tools for turning (PCD/PCBN inserts)", "FINISHED_EXPORT"),
    "820750": ("Tools for drilling (Carbide & PCD)", "FINISHED_EXPORT"),
    "820790": ("Other interchangeable tools (Custom Diamond)", "FINISHED_EXPORT"),
    "820900": ("Unmounted plates, sticks, tips of cermets/carbide", "FINISHED_EXPORT"),
    "847330": ("HDD assembly parts & accessories", "FINISHED_EXPORT"),
    "846610": ("Tool holders & self-opening dieheads", "FINISHED_EXPORT"),
    "846620": ("Work holders / precision jigs & fixtures", "FINISHED_EXPORT"),
    "847170": ("Hard Disk Drives / Storage units (HDD Proxy)", "HDD_PROXY"),
}

IMPORT_HS = {
    "710510": ("Synthetic/natural diamond dust & powder", "RAW_MATERIAL_IMPORT"),
    "710421": ("Synthetic diamond unworked/simply sawn", "RAW_MATERIAL_IMPORT"),
    "710491": ("Synthetic diamond worked (PCD/PCBN blanks)", "RAW_MATERIAL_IMPORT"),
    "810199": ("Tungsten articles / carbide rods & blanks", "RAW_MATERIAL_IMPORT"),
    "820900": ("Unmounted carbide tips/plates/sticks", "RAW_MATERIAL_IMPORT"),
}


def _fetch_comtrade_batch(
    cmd_codes: list[str],
    flow_code: str,
    periods: list[str],
    partner_codes: list[str],
) -> tuple[list[dict[str, Any]], str, str | None]:
    """Query UN Comtrade public preview API for a batch of HS6 codes."""
    params = {
        "reporterCode": THAILAND_CODE,
        "period": ",".join(periods),
        "partnerCode": ",".join(partner_codes),
        "cmdCode": ",".join(cmd_codes),
        "flowCode": flow_code,
    }
    headers = {"User-Agent": USER_AGENT}
    req = requests.Request("GET", COMTRADE_PREVIEW_URL, params=params).prepare()
    full_url = req.url or COMTRADE_PREVIEW_URL
    try:
        resp = requests.get(COMTRADE_PREVIEW_URL, params=params, headers=headers, timeout=25)
        if resp.status_code != 200:
            return [], full_url, f"HTTP {resp.status_code}: {resp.text[:200]}"
        payload = resp.json()
        return payload.get("data") or [], full_url, None
    except Exception as exc:
        return [], full_url, str(exc)


def _probe_tradereport(conn: Any, ts: str) -> None:
    """Attempt polite GET to MOC TRADEREPORT 8-digit portal; fail-open to FAILED if interactive."""
    headers = {"User-Agent": USER_AGENT}
    try:
        resp = requests.get(TRADEREPORT_URL, headers=headers, timeout=12)
        # TRADEREPORT is an interactive web app without a public REST JSON API
        log_provenance(
            conn,
            "Module 1: Thai Customs HS",
            "moc_tradereport_8digit",
            "FAILED",
            TRADEREPORT_URL,
            0,
            f"HTTP {resp.status_code}: Interactive ASP.NET/SPA portal without direct JSON API; 8-digit HS (8471.70.20 / 8207.70.00) requires official CSV upload (6-digit HS loaded via UN Comtrade)",
            ts,
        )
    except Exception as exc:
        log_provenance(
            conn,
            "Module 1: Thai Customs HS",
            "moc_tradereport_8digit",
            "FAILED",
            TRADEREPORT_URL,
            0,
            f"Connection failed: {exc}",
            ts,
        )


def run_fetch_customs() -> int:
    """Fetch Module 1 HS Code trade flows from UN Comtrade (1 period per preview call) and probe TRADEREPORT."""
    conn = get_connection()
    ts = utc_now_iso()

    _probe_tradereport(conn, ts)

    # Preview API allows 1 period per request; query 2025-01..2026-09 (X and M combined)
    periods = [f"2025{m:02d}" for m in range(1, 13)] + [f"2026{m:02d}" for m in range(1, 10)]
    all_codes = sorted(set(EXPORT_HS.keys()) | set(IMPORT_HS.keys()))

    fx_rows = conn.execute(
        "SELECT period, value FROM thai_auto_fx WHERE category='FX' AND metric_name='usd_thb_avg'"
    ).fetchall()
    fx_map = {r["period"]: r["value"] for r in fx_rows if r["value"] is not None}

    total_rows = 0
    errors: list[str] = []
    last_url = COMTRADE_PREVIEW_URL

    for p in periods:
        data, url_used, err = _fetch_comtrade_batch(all_codes, "X,M", [p], list(PARTNERS.keys()))
        last_url = url_used
        if err:
            errors.append(f"{p}: {err}")
            time.sleep(1.4)
            continue

        agg: dict[tuple[str, str, str, str], dict[str, Any]] = {}
        for rec in data:
            if rec.get("motCode") not in (0, None) or rec.get("customsCode") not in ("C00", None):
                continue
            if rec.get("partner2Code") not in (0, None):
                continue
            p_raw = str(rec.get("period") or "")
            if len(p_raw) != 6:
                continue
            period_fmt = f"{p_raw[:4]}-{p_raw[4:6]}"
            hs = str(rec.get("cmdCode") or "")
            partner = str(rec.get("partnerCode") or "")
            flow_c = str(rec.get("flowCode") or "")
            if partner not in PARTNERS:
                continue
            if flow_c == "X" and hs in EXPORT_HS:
                flow_label = "EXPORT"
                meta_map = EXPORT_HS
            elif flow_c == "M" and hs in IMPORT_HS:
                flow_label = "IMPORT"
                meta_map = IMPORT_HS
            else:
                continue

            val_usd = rec.get("primaryValue")
            qty = rec.get("qty")
            qty_unit = str(rec.get("qtyUnitAbbr") or "")
            key = (period_fmt, hs, flow_label, partner)
            if key not in agg:
                agg[key] = {"val_usd": val_usd, "qty": qty, "qty_unit": qty_unit, "meta": meta_map[hs]}

        for (period_fmt, hs, flow_label, partner), vals in agg.items():
            label, role = vals["meta"]
            val_usd = vals["val_usd"]
            val_thb = round(val_usd * fx_map[period_fmt], 2) if (val_usd is not None and period_fmt in fx_map) else None
            conn.execute(
                """
                INSERT INTO customs_hs_monthly (
                    period, hs_code, hs_label, flow, direction_role,
                    partner_code, partner_name, value_usd, value_thb, quantity, qty_unit,
                    source_status, source_url, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(period, hs_code, flow, partner_code) DO UPDATE SET
                    hs_label = excluded.hs_label,
                    direction_role = excluded.direction_role,
                    partner_name = excluded.partner_name,
                    value_usd = excluded.value_usd,
                    value_thb = COALESCE(excluded.value_thb, customs_hs_monthly.value_thb),
                    quantity = excluded.quantity,
                    qty_unit = excluded.qty_unit,
                    source_status = excluded.source_status,
                    source_url = excluded.source_url,
                    updated_at = excluded.updated_at
                """,
                (
                    period_fmt,
                    hs,
                    label,
                    flow_label,
                    role,
                    partner,
                    PARTNERS[partner],
                    val_usd,
                    val_thb,
                    vals["qty"],
                    vals["qty_unit"],
                    "OK",
                    url_used,
                    ts,
                ),
            )
            total_rows += 1

        conn.commit()
        time.sleep(1.3)

    log_provenance(
        conn,
        "Module 1: Thai Customs HS",
        "un_comtrade_thailand_hs6",
        "OK" if total_rows > 0 else "FAILED",
        last_url,
        total_rows,
        "; ".join(errors[:5]) if errors else None,
        ts,
    )
    conn.close()
    return total_rows


if __name__ == "__main__":
    n = run_fetch_customs()
    print(f"Loaded {n} UN Comtrade HS6 monthly rows.")
