r"""one_report_factory.py - annual tables from the One Report (Tier 1) for the workbook tab "รายได้ตามประเทศ" (owner 1 Dec 2569).

    python -X utf8 one_report_factory.py HTECH            # -> work\HTECH\report\HTECH_one_report.json
    python -X utf8 one_report_factory.py HTECH --print

Blocks (every value carries file:line; the newest One Report that shows a year wins, older editions only fill gaps):
  1 geo   revenue by country (พันบาท -> ล้านบาท): total, domestic, foreign, PH SG MY ID VN US
  2 ind   revenue share by customer industry (%): parent company (บริษัทใหญ่) and whole group are SEPARATE tables
  3 cap   capacity (pieces), actual output and utilisation per plant (HTECH, HM, HV, MDP)
The geo total is tied to the statements' revenue in the workbook (check row); an older edition that counted other
income (One Report 2565 "รายได้รวม") therefore shows up as a difference instead of being mixed in silently.
"""
import argparse, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
JS = json.loads((HERE.parent / "js_config.json").read_text(encoding="utf-8"))
CFG = json.loads(Path(r"D:\.AI\mydata_bot\config\config.json").read_text(encoding="utf-8"))
WORK = Path(JS["work_root"])
LAKE = Path(CFG["data_lake_dir"]) / "TH"

GEO = [("geo_total", r"^รายได้(จากการดำเนินงาน)?รวม \(พันบาท\)"), ("geo_dom", r"^รายได้จากในประเทศ \(พันบาท\)"),
       ("geo_for", r"^รายได้จากต่างประเทศ \(พันบาท\)"), ("geo_ph", r"ฟิลิปปินส์ \(พันบาท\)"), ("geo_sg", r"สิงคโปร์ \(พันบาท\)"),
       ("geo_my", r"มาเลเซีย \(พันบาท\)"), ("geo_id", r"อินโดนีเซีย \(พันบาท\)"), ("geo_vn", r"เวียดนาม \(พันบาท\)"),
       ("geo_us", r"สหร.*อเมริกา \(พันบาท\)")]
IND = [("auto", r"ยานยนต์"), ("hdd", r"HDD"), ("other", r"อื่น")]
PLANT = [("htech", r"แฮลเซี่ยน เทคโนโลยี่"), ("hm", r"แฮลเซี่ยน เมทอล|“HM”"), ("hv", r"Vietnam|“HV”"), ("mdp", r"Mastertech|“MDP”")]
FLAGS = []
NUM = re.compile(r"^\s*-?[\d,]+(\.\d+)?\s*%?\s*$")


def num(s):
    return float(s.replace(",", "").replace("%", "").strip())


def norm(s):
    return s.replace("ํา", "ำ").replace(" ำ", "ำ").replace("ส า", "สา").strip()


def reports(t, lake=None):
    """main One Report text files (and the 'structure' extract), newest report year first"""
    fd = (Path(lake) if lake else LAKE / t) / "filings"
    fs = [p for p in fd.glob("*_One-Report_25??*.txt") if not re.search(r"_(esg|en)", p.stem)]
    return sorted(fs, key=lambda p: (p.stem.split("_One-Report_")[1][:4], p.name), reverse=True)


def years_after(lines, i, n=3):
    ys, j = [], i + 1
    while j < len(lines) and len(ys) < n and j < i + 8:
        m = re.fullmatch(r"(ปี\s*)?(25\d\d)", lines[j].strip())
        if m:
            ys.append(int(m.group(2)))
        j += 1
    return ys, j


def nums_after(lines, j, n, stop=40):
    out, k = [], j + 1
    while k < len(lines) and len(out) < n and k < j + stop:
        if NUM.match(lines[k]):
            out.append((num(lines[k]), k + 1))
        k += 1
    return out


def ce(be):
    return "FY%d" % (be - 543)


def put(facts, key, be, v, src):
    k = "C|%s|%s" % (key, ce(be))
    if k not in facts:                                   # newest report first: an older edition only fills gaps
        facts[k] = {"v": v, "src": src}


def parse_geo(lines, name, facts):
    for i, ln in enumerate(lines):
        if not norm(ln).startswith("โครงสร้างรายได้จากในประเทศและจากต่างประเทศ"):
            continue
        ys, j = years_after(lines, i)
        if len(ys) != 3:
            continue
        for k in range(j, min(j + 120, len(lines))):
            lab = norm(lines[k])
            if lab.startswith("รายได้อื่น"):
                break
            for key, rx in GEO:
                if re.search(rx, lab):
                    vals = nums_after(lines, k, 3)
                    if len(vals) == 3:
                        for be, (v, ln_no) in zip(ys, vals):
                            put(facts, key, be, v / 1000, "%s:L%d" % (name, ln_no))
                    break
        return True
    return False


