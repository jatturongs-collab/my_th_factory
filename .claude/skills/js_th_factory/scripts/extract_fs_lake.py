r"""extract_fs_lake.py - statement figures straight from the lake FS .txt files, one period per file (phase 3a).

    python -X utf8 extract_fs_lake.py TMW                       # -> work\TMW\report\TMW_financials.json + coverage
    python -X utf8 extract_fs_lake.py TMW --dump-labels          # rows with numbers that no key matched
    python -X utf8 extract_fs_lake.py TMW -o out.json --lake D:\data_lake\TH\TMW

Why a new extractor (owner 26 Nov 2569): the hospital extract_financials.py reads SET-folder dumps named by calendar
year and the Thstock seed, so for a March year end it filed 31 Mar statements as Q1, invented 2027Q2 and mixed in the
2556 template sheet (memory.md L14, L15). This one reads only D:\data_lake\TH\<T>\filings\*_FS_<PERIOD>_statements.txt
(names already checked by preflight 11 FISCAL), Thai first (lake_adapter.is_english / thai_sub, L16).

Rules
  - A statement block = a title row (งบฐานะการเงิน / งบกำไรขาดทุน / งบกระแสเงินสด) followed within 4 rows by its date row
    ("ณ วันที่ ..." / "สำหรับงวดสาม|หก|เก้าเดือน / ปี สิ้นสุดวันที่ ..."). A block counts only when that date is the file's
    period end (fiscal.py) - template / working sheets with other or split dates are ignored (L15).
  - Columns: the first value = the file's period, the second = the comparative. Leading note references
    (e.g. '2', '20.3', '17, 20') and a stray 0 between the two values are dropped; a row that still has > 2 values is
    flagged AMBIGUOUS and skipped. Unit row '(หน่วย: บาท / พันบาท / ล้านบาท)' -> THB million (EPS stays THB).
  - Period keys = the company's own label (owner 26 Nov 2569): Q2-2569 -> 2026Q2, FY-2568 -> FY2025, 6M-2569 -> 6M2026.
    Balance at a fiscal year end -> FY key. Comparative balance = previous fiscal year end; comparative flow = same
    duration one year earlier.
  - Original filing (current column) beats a comparative; a different comparative value is flagged RESTATED?.
  - Quarter flows: 3M as filed; otherwise derived (Q2 = 6M - Q1, Q3 = 9M - 6M, Q4 = FY - 9M), src says so.
  - Single-entity companies (TMW: company-only statements) are written as entity C (owner 26 Nov 2569).
  - core_np = np - (FX gain + fire items) x (1 - ETR): MD&A FX level when stated (mda_fx.py), else cash-flow unrealised FX (owner 26 Nov 2569).
Output schema = extract_financials.py ("C|<key>|<period>": {v, src}), plus "fiscal" and "tieout".
"""
import argparse, json, re, sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fiscal  # noqa: E402
import lake_adapter as la  # noqa: E402

JS = json.loads((HERE.parent / "js_config.json").read_text(encoding="utf-8"))
WORK = Path(JS["work_root"])

