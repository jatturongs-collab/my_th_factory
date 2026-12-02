---
name: js_th_factory
description: WORK IN PROGRESS (phase 4 of 6 done 27 Nov 2569 - annual + quarterly reports run for TMW; charts = tearsheet.py). Deep-dive of a SET/mai-listed Thai factory or manufacturing stock (TMW, UTP, TOG, HTECH, TRT ...) from the data lake - 10-tab model, annual deep-dive in the owner's priorities 1-5 (S0-S9, guru view instead of K. Pop phases) and quarterly update, with operating-leverage analysis, non-calendar fiscal years, every number sourced. Thai factory stocks only.
---

# js_th_factory (SET/mai factory stocks) - WORK IN PROGRESS

> **Status 26 Nov 2569: phase 2 done** (`scripts/fiscal.py` = every period/date; preflight 11 FISCAL; CHARS also checks
> AGENTS.md + memory.md; ledger / external_sources / js_report / notes_q / quarter_sources use the stock's fiscal year;
> FS Thai before English incl. `<sub>_en`). **Phase 3 done** (S1 model: `extract_fs_lake.py`, `fs_notes_factory.py`,
> `build_finance_sheet.py` factory mode). **S2 data done 27 Nov 2569:** `deepdive.py data` dispatches to
> `deepdive_factory.py` (factory digest: fiscal month ranges, segments, inventory, nature, current multiples only - L20;
> phase / score / peers / sector say "รอเจ้าของ" until the owner decides; assumptions `peers`, `sectors`, `trend_base`);
> preflight 4 VALUATION and 8 ORIGIN have a factory mode. **Phase 4 Mode 1 done 27 Nov 2569:** `deepdive.py check/render`
> dispatch to `render_deepdive_factory.py` (sections = owner priorities 1-5, narrative schema
> `references/factory_narrative_schema.md`, factory S6 lanes below, `question_bank_factory.md`, `factory_taxonomy.md`,
> factory items in `gates.md`, `assets/thesis_TEMPLATE_factory.md`). **Charts 27 Nov 2569:** `tearsheet.py` is the only
> chart engine for factory stocks - its panels are embedded in both reports and its one-page HTML is written beside
> them (see "Charts" below). Hospital text below (SSO, beds, OPD/IPD) is kept
> for the hospital path only; where a factory row exists, it wins.
> Plan and phase status: `D:\.AI\my_project\my_th_factory\doc\BLUEPRINT.md` §5.

