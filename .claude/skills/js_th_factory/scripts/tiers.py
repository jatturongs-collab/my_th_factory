r"""tiers.py - the one source-tier ladder for js_th_hospital (owner decision 2026-11-25). Scripts label sources from here.

  T1  what the company filed with SET/SEC: statements, notes, MD&A, One Report, factsheet, SET news
      -> decides every figure
  T2  the company's own words, not audited: Opportunity Day slides and transcript, AGM, company visit (CV), IR
      -> may go into tables with a T2 label; the statements win when they differ (memory.md L2, L3);
         a transcript is ASR, so it confirms a figure but is never its only source (L5)
  T3  outsiders: broker and sector papers, ThaiVI and other forums, outside news/interviews, guru (K. Pop, K. Eaw)
      -> context and leads only, always marked external; never a figure in a table; no target price or rating

    tier_of("transcripts/2026-11-24_Oppday_Q3-2569_slides.pdf") -> "T2"
"""
import re

T1, T2, T3 = "T1", "T2", "T3"
ORDER = {T1: 0, T2: 1, T3: 2, "?": 3}
LABEL_TH = {T1: "Tier 1 (เอกสารยื่น ตลท.)", T2: "Tier 2 (คำของบริษัท)", T3: "Tier 3 (คนนอก)"}
LADDER_TH = ("Tier 1 = งบ หมายเหตุ MD&A One Report factsheet ข่าว ตลท. (ตัดสินทุกตัวเลข) · "
             "Tier 2 = คำของบริษัทเองที่ไม่ผ่านผู้สอบ: Oppday สไลด์/คำบรรยาย, AGM, company visit (ใช้ได้พร้อมป้าย งบชนะเมื่อต่างกัน) · "
             "Tier 3 = คนนอก: โบรกเกอร์, ThaiVI, ข่าว/บทสัมภาษณ์ภายนอก, guru (บริบทและเบาะแสเท่านั้น)")

# source kind -> tier (external_sources, quarter_sources, source_ledger folders)
KIND = {"filings": T1, "fs": T1, "mda": T1, "one-report": T1, "factsheet": T1, "set_news": T1,
        "transcripts": T2, "oppday": T2, "slides": T2, "transcript": T2, "agm": T2, "cv": T2,
        "references": T3, "broker": T3, "paper": T3, "sector": T3, "thaivi": T3, "forum": T3,
        "news": T3, "second_source": T3, "third_source": T3, "guru": T3, "analyst_notes": T3}

# path / src string -> tier; first match wins (company words before outsiders before filings)
_RULES = [
    (T2, re.compile(r"oppday|/transcripts/|^transcripts/|transcripts/cv/|_cv_|_agm_|second_source/visit_", re.I)),
    (T3, re.compile(r"broker|paper/|_pack/|\.card\.md|data/sector|etc/sectors|industry_notes|thaivi|third_source|"
                    r"second_source|analyst_notes|guru|_news_|^references/|/references/", re.I)),
    (T1, re.compile(r"filings/|_fs_|mda|one-report|factsheet|fs3/|statements|financials\.json", re.I)),
]


def tier_of(ref):
    """Tier of a source path or src string; '?' when unknown."""
    s = str(ref or "").replace("\\", "/")
    for t, rx in _RULES:
        if rx.search(s):
            return t
    return "?"