# ------------------------------------------------------------------ labels (anchored at start, case-insensitive)
# Order matters inside a statement: the first key whose pattern matches wins.
LABELS = {
    "IS": [
        ("rev_sales", [r"รายได้จากสัญญาที่ทำกับลูกค้า", r"รายได้จากการขาย", r"ขายสุทธิ", r"revenues? from contracts? with customers?",
                       r"sales?( revenues?)?$", r"revenues? from sales",
                       r"sales and services? income"]),
        # exact label only: UTP puts 'รายได้อื่น' as an empty heading over sub-items (fire compensation, อื่นๆ) and an
        # unlabelled subtotal - a prefix match glued the heading to the first sub-item (L28)
        ("other_income", [r"รายได้อื่น\s*(-\s*สุทธิ)?\s*$", r"รวมรายได้อื่น\s*$", r"other income\s*(,?\s*net)?\s*$", r"total other income"]),
        # TRT: three operating revenue lines (sales / services / construction contracts) and their own cost lines (owner
        # decides how the workbook shows them; the extractor keeps each line and ties them to the totals)
        ("rev_service", [r"รายได้จากการให้บริการ\s*$", r"(revenues? from )?services?( revenues?| income)?\s*$"]),
        ("rev_contract", [r"รายได้ตามสัญญาก่อสร้าง\s*$", r"(revenues? from )?construction contracts?\s*$"]),
        ("div_inc_is", [r"เงินปันผลรับ\s*$", r"dividend income\s*$"]),
        ("fin_inc", [r"รายได้ทางการเงิน", r"ดอกเบี้ยรับ", r"finance income", r"interest income"]),
        ("total_rev", [r"รวมรายได้\s*$", r"total revenues?\s*$"]),
        ("cogs", [r"ต้นทุนขาย", r"ต้นทุนการขาย", r"cost of (sales|goods sold)"]),
        ("cogs_service", [r"ต้นทุนการให้บริการ\s*$", r"cost of services?\s*$"]),
        ("cost_contract", [r"ต้นทุนตามสัญญาก่อสร้าง\s*$", r"cost of construction contracts?\s*$"]),
        ("fv_loss", [r"ขาดทุนจากการวัดมูลค่ายุติธรรมของสินทรัพย์ทางการเงิน\s*$"]),
        ("selling", [r"ค่าใช้จ่ายในการขาย", r"(ต้นทุน|ค่าใช้จ่าย)ในการจัดจำหน่าย", r"selling (and distribution )?expenses?", r"distribution costs?"]),
        ("admin", [r"ค่าใช้จ่ายในการบริหาร", r"administrative expenses?"]),
        # HTECH: FX gain in the revenue section and FX loss in the expense section, two rows (fx_gl = gain - loss)
        ("fx_gain", [r"กำไรจากอัตราแลกเปลี่ยน\s*$", r"gains? on exchange( rates?)?\s*$",
                     r"กำไร\s*\(ขาดทุน\)\s*จากอัตราแลกเปลี่ยน\s*$", r"gain \(loss\) on exchange rates?\s*$"]),
        ("fx_loss", [r"ขาดทุนจากอัตราแลกเปลี่ยน\s*$", r"loss(es)? on exchange( rates?)?\s*$"]),
        ("fx_gl", [r"(กำไร|ขาดทุน|\(กำไร\)|กำไร\s*\(ขาดทุน\)).*อัตราแลกเปลี่ยน", r"(gains?|loss(es)?).*exchange"]),
        ("other_exp", [r"ค่าใช้จ่ายอื่น", r"other expenses?"]),
        # UTP fire: loss FY-2565 inside operating profit, insurance compensation FY-2566 a sub-item of 'รายได้อื่น'
        # (still inside its unlabelled subtotal) - own keys so the workbook shows them as one row apart (L28)
        # TOG OP1 fire (19 Apr 2569, note 20): write-off of damaged assets + insurance compensation (owner 1 Dec 2569: fire_gl, outside core)
        ("fire_loss", [r"ผลเสียหายจาก(ไฟไหม้|เพลิงไหม้)", r"ขาดทุนจากการตัดจำหน่ายสินทรัพย์ที่เสียหาย",
                       r"loss on write-?off of damaged assets"]),
        ("fire_comp", [r"เงินชดเชยความเสียหายจาก(ไฟไหม้|เพลิงไหม้)", r"รายได้ค่าสินไหมทดแทนจากประกันภัย",
                       r"insurance compensation income"]),
        # HTECH FY-2568: goodwill impairment inside operating profit - own key, flagged as a possible one-off for the owner
        ("impairment", [r"ขาดทุนจากการด้อยค่า(ของ)?ค่าความนิยม", r"impairment loss on goodwill"]),
        # TRT 2564-2566: asset impairment sub-item under 'ค่าใช้จ่ายอื่น' (stays in core profit; not goodwill)
        ("impair_asset", [r"ขาดทุนจากการด้อยค่า(ของ)?สินทรัพย์"]),
        ("total_exp", [r"รวมค่าใช้จ่าย", r"total expenses?"]),
        ("op_profit", [r"กำไร(ขาดทุน)?\s*จาก(กิจกรรม)?(การ)?ดำเนินงาน",
                       # HTECH: literal '(ขาดทุน)'; English files call operating profit 'from continuing operations'
                       r"กำไร\s*\(ขาดทุน\)\s*จาก(กิจกรรม)?(การ)?ดำเนินงาน", r"profit \(loss\) from continuing operations", r"profit \(loss\) from operat",r"(profit|income) from operat", r"operating profit"]),
        ("fin_cost", [r"ต้นทุนทางการเงิน", r"finance costs?"]),
        # TRT: between operating profit and PBT, as printed (+ gain / - loss); the impairment label spans two rows
        ("deriv_gl", [r"(ผล)?(กำไร|ขาดทุน)\s*(\((กำไร|ขาดทุน)\))?\s*จากการเปลี่ยนแปลงมูลค่ายุติธรรม(ของ)?ตราสารอนุพันธ์"]),
        ("ecl_ifrs9", [r"กลับรายการผลขาดทุนจากการด้อยค่า.*ฉบับที่\s*9"]),
        # TOG: share of associates between operating profit and PBT (workbook row 'assoc'); not the OCI share further down
        ("share_assoc", [r"ส่วนแบ่ง(?!.*เบ็ดเสร็จ).*(กำไร|ขาดทุน).*บริษัทร่วม", r"share of (profit|loss)( \((profit|loss)\))? from investments? in associate"]),
        ("pbt", [r"กำไร(ขาดทุน)?\s*ก่อน(ค่าใช้จ่าย)?ภาษีเงินได้", r"กำไร\s*\(ขาดทุน\)\s*ก่อน(ค่าใช้จ่าย)?ภาษีเงินได้",
                 r"profit \(loss\) before (corporate )?(income )?tax", r"profit before (income )?tax"]),
        # UTP '(ค่าใช้จ่าย) รายได้ภาษีเงินได้' must match before the OCI 'ภาษีเงินได้' row further down (L28)
        ("tax", [r"\(?(ค่าใช้จ่าย|รายได้)\)?\s*\(?(ค่าใช้จ่าย|รายได้)?\)?\s*ภาษีเงินได้\s*$", r"ภาษีเงินได้\s*$",
                 r"(income )?tax (expenses?|income)\s*$", r"income tax\s*$", r"income tax (revenue|income)\s*\(expenses?\)\s*$"]),
        ("np", [r"กำไร(ขาดทุน)?\s*สำหรับ(งวด|ปี)\s*$", r"กำไร\s*(\(ขาดทุน\))?\s*(สุทธิ)?\s*สำหรับ(งวด|ปี)\s*$",
                r"profit \(loss\) for the (period|preriod|year)\s*$", r"(net )?profit for the (period|year)\s*$"]),
        ("total_ci", [r"กำไร(ขาดทุน)?เบ็ดเสร็จรวมสำหรับ", r"total comprehensive income"]),
        # group filers (HTECH): profit split under 'การแบ่งปันกำไร' - first occurrence = profit, not comprehensive income
        ("np_owners", [r"ส่วนที่เป็นของบริษัทใหญ่", r"(owners|equity holders) of the (parent|company)"]),
        ("np_nci", [r"ส่วนที่เป็นของส่วนได้เสียที่ไม่มีอำนาจควบคุม", r"non-controlling interests?"]),
        ("eps", [r"กำไร(ขาดทุน)?\s*สำหรับ(งวด|ปี)\s*\(บาท\)", r"กำไร\s*\(ขาดทุน\)\s*ต่อหุ้นขั้นพื้นฐาน", r"earnings per share \(unit", r"กำไรต่อหุ้นขั้นพื้นฐาน\s*\(หน่วย", r"กำไรต่อหุ้นขั้นพื้นฐาน\s*(\(บาท\))?\s*$", r"basic earnings per share \(baht\)", r"basic earnings per share\s*$"]),
    ],
    "BS": [
        ("cash", [r"เงินสดและรายการเทียบเท่าเงินสด", r"cash and cash equivalents"]),
        ("st_invest", [r"สินทรัพย์ทางการเงินหมุนเวียนอื่น", r"เงินลงทุนชั่วคราว", r"เงินฝากประจำ", r"other current financial assets",
                       r"short-term investments?", r"temporary investments?"]),
        ("receivables", [r"ลูกหนี้การค้า", r"trade (accounts )?(and other )?receivables?", r"trade and other current receivables"]),
        ("inventory", [r"สินค้าคงเหลือ", r"inventories"]),
        ("total_ca", [r"รวมสินทรัพย์หมุนเวียน", r"total current assets"]),
        ("ppe", [r"ที่ดิน\s*อาคาร\s*และอุปกรณ์", r"property,? plant and equipment"]),
        ("rou", [r"สินทรัพย์สิทธิการใช้", r"right[- ]of[- ]use"]),
        ("intangibles", [r"สินทรัพย์ไม่มีตัวตน", r"intangible assets?"]),
        ("mold_deferred", [r"ค่าแม่พิมพ์การผลิตรอตัดจ่าย", r"deferred (production )?mou?lds?"]),
        ("total_nca", [r"รวมสินทรัพย์ไม่หมุนเวียน", r"total non-current assets"]),
        ("total_assets", [r"รวมสินทรัพย์\s*$", r"total assets\s*$"]),
        ("payables", [r"เจ้าหนี้การค้า", r"trade (accounts )?(and other )?(current )?payables?"]),
        ("st_debt", [r"เงินเบิกเกินบัญชี", r"เงินกู้ยืมระยะสั้น", r"short-term (?!loans? to)(loans?|borrowings?)", r"bank overdrafts?"]),  # TOG: '... loans to related party' = an asset
        ("lease_cur", [r"ส่วนของหนี้สินตามสัญญาเช่าที่ถึง"]),           # HTECH: two-line label (heading row + 'กำหนดชำระภายในหนึ่งปี')
        ("lease_lt", [r"หนี้สินตามสัญญาเช่า\s*-?\s*สุทธิจาก", r"lease liabilities\s*(,|-)?\s*net of current", r"หนี้สินตามสัญญาเช่า\s*$", r"lease liabilities\s*$"]),
        ("lease_cur", [r"หนี้สินตามสัญญาเช่า\s*-?\s*ส่วนที่ถึงกำหนด", r"current portion of lease"]),
        ("lt_debt_cur", [r"เงินกู้ยืมระยะยาว(?!.*สุทธิจาก).*ส่วนที่ถึงกำหนด",  # TOG: '... - สุทธิจากส่วนที่ถึงกำหนด' = the long-term part
                          r"current portion of long-term (?!loans? to)", r"ส่วนของหนี้สินระยะยาวที่ถึง",
                          r"ส่วนของเงินกู้ยืมระยะยาว(จากธนาคาร)?ที่ถึงกำหนด"]),   # TOG Q3-2569 Thai: two-line label
        ("lt_debt", [r"เงินกู้ยืมระยะยาว", r"long-term (?!loans? to)(loans?|borrowings?)"]),
        ("total_cl", [r"รวมหนี้สินหมุนเวียน", r"total current liabilities"]),
        ("total_ncl", [r"รวมหนี้สินไม่หมุนเวียน", r"total non-current liabilities"]),
        ("total_liab", [r"รวมหนี้สิน\s*$", r"total liabilities\s*$"]),
        ("retained_unapp", [r"ยังไม่ได้จัดสรร", r"unappropriated"]),
        ("equity_owners", [r"รวมส่วนของผู้ถือหุ้นบริษัทใหญ่", r"total (shareholders'? )?equity attributable"]),
        ("equity_nci", [r"ส่วนได้เสียที่ไม่มีอำนาจควบคุม\s*$", r"non-controlling interests?\s*$"]),
        ("total_equity", [r"รวมส่วนของผู้ถือหุ้น\s*$", r"total (shareholders'? )?equity\s*$"]),
        ("total_le", [r"รวมหนี้สินและส่วนของผู้ถือหุ้น", r"total liabilities and (shareholders'? )?equity"]),
    ],
    "CF": [
        ("cf_pbt", [r"กำไร(ขาดทุน)?\s*ก่อน(ค่าใช้จ่าย)?ภาษี", r"กำไร\s*\(ขาดทุน\)\s*ก่อน(ค่าใช้จ่าย)?ภาษี",
                    r"profit \(loss\) before (corporate )?(income )?tax", r"profit before (income )?tax"]),
        ("cf_da", [r"ค่าเสื่อมราคา", r"depreciation"]),
        ("cf_fx_unreal", [r"(กำไร|ขาดทุน|\(กำไร\)).*อัตราแลกเปลี่ยน.*ยังไม่เกิดขึ้น", r"unreali[sz]ed.*exchange"]),
        ("cfo", [r"(กระแส)?เงินสดสุทธิ\s*(ได้มาจาก|จาก|ใช้ไปใน|\(?ใช้ไปใน\)?)?\s*\(?(ใช้ไปใน)?\)?\s*กิจกรรมดำเนินงาน",
                 r"net cash (flows? )?(from|provided by|generated from|\(used in\)) operating",
                 r"เงินสดสุทธิ\s*ได้มา\s*\(ใช้ไป\)\s*(จาก|ใน)\s*กิจกรรมดำเนินงาน", r"net cash flows? from \(used in\) operating", r"net cash from \(used in\) operating"]),
        ("capex_ppe", [r"เงินสดจ่าย(ใน)?(การ)?ซื้อ\s*ที่ดิน\s*อาคาร", r"ซื้อที่ดิน\s*อาคาร",
                       r"(เงินสด)?จ่าย(ซื้อ|ใน(การ)?ซื้อ)\s*สินทรัพย์ถาวร", r"(acquisition|purchase)s? of (property|plant)",
                       r"cash paid for fixed assets? acquisition", r"cash paid for (the )?purchases? of property"]),
        ("capex_intang", [r"เงินสดจ่าย(ใน)?(การ)?ซื้อ\s*สินทรัพย์ไม่มีตัวตน", r"(acquisition|purchase)s? of intangible", r"cash paid for intangible assets? acquisition",
                      r"cash paid for (the )?purchases? of intangible"]),
        ("capex_mold", [r"ค่าแม่พิมพ์การผลิตรอตัดจ่าย", r"deferred (production )?mou?ld"]),
        ("cfi", [r"(กระแส)?เงินสดสุทธิ.*กิจกรรมลงทุน", r"net cash.*investing", r"cash flows? (from \(used in\)|used in) investing"]),
        ("div_nci", [r"เงินปันผลจ่าย(จาก|โดย)?บริษัทย่อย", r"dividends? paid (by|from) subsidiar"]),
        ("div_paid", [r"เงินปันผลจ่าย", r"จ่ายเงินปันผล", r"dividends? paid"]),
        ("cff", [r"(กระแส)?เงินสดสุทธิ.*กิจกรรมจัดหาเงิน", r"net cash.*financing", r"cash flows? (from \(used in\)|used in) financing"]),
        ("capex_payable", [r"เจ้าหนี้จากการซื้อ(สินทรัพย์|ที่ดิน)", r"payables? (for|from) (the )?(purchase|acquisition)"]),
    ],
}
COMPILED = {st: [(k, [re.compile(p, re.I) for p in ps]) for k, ps in rows] for st, rows in LABELS.items()}
FLOW = {"IS", "CF"}
NO_SCALE = {"eps"}
CASH_PAYMENTS = {"capex_ppe", "capex_intang", "capex_mold", "div_paid", "div_nci"}   # YTD can only grow (L32)
ZERO_IF_ABSENT = {"deriv_gl", "ecl_ifrs9", "rev_contract", "cost_contract", "fv_loss", "div_inc_is", "other_exp", "fire_loss", "fire_comp", "impairment", "impair_asset", "fx_gain", "fx_loss", "div_paid"}  # FX: TOG FY-2567 (L41); one-off rows that appear only in the period they happen (L28)

