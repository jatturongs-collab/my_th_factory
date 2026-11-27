# Factory deep-dive narrative JSON (`work\<T>\report\<T>_deepdive_narrative.json`)

For factory stocks (financials from `extract_fs_lake.py`). `deepdive.py check` -> `render_deepdive_factory.check`;
`deepdive.py render` -> `render_deepdive_factory.write` (`<T>_DeepDive_Report_<BE year of the last full FY>-vN`).
Sections follow the owner's priorities 1–5 (`factory_playbook.md`, 27 Nov 2569). Hospital schema: `deepdive_narrative_schema.md`.

Items: **plain string** (every number must be in the digest / data pack or `reports\<T>\<T>-FACTS.md`; a computed figure
is written `[คำนวณ: a ÷ b]`), **sourced** `{"text", "src"}`, **external** `{"text", "src", "external": true}` (Tier 3,
shown in red). A Tier 2 source (AGM, Oppday, company visit) needs `"tier": 2` or the words "Tier 2" in the text.

| key | § | content |
|---|---|---|
| `headline` | 0 | one line on the multi-year story (**required**) |
| `summary` | 0 | 4–6 items (**required**) |
| `verdict` | 0 | 2–3 items: what the evidence says, not buy/sell (**required**) |
| `expectation` | 0 | 2–3 items: what today's P/E, P/BV, yield already assume — current multiples only |
| `pivot` | 0 | `{"title", "if_fails", "if_works", "watch"}` — the one make-or-break point (TMW: MEI channel / camera demand) |
| `profit_engine.notes` | 1 | **required** — the segment with the largest GP share: history, why its GPM moved |
| `profit_engine.leading` | 1 | items, **src required** (e.g. `reports/<T>/<T>_leading_<Q>.md`, external): what the leading indicator says |
| `profit_engine.future` | 1 | items: what has to hold for the engine to keep running; projects only from documents |
| `raw_materials` | 2 | **required** — raw material / revenue, inventory build, price pass-through (quote MD&A / AGM) |
| `sga` | 3 | **required** — SG&A trend and its drivers (staff, fees to the parent, directors) |
| `capacity.rows` | 4 | `{"plant", "product", "capacity", "utilization", "note", "src"}` — **src required**; write "ไม่เปิดเผย" when not disclosed |
| `capacity.notes` | 4 | **required** (`capacity` must exist) — what is and is not disclosed, capex / BOI plans |
| `market.customers` / `.competitors` / `.substitutes` / `.notes` | 5 | **required** (`market` must exist): customer concentration, parent channel, substitutes |
| `guru_view` | 6 | `[{"who", "text", "src" (md/analyst_notes/<file>), "verdict"}]` — **required when the digest lists guru notes**; one row or more per guru; verdict = confirmed / differs (+ `conflicts` row) / not_in_filings / opinion. Replaces K. Pop phase + checklist |
| `financial_notes` | 7 | items on cash, capex (cash paid, L19), dividends |
| `conflicts` | 9 | `{"verdict", "topic", "second", "second_src", "primary", "primary_src", "note"}`; verdict = conflict / definition / outdated / consistent / unverifiable |
| `pending` | 9 | `[{"question", "why", "where"}]` — never fill a gap with a guess |
| `explanations` | 9 | `{"<flag id>": {"text", "src"}}` — **one per digest flag** |
| `external` | 9 | optional `{"item", "value", "source", "status"}` |

## What `check` refuses (each rule has a test in `tests/test_deepdive_factory_report.py`)
1. A number in plain text that is not in the data pack or FACTS.md.
2. A company period label (FY2568, Q2/2569, 6M/2569) whose **first use in an item** has no month range in brackets right after it,
   when the fiscal year does not end in December (memory.md L17); any json key written in text (FY2025, 2026Q2).
3. A Tier 3 `src` without `"external": true`; a Tier 2 `src` without the Tier 2 label.
4. มูลค่าเหมาะสม / ราคาเป้าหมาย / fair value / target price before `valuation.approved` (memory.md L20, L24).
5. K. Pop phase names (Harvest, Cost peak, ระยะเก็บเกี่ยว …) outside `guru_view` and `conflicts`.
6. `peers_notes` when the owner chose no peers.
7. Missing required keys; capacity rows / leading items without src; guru rows outside `md/analyst_notes/` or with a bad
   verdict; `differs` without a conflicts row; a guru with notes but no row; pivot / pending / conflicts with empty fields;
   a flag without an explanation.
8. Control characters anywhere (memory.md L11).

## Example (TMW, shortened)
```json
{"headline": "แมกนีเซียมให้กำไรขั้นต้น 74.1% ของบริษัทใน FY2568 (เม.ย.68–มี.ค.69) แต่ 6M/2569 (เม.ย.–ก.ย.69) อ่อนลง",
 "profit_engine": {"notes": ["GPM แมกนีเซียม FY2566 (เม.ย.66–มี.ค.67) 28.9% จาก 20.2% ใน FY2565 (เม.ย.65–มี.ค.66)"],
                   "leading": [{"text": "CIPA Q2/2569 (ก.ค.–ก.ย.69) -22.2% YoY ทิศทางเดียวกับส่วนงาน", "src": "reports/TMW/TMW_leading_Q2-2569.md", "external": true}]},
 "capacity": {"rows": [{"plant": "นวนคร", "product": "แมกนีเซียม", "capacity": "ไม่เปิดเผย", "utilization": "80–85% (AGM 2568, Tier 2)",
                        "src": "transcripts/..._AGM_2568_minutes.txt:L201"}], "notes": ["…"]},
 "guru_view": [{"who": "ohm150", "text": "…", "src": "md/analyst_notes/guru_ohm150__….md", "verdict": "not_in_filings"}]}
```
