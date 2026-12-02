# 4-Tier Question Bank — Factory Guide

**Reference for js_th_factory S3 (NotebookLM)** — Maps the full framework to factory-specific use cases.

**Source**: `คลังคำถาม 4 ชั้น` (compound-os system). Full bank at `doc/คลังคำถาม 4 ชั้น - NotebookLM.docx`.

---

## Tier 0: Fundamentals (7 questions) — Always ask

| ID | Question | Factory focus | Notes |
|---|---|---|---|
| **3P-Q1** | Business model: segments, revenue mix, unit economics | Identify profit engine (which segment/product drives GP) | Essential |
| **3P-Q2** | Key metrics: 3-yr history of margin, growth, unit economics | Trend: margin expansion (structural) vs artifact | Essential |
| **3P-Q3** | Customer lock-in: pricing power, switching cost, contract length | Do customers stick (high retention) or churn? | Essential |
| **3P-Q4** | Growth decomposition: volume vs price vs mix vs new segment | Isolate organic growth from margin expansion | Essential |
| **3P-Q5** | Management alignment: insider ownership, capital allocation (buyback/div/capex) | Do insiders have wealth in the game? | Essential |
| **3P-Q6** | Catalyst in next 6–18 months: guidance, ramp, contract, regulatory date | Why now? What could trigger a turn? | Essential |
| **3P-Q7** | Reverse-bridge: What growth/margin does the current price imply? | Sanity-check: is the market's bet reasonable? | Essential |

---

## Tier 1: Blind-spot sweep (3 questions) — Always ask

| ID | Question | Factory focus | Notes |
|---|---|---|---|
| **BS-1** | What contradicts the main narrative? | Hidden cost pressure, margin peak, demand warning | Always ask |
| **BS-2** | What is the most surprising buried figure? | Inventory surge, receivable spike, one-time item, subsidy cliff | Always ask |
| **BS-3** | Where do the sources disagree? (1 Report vs MD&A vs financials) | Guidance vs actual, segment mix discrepancies | Always ask |

---

## Tier 2: Forensic Q-Bank (18 questions) — Pick by symptom

### Factory-mandated picks

| Code | Question (shortened) | When to ask | Why | Notes |
|---|---|---|---|---|
| **F13** | **Inventory-health 3-test** | Inventory↑ faster than revenue, or inventory days rising | Distinguish healthy build (RM+WIP) from dead stock (FG), supplier-financed (payables↑) vs speculative | Mandatory for every factory every run |
| **F18** | **Subsidy/BOI-stripped margin** | Every time (BOI phase-down schedule critical) | Margin reported includes BOI credits & tax benefits; true underlying margin may be lower | Mandatory for Thai/Asian factories; phase-down dates are hard gates |

### Conditional picks (by signal)

