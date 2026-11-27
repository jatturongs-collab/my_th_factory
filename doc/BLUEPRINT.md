# Blueprint — my_th_factory (วิเคราะห์หุ้นโรงงานไทย)

ภาพรวมว่าระบบต่อกันอย่างไร ความรู้อยู่ที่ไหน และบทเรียนเดินทางอย่างไร
กฎที่ต้องทำตามอยู่ที่ `AGENTS.md`; เอกสารนี้อธิบาย ไม่ได้ออกกฎใหม่ อัปเดต 27 พ.ย. 2569
ต้นแบบ: `D:\.AI\my_project\my_th_hospital\doc\BLUEPRINT.md` (fork 26 พ.ย. 2569)

---

## 1. โซน

| โซน | ที่อยู่ | หน้าที่ |
|---|---|---|
| Data lake | `D:\data_lake\TH\<T>\` | เอกสารต้นฉบับ: `filings\` (Tier 1), `transcripts\` (+`cv\`, Tier 2), `references\` (Tier 3, `guru\`, `thesis.md`, `source_notes.md`) |
| Fetch bot | `D:\.AI\mydata_bot\` | ดึงเอกสาร, ตั้งชื่อ (`make_name()`), `INDEX.csv`, `manifest.json`, รอบบัญชี `config\fiscal_year_end.csv`, staging (factsheet) |
| Seed เดิม | `G:\My Drive\00_AI_Project\Thstock\<T>\` | อ่านอย่างเดียว ใช้เฉพาะที่ lake ยังไม่มี |
| Skill | `.claude\skills\js_th_factory\` | สคริปต์ + references + SKILL.md (fork จาก `js_th_hospital`) |
| Work | `work\<T>\` | ไฟล์ทำงานที่สร้างใหม่ได้ (`_ADAPTER.json` บอกที่มา) |
| Reports | `reports\<T>\` | ผลงาน: รายงานทุกเวอร์ชัน, FACTS, nlm_qa/brief, ledger, assumptions ที่เจ้าของอนุมัติ |
| NotebookLM | notebook ชื่อ `<T>` | เฉพาะ filings + transcripts (ผ่าน `_nlm_staged\`) |

## 2. Pipeline และตำแหน่งด่าน (เหมือน hospital + สิ่งที่โรงงานเพิ่ม)

| ขั้น | ทำอะไร | ด่าน (บังคับ) |
|---|---|---|
| S0 | `lake_adapter.py` สร้าง work; `source_ledger.py` รายการแหล่งข้อมูล | ledger แสดงเจ้าของก่อนเขียน; ฉบับอังกฤษที่มีฉบับไทย = ข้าม |
| S1 | `extract_fs_lake.py` (+ `fs_notes_factory.py`) → `build_finance_sheet` (10 แท็บ) | tie-out ใน extractor = 0 failed; `check_workbook.py` CLEAN |
| S2 | `deepdive.py data` → digest | `preflight.py <T> <Q>` (+ ข้อ 11 FISCAL) — FAIL = หยุดถามเจ้าของ; ปลดได้ทางเดียว `reports\<T>\waivers.md` ที่เจ้าของเขียน |
| S3 | NotebookLM Q&A (`nlm_ask.py`, `question_bank_factory.md`) → `nlm_qa.md` / `nlm_brief.md` | ตัวเลขที่ใช้ต้อง ✓ ใน lake |
| S4 | guru DIGEST (cache) | — |
| S5 | `build_facts.py` → FACTS.md | — |
| S6 | writers A/B/C + P → `merge_lanes.py` (โรงงาน: lanes ตาม priority 1–5, `factory_narrative_schema.md`) | ห้ามเปิดไฟล์ lake เอง |
| S7 | ledger `--check` → `deepdive.py check` → render → workbook → publish | ledger OK; check CLEAN; preflight บังคับในสคริปต์ |
| S8 | gates: critic + omission | แก้ 1 รอบ |
| S9 | `thesis.md` | เจ้าของอนุมัติทุกการเปลี่ยน |

**Mode 1 (annual)** รันเมื่อเริ่มติดตามหุ้น หรือปีละครั้งหลัง One-Report ของปีบัญชีนั้นออก — วันเปิดรอบคำนวณจากเดือนปิดงบของหุ้น (TMW ปิด มี.ค., One-Report ออกปลาย มิ.ย.) ไม่ใช่ 1 พ.ค. ตายตัว (`fiscal.annual_open`: วันที่ 1 ของเดือนที่ 5 หลังปิดงบ → ธ.ค. = 1 พ.ค., TMW มี.ค. = 1 ส.ค.)
**ตัวชี้นำ (หุ้นชิ้นส่วนกล้อง, เจ้าของสั่ง 26 พ.ย. 2569)** `leading_cipa.py <T>` → `reports\<T>\<T>_leading_<Q>.md`: CIPA (Tier 3, `etc\sectors\Digital-camera\cipa\cipa_monthly.csv`) รวมตามไตรมาสบัญชี, ทดสอบย้อนหลังกับรายได้ส่วนงาน, nowcast ไตรมาสที่ยังไม่มีงบ, สมมติฐาน 1–2 ไตรมาสข้างหน้า → thesis.md ส่วนที่ 4 (เขียนก่อนงบ ให้คะแนนหลังงบ)
**Mode 2 (quarterly)** ทุกไตรมาส: FS/MD&A ขาด = STOP; Oppday ขาด = FLAG; ไตรมาส 4 = FY − 9M (TMW ไม่มี MD&A Q4 แยก)
**CIPA อัตโนมัติ (เจ้าของสั่ง 27 พ.ย. 2569)** `quarterly.py data` เรียก bot `mydata_bot\scripts\cipa.py --fetch --apply` ทุกครั้ง (หน้า www.cipa.jp/e/stats/dc.html → ลิงก์ "GRAPH" dw-YYYYMM + ตารางเดือนล่าสุด d-YYYYMM; ดาวน์โหลดเฉพาะเดือนที่ lake ยังไม่มี ไม่ทับ; TLS ของเว็บต้อง SECLEVEL=1 แต่ยังตรวจใบรับรอง) → เดือนใหม่ = flag `CIPA_UPDATED` ให้รัน `leading_cipa.py` + `data` ใหม่; ดึงไม่ได้ = `CIPA_FETCH`; ไฟล์เก่ากว่าวันนี้ − 2 เดือน = `CIPA_STALE`
**กราฟ (เจ้าของสั่ง 27 พ.ย. 2569)** `tearsheet.py` เป็นตัวสร้างกราฟตัวเดียวของหุ้นโรงงาน: หน้าเดียว A3 (`<T>_tearsheet_<Q>-vN.html`) + panel ที่ฝังในรายงาน (`tearsheet.swap` แทนที่ `⟦ts:<key>⟧`; .md มีบรรทัดชี้) — Mode 2: §3 สรุปผลประกอบการล่าสุด, §4 รายได้/ส่วนแบ่ง GP แยกส่วนงาน, §5 สินค้าคงเหลือ vs ลูกหนี้/DIO, §7 หน้า 1 ของกราฟ CIPA; Mode 1: §1 ส่วนงาน, §2 สินค้าคงเหลือ/DIO, §7 รายปี + ปันผล (tearsheet ถึง Q4 ของปีบัญชีล่าสุด); render เขียน tearsheet คู่รายงานทุกครั้ง และ `js_report.py ... publish` คัดลอกให้
**Appendix ไฟล์ที่เกี่ยวข้อง (เจ้าของสั่ง 27 พ.ย. 2569)** `report_files.py` สร้างตารางไฟล์ตอน render (Mode 2 = §9, Mode 1 = §10): รายงานฉบับนี้, tearsheet คู่กัน, รายงานอีก mode ล่าสุด, FACTS, ledger/preflight/leading, finance model, narrative, thesis.md, kill criteria, กราฟ CIPA — md = path เต็ม, html = ลิงก์ file:///, ไม่มีไฟล์ = "ยังไม่มี"
**Kill criteria (L22)** `thesis_kpi.py <T> <Q>`: เกณฑ์เป็นข้อมูลใน `reports\<T>\<T>_kill_criteria.json` (เจ้าของอนุมัติ) → คำนวณ Now/สถานะครบทุกไตรมาสที่เกณฑ์ใช้จาก financials.json (src รายไตรมาส, ขาด = n/a) → data pack §2 + `check` จับ narrative ที่ขัดกับสคริปต์

## 3. ความรู้อยู่ที่ไหน (1 เรื่อง = 1 บ้าน)

| ความรู้ | บ้าน | โหลดอัตโนมัติ? |
|---|---|---|
| กฎการทำงาน, นิสัยของเจ้าของ, รอบบัญชี | `AGENTS.md` | ใช่ (ผ่าน CLAUDE.md) |
| บทเรียนข้ามหุ้นโรงงาน (inbox) | `memory.md` | ใช่ (`@memory.md` ใน AGENTS.md) |
| ความผิดปกติของเอกสารเฉพาะหุ้น | `D:\data_lake\TH\<T>\references\source_notes.md` | ไม่ |
| สมมติฐาน + kill criteria ต่อหุ้น | `D:\data_lake\TH\<T>\references\thesis.md` | ไม่ |
| สมมติฐานตัวเลข (ราคา, FY1, revenue mix, nature_map, fixed/variable cost) ที่เจ้าของอนุมัติ | `reports\<T>\<T>_assumptions.json` | ไม่ (S0 คัดลอกเข้า work) |
| วิธีทำงานของ skill | `.claude\skills\js_th_factory\SKILL.md` | เมื่อเรียก skill |
| ความรู้อุตสาหกรรม (มิติรายได้ F1–F6, ต้นทุน C1–C4) | `js_th_factory\references\factory_taxonomy.md` | ไม่ |
| ความรู้เชิงระบบ / เอกสารศึกษา | `doc\` (ไฟล์นี้, `AI_LIMITS.md`) | ไม่ |
| หน่วยความจำส่วนตัวของ Claude | `C:\Users\jattu\.claude\projects\...\memory\` | **ห้ามเก็บบทเรียน** (hook บล็อก) |

## 4. วงจรชีวิตของบทเรียน

```
ความผิดพลาด / ข้อสังเกต
  → memory.md  (Lx, status: new, มี Rule/Why/How/Case)
  → เจ้าของอนุมัติ
  → เลื่อนชั้น (retro หลังจบหุ้น): สคริปต์ / gate → hook → กฎใน skill references → ความรู้อุตสาหกรรม → dropped
  → แก้ status ใน memory.md เป็น promoted → <ปลายทาง> + git commit
