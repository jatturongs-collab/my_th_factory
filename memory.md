# memory.md — lessons inbox (my_th_factory)

บทเรียนจากการวิเคราะห์หุ้นโรงงานทีละตัว ใช้ร่วมกันทุก skill ในโปรเจกต์นี้ เจ้าของอนุมัติทุกข้อ

## Scope — บทเรียน 1 ข้อ มีบ้านเดียว
| ขอบเขต | บ้าน |
|---|---|
| ทุกหุ้นโรงงาน ทุก skill | ไฟล์นี้ (inbox) |
| ความผิดปกติของเอกสารเฉพาะหุ้น | `D:\data_lake\TH\<T>\references\source_notes.md` |
| ข้อเท็จจริงธุรกิจเฉพาะหุ้น (one-off ฯลฯ) | workbook / รายงานของหุ้นนั้น พร้อมที่มา |
| นิสัยการทำงานของเจ้าของ | `AGENTS.md` |

## Format
`### Lx — <ชื่อสั้น> | status: new / inherited → <ปลายทาง> / promoted → <ปลายทาง> <YYYY-MM-DD> / dropped`
แล้วตามด้วย Rule / Why / How / Case (Case 1 บรรทัด ชี้ไป source_notes ของหุ้น)

- `inherited` = บทเรียนเชิงระบบที่รับมาจาก `D:\.AI\my_project\my_th_hospital\memory.md` (เจ้าของอนุมัติ 26 พ.ย. 2569) เลข Lx เดิมคงไว้เพื่อให้อ้างข้ามโปรเจกต์ได้; Case เป็นของโรงพยาบาล
- บทเรียนใหม่ของโปรเจกต์นี้เริ่มที่ L14

## Retro — หลังจบหุ้นแต่ละตัว
1. ไล่ข้อที่ status `new`
2. เลื่อนชั้นอย่างใดอย่างหนึ่ง: สคริปต์/gate (ดีที่สุด เพราะบังคับใช้) → hook → กฎใน skill (`analysis_rules.md`, `gates.md`) → ความรู้อุตสาหกรรม (`factory_taxonomy.md`) → หรือ dropped
3. แก้ status ในไฟล์นี้ แล้ว git commit 1 ครั้งต่อการเลื่อนชั้น
4. ข้อ `inherited` ที่โรงงานพิสูจน์ซ้ำ ให้เพิ่ม Case ของหุ้นโรงงาน

---

## Lessons

