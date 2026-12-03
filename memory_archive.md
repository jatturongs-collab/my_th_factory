# memory_archive.md — บทเรียนที่บังคับด้วยสคริปต์/เทสต์แล้ว (ไม่โหลดอัตโนมัติ)

ย้ายจาก `memory.md` 2 ธ.ค. 2569 (เจ้าของอนุมัติ) เนื้อหาเดิมไม่แก้ เลข Lx คงเดิม เพราะโค้ดอ้าง `memory.md Lx`

### L3 — ตัวเลข Oppday = Tier 2 | status: inherited → `js_th_factory/scripts/tiers.py` + AGENTS.md (tier ladder)
- **Rule:** ตัวเลขจากสไลด์/คำบรรยาย Oppday ใส่ workbook ได้ แต่ต้องติดป้าย Tier 2 แยกจากตัวเลขงบ (Tier 1); company visit ก็ Tier 2; โบรกเกอร์ / ThaiVI / guru = Tier 3
- **Why:** เป็นคำกล่าวของผู้บริหาร ไม่ผ่านผู้สอบบัญชี แต่เป็นคำของบริษัทเอง น่าเชื่อกว่าคนนอก (เจ้าของตัดสิน 25 พ.ย. 2569)
- **How:** ช่องที่มา ระบุ `Oppday <PERIOD> slide N (PDF p.M) — Tier 2`; ป้าย tier ทุกที่มาจาก `tiers.py` ไฟล์เดียว

### L4 — รายการแหล่งข้อมูลมาจาก index ของ bot ไม่ใช่ AI ค้นเอง | status: inherited → `js_th_factory/scripts/source_ledger.py` + SKILL S0/S7
- **Rule:** ก่อนเริ่มงวดใด สร้างใบรายการแหล่งข้อมูลจาก `D:\data_lake\INDEX.csv` (กรอง ticker + period) แสดงทุกไฟล์ว่า ใช้ / ข้าม (เหตุผล) แล้วให้เจ้าของดูก่อนเขียนรายงาน
- **Why:** AI ค้นไฟล์เองด้วย pattern แล้วพลาด และเจ้าของมองไม่เห็นว่า AI ใช้/ข้ามอะไร
- **How:** `python -X utf8 source_ledger.py <T> <Q>` → `reports\<T>\sources_used_<Q>.md` → เติม use Y/~/N + why → `--check` ต้อง OK ก่อน render
- **Factory note:** ฉบับอังกฤษที่มีฉบับไทยคู่ (FS และ MD&A) แสดงเป็น "ข้าม (มีฉบับไทย)" (เจ้าของอนุมัติ 26 พ.ย. 2569)
- **Factory case:** HTECH 1 ธ.ค. 2569 — `reports\HTECH\sources_used_Q3-2569.md` แถว `2026-11-13_MDA_Q3-2569_en` = en-twin / ข้าม (มีฉบับไทย)

### L7 — ความผิดพลาด 1 ครั้ง = จุดตรวจ 1 ข้อในสคริปต์ ตรวจเฉพาะหุ้นที่ทำ | status: inherited → `js_th_factory/scripts/preflight.py` + gate ใน render / workbook
- **Rule:** ทุกความผิดพลาดที่เจอใน run ต้องกลายเป็นจุดตรวจใน preflight (สคริปต์ ไม่ใช้ token) ที่รันก่อนเขียนและก่อน render/workbook; ไม่ผ่าน = หยุด ถามเจ้าของ ห้ามเขียนรายงานอ้อมช่องที่ขาด
- **Why:** การแก้ทีละปัญหาทำให้หุ้นตัวถัดไปพลาดแบบเดิมอีก; ตรวจทุกหุ้นพร้อมกัน = เผา token — ตรวจเฉพาะหุ้นที่กำลังทำ
- **How:** เจอปัญหาใหม่ → เพิ่มจุดตรวจ 1 ข้อ + บทเรียน 1 ข้อที่นี่ → แก้ข้อมูล → รัน preflight ซ้ำ; ช่องที่เจ้าของยอมให้ว่าง บันทึกใน `reports\<T>\waivers.md` (เจ้าของเขียนเท่านั้น)
- **Factory case:** HTECH 1 ธ.ค. 2569 — งบรวม 4 คอลัมน์ตัวแรก: ทุกจุดที่ extractor พลาดกลายเป็นเทสต์ (`test_extract_htech.py`, `test_build_factory.GroupFilerRows`) และ retro เพิ่ม preflight 12 FLAGS

### L8 — AI จำเองไม่ได้: บังคับด้วยสคริปต์ก่อนข้อความ, บทเรียนอยู่ที่นี่ที่เดียว | status: inherited → `.claude/settings.json` hook
- **Rule:** ลำดับการบังคับ: ด่านในสคริปต์ > hook > ข้อความที่โหลดอัตโนมัติ (`AGENTS.md`) > ข้อความที่ AI ต้องจำเอง; บทเรียนและ feedback ของเจ้าของเขียนลง `memory.md` เท่านั้น ห้ามเขียนลงหน่วยความจำส่วนตัวของ Claude
- **Why:** AI จำข้าม session ไม่ได้ บทสนทนายาวถูกย่อ และกฎที่เป็นข้อความถูกข้ามได้
- **How:** บทเรียนใหม่ลงที่นี่ status new → retro เลื่อนชั้นเป็นสคริปต์/gate ให้เร็วที่สุด; ความรู้เชิงระบบอยู่ที่ `doc\AI_LIMITS.md`, `doc\BLUEPRINT.md`

### L11 — path แบบ Windows ใน string ของ Python ต้องเป็น raw string หรือใช้ `/` | status: inherited → `js_th_factory/scripts/preflight.py` ข้อ 9 CHARS
- **Rule:** เขียน path แบบ Windows ลงไฟล์ผ่าน Python ด้วย raw string (`r"filings\2026-…"`) หรือใช้ `/` เท่านั้น
- **Why:** ใน string ปกติ `\2xx` ถูกอ่านเป็นรหัส octal, `\t` เป็น TAB, `\a` เป็น BEL — path เสียเงียบ ๆ
- **How:** preflight ข้อ 9 ค้นอักขระควบคุมในไฟล์ข้อมูลของหุ้นที่ทำ → FAIL พร้อมบรรทัด
- **Factory case:** 26 พ.ย. 2569 `AGENTS.md` ของโปรเจกต์ (ก่อน fork) มี `scripts<TAB>iers.py` แทน `scripts\tiers.py` — ด่านข้อ 9 ไม่ตรวจ AGENTS.md (ดู Pending ใน hospital memory.md); 26 พ.ย. 2569 ด่านข้อ 9 ตรวจ `AGENTS.md` + `memory.md` แล้ว (นับ TAB ด้วย)