| Code | When | Question | Factory example |
|---|---|---|---|
| **F16** | Management targets are part of thesis | Promise ledger: targets vs actual, root causes (4Q history) | TMW: capex/margin targets; UTP: utilization ramp |
| **F14** | Backlog/RPO is downside protection | Reconcile marketed backlog vs audited RPO vs performance guarantee | HTECH: order book ≠ contracted revenue if terminable |
| **F1** | High-margin segment is growth engine | % of revenue from external vs affiliate/internal customers | TMW magnesium: internal frame supply vs external Nikon/Canon |
| **F5** | Backlog/contract length supports runway | Firm RPO vs MoU/framework; take-or-pay % | DC power, project-based: how long is the pipeline locked in? |
| **F10** | Capacity-gated revenue thesis | Is revenue demand-gated or capacity-gated? Capex timeline | HTECH: fully utilized?; UTP: PM1/PM2 utilization rate |
| **F11** | Earnings-quality concern: "looks good but cash?" | Receivable days, inventory days, payable days, CCC, OCF/NI ratio | Manufacturing usually has CCC 90–150 days; watch for deterioration |
| **F12** | Growth funded by dilution (equity raise) | Share-count trajectory, ATM/convertible/warrant stack | Thai factories unlikely, but check; look for related-party funding |
| **F2** | Net income quality unclear (one-time items) | Non-operating, unrealized, one-time items; GAAP vs adjusted | BOI credits, subsidy reversals, fair-value gains on investments |
| **F3** | Large capex / FCF unclear | Capex guidance vs FCF change; what funds the gap | Capacity expansion: debt/equity/cash drawdown? |
| **F4** | Total growth < star segment (portfolio drag) | Revenue + YoY per segment; which segment(s) drag? | TMW plastic dragging magnesium growth? |
| **F6** | Risk factors may have changed | New/removed/materially changed risks vs prior year | Supply chain concentration, regulatory change |
| **F7** | Platform / royalty / take-rate business | Growth from monetization rate vs volume | Less relevant for factories; skip unless JV/licensing model |
| **F8** | Cash/buyback thesis, restricted cash | Where is cash held (onshore/restricted)? | Thai factories with foreign operations: repatriation constraints? |
| **F9** | Revenue concentrated / related-party customer | Top-5 customers %; any customer that is also investor/JV? | UTP: SPP (Sahaviriya Steel) is major customer; check capital structure |

### Unlikely for factories (skip unless noted)

| Code | Why skip | Exception |
|---|---|---|
| **F7** | Royalty/take-rate not in factories | Only if licensing IP or JV royalty |
| **F8** | Buyback not typical | Thai factories have low payout; focus on capex instead |
| **F12** | Dilution rare in Thai factory space | Check if any recent equity raise or warrant scheme |

---

## Tier 3: Framework Lenses — Pick 3–5 by thesis type

### Framework lenses recommended for factories

| Lens | When | Use case | Key questions |
|---|---|---|---|
| **FL-COMMODITY** | Input-price-linked thesis OR cost-leader play | "Raw material surge/collapse, can the company pass through?" | Decompose revenue decline into price/volume; is margin structural or artifact of falling input costs? |
| **FL-CHOKE** | Capacity-gated / bottleneck / oligopoly | "Semiconductor/specialty chem scarcity, long lead-time?" | (1) Binding constraint? Lead-time > 18mo, competitors < 4; (2) Pricing power on P&L (margin ↑ 2+ years); (3) Demand firm/durable (RPO ≠ cancellable reservation) |
| **FL-CASTLE** | Moat / defensibility / compounder thesis | "Does this factory have durable cost/distribution/brand advantage?" | Count layers (Brand, Distribution, Network, Scale, Data, Switching-cost, Talent, Vertical integration); check if moat → financial fingerprint (margin expand, FCF conversion, operating leverage) |
| **FL-FRICTION** | Scalable / low-friction scaler thesis | "Can this factory scale fast without capex?" | Friction scorecard: software vs hardware, capex-heavy, regulation, # of decision-makers per sale |
| **FL-CREDIT** | Finance/leasing is core business model | "Captive finance or truck-HP lending as growth driver?" | Stage 1/2/3 series, funding structure, covenant tie to asset quality, founder-related funding |
| **FL-PROCURE** | Government procurement / RFP / utility | "Major customer buys via RFP or government tender" | Did company win or lose recent RFP? Base loss rate of that round (winners ÷ bids)? |

### Less common for factories (use if thesis-specific)

| Lens | When | Note |
|---|---|---|
| **FL-SWAI** | AI/data/software embedded in factory (edge case) | Most factories are production-first, not AI-first |
| **FL-WAVE** | Next-wave disruption of existing product | Rare; unless new technology (additive manufacturing, etc.) |
| **FL-CGROWTH** | Consumer brand / retail growth (not factory) | Skip for B2B manufacturing |
| **FL-PLATFORM** | Marketplace / multi-sided (not factory) | Skip for direct manufacturing |
| **FL-THREAT** | AI-agent / platform disruption | May apply to trading platforms or procurement, not production |
| **FL-CONSUMER** | Buyer power / retail pricing power | Only if factory has own retail arm or strong brand |
| **FL-EMVAL** | EM valuation cross-market | Use if comparing Thai factory to global peers with FX/governance complexity |

