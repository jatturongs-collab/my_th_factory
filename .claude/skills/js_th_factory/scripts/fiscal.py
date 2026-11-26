r"""fiscal.py - every period / date calculation of the skill (AGENTS.md "Fiscal year", memory.md L14).

    python -X utf8 fiscal.py TMW Q2-2569          # -> period start / end, fiscal year window
    python -X utf8 fiscal.py TMW 2026-11-26       # -> which quarter that date falls in, annual cycle open?

Year-end month per stock: D:\.AI\mydata_bot\config\fiscal_year_end.csv (path from config.json); not listed = December.
PERIOD label = the company's own: BE year in which the fiscal year STARTS (owner 26 Nov 2569).
  TMW (March): FY-2568 = 1 Apr 2568 - 31 Mar 2569; Q1-2568 = Apr-Jun 2568 ... Q4-2568 = Jan-Mar 2569.
  December:    FY-2569 = 1 Jan - 31 Dec 2569 (start year = end year, so the hospital labels are unchanged).
Q4-<BE> ends on the same day as FY-<BE>; a One-Report label "<BE>" = FY-<BE>.
Scripts never assume a December year end: they call period_end / quarter_window / period_of / annual_open here.

Statement header dates (FISCAL check, preflight 11): header_dates(text) reads "ณ วันที่ / สิ้นสุดวันที่ / As at / ended
<day> <month> <year>"; header_end(text) = the date seen most often (ties -> latest). Not the first line: an .xls can
carry an old template sheet first (TMW FY-2568 statements: 31 Mar 2557 sheet before the 31 Mar 2569 one).
"""
import calendar, csv, json, re, sys
from collections import Counter
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

CONFIG = Path(r"D:\.AI\mydata_bot\config\config.json")
DEFAULT_CSV = Path(r"D:\.AI\mydata_bot\config\fiscal_year_end.csv")
BE = 543
ANNUAL_LAG_MONTHS = 4     # annual cycle opens on day 1 of the 5th month after FY end (Dec -> 1 May, as before; Mar -> 1 Aug)


# ------------------------------------------------------------------ year-end table
def csv_path():
    try:
        cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
        p = cfg.get("fiscal_year_end_csv")
        if p:
            return Path(p)
        return Path(cfg["mydata_dir"]) / "config" / "fiscal_year_end.csv"
    except (OSError, KeyError, ValueError):
        return DEFAULT_CSV


@lru_cache(maxsize=None)
def load_table(path=None):
    """{ticker: month}; lines starting with # are comments. A missing file raises (fail-closed: never guess December)."""
    p = Path(path) if path else csv_path()
    out = {}
    with p.open(encoding="utf-8") as f:
        rows = [ln for ln in f if ln.strip() and not ln.lstrip().startswith("#")]
    for r in csv.DictReader(rows):
        m = int(r["fy_end_month"])
        if not 1 <= m <= 12:
            raise ValueError("%s: bad fy_end_month %r for %s" % (p, m, r["ticker"]))
        out[r["ticker"].strip().upper()] = m
    return out


def fy_end_month(ticker, table=None):
    t = load_table() if table is None else table
    return t.get(ticker.upper(), 12)


# ------------------------------------------------------------------ month arithmetic
def _add_months(y, m, k):
    """(year, month) + k months"""
    i = y * 12 + (m - 1) + k
    return i // 12, i % 12 + 1


def _month_end(y, m):
    return date(y, m, calendar.monthrange(y, m)[1])


def fy_start_month(ticker, table=None):
    return fy_end_month(ticker, table) % 12 + 1


def fy_window(ticker, be, table=None):
    """FY-<be> -> (first day, last day). be = BE year the fiscal year starts."""
    sm = fy_start_month(ticker, table)
    start = date(be - BE, sm, 1)
    y, m = _add_months(start.year, sm, 11)
    return start, _month_end(y, m)


def quarter_window(ticker, q, be, table=None):
    """Q<q>-<be> -> (first day, last day)."""
    if q not in (1, 2, 3, 4):
        raise ValueError("quarter must be 1..4, got %r" % q)
    start, _ = fy_window(ticker, be, table)
    y, m = _add_months(start.year, start.month, 3 * (q - 1))
    ey, em = _add_months(y, m, 2)
    return date(y, m, 1), _month_end(ey, em)


