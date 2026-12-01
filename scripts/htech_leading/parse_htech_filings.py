"""Module 5: Parse HTECH official SET filings (statements & notes, TH + EN) from Data Lake."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from schema import LAKE_HTECH_FILINGS, get_connection, log_provenance, utc_now_iso

NUM_RE = re.compile(r"^-?\d[\d,]*(?:\.\d+)?$")


def _parse_row_nums(line: str) -> list[float]:
    """Extract numeric cell values from a markdown table row."""
    if "|" not in line:
        return []
    cells = [c.strip() for c in line.split("|")]
    nums: list[float] = []
    for c in cells:
        c_clean = c.replace(",", "").strip()
        if NUM_RE.match(c_clean):
            nums.append(float(c_clean))
    return nums


def _pick_consolidated_val(nums: list[float]) -> float:
    """Return Consolidated Current value, skipping leading Note reference number if present."""
    if len(nums) >= 5 and 1 <= nums[0] <= 80 and nums[0].is_integer():
        return nums[1]
    return nums[0]


def _parse_statements(stmt_path: Path, is_fy: bool) -> dict[str, Any]:
    """Parse 3-month (or 12-month for FY) consolidated P&L and Cash Flow CapEx/Dep."""
    text = stmt_path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()

    res: dict[str, Any] = {
        "consolidated_rev_thb": None,
        "consolidated_cogs_thb": None,
        "consolidated_gp_thb": None,
        "consolidated_gpm_pct": None,
        "sga_dist_thb": None,
        "sga_admin_thb": None,
        "sga_thb": None,
        "sga_to_sales_pct": None,
        "capex_thb": None,
        "depreciation_thb": None,
        "capex_dep_ratio": None,
    }

    in_pl_section = False
    in_target_pl = False
    in_cf = False
    capex_items = 0.0
    has_capex = False
    dep_items = 0.0
    has_dep = False

    for line in lines:
        low = line.lower()
        if "งบกำไรขาดทุน" in line or "comprehensive income" in low or "statement of income" in low:
            in_pl_section = True
            in_target_pl = False
            in_cf = False
        elif "งบแสดงการเปลี่ยนแปลงส่วนของผู้ถือหุ้น" in line or "changes in equity" in low:
            in_pl_section = False
            in_target_pl = False
            in_cf = False
        elif "งบกระแสเงินสด" in line or "cash flows" in low:
            in_pl_section = False
            in_target_pl = False
            in_cf = True

        if in_pl_section:
            if is_fy:
                if "สำหรับปี" in line or "for the year ended" in low:
                    in_target_pl = True
            else:
                if "สำหรับงวดสามเดือน" in line or "three-month period" in low:
                    in_target_pl = True
                elif (
                    "สำหรับงวดเก้าเดือน" in line
                    or "สำหรับงวดหกเดือน" in line
                    or "six-month period" in low
                    or "nine-month period" in low
                ):
                    in_target_pl = False

        if in_target_pl:
            nums = _parse_row_nums(line)
            if not nums:
                continue
            val = _pick_consolidated_val(nums)
            if (
                "รายได้จากการขายและบริการ" in line
                or "รายได้จากการขาย" in line
                or "revenue from sales" in low
                or "revenues from sales" in low
                or "sales and service" in low
            ) and res["consolidated_rev_thb"] is None:
                res["consolidated_rev_thb"] = val
            elif (
                "ต้นทุนขายและบริการ" in line
                or "ต้นทุนขาย" in line
                or "cost of sales" in low
            ) and res["consolidated_cogs_thb"] is None:
                res["consolidated_cogs_thb"] = abs(val)
            elif (
                "ต้นทุนในการจัดจำหน่าย" in line
                or "ค่าใช้จ่ายในการขาย" in line
                or "distribution costs" in low
                or "selling expenses" in low
            ) and res["sga_dist_thb"] is None:
                res["sga_dist_thb"] = abs(val)
            elif (
                "ค่าใช้จ่ายในการบริหาร" in line
                or "administrative expenses" in low
            ) and res["sga_admin_thb"] is None:
                res["sga_admin_thb"] = abs(val)

        if in_cf:
            nums = _parse_row_nums(line)
            if not nums:
                continue
            val = nums[0]
            if (
                "ค่าเสื่อมราคา" in line
                or "ค่าตัดจำหน่าย" in line
                or "depreciation" in low
                or "amortisation" in low
                or "amortization" in low
            ) and "สิทธิการใช้" not in line and "right-of-use" not in low:
                dep_items += abs(val)
                has_dep = True
            elif ("ค่าเสื่อมราคา" in line or "depreciation" in low) and (
                "อาคารและอุปกรณ์" in line or "สิทธิการใช้" in line or "property, plant" in low or "right-of-use" in low
            ):
                dep_items += abs(val)
                has_dep = True
            if (
                "เงินสดจ่ายซื้อที่ดิน" in line
                or "ซื้อที่ดิน อาคารและอุปกรณ์" in line
                or "ซื้อสินทรัพย์ไม่มีตัวตน" in line
                or "acquisition of property, plant" in low
                or "purchases of property, plant" in low
                or "purchase of property, plant" in low
                or "acquisition of intangible" in low
                or "purchases of intangible" in low
            ) and "เจ้าหนี้" not in line and "payable" not in low:
                capex_items += abs(val)
                has_capex = True

    rev = res["consolidated_rev_thb"]
    cogs = res["consolidated_cogs_thb"]
    if rev is not None and cogs is not None and rev > 0:
        gp = rev - cogs
        res["consolidated_gp_thb"] = gp
        res["consolidated_gpm_pct"] = round((gp / rev) * 100.0, 2)

    if res["sga_dist_thb"] is not None or res["sga_admin_thb"] is not None:
        sga = (res["sga_dist_thb"] or 0.0) + (res["sga_admin_thb"] or 0.0)
        res["sga_thb"] = sga
        if rev and rev > 0:
            res["sga_to_sales_pct"] = round((sga / rev) * 100.0, 2)

    if has_capex:
        res["capex_thb"] = capex_items
    if has_dep and dep_items > 0:
        res["depreciation_thb"] = dep_items
    if has_capex and has_dep and dep_items > 0:
        res["capex_dep_ratio"] = round(capex_items / dep_items, 2)

    return res


def _parse_notes(notes_path: Path, is_fy: bool) -> dict[str, Any]:
    """Parse Note 9 (Inventory breakdown) and Note 27 (Segment reporting) in TH or EN."""
    text = notes_path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()

    res: dict[str, Any] = {
        "inv_raw_materials_thb": None,
        "inv_wip_thb": None,
        "inv_finished_goods_thb": None,
        "inv_in_transit_thb": None,
        "inv_allowance_thb": None,
        "inv_net_thb": None,
        "mfg_rev_ext_thb": None,
        "mfg_rev_tot_thb": None,
        "mfg_gp_thb": None,
        "mfg_gpm_pct": None,
        "trading_rev_ext_thb": None,
        "trading_gp_thb": None,
        "trading_gpm_pct": None,
        "metalfab_rev_ext_thb": None,
        "metalfab_gp_thb": None,
        "metalfab_gpm_pct": None,
        "mastertech_np_thb": None,
        "htv_np_thb": None,
    }

    # 1. Inventory note
    in_inv = False
    for line in lines:
        low = line.lower()
        if re.search(r"\d+\.\s+(?:สินค้าคงเหลือ|inventories)", low):
            in_inv = True
            continue
        if in_inv:
            if re.search(r"^\|\s*\d+\.\s+", line) and "สินค้าคงเหลือ" not in line and "inventories" not in low:
                break
            nums = _parse_row_nums(line)
            if not nums:
                continue
            val = nums[0]
            if ("สินค้าสำเร็จรูป" in line or "finished goods" in low) and res["inv_finished_goods_thb"] is None:
                res["inv_finished_goods_thb"] = val
            elif ("สินค้าระหว่างผลิต" in line or "work in process" in low or "work-in-process" in low or "work in progress" in low) and res["inv_wip_thb"] is None:
                res["inv_wip_thb"] = val
            elif ("วัตถุดิบ" in line or "raw materials" in low) and res["inv_raw_materials_thb"] is None:
                res["inv_raw_materials_thb"] = val
            elif ("สินค้าระหว่างทาง" in line or "goods in transit" in low) and res["inv_in_transit_thb"] is None:
                res["inv_in_transit_thb"] = val
            elif ("ค่าเผื่อการลดมูลค่า" in line or "allowance for" in low) and res["inv_allowance_thb"] is None:
                res["inv_allowance_thb"] = val
            elif ("สุทธิ" in line or re.search(r"\bnet\b", low)) and res["inv_net_thb"] is None:
                res["inv_net_thb"] = val

    # 2. Segment reporting note
    in_seg = False
    in_target_seg_table = False
    for line in lines:
        low = line.lower()
        if "การเสนอข้อมูลทางการเงินจำแนกตามส่วนงาน" in line or "segment financial information" in low or "segment information" in low:
            in_seg = True
            continue
        if in_seg:
            if re.search(r"^\|\s*\d+\.\s+", line) and "ส่วนงาน" not in line and "segment" not in low:
                break
            if is_fy:
                if "สำหรับปี" in line or "for the year" in low:
                    in_target_seg_table = True
            else:
                if "สำหรับงวดสามเดือน" in line or "for the three-month" in low:
                    in_target_seg_table = True
                elif (
                    "สำหรับงวดเก้าเดือน" in line
                    or "สำหรับงวดหกเดือน" in line
                    or "six-month" in low
                    or "nine-month" in low
                    or "สินทรัพย์ส่วนงาน" in line
                    or "segmental assets" in low
                ):
                    in_target_seg_table = False

            if in_target_seg_table:
                nums = _parse_row_nums(line)
                if len(nums) >= 8:
                    if ("รายได้จากลูกค้าภายนอก" in line or "revenue from external customers" in low or "revenues from external" in low) and res["mfg_rev_ext_thb"] is None:
                        res["mfg_rev_ext_thb"] = nums[0]
                        res["trading_rev_ext_thb"] = nums[2]
                        res["metalfab_rev_ext_thb"] = nums[4]
                    elif ("รวมรายได้" in line or "total revenue" in low) and res["mfg_rev_tot_thb"] is None:
                        res["mfg_rev_tot_thb"] = nums[0]
                    elif ("กำไร(ขาดทุน)ขั้นต้น" in line or "gross profit" in low) and res["mfg_gp_thb"] is None:
                        res["mfg_gp_thb"] = nums[0]
                        res["trading_gp_thb"] = nums[2]
                        res["metalfab_gp_thb"] = nums[4]

    if res["mfg_rev_ext_thb"] and res["mfg_gp_thb"] is not None and res["mfg_rev_ext_thb"] > 0:
        res["mfg_gpm_pct"] = round((res["mfg_gp_thb"] / res["mfg_rev_ext_thb"]) * 100.0, 2)
    if res["trading_rev_ext_thb"] and res["trading_gp_thb"] is not None and res["trading_rev_ext_thb"] > 0:
        res["trading_gpm_pct"] = round((res["trading_gp_thb"] / res["trading_rev_ext_thb"]) * 100.0, 2)
    if res["metalfab_rev_ext_thb"] and res["metalfab_gp_thb"] is not None and res["metalfab_rev_ext_thb"] > 0:
        res["metalfab_gpm_pct"] = round((res["metalfab_gp_thb"] / res["metalfab_rev_ext_thb"]) * 100.0, 2)

    return res


def run_parse_htech_filings() -> int:
    """Scan LAKE_HTECH_FILINGS, parse all FS statements+notes, and upsert to SQLite."""
    conn = get_connection()
    ts = utc_now_iso()

    if not LAKE_HTECH_FILINGS.exists():
        log_provenance(
            conn,
            "Module 5: HTECH Financials",
            "htech_set_filings",
            "FAILED",
            f"file://{LAKE_HTECH_FILINGS}",
            0,
            "HTECH filings directory not found in data lake",
            ts,
        )
        conn.close()
        return 0

    stmt_files = sorted(LAKE_HTECH_FILINGS.glob("*_FS_*_statements.txt"))
    stmt_files = [p for p in stmt_files if not p.name.endswith("_en.txt")]

    count = 0
    for stmt_path in stmt_files:
        m = re.match(r"(\d{4}-\d{2}-\d{2})_FS_(Q[1-4]-\d{4}|FY-\d{4})_statements\.txt", stmt_path.name)
        if not m:
            continue
        period_end, period = m.group(1), m.group(2)
        is_fy = period.startswith("FY-")
        span_months = 12 if is_fy else 3

        notes_path = stmt_path.with_name(stmt_path.name.replace("_statements.txt", "_notes.txt"))
        stmt_data = _parse_statements(stmt_path, is_fy=is_fy)
        notes_data = _parse_notes(notes_path, is_fy=is_fy) if notes_path.exists() else {}

        merged = {**stmt_data, **notes_data}
        src_url = f"file://{stmt_path}"

        conn.execute(
            """
            INSERT INTO htech_financials_quarterly (
                period, period_end, span_months,
                consolidated_rev_thb, consolidated_gp_thb, consolidated_gpm_pct,
                mfg_rev_ext_thb, mfg_rev_tot_thb, mfg_gp_thb, mfg_gpm_pct,
                trading_rev_ext_thb, trading_gp_thb, trading_gpm_pct,
                metalfab_rev_ext_thb, metalfab_gp_thb, metalfab_gpm_pct,
                sga_thb, sga_to_sales_pct,
                inv_raw_materials_thb, inv_wip_thb, inv_finished_goods_thb,
                inv_in_transit_thb, inv_allowance_thb, inv_net_thb,
                mastertech_np_thb, htv_np_thb,
                capex_thb, depreciation_thb, capex_dep_ratio,
                source_status, source_url, updated_at
            ) VALUES (
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
            )
            ON CONFLICT(period) DO UPDATE SET
                period_end = excluded.period_end,
                span_months = excluded.span_months,
                consolidated_rev_thb = excluded.consolidated_rev_thb,
                consolidated_gp_thb = excluded.consolidated_gp_thb,
                consolidated_gpm_pct = excluded.consolidated_gpm_pct,
                mfg_rev_ext_thb = excluded.mfg_rev_ext_thb,
                mfg_rev_tot_thb = excluded.mfg_rev_tot_thb,
                mfg_gp_thb = excluded.mfg_gp_thb,
                mfg_gpm_pct = excluded.mfg_gpm_pct,
                trading_rev_ext_thb = excluded.trading_rev_ext_thb,
                trading_gp_thb = excluded.trading_gp_thb,
                trading_gpm_pct = excluded.trading_gpm_pct,
                metalfab_rev_ext_thb = excluded.metalfab_rev_ext_thb,
                metalfab_gp_thb = excluded.metalfab_gp_thb,
                metalfab_gpm_pct = excluded.metalfab_gpm_pct,
                sga_thb = excluded.sga_thb,
                sga_to_sales_pct = excluded.sga_to_sales_pct,
                inv_raw_materials_thb = excluded.inv_raw_materials_thb,
                inv_wip_thb = excluded.inv_wip_thb,
                inv_finished_goods_thb = excluded.inv_finished_goods_thb,
                inv_in_transit_thb = excluded.inv_in_transit_thb,
                inv_allowance_thb = excluded.inv_allowance_thb,
                inv_net_thb = excluded.inv_net_thb,
                mastertech_np_thb = excluded.mastertech_np_thb,
                htv_np_thb = excluded.htv_np_thb,
                capex_thb = excluded.capex_thb,
                depreciation_thb = excluded.depreciation_thb,
                capex_dep_ratio = excluded.capex_dep_ratio,
                source_status = excluded.source_status,
                source_url = excluded.source_url,
                updated_at = excluded.updated_at
            """,
            (
                period,
                period_end,
                span_months,
                merged.get("consolidated_rev_thb"),
                merged.get("consolidated_gp_thb"),
                merged.get("consolidated_gpm_pct"),
                merged.get("mfg_rev_ext_thb"),
                merged.get("mfg_rev_tot_thb"),
                merged.get("mfg_gp_thb"),
                merged.get("mfg_gpm_pct"),
                merged.get("trading_rev_ext_thb"),
                merged.get("trading_gp_thb"),
                merged.get("trading_gpm_pct"),
                merged.get("metalfab_rev_ext_thb"),
                merged.get("metalfab_gp_thb"),
                merged.get("metalfab_gpm_pct"),
                merged.get("sga_thb"),
                merged.get("sga_to_sales_pct"),
                merged.get("inv_raw_materials_thb"),
                merged.get("inv_wip_thb"),
                merged.get("inv_finished_goods_thb"),
                merged.get("inv_in_transit_thb"),
                merged.get("inv_allowance_thb"),
                merged.get("inv_net_thb"),
                merged.get("mastertech_np_thb"),
                merged.get("htv_np_thb"),
                merged.get("capex_thb"),
                merged.get("depreciation_thb"),
                merged.get("capex_dep_ratio"),
                "OK_OFFICIAL_FILE",
                src_url,
                ts,
            ),
        )
        count += 1

    conn.commit()
    log_provenance(
        conn,
        "Module 5: HTECH Financials",
        "htech_set_filings",
        "OK_OFFICIAL_FILE" if count > 0 else "FAILED",
        f"file://{LAKE_HTECH_FILINGS}",
        count,
        None if count > 0 else "No matching FS statement files found",
        ts,
    )
    log_provenance(
        conn,
        "Module 5: HTECH Financials",
        "htech_subsidiary_np",
        "FAILED",
        f"file://{LAKE_HTECH_FILINGS}",
        0,
        "Mastertech (USA) and HTV (Vietnam) net profit split not disclosed in quarterly SET notes; awaiting One-Report or official CSV upload",
        ts,
    )
    conn.close()
    return count


if __name__ == "__main__":
    n = run_parse_htech_filings()
    print(f"Parsed {n} HTECH official SET filing periods.")
