"""Module 2: Global HDD & AI Data Center Storage Cycle (SEC EDGAR XBRL)."""
from __future__ import annotations

import time
from datetime import date
from typing import Any

import requests

from schema import USER_AGENT, get_connection, log_provenance, utc_now_iso

SEC_URL_TMPL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"

COMPANIES = {
    "WDC": {"cik": "0000106040", "role": "HDD"},
    "STX": {"cik": "0001137789", "role": "HDD"},
    "MSFT": {"cik": "0000789019", "role": "HYPERSCALER"},
    "META": {"cik": "0001326801", "role": "HYPERSCALER"},
    "GOOGL": {"cik": "0001652044", "role": "HYPERSCALER"},
    "AMZN": {"cik": "0001018724", "role": "HYPERSCALER"},
}

REVENUE_TAGS = [
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "Revenues",
    "SalesRevenueNet",
]
GROSS_PROFIT_TAGS = ["GrossProfit"]
COGS_TAGS = ["CostOfGoodsAndServicesSold", "CostOfRevenue"]
CAPEX_TAGS = ["PaymentsToAcquirePropertyPlantAndEquipment"]


def _extract_quarterly_series(facts_json: dict[str, Any], tag_list: list[str], min_date: str = "2023-01-01") -> dict[str, float]:
    """Extract pure 3-month (80-105 day) USD values keyed by period end YYYY-MM-DD."""
    us_gaap = facts_json.get("facts", {}).get("us-gaap", {})
    by_end: dict[str, tuple[str, float]] = {}  # end_date -> (filed_date, val)

    for tag in tag_list:
        tag_obj = us_gaap.get(tag)
        if not tag_obj:
            continue
        usd_items = tag_obj.get("units", {}).get("USD", [])
        for item in usd_items:
            start_s = item.get("start")
            end_s = item.get("end")
            val = item.get("val")
            filed = item.get("filed", "")
            if not start_s or not end_s or val is None or end_s < min_date:
                continue
            try:
                d_start = date.fromisoformat(start_s)
                d_end = date.fromisoformat(end_s)
            except ValueError:
                continue
            days = (d_end - d_start).days
            if 80 <= days <= 105:
                prev = by_end.get(end_s)
                if prev is None or filed >= prev[0]:
                    by_end[end_s] = (filed, float(val))
        if by_end:
            break

    return {k: v[1] for k, v in sorted(by_end.items())}


def _to_quarter_label(end_date_s: str) -> str:
    """Convert YYYY-MM-DD to calendar quarter label YYYY-Qn."""
    d = date.fromisoformat(end_date_s)
    q = (d.month - 1) // 3 + 1
    return f"{d.year}-Q{q}"


def _upsert_metric(
    conn: Any,
    period: str,
    ticker: str,
    metric_name: str,
    value: float | None,
    unit: str,
    yoy_pct: float | None,
    qoq_pct: float | None,
    source_status: str,
    source_url: str,
    ts: str,
) -> None:
    conn.execute(
        """
        INSERT INTO hdd_storage_cycle (
            period, company_ticker, metric_name, value, unit, yoy_pct, qoq_pct,
            source_status, source_url, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(period, company_ticker, metric_name) DO UPDATE SET
            value = excluded.value,
            unit = excluded.unit,
            yoy_pct = excluded.yoy_pct,
            qoq_pct = excluded.qoq_pct,
            source_status = excluded.source_status,
            source_url = excluded.source_url,
            updated_at = excluded.updated_at
        """,
        (period, ticker, metric_name, value, unit, yoy_pct, qoq_pct, source_status, source_url, ts),
    )


