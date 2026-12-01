"""Orchestrator for HTECH Leading-Indicator & Supply-Chain Data Pipeline."""
from __future__ import annotations

import argparse

from build_dashboard import build_all
from fetch_customs import run_fetch_customs
from fetch_hdd_cycle import run_fetch_hdd_cycle
from fetch_thai_auto_fx import run_fetch_thai_auto_fx
from fetch_us_macro import run_fetch_us_macro
from parse_htech_filings import run_parse_htech_filings


def main() -> None:
    parser = argparse.ArgumentParser(description="Run HTECH Leading-Indicator Pipeline")
    parser.add_argument("--skip-fetch", action="store_true", help="Rebuild dashboard from existing SQLite DB only")
    args = parser.parse_args()

    if not args.skip_fetch:
        print("[1/5] Module 5: Parsing HTECH official SET filings...")
        print(f"      -> {run_parse_htech_filings()} periods")
        print("[2/5] Module 4: Fetching USD/THB FX & probing FTI...")
        print(f"      -> {run_fetch_thai_auto_fx()} rows")
        print("[3/5] Module 1: Fetching UN Comtrade Thailand HS6 & probing TRADEREPORT...")
        print(f"      -> {run_fetch_customs()} rows")
        print("[4/5] Module 2: Fetching SEC EDGAR XBRL (WDC, STX, Hyperscalers)...")
        print(f"      -> {run_fetch_hdd_cycle()} rows")
        print("[5/5] Module 3: Fetching US Industrial Production (FRED)...")
        print(f"      -> {run_fetch_us_macro()} rows")

    print("[BUILD] Generating JSON, Markdown report, and Dark-Mode HTML Dashboard...")
    jp, mp, hp = build_all()
    print(f"Done!\n  JSON: {jp}\n  MD:   {mp}\n  HTML: {hp}")


if __name__ == "__main__":
    main()
