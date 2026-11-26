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
