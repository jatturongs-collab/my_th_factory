r"""fs_notes_factory.py - factory note tables from the lake notes .txt (phase 3b), called by extract_fs_lake.py.

    python -X utf8 fs_notes_factory.py TMW          # print what each note gives per period (no file written)

Every table is tied to the statements before it is kept (a failed tie = flag, value dropped - never guessed):
  inventory  note 'สินค้าคงเหลือ': FG / WIP / RM / in transit - cost, NRV write-down, net    tie: net total = BS inventory
  nature     note 'ค่าใช้จ่ายตามลักษณะ' (annual notes): main expense lines                     no total in the note: listed only
  segments   note '... จำแนกตามส่วนงาน': revenue + segment gross profit per segment           tie: segment total = rev_sales;
             the period of each table is the statement period whose rev_sales equals its total (tables are not dated)
  boi        note 'การส่งเสริมการลงทุน': sales by promoted / non-promoted x domestic / export  tie: total = rev_sales (FY)
  tax_boi    tax reconciliation row 'การส่งเสริมการลงทุน' (tax effect of BOI, annual notes)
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
INV_ROWS = [("inv_fg", r"สินค้าสำเร็จรูป"), ("inv_wip", r"งานระหว่างทำ|สินค้าระหว่างผลิต"),
            ("inv_transit", r"(สินค้า|วัตถุดิบ)ระหว่างทาง"), ("inv_rm", r"วัตถุดิบ"),
            ("inv_supplies", r"วัสดุ|อะไหล่"), ("inv_allow", r"หัก\s*:?\s*ค่าเผื่อ"),
            ("inv_net", r"(รวม)?สินค้าคงเหลือ\s*-?\s*สุทธิ"), ("inv_total", r"รวม")]
NATURE = [("exp_chg_inv", r"การเปลี่ยนแปลงในสินค้า"), ("exp_mold", r"ซื้อแม่พิมพ์"),
          ("exp_rm", r"วัตถุดิบ\s*และ\s*วัสดุ|วัตถุดิบใช้ไป"),
          ("exp_staff", r"ค่าใช้จ่าย(เกี่ยวกับ)?(ผลประโยชน์)?พนักงาน|เงินเดือน"),
          ("exp_repair", r"ค่าซ่อมแซม"), ("exp_inv_allow", r"ค่าเผื่อการลดมูลค่า|ขาดทุนจากการลดมูลค่า"),
          ("exp_fire_loss", r"ผลเสียหายจากไฟไหม้"), ("exp_mgmt", r"ค่าตอบแทนผู้บริหาร"),
          ("exp_da", r"ค่าเสื่อมราคา"), ("exp_utilities", r"ค่าสาธารณูปโภค"), ("exp_freight", r"ค่าขนส่ง"),
          ("exp_tech_fee", r"ค่าบริการทางเทคนิค|ค่าธรรมเนียมทางเทคนิค|ค่าสิทธิ"), ("exp_directors", r"ค่าตอบแทนกรรมการ")]
BOI_ROWS = [("dom", r"รายได้จากการขาย\s*ในประเทศ|รายได้ในประเทศ"), ("exp", r"รายได้จากการส่งออก|รายได้ต่างประเทศ"),
            ("total", r"รวมรายได้จากการขาย|รวมรายได้")]
TOL = 0.002


def sections(lines):
    """[(title, start, end)] for numbered note headings (non-table lines)"""
    heads = []
    for i, ln in enumerate(lines):
        if ln.startswith("|"):
            continue
        m = HEAD_RX.match(ln)
        if m and len(m.group(2)) > 2 and not m.group(2)[0].isdigit():
            heads.append((m.group(2).strip(), i))
    out = []
    for k, (t, s) in enumerate(heads):
        out.append((t, s, heads[k + 1][1] if k + 1 < len(heads) else len(lines)))
    return out


def find(lines, rx):
    return [(t, s, e) for t, s, e in sections(lines) if re.search(rx, t)]


def unit_in(lines, s, e, default=None):
    for ln in lines[s:e]:
        m = X.UNIT_RX.search(ln)
        if m:
            return X.UNIT_SCALE[m.group(2).lower()]
    return default


def nums(cells):
    return [v for v in (X.parse_num(c) for c in cells[1:]) if v is not None]


class Notes:
    def __init__(self, ex):
        self.ex = ex                       # extract_fs_lake.Extractor (facts, flags, put)
        self.segment_names = {}
        self.single_segment = None         # src of 'ดำเนินกิจการในส่วนงานเดียว' (UTP) - no segment table to expect

    def f(self, key, per):
        v = self.ex.facts.get("C|%s|%s" % (key, per))
        return None if v is None else v["v"]

    def put(self, key, per, v, src, rank):
        self.ex.put("C|%s|%s" % (key, per), v, src, rank)

    # --------------------------------------------------------------- inventory
    def inventory(self, lines, name, cur, prior):
        for t, s, e in find(lines, r"^สินค้าคงเหลือ"):
            sc = unit_in(lines, s, e)
            got = {}
            for i in range(s, e):
                cells = X.row_cells(lines[i])
                if not cells or not cells[0]:
                    continue
                key = next((k for k, rx in INV_ROWS if re.match(rx, cells[0].strip())), None)
                v = nums(cells)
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
    def nature(self, lines, name, cur, prior):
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
    def segments(self, lines, name, candidates):
        """candidates: period keys this notes file can hold (current + comparative, each duration)"""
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
