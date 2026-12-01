r"""data_roots.py - where the skill's shared data lives (owner 1 Dec 2569: C:\ai / AI_ROOT retired).

    thstock_dir   js_config.json "thstock_dir"  = D:/data_lake/TH             other stocks' folders (peers), --root default
    sector_dir    js_config.json "sector_dir"   = D:/data_lake/etc/sectors    <Sector>\ papers + sector data files

Env THSTOCK_DIR / SECTOR_DIR override the config (WSL runs, tests). Outside Windows "D:/x" is read as /mnt/d/x.
No other guess: a missing folder is reported by missing(); snapshot.py stops and the agent asks the owner.
Note: the lake keeps its own layout (filings\ transcripts\ references\), not the old Thstock seed layout (set\ md\ report\);
files that only existed in the old layout (peer report\<T>_financials.json, sector_trend.json, data\Factsheet\) are absent
until the owner's fetch chain writes them - scripts must treat them as missing, never look elsewhere.
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
KEYS = ("thstock_dir", "sector_dir")
ENV = {"thstock_dir": "THSTOCK_DIR", "sector_dir": "SECTOR_DIR"}


def native(p):
    """'D:/data_lake/TH' -> '/mnt/d/data_lake/TH' outside Windows; unchanged on Windows or for a posix path."""
    if p and os.name != "nt" and re.match(r"^[A-Za-z]:[\\/]", p):
        return "/mnt/%s/%s" % (p[0].lower(), p[3:].replace("\\", "/"))
    return p


def config(js=None):
    if js is None:
        try:
            js = json.load(open(os.path.join(HERE, "..", "js_config.json"), encoding="utf-8"))
        except (OSError, ValueError):
            js = {}
    return js or {}


def roots(js=None, env=None):
    """-> {"thstock_dir": path or None, "sector_dir": path or None} (env first, then js_config.json)"""
    js, env = config(js), (os.environ if env is None else env)
    return {k: native(env.get(ENV[k]) or js.get(k)) or None for k in KEYS}


def missing(r=None):
    """names of roots that are unset or not a folder"""
    r = roots() if r is None else r
    return [k for k in KEYS if not (r.get(k) and os.path.isdir(r[k]))]


def available():
    return not missing()