# ------------------------------------------------------------------ labels
PERIOD_RX = re.compile(r"^(?:Q([1-4])-(25\d\d)|FY-(25\d\d)|(25\d\d))$")


def parse_period(label):
    """'Q2-2569' -> ('Q', 2, 2569); 'FY-2568' / '2568' -> ('FY', 4, 2568). Also '2569Q2', 'Q2/2569'."""
    s = str(label).strip().upper().replace("/", "-").replace(" ", "")
    m = re.fullmatch(r"(25\d\d)-?Q([1-4])", s)
    if m:
        return "Q", int(m.group(2)), int(m.group(1))
    m = PERIOD_RX.match(s)
    if not m:
        raise ValueError("period not understood: %r (use Q2-2569, FY-2568 or 2568)" % label)
    if m.group(1):
        return "Q", int(m.group(1)), int(m.group(2))
    return "FY", 4, int(m.group(3) or m.group(4))


def period_window(ticker, label, table=None):
    kind, q, be = parse_period(label)
    return fy_window(ticker, be, table) if kind == "FY" else quarter_window(ticker, q, be, table)


def period_end(ticker, label, table=None):
    return period_window(ticker, label, table)[1]


def period_start(ticker, label, table=None):
    return period_window(ticker, label, table)[0]


def quarter_of(ticker, d, table=None):
    """date -> (q, be) of the fiscal quarter that contains it."""
    sm = fy_start_month(ticker, table)
    k = (d.month - sm) % 12               # months since the fiscal year started
    start_y = d.year if d.month >= sm else d.year - 1
    return k // 3 + 1, start_y + BE


def period_of(ticker, d, table=None):
    q, be = quarter_of(ticker, d, table)
    return "Q%d-%d" % (q, be)


def is_period_end(ticker, d, table=None):
    q, be = quarter_of(ticker, d, table)
    return quarter_window(ticker, q, be, table)[1] == d