TITLE = [("BS", re.compile(r"^งบ(แสดง)?ฐานะการเงิน|^statements? of financial position", re.I)),
         ("IS", re.compile(r"^งบกำไรขาดทุน|^statements? of (comprehensive )?income|^statements? of profit", re.I)),
         ("CF", re.compile(r"^งบกระแสเงินสด|^statements? of cash flows?", re.I)),
         ("EQ", re.compile(r"^งบ(แสดง)?การเปลี่ยนแปลง|^statements? of changes", re.I))]
DUR_RX = [(3, re.compile(r"สาม\s*เดือน|three[- ]month", re.I)), (6, re.compile(r"หก\s*เดือน|six[- ]month", re.I)),
          (9, re.compile(r"เก้า\s*เดือน|nine[- ]month", re.I)), (12, re.compile(r"สำหรับ\s*ปี|for the years?", re.I))]
UNIT_RX = re.compile(r"(หน่วย|unit)\s*:?\s*(ล้านบาท|พันบาท|บาท|million baht|thousand baht|baht)", re.I)
UNIT_SCALE = {"ล้านบาท": 1.0, "million baht": 1.0, "พันบาท": 1e-3, "thousand baht": 1e-3, "บาท": 1e-6, "baht": 1e-6}
SPLIT_DM_RX = re.compile(r"\b\d{1,2}\s+(January|February|March|April|May|June|July|August|September|October|November|December"
                         r"|มกราคม|กุมภาพันธ์|มีนาคม|เมษายน|พฤษภาคม|มิถุนายน|กรกฎาคม|สิงหาคม|กันยายน|ตุลาคม|พฤศจิกายน|ธันวาคม)\b", re.I)
NOTE_RX = re.compile(r"^[1-9]\d?(\.\d{1,2})?$")           # '2', '20', '20.3' (a note column); never '0' or a thousands figure


NOTE_LIST_RX = re.compile(r"^\d{1,2}(\.\d{1,2})?(\s*,\s*\d{1,2}(\.\d{1,2})?)+$")   # '6, 8' / '17, 20' (note list)


def is_note(cell, v):
    """a note reference: '2', '20.3', or an Excel float of one ('2.1800000000000002' = 2.18)"""
    if NOTE_RX.match(cell.strip()):
        return True
    return v is not None and 0 < v < 100 and abs(v * 100 - round(v * 100)) < 1e-6 and bool(NOTE_RX.match("%g" % v))


def parse_num(cell):
    """'1,234' -> 1234; '(5)' -> -5; '-' -> 0 (a dash is nil in Thai statements); note lists / text -> None"""
    if NOTE_LIST_RX.match(cell.strip()):
        return None
    c = cell.strip().replace(",", "").replace(" ", "")
    if c in ("-", "–", "—"):
        return 0.0
    if c == "":
        return None
    neg = c.startswith("(") and c.endswith(")")
    c = c.strip("()")
    try:
        v = float(c)
    except ValueError:
        return None
    return -v if neg else v


def row_cells(line):
    if not line.startswith("|") or line.startswith("| :---"):
        return None
    return [c.strip() for c in line.strip().strip("|").split("|")]


GROUP_RX = re.compile(r"(ข้อมูลทางการเงิน|งบการเงิน)รวม|consolidated", re.I)
COMPANY_RX = re.compile(r"เฉพาะกิจการ|separate", re.I)


