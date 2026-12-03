"""notes_extra.py - balance items a factory prints only in its notes (owner 3 Dec 2569, TRT tearsheet).

cust_adv = "เงินรับล่วงหน้าค่าสินค้าและบริการ" (customer advances). TRT's statement row is a sub-line with no figure
("หนี้สินหมุนเวียนอื่น - เงินรับล่วงหน้า... 4"); the figure is in the other-current-liabilities note of each period.
Rule: each period's own notes file, first figure on the row = consolidated, current period (baht -> THB million).
apply() adds C|cust_adv|<key> to fin in memory only when financials.json has none; src = notes file:line.
"""
import re
from pathlib import Path

ROWS = {"cust_adv": "เงินรับล่วงหน้าค่าสินค้าและบริการ"}
NAME_RX = re.compile(r"^\d{4}-\d{2}-\d{2}_FS_(Q[1-4]|FY)-(\d{4})_notes\.txt$")
NUM_RX = re.compile(r"^-?[\d,]+\.\d+$")
BE = 543


def key_of(name):
    """2026-09-30_FS_Q3-2569_notes.txt -> 2026Q3; ..._FY-2568_notes.txt -> FY2025 (company label, CE)"""
    m = NAME_RX.match(name)
    if not m:
        return None
    y = int(m.group(2)) - BE
    return "FY%d" % y if m.group(1) == "FY" else "%dQ%s" % (y, m.group(1)[1])


def first_figure(line):
    for cell in line.split("|")[2:]:
        c = cell.strip()
        if NUM_RX.match(c):
            return float(c.replace(",", ""))
    return None


def build(filings_dir):
    """{item: {key: (THB million, 'file:Lnn')}}"""
    out = {k: {} for k in ROWS}
    for p in sorted(Path(filings_dir).glob("*_FS_*_notes.txt")):
        key = key_of(p.name)
        if key is None:
            continue
        lines = p.read_text(encoding="utf-8").splitlines()
        for item, label in ROWS.items():
            for i, ln in enumerate(lines, 1):
                if ln.lstrip("| ").startswith(label):
                    v = first_figure(ln)
                    if v is not None:
                        out[item][key] = (round(v / 1e6, 6), "%s:L%d" % (p.name, i))
                        break
    return out


def apply(fin, filings_dir, warn=print):
    facts = fin.setdefault("facts", {})
    added = 0
    for item, per in build(filings_dir).items():
        if any(k.split("|")[1] == item for k in facts):
            continue                                   # financials.json has it: the extractor wins
        for key, (v, src) in per.items():
            facts["C|%s|%s" % (item, key)] = {"v": v, "src": src + " (notes_extra)"}
            added += 1
    if added:
        warn("notes_extra: %d figures from notes (cust_adv) — not in financials.json" % added)
    return added
