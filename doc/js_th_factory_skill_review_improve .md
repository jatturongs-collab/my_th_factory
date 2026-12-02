# js\_th\_factory skill review: token use, skips and improvements

Nov 30, 2026 · @Jatturong

## 1. How it works

The skill is a pipeline: Python scripts calculate every number, and the AI only writes the explanations. Strict checks run in between.

| Stage | What happens | Who does it |
| --- | --- | --- |
| S0 | Pull filings from the data lake into `work\<T>\`, plus a list of the sources used | Script |
| S1 | Pull the financial statements, check they add up (tie-out), build the 10-tab Excel model | Script |
| S2 | Data summary (digest) plus 11 preflight checks (STALE, FISCAL, VALUATION…) | Script; AI reads \~40 KB |
| S3 | Ask NotebookLM the questions the digest can't answer | **AI + NotebookLM** |
| S4 | Short summary of each guru's view (cached after the first run) | AI, once |
| S5 | FACTS.md (every verified number) | Script |
| S6 | Three writers in parallel (A engine/cost, B operations/market, C judgement), then the parent merge | **AI — the most expensive step** |
| S7 | `check` until CLEAN, then render | Script + **AI fix rounds** |
| S8 | Review agents: critic, omission (premortem and redteam optional) | **AI agents** |
| S9 | Update the thesis | AI drafts, owner approves |

## 2. Which steps use the tokens

The checks themselves cost almost nothing: `preflight`, `check`, `check_workbook` and the tie-out are Python, so roughly 0 tokens. The cost comes from the **AI rounds that run because a check failed**, plus reading and writing. File sizes from the TMW run:

| Step | Evidence | Cost |
| --- | --- | --- |
| S6 writers | Each of 3 writers reads digest (40 KB) + FACTS (74 KB) + nlm\_brief + previous narrative (90 KB), then writes a 112 KB narrative JSON | Highest — same inputs read 3 times; output tokens cost the most |
| S7 fix rounds | Deep-dive v1→v6, quarterly v1→v7, tearsheet v1→v8 | High — each round re-reads errors and edits the large JSON |
| S3 NotebookLM | `nlm_qa.md` = 153 KB, then condensed into the brief | Medium–high |
| S8 gates | Each agent reads report + FACTS + searches raw files; 10–13 KB output each | Medium |
| SKILL.md | 18 KB loaded every run, about half hospital text | Small, but paid every time |

Why the number check causes many fix rounds: in `render_deepdive_factory.py`, `pack_numbers()` / `facts_numbers()` accept a number only if it **exactly matches** a data-pack number rounded to 0, 1 or 2 decimals. Writing 1,234 where the pack has 1,236.4 fails, and the AI must add a `src` or recompute — another round.

## 3. The 1% tolerance

A difference within 1% shouldn't trigger an AI fix round. Loosen only the check that sends work back to the AI; the script-only checks cost nothing to keep strict.

- **Amounts in narrative text:** accept if within ±1% of any number in the pack or FACTS.
- **Percentages:** use an absolute band of ±0.1–0.2 point, not 1% relative. 1% of 12.5% is only 0.125 pt, and 12.5% vs 13.0% should still be caught.
- **Keep exact:** the extractor tie-out (`extract_fs_lake.py`, already \~0.05%), `check_workbook` (a mismatch means a formula bug, not rounding), the balance-sheet identity, and `headline` / `scorecard` fields.

## 4. Skipping steps

Some skips already exist, but there is no "lite" switch yet.

Available today:

- S1: skip when the workbook is current.
- S4: 0 tokens when the guru summary is cached (marked OK).
- S8: redteam only on request; premortem only for a new thesis or a breached kill criterion.
- A preflight FAIL can be waived only by the owner in `reports\<T>\waivers.md` (a hook blocks the AI from writing it).
- `--force` on annual mode overrides the "not due" gate.

Proposed flag: `js_report.py --profile lite|full`

| Step | full (initial coverage / annual) | lite (quarterly / re-run) |
| --- | --- | --- |
| S3 NotebookLM | Ask the questions | Skip if `nlm_brief.md` exists and no new filings arrived |
| S6 writers | 3 lanes | 1 writer, sliced inputs |
| S8 gates | critic + omission | critic only, or none |
| Number check | ±1% | ±1% |

Don't skip preflight STALE/FISCAL, the tie-out, or the guard against fair value before `valuation.approved`. They cost 0 tokens and protect against the worst mistakes.

## 5. What is not complete

Phase 6 (Retro) hasn't started, and several phase 4 items and known bugs are still open.

- **Phase 4 leftovers:** month ranges are still missing from tables the renderer builds (CIPA, §4, flag headers). Premortem's suggested kill criteria P1–P5 are not yet in `TMW_kill_criteria.json`. The S9 thesis is waiting for the owner.
- **Phase 6 Retro:** lessons L14–L28 are still status "new". Eight proposals (L29–L36) wait for the owner. Several are real bugs:
  - L34: `deepdive.py` without `--stock-dir` silently takes the hospital path and writes into `C:\ai\Thstock`.
  - L31: two `nlm_ask` runs can overlap, so questions get asked twice and the answers conflict.
  - L32: quarterly capex can come out positive after YTD subtraction, with no flag.
  - L33: writers say "not disclosed" when the notes do give the figure, which is why the omission gate keeps finding work.
  - L29: a first-coverage stock can't render because S7 needs a thesis, but the thesis is S9.
- **Stock coverage:** TMW done, UTP in progress, HTECH has a folder. TOG, TRT and STP not started; TRT has no lake folder. TOG/TRT Oppday transcripts are still outside the lake.
- **Housekeeping:** the SKILL.md description still says "phase 4 of 6" although phase 5 is effectively done. Two old worktrees remain in `.claude\worktrees\`.

## 6. Recommendations

The biggest savings come from cutting fix rounds and duplicated reading, not from removing checks. Ranked by token savings:

1. **Add the ±1% / ±0.1 pt tolerance** in `bad_numbers()` — cuts the most fix rounds.
2. **Give each writer only its slice.** A small script splits FACTS/digest by lane (A: segments, cost, CIPA; B: SG&A, capacity, customers). Duplicated reading drops from 3× to about 1×.
3. **Fix L33 in the script:** `fs_notes_factory.py` pulls BOI/tax, geography, key-management pay, related-party balances and capex commitments into FACTS, so the omission gate finds less.
4. **Fix L31 and L34** (a lock file per ticker; STOP when `--stock-dir` is missing) — both waste tokens on rework.
5. **Use a cheaper model for gates and the omission search** (`model: sonnet` or `haiku` in the agent definitions); keep Opus for writers A–C and the parent merge.
6. **Shorten SKILL.md:** move hospital text and "Lessons from the first run" out, leaving a stage table and pointers — saves about half of the 18 KB every run.
7. **Render once:** run `check` until CLEAN before `render`, so there aren't v1…v7 of the same quarter.
8. **Condense NotebookLM answers automatically:** a script turns `nlm_qa.md` into `nlm_brief.md` with only the grep-verified numbers.

The skill's design is sound: a script owns every number, `src` is required, and there is no fair value until the owner approves. Keep that; the cost comes from duplicated reading and strict-match fix rounds.

---

## 7. Review Update & Step-by-Step Prompts (2 Dec 2026)

### 7.1 สิ่งที่เปลี่ยนไปแล้วหลัง 30 พ.ย. 2569
- **ทำแล้ว:**
  - มี `run_profile.py` (`lite` / `medium` / `full`) ตาม `js_config.json`
  - S6 เปลี่ยนเป็น **1 writer เรียง `A → B → C → P`** (ตัดปัญหาอ่าน input ซ้ำ 3 รอบ)
  - บั๊ก **L29, L31 (`nlm_ask.lock`), L32 (`YTD DECREASE`), L34 (`resolve_stock_dir`)** ถูกแก้ไขและมี unit tests ผ่านแล้ว (`promoted` 2026-12-01)
  - **`number_tolerance` ถูกปิดไว้ (`enabled: false`)** หลังวัดผลบน TMW แล้วพบว่า ±1% ปล่อยตัวเลขผิด 2–10% ผ่านถึง 86% (ใช้ `nearest_hint` ช่วยแก้แทน)
- **ช่องว่างที่ยังเหลือ + ข้อเสนอเพิ่มเติม (เรียงตามความคุ้มค่า):**
  1. **ลด Baseline Token:** `SKILL.md` (191 บรรทัด) และ `memory.md` (239 บรรทัด) ยังมีข้อความ hospital legacy และรายละเอียดเก่าปนอยู่ ทำให้เปลือง token ทุก session
  2. **อัปเกรด S3 Question Bank:** นำคำถามเชิงลึกเฉพาะโรงงานไทยจากคลัง 4 ชั้น (เช่น `F13` Inventory 3-test, `F16` Promise ledger, `F18` BOI/subsidy-stripped margin, `FL-COMMODITY`, `FL-CHOKE`) เข้า `question_bank_factory.md` โดยตัดข้อที่ซ้ำกับ S1/S2 หรืออยู่นอกเอกสารบริษัทออก
  3. **ดึงหมายเหตุ 5 หัวข้อลง `FACTS.md` (ปิด L33 เต็มตัว) + เก็บงานค้าง L26/L41:** ให้ `fs_notes_factory.py` ดึงตัวเลข BOI/ภาษี, ภูมิศาสตร์, ค่าตอบแทนผู้บริหาร, กิจการที่เกี่ยวข้อง และภาระผูกพัน ลง `FACTS.md` โดยตรง ลดการที่ writer ต้องเปิดอ่านไฟล์ raw หรือโดน omission gate ตีกลับ
  4. **Fact-Binding Check แทน ±1% Tolerance:** ผูกตัวเลขสำคัญใน narrative กับ `pack_key` เพื่อเช็กความถูกต้องระดับตัวแปร แทนการเปิด tolerance แบบกว้าง
  5. **แยก Config ต่อหุ้น & รวม Leading Engine:** ย้ายข้อยกเว้นรูปแบบงบของหุ้นใหม่ (L28, L39, L42) ไปไว้ใน config/adapter ต่อหุ้น และรวม `leading_cipa.py` / `leading_tog.py` / `leading_htech.py` เป็น engine กลางตัวเดียว

---

### 7.2 Step-by-Step Prompts สำหรับสั่ง Claude Code ทำทีละขั้น

> วิธีใช้: ก๊อปปี้ทีละ Step ส่งให้ Claude Code ทำจบเป็นรอบๆ (พร้อมรัน pytest ยืนยันทุกครั้ง)

#### Step 1 — ลด Baseline Token ใน `SKILL.md` และ `memory.md`
```text
อ่าน .claude/skills/js_th_factory/SKILL.md และ memory.md
1) ย้ายส่วน hospital-only text และ "Lessons from the first run (RJH v11-v12)" ออกจาก SKILL.md ไปไว้ใน doc/ หรือ SKILL_legacy.md ให้เหลือเฉพาะกติกา factory, ตาราง Pipeline S0-S9, Run class และ path pointers
2) ย่อบทเรียนใน memory.md ที่ status เป็น promoted แล้วให้เหลือแค่ Rule 1-2 บรรทัด + ปลายทาง (ย้ายรายละเอียด Case ยาวๆ ไปเก็บใน doc/promoted_lessons_archive.md)
3) ห้ามลบกฎหรือเงื่อนไขที่ยังใช้งานอยู่ แสดง diff ให้ดูก่อน commit และรัน pytest
```

#### Step 2 — อัปเกรด S3 Question Bank (`question_bank_factory.md`)
```text
อ่าน .claude/skills/js_th_factory/references/question_bank_factory.md
1) เพิ่มคำถามคัดกรองเฉพาะหุ้นโรงงานไทยเข้าหมวด L2/L3 ได้แก่:
   - Inventory-health 3-test (RM/WIP/FG, contract liabilities, payables-to-inventory, utilization)
   - Promise ledger (เป้าที่ผู้บริหารให้ย้อนหลัง 4 ไตรมาส vs ผลจริง แยกตาม root cause)
   - Subsidy/BOI-stripped margin (ผลกระทบ BOI/เครดิตภาษีต่อ COGS/ETR และวันหมดอายุสิทธิ)
   - Commodity/Choke-owner lens (price vs volume pass-through, lead-time, substitution risk)
