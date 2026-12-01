"""Module 4: Thailand Automotive Production (FTI) & USD/THB FX Sensitivity Fetcher."""
from __future__ import annotations

from collections import defaultdict
from datetime import date

import requests

from schema import USER_AGENT, get_connection, log_provenance, utc_now_iso

FRANKFURTER_URL = "https://api.frankfurter.app/2024-01-01..{end_date}?from=USD&to=THB"
FTI_URL = "https://www.fti.or.th/"


def run_fetch_thai_auto_fx() -> int:
    """Fetch live USD/THB daily/monthly rates from Frankfurter API and probe FTI."""
    conn = get_connection()
    ts = utc_now_iso()
    today_s = date.today().isoformat()
    fx_url = FRANKFURTER_URL.format(end_date=today_s)
    headers = {"User-Agent": USER_AGENT}

    fx_rows = 0
    try:
        resp = requests.get(fx_url, headers=headers, timeout=20)
        if resp.status_code != 200:
            log_provenance(conn, "Module 4: Thai Auto & FX", "fx_usd_thb", "FAILED", fx_url, 0, f"HTTP {resp.status_code}", ts)
        else:
            rates = resp.json().get("rates") or {}
            monthly: dict[str, list[float]] = defaultdict(list)
            latest_dt = ""
            latest_val = None
            for dt_s, obj in sorted(rates.items()):
                thb = obj.get("THB")
                if thb is None:
                    continue
                monthly[dt_s[:7]].append(float(thb))
                if dt_s > latest_dt:
                    latest_dt = dt_s
                    latest_val = float(thb)

            sorted_months = sorted(monthly.keys())
            avg_map = {m: round(sum(vals) / len(vals), 4) for m, vals in monthly.items()}
            for m in sorted_months:
                yoy_m = f"{int(m[:4]) - 1}{m[4:]}"
                yoy = round((avg_map[m] / avg_map[yoy_m] - 1) * 100, 2) if avg_map.get(yoy_m) else None
                conn.execute(
                    """
                    INSERT INTO thai_auto_fx (
                        period, category, metric_name, value, unit, yoy_pct,
                        source_status, source_url, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(period, category, metric_name) DO UPDATE SET
                        value = excluded.value,
                        yoy_pct = excluded.yoy_pct,
                        source_status = excluded.source_status,
                        source_url = excluded.source_url,
                        updated_at = excluded.updated_at
                    """,
                    (m, "FX", "usd_thb_avg", avg_map[m], "THB/USD", yoy, "OK", fx_url, ts),
                )
                fx_rows += 1

            if latest_val is not None:
                conn.execute(
                    """
                    INSERT INTO thai_auto_fx (
                        period, category, metric_name, value, unit, yoy_pct,
                        source_status, source_url, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(period, category, metric_name) DO UPDATE SET
                        value = excluded.value,
                        source_status = excluded.source_status,
                        source_url = excluded.source_url,
                        updated_at = excluded.updated_at
                    """,
                    (latest_dt, "FX", "usd_thb_spot", latest_val, "THB/USD", None, "OK", fx_url, ts),
                )
                fx_rows += 1

            conn.commit()
            log_provenance(conn, "Module 4: Thai Auto & FX", "fx_usd_thb", "OK", fx_url, fx_rows, None, ts)
    except Exception as exc:
        log_provenance(conn, "Module 4: Thai Auto & FX", "fx_usd_thb", "FAILED", fx_url, 0, str(exc), ts)

    # Probe FTI Thailand Auto Production (ICE / HEV / BEV / 1-Ton Pickups / Motorcycles)
    try:
        fti_resp = requests.get(FTI_URL, headers=headers, timeout=12)
        log_provenance(
            conn,
            "Module 4: Thai Auto & FX",
            "fti_thailand_auto_production",
            "FAILED",
            FTI_URL,
            0,
            f"HTTP {fti_resp.status_code}: FTI publishes monthly auto production (ICE/HEV/BEV/Pickups/Motorcycles) via press releases/PDFs without a structured public API; awaiting official CSV upload",
            ts,
        )
    except Exception as exc:
        log_provenance(
            conn,
            "Module 4: Thai Auto & FX",
            "fti_thailand_auto_production",
            "FAILED",
            FTI_URL,
            0,
            f"Connection failed: {exc}",
            ts,
        )

    conn.close()
    return fx_rows


if __name__ == "__main__":
    n = run_fetch_thai_auto_fx()
    print(f"Loaded {n} FX/Auto rows.")
