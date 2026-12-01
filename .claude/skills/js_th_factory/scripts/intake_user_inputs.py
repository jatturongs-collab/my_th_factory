r"""intake_user_inputs.py - Auto-copy user-provided inputs from user-input/ to lake/references/analyst_notes/

User files (optional):
  user-input/<ticker>_thesis.md      -> lake/TH/<ticker>/references/analyst_notes/
  user-input/<ticker>_Playbook.md    -> lake/TH/<ticker>/references/analyst_notes/
  user-input/<ticker>_QA.md          -> lake/TH/<ticker>/references/analyst_notes/

If files don't exist, notes them as optional (not mandatory).

Usage (called from lake_adapter.py before main lake operations):
  results = intake_user_inputs(ticker, market="TH")
  for file_type, status in results.items():
      print(f"  {file_type:20} {status}")
"""

import json
import shutil
import sys
from pathlib import Path


def intake_user_inputs(ticker, market="TH"):
    """
    Copy user-provided files from user-input/ to lake/references/analyst_notes/.
    Returns dict of {file_type: status_message}.
    """

    try:
        cfg = json.loads(Path(r"D:\.AI\mydata_bot\config\config.json").read_text(encoding="utf-8"))
    except Exception as e:
        return {"error": f"Cannot read config.json: {e}"}

    user_input_dir = Path(cfg.get("user_input_dir", ""))
    data_lake_dir = Path(cfg.get("data_lake_dir", ""))

    if not user_input_dir.exists():
        return {"user_input_dir": f"○ Not found: {user_input_dir} (optional)"}

    # Build destination: lake/TH/<TICKER>/references/analyst_notes/
    analyst_notes_dir = data_lake_dir / market / ticker.upper() / "references" / "analyst_notes"

    results = {}

    # Process each user input type
    for file_type, pattern in cfg.get("user_inputs", {}).items():
        filename = pattern.replace("<ticker>", ticker.upper())
        source = user_input_dir / filename
        dest = analyst_notes_dir / filename

        try:
            if source.exists():
                # Create destination directory if needed
                dest.parent.mkdir(parents=True, exist_ok=True)

                # Copy file (overwrite if exists)
                shutil.copy2(source, dest)
                results[file_type] = f"✓ Copied: {filename}"
            else:
                results[file_type] = f"○ Not found: {filename} (optional)"
        except Exception as e:
            results[file_type] = f"✗ Error: {filename} - {e}"

    return results


if __name__ == "__main__":
    # Test usage: python intake_user_inputs.py HTECH
    if len(sys.argv) < 2:
        print("Usage: python intake_user_inputs.py <TICKER> [--market TH]")
        sys.exit(1)

    ticker = sys.argv[1]
    market = "TH"
    if "--market" in sys.argv:
        market = sys.argv[sys.argv.index("--market") + 1]

    results = intake_user_inputs(ticker, market)
    print(f"\n{ticker} User Inputs — Intake")
    for file_type, status in results.items():
        print(f"  {file_type:20} {status}")