2) ตัดหรือห้ามถามข้อที่ S1/S2 คำนวณให้แล้ว (segment mix, 3-yr KPI, EPS/FCF) และข้อที่อยู่นอกเอกสารบริษัทใน _nlm_staged
3) คงกติกาสั่งระบุช่วงเดือนของปีบัญชี และให้ตอบเป็นภาษาไทยพร้อมตัวเลข ชื่อเอกสาร และเลขหน้า
```

#### Step 3 — ปิด L33 เต็มตัว (ดึงหมายเหตุ 5 หัวข้อลง `FACTS.md`) และเก็บงานค้าง L26/L41
```text
1) แก้ fs_notes_factory.py และ build_facts.py ให้ดึงตัวเลขสรุปของหมายเหตุ 5 หัวข้อ (BOI/ภาษี, รายได้ตามภูมิศาสตร์, ค่าตอบแทนผู้บริหาร, ยอดคงค้างกิจการที่เกี่ยวข้อง, ภาระผูกพันฝ่ายทุน) ลง FACTS.md พร้อม file:line (ไม่ใช่แค่ pointer)
2) แก้ render_quarterly.py check ให้ตรวจอักขระควบคุมด้วย _all_strings() เหมือน render_deepdive_factory.py (ปิด L26)
3) เพิ่ม unit test สำหรับ lake_gap.owner_sectors / papers_gap (ปิด L41)
4) รัน python -X utf8 -m pytest -q tests/ และ regress_extract.py ยืนยัน TMW/UTP/HTECH ไม่เปลี่ยน
```

#### Step 4 — ลดเวลาแก้ Extractor เวลาเพิ่มหุ้นใหม่ (Config-driven Layout)
```text
อ่าน extract_fs_lake.py และบทเรียน L28, L39, L42 ใน memory.md
ออกแบบโครงสร้าง fs_layout ใน reports/<T>/<T>_assumptions.json (หรือไฟล์ adapter) เพื่อแยกค่าเฉพาะหุ้น เช่น group/single, special lines (เช่น fire_gl), และ note aliases ออกจากโค้ดกลางของ extract_fs_lake.py
เริ่ม refactor ทีละส่วนโดยรัน regress_extract.py (TMW/UTP/HTECH/TOG) และ pytest หลังแก้ทุกครั้ง ต้องได้ changed/removed = 0
```

#### Step 5 — รวม Leading Indicator Scripts และทำคำสั่งเตรียมข้อมูลรวดเดียว
```text
1) สำรวจ leading_cipa.py, leading_htech.py, leading_tog.py และ sector_paper.py เพื่อออกแบบ leading_engine.py กลางที่อ่านพิกัด/เงื่อนไข outlier/stale จาก <T>_assumptions.json
2) เพิ่มคำสั่ง `js_report.py prepare --ticker <T> [--quarter <Q>]` ที่รัน S0 (lake_adapter + source_ledger) -> S1 (extract_fs_lake + check_workbook) -> S2 (data + preflight) -> plan ในคำสั่งเดียว (0 AI tokens) แล้วหยุดแสดงผลทันทีถ้าเจอ STOP หรือ FAIL
3) รัน pytest ครบชุดเพื่อยืนยันความเข้ากันได้กับหุ้นเดิมทั้งหมด
```
