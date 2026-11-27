# Question bank — Thai factory (S3, NotebookLM notebook `<T>`)

Same mechanics as `question_bank_hospital.md` § How to ask (notebook `<T>`, ≤ 3 in flight, figure + document + page,
append to `reports\<T>\nlm_qa.md` at once, answers are Tier 3 until grepped in the lake, condense to `nlm_brief.md`).
Ask the owner's own set first (`reports\<T>\<T>_nlm_questions.md` -> `nlm_questions.py` -> `nlm_ask.py`). Then this bank,
**only for what the S2 digest does not already answer with a source**. Order = owner priorities 1–5 (`factory_playbook.md`).
Always say which fiscal year you mean with its months: "ปีบัญชี เม.ย.2568–มี.ค.2569" (NotebookLM and the One Report name a
year by its END; the lake names it by its START, memory.md L17).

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

## Tier 2 (AGM, Oppday, company visit)
- Ask the AGM minutes for what the filings never give (customer shares, utilization, plans) and label every answer Tier 2.
