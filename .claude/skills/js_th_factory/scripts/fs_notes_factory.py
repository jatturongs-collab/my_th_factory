r"""fs_notes_factory.py - factory note tables from the lake notes .txt (phase 3b), called by extract_fs_lake.py.

    python -X utf8 fs_notes_factory.py TMW          # print what each note gives per period (no file written)

Every table is tied to the statements before it is kept (a failed tie = flag, value dropped - never guessed):
  inventory  note 'สินค้าคงเหลือ': FG / WIP / RM / in transit - cost, NRV write-down, net    tie: net total = BS inventory
  nature     note 'ค่าใช้จ่ายตามลักษณะ' (annual notes): main expense lines                     no total in the note: listed only
  segments   note '... จำแนกตามส่วนงาน': revenue + segment gross profit per segment           tie: segment total = rev_sales;
             the period of each table is the statement period whose rev_sales equals its total (tables are not dated)
  boi        note 'การส่งเสริมการลงทุน': sales by promoted / non-promoted x domestic / export  tie: total = rev_sales (FY)
  tax_boi    tax reconciliation row 'การส่งเสริมการลงทุน' (tax effect of BOI, annual notes)

L33 (pending — retro S2): Add extractors for 5 note sections into FACTS.md:
  - boi/tax_boi: already done ✓
  - geography:   revenue by geography (domestic/export) — TODO: extract from "รายได้จำแนกตามภูมิศาสตร์" note
  - mgmt_comp:   management compensation detail — TODO: extract "ค่าตอบแทนผู้บริหาร" from nature notes
  - related_party: related-party transactions balance — TODO: extract "รายการกับบุคคลที่เกี่ยวโยง" note
  - commitments: capital commitments from balance sheet note — TODO: extract "ภาระผูกพัน" footnote

Columns: current first, comparative second (as the statements). Units from the '(หน่วย: ...)' row -> THB million.
"""
import re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import extract_fs_lake as X  # noqa: E402  (row_cells, parse_num, UNIT_RX, UNIT_SCALE, ce_key)

HEAD_RX = re.compile(r"^\s*(\d{1,2})\s*\.\s*(\S.*)$")      # '9.  สินค้าคงเหลือ', '24.   ข้อมูลทางการเงินจำแนกตามส่วนงาน'
# order matters: 'วัตถุดิบระหว่างทาง' (UTP) is in transit, not raw material; inv_net = the note's net line when the
# note shows gross 'รวม' then 'หัก : ค่าเผื่อ...' then 'สินค้าคงเหลือ - สุทธิ' (UTP, L28)
INV_ROWS = [("inv_mould", r"วัสดุสิ้นเปลือง\s*-\s*แม่พิมพ์"),   # TOG glass moulds: before the generic 'วัสดุ' supplies row
            ("inv_fg", r"สินค้าสำเร็จรูป"), ("inv_wip", r"งานระหว่างทำ|สินค้าระหว่างผลิต"),
            ("inv_transit", r"(สินค้า|วัตถุดิบ)ระหว่างทาง"), ("inv_rm", r"วัตถุดิบ"),
            ("inv_supplies", r"วัสดุ|อะไหล่"), ("inv_allow", r"หัก\s*:?\s*ค่าเผื่อ"),
            ("inv_net", r"(รวม)?สินค้าคงเหลือ\s*-?\s*สุทธิ"), ("inv_total", r"รวม"),
            # HTECH English notes (2025 Q1 - 2026 Q2)
            ("inv_fg", r"(?i)finished goods"), ("inv_wip", r"(?i)work[- ]in[- ]process"),
            ("inv_transit", r"(?i)goods in transit"), ("inv_rm", r"(?i)raw materials"),
            # TOG annual note (cost | NRV | net): glass moulds are a material of their own; spare parts = supplies
            ("inv_mould", r"(?i)supplies\s*-\s*glass mou?ld"), ("inv_supplies", r"(?i)spare parts|factory supplies"),
            ("inv_allow", r"(?i)less\s*:?\s*allowance"), ("inv_net", r"(?i)net\s*$"), ("inv_total", r"(?i)total\s*$")]
NATURE = [("exp_chg_inv", r"การเปลี่ยนแปลงในสินค้า"), ("exp_mold", r"ซื้อแม่พิมพ์"),
          ("exp_rm", r"วัตถุดิบ\s*และ\s*วัสดุ|วัตถุดิบใช้ไป"),
          ("exp_staff", r"ค่าใช้จ่าย(เกี่ยวกับ)?(ผลประโยชน์)?พนักงาน|เงินเดือน"),
          ("exp_repair", r"ค่าซ่อมแซม"), ("exp_inv_allow", r"ค่าเผื่อการลดมูลค่า|ขาดทุนจากการลดมูลค่า"),
          ("exp_fire_loss", r"ผลเสียหายจากไฟไหม้"), ("exp_mgmt", r"ค่าตอบแทนผู้บริหาร"),
          ("exp_da", r"ค่าเสื่อมราคา"), ("exp_utilities", r"ค่าสาธารณูปโภค"), ("exp_freight", r"ค่าขนส่ง"),
          ("exp_tech_fee", r"ค่าบริการทางเทคนิค|ค่าธรรมเนียมทางเทคนิค|ค่าสิทธิ"), ("exp_directors", r"ค่าตอบแทนกรรมการ")]
