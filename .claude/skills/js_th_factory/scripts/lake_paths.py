r"""lake_paths.py - the one place the hospital scripts get data-lake paths from (owner decision 2026-11-25: lake first,
the skill reads AND writes its sector data in the lake; nothing is read from <AI_ROOT>\data\sector any more).

  lake_dir(T)           D:\data_lake\TH\<T>\                       (config: mydata_bot\config\config.json data_lake_dir)
  sector_dir(S)         D:\data_lake\etc\sectors\<S>\              papers (bot) + the skill's sector data files
  broker_cards(folder)  *_BROKER_*.card.md in a lake folder, as paper-index entries (date, broker, title, path, ...)
"""
import json, os, re
from pathlib import Path

_CFG = Path(r"D:\.AI\mydata_bot\config\config.json")
if not _CFG.is_file():                                       # WSL
    _CFG = Path("/mnt/d/.AI/mydata_bot/config/config.json")
CFG = json.loads(_CFG.read_text(encoding="utf-8"))
_lake = CFG["data_lake_dir"]
if os.name != "nt" and re.match(r"^[A-Za-z]:", _lake):    # D:/data_lake -> /mnt/d/data_lake
    _lake = "/mnt/%s%s" % (_lake[0].lower(), _lake[2:])
LAKE = Path(_lake)
DEFAULT_SECTOR = "Hospital"

# sector data files the skill writes/reads in sector_dir() (not papers)
SECTOR_DATA = ("sector_trend.json", "sector_trend.md", "sector_analysis_*.md", "sector_analysis_*.html", "industry_notes.md",
               "payor_events.json", "hospital_subsidiaries.json", "hospital_subsidiaries.md", "juristic_ids.json",
               "sector_groups.json")


def lake_dir(t, market="TH"):
    return LAKE / market / t.upper()


def sector_dir(sector=DEFAULT_SECTOR):
    return LAKE / "etc" / "sectors" / sector


CARD = re.compile(r"^(\d{4}-\d{2}-\d{2})_BROKER_([A-Za-z0-9]+)_?(.*)\.card$")


def broker_cards(folder, ticker=None):
    """Lake broker cards (fetch_broker / add_item) as entries shaped like the old paper/_pack/index.json:
    {date, broker, title, kind, status, card, path, card_chars, ticker, source: 'lake'}."""
    folder = Path(folder)
    out = []
    for p in sorted(folder.glob("*_BROKER_*.card.md")) if folder.is_dir() else []:
        m = CARD.match(p.name[:-3])
        if not m:
            continue
        out.append({"date": m.group(1), "broker": m.group(2), "title": (m.group(3) or "").replace("-", " ").replace("_", " "),
                    "kind": "lake", "status": "ok", "card": p.name, "path": str(p), "card_chars": p.stat().st_size,
                    "ticker": ticker, "source": "lake", "file": p.name[:-len(".card.md")]})
    return out
