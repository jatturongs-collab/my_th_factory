# Thai hospital customer-segment taxonomy

Set `category` (1–5) in the assumptions file. It controls the SSO rows and the Cover label. Only Category 2 shows
SSO revenue. For the others the SSO row stays empty, never estimated, and OPD + IPD = 100% of hospital revenue.

| Cat | Profile | Tickers | Revenue notes |
|---|---|---|---|
| 1 | Foreigner & medical tourism (Non-SSO) | BH, BDMS, WPH, PR9 | Cash / IPMI / expat / fly-in; watch the international mix and currency |
| 2 | Social Security (SSO) powerhouse | BCH, CHG, RJH, SKR, LPH, VIH, PHG | SSO capitation + high-cost (Adj RW) ≈ 20–45% of revenue; watch registered members, capitation rate, RW rate cuts, accrued SSO income and DSO |
| 3 | Thai cash & private insurance (Non-SSO) | NTV, RPH, RAM, THG, AHC, CMR, PRINC, EKH, KDH, M-CHAI, NEW, NKT, VIBHA | Cash + life/health insurance; insurer claim policy (co-payment, simple-disease rejections) drives IPD |
| 4 | Aesthetics & elective surgery (Non-SSO) | MASTER, KLINIQ, TRP | Out-of-pocket; marketing spend drives SG&A%; OPD-heavy for clinics |
| 5 | Specialised biotech & fertility (Non-SSO) | SAFE, MEDEZE, BKGI | IVF, stem-cell banking, genomics; deferred revenue and recurring storage fees |

When a ticker is not listed, decide from the MD&A revenue table (is there an SSO/Capitation line?) and note the
reason in `category_note`.

The script cross-checks this table: if the MD&A revenue table has an SSO line for a non-Category-2 stock (or none for a
Category-2 stock), the snapshot lists it under GAPS so the category can be corrected.

## Revenue dimensions (canonical D1–D7)

From the owner's earlier project (`revenue_stream_reference.md`, 25 Nov 2569). Each company's own lines are mapped in
`revenue_presentation.md`. Tag every revenue figure with its dimension and **add lines only within one dimension**:
payor and nationality overlap (a foreign patient pays cash or insurance), and OPD/IPD overlaps payor.

| Dimension | Code | Standard sub-codes | Note |
| :--- | :--- | :--- | :--- |
| D1 service | `svc` | `opd`, `ipd` | margin OPD < IPD |
| D2 payor | `payor` | `sso` → {`sso_capitation`, `sso_adjrw2`, `sso_risk`, `sso_beyond_cap`, `sso_chronic`, `sso_other`}; `uc` (NHSO); `cgd` (Comptroller General, civil servants); `wcf` (Workmen's Compensation Fund); `insurance`; `contract` (corporate / check-up); `selfpay` | margin SSO < insurance < self-pay (`analyst_playbook.md` §1c) |
| D3 nationality | `nat` | `thai`, `foreign` → `foreign_<country>`; `foreign_resident` vs `foreign_flyin` when split | calendar differs: Q4 and Ramadan weak |
| D4 region | `geo` | `bkk`, `bkk_vicinity`, `upcountry` → region/province, `eec`, `tourist_city` | competition is local |
| D5 entity | `entity` | `parent` (separate statements), `sub_<name>`; consolidated − separate | `LOCATE` before explaining |
| D6 centre | `centre` | heart, neuro/stroke, ortho, onco, OB-GYN, paeds, IVF, check-up, dialysis, ER, mental, wellness | complex > simple |
| D7 operating unit | `ops` | `opd_visits`, `ipd_admissions`, `patient_days`, `occupancy`, `alos`, `rev_per_opd_bill`, `rev_per_ipd_bill`, `sso_insured` (Q), `sso_rev_per_insured` (P), `referral_cost` | separates volume from price / case mix |

Base figures, not dimensions: `hospital_revenue` ≠ `total_revenue` (other income, dividends); Core PBT always excludes
other income. Elimination rows (VIH "หักรายการระหว่างกัน") sit between the lines and the total.

Words that mislead:

| Company wording | Common misreading | What it means |
| :--- | :--- | :--- |
| VIH "รายได้ผู้ป่วยนอก / ผู้ป่วยใน" | all OPD/IPD | non-capitation only; SSO patients are in the SSO line (`revenue_presentation.md` VIH) |
| "รายได้ประกันสังคม" | capitation | capitation + AdjRW>2 + risk + beyond-capitation; capitation is the smaller part (shares by hospital: confirm in the deck) |
| "ผู้ป่วยทั่วไป / เงินสด" | pure self-pay | often self-pay + private insurance + contract together (EKH splits contract vs general) |
| "ผู้ป่วยต่างชาติ" | medical tourists | may include migrant workers and resident expats; check each company |
| "รายได้ต่อใบเสร็จ IPD" | per patient-day | usually per admission (bill); read the slide footnote every time |
