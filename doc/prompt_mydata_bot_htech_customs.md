# Prompt for the mydata_bot session — HTECH card 1 (Thai HDD + HS 8207 exports)

Paste the text below into a Claude session opened in `D:\.AI\mydata_bot` (covers `D:\.AI\my_project\dashboard`).

---

HTECH leading-indicator dashboard (`D:\.AI\my_project\dashboard`, `htech_leading`) Tab 1 card
"1. Thai HDD & HS 8207 Exports" shows `NO DATA / FAILED`, but the fetch did NOT fail. Fix it and make the series
lake-first. Read `AGENTS.md` first. Do not delete or overwrite any source file; no paid services.

## What I found (read-only, 1 Dec 2569)

`data/htech_leading.db`, table `customs_hs_monthly` (last fetch 29 Nov 2569, provenance_log all OK for customs):

| source | HS codes | partners | months |
|---|---|---|---|
| MOC tradereport (8-digit) | 84717020, 82075000, 82077000, 82078000, 82079000 | **0 = World** + 458/608/702/704/842 | 2024-11 .. 2026-10 |
| UN Comtrade preview (6-digit) | 847170, 820750, 820770, 820780, 820790 ... | 5 partners only, **no World (0)** | 2025-01 .. 2026-05 |

Bug in `htech_leading/build_dashboard.py::_compute_scorecard` card 1:
- `has_world` becomes True because the MOC 8-digit rows have partner 0, so every non-World row is skipped;
- it then only matches `hs_code == "847170"` and `("820770","820780","820750","820790")` (6-digit), which have no
  World rows -> `hdd_by_p` is empty -> card shows NO DATA. Mixing 6-digit Comtrade and 8-digit MOC is the root cause.

## Tasks

1. Card 1 logic: use MOC 8-digit World (partner 0) as the primary series (84717020 for HDD; 8207xx000 for tools);
   Comtrade 6-digit only as a fallback, never summed with MOC, and never mixing World with partner sums.
   Label the source (MOC vs Comtrade) and the HS level on the card.
2. Add a test with a small fixture reproducing today's DB mix (World 8-digit + partner-only 6-digit) -> card must
   show 2026-10 value and YoY vs 2025-10.
3. Lake-first: `scripts/fetch_thai_customs.py` (bot) should write these HTECH HS series monthly into
   `D:\data_lake\TH\HTECH\references\leading\` (only HTECH uses HDD data, so NOT `etc\sectors\`).
   Add TYPE `LEADING` to `make_name()` (e.g. `2026-10-31_LEADING_customs-hs84717020.csv`, period end = last month).
   Also add this rule to the bot's `AGENTS.md` Rules (owner 1 Dec 2569):
   "Outside data series: used by >= 2 stocks -> `etc\sectors\<Sector>\`; used by 1 stock ->
   `<TICKER>\references\leading\`; unsure -> ask the owner. When a second stock needs it, move it to the sector
   folder (no duplicate copies)." and the folder `references\leading\` (Tier 3, TYPE LEADING) to its ticker-folder list.
   CSV columns: month, hs_code, hs_level, flow, partner_code, value_usd, value_thb, quantity, qty_unit,
   source, source_url, fetched_at. Honest User-Agent, polite delays; Comtrade 429/timeouts = retry with backoff,
   log the failed months (today 202502 timed out, 202608 hit 429).
4. Dashboard reads that lake CSV (or keeps its DB in sync from it) so the factory skill can read the same file later.
5. Report: rows per HS/partner/month, latest month, the card's new value + YoY, tests run and their output.

Tier: these are Tier 3 (outside data). Do not add BULLISH/BEARISH thresholds of your own; keep the existing ones
but note they are not owner-approved.