### L12 — แหล่งภายนอกหลังสิ้นงวดต้องเทียบทุกชิ้น สคริปต์เป็นคนหา | status: inherited → `js_th_factory/scripts/external_sources.py` + `render_quarterly.check_external` (§8)
- **Rule:** รายงานไตรมาสต้องเทียบทุกบทวิเคราะห์โบรกเกอร์ / guru / โพสต์ ThaiVI / company visit ที่ลงวันที่หลังวันสิ้นงวด ทีละข้อกล่าวอ้าง: ยืนยัน · ต่าง · ยังยืนยันไม่ได้ (watchlist) · ประเด็นที่รายงานไม่มี; ไม่ใช้ราคาเป้า/คำแนะนำ
- **Why:** ถ้าไม่มีอะไรบังคับให้เปิด `references\` AI จะตัดทิ้งโดยไม่ได้เปิดดู
- **How:** `external_sources.scan` หาไฟล์เอง (สิ้นงวด < วันที่ ≤ วันนี้) — **โรงงาน: วันสิ้นงวดต้องมาจาก `fiscal.py`** (TMW Q2 = 30 ก.ย.)

### L13 — ไฟล์ guru เข้า lake ก่อน S0; DIGEST ใหม่หลัง S0 = รัน S0 ซ้ำ ห้ามคัดลอกเอง | status: inherited → `js_th_factory/scripts/preflight.py` ข้อ 10 GURU
- **Rule:** นำไฟล์ guru (และ CV, thesis) เข้า lake ให้เสร็จก่อนรัน S0; ถ้าเขียนหรือ stamp `DIGEST.md` หลัง S0 ให้รัน `lake_adapter.py <T>` ซ้ำ ห้ามใช้ `cp` เอง
- **Why:** writer อ่านจาก `work\` เท่านั้น; ไฟล์ที่ไม่ผ่าน S0 ไม่มีบันทึกที่มา
- **How:** preflight ข้อ 10 เทียบไฟล์ guru ใน lake กับ `work\<T>\md\analyst_notes\` แบบ byte ต่อ byte

### L14 — งวดของงบมาจากหัวงบ ไม่ใช่ชื่อไฟล์หรือชื่อโฟลเดอร์ SET | status: promoted → `preflight.py` ข้อ 11 FISCAL + `fiscal.py` 2026-12-01
- **Rule:** งวด (PERIOD) และวันที่หน้าชื่อไฟล์ FS ต้องตรงกับวันที่ในหัวงบ ("ณ วันที่ …" / "As at …") และรอบบัญชีของบริษัท; ไม่ตรง = หยุด
- **Why:** bot เดิมแปลงชื่อโฟลเดอร์ SET (`FS3_Year2565_Annual`) แบบปีปฏิทิน งบ 31 มี.ค. จึงถูกตั้งเป็น FY ผิดปี วันที่เป็นอนาคต และงบไตรมาสเลื่อนไป 1 ไตรมาส ถ้าไม่ตรวจ model จะเอางบผิดงวดมาเทียบกัน
- **How:** bot แก้แล้ว (`fiscal_year_end.csv`, อ่านหัวงบ, `renamed_from` / `event_date` ใน manifest); ด่านทำแล้ว 26 พ.ย. 2569 = preflight ข้อ 11 FISCAL + `fiscal.py` (รอ retro เลื่อน status)
- **Case:** TMW 26 พ.ย. 2569 — เดิม `2026-12-31_FS_FY-2569` = งบ 31 มี.ค. 2569 (FY2568), `2026-03-31_FS_Q1-2569` = งบ 30 มิ.ย. 2569; แก้ 2 รอบ → ตรงหัวงบครบ 20 งวด

### L15 — หัวงบอ่านจากวันที่ที่พบบ่อยที่สุด ไม่ใช่บรรทัดแรก: ไฟล์ .xls อาจมีชีตแม่แบบเก่าปน | status: promoted → `extract_fs_lake.py` (อ่านเฉพาะบล็อกที่หัวงบตรงงวด) + `test_extract_fs_lake.test_block_dates_units_and_template_skip`; preflight 11 ใช้ `fiscal.header_end` 2026-12-01
- **Rule:** สคริปต์ที่อ่านงวดหรือตัวเลขจากงบ .xls/.xlsx ต้องเลือกชีตหรือบล็อกที่หัวงบตรงกับงวดของไฟล์ (`fiscal.header_end` = วันที่ที่พบบ่อยที่สุด) ห้ามใช้ชีตแรกหรือบรรทัดแรก
- **Why:** งบปี TMW ทุกปี (FY-2564 ถึง FY-2568, .xls) มีชีต "balance sheet cost" หัวงบ 31 มี.ค. 2557/2556 ค้างจากแม่แบบเก่าอยู่ก่อนชีตจริง (ชีตจริงเริ่มบรรทัด 398 ของ .txt) อ่านบรรทัดแรกจะได้งวดผิดและตัวเลขผิดปี
- **How:** preflight FISCAL ใช้ `fiscal.header_end` แล้ว; เสนอให้ phase 3 `extract_financials` ข้ามบล็อกที่หัวงบไม่ตรงงวดของไฟล์ + เทสต์บน TMW FY-2568
- **Case:** TMW 26 พ.ย. 2569 — `2026-03-31_FS_FY-2568_statements.txt` L12 "ณ วันที่ 31 มีนาคม 2557" (แม่แบบ), L398 "ณ วันที่ 31 มีนาคม 2569" (งบจริง)

### L16 — ฉบับอังกฤษของ FS ตั้งชื่อ `<subtype>_en`: กฎไทยก่อนอังกฤษต้องอยู่ที่เดียว | status: promoted → `lake_adapter.thai_sub` / `quarter_sources.pick_fs` / ledger `en-twin` + `test_fiscal_wiring` 2026-12-01
- **Rule:** การตัดสินว่าไฟล์ใดเป็นฉบับอังกฤษและมีฉบับไทยคู่ ใช้ `lake_adapter.is_english` / `thai_sub` เท่านั้น (lake_adapter, quarter_sources, source_ledger เรียกตัวเดียวกัน)
- **Why:** โค้ด hospital รู้จักแค่ subtype `en`; FS ของ TMW เป็น `statements_en` / `notes_en` / `auditor-report_en` จึงไม่ถูกนับเป็นฉบับคู่ (lake_adapter ไม่แสดงว่าข้าม, ledger ไม่ขึ้น "ข้าม (มีฉบับไทย)", งวดที่มีแต่ฉบับอังกฤษจะหาย)
- **How:** แก้แล้ว 26 พ.ย. 2569: `thai_sub()`, `quarter_sources.pick_fs`, ledger flag `en-twin` + เติม use N / "ข้าม (มีฉบับไทย)"; เทสต์ `tests/test_fiscal_wiring.py`
- **Case:** TMW Q2-2566 ถึง Q3-2568 — ทุกงวดมีฉบับ `_en` คู่กับฉบับไทย

### L17 — บริษัทเรียกปีบัญชีไม่ตรงกับป้ายใน lake: อ้างงวดต้องมีช่วงเดือนกำกับ | status: promoted → `fiscal.display` (workbook, deep-dive, quarterly) + render check ห้ามใช้ json key 2026-12-01
- **Rule:** ทุกที่ที่แสดงงวดของหุ้นที่ปิดงบไม่ใช่ธันวาคม (workbook, รายงาน, FACTS) ให้ใส่ช่วงเดือนกำกับ เช่น "FY2568 (เม.ย.68–มี.ค.69)", "Q2/2569 (ก.ค.–ก.ย.69)"; เวลาอ้าง MD&A ให้เทียบช่วงเดือน ไม่ใช่ตัวเลขปี
- **Why:** TMW เรียกปี เม.ย.68–มี.ค.69 ว่า "ปี 2569" ใน MD&A ประจำปีและหัวคอลัมน์งบ (ปีที่สิ้นสุด) แต่เรียก ก.ค.–ก.ย.69 ว่า "ไตรมาสที่ 2 ของปี 2569" (ปีที่เริ่ม) ส่วน lake ใช้ FY-2568 (ปีที่เริ่ม, เจ้าของตัดสิน) — ปีเดียวกันมี 2 ชื่อ อ่านผิดปีได้ง่าย
- **How:** เจ้าของเลือกแสดง "FY2568 + วงเล็บช่วงเดือน" (26 พ.ย. 2569); เสนอให้ `fiscal.py` มีฟังก์ชันป้ายแสดงผลตัวเดียวที่ทุกสคริปต์เรียก (phase 3c)
- **Case:** `D:\data_lake\TH\TMW\references\source_notes.md` แถว 26 พ.ย. 2569 (MD&A FY-2568 L141 vs MD&A Q2-2569)

### L18 — ตารางในหมายเหตุต้องกระทบยอดกับงบก่อนใช้ ไม่ตรง = ทิ้งพร้อม flag | status: promoted → `preflight.py` ข้อ 12 FLAGS (`NOTE TIE` ของงวดที่วิเคราะห์) + `tests/test_preflight_flags.py` 2026-12-01
- **Rule:** ตัวเลขจากหมายเหตุ (สินค้าคงเหลือ, ส่วนงาน, BOI) ใช้ได้เมื่อยอดรวมของตารางตรงกับบรรทัดในงบของงวดเดียวกัน; ตารางที่ไม่ระบุงวด (ส่วนงาน) ให้กำหนดงวดจากยอดที่ตรงกัน ไม่ใช่จากลำดับตาราง
- **Why:** หมายเหตุพิมพ์ผิดได้ และหัวตารางในไฟล์ที่แปลงจาก .doc เลื่อนคอลัมน์ — ถ้าไม่กระทบยอด ตัวเลขผิดจะเข้า model เงียบ ๆ
- **How:** `fs_notes_factory.py` (phase 3b) ทำแล้ว; เสนอเลื่อนชั้นเป็นจุดตรวจใน preflight (นับ flag `NOTE TIE` ของงวดที่วิเคราะห์)
- **Case:** TMW FY-2564 หมายเหตุ BOI รวมรายได้ 3,036,301 พันบาท vs งบ 3,063,301 (ตัวเลขสลับหลัก) — `source_notes.md` 26 พ.ย. 2569

### L19 — CAPEX = เงินสดจ่ายจริงเท่านั้น; "เจ้าหนี้จากการซื้อสินทรัพย์" ในข้อมูลเพิ่มเติมของงบกระแสเงินสดไม่ใช่การจ่าย | status: promoted → `build_finance_sheet.Facts.get("capex")` + `test_build_factory.test_capex_excludes_payables_for_assets` 2026-12-01
- **Rule:** CAPEX ของโรงงาน = เงินสดจ่ายซื้อที่ดิน อาคารและอุปกรณ์ + สินทรัพย์ไม่มีตัวตน + ค่าแม่พิมพ์รอตัดจ่าย (จากกิจกรรมลงทุน); รายการ "เจ้าหนี้จากการซื้อสินทรัพย์" ใต้ "รายการที่ไม่ใช่เงินสด" ห้ามนำมารวม
- **Why:** สูตร hospital รวม `capex_payable` เข้า CAPEX; ใน TMW บรรทัดนั้นเป็นยอดคงค้างที่ไม่ใช่เงินสด (FY-2568 = 162.55 ล้านบาท) ถ้ารวมจะทำให้ CAPEX สูงเกินและ FCF ต่ำเกินจริง
- **How:** `build_finance_sheet.Facts.get("capex")` โหมดโรงงานแก้แล้ว + เทสต์ `test_build_factory.test_capex_excludes_payables_for_assets` (26 พ.ย. 2569)
- **Case:** TMW `2026-03-31_FS_FY-2568_statements.txt` ชีต Cash flow "เจ้าหนี้จากการซื้อสินทรัพย์ 162,550,294"

### L20 — สมมติฐานมูลค่าไม่มีค่าเริ่มต้น: ไม่มีการอนุมัติ = ไม่มีมูลค่าเหมาะสม | status: promoted → `build_valuation_tab` + preflight 4 VALUATION + `test_no_valuation_without_owner_approval` 2026-12-01
- **Rule:** workbook โหมดโรงงานไม่สร้างตารางมูลค่าเหมาะสม / upside / สัญญาณ จนกว่า `valuation.approved = true` ใน `<T>_assumptions.json` ที่เจ้าของอนุมัติ; ระหว่างนั้นแสดงเฉพาะค่าทวีคูณปัจจุบันที่คำนวณจากราคาและงบ
- **Why:** builder ของ hospital ใช้ค่าเริ่มต้น (Ke, P/E 12–18, น้ำหนัก) แล้วออก "น่าสะสม/แพง" — เป็นความเห็นการลงทุนจากตัวเลขที่ไม่มีใครตัดสิน ขัดกับ AGENTS.md (เจ้าของตัดสินใจ, AI ไม่ให้คำแนะนำ)
- **How:** `build_valuation_tab` (model.val_partial) + เทสต์ `test_no_valuation_without_owner_approval`; เสนอให้ใช้กับ hospital ด้วยตอน retro
- **Case:** TMW v1 workbook 26 พ.ย. 2569 — ชีตประเมินมูลค่ามีเฉพาะข้อมูลตลาดและค่าทวีคูณปัจจุบัน

### L21 — ตัวเลขเดียวกันในเอกสาร Tier 1 คนละฉบับอาจไม่ตรงกัน: บอกแหล่งทุกงวด และ flag ปีที่ใช้แหล่งปนกัน | status: promoted → `mda_fx.py` + `extract_fs_lake.core_fx_mixed` + `test_mda_fx` 2026-12-01
- **Rule:** เมื่อรายการหนึ่ง (เช่น FX) มีได้จากหลายเอกสาร Tier 1 ให้กำหนดลำดับแหล่งเป็นกติกาในสคริปต์ (เจ้าของตัดสิน), เก็บแหล่งที่ใช้จริงไว้ใน src ทุกงวด และ flag ปีที่ไตรมาสกับยอดสะสมใช้แหล่งต่างกัน (ผลรวมไตรมาสจะไม่เท่ายอดปี); ห้ามสรุปว่า "ไม่เปิดเผย" ก่อน grep ทุกเอกสารด้วยคำที่ถูกตัดสระแล้ว (PDF ตัด 'ำ' เป็น ' า')
- **Why:** TMW MD&A Q2-2567 ระบุขาดทุน FX 28.85 ล้านบาท (ยังไม่เกิดขึ้น 27.08) แต่งบกระแสเงินสดงวดเดียวกันมีขาดทุน FX ที่ยังไม่เกิดขึ้น 4.20 ล้านบาท; ก่อนหน้านั้นผมบันทึกผิดว่า "ไม่มีตัวเลข FX" เพราะ grep ด้วยคำสะกดเต็ม
- **How:** `mda_fx.py` (อ่านเฉพาะ "ยอด" ไม่อ่าน "เพิ่มขึ้น/ลดลง", ตรวจว่ากำไรไม่เกินรายได้อื่น / ขาดทุนไม่เกินค่าใช้จ่ายบริหารของงวด) + `extract_fs_lake.core_fx_mixed` flag (26 พ.ย. 2569)
- **Case:** `D:\data_lake\TH\TMW\references\source_notes.md` แถว MD&A Q2-2567 vs งบ Q2-2567

### L22 — ค่า "Now" ของ kill criteria ต้องให้สคริปต์คำนวณครบทุกงวดที่เกณฑ์ต้องใช้ ห้ามนับเอง | status: promoted → `thesis_kpi.py` + `tests/test_thesis_kpi.py` 2026-12-01
- **Rule:** เกณฑ์แบบ "N ไตรมาสติด" ต้องคำนวณย้อนครบ N ไตรมาสจาก financials.json ทุกครั้งที่เขียน thesis หรือรายงาน (ไม่ใช่ดูแค่ไตรมาสล่าสุด)
- **Why:** ร่าง thesis TMW เขียน K5 "เตือน 1 ไตรมาส" เพราะดูแค่ Q2/2569 แต่ Q1/2569 ก็เกิน 30% แล้ว (+37.9%) จริง ๆ คือเข้าเกณฑ์ 2 ไตรมาสติด — พบตอนทำรายงานไตรมาส
- **How:** เสนอสคริปต์ `thesis_kpi.py` อ่านเกณฑ์จาก thesis.md แล้วคำนวณ Now ให้ quarterly data pack (phase 5 ต่อ); ระหว่างนี้ narrative ต้องมี src รายไตรมาสของทุกงวดในเกณฑ์
- **Case:** `D:\data_lake\TH\TMW\references\thesis.md` change log 26 พ.ย. 2569 (แก้ K5)

### L23 — ชั้นข้อมูลที่ใช้ร่วมกันห้ามเรียก extractor ของโรงพยาบาลกับหุ้นโรงงาน: แยกทางด้วยช่อง `extractor` | status: promoted → `snapshot.ensure_inputs` STOP เมื่อ extractor = extract_fs_lake.py + `deepdive_factory.build_pack` + `test_preflight_flags.EnsureInputsStops` 2026-12-01
- **Rule:** สคริปต์ที่สร้างหรืออ่าน financials.json ต้องดูช่อง `extractor` ก่อน ถ้าเป็น `extract_fs_lake.py` ให้ไปทางโรงงาน และไม่เรียก `extract_financials` / `extract_mda` / `oppday_ops` เลย
- **Why:** `snapshot.ensure_inputs` (ที่ `deepdive.py data` เรียก) รัน extract_mda ของโรงพยาบาลเมื่อเห็น `combined_mda_all.md` และจะรัน extract_financials ทับ financials.json ถ้าไฟล์ raw ใหม่กว่า — ผลงาน phase 3 ถูกเขียนทับเงียบ ๆ ได้
- **How:** `deepdive.factory_stock()` → `deepdive_factory.build_pack` (ไม่มี ensure_inputs) + เทสต์ `test_deepdive_factory.test_no_mda_json_written`; เสนอ retro: ให้ `ensure_inputs` เองหยุดเมื่อ extractor เป็นของโรงงาน
- **Case:** TMW 27 พ.ย. 2569 — รันบนสำเนาแล้วได้ `TMW_mda.json` จาก extractor ของ รพ.

### L24 — ค่าเริ่มต้นที่ยืมจากอุตสาหกรรมอื่นกลายเป็นความเห็น: peers / sector / เกณฑ์ / คะแนน ต้องมาจากเจ้าของเท่านั้น | status: promoted → `deepdive_factory.py` (PENDING_PHASE / PENDING_SCORE) + preflight 4 VALUATION 2026-12-01
- **Rule:** ในโหมดโรงงาน ชุดเปรียบเทียบ (peers, sector) และเกณฑ์ตัดสิน (phase, คะแนนคุณภาพ, ฐานแนวโน้มที่ข้ามปี) ไม่มีค่าเริ่มต้น; ไม่มีการเลือกของเจ้าของ = แสดงตัวเลขดิบ + "รอเจ้าของ"
- **Why:** digest เดิมของ TMW ใช้ peers โรงพยาบาล 30 ตัวและ sector Hospital แล้วคำนวณ Downside 20.82 บาทจาก P/E ต่ำสุดของโรงพยาบาลหมวดเดียวกัน (CMR 2.0 เท่า) — ตัวเลขดูน่าเชื่อแต่ไม่มีความหมาย และขัด L20
- **How:** `deepdive_factory.py` อ่าน assumptions `peers` / `sectors` / `trend_base`; `PENDING_PHASE` / `PENDING_SCORE`; preflight 4 VALUATION โหมดโรงงาน FAIL เมื่อมี scenario หรือคำว่า มูลค่าเหมาะสม / ราคาเป้าหมาย ก่อนอนุมัติ
- **Case:** TMW 27 พ.ย. 2569 digest ก่อนแก้ (`deepdive.py data`)

### L25 — คำค้นภาษาไทยผ่าน `fold()` ไม่สนวรรณยุกต์: ทดสอบ regex กับข้อความจริงก่อนใช้ | status: promoted → `references/analysis_rules.md` "Script rules from retros" + `test_guru_name_and_capacity` 2026-12-01
- **Rule:** regex ที่ผ่าน `extract_mda.fold` ต้องมีเทสต์กับบรรทัดจริงที่ไม่ควรตรง; หลีกเลี่ยงคำสั้นที่ต่างกันแค่วรรณยุกต์
- **Why:** คำค้นกำลังการผลิต `ตัน\s*ต่อ` ไปตรงกับ "กำไรขั้น**ต้นต่อ**รายได้" ใน MD&A เกือบทุกฉบับ รายการที่ให้ผู้เขียนไปอ่านจึงเต็มไปด้วยบรรทัดที่ไม่เกี่ยว
- **How:** `deepdive_factory.CAP_RX` ใช้ `(ตัน|ชิ้น)\s*(ต่อ|/)\s*(ปี|เดือน|วัน)` + เทสต์ `test_guru_name_and_capacity`
- **Case:** TMW 27 พ.ย. 2569 CAPACITY candidates ก่อนแก้

### L26 — ตรวจอักขระควบคุมบนข้อความจริง ไม่ใช่บน `json.dumps`: dumps แปลง \x07 เป็น `\u0007` แล้ว regex ไม่เจอ | status: promoted → `render_quarterly.all_strings` + `render_deepdive_factory._all_strings` + `test_preflight_flags.QuarterlyCtrl` 2026-12-01
- **Rule:** ด่าน CHARS ใน check ของ narrative ต้องไล่ string ทุกตัว (รวมชื่อ key และ src) แล้วค้น `[\x00-\x08\x0b\x0c\x0e-\x1f]` ตรง ๆ
- **Why:** `json.dumps(..., ensure_ascii=False)` ยัง escape อักขระควบคุมเป็น `\u00xx` เสมอ — ด่าน L11 ที่ค้นบนผลของ dumps ไม่เคยจับอะไรได้
- **How:** `render_deepdive_factory._all_strings` + เทสต์ `test_capacity_rows_leading_flags_ctrl` (27 พ.ย. 2569); `render_quarterly.check` ยังใช้แบบเดิม (เสนอแก้ตอน retro)
- **Case:** เทสต์ใหม่ของ Mode 1 โรงงาน 27 พ.ย. 2569 ไม่ผ่านรอบแรกเพราะเหตุนี้

### L27 — "ปีล่าสุดที่ปิดแล้ว" ขึ้นกับไตรมาสที่รัน: Q4 = ปีนั้นเอง ไม่ใช่ปีก่อน | status: promoted → `tearsheet.build` (`last_full`) + `test_tearsheet.test_q4_dividend_window_ends_at_that_year` 2026-12-01
- **Rule:** สคริปต์ที่วางตัวเลขรายปี "ล่าสุด" (DPS, EPS, ฤดูกาล) ต้องหาปีจากข้อมูล (ปีสุดท้ายใน financials.json / Q4 = ปีที่ปิดแล้ว) ห้ามใช้ "ปีก่อนไตรมาสปัจจุบัน" ตายตัว
- **Why:** tearsheet เขียนไว้สำหรับไตรมาสกลางปี (fy_prev = ce − 1) พอรายงานประจำปีเรียกที่ Q4-2568 DPS 4.07 ของ FY2568 ไปอยู่ใต้ FY2567 และกราฟปันผลไม่มี FY2568 — ตัวเลขถูกแต่ผิดปี
- **How:** `tearsheet.build` ใช้ `last_full` (Q4 = ce) + DPS วางที่ปีสุดท้ายใน financials.json; เทสต์ `test_tearsheet.test_q4_dividend_window_ends_at_that_year` (27 พ.ย. 2569)
- **Case:** TMW DeepDive 2568 v2 ฉบับแรก (ย้ายไป `work\TMW\report\_superseded\` ไม่ได้ publish)

### L28 — หุ้นโรงงานตัวใหม่ = รูปแบบงบใหม่: extractor ต้องผ่าน tie-out 0 และ TMW ต้องไม่เปลี่ยนสักตัว | status: promoted → `regress_extract.py` (TMW UTP HTECH: tie-out 0, changed/removed 0) + `tests/test_regress_extract.py` 2026-12-01
- **Rule:** ก่อนใช้ `extract_fs_lake.py` กับหุ้นใหม่ ดู tie-out และ coverage ก่อน; แก้ชื่อบรรทัดแบบ anchored (`\s*$`) ไม่ใช่ prefix แล้วรัน TMW เทียบ financials.json เดิมต้อง "changed 0" + เทสต์ของหุ้นใหม่ (`tests/test_extract_<t>.py`)
- **Why:** UTP: "รวมรายได้อื่น" ถูกอ่านเป็นรวมรายได้, ภาษีหลัก "(ค่าใช้จ่าย) รายได้ภาษีเงินได้" ไม่ตรง pattern จึงไปจับภาษีของ OCI, EPS/ต้นทุนจัดจำหน่าย/"จ่ายซื้อสินทรัพย์ถาวร" ไม่มีใน pattern, หมายเหตุสินค้าคงเหลือมี "รวม" (ก่อนหักค่าเผื่อ) แล้วจึง "สุทธิ", "วัตถุดิบระหว่างทาง" ถูกนับเป็นวัตถุดิบ, หัวข้อ "รายได้อื่น" ไม่มีตัวเลขแล้วยอดรวมไม่มีชื่อ, ผลเสียหายจากเพลิงไหม้อยู่ในกำไรจากการดำเนินงาน — tie-out ล้ม 30 จุด; แก้ EPS ครั้งแรกทำ EPS ของ TMW เพี้ยน 5 ปี (หัวข้อ + เลขหมายเหตุ) จับได้เพราะเทียบ TMW
- **How:** แก้แล้ว 27 พ.ย. 2569 (`extract_fs_lake.py`, `fs_notes_factory.py`, `build_finance_sheet` factory: ผลเสียหาย FY-2565 / เงินชดเชย FY-2566 จากเพลิงไหม้ = แถว `fire_gl` แยกจากรายได้อื่น (key `fire_loss` / `fire_comp`), EBIT = รายได้รวม − ต้นทุน − SG&A + fire_gl (เจ้าของสั่ง 27 พ.ย. 2569)); ด่าน tie-out "current +" ไม่รันเมื่อยอดย่อยไม่มีชื่อ แต่ flag `TIE SKIPPED`; หมายเหตุ "ค่าใช้จ่ายตามธรรมชาติ" (UTP FY-2567+) = ตามลักษณะ; preflight 1 STALE ไม่ขอ seg1_rev เมื่อหมายเหตุบอก "ส่วนงานเดียว" (`single_segment` ใน financials.json) และ 2 MISSING (โรงงาน) ขอเฉพาะบรรทัดที่หมายเหตุของบริษัทมีจริง; เสนอ retro: สคริปต์ `regress_tmw.py` เทียบ TMW อัตโนมัติ
- **Case:** `D:\data_lake\TH\UTP\references\source_notes.md` แถว 27 พ.ย. 2569

### L29 — Mode 1 ครั้งแรกยังไม่มี thesis: preflight ไม่บล็อก แต่แจ้งเจ้าของ | status: promoted → `preflight.py` ข้อ 5 THESIS (NOTE ไม่บล็อก ก่อนมี DeepDive Report ฉบับแรก) + `test_preflight_flags.ThesisFirstCoverage` 2026-12-01
- **Rule:** ไม่มี thesis.md = FAIL ยกเว้นหุ้นที่ยังไม่เคยมี DeepDive Report (Mode 1 initial coverage) = NOTE "ยังไม่มี thesis (S9)"
- **Why:** thesis คือ S9 ของเจ้าของ เขียนหลังรายงานฉบับแรก; เดิม render หุ้นตัวแรกไม่ได้ทั้งที่ check CLEAN
- **Case:** UTP 27 พ.ย. 2569

### L30 — ไฟล์ guru ที่ถูกจัดประเภทใหม่หลัง S0 ต้องไม่หายเงียบ | status: promoted → `guru_digest.py` พิมพ์ "no guru" + `preflight.py` ข้อ 10 GURU FAIL เมื่อสำเนา guru_ ใน work\ ไม่มีไฟล์ใน lake + `test_preflight_flags.GuruOrphan` 2026-12-01
- **Rule:** ทุกสำเนา `work\<T>\md\analyst_notes\guru_<name>__<file>` ต้องมีไฟล์ต้นทางใน lake; ไม่มี = รัน lake_adapter ซ้ำ
- **Why:** `add_item.py` ย้ายไฟล์ไป `THAIVI-deepdive` แล้ว guru_digest ไม่พิมพ์อะไร, preflight ผ่าน แต่ writer ยังอ่านสำเนาเก่า
- **Case:** UTP 27 พ.ย. 2569 (`guru\thaivi_guru\`)

### L31 — nlm_ask รันซ้อนกันไม่ได้ | status: promoted → `nlm_ask.acquire` (lock ต่อ ticker, เก่ากว่า 3 ชม. = รับช่วง) + ไม่เขียน id ซ้ำ + `tests/test_run_guards.py` 2026-12-01
- **Rule:** nlm_ask 1 ticker รันได้ทีละตัว; ก่อนเขียนอ่านไฟล์ซ้ำและไม่เขียนคำถามที่มีแล้ว
- **Why:** รัน 2 ตัวพร้อมกัน Q8–Q14 ถูกถาม 2 รอบ คำตอบขัดกัน
- **Case:** UTP 27 พ.ย. 2569 `nlm_qa.md` 94 KB

### L32 — ยอด YTD ของรายการจ่ายเงินสดลดลง = ไตรมาสเครื่องหมายกลับ ต้อง flag | status: promoted → `extract_fs_lake.derive_quarters` flag `YTD DECREASE` (capex / ปันผล) + `preflight.py` ข้อ 12 FLAGS + `test_preflight_flags.YtdDecrease` 2026-12-01
- **Rule:** รายการจ่ายเงินสด (capex_ppe / capex_intang / capex_mold / div_paid / div_nci) ที่ YTD งวดหลังน้อยกว่างวดก่อน = flag; งวดที่วิเคราะห์ต้องแก้หรือเจ้าของ waive
- **Why:** UTP 'จ่ายซื้อสินทรัพย์ถาวร' 9M/2569 31.59 < 6M/2569 32.04 ลบ. → capex Q3/2569 = +0.45
- **Case:** `D:\data_lake\TH\UTP\references\source_notes.md`

### L33 — writer เขียน "ไม่เปิดเผย" ทั้งที่หมายเหตุงบมี: digest ต้องชี้หมายเหตุ | status: promoted → `deepdive_factory.note_candidates` (ภาษี/BOI, เขตภูมิศาสตร์, ค่าตอบแทนผู้บริหาร, กิจการที่เกี่ยวข้อง, ภาระผูกพันฝ่ายทุน → digest "NOTES") + `etr_flags` (ETR เปลี่ยน > 3 pt) + `tests/test_notes_pointers.py` 2026-12-01
- **Rule:** ก่อนเขียนว่าไม่เปิดเผย ให้อ่านบรรทัดที่ digest ชี้ในหมายเหตุงบปีล่าสุด; ETR เปลี่ยน > 3 pt ต้องอธิบายจากหมายเหตุภาษี/BOI
- **Why:** gate omission ของ UTP เจอ BOI 36.41 ลบ. → 0 (ETR 14.81% → 20.12%), ไม่มีรายได้ต่างประเทศ, ค่าตอบแทนผู้บริหาร 23.16 ลบ. ฯลฯ ที่ writer เขียนว่าไม่เปิดเผย
- **How:** เป็นตัวชี้ (file:line) ยังไม่ใช่ตัวเลขใน FACTS — การดึงตัวเลขหมายเหตุ 5 หัวข้อลง FACTS ยังไม่ทำ; หมายเหตุภาษาอังกฤษของ HTECH พบน้อย (BOI 1 / เขตภูมิศาสตร์ 0 / ภาระผูกพัน 0 บรรทัด)
- **Case:** UTP 28 พ.ย. 2569 `reports\UTP\gate-omission.md`

### L34 — `deepdive.py data/check` ไม่ใส่ `--stock-dir` ห้ามไปทาง hospital เงียบ ๆ | status: promoted → `deepdive.resolve_stock_dir` (โรงงานใช้ work_root\<T>, STOP เมื่อชี้ที่อื่น) + `tests/test_run_guards.py` 2026-12-01
- **Rule:** หุ้นที่อยู่ใน work_root ใช้ `work_root\<T>` เป็นค่าเริ่มต้น; stock-dir ที่ชี้ที่อื่น = STOP
- **Why:** UTP ได้ digest ของ รพ. และเขียนไฟล์ลง `C:\ai\Thstock\UTP`
- **Case:** UTP 29 พ.ย. 2569

### L35 — ข้อความคงที่ของหุ้นตัวแรกห้ามติดไปหุ้นอื่น: ปีบัญชี / ประเภทงบมาจากข้อมูล | status: promoted → `quarterly_factory` (`fiscal.fy_window`, `ENTITY_TEXT[group]`) + `test_preflight_flags.NoTmwConstants` 2026-12-01
- **Rule:** วันสิ้นปีบัญชีมาจาก `fiscal.py`, "งบเฉพาะกิจการ / งบการเงินรวม" มาจาก financials.json `group`; เทสต์ค้นข้อความตายตัวในสคริปต์โรงงาน
- **Why:** UTP (ปิด ธ.ค.) ได้ "ปีบัญชีสิ้นสุด 31 มี.ค." ของ TMW; retro พบว่า HTECH (งบรวม) จะได้ "งบเฉพาะกิจการ (บริษัทไม่มีบริษัทย่อย)" ในหัวรายงานไตรมาส
- **Case:** UTP 29 พ.ย. 2569; HTECH retro 1 ธ.ค. 2569

### L36 — ตัวเลขอุตสาหกรรมจากสคริปต์ต้องตรงกับ summary card ของ bot | status: promoted → `tests/test_sector_paper_card.py` (นำเข้า kt และ บาท/กก. รายไตรมาสทุก HS เทียบ card) 2026-12-01
- **Rule:** `sector_paper.build` ต้องตรงกับ `*_paper-packaging-summary.card.md` ทุกไตรมาสที่ card แสดง
- **Why:** รอบแรกเอาคอลัมน์มูลค่ามาเป็นปริมาณ: fluting Q3/2569 1,455.9 kt แทน 102.9 kt
- **Case:** UTP 29 พ.ย. 2569

### L37 — check ตัวเลขพิสูจน์ "มีอยู่ใน pack" ไม่ใช่ "ถูกต้อง": ห้ามผ่อนเกณฑ์ % ทั้งก้อน | status: promoted → `references/analysis_rules.md` "Script rules from retros" + `number_tolerance.enabled = false` + `tests/test_number_tolerance.py` 2026-12-01
- **Rule:** ผ่อนได้เฉพาะตัวเลขที่ผูกกับ key เดียวใน pack แล้วเทียบกับค่านั้นค่าเดียว
- **Why:** ผ่อน ±1% บน TMW แล้วตัวเลขที่ผิด 2–10% ผ่าน 86%
- **Case:** TMW 30 พ.ย. 2569

### L38 — ราก Thstock / sector อยู่ใน config ไม่ใช่ `C:\ai`; เทสต์ที่ถูกข้ามต้องมองเห็น | status: promoted → `data_roots.py` + `js_config.json` `thstock_dir` / `sector_dir` + `test_shared_helper_import_present` + `tests/conftest.py` (รายชื่อเทสต์ที่ถูกข้ามพร้อมเหตุผลทุกครั้ง) 2026-12-01
- **Rule:** ทุกครั้งที่รัน pytest ต้องเห็นรายชื่อเทสต์ที่ถูกข้าม
- **Why:** commit 1344c14 ลบ `import snapshot as S` → Mode 1 crash แต่เทสต์ผ่านเพราะถูกข้ามเมื่อไม่มี `C:\ai`
- **How:** ข้อ (ก) ให้ bot เขียน sector_trend / Jitta 10y ในรูปแบบที่สคริปต์อ่าน ยังไม่ทำ (งานฝั่ง mydata_bot)
- **Case:** 1 ธ.ค. 2569

### L39 — หุ้นที่มีบริษัทย่อย = งบ 4 คอลัมน์: extractor ต้องรู้จักงบรวม และเจ้าของต้องเห็นตัวเลขที่จัดประเภทใหม่ | status: promoted → `extract_fs_lake.py` group mode + `tests/test_extract_htech.py`, `test_build_factory.GroupFilerRows`; `preflight.py` ข้อ 12 FLAGS (`group` ตรงหัวคอลัมน์งบ + `RECLASS?` ของงวดที่วิเคราะห์) + `test_preflight_flags` 2026-12-01
- **Rule:** หัวคอลัมน์ "งบการเงินรวม" + "เฉพาะกิจการ" = group filer ใช้คู่งบรวม (เจ้าของสั่ง); ตัวเลขเปรียบเทียบที่ไม่มีในงบต้นฉบับไม่ทับ แต่เจ้าของต้องเห็น (`RECLASS?` ของงวดที่วิเคราะห์บล็อกจนกว่าจะแก้หรือ waive)
- **Why:** extractor จาก TMW/UTP อ่าน HTECH ได้ 0 facts; ป้ายหนี้สินตามสัญญาเช่า 2 บรรทัดทำให้เงินสดสุทธิ FY2568 ผิด (459.44 → 398.69 ลบ.)
- **How:** ด้อยค่าค่าความนิยมตัดออกจาก core เต็มจำนวน (เจ้าของสั่ง), FX 2 แถว, ภาษี/ต้นทุนทางการเงินพิมพ์เป็นบวก, หมายเหตุภาษาอังกฤษ 2568–Q2/2569; UTP ได้ lease_lt เพิ่ม 22 งวด (`regress_extract.py` added) — financials.json และรายงาน UTP ที่ publish แล้วยังใช้ตัวเลขเดิม
- **Case:** HTECH 1 ธ.ค. 2569 tie-out 0 / 244

### L43 — ตัวเลขที่บริษัทปรับปรุงย้อนหลัง: ใช้ฉบับล่าสุด flag ไว้ | status: promoted → `extract_fs_lake.apply_restated` + `mda_fx._with_fx` + `preflight.py` ข้อ 12 + `tests/test_restated_latest.py` 2026-12-02
- **Rule (เจ้าของ 2 ธ.ค. 2569):** หุ้นไทยปรับปรุงงบย้อนหลังเป็นปกติ ให้เลือกฉบับปรับปรุง = งบไตรมาส/ปีล่าสุดที่แสดงงวดนั้นเป็นตัวเปรียบเทียบ; กลัวผิดให้ flag/note ไว้กันลืม
- **How:** แทนทั้งงวดพร้อมกัน (รวมแถวที่จัดประเภทใหม่ และแถวต้นฉบับที่ฉบับใหม่ไม่แสดง → 0) เฉพาะเมื่อ tie-out ของงวดนั้นยังผ่าน; เทียบด้วยค่าสัมบูรณ์ 0.0015 ลบ. (tolerance 0.05% เดิมซ่อนการปรับ 0.1 ลบ. บน 374 ลบ.); src เก็บค่าต้นฉบับ; ไตรมาสที่ลบกันข้ามฉบับ flag `MIXED VINTAGE`; MD&A FX เทียบกับ other_income + fx_gain เมื่องบฉบับใหม่แยกแถว FX
- **Why:** กฎเดิม "ต้นฉบับชนะ" ทำให้ TRT มี flag 10+ ข้อรอเจ้าของ และ HTECH 2567 ไม่เห็นแถว FX ที่บริษัทแยกออกมาภายหลัง
- **ผลตอน rebuild:** TMW 16 / UTP 22 / HTECH 40 ค่าเปลี่ยน, tie-out 0 ทุกตัว (TOG, TRT ด้วย); พบบั๊กเดิม: preflight ถือ `NOTE TIE` เป็น NOTE ไม่บล็อก → แก้แล้ว
- **Case:** TRT FY2566 `ขาดทุนจากการด้อยค่าสินทรัพย์อื่น` 6.0 → ฉบับ FY2567 แสดงเป็นขาดทุนจากมูลค่ายุติธรรม 6.196; HTECH Q3-2567 admin 56.985 = admin 43.886 + FX 13.099 ในฉบับ Q3-2568

### L41 — ชุดเอกสาร sector มาจากการเลือกของเจ้าของเท่านั้น; ไฟล์ broker ชื่อเดียวกัน = ฉบับเดียวกัน | status: promoted → `lake_gap.owner_sectors` / `papers_gap` + `lake_adapter.overlay` + `tests/test_lake_gap_l41.py` 2026-12-02
- **Rule:** `lake_gap.py` อ่านโฟลเดอร์ sector จาก `reports\<T>\<T>_assumptions.json` `sectors` (ไม่เลือก = ไม่มีแถว sector); S0 คัดลอก `references\*_BROKER_*` ใน lake เข้า `work\<T>\paper\`; การจับคู่เอกสารเทียบชื่อไฟล์ก่อนเลข id
- **Why:** lake_gap ตั้ง `SECTOR = "Hospital"` ตายตัว — TOG ได้บทวิเคราะห์ healthcare 8 ไฟล์ใน ledger; DAOL ไม่มีเลข id ในชื่อจึงจับคู่ไม่ได้และ Mode 1 มองไม่เห็น
- **How:** แก้ `lake_gap.owner_sectors` / `papers_gap` + `lake_adapter.overlay` (1 ธ.ค. 2569); ยังไม่มีเทสต์ (เสนอเพิ่มตอน retro)
- **Case:** TOG S0 1 ธ.ค. 2569 `work\TOG\_LAKE_GAP.md` 19 → 1 ข้อ

### L40 — ตัวชี้นำเฉพาะหุ้นอ่านจาก `references\leading\` ไม่ใช่จาก dashboard และไม่ใช้ป้ายไฟของ dashboard | status: promoted → `leading_htech.py` / `leading_tog.py` + flag `LEADING_OUTLIER`/`STALE`/`MISSING` + `tests/test_leading_htech.py`, `tests/test_leading_tog.py` 2026-12-03
- **Rule:** ข้อมูลภายนอกที่ใช้กับหุ้นตัวเดียว อ่านจาก `<T>\references\leading\` (bot เขียน) ผ่าน `leading_htech.py`; ใช้ MOC 8 หลักยอดทั้งโลก, Comtrade 6 หลักเป็นสำรองเท่านั้น ห้ามรวมกัน; แสดงตัวเลขดิบ ไม่ใช้ BULLISH/BEARISH; ส่วนงานที่ผูกต้องมีบรรทัดในงบ/One Report กำกับ
- **Why:** การ์ด 1 ของ dashboard ขึ้น NO DATA เพราะปนพิกัด 6 หลัก (ไม่มียอดทั้งโลก) กับ 8 หลัก; เกณฑ์ไฟจราจรเจ้าของยังไม่อนุมัติ (L24)
- **How:** `leading_htech.py` + `quarterly_factory` §7 + flag `LEADING_OUTLIER` / `LEADING_STALE` / `LEADING_MISSING` + `tests/test_leading_htech.py` (1 ธ.ค. 2569)
- **TOG case (1 ธ.ค. 2569):** `leading_tog.py` (HS 90015000/90014000 MOC 8 หลัก + ปลายทางที่เจ้าของระบุ + TOG ÷ ส่งออกไทย, ไม่ใช้ r = −0.29 จาก Tier 3) + `tests/test_leading_tog.py`; ฐาน < 1 ล้านบาท (เลนส์แก้ว) ไม่คำนวณ YoY / outlier; ข้อมูลมี 24 เดือน → n = 3
- **Case:** HTECH Q3-2569 — HS 82079000 มี.ค.69 = 3,424 ล้านบาท (เดือนอื่น ~170–200 ล้าน) ถูก flag; ทดสอบย้อนหลัง HDD vs ส่วนงาน 1 ได้แค่ 3 ไตรมาส

### L42 — งบรวมของหุ้นใหม่มีรูปแบบที่ HTECH ไม่มี: ประกอบวันที่ / ตัดเซลล์ที่ติดกัน / ชื่อบรรทัด "loans to" / ตารางส่วนงานแบบในประเทศ+ต่างประเทศ | status: promoted → `extract_fs_lake.py` + `fs_notes_factory.segments_local_export` + `regress_extract.py` + `tests/test_extract_tog.py` 2026-12-03
- **Rule:** หุ้นใหม่ทุกตัวต้องผ่าน tie-out 0 + `regress_extract.py` (TMW/UTP/HTECH changed/removed 0) + ด่าน NP ของ workbook ก่อนใช้; รายการ "ไม่มีแถว = 0" ต้องไม่ทับงวดที่ยื่นงบ 3 เดือนจริง; ขาดทุนเพลิงไหม้คิดเป็นลบเสมอ (`-abs`)
- **Why:** TOG รอบแรก tie-out ล้ม 38, งบดุลรายไตรมาสหาย (วันที่แยก 2 แถว), "Short-term loans to related party" (สินทรัพย์) ถูกอ่านเป็นเงินกู้ธนาคาร (FY2568 st_debt 2.40 แทน 920), core_np Q2/2569 = −494 ลบ. เพราะขาดทุนเพลิงไหม้พิมพ์เป็นบวก, ส่วนแบ่งบริษัทร่วมไม่ถูกอ่าน → workbook NP FAIL, หัวข้อ "Segment information" ถูกตัดก่อนตาราง
- **How:** `extract_fs_lake.py` (SPLIT_DM_RX, group header ก่อน live, glued-cell rule, ZERO_IF_ABSENT + fx/div, `share_assoc`, lookahead `(?!loans? to)`), `fs_notes_factory.segments_local_export` (คอลัมน์ตัดบัญชีเก็บเป็นส่วนงานสุดท้าย) + nature "significant items only" + `tests/test_extract_tog.py` (1 ธ.ค. 2569)
- **Case:** `D:\data_lake\TH\TOG\references\source_notes.md` แถว 1 ธ.ค. 2569
