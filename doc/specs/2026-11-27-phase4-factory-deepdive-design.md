# Phase 4 — factory annual deep-dive (Mode 1, S6–S9): design + plan

เจ้าของอนุมัติ 27 พ.ย. 2569 ("อนุมัติ ลุยเลย") · ฐาน: `.claude/skills/js_th_factory/references/factory_playbook.md`

## Intent
รายงานประจำปีฉบับแรกของ TMW ที่เรียงตามลำดับความสำคัญ 1–5 ของเจ้าของ ทุกตัวเลขมาจาก data pack / FACTS หรือมี `src`;
ไม่มีมูลค่าเหมาะสมจนกว่า `valuation.approved` (L20, L24); ไม่มี phase ของ K. Pop (ใช้ guru ตาม `phase_lens`);
ไม่มี peer เมื่อ assumptions `peers` ว่าง. หุ้นโรงพยาบาล (RJH, VIH) ต้องเหมือนเดิมทุกไบต์.

## Approaches
1. **(เลือก) โมดูลโรงงานแยก** `render_deepdive_factory.py` (check + render) ยืม `render_quarterly` (ตัวตรวจตัวเลข, md→html, next_version);
   `deepdive.py check/render` แยกทางด้วย `factory_stock()` เดิม — ไม่แตะโค้ดโรงพยาบาล
2. เพิ่มโหมดโรงงานใน `render_deepdive.py` — เสี่ยงต่อไบต์ของโรงพยาบาล, เงื่อนไขกระจาย
3. ต่อยอด `quarterly_factory` — ไม่มีมุมหลายปี / capacity / คู่ค้า

## Report sections (เจ้าของอนุมัติ)
§0 สรุป (headline, summary, pivot, expectation = ค่าทวีคูณปัจจุบันเท่านั้น, pending) · §1 สินค้าที่ทำกำไรมากที่สุด + leading (CIPA, Tier 3) ·
§2 วัตถุดิบ · §3 SG&A · §4 กำลังการผลิต (ทุกแถวมี src; ไม่เปิดเผย = บอก) · §5 คู่แข่ง/คู่ค้า/สินค้าทดแทน · §6 มุมมอง guru ·
§7 งบหลายปี + เงินสด/capex/ปันผล · §8 ค่าทวีคูณปัจจุบัน (ไม่ประเมินมูลค่า) · §9 ตรวจสอบ (checks, flags + explanations, conflicts, ปัญหา check)

## `check` (factory)
1. ตัวเลขในข้อความเปล่าต้องอยู่ใน data pack หรือ FACTS.md (`[คำนวณ: …]` ข้ามได้) ไม่งั้นต้องมี `src` หรือ `external`
2. งวด (L17): ป้ายงวดของบริษัท (FY2568, Q2/2569, 6M/2569) ครั้งแรกในแต่ละข้อความต้องตามด้วยช่วงเดือนในวงเล็บ เมื่อปีบัญชีไม่ใช่ธันวาคม;
   ป้ายคีย์ json แบบ ค.ศ. (FY2025, 2026Q2) ห้ามใช้ในข้อความ
3. tier: `src` ที่ `tiers.tier_of` = T3 ต้อง `external: true`; T2 ต้องมีคำว่า "Tier 2" ในข้อความหรือ `"tier": 2`
4. ก่อน `valuation.approved`: ห้ามคำ มูลค่าเหมาะสม / ราคาเป้าหมาย / fair value / target price (regex เดียวกับ preflight)
5. ห้ามชื่อ phase ของ K. Pop นอก `guru_view` / `conflicts` (เจ้าของ 27 พ.ย. 2569)
6. peers ว่าง → ห้ามคีย์ `peers_notes`
7. คีย์บังคับ: headline, summary, verdict, profit_engine, raw_materials, sga, capacity, market; leading / capacity.rows ต้องมี src;
   guru_view ครบทุก guru ที่มีโน้ต (src ใน analyst_notes, verdict ถูก); ทุก flag มี explanation; pivot / pending / conflicts ครบช่อง
8. อักขระควบคุม (L11)

## Plan (native, TDD)
| # | งาน | ไฟล์ | เทสต์ |
|---|---|---|---|
| 1 | narrative schema + taxonomy + question bank | `references/factory_narrative_schema.md`, `factory_taxonomy.md`, `question_bank_factory.md` | — (เอกสาร) |
| 2 | `check(p, nar, facts=None) -> list[str]`, `facts_numbers(path) -> (amounts, pcts)` | `scripts/render_deepdive_factory.py` | `tests/test_deepdive_factory_report.py` กฎ 1–8 |
| 3 | `build_md(p, nar, problems) -> str`, `write(p, nar, outdir, problems, version) -> (md, html)`; stem `<T>_DeepDive_Report_<BE ปีบัญชีล่าสุด>` (lake_adapter --publish ใช้ได้เลย) | เดียวกัน | sections §0–§9 ตามลำดับ, ไม่มีคำมูลค่าเหมาะสม, auto narrative ติดป้าย |
| 4 | `deepdive.py check/render` → factory path (render เรียก `preflight.gate`) | `scripts/deepdive.py` | เทสต์ dispatch; RJH ไบต์เดิม |
| 5 | SKILL.md lanes โรงงาน, `gates.md` ข้อโรงงาน, `assets/thesis_TEMPLATE_factory.md` | เอกสาร | — |
| 6 | TMW narrative (writer lanes) → check CLEAN → render v1 | `work\TMW\report\` | รันจริง |
| 7 | pytest ทั้งชุด, RJH/VIH byte check, BLUEPRINT แถว 4, commit | | |

## Review focus
- narrative ที่ไม่มี (`--auto`) ต้อง render ได้พร้อมป้าย "ร่างอัตโนมัติ"
- pack ไม่มี leading / ไม่มี guru → section แสดง "ไม่มีข้อมูล" ไม่ crash
- ปีบัญชีธันวาคม (หุ้นโรงงานอื่น) → ไม่บังคับวงเล็บช่วงเดือน
- ตัวเลขปี พ.ศ. / วันที่ไทยในข้อความ ไม่ถูกนับเป็นตัวเลขผิด