def values_of(cells, note_col=None, group=False):
    """numeric cells after the label -> [current, prior] (or [current]); None when ambiguous.
    note_col = index of the 'หมายเหตุ' header cell of the block: a note-like number at or left of it is a note
    reference (rows are often shifted one cell, so a value can sit in the note column - only note-like ones go)."""
    nums = [(i, c, v) for i, (c, v) in enumerate((c, parse_num(c)) for c in cells) if i > 0 and v is not None]
    if note_col is not None:
        kept = [x for x in nums if not (x[0] <= note_col and NOTE_RX.match(x[1]))]
        if kept and not (group and len(nums) == 4 and len(kept) == 3):   # group: 4 values = 4 figures, none is a note
            nums = kept
    while len(nums) > (4 if group else 2) and NOTE_RX.match(nums[0][1]):
        nums.pop(0)                                         # group: 4 small values are figures (TOG finance income 64 | 114 | 899 | 126)
    if group and len(nums) > 4 and is_note(nums[0][1], nums[0][2]):
        nums = nums[1:]                                     # TRT EPS row: note '2.1800000000000002' then 4 figures
    if group and len(nums) > 4:
        # TOG: a stray '0' or a working-column figure sits in the cell right next to a real value (no blank cell between),
        # e.g. '2496963 | 0 | 2476017' or '630000000 | 573750000' - drop each value glued to the previous kept one
        kept = [nums[0]]
        for x in nums[1:]:
            if x[0] != kept[-1][0] + 1:
                kept.append(x)
        if len(kept) == 4:
            nums = kept
    if group and len(nums) == 1 and is_note(nums[0][1], nums[0][2]):
        return []                                           # TRT 'กำไร (ขาดทุน) ต่อหุ้นขั้นพื้นฐาน | 2.17' = heading + note no.
    if group and len(nums) > 1 and is_note(nums[0][1], nums[0][2]) and all(v == 0 for _, _, v in nums[1:]):
        nums = nums[1:]                                     # TRT '| ... | 7 | | 0 | | 0' = note 7, nil
    if group and nums and all(v == 0 for _, _, v in nums):
        return [0.0, 0.0]                                   # TRT '| | 0 | 0 | 0' = nil in every column
    if group and len(nums) > 4:
        nums = nums[:4]                                     # TRT: a working-column figure after the 4 statement columns
    if group:
        # group filer: [group current, group prior, company current, company prior] -> the group pair (owner 1 Dec 2569)
        while len(nums) > 4 and nums[-1][2] == 0:          # HTECH FY-2568 cash flow: stray trailing '0' cell
            nums.pop()
        if len(nums) == 4:
            return [v for _, _, v in nums[:2]]
        return None if len(nums) not in (0, 2) else [v for _, _, v in nums]
    if len(nums) == 3 and nums[1][2] == 0 and nums[0][2] != 0:
        nums.pop(1)                                         # '4896069608 | 0 | 4295864208' (TMW FY-2568 total L&E)
    if len(nums) > 2:
        return None
    return [v for _, _, v in nums]


def match(stmt, label):
    lab = la_norm(label)
    if stmt == "IS":
        # TRT 2565-2566: heading glued to its first sub-item ('ค่าใช้จ่ายอื่น - ขาดทุนจากอัตราแลกเปลี่ยน') - the sub-item
        # decides the key, as in the periods that print it on its own row (L42 glued-cell rule)
        m = re.match(r"(ค่าใช้จ่ายอื่น|รายได้อื่น)\s*-\s*(\S.*)$", lab)
        if m:
            sub = match(stmt, m.group(2))
            if sub:
                return sub
    for key, rxs in COMPILED[stmt]:
        if any(rx.match(lab) for rx in rxs):
            return key
    return None


def la_norm(s):
    s = s.replace("\u200b", "").replace("ํา", "ำ")
    return re.sub(r"\s+", " ", s).strip(" :-")


def ce_key(label):
    """company label -> json period key: Q2-2569 -> 2026Q2, FY-2568 -> FY2025, 6M-2569 -> 6M2026"""
    m = re.fullmatch(r"(Q[1-4]|FY|[369]M)-(25\d\d)", label)
    k, be = m.group(1), int(m.group(2))
    return ("%d%s" % (be - 543, k)) if k.startswith("Q") else ("FY%d" % (be - 543) if k == "FY" else "%s%d" % (k, be - 543))


