# Question bank - Thai hospital (S3, NotebookLM notebook `<T>`)

Adapted from stock-deepdive-loop `references/question-bank.md` (4 layers) for SET hospitals, plus the K. Eaw and K. Pop lenses.

## How to ask
- Use the notebook named exactly `<T>` (`D:\data_lake\notebooks-index.md`). Health check: `nlm notebook list`.
  If it fails, tell the owner "NotebookLM ใช้ไม่ได้ (nlm login?) จะอ่านเองจาก .txt แทนไหม" and wait. Never skip silently.
- **At most 3 questions in flight.** A question that depends on an earlier answer waits for it.
- Every question names the period and asks for **the figure + document + page**. Ask in Thai, one topic per question.
- Append each answer to `reports\<T>\nlm_qa.md` **as soon as it arrives**:
  `### Q<n> [L0|L1|L2|L3-eaw|L3-pop|CV] <question>` / answer / `แหล่ง: <file | Page n>` / `วันที่: <date>` / `ผ่าน: notebook|อ่านเอง`.
- Fallback without nlm: Grep the lake `.txt`, cite `file:line`, tag `[อ่านเอง ไม่ผ่าน notebook]`.
- Answers are **Tier 3 until checked**. A number that will drive a conclusion goes into FACTS.md (NotebookLM block) only after
  you open the cited page yourself (Read with `pages`, or Grep the line).
- Skip a question when the deepdive digest (S2) already answers it with a source. Ask only what the digest lacks.

## L0 - opening (ask every run; latest year + latest quarter)
1. Revenue split cash (self-pay) / SSO / contract (คู่สัญญา) / insurance; and IPD / OPD, per period.
2. Beds (registered / operating), occupancy, OPD visits per day, IPD admissions, per hospital.
3. P&L or revenue per hospital (main hospital, subsidiaries, new hospitals).
4. Guidance vs actual: every target management gave last year and what happened.
5. ผู้ประกันตนเฉลี่ยของกลุ่ม และรายได้ประกันสังคมต่อผู้ประกันตน (ตามสไลด์ Oppday), per quarter.
6. ผู้ประกันตนรายโรงพยาบาล (registered SSO members per hospital), latest and a year earlier.
7. บทสรุปผู้บริหาร: management's own summary of the quarter (MD&A first page / Oppday opening slide).

## L1 - blind spots (always these 3)
1. What in the documents contradicts the main story management tells?
2. What is the most surprising or overlooked figure in the latest filings?
3. Where do two sources disagree (One Report vs MD&A vs Oppday vs statements)?

## L2 - forensics (pick by symptom seen in the digest)
- **AdjRW**: SSO accrual per point, reversals or top-ups, by quarter; the rate actually paid vs 12,000.
- **ECL / receivables**: SSO receivable ageing, ECL charge, overdue > 3 months.
- **Cost cycle (K. Pop)**: quarterly D&A, capital commitments, new building timetable, pre-opening costs.
- **Other income**: what is in it; one-offs; gains on sale.
- **Related parties**: rent, purchases, loans to/from directors' companies.
- **Promise ledger**: each past Oppday promise -> date -> outcome.
- **Profit vs cash**: CFO vs net profit by year; why they differ.

## L3 - K. Eaw lens (SSO hospitals)
- 5 key success factors: location near industrial estates; quota fill > 90%; cost control; ability to treat complex
  (high AdjRW) cases instead of referring out; cash-patient upside.
- The 5 reasons investors dislike SSO hospitals - which ones the documents now confirm or rebut.
- Quarterly leading indicators: AdjRW paid in full at >= 12,000; net SSO member growth (group and per hospital);
  loss-making new hospital EBITDA (e.g. Nong Khae for RJH); payout ratio; SSO wage ceiling.

## L3 - K. Pop lens
- Profit without other income (core business).
- Cash-patient share of revenue rising or falling.
- Cost-to-revenue band vs history.
- Is quarterly D&A flat and are capital commitments falling to zero (cost peak -> harvest)?
- SG&A vs 14 quarters back; interest cost; dividend payout.

## CV - company-visit follow-ups (from `transcripts\cv\`)
Check each open question from the visit Q&A against filings: what was promised, what the documents confirm.
For RJH (CV 10-12 Oct 2026): region-4 cardiac referral rule; SSO contribution rise vs service standards; new hospital
land plan; second radiotherapy machine; top-5 inpatient diseases and length of stay; Bo Win / Rom Klao timelines.

## Revenue presentation (from `revenue_presentation.md`; ask when the stock is the one being run)
- How does <T> split revenue this quarter (each line with its own name, unit, document and page)? Which lines are
  non-capitation only, and is there an elimination row?
- Revenue per IPD bill: per admission or per patient-day (slide footnote)?
- "Foreign patients": do they include migrant workers / resident expats?
- Bangkok vs upcountry: by hospital location or by patient address?
- RJH: SW revenue by part (capitation / AdjRW>2 / risk / beyond-capitation / other) for 2568–2569 - disclosed anywhere?
- VIH: share of capitation in SSO revenue (P) - any slide or MD&A line?