---

## Factory-specific thesis types → Recommended lens combo

| Factory type | Thesis | Tier 2 picks | Tier 3 picks |
|---|---|---|---|
| **Cost-leader** (UTP kraft, Thai battery) | Input-price-linked, margin resilience | F13, F18, F11, F2 | FL-COMMODITY, FL-FRICTION |
| **Bottleneck producer** (HTECH semi components, rare specialty) | Scarcity, pricing power, oligopoly | F13, F18, F14, F10 | FL-CHOKE, FL-COMMODITY |
| **Diversified (multi-segment)** (TMW magnesium + plastic + mold) | Mix drive, profit engine clarity | F13, F18, F1, F4 | FL-CASTLE, FL-COMMODITY |
| **High capex / growth ramp** (Any factory expanding) | Growth funded, capacity timeline | F13, F18, F3, F10 | FL-FRICTION, FL-CASTLE |
| **Related-party concentrated** (Some Thai conglomerates) | Affiliate exposure, pricing fairness | F9, F13, F18 | FL-CASTLE (vertical integration check) |
| **Cyclical / commodity-exposed** (Chemicals, metals, paper) | Cycle timing, margin floor | F13, F18, F11, F2 | FL-COMMODITY, FL-CHOKE |

---

## Example: How to invoke for a specific stock

### TMW (magnesium frames + plastic + mold)
1. **Tier 0+1** (10 questions) in parallel
2. **Tier 2 picks**: F13 (magnesium inventory surge?), F18 (no BOI but check subsidy reversals), F1 (magnesium % of revenue?), F4 (plastic dragging growth?)
3. **Tier 3 picks**: FL-COMMODITY (input cost pressure on magnesium?), FL-CASTLE (cost/brand/distribution moats?)
4. **Stop**: Skip F14 (no major backlog), F7 (no royalty), F8 (not a buyback thesis)

### UTP (kraft paper, single product)
1. **Tier 0+1** (10 questions) in parallel
2. **Tier 2 picks**: F13 (OCC/kraft inventory surging?), F18 (always, no BOI), F11 (CCC 150+ days typical; watch OCF/NI), F14 (RPO = customer order cover)
3. **Tier 3 picks**: FL-COMMODITY (OCC/coal input sensitivity, margin pass-through?), FL-FRICTION (asset-light or capex-heavy?), FL-CHOKE (PM1/PM2 utilization scarcity?)
4. **Stop**: Skip F1 (single segment), F7 (no IP), F12 (dilution rare)

### HTECH (semi components, high utilization, oligopoly)
1. **Tier 0+1** (10 questions) in parallel
2. **Tier 2 picks**: F13 (inventory health?), F18 (Taiwan tax = check structure), F14 (order book credibility), F10 (capacity: fully booked or not?), F5 (backlog duration/firm?)
3. **Tier 3 picks**: FL-CHOKE (oligopoly test: 4 competitors? lead-time 18mo+? pricing power on P&L?), FL-CASTLE (cost + distribution + data moats?)
4. **Stop**: Skip F1 (no customer mix disclosed typically), F11 (asset-light semiconductor assembly)

---

## Checklist before running S3

- [ ] Tier 0+1: 10 questions queued in parallel
- [ ] Tier 2 picks: 3–5 questions selected by symptom (always include F13 + F18)
- [ ] Tier 3 lens: 3–5 lenses chosen by thesis type (use combo table above)
- [ ] Every question asks for page/file/quote
- [ ] Save answers to `reports\<T>\nlm_qa.md` with question code (3P-Q1 / F13 / FL-COMMODITY)
- [ ] Summarize: 5 contradictions + unanswered gaps → `nlm_brief.md`