# ------------------------------------------------------------------ extractor
class Extractor:
    def __init__(self, ticker, table=None):
        self.t, self.table = ticker.upper(), table
        self.facts, self.flags = {}, []
        self.group = False
        self.orig = {}
        self.restate = {}
        self.comp_seen, self.item_st = {}, {}
        self.unmapped = defaultdict(int)

    def label_for(self, stmt, dur, end_d):
        """(current label, comparative label) for a block of the file whose period ends end_d"""
        q, be = fiscal.quarter_of(self.t, end_d, self.table)
        if stmt == "BS":
            cur = "FY-%d" % be if q == 4 else "Q%d-%d" % (q, be)
            return cur, "FY-%d" % (be - 1)
        if dur == 12:
            return "FY-%d" % be, "FY-%d" % (be - 1)
        if dur == 3:
            return "Q%d-%d" % (q, be), "Q%d-%d" % (q, be - 1)
        return "%dM-%d" % (dur, be), "%dM-%d" % (dur, be - 1)

    def put(self, key, v, src, rank):
        old = self.facts.get(key)
        e, item, per = key.split("|")
        if rank == 0:
            self.orig.setdefault(per, set()).add(item)
        elif self.group and old is None and per in self.orig and item not in self.orig[per] and v == 0:
            return                                   # a 0 comparative row = the original filing's missing row
        elif self.group and old is None and per in self.orig and item not in self.orig[per]:
            # the original filing of this period was read and has no such row: a later comparative shows it after a
            # reclassification (HTECH 2025 filings split FX out of admin / other income) - the original filing wins
            # owner 2 Dec 2569 (L43): offered to apply_restated with the period's other restated lines; kept only when
            # the whole period still ties out, else skipped and flagged RECLASS? as before
            self.restate.setdefault(per, {})[key] = (v, src)
            return
        tol = lambda a, b: abs(a - b) > max(0.002, abs(a) * 0.0005)
        if rank == 1:
            self.comp_seen.setdefault((per, src.split(":")[0]), set()).add(item)
        self.item_st[item] = getattr(self, "_st", None)
        newer = old is not None and rank == 1 and old["rank"] == 0 and old["src"].split(":")[0] != src.split(":")[0]
        if newer and abs(old["v"] - v) > 0.0015:      # absolute: a 0.1 restatement on a 374 line is still a restatement
            # owner 2 Dec 2569 (L43): Thai filings restate - the latest filing's figure wins (whole period, see
            # apply_restated); kept aside here so a partly restated period never mixes vintages
            self.restate.setdefault(per, {})[key] = (v, src)
            return
        if old is None or rank < old["rank"]:
            if old is not None and tol(old["v"], v):
                self.flags.append("RESTATED? %s: %.3f (%s) vs %.3f (%s)" % (key, old["v"], old["src"], v, src))
            self.facts[key] = {"v": v, "src": src, "rank": rank}
        elif tol(old["v"], v):
            what = "CONFLICT" if rank == old["rank"] else "RESTATED?"
            self.flags.append("%s %s: kept %.3f (%s), saw %.3f (%s)" % (what, key, old["v"], old["src"], v, src))

    def run_file(self, path, period):
        end_d = fiscal.period_end(self.t, period, self.table)
        lines = Path(path).read_text(encoding="utf-8", errors="ignore").split("\n")
        name = Path(path).name
        blk, seen, pending, scale, blocks = None, set(), "", None, 0
        for i, line in enumerate(lines):
            if line.startswith("## Sheet"):
                blk, scale = None, None
                continue
            cells = row_cells(line)
            if not cells:
                continue
            first = la_norm(cells[0])
            joined = " ".join(c for c in cells if c)
            # a new statement title opens a candidate block; it becomes live when its date row (within 4 rows) matches
            for st, rx in TITLE:
                if first and rx.match(first):
                    blk = {"st": st, "live": False, "wait": 4, "dur": None, "title_line": i + 1}
                    pending = ""
                    break
            else:
                st = None
            mu = UNIT_RX.search(joined)
            if mu:
                scale = UNIT_SCALE[mu.group(2).lower()]
            elif joined.strip().lower() in UNIT_SCALE:
                scale = UNIT_SCALE[joined.strip().lower()]   # TRT: a bare 'บาท' row (no 'หน่วย:') above the column header
            if blk is None:
                continue
            if st:
                continue
            if not blk["live"] and GROUP_RX.search(joined) and COMPANY_RX.search(joined):
                blk["group"] = True                 # TOG: the entity header row comes before the (split) date row
                self.group = True
            if not blk["live"]:
                hd = fiscal.header_dates(joined)
                if not hd and blk["st"] == "BS":
                    # TOG: no 'As at' row - the column header splits the date: '31 March | 31 December' then '2026 | 2025'
                    dm = SPLIT_DM_RX.search(joined)
                    yr = re.search(r"\b(20\d\d|25\d\d)\b", joined)
                    if dm and not yr:
                        blk["dm"] = dm.group(0)
                    elif yr and blk.get("dm"):
                        hd = fiscal.header_dates("As at %s %s" % (blk["dm"], yr.group(1)))
                        if hd and hd[0][0] != end_d:
                            hd = []                 # not this file's date: keep waiting (it may still be a template)
                if hd:
                    d = hd[0][0]
                    dur = 0 if blk["st"] == "BS" else next((n for n, rx in DUR_RX if rx.search(joined)), None)
                    if d == end_d and blk["st"] != "EQ" and (blk["st"] == "BS" or dur):
                        blk.update(live=True, dur=dur)
                        blk["cur"], blk["prior"] = self.label_for(blk["st"], dur, d)
                        blocks += 1
                    else:
                        blk = None
                    continue
                blk["wait"] -= 1
                if blk["wait"] < 0:
                    blk = None
                continue
            if GROUP_RX.search(joined) and COMPANY_RX.search(joined):
                blk["group"] = True
                self.group = True
            nc = next((j for j, c in enumerate(cells) if re.fullmatch(r"หมายเหตุ|notes?", c, re.I)), None)
            if nc is not None:
                blk["note_col"] = nc
                continue
            if not first and blk.get("group"):
                # group filer: labels are indented into a later cell ('| | | รวมสินทรัพย์ | | 1822160547 ...')
                first = la_norm(next((c for c in cells if c and parse_num(c) is None), ""))
            if not first:
                # UTP: 'รายได้อื่น' heading (no figures), sub-items, then a subtotal row with no label = other income (L28)
                if blk.get("oi_open") and blk["st"] == "IS":
                    blk["oi_open"] = False
                    first = "รายได้อื่น"
                    self.flags.append("OTHER INCOME from unlabelled subtotal %s:L%d" % (name, i + 1))
                else:
                    continue
            vals = values_of(cells, blk.get("note_col"), blk.get("group", False))
            key = match(blk["st"], first)
            if blk["st"] == "IS":
                if key == "other_income":
                    blk["oi_open"] = vals == []
                elif key not in (None, "rev_sales", "fire_comp", "fx_gain", "div_inc_is"):   # sub-items under the heading
                    blk["oi_open"] = False
                if key is None and blk.get("oi_open") and re.fullmatch(r"อื่น\s*ๆ|others?", first, re.I) and vals:
                    key = "oth_misc"                # TRT: 'รายได้อื่น' heading, '- อื่นๆ' sub-item, no subtotal row
            if key is None and pending and vals:
                key = match(blk["st"], pending + " " + first)
            elif blk.get("group") and pending and vals and match(blk["st"], pending) == "eps":
                key = "eps"                     # HTECH: EPS heading row, figure on the owners-of-the-parent row below
            if blk["st"] == "IS" and key == "eps" and not vals:
                blk["eps_open"] = True          # TOG: heading, then 1-2 label rows, then the figure row
            elif blk.get("eps_open") and vals:
                if key != "eps" and abs(vals[0]) < 1000:
                    key = "eps"                 # 'กำไรส่วนที่เป็นของผู้ถือหุ้นของบริษัทฯ (บาท)' / 'the Company (Baht)'
                blk["eps_open"] = False
            if vals is None:
                if key:
                    self.flags.append("AMBIGUOUS ROW skipped %s:L%d %s: %s" % (name, i + 1, first, cells[1:]))
                continue
            if key == "eps" and len(vals) == 1 and NOTE_RX.match(str(vals[0]).rstrip("0").rstrip(".")):
                vals = []                       # TMW 'กำไรต่อหุ้นขั้นพื้นฐาน | 21' = heading + note no.; the figure is below
            if not vals:
                pending = first
                continue
            pending = ""
            if key is None:
                self.unmapped[(blk["st"], first)] += 1
                continue
            sk = (blk["st"], blk["dur"], key)
            if sk in seen:                          # first occurrence inside one statement wins (e.g. 2nd 'ค่าเสื่อมราคา')
                continue
            seen.add(sk)
            if scale is None:
                self.flags.append("NO UNIT %s:L%d - block skipped" % (name, i + 1))
                continue
            f = 1.0 if key in NO_SCALE else scale
            self._st = blk["st"]
            for col, (lab, rank) in enumerate(((blk["cur"], 0), (blk["prior"], 1))):
                if col < len(vals):
                    self.put("C|%s|%s" % (key, ce_key(lab)), vals[col] * f, "%s:L%d %s" % (name, i + 1, "current" if col == 0 else "comparative"), rank)
            if blk["st"] in ("BS",) and False:
                pass
        if blocks == 0:
            self.flags.append("NO STATEMENT BLOCK dated %s in %s" % (end_d, name))
        # a new block restarts the 'first occurrence' memory per statement + duration
        return blocks

    def derive_quarters(self):
        """3M flows missing -> from YTD: Q1 = 3M, Q2 = 6M - Q1, Q3 = 9M - 6M, Q4 = FY - 9M."""
        keys = {k.split("|")[1] for k in self.facts}
        years = {int(re.search(r"(\d{4})", k.split("|")[2]).group(1)) for k in self.facts}
        flow_keys = [k for k in keys if any(k == kk for st in FLOW for kk, _ in LABELS[st]) or re.fullmatch(r"seg\d+_(rev|gp)|fx_mda|oth_misc", k)]
        self.no_derive = set()
        self.other_income_bridge(years)
        for key in flow_keys:
            if key == "eps":
                continue
            for y in sorted(years):
                ytd = {1: self.facts.get("C|%s|%dQ1" % (key, y)), 2: self.facts.get("C|%s|6M%d" % (key, y)),
                       3: self.facts.get("C|%s|9M%d" % (key, y)), 4: self.facts.get("C|%s|FY%d" % (key, y))}
                prev = {1: None, 2: ("C|%s|%dQ1" % (key, y)), 3: ("C|%s|6M%d" % (key, y)), 4: ("C|%s|9M%d" % (key, y))}
                for q in (2, 3, 4):
                    qk = "C|%s|%dQ%d" % (key, y, q)
                    a, b = ytd[q], self.facts.get(prev[q])
                    if b is None and a is not None and key in ZERO_IF_ABSENT and \
                            self.facts.get(prev[q].replace("|%s|" % key, "|rev_sales|")):
                        # the earlier statement was read but has no such row (UTP fire loss only in FY-2565) = 0
                        b = {"v": 0.0, "src": "no %s row in %s statement (= 0)" % (key, prev[q].split("|")[2])}
                    ytd_k = "C|%s|%s" % (key, ["", "", "6M%d", "9M%d", "FY%d"][q] % y)
                    q_rev = self.facts.get("C|rev_sales|%dQ%d" % (y, q))
                    if a is None and b is not None and key in ZERO_IF_ABSENT and \
                            self.facts.get(ytd_k.replace("|%s|" % key, "|rev_sales|")) and \
                            not (q_rev and q_rev["rank"] < 2):     # a filed 3M statement without the row = the quarter is 0 (TOG Q2-2566)
                        # TOG FY-2567: 9M shows an FX loss row, the FY statement has none (net gain) = 0, Q4 reverses it
                        a = {"v": 0.0, "src": "no %s row in %s statement (= 0)" % (key, ytd_k.split("|")[2])}
                    if qk in self.facts or qk in self.no_derive or a is None or b is None:
                        continue
                    if key in CASH_PAYMENTS and a["v"] * b["v"] > 0 and abs(a["v"]) < abs(b["v"]) - 0.001:  # equal YTD = no payment, not a decrease
                        # a cash payment cannot shrink from one YTD to the next: the quarter flips sign (memory.md L32)
                        self.flags.append("YTD DECREASE C|%s|%dQ%d: %s %.3f < %s %.3f (%s; %s)" % (
                            key, y, q, ["", "", "6M", "9M", "FY"][q], a["v"], ["", "", "Q1", "6M", "9M"][q], b["v"], a["src"], b["src"]))
                    if ("[restated" in a["src"]) != ("[restated" in b["src"]):
                        # owner 2 Dec 2569 (L43): one side restated, the other as filed -> the quarter may carry the
                        # restatement of the earlier months; flagged so the reader knows
                        self.flags.append("MIXED VINTAGE C|%s|%dQ%d: %s restated, %s as filed" % (
                            key, y, q, *(("YTD", "earlier YTD") if "[restated" in a["src"] else ("earlier YTD", "YTD"))))
                    self.facts[qk] = {"v": a["v"] - b["v"], "rank": 2,
                                      "src": "derived: %s − %s (%s; %s)" % (["", "", "6M", "9M", "FY"][q], ["", "", "Q1", "6M", "9M"][q], a["src"], b["src"])}
            # Q1 in a cash-flow statement is filed as 3M -> already keyed 2026Q1

    def other_income_bridge(self, years):
        """TRT: one YTD prints 'รายได้อื่น' as one figure (other_income), the next splits it into FX gain + 'อื่นๆ'
        (fx_gain + oth_misc, no subtotal). Line by line the quarter would subtract unlike rows, so the quarter gets
        other_income = (fx_gain + oth_misc) of one side - other_income of the other, and no fx_gain / oth_misc row."""
        g = lambda k, p: self.facts.get("C|%s|%s" % (k, p))
        for y in sorted(years):
            for q, cur, prev in ((2, "6M%d" % y, "%dQ1" % y), (3, "9M%d" % y, "6M%d" % y), (4, "FY%d" % y, "9M%d" % y)):
                qp = "%dQ%d" % (y, q)
                sides = []
                for p in (cur, prev):
                    oi, fg, om = g("other_income", p), g("fx_gain", p), g("oth_misc", p)
                    if oi is not None and om is None:
                        sides.append((oi["v"], oi["src"], "combined"))
                    elif om is not None and oi is None:
                        sides.append(((fg["v"] if fg else 0.0) + om["v"], "fx_gain + oth_misc (%s)" % "; ".join(
                            x["src"] for x in (fg, om) if x), "split"))
                    else:
                        sides.append(None)
                if None in sides or sides[0][2] == sides[1][2] or g("other_income", qp) is not None:
                    continue
                (a, sa, _), (b, sb, _) = sides
                self.facts["C|other_income|%s" % qp] = {"v": a - b, "rank": 2, "src": "derived: %s − %s, other income "
                                                        "presentation differs (%s; %s)" % (cur, prev, sa, sb)}
                self.no_derive |= {"C|fx_gain|%s" % qp, "C|oth_misc|%s" % qp}
                self.flags.append("OTHER INCOME PRESENTATION %s: %s %s vs %s %s - quarter shows other income as one line"
                                  % (qp, cur, sides[0][2], prev, sides[1][2]))

    def balance_q4(self):
        """a fiscal year-end balance is keyed FY<y>; the quarterly model also needs it under <y>Q4 (same date)"""
        bs = {k for k, _ in LABELS["BS"]}
        for k, v in list(self.facts.items()):
            e, key, p = k.split("|")
            m = re.fullmatch(r"FY(\d{4})", p)
            if m and (key in bs or key.startswith("inv_")):
                q4 = "%s|%s|%sQ4" % (e, key, m.group(1))
                if q4 not in self.facts:
                    self.facts[q4] = {"v": v["v"], "rank": v["rank"], "src": v["src"]}

    def core_profit(self):
        """core_np = np - FX gain x (1 - ETR)  (owner 26 Nov 2569: FX after tax).
        FX source per period (owner 26 Nov 2569, 2nd decision): the MD&A FX level when the MD&A states one
        (fx_mda, mda_fx.py - realised + unrealised), otherwise the unrealised FX line of the cash flow
        (CF adjustment sign: a gain is deducted, so P&L gain = -cf_fx_unreal; no FX line = 0).
        fx_core_pl = the FX actually removed. ETR = -tax / pbt of the same period; pbt <= 0 -> no tax effect (flagged)."""
        for k, v in list(self.facts.items()):
            e, key, p = k.split("|")
            if key != "np":
                continue
            g = lambda x: self.facts.get("%s|%s|%s" % (e, x, p))
            pbt, tax, fx, cfo, mda = g("pbt"), g("tax"), g("cf_fx_unreal"), g("cfo"), g("fx_mda")
            if pbt is None or tax is None or (fx is None and cfo is None and mda is None):
                continue
            fx_pl = -fx["v"] if fx else 0.0
            if pbt["v"] > 0:
                etr = -tax["v"] / pbt["v"]
            else:
                etr = 0.0
                self.flags.append("CORE %s: PBT <= 0, FX / fire taken without tax effect" % p)
            fx_src = fx["src"] if fx else "no unrealised FX line in the cash flow (= 0)"
            if fx is not None or cfo is not None:
                self.facts["%s|fx_unreal_pl|%s" % (e, p)] = {"v": fx_pl, "rank": 2, "src": "derived: -cf_fx_unreal (%s)" % fx_src}
            if mda is not None:
                used, how = mda["v"], "MD&A FX (realised + unrealised): " + mda["src"]
            else:
                used, how = fx_pl, "cash-flow unrealised FX (no MD&A level for this period): " + fx_src
            self.facts["%s|fx_core_pl|%s" % (e, p)] = {"v": used, "rank": 2, "src": "derived: " + how}
            # fire loss (-) / insurance compensation (+) is a one-off: out of core profit too, same ETR (owner 27 Nov 2569)
            fl, fc = g("fire_loss"), g("fire_comp")
            # loss sign as printed differs: UTP negative inside operating profit, TOG positive in the expense section
            fire = -abs(fl["v"] if fl else 0.0) + (fc["v"] if fc else 0.0)
            if fl or fc:
                self.facts["%s|fire_core_pl|%s" % (e, p)] = {"v": fire, "rank": 2, "src": "derived: fire_loss + fire_comp (%s)" % (
                    "; ".join(x["src"] for x in (fl, fc) if x))}
            # goodwill impairment (HTECH FY-2568) out of core, added back in full: not tax-deductible (owner 1 Dec 2569)
            gi = g("impairment")
            imp = gi["v"] if gi else 0.0
            self.facts["%s|core_np|%s" % (e, p)] = {
                "v": v["v"] - (used + fire) * (1 - etr) + imp, "rank": 2,
                "src": "derived: np - (fx_core_pl%s) x (1 - ETR %.4f)%s; ETR = -tax/pbt; FX from %s" % (
                    " + fire_core_pl" if fire else "", etr, " + goodwill impairment %.3f (no tax effect)" % imp if imp else "",
                    "MD&A" if mda is not None else "cash flow (unrealised only)")}

    def core_fx_mixed(self):
        """flag fiscal years whose quarters and year-to-date use different FX sources (MD&A vs cash flow):
        then core profit of the quarters does not add up to the YTD / FY core profit"""
        ys = {int(m.group(1)) for k in self.facts for m in [re.search(r"\|fx_core_pl\|(?:FY|[369]M)?(\d{4})", k)] if m}
        for y in sorted(ys):
            q = [self.facts.get("C|fx_core_pl|%dQ%d" % (y, n)) for n in (1, 2, 3, 4)]
            for lab, n in (("6M", 2), ("9M", 3), ("FY", 4)):
                tot = self.facts.get("C|fx_core_pl|%s%d" % (lab, y))
                if tot is None or any(x is None for x in q[:n]):
                    continue
                s = sum(x["v"] for x in q[:n])
                if abs(s - tot["v"]) > 0.01:
                    self.flags.append("CORE FX mixed sources %s%d: quarters sum %.2f vs %s %.2f (MD&A level in some periods only)"
                                      % (lab, y, s, lab, tot["v"]))

    def group_signs(self):
        """group filer prints tax and finance cost as positive expenses; TMW/UTP keep them negative.
        Flip only where the statement's own identity proves it (PBT - tax = NP; op + fin_inc - fin_cost = PBT)."""
        if not self.group:
            return
        tol = lambda a, b: abs(a - b) <= max(0.002, abs(b) * 0.0005)
        g = lambda key, p: self.facts.get("C|%s|%s" % (key, p))
        for p in sorted({k.split("|")[2] for k in self.facts}):
            pbt, tax, np_, op, fc, fi = (g(k, p) for k in ("pbt", "tax", "np", "op_profit", "fin_cost", "fin_inc"))
            if pbt and tax and np_ and tax["v"] > 0 and tol(pbt["v"] - tax["v"], np_["v"]):
                tax["v"], tax["src"] = -tax["v"], tax["src"] + " (sign: printed as expense, PBT - tax = NP)"
            if pbt and op and fc and fc["v"] > 0 and tol(op["v"] + (fi["v"] if fi else 0) - fc["v"], pbt["v"]):
                fc["v"], fc["src"] = -fc["v"], fc["src"] + " (sign: printed as expense, op + fin_inc - fin_cost = PBT)"

    def fx_net(self):
        """fx_gl = fx_gain - fx_loss where the statement shows them as two rows"""
        for k in [k for k in self.facts if k.split("|")[1] in ("fx_gain", "fx_loss")]:
            e, _, p = k.split("|")
            if "%s|fx_gl|%s" % (e, p) in self.facts:
                continue
            gn, ls = self.facts.get("%s|fx_gain|%s" % (e, p)), self.facts.get("%s|fx_loss|%s" % (e, p))
            self.facts["%s|fx_gl|%s" % (e, p)] = {"v": (gn["v"] if gn else 0.0) - (ls["v"] if ls else 0.0), "rank": 2,
                                                  "src": "derived: fx_gain - fx_loss (%s)" % "; ".join(x["src"] for x in (gn, ls) if x)}

    def flag_one_offs(self):
        for k, v in self.facts.items():
            if k.split("|")[1] == "impairment" and abs(v["v"]) > 0.0005:
                self.flags.append("ONE-OFF %s %.3f in operating profit, excluded from core_np in full (owner 1 Dec 2569; %s)" % (k, v["v"], v["src"]))

    def single_entity_owners(self):
        """no NCI line in a company-only filing: np_owners = np (downstream scripts read np_owners)"""
        if any(k.split("|")[1] == "np_nci" for k in self.facts):
            return
        for k, v in list(self.facts.items()):
            e, key, p = k.split("|")
            if key == "np" and "%s|np_owners|%s" % (e, p) not in self.facts:
                self.facts["%s|np_owners|%s" % (e, p)] = {"v": v["v"], "rank": v["rank"], "src": "derived: np (single entity, no NCI): " + v["src"]}

    def apply_restated(self):
        """owner 2 Dec 2569 (L43): a later filing's comparative that differs from the original wins - per period, all
        restated lines together, only when that period still ties out (else the original stays, flagged). Every
        change is flagged RESTATED so the reader sees original vs latest."""
        def fails(p):
            return {x for x in self.tieout() if x.split(" ")[0] == p}

        def orig(keep, k):
            return ("%.3f %s" % (keep[k]["v"], keep[k]["src"])) if keep.get(k) else "no such row (reclassified)"
        for p, ch in sorted(self.restate.items()):
            # rows of the original filing that the restating filing no longer shows (same statement, line items only)
            # -> 0, tried only when the restated lines alone do not tie out (TRT FY2566 'ขาดทุนจากการด้อยค่าสินทรัพย์อื่น'
            # 6.0 became 'ขาดทุนจากการวัดมูลค่ายุติธรรม' 6.196 in the FY2567 comparative)
            gone = {}
            for nf in {src.split(":")[0] for _, src in ch.values()}:
                shown = self.comp_seen.get((p, nf), set())
                sts = {self.item_st.get(k.split("|")[1]) for k in ch}
                for k, f in self.facts.items():
                    e, it, pp = k.split("|")
                    if pp == p and k not in ch and it not in shown and f["rank"] == 0 and self.item_st.get(it) in sts                             and f["v"] != 0 and nf not in f["src"] and it not in RESTATE_TOTALS                             and not it.startswith("total_"):
                        gone[k] = (0.0, "%s: row not shown (reclassified)" % nf)
            base = fails(p)
            for trial in (ch, dict(ch, **gone)) if gone else (ch,):
                keep = {k: self.facts.get(k) for k in trial}
                for k, (v, src) in trial.items():
                    self.facts[k] = {"v": v, "rank": 0, "src": "%s [restated; original %s]" % (src, orig(keep, k))}
                if not (fails(p) - base):
                    for k, (v, src) in trial.items():
                        self.flags.append("RESTATED %s: latest %.3f (%s) used, original %s" % (k, v, src, orig(keep, k)))
                    break
                for k, o in keep.items():
                    if o is None:
                        self.facts.pop(k, None)
                    else:
                        self.facts[k] = o
            else:
                for k, (v, src) in ch.items():
                    if keep.get(k) is None:
                        self.flags.append("RECLASS? %s: comparative-only %.3f (%s) skipped, original filing has no such "
                                          "row - latest period does not tie out" % (k, v, src))
                    else:
                        self.flags.append("RESTATED? %s: kept original %s, latest %.3f (%s) - latest period does not "
                                          "tie out, owner to check" % (k, orig(keep, k), v, src))

    def tieout(self):
        """statement identities per period -> list of failures (THB million, tolerance 0.002)"""
        out, per = [], defaultdict(dict)
        self.tie_checked = 0
        for k, v in self.facts.items():
            _, key, p = k.split("|")
            per[p][key] = v["v"]
        checks = [("assets = liabilities + equity", "total_assets", ("total_liab", "total_equity")),
                  ("L&E total", "total_le", ("total_liab", "total_equity")),
                  ("revenue lines = total revenue", "total_rev", ("rev_sales", "rev_service", "rev_contract", "other_income", "oth_misc", "div_inc_is", "fin_inc", "fx_gain", "fire_comp")),
                  ("cost lines = total expenses", "total_exp", ("cogs", "cogs_service", "cost_contract", "selling", "admin", "other_exp", "fire_loss", "fx_gl_exp", "fx_loss", "impairment", "impair_asset", "fv_loss")),
                  ("PBT + tax = NP", "np", ("pbt", "tax")),
                  ("op + finance + below-op = PBT", "pbt", ("op_profit", "fin_cost", "deriv_gl", "ecl_ifrs9")),
                  ("current + non-current assets", "total_assets", ("total_ca", "total_nca")),
                  ("current + non-current liabilities", "total_liab", ("total_cl", "total_ncl"))]
        for p, d in sorted(per.items()):
            for name, tot, parts in checks:
                if tot not in d or not any(x in d for x in parts):
                    continue
                if name.startswith("PBT") and not all(x in d for x in parts):
                    continue
                if name.startswith("op +") and not ("deriv_gl" in d or "ecl_ifrs9" in d) or name.startswith("op +") and                         not all(x in d for x in ("op_profit", "fin_cost")):
                    continue                    # only stocks that print these lines (TRT); others carry assoc / finance income
                if name.startswith("current +") and not all(x in d for x in parts):
                    # a subtotal row with no label (UTP Q1/Q2-2567 'รวมสินทรัพย์หมุนเวียน' blank) - not a mismatch,
                    # but say so: the check did not run for this period (L28)
                    self.flags.append("TIE SKIPPED %s %s: %s not found in the statement" % (
                        p, name, ", ".join(x for x in parts if x not in d)))
                    continue
                if name.startswith("revenue") and "total_rev" in d and "rev_sales" not in d:
                    continue
                if name.startswith("revenue") and "other_income" in d:
                    parts = tuple(x for x in parts if x != "oth_misc")   # UTP: 'อื่นๆ' sits inside the other-income subtotal
                if name.startswith("revenue") and self.group:
                    parts = tuple(x for x in parts if x != "fin_inc")   # HTECH: finance income sits below operating profit
                s = sum(d.get(x, 0) for x in parts)
                self.tie_checked += 1
                if abs(s - d[tot]) > 0.002:
                    out.append("%s %s: %s %.3f vs parts %.3f" % (p, name, tot, d[tot], s))
        return out