### บังคับด้วยสคริปต์แล้ว (1 บรรทัด/ข้อ; ฉบับเต็ม Rule/Why/How/Case อยู่ใน `memory_archive.md` — เปิดเมื่อแก้สคริปต์นั้นหรือทำ retro)
- **L3** ตัวเลข Oppday = Tier 2 → `js_th_factory/scripts/tiers.py` + AGENTS.md (tier ladder)
- **L4** รายการแหล่งข้อมูลมาจาก index ของ bot ไม่ใช่ AI ค้นเอง → `js_th_factory/scripts/source_ledger.py` + SKILL S0/S7
- **L7** ความผิดพลาด 1 ครั้ง = จุดตรวจ 1 ข้อในสคริปต์ ตรวจเฉพาะหุ้นที่ทำ → `js_th_factory/scripts/preflight.py` + gate ใน render / workbook
- **L8** AI จำเองไม่ได้: บังคับด้วยสคริปต์ก่อนข้อความ, บทเรียนอยู่ที่นี่ที่เดียว → `.claude/settings.json` hook
- **L11** path แบบ Windows ใน string ของ Python ต้องเป็น raw string หรือใช้ `/` → `js_th_factory/scripts/preflight.py` ข้อ 9 CHARS
- **L12** แหล่งภายนอกหลังสิ้นงวดต้องเทียบทุกชิ้น สคริปต์เป็นคนหา → `js_th_factory/scripts/external_sources.py` + `render_quarterly.check_external` (§8)
- **L13** ไฟล์ guru เข้า lake ก่อน S0; DIGEST ใหม่หลัง S0 = รัน S0 ซ้ำ ห้ามคัดลอกเอง → `js_th_factory/scripts/preflight.py` ข้อ 10 GURU
- **L14** งวดของงบมาจากหัวงบ ไม่ใช่ชื่อไฟล์หรือชื่อโฟลเดอร์ SET → `preflight.py` ข้อ 11 FISCAL + `fiscal.py` 2026-12-01
- **L15** หัวงบอ่านจากวันที่ที่พบบ่อยที่สุด ไม่ใช่บรรทัดแรก: ไฟล์ .xls อาจมีชีตแม่แบบเก่าปน → `extract_fs_lake.py` (อ่านเฉพาะบล็อกที่หัวงบตรงงวด) + `test_extract_fs_lake.test_block_dates_units_and_template_skip`; preflight 11 ใช้ `fiscal.header_end` 2026-12-01
- **L16** ฉบับอังกฤษของ FS ตั้งชื่อ `<subtype>_en`: กฎไทยก่อนอังกฤษต้องอยู่ที่เดียว → `lake_adapter.thai_sub` / `quarter_sources.pick_fs` / ledger `en-twin` + `test_fiscal_wiring` 2026-12-01
- **L17** บริษัทเรียกปีบัญชีไม่ตรงกับป้ายใน lake: อ้างงวดต้องมีช่วงเดือนกำกับ → `fiscal.display` (workbook, deep-dive, quarterly) + render check ห้ามใช้ json key 2026-12-01
- **L18** ตารางในหมายเหตุต้องกระทบยอดกับงบก่อนใช้ ไม่ตรง = ทิ้งพร้อม flag → `preflight.py` ข้อ 12 FLAGS (`NOTE TIE` ของงวดที่วิเคราะห์) + `tests/test_preflight_flags.py` 2026-12-01
- **L19** CAPEX = เงินสดจ่ายจริงเท่านั้น; "เจ้าหนี้จากการซื้อสินทรัพย์" ในข้อมูลเพิ่มเติมของงบกระแสเงินสดไม่ใช่การจ่าย → `build_finance_sheet.Facts.get("capex")` + `test_build_factory.test_capex_excludes_payables_for_assets` 2026-12-01
- **L20** สมมติฐานมูลค่าไม่มีค่าเริ่มต้น: ไม่มีการอนุมัติ = ไม่มีมูลค่าเหมาะสม → `build_valuation_tab` + preflight 4 VALUATION + `test_no_valuation_without_owner_approval` 2026-12-01
- **L21** ตัวเลขเดียวกันในเอกสาร Tier 1 คนละฉบับอาจไม่ตรงกัน: บอกแหล่งทุกงวด และ flag ปีที่ใช้แหล่งปนกัน → `mda_fx.py` + `extract_fs_lake.core_fx_mixed` + `test_mda_fx` 2026-12-01
- **L22** ค่า "Now" ของ kill criteria ต้องให้สคริปต์คำนวณครบทุกงวดที่เกณฑ์ต้องใช้ ห้ามนับเอง → `thesis_kpi.py` + `tests/test_thesis_kpi.py` 2026-12-01
- **L23** ชั้นข้อมูลที่ใช้ร่วมกันห้ามเรียก extractor ของโรงพยาบาลกับหุ้นโรงงาน: แยกทางด้วยช่อง `extractor` → `snapshot.ensure_inputs` STOP เมื่อ extractor = extract_fs_lake.py + `deepdive_factory.build_pack` + `test_preflight_flags.EnsureInputsStops` 2026-12-01
- **L24** ค่าเริ่มต้นที่ยืมจากอุตสาหกรรมอื่นกลายเป็นความเห็น: peers / sector / เกณฑ์ / คะแนน ต้องมาจากเจ้าของเท่านั้น → `deepdive_factory.py` (PENDING_PHASE / PENDING_SCORE) + preflight 4 VALUATION 2026-12-01
- **L25** คำค้นภาษาไทยผ่าน `fold()` ไม่สนวรรณยุกต์: ทดสอบ regex กับข้อความจริงก่อนใช้ → `references/analysis_rules.md` "Script rules from retros" + `test_guru_name_and_capacity` 2026-12-01
- **L26** ตรวจอักขระควบคุมบนข้อความจริง ไม่ใช่บน `json.dumps`: dumps แปลง \x07 เป็น `\u0007` แล้ว regex ไม่เจอ → `render_quarterly.all_strings` + `render_deepdive_factory._all_strings` + `test_preflight_flags.QuarterlyCtrl` 2026-12-01
- **L27** "ปีล่าสุดที่ปิดแล้ว" ขึ้นกับไตรมาสที่รัน: Q4 = ปีนั้นเอง ไม่ใช่ปีก่อน → `tearsheet.build` (`last_full`) + `test_tearsheet.test_q4_dividend_window_ends_at_that_year` 2026-12-01
- **L28** หุ้นโรงงานตัวใหม่ = รูปแบบงบใหม่: extractor ต้องผ่าน tie-out 0 และ TMW ต้องไม่เปลี่ยนสักตัว → `regress_extract.py` (TMW UTP HTECH: tie-out 0, changed/removed 0) + `tests/test_regress_extract.py` 2026-12-01
- **L29** Mode 1 ครั้งแรกยังไม่มี thesis: preflight ไม่บล็อก แต่แจ้งเจ้าของ → `preflight.py` ข้อ 5 THESIS (NOTE ไม่บล็อก ก่อนมี DeepDive Report ฉบับแรก) + `test_preflight_flags.ThesisFirstCoverage` 2026-12-01
- **L30** ไฟล์ guru ที่ถูกจัดประเภทใหม่หลัง S0 ต้องไม่หายเงียบ → `guru_digest.py` พิมพ์ "no guru" + `preflight.py` ข้อ 10 GURU FAIL เมื่อสำเนา guru_ ใน work\ ไม่มีไฟล์ใน lake + `test_preflight_flags.GuruOrphan` 2026-12-01
- **L31** nlm_ask รันซ้อนกันไม่ได้ → `nlm_ask.acquire` (lock ต่อ ticker, เก่ากว่า 3 ชม. = รับช่วง) + ไม่เขียน id ซ้ำ + `tests/test_run_guards.py` 2026-12-01
- **L32** ยอด YTD ของรายการจ่ายเงินสดลดลง = ไตรมาสเครื่องหมายกลับ ต้อง flag → `extract_fs_lake.derive_quarters` flag `YTD DECREASE` (capex / ปันผล) + `preflight.py` ข้อ 12 FLAGS + `test_preflight_flags.YtdDecrease` 2026-12-01
- **L33** writer เขียน "ไม่เปิดเผย" ทั้งที่หมายเหตุงบมี: digest ต้องชี้หมายเหตุ → `deepdive_factory.note_candidates` (ภาษี/BOI, เขตภูมิศาสตร์, ค่าตอบแทนผู้บริหาร, กิจการที่เกี่ยวข้อง, ภาระผูกพันฝ่ายทุน → digest "NOTES") + `etr_flags` (ETR เปลี่ยน > 3 pt) + `tests/test_notes_pointers.py` 2026-12-01
- **L34** `deepdive.py data/check` ไม่ใส่ `--stock-dir` ห้ามไปทาง hospital เงียบ ๆ → `deepdive.resolve_stock_dir` (โรงงานใช้ work_root\<T>, STOP เมื่อชี้ที่อื่น) + `tests/test_run_guards.py` 2026-12-01
- **L35** ข้อความคงที่ของหุ้นตัวแรกห้ามติดไปหุ้นอื่น: ปีบัญชี / ประเภทงบมาจากข้อมูล → `quarterly_factory` (`fiscal.fy_window`, `ENTITY_TEXT[group]`) + `test_preflight_flags.NoTmwConstants` 2026-12-01
- **L36** ตัวเลขอุตสาหกรรมจากสคริปต์ต้องตรงกับ summary card ของ bot → `tests/test_sector_paper_card.py` (นำเข้า kt และ บาท/กก. รายไตรมาสทุก HS เทียบ card) 2026-12-01
- **L37** check ตัวเลขพิสูจน์ "มีอยู่ใน pack" ไม่ใช่ "ถูกต้อง": ห้ามผ่อนเกณฑ์ % ทั้งก้อน → `references/analysis_rules.md` "Script rules from retros" + `number_tolerance.enabled = false` + `tests/test_number_tolerance.py` 2026-12-01
- **L38** ราก Thstock / sector อยู่ใน config ไม่ใช่ `C:\ai`; เทสต์ที่ถูกข้ามต้องมองเห็น → `data_roots.py` + `js_config.json` `thstock_dir` / `sector_dir` + `test_shared_helper_import_present` + `tests/conftest.py` (รายชื่อเทสต์ที่ถูกข้ามพร้อมเหตุผลทุกครั้ง) 2026-12-01
- **L39** หุ้นที่มีบริษัทย่อย = งบ 4 คอลัมน์: extractor ต้องรู้จักงบรวม และเจ้าของต้องเห็นตัวเลขที่จัดประเภทใหม่ → `extract_fs_lake.py` group mode + `tests/test_extract_htech.py`, `test_build_factory.GroupFilerRows`; `preflight.py` ข้อ 12 FLAGS (`group` ตรงหัวคอลัมน์งบ + `RECLASS?` ของงวดที่วิเคราะห์) + `test_preflight_flags` 2026-12-01
- **L41** ชุดเอกสาร sector มาจากการเลือกของเจ้าของเท่านั้น; ไฟล์ broker ชื่อเดียวกัน = ฉบับเดียวกัน → `lake_gap.owner_sectors` / `papers_gap` + `lake_adapter.overlay` + `tests/test_lake_gap_l41.py` 2026-12-02
- **L43** งบไทยปรับปรุงย้อนหลังเสมอ: ใช้ฉบับล่าสุด (ไตรมาส/ปีล่าสุดที่แสดงงวดนั้น) ทั้งงวดเมื่อ tie-out ผ่าน, flag `RESTATED` ทุกบรรทัด (ต้นฉบับอยู่ใน src) + `MIXED VINTAGE` เมื่อไตรมาสคำนวณจากฉบับปรับปรุงลบฉบับเดิม; tie-out ไม่ผ่าน = เก็บต้นฉบับ + `RESTATED?` บล็อก (แทนกฎ "ต้นฉบับชนะ" ของ L39) → `extract_fs_lake.apply_restated` + `mda_fx._with_fx` + `preflight.py` ข้อ 12 (`RESTATED`/`MIXED VINTAGE` = NOTE; `NOTE TIE` บล็อกจริงแล้ว) + `tests/test_restated_latest.py` 2026-12-02
- **L40** ตัวชี้นำเฉพาะหุ้นอ่านจาก `references/leading/` (MOC 8 หลัก ไม่ปน Comtrade, ตัวเลขดิบ ไม่ใช้ป้ายไฟ) → `leading_htech.py` / `leading_tog.py` + flag `LEADING_OUTLIER`/`STALE`/`MISSING` + `tests/test_leading_htech.py`, `tests/test_leading_tog.py` 2026-12-03
- **L42** งบรวมของหุ้นใหม่ (วันที่แยก 2 แถว / เซลล์ติดกัน / "loans to" / ส่วนงานในประเทศ+ต่างประเทศ / ขาดทุนเพลิงไหม้ `-abs`) ต้องผ่าน tie-out 0 + regress 0 → `extract_fs_lake.py` + `fs_notes_factory.segments_local_export` + `regress_extract.py` + `tests/test_extract_tog.py` 2026-12-03