def run_fetch_hdd_cycle() -> int:
    """Fetch WDC, STX, and Hyperscaler quarterly metrics from SEC EDGAR XBRL."""
    conn = get_connection()
    ts = utc_now_iso()
    headers = {"User-Agent": USER_AGENT}
    total_rows = 0

    for ticker, meta in COMPANIES.items():
        url = SEC_URL_TMPL.format(cik=meta["cik"])
        try:
            resp = requests.get(url, headers=headers, timeout=25)
            if resp.status_code != 200:
                log_provenance(
                    conn,
                    "Module 2: HDD & AI Storage",
                    f"sec_edgar_{ticker}",
                    "FAILED",
                    url,
                    0,
                    f"HTTP {resp.status_code}",
                    ts,
                )
                time.sleep(0.5)
                continue
            facts = resp.json()
        except Exception as exc:
            log_provenance(
                conn,
                "Module 2: HDD & AI Storage",
                f"sec_edgar_{ticker}",
                "FAILED",
                url,
                0,
                str(exc),
                ts,
            )
            time.sleep(0.5)
            continue

        ticker_rows = 0
        if meta["role"] == "HDD":
            rev_s = _extract_quarterly_series(facts, REVENUE_TAGS)
            gp_s = _extract_quarterly_series(facts, GROSS_PROFIT_TAGS)
            cogs_s = _extract_quarterly_series(facts, COGS_TAGS)

            q_rev: dict[str, float] = {_to_quarter_label(k): v / 1e6 for k, v in rev_s.items()}
            q_gp: dict[str, float] = {_to_quarter_label(k): v / 1e6 for k, v in gp_s.items()}
            q_cogs: dict[str, float] = {_to_quarter_label(k): v / 1e6 for k, v in cogs_s.items()}

            sorted_qs = sorted(q_rev.keys())
            for idx, q in enumerate(sorted_qs):
                rev_m = round(q_rev[q], 2)
                prev_q = sorted_qs[idx - 1] if idx > 0 else None
                yoy_q = f"{int(q[:4]) - 1}{q[4:]}"
                qoq = round((rev_m / q_rev[prev_q] - 1) * 100, 2) if prev_q and q_rev.get(prev_q) else None
                yoy = round((rev_m / q_rev[yoy_q] - 1) * 100, 2) if q_rev.get(yoy_q) else None
                _upsert_metric(conn, q, ticker, "revenue_usd_m", rev_m, "USD_M", yoy, qoq, "OK", url, ts)
                ticker_rows += 1

                gp_m = q_gp.get(q)
                if gp_m is None and q in q_cogs:
                    gp_m = rev_m - q_cogs[q]
                if gp_m is not None and rev_m > 0:
                    gm_pct = round((gp_m / rev_m) * 100, 2)
                    _upsert_metric(conn, q, ticker, "gross_margin_pct", gm_pct, "PCT", None, None, "OK", url, ts)
                    ticker_rows += 1

        else:  # HYPERSCALER CapEx
            capex_s = _extract_quarterly_series(facts, CAPEX_TAGS)
            q_capex: dict[str, float] = {_to_quarter_label(k): v / 1e6 for k, v in capex_s.items()}
            sorted_qs = sorted(q_capex.keys())
            for idx, q in enumerate(sorted_qs):
                cap_m = round(q_capex[q], 2)
                prev_q = sorted_qs[idx - 1] if idx > 0 else None
                yoy_q = f"{int(q[:4]) - 1}{q[4:]}"
                qoq = round((cap_m / q_capex[prev_q] - 1) * 100, 2) if prev_q and q_capex.get(prev_q) else None
                yoy = round((cap_m / q_capex[yoy_q] - 1) * 100, 2) if q_capex.get(yoy_q) else None
                _upsert_metric(conn, q, ticker, "capex_usd_m", cap_m, "USD_M", yoy, qoq, "OK", url, ts)
                ticker_rows += 1

        conn.commit()
        total_rows += ticker_rows
        log_provenance(
            conn,
            "Module 2: HDD & AI Storage",
            f"sec_edgar_{ticker}",
            "OK" if ticker_rows > 0 else "FAILED",
            url,
            ticker_rows,
            None if ticker_rows > 0 else "No 3-month XBRL facts found",
            ts,
        )
        time.sleep(0.4)

    # Non-XBRL earnings release metrics (Nearline EB, Avg TB/drive, Cloud HDD revenue split)
    log_provenance(
        conn,
        "Module 2: HDD & AI Storage",
        "wdc_stx_nearline_eb_tb",
        "FAILED",
        "https://www.westerndigital.com/company/investor-relations",
        0,
        "Nearline Exabytes Shipped (EB), Avg Capacity/Drive (TB), and Cloud HDD Revenue split are not in XBRL; awaiting official earnings CSV upload",
        ts,
    )
    conn.close()
    return total_rows


if __name__ == "__main__":
    n = run_fetch_hdd_cycle()
    print(f"Loaded {n} SEC EDGAR XBRL rows for WDC/STX/Hyperscalers.")
