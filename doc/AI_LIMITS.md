# ข้อจำกัดของ AI และวิธีบังคับให้ไม่ทำผิดซ้ำ (my_th_factory)

เอกสารศึกษาสำหรับเจ้าของ (ไม่ใช่กฎ — กฎอยู่ที่ `AGENTS.md`, บทเรียนอยู่ที่ `memory.md` L7–L8)
ต้นฉบับ: `D:\.AI\my_project\my_th_hospital\doc\AI_LIMITS.md` (ที่มา: เหตุการณ์ RJH Q3/2569) — fork 26 พ.ย. 2569

---

## 1. AI จำอะไรได้ และลืมอะไร

| สถานการณ์ | AI เห็นอะไร |
|---|---|
| ระหว่างแชทเดียวกัน | ทุกอย่างในบทสนทนา จนกว่าบทสนทนาจะยาวเกิน |
| บทสนทนายาวเกิน | ระบบย่อ (compact) ส่วนเก่าเป็นสรุป รายละเอียดหลุดได้ |
| เปิด session ใหม่ | เห็นเฉพาะไฟล์ที่โหลดอัตโนมัติ: `CLAUDE.md` → `@AGENTS.md` → `@memory.md` |
| ไฟล์อื่นทั้งหมด (SKILL.md, references, doc) | AI ต้องนึกได้เองว่าต้องเปิดอ่าน |

ข้อสรุป: กฎที่เป็นข้อความ AI ข้ามได้ แม้จะเขียนไว้แล้ว → ต้องบังคับด้วยสคริปต์

## 2. หน่วยความจำมี 2 ที่ — ใช้ที่เดียวสำหรับบทเรียน

| | หน่วยความจำส่วนตัวของ Claude | `memory.md` ของโปรเจกต์ |
|---|---|---|
| ที่อยู่ | `C:\Users\jattu\.claude\projects\...\memory\` | `D:\.AI\my_project\my_th_factory\memory.md` |
| ใครเห็น | Claude เท่านั้น | เจ้าของ + ทุก skill / agent / session |
| เจ้าของอนุมัติ | ไม่มีขั้นตอน | status new / inherited / promoted / dropped |
| ประวัติ | ไม่อยู่ใน git | อยู่ใน git |

**กติกา:** บทเรียนและ feedback ของเจ้าของ → `memory.md` เท่านั้น (hook บล็อกการเขียนลงหน่วยความจำส่วนตัว)

## 3. ลำดับความแข็งของการบังคับ

| ระดับ | กลไก | AI ข้ามได้ไหม | ตัวอย่างในโปรเจกต์นี้ |
|---|---|---|---|
| 1 (แข็งสุด) | ด่านในสคริปต์ | ไม่ได้ | `preflight.py`, `source_ledger.py --check`, `check_workbook.py`, ด่าน FISCAL (preflight ข้อ 11) |
| 2 | Hook ของ Claude Code | ไม่ได้ ถ้า matcher จับถึง | `.claude\settings.json`: บล็อก Write/Edit ลง (ก) memory ส่วนตัวของ Claude (ข) `reports\<T>\waivers.md` (ค) `D:\data_lake\...\filings\` และ `transcripts\` — ไม่ครอบคลุมการเขียนผ่าน Bash |
| 3 | ข้อความที่โหลดอัตโนมัติ | ได้ แต่ยาก | `AGENTS.md`, `memory.md` |
| 4 (อ่อนสุด) | ข้อความที่ AI ต้องจำเอง | ได้ง่าย | SKILL.md, references |

หลัก: บทเรียนเริ่มที่ระดับ 3 (`memory.md` status new) แล้วต้องเลื่อนขึ้นไประดับ 1 ให้เร็วที่สุด

## 4. Hook: ต้นทุนและความเสี่ยง

- ไม่ใช้ token (ข้อความเข้าแชทเฉพาะตอนบล็อก); เป็น shell grep บน path ใช้เวลาแทบเป็นศูนย์
- fail-closed สำหรับ render/preflight (เจ้าของตัดสิน 18 พ.ย. 2569 ในโปรเจกต์ต้นแบบ — ใช้ต่อ)
- ปลดการบล็อกได้ทางเดียว: เจ้าของเขียน `reports\<T>\waivers.md` เอง
- ครอบคลุมเฉพาะเครื่องมือ Write/Edit ของ Claude Code; เจ้าของรันเองใน terminal หรือ bot เขียน lake ได้ตามปกติ
- ย้าย path / เปลี่ยนชื่อโฟลเดอร์ → ต้องแก้ข้อความใน hook (ทดสอบซ้ำตามข้อ 6)

## 5. จุดตรวจ preflight (รับมาจาก hospital + ที่โรงงานจะเพิ่ม)

| # | ชื่อ | จุดตรวจ | สถานะใน js_th_factory |
|---|---|---|---|
| 1 | STALE | ชุดข้อมูลทุกชุดมีงวดล่าสุด = งวดเอกสารล่าสุด | inherited — เทียบด้วยป้าย PERIOD ของบริษัท; ตรวจคีย์งวดของ extractor อีกครั้งใน phase 3 |
| 2 | MISSING | แถวว่างทุกงวดแต่เอกสารมีคำค้น | inherited — คำค้นต้องเป็นของโรงงาน (phase 3) |
| 3 | PRICE | ราคาไม่เก่ากว่า factsheet; ราคาใน narrative ตรงตาราง | inherited |
| 4 | VALUATION | ตรรกะตารางมูลค่า | inherited |
| 5 | THESIS | "?" ใน thesis ที่ NotebookLM ตอบแล้ว | inherited |
| 6 | WORK<PUB | ไฟล์ work เก่าทับฉบับ reports | inherited |
| 7 | LEDGER | `source_ledger --check` ต้อง OK | inherited |
| 8 | ORIGIN | ทุกไฟล์ใน reports มาจากสคริปต์ที่รู้จัก | inherited |
| 9 | CHARS | ไม่มีอักขระควบคุมในไฟล์ข้อมูลของหุ้น + `AGENTS.md`, `memory.md` (นับ TAB ด้วย, L11) | inherited + ขยาย phase 2 |
| 10 | GURU | ไฟล์ guru ใน lake = ใน work | inherited |
| 11 | FISCAL | วันที่หน้าชื่อ FS และ PERIOD ตรงกับหัวงบและรอบบัญชี (L14) | **ใหม่ — phase 2 เสร็จ** (`fiscal.header_end`: วันที่ที่พบบ่อยที่สุด, L15) |

ผลรันต่อหุ้นอยู่ที่ `reports\<T>\preflight_<Q>.md`

## 6. การทดสอบ hook (ทำทุกครั้งที่แก้ `.claude\settings.json`)

ส่ง JSON ตัวอย่างเข้า command ของ hook แล้วดู exit code: path ที่ต้องบล็อก = exit 2, path ปกติ = exit 0
ผลทดสอบครั้งแรก 26 พ.ย. 2569 บันทึกใน commit แรกของ repo นี้