# group filer (HTECH) expenses-by-nature rows, Thai + English; own list so single-entity stocks are untouched
GROUP_NATURE = [("exp_chg_inv", r"การเปลี่ยนแปลงในสินค้า|(?i:changes in (inventories of )?finished goods)"),
                # TOG: investment allowance must not fall into the inventory allowance row
                ("exp_invest_allow", r"ค่าเผื่อการลดลงของมูลค่าเงินลงทุน|(?i:allowance for diminution in value of investment)"),
                ("exp_inv_allow", r"ขาดทุนจากการลดมูลค่า|ค่าเผื่อการลดมูลค่า|รายการปรับลดลงของมูลค่าสินค้า|(?i:allowance for diminution|reduce cost of inventor)"),
                ("exp_purchase_fg", r"ซื้อสินค้าสำเร็จรูป|(?i:purchases? of finished goods)"),
                ("exp_rm", r"วัตถุดิบ\s*และ\s*วัสดุ|วัตถุดิบใช้ไป|(?i:raw materials? and consumables? used)"),
                ("exp_outsource", r"ต้นทุนจ้างผลิตภายนอก|(?i:outsourcing)"),
                ("exp_da", r"ค่าเสื่อมราคา|(?i:depreciation)"),
                # after exp_da: HTECH 'ค่าเสื่อมราคาและค่าตัดจำหน่าย' is one D&A row (TOG lists amortisation apart)
                ("exp_amort", r"ค่าตัดจำหน่าย|(?i:amortisation)"),
                ("exp_utilities", r"ค่าสาธารณูปโภค|(?i:utilit)"),
                ("exp_staff", r"ค่าใช้จ่าย(เกี่ยวกับ)?(ผลประโยชน์)?พนักงาน|เงินเดือนและค่าแรง|(?i:staff costs?|salaries and wages)"),
                ("exp_mgmt", r"ค่าตอบแทน(กรรมการและ)?ผู้บริหาร|(?i:management remunerations?)"),
                ("exp_other", r"ค่าใช้จ่ายอื่น\s*$|(?i:others?\s*$)"),
                ("exp_nature_total", r"^รวม\s*$|(?i:^total\s*$)")]
BOI_ROWS = [("dom", r"รายได้จากการขาย\s*ในประเทศ|รายได้ในประเทศ"), ("exp", r"รายได้จากการส่งออก|รายได้ต่างประเทศ"),
            ("total", r"รวมรายได้จากการขาย|รวมรายได้")]
TOL = 0.002


def label(cells, group):
    """row label: cells[0]; a group filer (HTECH) indents labels into later cells"""
    if not group:
        return cells[0] or ""
    return next((c for c in cells if c and X.parse_num(c) is None and not re.fullmatch(r"[ก-ฮ]\)", c)), "")


def sections(lines, group=False):
    """[(title, start, end)] for numbered note headings (non-table lines; a group filer has them as table rows)"""
    heads = []
    for i, ln in enumerate(lines):
        if ln.startswith("|"):
            cells = X.row_cells(ln) if group else None
            if not cells or not cells[0] or any(c for c in cells[1:] if not re.fullmatch(r"\d{1,3}", c)):
                continue
            ln = cells[0]
        m = HEAD_RX.match(ln)
        if m and len(m.group(2)) > 2 and not m.group(2)[0].isdigit():
            heads.append((m.group(2).strip(), i))
    out = []
    for k, (t, s) in enumerate(heads):
        out.append((t, s, heads[k + 1][1] if k + 1 < len(heads) else len(lines)))
    return out


def find(lines, rx, group=False):
    return [(t, s, e) for t, s, e in sections(lines, group) if re.search(rx, t)]


GEO_HDR = re.compile(r"^\|\s*\|\s*ในประเทศ\s*\|\s*\|\s*ต่างประเทศ\s*\|\s*\|\s*รายการตัดบัญชี\s*\|\s*\|\s*รวม\s*\|")


BARE_UNIT_RX = re.compile(r"^\|\s*\|\s*(ล้านบาท|พันบาท|บาท)\s*\|[\s|]*$")   # TRT: '|  | บาท |  | ...' without 'หน่วย'


def unit_in(lines, s, e, default=None):
    for ln in lines[s:e]:
        m = X.UNIT_RX.search(ln)
        if m:
            return X.UNIT_SCALE[m.group(2).lower()]
    for ln in lines[s:e]:
        m = BARE_UNIT_RX.match(ln)
        if m:
            return X.UNIT_SCALE[m.group(1)]
    return default


def nums(cells):
    return [v for v in (X.parse_num(c) for c in cells[1:]) if v is not None]


