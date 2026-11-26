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

### L3 — ตัวเลข Oppday = Tier 2 | status: inherited → `js_th_factory/scripts/tiers.py` + AGENTS.md (tier ladder)
- **Rule:** ตัวเลขจากสไลด์/คำบรรยาย Oppday ใส่ workbook ได้ แต่ต้องติดป้าย Tier 2 แยกจากตัวเลขงบ (Tier 1); company visit ก็ Tier 2; โบรกเกอร์ / ThaiVI / guru = Tier 3
- **Why:** เป็นคำกล่าวของผู้บริหาร ไม่ผ่านผู้สอบบัญชี แต่เป็นคำของบริษัทเอง น่าเชื่อกว่าคนนอก (เจ้าของตัดสิน 25 พ.ย. 2569)
- **How:** ช่องที่มา ระบุ `Oppday <PERIOD> slide N (PDF p.M) — Tier 2`; ป้าย tier ทุกที่มาจาก `tiers.py` ไฟล์เดียว

### L4 — รายการแหล่งข้อมูลมาจาก index ของ bot ไม่ใช่ AI ค้นเอง | status: inherited → `js_th_factory/scripts/source_ledger.py` + SKILL S0/S7
- **Rule:** ก่อนเริ่มงวดใด สร้างใบรายการแหล่งข้อมูลจาก `D:\data_lake\INDEX.csv` (กรอง ticker + period) แสดงทุกไฟล์ว่า ใช้ / ข้าม (เหตุผล) แล้วให้เจ้าของดูก่อนเขียนรายงาน
- **Why:** AI ค้นไฟล์เองด้วย pattern แล้วพลาด และเจ้าของมองไม่เห็นว่า AI ใช้/ข้ามอะไร
- **How:** `python -X utf8 source_ledger.py <T> <Q>` → `reports\<T>\sources_used_<Q>.md` → เติม use Y/~/N + why → `--check` ต้อง OK ก่อน render
- **Factory note:** ฉบับอังกฤษที่มีฉบับไทยคู่ (FS และ MD&A) แสดงเป็น "ข้าม (มีฉบับไทย)" (เจ้าของอนุมัติ 26 พ.ย. 2569)

### L7 — ความผิดพลาด 1 ครั้ง = จุดตรวจ 1 ข้อในสคริปต์ ตรวจเฉพาะหุ้นที่ทำ | status: inherited → `js_th_factory/scripts/preflight.py` + gate ใน render / workbook
- **Rule:** ทุกความผิดพลาดที่เจอใน run ต้องกลายเป็นจุดตรวจใน preflight (สคริปต์ ไม่ใช้ token) ที่รันก่อนเขียนและก่อน render/workbook; ไม่ผ่าน = หยุด ถามเจ้าของ ห้ามเขียนรายงานอ้อมช่องที่ขาด
- **Why:** การแก้ทีละปัญหาทำให้หุ้นตัวถัดไปพลาดแบบเดิมอีก; ตรวจทุกหุ้นพร้อมกัน = เผา token — ตรวจเฉพาะหุ้นที่กำลังทำ
- **How:** เจอปัญหาใหม่ → เพิ่มจุดตรวจ 1 ข้อ + บทเรียน 1 ข้อที่นี่ → แก้ข้อมูล → รัน preflight ซ้ำ; ช่องที่เจ้าของยอมให้ว่าง บันทึกใน `reports\<T>\waivers.md` (เจ้าของเขียนเท่านั้น)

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

