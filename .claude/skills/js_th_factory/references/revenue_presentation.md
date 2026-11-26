# How each listed hospital presents revenue (map to the canonical dimensions)

Split from `revenue_stream_reference.md` (owner's earlier project, 25 Nov 2569). Dimensions D1–D7 and the reading rules
are in `hospital_taxonomy.md` §Revenue dimensions and `analysis_rules.md` §3e. Read the section for the stock before
writing `mix_notes`; if the stock presents differently now, say so and propose a fix to the owner.

Marks: **✓ src** = found in the lake (file:line in `D:\data_lake\TH\<T>\`, checked 25 Nov 2569) ·
**⚠️** = from the earlier project or general knowledge, not found in the lake yet: confirm in MD&A/Oppday before use ·
figures from Oppday are Tier 2 (`scripts/tiers.py`).

## VIH — Srivichaivejvivat

| What the company shows | Source | Maps to | Note |
| :--- | :--- | :--- | :--- |
| รายได้กลุ่มลูกค้าทั่วไป, split รายได้ผู้ป่วยนอก (OPD) / ผู้ป่วยใน (IPD) | MD&A each quarter | `svc` ∩ `payor≠sso` | non-capitation only; SSO patients sit in the SSO line. ✓ Q2/69 OPD 275.06, IPD 279.71 (`filings/2026-08-14_MDA_Q2-2569.txt` L339, L346) |
| รายได้โครงการประกันสังคม | MD&A | `payor=sso` (all parts) | ✓ Q2/69 204.81 (+16.92%) L353; Q3/69 196.60 (`2026-11-13_MDA_Q3-2569.txt` L333) |
| **หักรายการระหว่างกัน** | MD&A | elimination, not a dimension | ✓ OPD + IPD + SSO − elimination = hospital revenue: Q2/69 −6.38 → 753.19; Q3/69 −12.02 → 879.72 (Q3 MD&A L312–347). Sum the lines only with this row |
| Customer-group shares (เงินสด/ประกันชีวิต, ตรวจสุขภาพเคลื่อนที่, ศูนย์หัวใจ) | MD&A Q3/69 p.4 | `payor` / `centre` (%, not amounts) | cash and life insurance reported together ⚠️ confirm line in `.txt` |
| SSO insured (Q), quota, revenue per insured (P) | Oppday slide "SSO headcount" | `ops.sso_insured`, `ops.sso_rev_per_insured` | ✓ 9M/2568: insured 215,107, quota 270,000 (`transcripts/2025-11-27_Oppday_Q3-2568_slides.txt` L1468). The earlier project's 215,907 is not in any lake file. Q3/69 deck has no SSO-headcount slide |
| Patient days, occupancy, revenue per bill | Oppday | `ops.*` | ✓ Q2/69 patient days 14,175 (`2026-08-28_Oppday_Q2-2569_slides.txt` L1466), occupancy 40.04% (L1496) |
| Referral cost (ค่ารักษาผู้ป่วยส่งต่อ) | Oppday expense-by-nature slide; annual notes | `ops.referral_cost` | quarterly series: `work\VIH\report\VIH_nature_q.json` |
| Revenue / profit by hospital (Om Noi, Nong Khaem, Samut Sakhon, Yaek Fai Chai) | Oppday Q4-2568 p.9; separate statements = Om Noi | `entity` | 9M/2569 by hospital not disclosed (NLM L0-3, to verify) |
| Nationality / region | — | not split | all branches in west Bangkok – Samut Sakhon |
| Capitation share of SSO revenue ~55% | ⚠️ not found in the lake | — | do not use until a slide or MD&A line is found |

## RJH — Ratchathani (Ayutthaya)

| What the company shows | Source | Maps to |
| :--- | :--- | :--- |
| SW revenue in 5 parts: capitation / AdjRW>2 / ภาระเสี่ยง / นอกเหนือเหมาจ่าย / อื่นๆ | Oppday Q4-2567 slide ⚠️ (only 2566–2567) | `sso_capitation`, `sso_adjrw2`, `sso_risk`, `sso_beyond_cap`, `sso_other` |
| SW total, insured | Oppday, MD&A | `payor=sso`, `ops.sso_insured` |
| AdjRW adjustments, accrual rate 12,000 | MD&A, notes ✓ (e.g. `filings/2022-02-21_MDA_FY-2564.txt` L225) | one-off for normalising |
| SSO 515 (5 procedures, 15,000 THB per RW) | MD&A ⚠️ | `sso_other` |
| General patients (cash / insurance) | MD&A | `payor≠sso` ⚠️ OPD/IPD split? |
| Rojana, Nong Khae branches | One Report | `entity` (NCI) |

- SW shares by part (earlier project): 2566 capitation 35% / AdjRW>2 35% / risk 16% / beyond 12%; 2567 30% / 37% / 13% / 19%
  ⚠️ — re-read the slide before use. Not disclosed for 2568–2569 (question for IR).

## EKH — Ekachai Medical Care (Samut Sakhon)

| What the company shows | Source | Maps to | Note |
| :--- | :--- | :--- | :--- |
| OPD / IPD (consolidated and separate) | MD&A | `svc` | ⚠️ MD&A Q2/69 table 6M/68 separate: IPD/OPD swapped (earlier project) |
| คู่สัญญา (insurance + companies + state) vs ทั่วไป | One Report | `insurance+contract+cgd` vs `selfpay` | ✓ 2568: 64.51% / 35.49% (`filings/2026-03-26_One-Report_2568.txt` L1840) |
| By medical centre (separate) | One Report TH, Oppday | `centre` | ⚠️ English One Report 2568 labels shifted a row; use Thai |
| By entity (Ekachai, EKI-IVF, KOON, EKC heart, Bloom) | Oppday, One Report | `entity` | ⚠️ Q2/69 shares 63 / 11 / 13 / 13%; entities named in One Report 2565 L94 |
| Foreign | IPO filing, old 56-1 | `nat=foreign` | ⚠️ main hospital small; IVF ~80% Chinese |
| SSO | — | none | ✓ left SSO (One Report 2564 L143) - never use the SSO lens; dialysis paid per visit |

## BCH, CHG, BDMS, BH, PR9 — not mapped from documents yet

All ⚠️ (earlier project, general knowledge). BCH has no lake folder yet.
- BCH: insured > 1.3 million; SSO revenue per insured ~4,500–4,600 THB (CEO, Tier 2); capitation ÷ P ~40%; AdjRW>2
  accrued at 7,200 in 2567 (compare accrual policy before growth).
- CHG: SSO group; expected splits SSO vs cash, OPD/IPD, branches (east / EEC).
- BDMS ~58% of the listed group's revenue: always show "group ex-BDMS" too. Thai vs foreign, OPD/IPD, network region.
- BH: Thai vs foreign by region; capacity caps demand; benchmark for high-end Thai and foreign demand.
- PR9: Thai vs foreign, payor, OPD/IPD; 204 beds open, expandable to 300 in a depreciated building ✓ beds appear in
  `TH\PR9\filings` One Reports (e.g. 2564 L251); Qatar referrals ~10% ⚠️ (Qatar named in One Report 2568 L271).
- Foreign-patient group: Q4 weak (holidays), Ramadan quarter weak and moves each year; selling cost semi-variable (agents).

Not mapped: LPH, SKR, NKT, WPH, RPH, AHC, KDH, M-CHAI, NEW, NTV, THG, RAM, PRINC, VIBHA, CMR.

## Who discloses which dimension (✓ = found in the lake, ⚠️ = likely, not confirmed, — = none)

| | OPD/IPD | SSO total | SSO parts | Insurance vs self-pay | Foreign | BKK/upcountry | Centre | Entity | Rev per bill | Insured (Q) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| VIH | ✓ (non-cap) | ✓ | — | — (combined) | — | — | % only | ✓ | ✓ | ✓ (to 9M/68) |
| RJH | ⚠️ | ✓ | ⚠️ (2566–67) | ⚠️ | — | — | ⚠️ | ⚠️ | ⚠️ | ⚠️ |
| EKH | ⚠️ | — | — | ✓ | ⚠️ | — | ⚠️ | ⚠️ | ⚠️ | — |
| BCH, CHG, BDMS, BH, PR9 | ⚠️ | ⚠️ | ⚠️ | ⚠️ | ⚠️ | ⚠️ | ⚠️ | ⚠️ | ⚠️ | ⚠️ |

## Adding a hospital
1. Open the latest MD&A, Oppday deck and Thai One Report in the lake.
2. Write every revenue line the company splits, with its own name, unit and `file:line`.
3. Map each line to D1–D7; a line on two dimensions is written with `∩`.
4. Sum lines of one dimension and compare with hospital revenue; name any elimination row (VIH: หักรายการระหว่างกัน).
5. Note non-standard definitions (cash includes insurance; IPD bill per admission or per day).
6. Note dimensions disclosed once and then dropped (RJH SW parts after 2567) - a question for IR.
7. Update the disclosure table; change ⚠️ to ✓ only with a lake `file:line`.
