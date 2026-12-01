"""CLI importer for official CSV files (MOC TRADEREPORT, FTI Auto, USCTI CTMR, ISM PMI)."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

from build_dashboard import build_all
from schema import get_connection, log_provenance, utc_now_iso


def import_csv(csv_path: Path, module_type: str) -> int:
    conn = get_connection()
    ts = utc_now_iso()
    src_url = f"file://{csv_path.resolve()}"
    count = 0

    with csv_path.open(encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if module_type == "customs":
                conn.execute(
                    """
                    INSERT INTO customs_hs_monthly (
                        period, hs_code, hs_label, flow, direction_role,
                        partner_code, partner_name, value_usd, value_thb, quantity, qty_unit,
                        source_status, source_url, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'OK_OFFICIAL_FILE', ?, ?)
                    ON CONFLICT(period, hs_code, flow, partner_code) DO UPDATE SET
                        value_usd = COALESCE(excluded.value_usd, customs_hs_monthly.value_usd),
                        value_thb = COALESCE(excluded.value_thb, customs_hs_monthly.value_thb),
                        quantity = COALESCE(excluded.quantity, customs_hs_monthly.quantity),
                        source_status = 'OK_OFFICIAL_FILE',
                        source_url = excluded.source_url,
                        updated_at = excluded.updated_at
                    """,
                    (
                        row["period"].strip(),
                        row["hs_code"].strip(),
                        row.get("hs_label", "").strip(),
                        row.get("flow", "EXPORT").strip().upper(),
                        row.get("direction_role", "FINISHED_EXPORT").strip(),
                        row.get("partner_code", "0").strip(),
                        row.get("partner_name", "World").strip(),
                        float(row["value_usd"]) if row.get("value_usd") else None,
                        float(row["value_thb"]) if row.get("value_thb") else None,
                        float(row["quantity"]) if row.get("quantity") else None,
                        row.get("qty_unit", "").strip(),
                        src_url,
                        ts,
                    ),
                )
                count += 1
            elif module_type == "us_demand":
                conn.execute(
                    """
                    INSERT INTO us_demand_indicators (
                        period, indicator_id, indicator_name, value, unit, yoy_pct, mom_pct,
                        source_status, source_url, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, 'OK_OFFICIAL_FILE', ?, ?)
                    ON CONFLICT(period, indicator_id) DO UPDATE SET
                        value = excluded.value,
                        yoy_pct = excluded.yoy_pct,
                        mom_pct = excluded.mom_pct,
                        source_status = 'OK_OFFICIAL_FILE',
                        source_url = excluded.source_url,
                        updated_at = excluded.updated_at
                    """,
                    (
                        row["period"].strip(),
                        row["indicator_id"].strip(),
                        row.get("indicator_name", row["indicator_id"]).strip(),
                        float(row["value"]) if row.get("value") else None,
                        row.get("unit", "").strip(),
                        float(row["yoy_pct"]) if row.get("yoy_pct") else None,
                        float(row["mom_pct"]) if row.get("mom_pct") else None,
                        src_url,
                        ts,
                    ),
                )
                count += 1
            elif module_type == "auto":
                conn.execute(
                    """
                    INSERT INTO thai_auto_fx (
                        period, category, metric_name, value, unit, yoy_pct,
                        source_status, source_url, updated_at
                    ) VALUES (?, 'AUTO_PRODUCTION', ?, ?, ?, ?, 'OK_OFFICIAL_FILE', ?, ?)
                    ON CONFLICT(period, category, metric_name) DO UPDATE SET
                        value = excluded.value,
                        yoy_pct = excluded.yoy_pct,
                        source_status = 'OK_OFFICIAL_FILE',
                        source_url = excluded.source_url,
                        updated_at = excluded.updated_at
                    """,
                    (
                        row["period"].strip(),
                        row["metric_name"].strip(),
                        float(row["value"]) if row.get("value") else None,
                        row.get("unit", "UNITS").strip(),
                        float(row["yoy_pct"]) if row.get("yoy_pct") else None,
                        src_url,
                        ts,
                    ),
                )
                count += 1

    conn.commit()
    log_provenance(conn, f"CLI Import ({module_type})", csv_path.name, "OK_OFFICIAL_FILE", src_url, count, None, ts)
    conn.close()
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description="Import official CSV into HTECH Leading DB")
    parser.add_argument("csv_file", type=Path)
    parser.add_argument("--type", choices=["customs", "us_demand", "auto"], required=True)
    args = parser.parse_args()
    n = import_csv(args.csv_file, args.type)
    print(f"Imported {n} rows from {args.csv_file} (OK_OFFICIAL_FILE).")
    build_all()


if __name__ == "__main__":
    main()
