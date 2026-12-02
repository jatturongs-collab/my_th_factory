# FAQ — การใช้งานและปรับปรุง `my_th_factory` / `js_th_factory`

รวบรวมคำถาม–คำตอบจากการทบทวนระบบ (2 ธ.ค. 2569) เพื่อใช้อ้างอิงย้อนหลัง

---

## 1. ภาพรวมสกิล `js_th_factory`: จุดแข็ง จุดอ่อน และสิ่งที่ควรปรับปรุง

### Q1: จุดแข็งหลักของโปรเจกต์และสกิลนี้คืออะไร?
1. **การกำกับดูแลข้อมูลและป้องกัน AI มั่วตัวเลข:**
   - แยก Tier ชัดเจน (Tier 1 งบ/MD&A, Tier 2 Oppday/CV, Tier 3 โบรก/Guru/Leading)
   - บังคับ **Script-first enforcement** (`preflight.py` 12 ด่าน, `check_workbook.py`, `source_ledger.py --check`) และ hook ใน `.claude/settings.json` บล็อกการเขียนทับต้นฉบับใน lake, `waivers.md`, และ memory ส่วนตัวของ Claude
   - มีบทเรียนจากงานจริงที่แปลงเป็น automated tests แล้ว เช่น `regress_extract.py` (กันแก้ extractor หุ้นใหม่แล้วทำหุ้นเดิมเพี้ยน, L28), การปิด `number_tolerance` เป็น `false` (L37), และการห้ามประเมินมูลค่าเหมาะสม/peer/phase ก่อนเจ้าของอนุมัติ (L20, L24)
2. **ออกแบบตรงบริบทหุ้นโรงงานไทย:** จัดการปีบัญชีไม่ตรงปฏิทิน (`fiscal.py` + ช่วงเดือนกำกับ L17), CAPEX เงินสดจ่ายจริงเท่านั้น (L19), แยก FX/รายการพิเศษออกจาก core profit, และเรียงลำดับความสำคัญตาม GP contribution + leading indicator (`references/factory_playbook.md`)
3. **ประหยัด Token ด้วยสคริปต์คำนวณ:** ขั้นตอน `S0, S1, S5, S7` เป็น Python (0 AI tokens) ให้ AI อ่านเฉพาะ digest (~4k tokens) และ `nlm_brief.md` แทนการเปิดเอกสารทั้งฉบับ และมี `run_profile.py` แบ่ง `lite / medium / full`

### Q2: จุดอ่อนและคอขวดที่พบมีอะไรบ้าง?
1. **Extractor เปราะบางต่อรูปแบบงบของหุ้นใหม่:** ทุกครั้งที่เพิ่มหุ้นใหม่ (UTP → HTECH → TOG) มักต้องแก้ regex/rule ใน `extract_fs_lake.py` และ `fs_notes_factory.py` (L28, L39, L42)
2. **ยังมีร่องรอย Legacy จาก `js_th_hospital`:** ข้อความและไฟล์อ้างอิงฝั่งโรงพยาบาลยังปนอยู่ใน `SKILL.md` และ `BLUEPRINT.md` ทำให้ baseline context token สูง
3. **S6 ทำแบบเรียงลำดับ (Sequential):** การเปลี่ยนเป็น 1 writer เขียน `A → B → C → P` ใน session เดียวช่วยเรื่องความเชื่อมโยงและลดการอ่านซ้ำ 3× แต่ใช้เวลารอนานขึ้นและ context สะสมยาว
4. **งานค้างบางจุด:** Hook ดักเฉพาะ `Write|Edit` (ไม่ดัก Bash), `render_quarterly.check` ยังไม่เปลี่ยนไปใช้ `_all_strings()` แบบ `render_deepdive_factory` (L26), และหมายเหตุ 5 หัวข้อ (L33) ยังเป็น pointer ใน digest ยังไม่ถูกดึงเป็นตัวเลขลง `FACTS.md` อัตโนมัติ

### Q3: ลำดับความสำคัญของการปรับปรุง (Priority Roadmap) ควรทำอะไรก่อน?
1. **P1:** กระชับ `SKILL.md` / `memory.md` และแยก Core Engine ออกจาก Industry Domain เพื่อลด baseline token และกัน bug ข้ามสาย
2. **P2:** แยก config รูปแบบงบเฉพาะหุ้น (`fs_layout` ใน assumptions/adapter) ออกจาก `extract_fs_lake.py`
3. **P3:** ดึงตัวเลขหมายเหตุ 5 หัวข้อ (L33) ลง `FACTS.md` อัตโนมัติ + ปิด L26/L41
4. **P4:** รวม `leading_*.py` เป็น `leading_engine.py` กลางตัวเดียว และเพิ่มคำสั่ง `js_report.py prepare` รันขั้นตอน 0-token (S0→S2+preflight+plan) ในคำสั่งเดียว

