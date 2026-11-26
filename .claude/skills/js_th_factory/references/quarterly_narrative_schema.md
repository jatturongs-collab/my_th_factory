# Quarterly narrative schema (Mode 2)

File: `work\<T>\report\<T>_quarterly_narrative_<Q>.json` (e.g. `RJH_quarterly_narrative_Q3-2569.json`).
Inputs for the writer: the data pack digest (`quarterly.py data`), `<T>_quarterly_data_<Q>.json`, the MD&A of the
quarter, `thesis.md`, the transcript passages in the pack (`ops.transcript.passages`), and every file listed in
the pack's `external.items` (card.md first, the .txt only when the card lacks the number). Do not open other files.

`quarterly.py check` must say `RESULT: CLEAN` before `render` uses the file; without the file `render` writes
labelled automatic placeholders (no judgement).

## Item format
An item is a string, or `{"text": "...", "src": "<file>:L<n> | <file> p.<n>", "external": true}`.
- A number in a string must exist in the data pack (any rounding to 0/1/2 decimals; % for ratios), or the item
  needs `src`, or the arithmetic goes in brackets: `[คำนวณ: 630.01 / 1,011.10]`.
- Periods (Q3/2569, 9M2026), years, Thai dates and integers up to 12 are ignored.

## Keys
| Key | § | Content |
|---|---|---|
| `ticker`, `quarter` | | must match the pack (`quarter` = `Q3-2569`) |
| `verdict` | 2 | item or list: what the quarter says about the thesis, in 3-5 sentences. Not a buy/sell call |
| `thesis_check` | 2 | one row per kill criterion in thesis.md: `{"id": "K1", "status": "OK/Watch/Breached/n/a", "actual": "...", "src": "..."}`; none may be missing; `n/a` needs a reason in `actual` |
| `expectation_check` | 2 | optional `{"quarter": "Q3/2569 ...", "held": "yes/no/partial", "text": "..."}` (quarter = first cell of the §4 row in thesis.md) |
| `pl_notes` | 3 | list of items: why revenue, GPM, SG&A, Core PBT, tax moved (MD&A first, Tier 1) |
| `mix_notes` | 4 | list of items: why the mix and margins moved; say when the mix is Tier 2 (Oppday) |
| `balance_flags` | 5 | list of items: CFO vs profit, receivables, accrued SSO, D&A, commitments |
| `oppday` | 6 | `{"metrics": [...], "guidance": [...], "qa": [...]}`; every item needs `src` in THIS quarter's slides or transcript (`<file>:L<n>` with the `[hh:mm:ss]`); the report labels each "ผู้บริหารกล่าว — Tier 2" (§6.7). Leave empty when Oppday is flagged missing. `topics`: {"6.1" .. "6.6": [items]} = 1-3 readings per Oppday topic table (6.1 centre bands, 6.2 by hospital, 6.3 revenue by operation, 6.4 OPD/IPD volume and rates, 6.5 revenue per bill, 6.6 expenses by nature), margin ladder and volume vs price; every item needs `src` (deck page, transcript line or the topics json); not labelled as a management quote |
| `watchlist` | 7 | `{"trigger": "...", "threshold": "<measurable>", "why": "...", "src": "..."}`; at least one |
| `external` | 8 | one entry per item of the pack's `external.items` (broker / guru / ThaiVI post / company visit dated after the quarter end, found by `external_sources.py`), see below |

## `external` (§8, memory.md L12)
```json
{"ref": "broker:2026-11-16_BROKER_KS_...", "claims": [
  {"text": "กำไรปกติ 234 +187% YoY", "status": "confirmed", "ours": "234.37 (+186.8%)", "src": "data pack headline core_np"},
  {"text": "รายได้ สปส. +112%", "status": "differs", "ours": "+108.5% (Oppday slides, Tier 2)", "src": "oppday_2026_Q3_lake.pdf p5"},
  {"text": "ผลประโยชน์ภาษี 4.5", "status": "unverified"},
  {"text": "ปันผล 0.20 บาท", "status": "gap", "action": "§2 verdict", "ours": "0.20 บาท/หุ้น 58.70", "src": "filings/..._notes.txt:L883"}]}
{"ref": "thaivi:2130", "status": "same_as", "same_as": "guru:pop/2026-11-19_GURU_pop-VIH_Q3-2569_post", "note": "โพสต์เดียวกัน"}
{"ref": "thaivi:2129", "status": "no_claim", "note": "โพสต์ว่าง"}
{"ref": "broker:2026-11-18_BROKER_LHS_VIH_18112026", "status": "unread", "note": "pdf ไม่มี .txt"}
```
- entry status: `compared` (default when `claims` given) · `no_claim` / `same_as` (need `note`) · `unread` (only for
  items the pack marks `readable: false`).
- claim status: `confirmed` / `differs` need `ours` + `src` · `unverified` and every `unread` entry need a watchlist
  row whose `"ext"` lists the ref · `gap` (the report or thesis lacks it) needs `action` (§2 / §7 / propose a thesis.md change - owner approves).
- Claim `text` is the outsider's words, so its numbers are not traced; `ours` is. Target prices, ratings and upside are never used;
  an outsider's forecast is an expectation (watchlist), not a fact.

## What `check` enforces
ticker/quarter match · verdict not empty · numbers traced (above) · every K judged with actual + src ·
Oppday items cite this quarter's Oppday files only · watchlist rows measurable · no control characters (L11).
Every external item compared (§8 rules above); `check` / `render` stop when the lake gained an external file after `data` ran.
`render` also refuses when the data pack status is STOP or the preflight subset (STALE, MISSING, THESIS,
LEDGER, CHARS) fails, and never overwrites a version.