RESTATE_TOTALS = {"np", "np_owners", "np_nci", "pbt", "op_profit", "gp", "eps", "cfo", "cfi", "cff"}


def statement_files(tdir):
    """{period: path} - one Thai statements .txt per period (English only when no Thai file exists)"""
    by = defaultdict(list)
    for p in sorted((Path(tdir) / "filings").glob("*_FS_*.txt")):
        f = la.parse(p)
        if f and f["type"] == "FS" and la.thai_sub(f["sub"]) == "statements":
            by[f["period"]].append(f)
    out = {}
    for per, fs in by.items():
        thai = [f for f in fs if not la.is_english(f)]
        pool = thai or fs
        out[per] = max(pool, key=lambda f: (f["ver"], f["date"]))["path"]
    return dict(sorted(out.items(), key=lambda kv: fiscal.sort_key(kv[0])))


def extract(ticker, lake_tdir, table=None, notes=True):
    ex = Extractor(ticker, table)
    files = statement_files(lake_tdir)
    for per, path in files.items():
        ex.run_file(path, per)
    ex.apply_restated()
    if notes:
        import fs_notes_factory as N                  # phase 3b: inventory, nature, segments, BOI (tied to the statements)
        ex.notes, ex.notes_files = N.run(ex, lake_tdir, table)
        import mda_fx                                  # MD&A FX levels for core profit (owner 26 Nov 2569)
        ex.mda_fx = mda_fx.run(ex, lake_tdir)
    ex.group_signs()
    ex.derive_quarters()
    ex.fx_net()
    ex.flag_one_offs()
    ex.single_entity_owners()
    ex.core_profit()
    ex.core_fx_mixed()
    ex.balance_q4()
    return ex, files


