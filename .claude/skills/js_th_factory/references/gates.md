# Gates (S8) - quick checks after `check` is CLEAN

Run all chosen gates in ONE message (parallel). Each gate gets deliberately different inputs. Gates never decide buy/sell.

| Gate | Agent (installed plugin) | Reads | When |
|---|---|---|---|
| Logic | `stock-deepdive-loop:critic` | the rendered report .md only | every run |
| Omission | `stock-deepdive-loop:omission` | report .md + `reports\<T>\<T>-FACTS.md` + Grep of line-item names in `work\<T>\md\raw\` | every run |
| Numbers | `deepdive.py check` (already run) | narrative vs data pack | every run (not an agent) |
| Red team | `stock-deepdive-loop:redteam` (web) | report + thesis.md | only when the owner asks (costs most) |
| Premortem | `stock-deepdive-loop:premortem` | report + thesis.md | when thesis.md is new or a kill criterion tripped |

Prompt for each agent: ticker, the file paths above, output to `reports\<T>\gate-<name>.md`, Thai, max 40 lines.

After the gates:
- Merge objections into one list. Fix the narrative JSON **once** (one round), re-run `check` and `render` (new version).
- Whatever still fails after that round is listed in §15 of the report, not hidden.
- Premortem output feeds the kill-criteria table in `thesis.md` (owner approves).

## Factory stocks (owner 27 Nov 2569) — add to each gate prompt
Inputs are the same (report .md, FACTS.md, Grep of `work\<T>\md\raw\`). Ask the gates also to check:
- **Logic (critic):** is priority one the segment with the largest *gross-profit share* (not the highest margin)? Does the
  report lean on the leading indicator (Tier 3) as if it were a filed figure? Does it read the guru view as fact?
- **Omission:** for each priority 1–5, is there a document line the report skipped (raw-material risk paragraphs in the
  One Report, MD&A cost-mix sentences, capacity / BOI / capex commitments, customers ≥ 10%, related-party fees and the
  parent's marketing channel, inventory build and NRV, FX in admin expenses)? Did it say "ไม่เปิดเผย" where a document
  actually gives the figure (grep with the PDF's broken vowels, memory.md L21)?
- **Both:** any fair value / target price before `valuation.approved`, any K. Pop phase name outside the guru table, or a
  period without its month range = a finding (these also fail `deepdive.py check`).
- Premortem for a factory writes deaths per priority (engine product demand, raw-material squeeze, fixed cost / SG&A creep,
  capacity idle, customer or parent loss) and turns each into a kill criterion for `<T>_kill_criteria.json` (owner approves).
- S9 thesis: factory template `assets/thesis_TEMPLATE_factory.md`.