class Notes:
    def __init__(self, ex):
        self.ex = ex                       # extract_fs_lake.Extractor (facts, flags, put)
        self.group = getattr(ex, "group", False)
        self.segment_names = {}
        self.single_segment = None         # src of 'ดำเนินกิจการในส่วนงานเดียว' (UTP) - no segment table to expect

    def f(self, key, per):
        v = self.ex.facts.get("C|%s|%s" % (key, per))
        return None if v is None else v["v"]

    def rev_totals(self, per):
        """revenue figures a geographic segment table may total to (TRT): sales + services + construction
        contracts, as now held and as originally filed when L43 replaced it with a restated figure
        (a note of the original filing totals to the original statement)"""
        def both(key):
            v = self.ex.facts.get("C|%s|%s" % (key, per))
            if v is None:
                return []
            m = re.search(r"\[restated; original (-?[\d.]+) ", v["src"])
            return [v["v"]] + ([float(m.group(1))] if m else [])
        sales = both("rev_sales")
        if not sales:
            return {}
        out = {}                                           # total -> True when it is the figure now held
        others = [both(k) or [0.0] for k in ("rev_service", "rev_contract")]
        for i in range(max(len(sales), *(len(o) for o in others))):
            pick = lambda xs: xs[min(i, len(xs) - 1)]
            t = round(pick(sales) + sum(pick(o) for o in others), 6)
            out[t] = out.get(t, False) or i == 0
        return out

    def put(self, key, per, v, src, rank):
        self.ex.put("C|%s|%s" % (key, per), v, src, rank)

    # --------------------------------------------------------------- inventory
    def inventory(self, lines, name, cur, prior):
        for t, s, e in find(lines, r"^(สินค้าคงเหลือ|(?i:inventories))", self.group):
            sc = unit_in(lines, s, e)
            got = {}
            for i in range(s, e):
                cells = X.row_cells(lines[i])
                lab = label(cells, self.group).strip() if cells else ""
                if not lab:
                    continue
                key = next((k for k, rx in INV_ROWS if re.match(rx, lab)), None)
                if key is None and self.group and re.fullmatch(r"สุทธิ", lab):
                    key = "inv_net"                 # HTECH: net line labelled just 'สุทธิ'
                v = nums(cells)
                if self.group:
                    v = v[:2] if len(v) == 4 else (v if len(v) in (2, 6) else [])   # group pair; TOG annual: consolidated cost | NRV | net
                if key and len(v) in (2, 6) and key not in got:
                    got[key] = (v, i + 1)
            if "inv_net" in got:                    # gross 'รวม' -> inv_gross; the net line is the total that ties
                if "inv_total" in got:
                    got["inv_gross"] = got["inv_total"]
                got["inv_total"] = got.pop("inv_net")
            if "inv_total" not in got or sc is None:
                continue
            v, ln = got["inv_total"]
            net = (v[4], v[5]) if len(v) == 6 else (v[0], v[1])
            ok = []
            for col, per in enumerate((cur, prior)):
                bs = self.f("inventory", per)
                ok.append(bs is not None and abs(net[col] * sc - bs) <= TOL)
            if not ok[0]:
                self.ex.flags.append("NOTE TIE inventory %s:L%d net total %.3f != BS inventory %s %s" % (
                    name, ln, net[0] * sc, cur, self.f("inventory", cur)))
                return
            for key, (v, ln) in got.items():
                for col, (per, rank) in enumerate(((cur, 0), (prior, 1))):
                    if col == 1 and not ok[1]:
                        continue
                    src = "%s:L%d %s" % (name, ln, "current" if col == 0 else "comparative")
                    if len(v) == 6:
                        self.put(key + "_cost", per, v[col] * sc, src, rank)
                        self.put(key + "_nrv", per, v[2 + col] * sc, src, rank)
                        self.put(key, per, v[4 + col] * sc, src, rank)
                    else:
                        self.put(key, per, v[col] * sc, src, rank)
            return

    # --------------------------------------------------------------- expenses by nature (annual)
    def nature_group(self, lines, name, cur, prior):
        """HTECH: heading 'ค่าใช้จ่ายจำแนกตามธรรมชาติ' / 'expenses by nature' as a table row; group pair of 4 columns;
        kept only when the rows add up to the note's own total and the total = statement total expenses"""
        for t, s, e in find(lines, r"ค่าใช้จ่าย(จำแนก)?ตาม(ลักษณะ|ธรรมชาติ)|(?i:expenses by nature)", True):
            sc = unit_in(lines, s, e)
            got, head = {}, None
            for i in range(s, e):
                cells = X.row_cells(lines[i])
                lab = label(cells, True).strip() if cells else ""
                v = nums(cells) if lab else []
                if len(v) != 4:
                    head = lab if lab and not v else None    # TRT: a label wrapped over two rows, numbers on the second
                    continue
                key = next((k for k, rx in GROUP_NATURE if re.search(rx, lab)), None)
                if key is None and head:
                    key = next((k for k, rx in GROUP_NATURE if re.search(rx, head + " " + lab)), None)
                head = None
                if key is None:
                    self.ex.flags.append("NOTE nature unmapped %s:L%d %s" % (name, i + 1, lab))
                    continue
                got.setdefault(key, (v[:2], i + 1))
            tot = got.pop("exp_nature_total", None)
            if sc is not None and tot is None and got and re.search(r"ที่สำคัญ|ค่าใช้จ่ายสำคัญ|(?i:significant expenses)",
                                                                       t + " " + " ".join(lines[max(0, s - 3):s + 6])):
                # TOG: 'significant expenses' only, no total row - listed as printed, no tie (same rule as TMW)
                self.ex.flags.append("NOTE nature %s: significant items only, no total - listed, not tied" % name)
                for col, per in ((0, cur), (1, prior)):
                    for key, (v, ln) in got.items():
                        self.put(key, per, v[col] * sc, "%s:L%d %s (listed, no note total)" % (name, ln, "current" if col == 0 else "comparative"), col)
                return
            if sc is None or tot is None:
                self.ex.flags.append("NOTE nature %s: no unit / total row" % name)
                return
            for col, per in ((0, cur), (1, prior)):
                parts = sum(v[col] for v, _ in got.values())
                te = self.f("total_exp", per)
                if abs(parts - tot[0][col]) > 1.0 or te is None or abs(tot[0][col] * sc - te) > TOL:
                    self.ex.flags.append("NOTE TIE nature %s:L%d %s rows %.3f / note total %.3f / statement total_exp %s" % (
                        name, tot[1], per, parts * sc, tot[0][col] * sc, te))
                    continue
                for key, (v, ln) in got.items():
                    self.put(key, per, v[col] * sc, "%s:L%d %s" % (name, ln, "current" if col == 0 else "comparative"), col)
            return

    def nature(self, lines, name, cur, prior):
        if self.group:
            return self.nature_group(lines, name, cur, prior)
        for t, s, e in find(lines, r"ค่าใช้จ่ายตาม(ลักษณะ|ธรรมชาติ)"):   # UTP FY-2567+ renamed the note (L28)
            sc = unit_in(lines, s, e)
            if sc is None:
                self.ex.flags.append("NOTE nature %s: no unit row" % name)
                return
            for i in range(s, e):
                cells = X.row_cells(lines[i])
                if not cells or not cells[0]:
                    continue
                v = nums(cells)
                if len(v) != 2:
                    continue
                key = next((k for k, rx in NATURE if re.search(rx, cells[0])), None)
                if key is None:
                    self.ex.flags.append("NOTE nature unmapped %s:L%d %s" % (name, i + 1, cells[0]))
                    continue
                for col, (per, rank) in enumerate(((cur, 0), (prior, 1))):
                    self.put(key, per, v[col] * sc, "%s:L%d %s" % (name, i + 1, "current" if col == 0 else "comparative"), rank)
            return

    # --------------------------------------------------------------- segments
    def segments_group(self, lines, name, candidates):
        """HTECH: per row [seg1 cur, seg1 prior, seg2 cur, seg2 prior, ..., total cur, total prior];
        revenue = 'รายได้จากลูกค้าภายนอก' (external, ties to rev_sales); GP = 'กำไร(ขาดทุน)ขั้นต้น'"""
        # TOG layout: found by its column header anywhere in the file - prose like '1.Plastic and glass lens ...' under
        # 'Segment information' looks like a new numbered heading and cuts the section before the table
        geo = [h for h, ln in enumerate(lines) if GEO_HDR.match(ln)]
        if geo:
            for h in geo:
                self.segments_geo_elim(lines, name, candidates, h)
            return
        hdrs = [h for h, ln in enumerate(lines) if re.search(r"รวมส่วนงาน|(?i:total segments)", ln) and re.search(r"ตัดบัญชี|(?i:eliminat)", ln)]
        if hdrs:
            for h in hdrs:
                self.segments_local_export(lines, name, candidates, h, min(len(lines), h + 40),
                                           unit_in(lines, max(0, h - 8), h + 1))
            return
        for t, s, e in find(lines, r"ส่วนงาน|(?i:segment)", True):
            sc = unit_in(lines, s, e)
            names = []
            for ln in lines[s:e]:
                cells = X.row_cells(ln) or []
                if any(re.fullmatch(r"[ก-ฮ]\)", c) for c in cells):
                    n = label(cells, True)
                    if n.startswith("ส่วนงาน"):
                        names.append(re.sub(r"\s*\[.*$", "", n).strip())
            if names:
                self.segment_names = {i + 1: n for i, n in enumerate(names)}
            for i in range(s, e):
                cells = X.row_cells(lines[i])
                # external revenue only: 'รายได้จากการขาย' also heads the major-customer table (HTECH FY notes)
                if not cells or not re.match(r"รายได้จากลูกค้าภายนอก|revenues? from external customers", label(cells, True), re.I):
                    continue
                v = nums(cells)
                if len(v) < 4 or len(v) % 2 or sc is None:
                    continue
                nseg = len(v) // 2 - 1
                cur, prior, tot = v[0:2 * nseg:2], v[1:2 * nseg:2], v[2 * nseg:]
                if abs(sum(cur) - tot[0]) > 1.0 or abs(sum(prior) - tot[1]) > 1.0:
                    self.ex.flags.append("NOTE TIE segments %s:L%d segments %s / %s != total %s" % (name, i + 1, cur, prior, tot))
                    continue
                pers = []
                for col in (0, 1):
                    hit = [p for p in candidates if self.f("rev_sales", p) is not None and abs(tot[col] * sc - self.f("rev_sales", p)) <= TOL]
                    pers.append(hit[0] if len(hit) == 1 else None)
                    if len(hit) != 1:
                        self.ex.flags.append("NOTE segments %s:L%d total %.3f matches %s of %s - skipped" % (
                            name, i + 1, tot[col] * sc, hit or "no period", candidates))
                gp = None
                for j in range(i + 1, min(i + 6, e)):
                    c2 = X.row_cells(lines[j])
                    if c2 and re.match(r"กำไร\s*(\(ขาดทุน\))?\s*ขั้นต้น|gross profit", label(c2, True), re.I):
                        g = nums(c2)
                        if len(g) == len(v):
                            gp = (g, j + 1)
                        break
                for col, rank in ((0, 0), (1, 1)):
                    per = pers[col]
                    if per is None:
                        continue
                    for n in range(nseg):
                        src = "%s:L%d %s" % (name, i + 1, "current" if col == 0 else "comparative")
                        self.put("seg%d_rev" % (n + 1), per, v[2 * n + col] * sc, src, rank)
                        if gp:
                            self.put("seg%d_gp" % (n + 1), per, gp[0][2 * n + col] * sc,
                                     "%s:L%d %s" % (name, gp[1], "current" if col == 0 else "comparative"), rank)

    def segments_geo_elim(self, lines, name, candidates, h):
        """TRT: header '| | ในประเทศ | | ต่างประเทศ | | รายการตัดบัญชี | | รวม |', each column [cur, prior]; row
        'รายได้จากการขายและบริการ' (= rev_sales + rev_service + rev_contract) and 'กำไร (ขาดทุน) ขั้นต้น'. Unit = a bare
        'ล้านบาท' cell above the header. seg1 ในประเทศ, seg2 ต่างประเทศ, seg3 รายการตัดบัญชี (so seg1+seg2+seg3 = งบรวม)."""
        sc = unit_in(lines, max(0, h - 6), h + 1)
        if sc is None and any(re.search(r"\|\s*ล้านบาท\s*\|", ln) for ln in lines[max(0, h - 6):h]):
            sc = 1.0
        if sc is None:
            self.ex.flags.append("NOTE segments %s:L%d geographic table without unit - skipped" % (name, h + 1))
            return
        rows = {}
        for i in range(h + 1, min(len(lines), h + 8)):
            cells = X.row_cells(lines[i])
            if not cells:
                continue
            lab = label(cells, True).strip()
            v = nums(cells)
            if len(v) != 8:
                continue
            if re.match(r"รายได้จากการขาย", lab):
                rows["rev"] = (v, i + 1)
            elif re.match(r"กำไร\s*(\(ขาดทุน\))?\s*ขั้นต้น", lab):
                rows["gp"] = (v, i + 1)
        if "rev" not in rows:
            return
        self.segment_names = {1: "ในประเทศ", 2: "ต่างประเทศ", 3: "รายการตัดบัญชีระหว่างส่วนงาน"}
        (rv, ri), gp = rows["rev"], rows.get("gp")
        for col, rank in ((0, 0), (1, 1)):
            segs, cons = [rv[2 * n + col] for n in range(3)], rv[6 + col]
            if abs(sum(segs) - cons) > 0.02:
                self.ex.flags.append("NOTE TIE segments %s:L%d %s != total %.3f" % (name, ri, segs, cons))
                continue
            # L43: a note of the original filing totals to the original statement, not the restated figure
            near = {p: [now for t, now in self.rev_totals(p).items() if abs(cons * sc - t) <= 0.011] for p in candidates}
            hit = [p for p, m in near.items() if m]
            if len(hit) != 1:
                self.ex.flags.append("NOTE segments %s:L%d total %.3f matches %s of %s - skipped" % (
                    name, ri, cons * sc, hit or "no period", candidates))
                continue
            per, tag = hit[0], "current" if col == 0 else "comparative"
            now = any(near[per])
            if not now:
                tag += " [original vintage]"
            gps = None
            if gp:
                gps = [gp[0][2 * n + col] for n in range(3)]
                if abs(sum(gps) - gp[0][6 + col]) > 0.02:
                    self.ex.flags.append("NOTE TIE segments %s:L%d GP %s != total %.3f" % (name, gp[1], gps, gp[0][6 + col]))
                    gps = None
            # GP judged on its own: a later table may restate segment GP while the statement kept its original cost
            # lines (RESTATED? - latest period did not tie out) -> the table that ties to the GP now held wins
            sgp = self.stmt_gp(per)
            now_gp = bool(gps) and sgp is not None and abs(sum(gps) * sc - sgp) <= 0.02
            tag_gp = tag if now_gp or "[original vintage]" in tag else tag + " [original vintage]"
            for n in range(3):
                self.put_geo("seg%d_rev" % (n + 1), per, segs[n] * sc, "%s:L%d %s (ขายและบริการ)" % (name, ri, tag), rank, now)
                if gps:
                    self.put_geo("seg%d_gp" % (n + 1), per, gps[n] * sc, "%s:L%d %s" % (name, gp[1], tag_gp), rank, now_gp)

    def stmt_gp(self, per):
        """gross profit of sales + services + contracts as now held (None when sales or cost of sales is missing)"""
        rs, cg = self.f("rev_sales", per), self.f("cogs", per)
        if rs is None or cg is None:
            return None
        return sum(self.f(k, per) or 0.0 for k in ("rev_sales", "rev_service", "rev_contract")) - \
            sum(abs(self.f(k, per) or 0.0) for k in ("cogs", "cogs_service", "cost_contract"))

    def put_geo(self, key, per, v, src, rank, now):
        """TRT geographic rows (L43, notes run after apply_restated): a table that ties to the figure now held wins over
        one that ties only to the original filing ('[original vintage]'); among equals the later filing wins - a
        comparative (rank 1) is always printed after the period's own filing (rank 0)"""
        k = "C|%s|%s" % (key, per)
        old = self.ex.facts.get(k)
        old_orig = old is not None and "[original vintage]" in old["src"]
        if old is None or (now and old_orig) or (now == (not old_orig) and rank > old["rank"]):
            if old is not None and abs(old["v"] - v) > 0.0015:
                self.ex.flags.append("RESTATED %s: latest %.3f (%s) used, original %.3f (%s)" % (k, v, src, old["v"], old["src"]))
            self.ex.facts[k] = {"v": v, "src": src, "rank": rank}
        elif now == (not old_orig) and abs(old["v"] - v) > 0.0015:
            self.ex.flags.append("CONFLICT %s: kept %.3f (%s), saw %.3f (%s)" % (k, old["v"], old["src"], v, src))

    def segments_local_export(self, lines, name, candidates, s, e, sc):
        """TOG: columns = segment 1..n | total segments | eliminations | consolidated, each [cur, prior]; external revenue
        = rows '- ในประเทศ' + '- ต่างประเทศ' (no external total row); GP row 'กำไร(ขาดทุน)ขั้นต้น'. The eliminations
        column is kept as its own last segment (inter-segment GP, as printed) so segments + eliminations = consolidated.
        Returns True when the section had this layout (handled), else False (HTECH / single-entity paths)."""
        hdr_i = next((i for i in range(s, e) if re.search(r"รวมส่วนงาน|(?i:total segments)", lines[i])
                      and re.search(r"ตัดบัญชี|(?i:eliminat)", lines[i])), None)
        if hdr_i is None or sc is None:
            return False
        hdr = [c for c in (X.row_cells(lines[hdr_i]) or []) if c.strip()]
        k_tot = next(k for k, c in enumerate(hdr) if re.search(r"รวมส่วนงาน|(?i:total segments)", c))
        seg_names = [re.sub(r"\s+", " ", c).strip() for c in hdr[:k_tot]] + ["รายการตัดบัญชีระหว่างส่วนงาน"]
        ncol = k_tot + 3                                   # segments + total + eliminations + consolidated
        rows = {}
        for i in range(hdr_i + 1, e):
            cells = X.row_cells(lines[i])
            if not cells:
                continue
            lab = label(cells, True).strip()
            v = nums(cells)
            if re.match(r"กำไร\s*(\(ขาดทุน\))?\s*ขั้นต้น|(?i:gross profit)", lab) and len(v) == 2 * (k_tot + 1):
                # TOG Q3-2568: GP printed for the segments and consolidated only (total / eliminations blank)
                v = v[:2 * k_tot] + [None, None, None, None] + v[2 * k_tot:]
            if len(v) != 2 * ncol:
                if rows.get("gp"):
                    break                                  # next table (9M / geographic) starts
                continue
            if re.match(r"-?\s*(ในประเทศ|(?i:local))", lab):
                rows["loc"] = (v, i + 1)
            elif re.match(r"-?\s*(ต่างประเทศ|(?i:export))", lab):
                rows["exp"] = (v, i + 1)
            elif re.match(r"กำไร\s*(\(ขาดทุน\))?\s*ขั้นต้น|(?i:gross profit)", lab):
                rows["gp"] = (v, i + 1)
                break
        if not all(k in rows for k in ("loc", "exp", "gp")):
            self.ex.flags.append("NOTE segments %s:L%d local/export layout incomplete %s" % (name, hdr_i + 1, sorted(rows)))
            return True
        self.segment_names = {n + 1: nm for n, nm in enumerate(seg_names)}
        (lv, li), (xv, xi), (gv, gi) = rows["loc"], rows["exp"], rows["gp"]
        ext = [lv[j] + xv[j] for j in range(2 * ncol)]
        for col, rank in ((0, 0), (1, 1)):
            segs = [ext[2 * n + col] for n in range(k_tot)]
            cons = ext[2 * (k_tot + 2) + col]
            if abs(sum(segs) - cons) > 1.0:
                self.ex.flags.append("NOTE TIE segments %s:L%d external %s != consolidated %.3f" % (name, li, segs, cons))
                continue
            tol = TOL if sc < 1 else 1.0 + TOL             # FY notes in ล้านบาท are rounded (TOG FY-2564: 1,838 vs 1,837.578)
            hit = [p for p in candidates if self.f("rev_sales", p) is not None and abs(cons * sc - self.f("rev_sales", p)) <= tol]
            if len(hit) != 1:
                self.ex.flags.append("NOTE segments %s:L%d total %.3f matches %s of %s - skipped" % (
                    name, li, cons * sc, hit or "no period", candidates))
                continue
            per, tag = hit[0], "current" if col == 0 else "comparative"
            gcons = gv[2 * (k_tot + 2) + col]
            gel = gv[2 * (k_tot + 1) + col]
            gsrc = ""
            if gel is None:                                # eliminations not printed: consolidated - segments (arithmetic)
                gel = gcons - sum(gv[2 * n + col] for n in range(k_tot))
                gsrc = " (ตัดบัญชี = งบรวม − ส่วนงาน)"
            gps = [gv[2 * n + col] for n in range(k_tot)] + [gel]
            if abs(sum(gps) - gcons) > 1.0:
                self.ex.flags.append("NOTE TIE segments %s:L%d GP %s != consolidated %.3f" % (name, gi, gps, gv[2 * (k_tot + 2) + col]))
                gps = None
            for n in range(k_tot + 1):
                self.put("seg%d_rev" % (n + 1), per, (segs[n] if n < k_tot else 0.0) * sc,
                         "%s:L%d+L%d %s (ในประเทศ + ต่างประเทศ)" % (name, li, xi, tag), rank)
                if gps:
                    self.put("seg%d_gp" % (n + 1), per, gps[n] * sc, "%s:L%d %s%s" % (name, gi, tag, gsrc if n == k_tot else ""), rank)
        return True

    def segments(self, lines, name, candidates):
        """candidates: period keys this notes file can hold (current + comparative, each duration)"""
        if self.group:
            return self.segments_group(lines, name, candidates)
        for t, s, e in find(lines, r"ส่วนงาน"):
            for i in range(s, e):
                if re.search(r"ส่วนงาน(ที่รายงาน)?(เพียง)?\s*ส่วนงานเดียว|ในส่วนงานเดียว|single (reportable|operating) segment",
                             lines[i], re.I):
                    self.single_segment = "%s:L%d" % (name, i + 1)     # newest file read last wins (L28)
                    break
            sc = unit_in(lines, s, e)
            names = [re.sub(r"\s+", " ", ln.strip()) for ln in lines[s:e]
                     if re.match(r"^\s*ส่วนงาน\S+", ln) and not ln.startswith("|") and len(ln.strip()) < 80]
            if names:
                self.segment_names = {i + 1: n for i, n in enumerate(names)}
            for i in range(s, e):
                cells = X.row_cells(lines[i])
                if not cells or not re.match(r"รายได้จากสัญญาที่ทำกับลูกค้า|รายได้จากการขาย", cells[0] or ""):
                    continue
                v = nums(cells)
                if len(v) < 4 or sc is None:
                    continue
                nseg = len(v) - 3
                total = v[nseg]
                if abs(sum(v[:nseg]) - total) > 1.0:
                    self.ex.flags.append("NOTE TIE segments %s:L%d segments %s != total %s" % (name, i + 1, v[:nseg], total))
                    continue
                hit = [p for p in candidates if self.f("rev_sales", p) is not None and abs(total * sc - self.f("rev_sales", p)) <= TOL]
                if len(hit) != 1:
                    self.ex.flags.append("NOTE segments %s:L%d total %.3f matches %s of %s - skipped" % (
                        name, i + 1, total * sc, hit or "no period", candidates))
                    continue
                per, rank = hit[0], 0 if hit[0] == candidates[0] or hit[0] in candidates[::2] else 1
                gp = None
                for j in range(i + 1, min(i + 8, e)):
                    c2 = X.row_cells(lines[j])
                    if c2 and re.match(r"กำไรขั้นต้น", c2[0] or ""):
                        gp = (nums(c2), j + 1)
                        break
                for n in range(nseg):
                    self.put("seg%d_rev" % (n + 1), per, v[n] * sc, "%s:L%d" % (name, i + 1), rank)
                    if gp and len(gp[0]) >= nseg:
                        self.put("seg%d_gp" % (n + 1), per, gp[0][n] * sc, "%s:L%d" % (name, gp[1]), rank)
            return

    # --------------------------------------------------------------- BOI (annual)
    def boi(self, lines, name, cur, prior):
        for t, s, e in find(lines, r"การส่งเสริมการลงทุน"):
            sc = unit_in(lines, s, e)
            got = {}
            for i in range(s, e):
                cells = X.row_cells(lines[i])
                if not cells or not cells[0]:
                    continue
                key = next((k for k, rx in BOI_ROWS if re.match(rx, cells[0].strip())), None)
                v = nums(cells)
                if key and len(v) == 6 and key not in got:
                    got[key] = (v, i + 1)
            if "total" not in got or sc is None:
                continue
            v, ln = got["total"]
            for col, (per, rank) in enumerate(((cur, 0), (prior, 1))):
                rs = self.f("rev_sales", per)
                if rs is None or abs(v[4 + col] * sc - rs) > TOL:
                    self.ex.flags.append("NOTE TIE boi %s:L%d total %.3f != rev_sales %s %s" % (name, ln, v[4 + col] * sc, per, rs))
                    continue
                for key, (vv, l2) in got.items():
                    src = "%s:L%d %s" % (name, l2, "current" if col == 0 else "comparative")
                    self.put("boi_rev_%s" % key, per, vv[col] * sc, src, rank)
                    self.put("nonboi_rev_%s" % key, per, vv[2 + col] * sc, src, rank)
                    if key != "total":
                        self.put("rev_%s" % key, per, vv[4 + col] * sc, src, rank)
            return

    def tax_boi(self, lines, name, cur, prior):
        for t, s, e in find(lines, r"^ภาษีเงินได้"):
            sc = unit_in(lines, s, e)
            for i in range(s, e):
                cells = X.row_cells(lines[i])
                if cells and re.match(r"การส่งเสริมการลงทุน", cells[0] or ""):
                    v = nums(cells)
                    if len(v) == 2 and sc:
                        for col, (per, rank) in enumerate(((cur, 0), (prior, 1))):
                            self.put("tax_boi", per, v[col] * sc, "%s:L%d %s" % (name, i + 1, "current" if col == 0 else "comparative"), rank)
                    return

    # --------------------------------------------------------------- one notes file
    def run_file(self, path, period, t, table=None):
        lines = Path(path).read_text(encoding="utf-8", errors="ignore").split("\n")
        name = Path(path).name
        kind, q, be = __import__("fiscal").parse_period(period)
        bs_cur = X.ce_key("FY-%d" % be if kind == "FY" else "Q%d-%d" % (q, be))
        bs_prior = X.ce_key("FY-%d" % (be - 1))
        self.inventory(lines, name, bs_cur, bs_prior)
        if kind == "FY":
            fy, fyp = X.ce_key("FY-%d" % be), X.ce_key("FY-%d" % (be - 1))
            self.nature(lines, name, fy, fyp)
            self.boi(lines, name, fy, fyp)
            self.tax_boi(lines, name, fy, fyp)
            cands = [fy, fyp]
        else:
            cands = [X.ce_key("Q%d-%d" % (q, be)), X.ce_key("Q%d-%d" % (q, be - 1))]
            if q > 1:
                cands += [X.ce_key("%dM-%d" % (3 * q, be)), X.ce_key("%dM-%d" % (3 * q, be - 1))]
        self.segments(lines, name, cands)