def build_json(ex, files):
    fk = ex.facts
    quarters = sorted({k.split("|")[2] for k in fk if re.fullmatch(r"\d{4}Q[1-4]", k.split("|")[2])})
    years = sorted({int(k.split("|")[2][2:]) for k in fk if re.fullmatch(r"FY\d{4}", k.split("|")[2])})
    out = {"ticker": ex.t, "unit": "THB million (EPS in THB)", "generated": datetime.now().isoformat(timespec="seconds"),
            "extractor": "extract_fs_lake.py",
            "entity_note": ("C = consolidated group statements (group filer; company-only columns ignored, owner 1 Dec 2569)"
                            if ex.group else "C = the company's own statements (single entity when no group)"),
            "group": ex.group,
            "fiscal": {"fy_end_month": fiscal.fy_end_month(ex.t, ex.table),
                       "keys": "company label: Q2-2569 -> 2026Q2, FY-2568 -> FY2025 (BE year the fiscal year starts - 543)"},
            "source_files": [str(p) for p in files.values()] + [str(p) for p in (getattr(ex, "notes_files", None) or {}).values()],
            "segments": {"seg%d" % k: v for k, v in (getattr(getattr(ex, "notes", None), "segment_names", None) or {}).items()},
            "quarters": quarters, "years": years,
            "facts": {k: {"v": round(v["v"], 6), "src": v["src"]} for k, v in sorted(fk.items())},
            "tieout": ex.tieout(), "tieout_checked": ex.tie_checked, "flags": sorted(set(ex.flags))}
    ss = getattr(getattr(ex, "notes", None), "single_segment", None)
    if ss:
        out["single_segment"] = ss          # preflight STALE does not expect seg1_rev (memory.md L28)
    return out


