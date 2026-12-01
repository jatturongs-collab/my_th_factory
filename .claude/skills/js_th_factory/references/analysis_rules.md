# Interpretation rules

The script already applies these rules and prints its verdicts in the digest. Your narrative must agree with them.
They are kept from the Antigravity skill, which had sound rules and unreliable numbers.

## 1. YoY tiers

| tier | absolute YoY | what the narrative must do |
|---|---|---|
| T1 | ≤ 3% | explain stability or offsetting factors (e.g. foreign patients up, Thai patients down) |
| T2 | 3–10% | name the distinct root cause (volume vs intensity/price, operating leverage) |
| T3 | > 10% | cite documentary evidence (capex, new building D&A, a big dividend, a provision, a one-off) |

A T3 change without documentary support stays a `🚩 Red Flag (Unexplained)`. You must not invent a reason.

The script flags the following when YoY is over 10% and the change is at least 1 THB mn:
- revenue, GP, SG&A, admin, selling, EBIT, NP, core NP, D&A, receivables, cash + deposits, other income
- each revenue-mix line
- ECL, judged by its absolute change

## 2. Incremental GPM = ΔGP / ΔRevenue

| value (revenue rising) | reading |
|---|---|
| > 40% | strong operating leverage: fixed costs absorbed |
| 20–40% | normal for a hospital |
| 15–20% | on the low side: variable costs are high |
| < 15% | **do not claim high operating leverage.** Say the incremental revenue carried variable costs or the fixed costs of a new service or branch still ramping up. |
| negative | negative operating leverage: find the root cause (next list) |

When incremental GPM is negative, check four causes against the documents:

1. **D&A drag:** the digest prints ΔD&A / ΔCOGS.
2. **Falling occupancy:** fixed costs are under-absorbed. Use only a document's occupancy figure.
3. **Loss of high-margin patients:** e.g. fewer fly-in or foreign patients.
4. **Mix and intensity:** OPD growing faster than IPD, elective surgery deferred, insurers' simple-disease screening.

Also:

- **Revenue falling:** the script calls it "resilient" when GP holds up and "decremental" when GP falls.
- **Revenue change under 1%:** incremental GPM is not interpreted.

## 3. SG&A discipline

- **Selling not reported separately:** Admin = total SG&A. That is an accounting presentation, not a cost saving.
- **Revenue down YoY and SG&A/revenue up:** this is **cost rigidity**. Never call it "discipline". Discretionary costs (OT, bonus, promotion, outsourcing) should have flexed with volume.
- **Take ECL out first.** ECL comes from the cash-flow statement and Thai hospitals book it in admin (set `"ecl_line"` in the
  assumptions file if a company books it elsewhere). The pack carries `admin_x` and `sga_x` (before ECL) for every period.
  Compare both periods before ECL: a reversal in the base period (negative ECL) flatters it.
- **Selling and admin moving in opposite directions:** the digest's `split_yoy` decides, using admin before ECL:
  - `genuine_saving`: admin before ECL grew no faster than revenue + 3 pt → the selling cut is real. Do not call it reclassification.
  - `reclass`: the selling fall is matched (±30%) by a rise in admin before ECL → suspect reclassification unless the MD&A explains it.
  - `mixed`: admin before ECL rose for its own reasons → find them. The text also warns when a pre-tax one-off sits in either period.
- **Cost records:** a 📉 record low (selling, SG&A %, SG&A before ECL over ≥ 6 quarters) is shown next to the revenue 🏆 records.

## 3b. Core PBT (hospital operations only)

Used by experienced Thai hospital investors because other income, interest, dividends and quarterly tax swings hide the business:

- `core_pbt` = GP − SG&A − finance cost (no other income, interest income, dividend income or associates).
- `core_pbt_x` = `core_pbt` + ECL − pre-tax one-offs. One-offs come from the assumptions file: `amount_pretax`, or the
  "<x> ลบ. ก่อนภาษี" in the label (never grossed up with an assumed tax rate). Give `"line": "other_income"` for a one-off
  booked outside GP/SG&A so it is not taken out twice. When the MD&A splits a one-off across lines, list the parts:
  `"pretax_items": [{"amount": 13.07, "line": "admin"}, {"amount": 2.77, "line": "other_income"}]`. Parts in
  admin/selling are also added back to SG&A before ECL, so a provision reversal in the base period is not read as cost
  growth. Use the MD&A's own one-off total for `amount_after_tax`, so Core Profit matches management's figure.