### ยังไม่มีสคริปต์บังคับ (status new — อ่านเต็ม)



### L44 — ข้อมูลที่ bot ดึงมา my_th_factory เป็นเจ้าของ: สั่งเป็นสเปก ส่งพร้อมข้อสอบ ตรวจซ้ำก่อนใช้ | status: new
- **Rule:** คนใช้ข้อมูล (my_th_factory) เท่านั้นที่รู้ว่า error แบบไหนทำให้การวิเคราะห์ผิด bot ที่ extract ไม่รู้ — จึงต้องมี handoff: my_th_factory เขียนสิ่งที่ต้อง check ส่งให้ bot และ bot รัน `bot_handoff_check.py` เองก่อนบอกว่าเสร็จ; error ใหม่ที่ my_th_factory เจอตอนใช้ข้อมูล = ด่านตรวจใหม่ 1 ข้อในสคริปต์นั้น + แจ้ง bot. ทุกคำขอที่ส่งให้ bot ต้องมีครบ 4 อย่าง
  (1) **สเปก**: ไฟล์ปลายทาง (ชื่อตาม make_name), คอลัมน์, หน่วย, แหล่งที่ต้องใช้ (ทางการเท่านั้น), สิ่งที่ห้ามทำ (ห้ามเดา ห้ามเขียนทับ ห้ามวิเคราะห์)
  (2) **ด่านตรวจที่ bot ต้องรันด้วยสคริปต์ก่อนส่งงาน**: วันที่/งวดไม่เกินวันที่ของเอกสาร, ไฟล์ต่างฉบับห้ามซ้ำกัน, ยอดย่อยรวมได้ยอดรวม, check_ok ต้องคำนวณ ไม่ใช่พิมพ์เอง, ชนิดข้อมูลถูก (เช่น MOC 8 หลัก, partner 0, flow)
  (3) **ข้อสอบที่รู้คำตอบ** อย่างน้อย 1 ชิ้นต่อวิธีอ่าน (เช่น OCR 1 หน้า + text layer 1 หน้า) bot ต้องผ่านก่อนรันทั้งชุด และห้ามคัดลอกคำตอบลงข้อมูล
  (4) **รูปแบบรายงาน** 1 บรรทัดต่อไฟล์: วิธีอ่าน, จำนวนแถว, ผลด่านตรวจ PASS/FAIL, ช่องว่าง
  เมื่อ bot บอกว่า "เสร็จ" my_th_factory ต้องตรวจซ้ำด้วยสคริปต์ของตัวเองเสมอ (ขนาดไฟล์เท่ากัน / แหล่งผิดชนิด / ยอดไม่ลง = ปฏิเสธ ย้ายไป `_rejected\` ไม่ลบ)
- **Why:** TRT 3 ธ.ค. 2569 bot ส่ง "complete" 3 ครั้งที่ใช้ไม่ได้: Comtrade 6 หลักแทน MOC 8 หลัก; MOC มีแถว IMPORT ปน; backlog 14 ไฟล์เนื้อหาเหมือนกันหมด (as_of 2026-09-30 ทุก deck, ตัวเลขไม่ตรงสไลด์, check_ok = true ทั้งที่ยอดไม่ลง, แถว Total = ค่าทดสอบที่ให้ไป)
- **How:** `js_th_factory/scripts/bot_handoff_check.py <T> moc|backlog` (ซ้ำ / วันที่เกินเอกสาร / ยอดรวม / check_ok ต้องคำนวณ / MOC 8 หลัก + partner 0 + flow) + `tests/test_bot_handoff_check.py` (3 ธ.ค. 2569) — รันทุกครั้งที่ bot บอกว่าเสร็จ; ยังไม่ผูกเข้า leading_*.py / preflight (ขั้นถัดไปของ retro)
- **Case:** TRT `doc\lessons\lesson_learn_TRT_while_run_deepdive.md` (3 ธ.ค. 2569) — ข้อความสั่ง bot เรื่อง backlog ชุดสุดท้ายคือแม่แบบ

---

### Pending (เจ้าของยังไม่ตัดสิน — ยังไม่ใช่บทเรียน)
- (ว่าง)
