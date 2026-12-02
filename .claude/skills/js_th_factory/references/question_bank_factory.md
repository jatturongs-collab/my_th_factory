# Question bank — Thai factory (S3, NotebookLM notebook `<T>`)

## Overview

Same mechanics as `question_bank_hospital.md` § How to ask (notebook `<T>`, ≤ 3 in flight, figure + document + page,
append to `reports\<T>\nlm_qa.md` at once, answers are Tier 3 until grepped in the lake, condense to `nlm_brief.md`).
Ask the owner's own set first (`reports\<T>\<T>_nlm_questions.md` -> `nlm_questions.py` -> `nlm_ask.py`). Then this bank,
**only for what the S2 digest does not already answer with a source**. Order = owner priorities 1–5 (`factory_playbook.md`).
Always say which fiscal year you mean with its months: "ปีบัญชี เม.ย.2568–มี.ค.2569" (NotebookLM and the One Report name a
year by its END; the lake names it by its START, memory.md L17).

## 4-Tier Framework (Recommended for factory)

This bank integrates with the **4-tier question framework** (see `references/question-bank-4-tier-factory-guide.md`):
- **Tier 0** (7 questions): Industry/business fundamentals — always ask
- **Tier 1** (3 questions): Blind-spot contradictions — always ask
- **Tier 2** (18 forensic questions F1–F18): Pick by symptom in the digest
- **Tier 3** (Framework lenses): Pick 3–5 by thesis type (COMMODITY, CHOKE, CREDIT, PROCURE, etc.)

**Factory-specific mandatory picks from Tier 2:**
- **F13 — Inventory-health 3-test**: Always when inventory days rising or inventory > revenue growth
- **F18 — Subsidy/BOI-stripped margin**: Always (BOI/tax credits phase down, impact on margin base)
- **F16 — Promise ledger** (optional): When management targets are part of the thesis
- **FL-COMMODITY lens**: When cost-leadership or input-price-linked thesis
- **FL-CHOKE lens**: When bottleneck / capacity-gated revenue

See section below for how to invoke these.

## L0 — every run (latest full year + latest quarter)
1. **Priority 1** — revenue, gross profit and GPM by segment, and which product line inside the top segment drives it
   (camera body frames vs automotive parts for TMW); volume vs price if stated.
2. **Priority 1** — end markets and customers of the top segment; what management says about next year's orders.
3. **Priority 2** — main raw materials, where they are bought, how price changes pass to customers (quotation, formula, lag).
4. **Priority 3** — what drove selling and administrative expenses (staff, fees to the parent, directors, FX in admin).
5. **Priority 4** — capacity (units / tonnes / machines) and utilization per plant or segment; new lines, BOI, capex plan and timing.
6. **Priority 5** — customers ≥ 10% of revenue, related-party sales / marketing channel, named competitors and substitutes.
7. Guidance vs actual: every target management gave (AGM, MD&A, One Report) and what happened.

## L1 — blind spots (always these 3)
1. What in the documents contradicts management's main story?
2. What is the most surprising or overlooked figure in the latest filings?
3. Where do two sources disagree (One Report vs MD&A vs statements vs AGM)?

## L2 — forensics (pick by symptom in the digest)
- **Inventory build**: raw-material / WIP / FG jump, NRV allowance, slow-moving stock.
- **Parent dependence**: technical / marketing fees, transfer prices, contract renewal terms, IFA reports.
- **FX**: realised vs unrealised, where it sits (other income vs admin), hedging (memory.md L21).
- **Capex cycle**: fully depreciated machinery still in use, replacement plans, D&A step-up.
- **Tax / BOI**: incentive expiry dates and the effective tax rate after it.
- **Profit vs cash**: CFO vs net profit; receivable days vs customer terms.

## L3 — guru lens (`phase_lens`)
- For each claim in `references\guru\<name>\DIGEST.md`: "does any company document say …? give the page" — answer goes to
  `guru_view.verdict` (confirmed / differs / not_in_filings / opinion). Never ask NotebookLM for a target price.

## How to use the 4-Tier Framework (S3 workflow)

### Step 1: Ask Tier 0 + Tier 1 (always, in parallel)
Run all 10 questions (7 Tier 0 + 3 Tier 1) together. These are baseline for every stock and every run.

### Step 2: Pick Tier 2 forensics (by symptom)
After reading S2 digest, check which of the 18 forensic questions (F1–F18) match the stock's profile:
- **F13 (Inventory-health)**: Whenever inventory days rising OR segment inventory > revenue growth
- **F18 (Subsidy/BOI)**: Every factory (BOI phase-down schedule, tax-credit sunset, impact on margin base)
- **F16 (Promise ledger)**: When thesis depends on management targets or repeated guidance
- **F14 (Backlog/RPO)**: When backlog/order-book is a key bull thesis (e.g., HTECH)
- Others (F1–F12): By specific symptoms — see forensics section below for "when to ask" for each

### Step 3: Pick Tier 3 lenses (by thesis type)
After preliminary findings, select 3–5 framework lenses from the full 4-tier document. For factories:
- **FL-COMMODITY** (cost-leader / input-price-linked): Always if thesis depends on cost or commodity cycles
- **FL-CHOKE** (bottleneck / scarcity): Always if capacity-gated or oligopolistic pricing
- **FL-CREDIT** (if lender/financing is core): For captive-finance or leasing models
- Others: Use sparingly; map to thesis type in `question-bank-4-tier-factory-guide.md`

---

## Tier 2 (AGM, Oppday, company visit)
- Ask the AGM minutes for what the filings never give (customer shares, utilization, plans) and label every answer Tier 2.
