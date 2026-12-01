"""Module 3: US Subsidiary (Mastertech) & End-Market Industrial Indicators."""
from __future__ import annotations

import csv
import io
import time
from typing import Any

import requests

from schema import USER_AGENT, get_connection, log_provenance, utc_now_iso

FRED_CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"

FRED_SERIES = [
    ("IPG3364S", "US Industrial Production: Aerospace & Misc. Transport", "INDEX_2017_100"),
    ("IPMAN", "US Industrial Production: Manufacturing", "INDEX_2017_100"),
    ("IPG213111S", "US Industrial Production: Drilling Oil & Gas Wells", "INDEX_2017_100"),
    ("IPG3391S", "US Industrial Production: Medical Equipment & Supplies", "INDEX_2017_100"),
]


def _fetch_fred_csv(series_id: str, min_date: str = "2023-01-01") -> tuple[list[tuple[str, float]], str, str | None]:
    url = FRED_CSV_URL.format(series_id=series_id)
    headers = {"User-Agent": USER_AGENT}
    try:
        resp = requests.get(url, headers=headers, timeout=20)
        if resp.status_code != 200:
            return [], url, f"HTTP {resp.status_code}"
        rows: list[tuple[str, float]] = []
        reader = csv.reader(io.StringIO(resp.text))
        header = next(reader, None)
        if not header or len(header) < 2:
            return [], url, "Unexpected CSV header"
        for line in reader:
            if len(line) < 2:
                continue
            dt, val_s = line[0].strip(), line[1].strip()
            if dt < min_date or val_s in ("", "."):
                continue
            try:
                rows.append((dt[:7], float(val_s)))  # YYYY-MM
            except ValueError:
                continue
        return rows, url, None
    except Exception as exc:
        return [], url, str(exc)


def run_fetch_us_macro() -> int:
    """Fetch US industrial indicators from FRED and log non-public series as FAILED."""
    conn = get_connection()
    ts = utc_now_iso()
    total_rows = 0

    for sid, name, unit in FRED_SERIES:
        pts, url, err = _fetch_fred_csv(sid)
        if err or not pts:
            log_provenance(conn, "Module 3: US Demand (Mastertech)", f"fred_{sid}", "FAILED", url, 0, err or "No data", ts)
            time.sleep(0.4)
            continue

        val_map = dict(pts)
        sorted_periods = sorted(val_map.keys())
        series_rows = 0
        for idx, p in enumerate(sorted_periods):
            val = round(val_map[p], 4)
            prev_p = sorted_periods[idx - 1] if idx > 0 else None
            yoy_p = f"{int(p[:4]) - 1}{p[4:]}"
            mom = round((val / val_map[prev_p] - 1) * 100, 2) if prev_p and val_map.get(prev_p) else None
            yoy = round((val / val_map[yoy_p] - 1) * 100, 2) if val_map.get(yoy_p) else None

            conn.execute(
                """
                INSERT INTO us_demand_indicators (
                    period, indicator_id, indicator_name, value, unit, yoy_pct, mom_pct,
                    source_status, source_url, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(period, indicator_id) DO UPDATE SET
                    indicator_name = excluded.indicator_name,
                    value = excluded.value,
                    unit = excluded.unit,
                    yoy_pct = excluded.yoy_pct,
                    mom_pct = excluded.mom_pct,
                    source_status = excluded.source_status,
                    source_url = excluded.source_url,
                    updated_at = excluded.updated_at
                """,
                (p, sid, name, val, unit, yoy, mom, "OK", url, ts),
            )
            series_rows += 1

        conn.commit()
        total_rows += series_rows
        log_provenance(conn, "Module 3: US Demand (Mastertech)", f"fred_{sid}", "OK", url, series_rows, None, ts)
        time.sleep(0.4)

    # USCTI / AMT Cutting Tool Consumption (CTMR) & ISM Manufacturing PMI require official CSV upload
    log_provenance(
        conn,
        "Module 3: US Demand (Mastertech)",
        "uscti_amt_ctmr",
        "FAILED",
        "https://www.amtonline.org/topic/cutting-tool-market-report",
        0,
        "USCTI/AMT Cutting Tool Market Report (CTMR) is published as press release/PDF; awaiting official CSV upload",
        ts,
    )
    log_provenance(
        conn,
        "Module 3: US Demand (Mastertech)",
        "us_ism_manufacturing_pmi",
        "FAILED",
        "https://www.ismworld.org/supply-management-news-and-reports/reports/ism-report-on-business/pmi/",
        0,
        "ISM Manufacturing PMI is proprietary (no free public CSV API); awaiting official CSV upload",
        ts,
    )
    conn.close()
    return total_rows


if __name__ == "__main__":
    n = run_fetch_us_macro()
    print(f"Loaded {n} US macro indicator rows.")