```

บทเรียนเชิงระบบจาก hospital (L3, L4, L7, L8, L11, L12, L13) รับมาเป็น `inherited`; บทเรียนใหม่เริ่มที่ L14

## 5. แผนงาน (สถานะ 26 พ.ย. 2569)

| เฟส | งาน | สถานะ |
|---|---|---|
| 0 Lake | bot แก้งวด FS ของ TMW ตามหัวงบ, `.txt` คู่, ฉบับไทย, MD&A ซ้ำ | เสร็จ (ตรวจ 26 พ.ย. 2569: 20 งวดตรงหัวงบ, RJH/VIH ไม่ถูกแตะ) |
| 1 โครงโปรเจกต์ | git, AGENTS/CLAUDE/memory, doc, hook, fork skill | เสร็จ 26 พ.ย. 2569 |
| 2 ส่วนกลาง | `fiscal.py` + tests; ต่อเข้า source_ledger / external_sources / quarter_sources / js_report / notes_q / preflight (+FISCAL); กติกาไทยก่อนอังกฤษสำหรับ FS | เสร็จ 26 พ.ย. 2569 (123 tests ผ่าน; ยังไม่ commit) — quarter_sources/preflight เทียบงวดด้วยป้าย PERIOD (เรียงถูกภายในหุ้นเดียว); STALE ต้องตรวจคีย์งวดของ extractor ใน phase 3 |
| 3 S1 model | 3a `extract_fs_lake.py` (lake FS .txt ทีละงวด, คีย์ตามป้ายบริษัท, tie-out ทุกงวด) · 3b `fs_notes_factory.py` (สินค้าคงเหลือ RM/WIP/FG/NRV, ค่าใช้จ่ายตามลักษณะ, ส่วนงาน, BOI, core profit = NP − FX หลังภาษี: FX จาก MD&A เมื่อระบุยอด (`mda_fx.py`) ไม่มีใช้ FX ยังไม่เกิดขึ้นจากงบกระแสเงินสด) · 3c build_finance_sheet โหมดโรงงาน (งบเดี่ยว, หัวคอลัมน์ FY2568 (เม.ย.68–มี.ค.69)) | เสร็จ 26 พ.ย. 2569 (3a+3b+3c, ยังไม่ commit): TMW v1 workbook 8 ชีต `check_workbook` CLEAN; ประเมินมูลค่ารอเจ้าของอนุมัติ `TMW_assumptions.json` (L20) |
| 4a S2 data | `deepdive.py data` → `deepdive_factory.py` เมื่อ financials มาจาก extract_fs_lake (ไม่เรียก extractor ของ รพ.): งวด + ช่วงเดือน, ส่วนงาน/ในประเทศ-ส่งออก/สินค้าคงเหลือ/ค่าใช้จ่ายตามลักษณะ, ค่าทวีคูณปัจจุบันเท่านั้น (L20), phase/คะแนน = รอเจ้าของ; peers/sector = เฉพาะที่เจ้าของใส่ใน assumptions `peers` / `sectors`; preflight ข้อ 4 VALUATION + 8 ORIGIN โหมดโรงงาน | เสร็จ 27 พ.ย. 2569 (ยังไม่ commit): TMW preflight 11/11 PASS; 195 tests; RJH digest + data json เหมือนเดิมทุกไบต์; `render` / `check` โรงงาน = หยุด (phase 4) |
| 4 Mode 1 | factory_taxonomy, question_bank_factory, KPI โรงงาน, narrative, gates, thesis | เสร็จ 27 พ.ย. 2569 (เจ้าของอนุมัติแผน `doc/specs/2026-11-27-phase4-factory-deepdive-design.md`): `deepdive.py check/render` → `render_deepdive_factory.py` (§0 สรุป, §1–5 = ลำดับความสำคัญ 1–5 + CIPA, §6 guru, §7 งบ, §8 ค่าทวีคูณปัจจุบันเท่านั้น, §9 ตรวจสอบ); check: ตัวเลขต้องอยู่ใน pack/FACTS หรือมี src, ช่วงเดือน (L17), tier, ไม่มีมูลค่าเหมาะสมก่อน approved (L20/L24), ไม่มีชื่อ phase ของ K. Pop, ไม่มี peers_notes; `factory_narrative_schema.md`, `factory_taxonomy.md` (F1–F6, C1–C4), `question_bank_factory.md`, lanes โรงงานใน SKILL.md, ข้อโรงงานใน `gates.md`, `assets/thesis_TEMPLATE_factory.md`; 243 tests; RJH/VIH check + render md เหมือนเดิมทุกไบต์; **TMW_DeepDive_Report_2568-v1** check CLEAN, preflight 11/11 PASS, publish แล้ว; 27 พ.ย. 2569 S6 waves (lane A/B/C + P, `merge_lanes`) → v4 → S8 critic + omission + premortem (K5 Breached) → แก้ 1 รอบ → **v5** check CLEAN, preflight 11/11 PASS, publish แล้ว (`reports\TMW\gate-*.md`); ค้าง: ช่วงเดือนในตารางที่ renderer สร้าง (CIPA, §4, หัว flag), ข้อเสนอเกณฑ์ P1–P5 ของ premortem และ S9 thesis (เจ้าของ) |
| 5 Mode 2 | quarterly Q2 FY2569 ของ TMW | Q2/2569 v1 ออกแล้ว 26 พ.ย. 2569 (`quarterly_factory.py` ผ่าน `quarterly.py` dispatch; preflight STALE/MISSING โหมดโรงงาน); 27 พ.ย. 2569 รวม tearsheet เข้า skill (panel ในทั้ง 2 รายงาน + หน้าเดียวคู่รายงาน, ลบกราฟ A/B/C เดิม) + CIPA fetch ผ่าน bot + หน้า 1 ของกราฟ CIPA ใน §7; 257 tests |
| 6 Retro | เลื่อนชั้นบทเรียน; ตัดสิน fork vs ส่วนกลาง | รอ |

## 6. งานค้างเฉพาะหุ้น

- **TMW S3 (NotebookLM):** เจ้าของเตรียมชุดคำถาม 10 ข้อจาก ThaiVI (ohm150: ส่วนแบ่งโครงกล้องแมกนีเซียม 80%, capex & BOI, GPM พลาสติก, รายงาน IFA ต่อสัญญา Technical Fee 5 ปี, S-curve แมกนีเซียมยานยนต์ 2026) ที่ `reports\TMW\TMW_nlm_questions.md` (เจ้าของสั่ง 26 พ.ย. 2569: ย้ายจาก `C:\ai\data\fetch_thaivi\TMW\PROMPT_claude_to_nlm_TMW.md` → `work\TMW\fetch_thaivi\` → `reports\TMW\`; เพิ่มข้อ 11–15 เรื่องกล้อง/ลูกค้า/U-rate/ต้นทุนแมกนีเซียม + ตาราง key metrics จาก guru ohm150)
  - S3: `nlm_questions.py TMW` → `reports\TMW\questions_vN.json` → `nlm_ask.py TMW <json>` (ถามครบ Q1–22 แล้ว: v1 Q1–15 ThaiVI, v2 + Q16–22 จาก AGM 2558–2569, 27 พ.ย. 2569; สรุปที่ grep แล้วใน `reports\TMW\nlm_brief.md`)
  - S4 เสร็จ 27 พ.ย. 2569: `D:\data_lake\TH\TMW\references\guru\ohm150\DIGEST.md` (stamp 7938a168ec54) → S0 รันซ้ำ, preflight 11/11 PASS
  - ชุดคำถามเป็นแผนงานของเจ้าของ ไม่ใช่เอกสารต้นฉบับ จึงอยู่ใน `reports\` ไม่ใช่ lake; ประเด็นเป็น Tier 3 (ThaiVI) = คำถามและเบาะแสเท่านั้น ตัวเลขที่ได้ต้องยืนยันด้วย Tier 1/2
- **TMW:** ไม่มี Oppday / transcript ใน lake — ข้อมูลกำลังผลิต (D4) มีเท่าที่ One-Report และ MD&A เปิดเผย
- **TOG, TRT:** transcript Oppday อยู่ใน seed ยังไม่เข้า lake; **HTECH:** FS รายไตรมาสอยู่ใน seed; **TRT:** ยังไม่มีโฟลเดอร์ใน lake