def notes_files(tdir):
    """{period: path} Thai notes .txt per period (same Thai-first rule as the statements)"""
    import lake_adapter as la
    import fiscal
    by = {}
    for p in sorted((Path(tdir) / "filings").glob("*_FS_*.txt")):
        f = la.parse(p)
        if f and f["type"] == "FS" and la.thai_sub(f["sub"]) == "notes":
            by.setdefault(f["period"], []).append(f)
    out = {}
    for per, fs in by.items():
        thai = [f for f in fs if not la.is_english(f)]
        out[per] = max(thai or fs, key=lambda f: (f["ver"], f["date"]))["path"]
    return dict(sorted(out.items(), key=lambda kv: fiscal.sort_key(kv[0])))


def run(ex, tdir, table=None):
    n = Notes(ex)
    files = notes_files(tdir)
    for per, path in files.items():
        n.run_file(path, per, ex.t, table)
    return n, files


if __name__ == "__main__":
    t = (sys.argv[1] if len(sys.argv) > 1 else "TMW").upper()
    import lake_adapter as la
    ex, _ = X.extract(t, la.LAKE / "TH" / t)
    before = set(ex.facts)
    n, files = run(ex, la.LAKE / "TH" / t)
    new = sorted(set(ex.facts) - before)
    print("%d notes files, %d note facts, segments %s" % (len(files), len(new), n.segment_names))
    for k in new:
        if k.endswith(("FY2025", "2026Q2")):
            print(" ", k, round(ex.facts[k]["v"], 3), ex.facts[k]["src"])
    for fl in ex.flags:
        if fl.startswith("NOTE"):
            print("  FLAG", fl)