- Lead with `core_pbt_x` YoY and YTD when it tells a different story from NP, and say why (ECL, one-offs, other income).

## 3c. Receivables and ECL (interim notes)

`fs_notes.py` reads the latest filing's receivables note: the ECL allowance per group (trade vs other/accrued income) and the
aging of trade receivables, current period vs the last year-end. Use it to say *where* an ECL charge sits (which group, how much
moved past 3 months). The note does not name the debtor type (insurer, corporate, government): never guess it, put it on the
watch-list as a question for Oppday. The allowance movement should roughly equal YTD ECL in the cash-flow statement; a gap means
write-offs.

Quarterly ECL, D&A and CFO are derived from cumulative statements. The pack checks that each quarter = YTD(this year) −
YTD(earlier quarter of the SAME year) and that the quarters add up to YTD. Subtracting the prior-year column is a common error.

## 3d. Expenses by nature and dividends

- Condensed interim statements (TAS 34) usually have **no expenses-by-nature note**. Section 2.7 then shows staff, doctor fees,
  referral and medicine as n/a with the reason, fills what the filing does disclose (D&A, ECL, bad debt, inventory write-down,
  post-employment provision, directors' and management pay) and adds the last two annual notes as % of revenue. Never estimate a
  missing bucket from the annual ratio. In a Q4 report the annual note fills every bucket.
- Section 2.8 shows DPS, EPS and payout history, cash and net cash per share (with the share count used, including warrant
  conversions), and a DPS table at last year's payout, +5 pt and +10 pt on a mechanical full-year core profit (YTD actual +
  the seasonality table's remaining quarters). Present it as scenarios; the company's policy is what the documents say.

## 3e. Reading a revenue split (owner's earlier project, 25 Nov 2569)

Dimensions: `hospital_taxonomy.md` §Revenue dimensions; each company's lines: `revenue_presentation.md`.

1. **Name the rung of the margin ladder that moved before the total** (`analyst_playbook.md` §1c).
2. **SSO = Q × P**: insured count (Q) and revenue per insured (P). P up with Q flat = more complex cases treated in
   house; check against referral cost.
3. **SSO revenue ≠ capitation**: a capitation rise of X% lifts P by only X% × (capitation ÷ P). Use the hospital's own
   capitation share from its deck; without it, say the share is unknown.
4. **Read payor events before YoY**: `data/sector/Hospital/payor_events.json` for the current and the base period
   (examples from the earlier project: AdjRW>2 cut back in 2567, insurers tightening simple cases 2568–69,
   co-pay from Mar 2568 - the json is the record).
5. **AdjRW>2 accrual policy differs by hospital** (RJH 12,000 per point from FY-2564, `RJH` MD&A FY-2564): compare the
   policy before comparing growth.
6. **Revenue per bill: same quarter last year only** - Q3 OPD per bill is low (children's flu / RSV).
7. **Lower volume can be good news**: patient days down with revenue per bill up = simple cases left, complex stayed
   (VIH Q2/69). Check the occupancy denominator (bed base) first.
8. **Foreign patients: by country, and against the leader (BH)** - BH at a record while the stock falls = company issue.
9. **Thai vs English documents disagree**: use the Thai one (EKH One Report 2568).
10. **Never double a half-year**: use earlier years' first-half share.
11. **Sum lines of one dimension only, with the elimination row**: VIH OPD + IPD + SSO − หักรายการระหว่างกัน = hospital
    revenue (Q3/69: 695.15 + 196.60 − 12.02 = 879.72, MD&A Q3-2569).

## 4. Hospital categories

| category | examples | mix shown | narrative focus |
|---|---|---|---|
| 1 Premium / foreign (non-SSO) | BH, BDMS, WPH, PR9 | OPD/IPD + Thai/foreign (no SSO rows) | foreign growth by country or region (from documents), Thai patients' drivers: seasonality, purchasing power, insurance co-pay, high base, management response |
| 2 SSO-based | VIH, BCH, CHG, RJH, SKR, LPH | OPD/IPD/SSO | SSO as a defensive cushion; registered members; high-cost-case reimbursement; SSO rate cuts (retroactive adjustments are one-offs) |
| 3 General / regional | NTV, RAM, THG, AHC... | as disclosed | |

The category comes from the assumptions file, or else from the finance-sheet taxonomy.

Only categories 1–5 are accepted. `snapshot.py` refuses any other ticker (no default category), because these rules are
hospital rules. Other businesses need their own skill.

## 5. Seasonality (Thai hospitals)

The script's table uses the company's own history: the median QoQ for each quarter-of-year, and last year's same quarter × the latest YTD growth. Use these typical drivers only as context, and confirm them with that history:

- **Q1:** new SSO registrations, PM2.5/respiratory illness; revenue often falls QoQ from Q4.
- **Q2:** Songkran holidays, a low season for elective cases.
- **Q3:** rainy season with influenza, RSV and dengue; often the peak quarter.
- **Q4:** early cool season; year-end SSO adjustments.

Because revenue is seasonal and fixed cost per quarter is similar, GPM and incremental GPM are read **YoY first**; QoQ is context only.

Do not write occupancy rates, patient counts, bed numbers or payment rates unless a document states them, and cite it.

## 6. Momentum score (transparent)

The score starts at 5.0; the table below adds or subtracts points, and the result is clamped to 0–10.

| component | points |
|---|---|
| revenue YoY | +1.5 if > 10%, +1 if > 4%, +0.5 if ≥ 0, else −1 |
| GPM YoY | +1 if > +0.5 pt, −0.5 if < −0.5 pt, −1.5 if < −1 pt |
| core NP YoY | +1.5 if > 10%, +0.5 if ≥ 0, −0.5 if > −10%, else −1.5 |
| core NP QoQ vs this quarter's historical median QoQ | ±0.5 |
| CFO / EBITDA (TTM) | +0.5 if ≥ 0.8, −0.5 if < 0.6 |
| DSO YoY | −0.5 if > +10 days, +0.5 if < −10 days |

Labels: ≥ 7.5 Strong, ≥ 6 Positive, ≥ 4.5 Neutral, ≥ 3 Weak, else Negative.

The score describes the numbers; it is not a recommendation.

## Source hierarchy

The ladder lives in `scripts/tiers.py` (owner decision 2026-11-25); every label comes from there.
1. Tier 1: what the company filed with SET/SEC (statements, notes, MD&A, 56-1 One Report, factsheet, SET news). Decides every figure.
2. Tier 2: the company's own unaudited words - Oppday slides and transcript, AGM, company visit (`transcripts/cv/`,
   `md/second_source/visit_*.md`). A figure may enter a table with a Tier 2 label after it reconciles (memory.md L2);
   the statements win when they differ; a transcript confirms but is never the only source of a figure (L5).
3. Tier 3: outsiders - broker and sector papers, ThaiVI and other forums (`md/third_source/`), outside news and
   interviews (`md/second_source/`), guru notes (`md/analyst_notes/`). Context and leads only, always `external`,
   never a figure in a table; a forum claim appears only as an investor's observation after looking for it in Tier 1.
4. Where Tier 2 or 3 contradicts Tier 1, keep tier 1 and list the contradiction under `conflicts` with both sources and the
   likely reason. Never average the two, and never drop the contradiction silently.

## Script rules from retros (owner approved 1 Dec 2569)

- **Thai regex through `fold()` (memory.md L25):** a search pattern that goes through `extract_mda.fold` ignores tone marks,
  so short words collide ('ตัน ต่อ' matched 'กำไรขั้นต้นต่อรายได้'). Every such regex gets a test with a real line it must
  NOT match; prefer the full phrase with its unit (`(ตัน|ชิ้น)\s*(ต่อ|/)\s*(ปี|เดือน|วัน)`) over a short word.
- **Number checks prove presence, not correctness (memory.md L37):** `render_quarterly` / deep-dive checks ask "is this number
  in the pack / FACTS", so a blanket % tolerance lets wrong numbers through (±1% passed 86% of numbers that were 2-10% wrong on
  TMW). Keep `number_tolerance.enabled = false`; fix the text with the `nearest in pack` hint. A tolerance is allowed only when
  the number is tied to one pack key (e.g. `[rev FY2568]`) and compared with that value alone.