CORE = ["rev_sales", "cogs", "selling", "admin", "op_profit", "fin_cost", "pbt", "tax", "np", "core_np", "eps",
        "cash", "inventory", "total_assets", "total_liab", "total_equity", "cf_da", "cfo", "capex_ppe", "div_paid"]


def coverage(out, n=14):
    qs = out["quarters"][-n:]
    lines = ["coverage last %d quarters %s .. %s (company labels)" % (len(qs), qs[0] if qs else "-", qs[-1] if qs else "-")]
    for k in CORE:
        row = "".join("■" if "C|%s|%s" % (k, q) in out["facts"] or "C|%s|FY%s" % (k, q[:4]) in out["facts"] and q.endswith("Q4")
                      else "·" for q in qs)
        lines.append("  %-13s %s" % (k, row))
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ticker")
    ap.add_argument("--lake", help="lake ticker folder (default D:\\data_lake\\TH\\<T>)")
    ap.add_argument("-o", "--output")
    ap.add_argument("--dump-labels", action="store_true")
    a = ap.parse_args(argv)
    t = a.ticker.upper()
    tdir = Path(a.lake) if a.lake else la.LAKE / "TH" / t
    ex, files = extract(t, tdir)
    if a.dump_labels:
        for (st, lab), n in sorted(ex.unmapped.items(), key=lambda x: (x[0][0], -x[1])):
            print("%s\t%d\t%s" % (st, n, lab))
        return 0
    out = build_json(ex, files)
    outp = Path(a.output) if a.output else WORK / t / "report" / ("%s_financials.json" % t)
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote %s  (%d periods read, %d facts, %d flags, tie-out %d checked / %d failed)" % (
        outp, len(files), len(out["facts"]), len(out["flags"]), out["tieout_checked"], len(out["tieout"])))
    print(coverage(out))
    for x in out["tieout"][:30]:
        print("  TIEOUT " + x)
    for x in out["flags"][:30]:
        print("  FLAG " + x)
    return 1 if out["tieout"] else 0


if __name__ == "__main__":
    sys.exit(main())