Forked from `D:\.AI\my_project\my_th_hospital\.claude\skills\js_th_hospital\` (26 Nov 2569).
Root rules: `D:\.AI\my_project\my_th_factory\AGENTS.md` (Thai replies, never invent numbers, owner decides).

## Standing principles (never drop)
- **Factory stocks (owner 27 Nov 2569): `references/factory_playbook.md` priorities 1-5** - (1) the product that contributes the
  most profit + its leading indicator (TMW: magnesium = camera bodies -> CIPA), (2) raw-material cost, (3) SG&A trend,
  (4) capacity / utilization, (5) competitors, customers, substitutes. No K. Pop phase thresholds: use the owner-chosen
  guru view (TMW: ohm150).
- Revenue splits: factory = F1-F6 / C1-C4 in `references/factory_taxonomy.md`.
- **Charts (factory, owner 27 Nov 2569): `tearsheet.py` only.** Its panels (`meta["parts"]`: summary, seg_rev, seg_gp,
  inv, annual, div) are swapped into the report HTML at `⟦ts:<key>⟧` markers by `tearsheet.swap()`; the .md keeps a
  one-line pointer. Never draw a factory chart anywhere else (`segment_history.py` keeps the fiscal-year table only).
- A script computes every number; the AI writes reasons with `src`. `check` must end `RESULT: CLEAN`.
- Checklist `owner` items (b5, p3, t2-t4, g1-g3) are never answered by the AI.

## Paths
| What | Where |
|---|---|
| Lake (Tier 1/2/3, `scripts/tiers.py`) | `D:\data_lake\TH\<T>\` filings, transcripts (+ `transcripts\cv\`), references (+ `guru\<name>\`, `thesis.md`) |
| Seed (read only) | `G:\My Drive\00_AI_Project\Thstock\<T>\` - only what the lake lacks (factsheet, Oppday PDFs, md/quarter, assumptions) |
| Work folder | `D:\.AI\my_project\my_th_factory\work\<T>\` (rebuildable; `_ADAPTER.json` says where each file came from) |
| Reports | `D:\.AI\my_project\my_th_factory\reports\<T>\` (versions, FACTS, nlm_qa, gate notes) |
| Settings | `js_config.json` here; `D:\.AI\mydata_bot\config\config.json` |

Shared data (owner 1 Dec 2569, `C:\ai` / `AI_ROOT` retired): `js_config.json` `thstock_dir` = `D:/data_lake/TH` (other stocks,
peers) and `sector_dir` = `D:/data_lake/etc/sectors` (sector papers + data files), read by `scripts/data_roots.py` (env
`THSTOCK_DIR` / `SECTOR_DIR` override). If a script prints STOP, ask the owner; never guess.
Run from `scripts\`: `python -X utf8 ...`, `W=D:\.AI\my_project\my_th_factory\work\<T>`.

## Pipeline
| Stage | Do | Tokens |
|---|---|---|
| S0 | `lake_adapter.py <T>` - build/refresh `work\<T>\` (lake FS + MD&A + One Report + gurus over the Thstock seed; `lake_gap.py` writes `work\<T>\_LAKE_GAP.md` = what still came from outside the lake). Then `source_ledger.py <T> <latest Q>` -> `reports\<T>\sources_used_<Q>.md`: show the owner the list, flags and the Lake gaps section before writing; never search other folders for a gap - the owner fixes the fetch chain (read project `memory.md` first) | 0 |
| S1 | Only if the workbook is needed or stale: `extract_fs_lake.py <T>` (factory: lake FS statements + notes, company period keys, tie-out must say 0 failed; replaces `extract_financials.py`), `one_report_factory.py <T>` (One Report tables, Tier 1: revenue by country, customer industry parent vs group, capacity/utilisation summed from product rows -> `<W>\report\<T>_one_report.json`; prints a flag when a printed total does not add up), then `build_finance_sheet.py build -f <W>\report\<T>_financials.json -a <W>\report\<T>_assumptions.json -o <W>\report` (factory mode when the financials come from `extract_fs_lake.py`: single entity, Segments / Inventory / Nature tabs + 'รายได้ตามประเทศ (Country)' when `<T>_one_report.json` exists (owner 1 Dec 2569), headers 'FY2568 (เม.ย.68–มี.ค.69)', CAPEX = cash paid only, no fair value until `valuation.approved` - memory.md L19/L20; `init --set-factsheet <lake>\references\*_FACTSHEET_set-data.json` drafts market data only), `check_workbook.py` until CLEAN (`references/workflow_finance_sheet.md`) | 0 |
| S2 | `deepdive.py data --stock-dir "$W" --ticker <T>` -> read the digest (about 4k tokens). Note ROOTS and INCOMPLETE INPUTS lines. Then `preflight.py <T> <Q>` (11 checks for this ticker only: STALE, MISSING, PRICE (incl. prices quoted in the narrative), VALUATION, THESIS, WORK<PUB, LEDGER, ORIGIN, CHARS, GURU, FISCAL; result also in `reports\<T>\preflight_<Q>.md`). FAIL -> stop, show the owner the table, fix the data or the owner writes `reports\<T>\waivers.md` (the AI never writes it; a hook blocks it). `render` and `deepdive_workbook.py` run the same gate and refuse on FAIL | low |
| S3 | **NotebookLM Q&A**: first the owner's set `reports\<T>\<T>_nlm_questions.md` (`nlm_questions.py <T>` -> `reports\<T>\questions_vN.json` -> `nlm_ask.py <T> <json>`), then `references/question_bank_factory.md` (hospital: `question_bank_hospital.md`) -> `reports\<T>\nlm_qa.md`. Ask only what the digest lacks; max 3 in flight. **Do not read One Report / MD&A / Oppday files whole**; open a cited page only to verify a number that drives a conclusion | medium |
| S4 | `guru_digest.py <T>` -> for each guru marked NEW/STALE, read his files once, write `references\guru\<name>\DIGEST.md` (<= 60 lines, file:line, labelled opinion), then `--stamp <name>`. OK = read DIGEST only | 0 if cached |
| S5 | `build_facts.py <T>` -> `reports\<T>\<T>-FACTS.md`. Append verified NotebookLM figures under its NotebookLM block | 0 + small |
| S6 | **One writer, sections in order** (below) -> `merge_lanes.py <T>` -> `work\<T>\report\<T>_deepdive_narrative.json` | medium |
| S7 | Fill use/how/why in the ledger, `source_ledger.py <T> <Q> --check` must say OK -> `deepdive.py check` until CLEAN -> `deepdive.py render` (refuses unless preflight passes) (next free version; factory: tearsheet panels in §1 segments,
§2 inventory/DIO, §7 annual + dividend, and `<T>_tearsheet_Q4-<last FY>-vN.html` beside the report) -> `deepdive_workbook.py --stock-dir "$W" --ticker <T>` -> `lake_adapter.py <T> --publish` | 0 |
| S8 | Gates: `references/gates.md` (critic + omission every run; redteam only when asked). One fix round | low-medium |
| S9 | Thesis: update `D:\data_lake\TH\<T>\references\thesis.md` (template: factory `assets/thesis_TEMPLATE_factory.md`, hospital `assets/thesis_TEMPLATE.md`): evidence, kill-criteria status, next-quarter expectation written **before** results, one change-log line. Show the owner the diff; owner approves | low |

## Two report modes (entry point `js_report.py`)
| Mode | When | Command |
|---|---|---|
| 1 annual = the deep-dive above (S0-S9) | initial coverage, or once a year from `fiscal.annual_open` (day 1 of the 5th month after FY end: December 1 May, TMW 1 Aug; cycle = FY covered + 1) after the One Report + FY statements/notes are in the lake | `js_report.py --mode annual --ticker <T> status\|data\|check\|render\|publish` - `status` shows the gate; NOT DUE = exit 3, `--force` only when the owner asks |
| 2 quarterly | every quarter after FS + MD&A are out | `js_report.py --mode quarterly --ticker <T> --quarter 2569Q3 status\|data\|check\|render\|publish` |

## Run class: lite | medium | full (`run_profile.py`, owner 30 Nov 2569)
Decide the class BEFORE any AI step: `js_report.py --mode <m> --ticker <T> [--quarter <Q>] plan [--profile auto|lite|medium|full]`
(quarterly `data` prints it too) -> `work\<T>\report\<T>_profile_<Q>.json`. Follow its step plan:

| Step | lite | medium | full |
|---|---|---|---|
| S3 NotebookLM | skip (reuse `nlm_brief.md`) | only the trigger topics, max 3 questions | owner set + question bank |
| S6 writers | 1 writer: quarter pack + thesis.md + external.items | 1 writer, all inputs once, sections A -> B -> C -> P | same as medium |
| S7 | check until CLEAN, render once | same | same |
| S8 gates | none | critic + omission, one fix round | critic + omission (+ premortem) |

Recommendation (script): annual = full; kill criterion Breached = full; Watch, draft/missing criteria, or
|GPM change| >= `profiles.gpm_pt` in `js_config.json` (QoQ or YoY) = medium; otherwise lite. `manual` criteria never
escalate. `auto` takes the recommendation; a lower class is the owner's call (WARNING, saved in the profile file).
Script checks (preflight, tie-out, `check`, `check_workbook`, valuation guard) run in every class.
Number check (factory): a failed number shows `(nearest in pack: <value>, <diff>)` - fix it from that line, do not re-read
files. `js_config.json` `number_tolerance` is OFF (owner decides; measured false passes in its note, memory.md L37).
Factory Mode 1 `render` refuses while `check` has issues (render once, CLEAN only); `--allow-issues` = owner's call (issues go
to section 9). `deepdive.py` without `--stock-dir` uses `work_root\<T>`; a `--stock-dir` elsewhere for a factory stock = STOP (L34).
`nlm_ask.py` holds `reports\<T>\nlm_ask.lock`: one run per ticker; an id already in `nlm_qa.md` is never appended again (L31).

Mode 2 flow (low tokens; `deepdive.py` is not used):
**Factory stocks** (financials from `extract_fs_lake.py`): `quarterly.py data|check|render` dispatches to `quarterly_factory.py`
(segments, GP bridge, inventory / cash cycle, CIPA leading section; narrative keys `segment_notes`, `leading_notes`).
The hospital steps below (snapshot pack, SSO, mix) do not apply to them. Factory specifics (owner 27 Nov 2569):
- `data` first runs the bot `mydata_bot\scripts\cipa.py --fetch --apply` (newest "GRAPH" dw-YYYYMM + month table from
  www.cipa.jp/e/stats/dc.html when the lake lacks that month). New month -> INTEGRITY `CIPA_UPDATED`: run
  `leading_cipa.py <T>` and `data` again before writing. Fetch error -> `CIPA_FETCH` warn (report still renders);
  newest chart older than today - 2 months -> `CIPA_STALE`.
- `render` builds the tearsheet once: §3 gets "สรุปผลประกอบการล่าสุด", §4 REVENUE BY SEGMENT + GP% BY SEGMENT (the
  §4b fiscal-year table stays), §5 INVENTORY vs ลูกหนี้การค้า / DIO, §7 page 1 of the newest `*_CIPA_dsc-chart.pdf`
  (Tier 3, embedded PNG); `<T>_tearsheet_<Q>-vN.html` is written beside the report and `publish` copies both.
- Factory report sections: 1 sources + data flags, 2 verdict + kill criteria (thesis_kpi), 3 P&L, 4 segments + GP bridge
  + 4b fiscal-year mix, 5 cash / inventory / working capital / CFO-capex, 6 Oppday (Tier 2), 7 CIPA (Tier 3) + watchlist,
  8 after-quarter cross-check, 9 Appendix — ไฟล์ที่เกี่ยวข้อง.
- **Appendix (both factory modes, owner 27 Nov 2569):** `report_files.py` builds the file table at render (never by hand):
  this report .md/.html, paired tearsheet, newest report of the other mode, FACTS, sources_used / preflight / leading of
  the quarter (Mode 1: newest quarter = the one preflight ran for), newest finance model .xlsx (work path flagged when not
  published), newest published narrative json, lake thesis.md, `<T>_kill_criteria.json`, CIPA chart. md = full paths,
  html = file:/// links; a missing file says "ยังไม่มี". Mode 2 = §9, Mode 1 (§0-§9) = §10.
Kill criteria "Now" (memory.md L22): `thesis_kpi.py <T> <Q>` reads the rules from `reports\<T>\<T>_kill_criteria.json`
(data, owner approves; `approved: false` = draft, flagged KPI_DRAFT) and computes every quarter a rule needs from
financials.json, src per quarter, missing = n/a. `data` puts it in the pack (`thesis_kpi`) and §2; `check` fails when a
`thesis_check` status is weaker than the script's (e.g. OK while Breached) or n/a while the script has a number.
Never count "N quarters in a row" by hand - copy the script's Now into thesis.md section 3.
1. S0 `lake_adapter.py <T>`, then `js_report.py ... status` - banner from `quarter_sources.py`: FS (statements + notes)
   and MD&A missing = STOP (ask the owner); Oppday slides / transcript missing = `[FLAG: Missing Oppday ...]` with the
   metrics that will be absent. MD&A rule = lake_adapter's: drop the English twin when a Thai file exists, then
   highest `_vN`, then latest date.
2. `... data` -> `work\<T>\report\<T>_quarterly_data_<Q>.json` + digest (`quarterly.py`, numbers from
   `snapshot.build_pack` data layer only; snapshot render untouched). Read the INTEGRITY lines: `stop` = ask the owner.
   Notes the snapshot reader cannot parse (unnumbered headings, prose commitments) come from `notes_q.py` on the lake file.
3. Write `work\<T>\report\<T>_quarterly_narrative_<Q>.json` per `references/quarterly_narrative_schema.md`
   (MD&A for reasons, transcript passages in the pack for Tier 2, thesis.md for K1..Kn, and every file in the pack's
   `external.items` - broker / guru / ThaiVI / CV after the quarter end, listed by `external_sources.py`, memory.md L12).
   Do not open other files. Each external claim: confirmed / differs / unverified (-> watchlist `ext`) / gap (-> where it goes).
4. `... check` until CLEAN -> `... render` (refuses on STOP, on the preflight subset STALE/MISSING/THESIS/LEDGER/CHARS,
   or a dirty narrative; never overwrites a version; no narrative = labelled automatic placeholders) -> `... publish`.
5. S9 thesis update stays the owner's call.
6. Leading indicator (factory, camera-parts stocks; owner 26 Nov 2569): `leading_cipa.py <T> [--scenario -20 -10 0]` ->
   `reports\<T>\<T>_leading_<Q>.md` (Tier 3): backtest CIPA vs the segment by fiscal quarter, nowcast of the open quarter,
   hypotheses for the next 1-2 quarters. Run after each quarter's results AND when a new CIPA month lands (`data` flags
   `CIPA_UPDATED`); the owner
   copies the chosen hypothesis into thesis.md section 4 before results and scores it after. Never a table figure.
Tests: `python -X utf8 -m pytest -q tests/` from `scripts\`. (Hospital report format kept in `SKILL_legacy.md`.)

## S6 writer (factory, owner 30 Nov 2569: quality over speed - one writer, sections in order, no parallel lanes)
One writer (you, in this session - no sub-agents) reads every input ONCE, then writes the lane files one at a time:
`_lane_A.json` -> `_lane_B.json` -> `_lane_C.json` -> `_lane_P.json` (each file written once - no full rewrite). Later
sections may use what earlier ones found (a raw-material squeeze in A explains a GP move in B; C judges A + B). Parallel
lanes are not used: each would re-read the same inputs and none would see the links between priorities. Independent
review comes from the S8 gates, which read the finished report with fresh eyes.
Inputs, and nothing else: S2 digest (save it to `reports\<T>\digest.txt`), `<T>-FACTS.md`, `reports\<T>\nlm_brief.md`
(`nlm_qa.md` only when there is no brief), guru `DIGEST.md`s, `thesis.md`, `references/factory_narrative_schema.md`, the
previous narrative (for style) and `reports\<T>\<T>_leading_<Q>.md`. Do not open lake source files.

Every number either appears in the digest/FACTS or carries `src`; computed figures say how. Unknown = say not disclosed.

| Lane | Keys -> `work\<T>\report\_lane_<X>.json` |
|---|---|
| A engine & cost (priorities 1-2) | `profit_engine` (`notes`, `leading` with src, `future`), `raw_materials` |
| B operations & market (priorities 3-5) | `sga`, `capacity` (`rows` with src, `notes`), `market` (`customers`, `competitors`, `substitutes`, `notes`), `financial_notes` |
| C judgement | `guru_view` (one row or more per guru, `who`), `expectation` (current multiples only), `pivot`, `pending`, `conflicts`, `explanations` (every digest flag) |
| P (last, after A-C) | `headline`, `summary`, `verdict`, `external` |

Every company period in text = label + month range on first use in an item (`FY2568 (เม.ย.68–มี.ค.69)`, L17); no fair value
before `valuation.approved` (L20/L24); no `peers_notes` when `peers` = [].

## Files
- New: `scripts/lake_adapter.py`, `intake_extras.py` (copy CV / guru files into the lake with standard names),
  `guru_digest.py`, `build_facts.py`, `merge_lanes.py`; Mode 2: `js_report.py`, `quarter_sources.py`, `quarterly.py`,
  `render_quarterly.py`, `notes_q.py`, `external_sources.py`, `tests/`, `references/quarterly_narrative_schema.md`;
  `references/question_bank_hospital.md`, `gates.md`; factory: `tearsheet.py` (charts + one-pager), `quarterly_factory.py`,
  `render_deepdive_factory.py`, `deepdive_factory.py`, `leading_cipa.py`, `segment_history.py` (table), `thesis_kpi.py`;
  `assets/thesis_TEMPLATE.md`; `js_config.json`.
- Changed: `scripts/snapshot.py` `check_stock_dir` also accepts `work_root`.
- Unchanged from the legacy skill: all other scripts, references, assets.

## Lessons from the first run (RJH v11-v12, 17 Nov 2569)
Cross-hospital lessons live in the project `memory.md` (read it before each run; L7 = every mistake becomes a check,
L8 = enforce by script, lessons only in memory.md). The notes below are skill-mechanics only.
- `work\` holds no old report versions: render with `--version <last in reports\<T>\ + 1>`, never the default.
- S1 is needed for the workbook (`build_finance_sheet.py build -f ... -a ... -o <work report> -v <N>`).
- NotebookLM answers are long: `nlm_ask.py` now asks for <= 15 lines. If `nlm_qa.md` is still > 60 KB, condense it into
  `nlm_brief.md` (figures marked ✓ only after grepping `_nlm_staged\`) before the writers start; writers read the brief.
- Writer prompt: `reports\<T>\_writer_brief.md` (copy from RJH and change ticker/period). Fixed-string fields
  (`headline`, `pivot.title`, `scorecard.*`) take no `src`: keep numbers there that are in the digest, or none.
- Script-made labels (LIFECYCLE rule, PEG, value scenarios in `<T>_assumptions.json`) use the last full year; when a
  newer quarter contradicts them, explain it in the narrative and §15. Updating `<T>_assumptions.json` is the owner's call.
- S9: before writing "ต้องถาม" / "?" in thesis.md, grep `nlm_brief.md` / `nlm_qa.md` first (RJH v11 left K3, K6
  open although L0-4/L0-5/L0-6 had answered them). Ask NotebookLM only for what is truly missing.
- Owner-approved `<T>_assumptions.json` lives in `reports\<T>\` and S0 copies it over the Thstock one (never edit the
  work copy only). `valuation.downside.np` = "thesis fails" profit (overrides the -10% shock); `deepdive_val` warns
  when downside EPS > FY1 EPS. Peers that have not filed the latest quarter fall back one quarter for P/E.
- Price: S0 copies mydata_bot `data\staging\<T>\md\factsheets\` into `work\<T>\set\factsheet\`; `snapshot.market_info`
  uses the factsheet price when it is newer than `market.as_of` in the assumptions (shares, DPS stay the owner's).
- S0 never replaces a work file newer than its Thstock seed (RJH 18 Nov: an older seed overwrote the v12 narrative;
  restored from `reports\<T>\<T>_deepdive_narrative_<stamp>.json`).
- Extractor fixed for xlsx-derived lake statements ("ส่วนที่เป็นของบริษัทใหญ่", "เงินสดจ่ายซื้อที่ดิน อาคารและอุปกรณ์").