### L14 — งวดของงบมาจากหัวงบ ไม่ใช่ชื่อไฟล์หรือชื่อโฟลเดอร์ SET | status: new
- **Rule:** งวด (PERIOD) และวันที่หน้าชื่อไฟล์ FS ต้องตรงกับวันที่ในหัวงบ ("ณ วันที่ …" / "As at …") และรอบบัญชีของบริษัท; ไม่ตรง = หยุด
- **Why:** bot เดิมแปลงชื่อโฟลเดอร์ SET (`FS3_Year2565_Annual`) แบบปีปฏิทิน งบ 31 มี.ค. จึงถูกตั้งเป็น FY ผิดปี วันที่เป็นอนาคต และงบไตรมาสเลื่อนไป 1 ไตรมาส ถ้าไม่ตรวจ model จะเอางบผิดงวดมาเทียบกัน
- **How:** bot แก้แล้ว (`fiscal_year_end.csv`, อ่านหัวงบ, `renamed_from` / `event_date` ใน manifest); ด่านทำแล้ว 26 พ.ย. 2569 = preflight ข้อ 11 FISCAL + `fiscal.py` (รอ retro เลื่อน status)
- **Case:** TMW 26 พ.ย. 2569 — เดิม `2026-12-31_FS_FY-2569` = งบ 31 มี.ค. 2569 (FY2568), `2026-03-31_FS_Q1-2569` = งบ 30 มิ.ย. 2569; แก้ 2 รอบ → ตรงหัวงบครบ 20 งวด

### L15 — หัวงบอ่านจากวันที่ที่พบบ่อยที่สุด ไม่ใช่บรรทัดแรก: ไฟล์ .xls อาจมีชีตแม่แบบเก่าปน | status: new
- **Rule:** สคริปต์ที่อ่านงวดหรือตัวเลขจากงบ .xls/.xlsx ต้องเลือกชีตหรือบล็อกที่หัวงบตรงกับงวดของไฟล์ (`fiscal.header_end` = วันที่ที่พบบ่อยที่สุด) ห้ามใช้ชีตแรกหรือบรรทัดแรก
- **Why:** งบปี TMW ทุกปี (FY-2564 ถึง FY-2568, .xls) มีชีต "balance sheet cost" หัวงบ 31 มี.ค. 2557/2556 ค้างจากแม่แบบเก่าอยู่ก่อนชีตจริง (ชีตจริงเริ่มบรรทัด 398 ของ .txt) อ่านบรรทัดแรกจะได้งวดผิดและตัวเลขผิดปี
- **How:** preflight FISCAL ใช้ `fiscal.header_end` แล้ว; เสนอให้ phase 3 `extract_financials` ข้ามบล็อกที่หัวงบไม่ตรงงวดของไฟล์ + เทสต์บน TMW FY-2568
- **Case:** TMW 26 พ.ย. 2569 — `2026-03-31_FS_FY-2568_statements.txt` L12 "ณ วันที่ 31 มีนาคม 2557" (แม่แบบ), L398 "ณ วันที่ 31 มีนาคม 2569" (งบจริง)

### L16 — ฉบับอังกฤษของ FS ตั้งชื่อ `<subtype>_en`: กฎไทยก่อนอังกฤษต้องอยู่ที่เดียว | status: new
- **Rule:** การตัดสินว่าไฟล์ใดเป็นฉบับอังกฤษและมีฉบับไทยคู่ ใช้ `lake_adapter.is_english` / `thai_sub` เท่านั้น (lake_adapter, quarter_sources, source_ledger เรียกตัวเดียวกัน)
- **Why:** โค้ด hospital รู้จักแค่ subtype `en`; FS ของ TMW เป็น `statements_en` / `notes_en` / `auditor-report_en` จึงไม่ถูกนับเป็นฉบับคู่ (lake_adapter ไม่แสดงว่าข้าม, ledger ไม่ขึ้น "ข้าม (มีฉบับไทย)", งวดที่มีแต่ฉบับอังกฤษจะหาย)
- **How:** แก้แล้ว 26 พ.ย. 2569: `thai_sub()`, `quarter_sources.pick_fs`, ledger flag `en-twin` + เติม use N / "ข้าม (มีฉบับไทย)"; เทสต์ `tests/test_fiscal_wiring.py`
- **Case:** TMW Q2-2566 ถึง Q3-2568 — ทุกงวดมีฉบับ `_en` คู่กับฉบับไทย

---

### Pending (เจ้าของยังไม่ตัดสิน — ยังไม่ใช่บทเรียน)
- (ว่าง)
