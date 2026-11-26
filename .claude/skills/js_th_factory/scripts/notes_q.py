r"""notes_q.py - read the balance-sheet notes the quarterly report needs straight from the LAKE notes text (Tier 1).

    python -X utf8 notes_q.py D:\data_lake\TH\RJH\filings\2026-09-30_FS_Q3-2569_notes.txt

Why a second reader: fs_notes.py (used by snapshot.py, left untouched) finds notes by numbered headings ("6. ...")
and units written "(บาท)". RJH's notes have unnumbered headings, "(หน่วย: บาท)" units, 6 aging buckets and state the
capital commitments in a sentence, not a table. This reader looks for meaning, not layout:

  receivables   the aging table after a line about "อายุหนี้ / aging" that follows the trade-receivables heading
  accrued       the accrued medical income table (SSO subtotal, high-cost / AdjRW>2 row, net)
  commitments   a 4-number table (fs_notes.parse_commitments) or, failing that, sentences that say
                "ภาระผูกพัน ... จำนวนเงิน X ล้านบาทในงบการเงินรวม (31 ธันวาคม / มีนาคม 25xx : จำนวนเงิน Y ...)" about
                construction / equipment / software (short-term leases and service contracts are left out)

Values: THB million, consolidated, (current date, prior year-end). Each carries "<file>:L<n>". Not found = None.
"""
import json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fs_notes as FN  # noqa: E402  (_cells, _nums, parse_commitments)

UNIT_RX = re.compile(r"หน่วย\s*:?\s*(พันบาท|ล้านบาท|บาท)|unit\s*:?\s*(thousand|million)?\s*baht|\((พันบาท|ล้านบาท|บาท)\)", re.I)
DIV = {"บาท": 1e6, "พันบาท": 1e3, "ล้านบาท": 1.0, "thousand": 1e3, "million": 1.0, None: 1e6}

RECV_HEAD = re.compile(r"^(?:\d+\s*\.?\s*)?ลูกหนี้การค้า(และลูกหนี้(หมุนเวียน)?อื่น)?\s*$|^(?:\d+\s*\.?\s*)?trade (and other )?(current )?receivables\s*$", re.I)
AGING_LEAD = re.compile(r"อายุหนี้|แยกตามอายุ|aging|ageing|ค้างชำระ", re.I)
ACCR_HEAD = re.compile(r"^(?:\d+\s*\.?\s*)?รายได้ค่า(บริการ)?(ทางการแพทย์|รักษาพยาบาล)?ค้างรับ\s*$|^(?:\d+\s*\.?\s*)?accrued (medical|service|hospital) (income|revenue)s?\s*$", re.I)

NOT_DUE = re.compile(r"ยังไม่ถึง|อยู่ในกำหนด|ในกำหนดชำระ|not yet due|^current", re.I)
LT3 = re.compile(r"ไม่เกิน\s*3\s*เดือน|up to 3 months|not over 3 months|less than 3 months|within 3 months", re.I)
SKIP_ROW = re.compile(r"^(รวม|หัก|สุทธิ|total|less|net)|ค่าเผื่อ|allowance|แยกตามอายุ", re.I)

CAPEX_RX = re.compile(r"ก่อสร้าง|อาคาร|เครื่องมือแพทย์|อุปกรณ์|สินทรัพย์|โปรแกรม|ซอฟต์แวร์|software|construction|equipment|capital", re.I)
NOT_CAPEX = re.compile(r"เช่าระยะสั้น|สัญญาบริการ|สถาบันการเงิน|ค้ำประกัน|short-term lease|service contract", re.I)
AMT = r"([\d,]+(?:\.\d+)?)\s*(ล้านบาท|พันบาท|บาท)"
CUR_RX = re.compile(r"จำนวนเงิน\s*" + AMT + r"\s*(?:ใน)?งบการเงินรวม")
# prior year-end = any month (December for hospitals, 31 มีนาคม for TMW - fiscal_year_end.csv)
TH_MONTH = r"(?:มกราคม|กุมภาพันธ์|มีนาคม|เมษายน|พฤษภาคม|มิถุนายน|กรกฎาคม|สิงหาคม|กันยายน|ตุลาคม|พฤศจิกายน|ธันวาคม)"
PRIOR_RX = re.compile(r"\(\s*\d{1,2}\s*" + TH_MONTH + r"\s*25\d\d\s*:\s*จำนวนเงิน\s*" + AMT + r"\s*(?:ใน)?งบการเงินรวม")


def _amt(num, unit):
    return float(num.replace(",", "")) / DIV[unit]


def _unit_near(lines, i, back=8):
    for j in range(i, max(-1, i - back), -1):
        m = UNIT_RX.search(lines[j])
        if m:
            return DIV.get(next(g for g in m.groups() if g) if any(m.groups()) else None, 1e6)
    return None


def _table_rows(lines, start, limit=60):
    """Rows of the first table at/after start: [(label, [numbers], line_no, unit_div)]."""
    rows, seen, unit = [], False, None
    for j in range(start, min(len(lines), start + limit)):
        t = lines[j].strip()
        if t.startswith("|"):
            seen = True
            unit = _unit_near(lines, j) or unit
            c = FN._cells(t)
            v = FN._nums(c)
            label = re.sub(r"\s+", " ", c[0]).strip(" -") if c else ""
            if v and label:
                rows.append((label, v, j + 1, unit or 1e6))
        elif seen and t:
            break
    return rows