*(รายละเอียด Prompt สำหรับสั่ง Claude Code ทำทีละขั้นดูได้ใน [`doc/js_th_factory skill review token use, skips and improvements.md`](file:///mnt/d/.AI/my_project/my_th_factory/doc/js_th_factory%20skill%20review%20token%20use,%20skips%20and%20improvements.md#L96-L159))*

---

## 2. S3 (NotebookLM Q&A): ที่อยู่ไฟล์ Template และ Format

### Q4: ชุดคำถาม S3 อยู่ตรงไหน และมี Template/Format อย่างไร?
มี 2 ระดับ:
1. **คลังคำถามกลางของสกิล (L0–L3):** `.claude/skills/js_th_factory/references/question_bank_factory.md` (AI เลือกถามเฉพาะข้อที่ S2 digest ยังไม่มีคำตอบ)
2. **ชุดคำถามเฉพาะหุ้นของเจ้าของ:** `reports\<T>\<T>_nlm_questions.md` (ดูตัวอย่างจริงได้ที่ `reports\TMW\TMW_nlm_questions.md`)

**Format ที่สคริปต์ `nlm_questions.py` บังคับ:**
```markdown
### คำถามที่ 1: ชื่อหัวข้อสั้นๆ
> **Prompt ยิงถาม NLM:**
> "ข้อความคำถามที่จะยิง..."
```
- หัวข้อต้องขึ้นต้นด้วย `### คำถามที่ <ตัวเลข>: <ชื่อหัวข้อ>` (เลขห้ามซ้ำ)
- ข้อความคำถามต้องอยู่ในบรรทัดที่ขึ้นต้นด้วย `> ` (สคริปต์จะตัด `> **Prompt...` ออกอัตโนมัติ)
- เมื่อรัน `python -X utf8 nlm_questions.py <T>` จะได้ `reports\<T>\questions_v<N>.json` แล้วส่งให้ `nlm_ask.py <T> <json>` ยิงพร้อมกันทีละ 3 ข้อ (`nlm_max_parallel: 3`), ต่อท้ายคำสั่งให้ตอบไม่เกิน 15 บรรทัด (`BRIEF`), และบันทึกสะสมลง `reports\<T>\nlm_qa.md` (ถ้า > 60 KB ค่อยย่อเป็น `nlm_brief.md`)

---

## 3. การนำคลังคำถาม 4 ชั้น (`compound-os`) มาใช้ใน S3

### Q5: เอาคลังคำถาม 4 ชั้น (`3P-Q1..7`, `Blind-spot`, `F1..F18`, `FL-*`) มาใส่ดีไหม และต้องแก้อะไรบ้าง?
**ดีมากในเชิงเนื้อหา** โดยเฉพาะชุด Forensic (`F1–F18`) และ Framework-Lens (`FL-*`) แต่ **ควรคัดกรองก่อนใส่** ไม่ควรก๊อปวางทั้งหมด:

- **ข้อที่ควรตัดออก / ไม่ต้องยิง NLM:**
  - **ซ้ำกับ S1/S2:** เช่น `3P-Q1` (segment mix), `3P-Q2` (margin/growth 3 ปี), `3P-Q7` (EPS/FCF/share) — สคริปต์ S1/S2 คำนวณจากงบ Tier 1 ให้แล้ว
  - **NLM ตอบไม่ได้ (อยู่นอกเอกสารบริษัท):** เช่น `FL-EMVAL-*` (macro/rate), `FL-COMMODITY-3` (ตัวเลขคู่แข่งนอก filing), `FL-PROCURE-1` ครึ่งหลัง (ผลประมูลสาธารณะ) — เพราะ NotebookLM `<T>` มีเฉพาะ `filings\` และ `transcripts\`
  - **ไม่ตรงโมเดลโรงงานไทย:** เช่น `FL-SWAI`, `FL-PLATFORM`, `FL-CREDIT`, `F7`, `F17` (preferred/CoD แบบสหรัฐฯ)
- **ข้อที่แนะนำให้ใช้กับหุ้นโรงงานไทย:**
  - `F1` (รายได้ intersegment), `F2` (one-time ในกำไรสุทธิ), `F3` (Capex vs FCF), `F4` (ตัวถ่วงใน segment), `F6` (Risk factor ที่เปลี่ยนเทียบปีก่อน), `F9` (ลูกค้ากระจุก/related-party), `F10` (capacity-gated vs demand-gated), `F11` (CCC + OCF/NI), **`F13` (Inventory-health 3-test)**, **`F16` (Promise ledger)**, **`F18` (BOI/Subsidy-stripped margin)**
  - `FL-COMMODITY`, `FL-CHOKE`, `FL-CASTLE`
- **วิธีจัดวางและปรับ Format:**
  - คำถามกลางของโรงงานให้นำไปใส่ใน `references/question_bank_factory.md` (ไม่ต้องใช้ format `### คำถามที่...`) โดยเพิ่มกติกา: **ระบุช่วงเดือนของปีบัญชีเสมอ** (เช่น "ปีบัญชี เม.ย.2568–มี.ค.2569") และสั่ง **"ตอบเป็นภาษาไทย คงตัวเลข ชื่อเอกสาร และเลขหน้า"**
  - `reports\<T>\<T>_nlm_questions.md` เก็บเฉพาะคำถามเจาะจงตัวบริษัทนั้นๆ (หรือถ้าอยากยิงชุด 4 ชั้นตรงๆ สามารถสร้าง JSON `[{"id": "F13", "layer": "L2", "q": "..."}]` แล้วยิงด้วย `nlm_ask.py <T> <file.json>` ได้เลย)

---

## 4. การเพิ่มคำถาม / Thesis ใหม่ และผลต่อ Token (`lite / medium / full`)

### Q6: ถ้ามีคำถามเพิ่ม หรือมี Thesis ใหม่ ต้องรันสกิลใหม่ทั้งหมดไหม?
- **กรณี 1 — แค่เพิ่มคำถามใน `<T>_nlm_questions.md` (ยังไม่ออกรายงานใหม่):**
  - **ไม่ต้องรันทั้งสกิลใหม่** แค่เติม `### คำถามที่ <เลขถัดไป>: ...` ต่อท้ายไฟล์ แล้วรัน:
    1. `python -X utf8 nlm_questions.py <T>`
    2. `python -X utf8 nlm_ask.py <T> reports\<T>\questions_v<N>.json`
  - `nlm_ask.py` เช็ก `### <id> ` ใน `nlm_qa.md` อัตโนมัติ **ไม่ถามซ้ำข้อเดิม** (L31) จึงยิงเฉพาะข้อใหม่ (0 AI tokens ในการยิง; ใช้ token เฉพาะตอนให้ AI สรุปลง `nlm_brief.md` / `FACTS.md`)
- **กรณี 2 — มี Thesis ใหม่ หรือออกรายงานฉบับอัปเดต:**
  - ไม่ต้องรัน S0–S1 ใหม่ (ถ้าไม่มีงบใหม่ออก) และ S3 จะข้ามคำถามเดิมที่ตอบไปแล้ว ให้เลือกคลาสใน `run_profile.py` ตามลักษณะงาน:

| โหมด | S3 (NotebookLM) | S6 (เขียนรายงาน) | S8 (ตรวจสอบคุณภาพ) | การใช้ Token & เหมาะกับงานแบบไหน |
|---|---|---|---|---|
| **`lite`** | ข้าม (ใช้ `nlm_brief.md` เดิม) | 1 writer อ่านเฉพาะ data pack + `thesis.md` + `external.items` | **ไม่มี** | **ต่ำสุด** — เหมาะกับอัปเดตงบไตรมาสปกติที่ไม่มีสัญญาณเตือน (**ไม่เหมาะ** กับการเปลี่ยน thesis) |
| **`medium`** | ถามเฉพาะประเด็นที่กระตุ้นให้เปลี่ยน (≤ 3 ข้อ) | 1 writer อ่าน input ครบครั้งเดียว เขียน `A → B → C → P` | `critic` + `omission` (แก้ 1 รอบ) | **ปานกลาง** — เพิ่ม token ตรงอ่าน input ครบ + รัน 2 subagents ใน S8; เหมาะกับ **เพิ่มคำถามเฉพาะจุด / ปรับมุมมองบางส่วน** |
| **`full`** | ยิงชุดเจ้าของ + question bank (เฉพาะข้อที่ยังไม่มีใน `nlm_qa.md` และ digest) | 1 writer อ่าน input ครบครั้งเดียว เขียน `A → B → C → P` | `critic` + `omission` + **`premortem`** (เมื่อ thesis ใหม่/เกณฑ์พัง) | **สูงสุด** — เพิ่ม token จาก `medium` ตรงสรุป/verify คำตอบ NLM ใหม่ และรัน `premortem` เพิ่ม; เหมาะกับ **เปิดหุ้นใหม่ หรือเปลี่ยน Thesis หลักใหม่ทั้งก้อน** |

> **หมายเหตุ:** ขั้นตอนที่เป็น Python ล้วน (`S0`, `S1`, `S5`, `S7 check/render/tearsheet`) ใช้ **0 AI tokens** เท่ากันทุกโหมด
