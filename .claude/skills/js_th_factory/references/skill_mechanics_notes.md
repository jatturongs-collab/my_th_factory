# Skill mechanics notes (moved from SKILL.md, Phase 2, 2 Dec 2569)

Read only when the step below needs it. Content unchanged.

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