def shift(label, n):
    """Q-label n quarters later (n<0 earlier). FY labels shift by years."""
    kind, q, be = parse_period(label)
    if kind == "FY":
        return "FY-%d" % (be + n)
    i = be * 4 + (q - 1) + n
    return "Q%d-%d" % (i % 4 + 1, i // 4)


def prev_quarter(label):
    return shift(label, -1)


def next_quarter(label):
    return shift(label, 1)


def sort_key(label):
    """ordinal for sorting labels of ONE stock: FY-<be> sorts with Q4-<be>"""
    kind, q, be = parse_period(label)
    return be * 4 + q - 1, 1 if kind == "FY" else 0


def same_period_labels(label):
    """labels that name the same end date: Q4-2568 <-> FY-2568 <-> 2568 (One-Report)"""
    kind, q, be = parse_period(label)
    if kind == "FY" or q == 4:
        return {"Q4-%d" % be, "FY-%d" % be, "%d" % be}
    return {"Q%d-%d" % (q, be)}


# ------------------------------------------------------------------ display (memory.md L17)
TH_ABBR = ["ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.", "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค."]


def from_key(key):
    """json period key (company label, CE) -> label: 2026Q2 -> Q2-2569, FY2025 -> FY-2568, 6M2026 -> 6M-2569"""
    m = re.fullmatch(r"(\d{4})Q([1-4])", key)
    if m:
        return "Q%s-%d" % (m.group(2), int(m.group(1)) + BE)
    m = re.fullmatch(r"FY(\d{4})", key)
    if m:
        return "FY-%d" % (int(m.group(1)) + BE)
    m = re.fullmatch(r"([369])M(\d{4})", key)
    if m:
        return "%sM-%d" % (m.group(1), int(m.group(2)) + BE)
    raise ValueError("period key not understood: %r" % key)


def window(ticker, label, table=None):
    """any label incl. 6M-2569 / 9M-2569 (YTD from the fiscal year start) -> (first day, last day)"""
    m = re.fullmatch(r"([369])M-(25\d\d)", label)
    if m:
        n, be = int(m.group(1)), int(m.group(2))
        return fy_window(ticker, be, table)[0], quarter_window(ticker, n // 3, be, table)[1]
    return period_window(ticker, label, table)


def display(ticker, label, table=None):
    """'FY-2568' -> 'FY2568 (เม.ย.68–มี.ค.69)'; 'Q2-2569' -> 'Q2/2569 (ก.ค.–ก.ย.69)'; '6M-2569' -> '6M/2569 (เม.ย.–ก.ย.69)'"""
    s, e = window(ticker, label, table)
    yy = lambda d: "%02d" % ((d.year + BE) % 100)
    rng = "%s%s–%s%s" % (TH_ABBR[s.month - 1], yy(s) if s.year != e.year else "", TH_ABBR[e.month - 1], yy(e))
    head = label.replace("FY-", "FY").replace("-", "/")
    return "%s (%s)" % (head, rng)


# ------------------------------------------------------------------ annual cycle (Mode 1)
def annual_open(ticker, fy_be, table=None):
    """day the annual deep-dive for FY-<fy_be> opens: 1st day of the month ANNUAL_LAG_MONTHS+1 after FY end."""
    end = fy_window(ticker, fy_be, table)[1]
    y, m = _add_months(end.year, end.month, ANNUAL_LAG_MONTHS + 1)
    return date(y, m, 1)


def annual_fy(ticker, today, table=None):
    """FY (BE start label) whose annual cycle is open on `today` (the newest FY with annual_open <= today)."""
    be = today.year + BE
    while annual_open(ticker, be, table) > today:
        be -= 1
    return be


# ------------------------------------------------------------------ statement headers
TH_MONTHS = {"มกราคม": 1, "กุมภาพันธ์": 2, "มีนาคม": 3, "เมษายน": 4, "พฤษภาคม": 5, "มิถุนายน": 6, "กรกฎาคม": 7,
             "สิงหาคม": 8, "กันยายน": 9, "ตุลาคม": 10, "พฤศจิกายน": 11, "ธันวาคม": 12}
EN_MONTHS = {m.lower(): i for i, m in enumerate(calendar.month_name) if m}
_MON = "|".join(list(TH_MONTHS) + [m.capitalize() for m in EN_MONTHS])
HEADER_RX = re.compile(r"(?:ณ\s*วันที่|สิ้นสุด\s*วันที่|[Aa]s\s+at|[Ee]nded)\s*(\d{1,2})\s+(%s)\s+(\d{4})" % _MON)


def _to_date(day, mon, year):
    m = TH_MONTHS.get(mon) or EN_MONTHS.get(mon.lower())
    y = int(year)
    y = y - BE if y >= 2400 else y
    try:
        return date(y, m, int(day))
    except ValueError:
        return None


def header_dates(text):
    """[(date, line_no)] for every 'ณ วันที่ / สิ้นสุดวันที่ / As at / ended <d> <month> <year>' in the text."""
    out = []
    for i, line in enumerate(text.split("\n"), 1):
        for m in HEADER_RX.finditer(line):
            d = _to_date(*m.groups())
            if d:
                out.append((d, i))
    return out


def header_end(text):
    """(date, count, first line) of the statement date seen most often; ties -> latest. None when no header date."""
    found = header_dates(text)
    if not found:
        return None
    c = Counter(d for d, _ in found)
    best = max(c, key=lambda d: (c[d], d))
    return best, c[best], min(i for d, i in found if d == best)


# ------------------------------------------------------------------ cli
def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    t, x = argv[0].upper(), argv[1]
    print("%s fiscal year ends month %d (%s)" % (t, fy_end_month(t), csv_path()))
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", x):
        d = date.fromisoformat(x)
        fy = annual_fy(t, d)
        print("%s is in %s; annual cycle open for FY-%d (since %s)" % (d, period_of(t, d), fy, annual_open(t, fy)))
    else:
        s, e = period_window(t, x)
        kind, q, be = parse_period(x)
        fs, fe = fy_window(t, be)
        print("%s = %s .. %s (FY-%d = %s .. %s)" % (x, s, e, be, fs, fe))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