def parse_ind(lines, name, facts):
    found = 0
    for i, ln in enumerate(lines):
        s = norm(ln)
        who = "par" if "บริษัทใหญ่ มีสัดส่วนการขายไปยังกลุ่มลูกค้าในอุตสาหกรรม" in s else \
              "grp" if s.startswith("ทั้งกลุ่มบริษัทมีสัดส่วนการขายไปยังกลุ่มลูกค้าในอุตสาหกรรม") else None
        if not who:
            continue
        for h in range(i + 1, min(i + 30, len(lines))):
            if norm(lines[h]) == "กลุ่มอุตสาหกรรม":
                ys, j = years_after(lines, h)
                if len(ys) != 3:
                    break
                for k in range(j, min(j + 20, len(lines))):
                    lab = norm(lines[k])
                    for key, rx in IND:
                        if lab.startswith("อุตสาหกรรม") and re.search(rx, lab):
                            vals = nums_after(lines, k, 3, stop=5)
                            for be, (v, ln_no) in zip(ys, vals):
                                put(facts, "ind_%s_%s" % (who, key), be, v / 100, "%s:L%d" % (name, ln_no))
                found += 1
                break
    return found


def plant_of(text):
    for key, rx in PLANT:
        if re.search(rx, text):
            return key
    return None


def parse_cap(lines, name, be, facts):
    n = 0
    # detailed tables (One Report 2564-2566): company line, 'ประเภทสินค้า', products..., 'รวม' cap actual util
    for i, ln in enumerate(lines):
        if norm(ln).startswith("ประเภทสินค้") and i > 0:
            p = plant_of(lines[i - 1])
            if not p:
                continue
            # totals = sum of the product rows (the printed 'รวม' row has company typos: 2564 columns swapped,
            # 2565 '536.640' with dots); the printed total is only compared and flagged
            cap = out = 0.0
            k, first, last = i + 1, None, None
            while k < min(i + 40, len(lines)):
                s = lines[k].strip()
                if s == "รวม":
                    break
                vals = nums_after(lines, k, 3, stop=4) if s and not NUM.match(s) else []
                if len(vals) == 3 and all(v[1] - 1 <= k + 4 for v in vals) and not s.startswith(("(", "ก ", "ปริม", "อัตร")):
                    cap += vals[0][0]
                    out += vals[1][0]
                    first, last = first or vals[0][1], vals[1][1]
                    k = vals[2][1]
                    continue
                k += 1
            if cap:
                src = "%s:L%d-%d (รวมจากแถวสินค้า)" % (name, first, last)
                put(facts, "cap_%s" % p, be, cap, src)
                put(facts, "out_%s" % p, be, out, src)
                put(facts, "util_%s" % p, be, out / cap, src)
                n += 1
                tot = nums_after(lines, k, 2, stop=3) if k < len(lines) and lines[k].strip() == "รวม" else []
                pr = [float(re.sub(r"[.,]", "", lines[x - 1].strip())) for _, x in tot]
                if len(pr) == 2 and (abs(pr[0] - cap) > 1 or abs(pr[1] - out) > 1):
                    FLAGS.append("CAP TOTAL %s %s: printed 'รวม' %s vs sum of products %.0f / %.0f (%s:L%d)"
                                 % (p, ce(be), " / ".join("%.0f" % x for x in pr), cap, out, name, k + 1))
    # summary table (One Report 2568): 'กำลังการผลิตของ <company> ... (ชิ้น)' capacity, % used
    for i, ln in enumerate(lines):
        if not norm(ln).startswith("กำลังการผลิตของ บริษัท"):
            continue
        txt, k = ln, i
        while "(ชิ้น)" not in txt and k < i + 4:
            k += 1
            txt += " " + lines[k]
        p = plant_of(txt)
        vals = nums_after(lines, k, 2, stop=3)
        if p and len(vals) == 2:
            put(facts, "cap_%s" % p, be, vals[0][0], "%s:L%d" % (name, vals[0][1]))
            put(facts, "util_%s" % p, be, vals[1][0] / 100, "%s:L%d" % (name, vals[1][1]))
            n += 1
    return n


def build(t, lake=None):
    facts, used = {}, []
    del FLAGS[:]
    for p in reports(t, lake):
        lines = p.read_text(encoding="utf-8", errors="ignore").split("\n")
        be = int(p.stem.split("_One-Report_")[1][:4])
        g = parse_geo(lines, p.name, facts)
        i = parse_ind(lines, p.name, facts)
        c = parse_cap(lines, p.name, be, facts)
        used.append({"file": p.name, "geo": g, "ind_tables": i, "cap_rows": c})
    years = sorted({k.split("|")[2] for k in facts})
    return {"ticker": t, "tier": 1, "facts": facts, "files": used, "years": years, "flags": list(FLAGS)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ticker")
    ap.add_argument("--print", action="store_true")
    a = ap.parse_args(argv)
    t = a.ticker.upper()
    d = build(t)
    if a.print:
        for k in sorted(d["facts"]):
            print("%-24s %14.4f  %s" % (k, d["facts"][k]["v"], d["facts"][k]["src"]))
        for f in d["files"]:
            print(f)
        for f in d["flags"]:
            print("FLAG", f)
        return 0
    out = WORK / t / "report" / ("%s_one_report.json" % t)
    out.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote %s (%d facts, years %s)" % (out, len(d["facts"]), ", ".join(d["years"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
