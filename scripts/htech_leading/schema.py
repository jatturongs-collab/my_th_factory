"""SQLite schema and provenance helpers for HTECH Leading Indicator Pipeline."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
LAKE_HTECH_FILINGS = Path("/mnt/d/data_lake/TH/HTECH/filings")
WORK_DIR = PROJECT_ROOT / "work" / "HTECH" / "leading"
REPORTS_DIR = LAKE_HTECH_FILINGS.parent / "references" / "leading"   # Tier 3 context, not a report (owner 1 Dec 2569)
DB_PATH = WORK_DIR / "htech_leading.db"

USER_AGENT = "MyData-research-bot/1.0 (personal stock research; polite, rate-limited)"


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def get_connection(db_path: Path = DB_PATH) -> sqlite3.Connection:
    """Open SQLite connection with row_factory and ensure schema exists."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    init_schema(conn)
    return conn


def init_schema(conn: sqlite3.Connection) -> None:
    """Create all 6 tables with mandatory row-level provenance columns."""
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS customs_hs_monthly (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            period TEXT NOT NULL,              -- YYYY-MM
            hs_code TEXT NOT NULL,             -- e.g. 820770, 847170
            hs_label TEXT,
            flow TEXT NOT NULL,                -- EXPORT or IMPORT
            direction_role TEXT NOT NULL,      -- FINISHED_EXPORT, RAW_MATERIAL_IMPORT, HDD_PROXY
            partner_code TEXT NOT NULL,        -- 0=World, 842=USA, 608=PHL, 704=VNM, 702=SGP, 458=MYS
            partner_name TEXT NOT NULL,
            value_usd REAL,
            value_thb REAL,
            quantity REAL,
            qty_unit TEXT,
            source_status TEXT NOT NULL,       -- OK, OK_OFFICIAL_FILE, FAILED
            source_url TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE(period, hs_code, flow, partner_code)
        );

        CREATE TABLE IF NOT EXISTS hdd_storage_cycle (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            period TEXT NOT NULL,              -- YYYY-MM or YYYY-Qn
            company_ticker TEXT NOT NULL,      -- WDC, STX, MSFT, META, GOOGL, AMZN
            metric_name TEXT NOT NULL,         -- revenue_usd_m, gross_margin_pct, capex_usd_m, nearline_eb, avg_tb_drive
            value REAL,
            unit TEXT,
            yoy_pct REAL,
            qoq_pct REAL,
            source_status TEXT NOT NULL,
            source_url TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE(period, company_ticker, metric_name)
        );

        CREATE TABLE IF NOT EXISTS us_demand_indicators (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            period TEXT NOT NULL,              -- YYYY-MM
            indicator_id TEXT NOT NULL,        -- IPG3364S, IPMAN, IPG213111S, USCTI_CTMR, ISM_PMI
            indicator_name TEXT NOT NULL,
            value REAL,
            unit TEXT,
            yoy_pct REAL,
            mom_pct REAL,
            source_status TEXT NOT NULL,
            source_url TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE(period, indicator_id)
        );

        CREATE TABLE IF NOT EXISTS thai_auto_fx (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            period TEXT NOT NULL,              -- YYYY-MM or YYYY-MM-DD
            category TEXT NOT NULL,            -- FX or AUTO_PRODUCTION
            metric_name TEXT NOT NULL,         -- usd_thb_avg, usd_thb_spot, passenger_ice, pickup_1ton, etc.
            value REAL,
            unit TEXT,
            yoy_pct REAL,
            source_status TEXT NOT NULL,
            source_url TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE(period, category, metric_name)
        );

        CREATE TABLE IF NOT EXISTS htech_financials_quarterly (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            period TEXT NOT NULL UNIQUE,       -- e.g. Q3-2569, FY-2568
            period_end TEXT NOT NULL,          -- YYYY-MM-DD
            span_months INTEGER NOT NULL,      -- 3 for quarter, 12 for FY
            consolidated_rev_thb REAL,
            consolidated_gp_thb REAL,
            consolidated_gpm_pct REAL,
            mfg_rev_ext_thb REAL,
            mfg_rev_tot_thb REAL,
            mfg_gp_thb REAL,
            mfg_gpm_pct REAL,
            trading_rev_ext_thb REAL,
            trading_gp_thb REAL,
            trading_gpm_pct REAL,
            metalfab_rev_ext_thb REAL,
            metalfab_gp_thb REAL,
            metalfab_gpm_pct REAL,
            sga_thb REAL,
            sga_to_sales_pct REAL,
            inv_raw_materials_thb REAL,
            inv_wip_thb REAL,
            inv_finished_goods_thb REAL,
            inv_in_transit_thb REAL,
            inv_allowance_thb REAL,
            inv_net_thb REAL,
            mastertech_np_thb REAL,
            htv_np_thb REAL,
            capex_thb REAL,
            depreciation_thb REAL,
            capex_dep_ratio REAL,
            source_status TEXT NOT NULL,
            source_url TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS provenance_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            module TEXT NOT NULL,
            indicator_key TEXT NOT NULL UNIQUE,
            source_status TEXT NOT NULL,
            source_url TEXT NOT NULL,
            records_loaded INTEGER NOT NULL DEFAULT 0,
            error_message TEXT,
            updated_at TEXT NOT NULL
        );
        """
    )
    conn.commit()


def log_provenance(
    conn: sqlite3.Connection,
    module: str,
    indicator_key: str,
    source_status: str,
    source_url: str,
    records_loaded: int,
    error_message: str | None = None,
    updated_at: str | None = None,
) -> None:
    """Upsert a provenance audit log record."""
    ts = updated_at or utc_now_iso()
    conn.execute(
        """
        INSERT INTO provenance_log (module, indicator_key, source_status, source_url, records_loaded, error_message, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(indicator_key) DO UPDATE SET
            module = excluded.module,
            source_status = excluded.source_status,
            source_url = excluded.source_url,
            records_loaded = excluded.records_loaded,
            error_message = excluded.error_message,
            updated_at = excluded.updated_at
        """,
        (module, indicator_key, source_status, source_url, records_loaded, error_message, ts),
    )
    conn.commit()