def _find(lines, rx, start=0):
    for i in range(start, len(lines)):
        t = lines[i].strip()
        if t and not t.startswith("|") and rx.search(t):
            return i
    return None


def receivables(lines, label):
    h = _find(lines, RECV_HEAD)
    if h is None:
        return None
    a = None
    for i in range(h, min(len(lines), h + 80)):
        t = lines[i].strip()
        if t and not t.startswith("|") and AGING_LEAD.search(t) and i > h:
            a = i
            break
    if a is None:
        return None
    rows = _table_rows(lines, a)
    if not rows:
        return None
    out = {"buckets": [], "not_due": None, "over3": [0.0, 0.0], "allowance": None, "gross": None, "net": None,
           "src": "%s:L%d" % (label, rows[0][2])}
    for lab, v, ln, div in rows:
        if len(v) < 2:
            continue
        pair = [v[0] / div, v[1] / div]
        src = "%s:L%d" % (label, ln)
        if re.search(r"ค่าเผื่อ|allowance", lab, re.I):
            out["allowance"] = {"cur": abs(pair[0]), "prior": abs(pair[1]), "src": src}
        elif re.match(r"^(สุทธิ|net)", lab, re.I) or re.search(r"สุทธิ$", lab):
            out["net"] = {"cur": pair[0], "prior": pair[1], "src": src}
        elif re.match(r"^(รวม|total)", lab, re.I):
            out["gross"] = {"cur": pair[0], "prior": pair[1], "src": src}
        elif SKIP_ROW.search(lab):
            continue
        else:
            kind = "not_due" if NOT_DUE.search(lab) else ("lt3" if LT3.search(lab) else "over3")
            out["buckets"].append({"label": lab, "kind": kind, "cur": pair[0], "prior": pair[1], "src": src})
            if kind == "over3":
                out["over3"][0] += pair[0]
                out["over3"][1] += pair[1]
    if not out["buckets"]:
        return None
    s = sum(b["cur"] for b in out["buckets"])
    out["check"] = {"buckets_sum": s, "gross": (out["gross"] or {}).get("cur"),
                    "ok": out["gross"] is None or abs(s - out["gross"]["cur"]) < 0.05}
    out["over3"] = {"cur": out["over3"][0], "prior": out["over3"][1]}
    return out


def accrued(lines, label):
    h = _find(lines, ACCR_HEAD)
    if h is None:
        return None
    rows = _table_rows(lines, h)
    if not rows:
        return None
    out = {"rows": [], "sso_total": None, "high_cost": None, "net": None, "src": "%s:L%d" % (label, rows[0][2])}
    for lab, v, ln, div in rows:
        if len(v) < 2:
            continue
        d = {"label": lab, "cur": v[0] / div, "prior": v[1] / div, "src": "%s:L%d" % (label, ln)}
        out["rows"].append(d)
        if re.search(r"ประกันสังคม|social security", lab, re.I) and re.match(r"^(รวม|total)", lab, re.I):
            out["sso_total"] = d
        if re.search(r"ค่าใช้จ่ายสูง|AdjRW|RW\s*>?\s*2|high[- ]cost", lab, re.I):
            out["high_cost"] = d
        if re.search(r"สุทธิ|net", lab, re.I):
            out["net"] = d
    return out if out["rows"] else None


def commitments(lines, label):
    tab = FN.parse_commitments(lines, 0, len(lines), label)
    if tab:
        tab["method"] = "table"
        return tab
    items = []
    for i, ln in enumerate(lines):
        if "ภาระผูกพัน" not in ln or ln.lstrip().startswith("|") or NOT_CAPEX.search(ln) or not CAPEX_RX.search(ln):
            continue
        m = CUR_RX.search(ln)
        if not m:
            continue
        p = PRIOR_RX.search(ln)
        cur = _amt(*m.groups())
        if p:
            prior = _amt(*p.groups())
        elif re.search(r"และ(วันที่)?\s*\d{1,2}\s*" + TH_MONTH + r"\s*25\d\d", ln):
            prior = cur          # "ณ วันที่ 30 ก.ย. และวันที่ 31 ธ.ค. ... จำนวนเงิน X" = same amount on both dates
        else:
            prior = None
        items.append({"label": re.sub(r"\s+", " ", ln.strip())[:160], "cons": cur, "cons_prior": prior,
                      "src": "%s:L%d" % (label, i + 1)})
    if not items:
        return None
    return {"cons": sum(x["cons"] for x in items),
            "cons_prior": sum(x["cons_prior"] for x in items) if all(x["cons_prior"] is not None for x in items) else None,
            "items": items, "src": items[0]["src"], "method": "prose"}


def read(path, label=None):
    p = Path(path)
    lines = p.read_text(encoding="utf-8", errors="ignore").split("\n")
    label = label or p.name
    return {"file": label, "receivables": receivables(lines, label), "accrued": accrued(lines, label),
            "commitments": commitments(lines, label)}


if __name__ == "__main__":
    print(json.dumps(read(sys.argv[1]), ensure_ascii=False, indent=1))
