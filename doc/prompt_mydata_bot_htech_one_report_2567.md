# Prompt for the mydata_bot session — HTECH One Report 2567 (main edition) missing from the lake

Paste the text below into a Claude session opened in `D:\.AI\mydata_bot`.

---

The lake folder `D:\data_lake\TH\HTECH\filings\` has the One Report main edition for 2564, 2565, 2566 and 2568,
but for 2567 only the ESG files (`2024-12-31_One-Report_2567_esg*.txt`, `2025-03-27_One-Report_2567_esg*.txt`).
The factory skill (`one_report_factory.py`) reads capacity and utilisation per plant from the main edition, so
FY2567 (Jan–Dec 2567) is blank. Read `AGENTS.md` first; do not delete or overwrite any source file.

Tasks
1. Fetch the HTECH 56-1 One Report for fiscal year 2567 (published around Mar 2568) with `scripts/fetch_set.py`
   (One Reports are named by fiscal year read from the text); polite delays, honest User-Agent, no bot-evasion.
   If SET only offers it as a zip or the ESG part, say so and stop - do not guess.
2. Put it into the lake with the standard name (`make_name()`), e.g. `2025-03-xx_One-Report_2567.pdf` + `.txt` twin,
   and the manifest `event_date` = filing date. Check the `.txt` has the sections
   "โครงสร้างรายได้จากในประเทศและจากต่างประเทศ" and "กำลังการผลิต" (capacity table per company).
3. If the 2567 edition is also missing for other factory stocks (TMW, UTP, TOG, TRT), list them; fetch only after I say yes.
4. Report: file names written, page count, whether the two sections above were found (line numbers), anything skipped.
