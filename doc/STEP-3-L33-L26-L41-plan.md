# Step 3 — L33, L26, L41 Completion Plan

**Date**: 2 Dec 2569 | **Status**: Planning phase for full retro S2

## Summary

Step 3 of js_th_factory skill review improvement focuses on:
1. **L33** — Close completely: Extract 5 note sections into FACTS.md
2. **L26** — Verify: render_quarterly control character check ✅ DONE
3. **L41** — Add unit tests for lake_gap functions

---

## L26 Verification ✅ DONE

**Current state**: render_quarterly.py check is **correctly implemented**.

Evidence:
- Line 21: `CTRL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")`
- Line 169-179: `all_strings(o)` generator yields all strings including dict keys
- Line 191: `if any(CTRL.search(x) for x in all_strings(nar)):`
- Comment: `# not json.dumps: it escapes \x07 to \u0007 (memory.md L26)`

**Why it works**: Uses _all_strings() pattern (not json.dumps), searches CTRL chars directly on actual text bytes, not escaped unicode.

**No action needed.** ✅

---

## L33 — Extract 5 Note Sections into FACTS.md

**Current state**: 2/5 done
- ✅ BOI revenue split (domestic/export, promoted/non-promoted)
- ✅ BOI tax effect

**To do**: 4 sections need implementation

| Section | Thai name | Extract from | Priority | Complexity |
|---------|-----------|--------------|----------|------------|
| ✅ BOI | การส่งเสริมการลงทุน | Note | Done | ✓ Done |
| Geography | รายได้จำแนกตามภูมิศาสตร์ | "หมายเหตุ เรื่อง..." note | High | Medium |
| Mgmt Comp | ค่าตอบแทนผู้บริหาร | Expense nature note | High | Low |
| Related-Party | รายการกับบุคคลที่เกี่ยวโยง | Note table | Medium | High |
| Commitments | ภาระผูกพัน | Note or footnote | Medium | High |

**Work breakdown** (retro S2):

### Phase A: Geography + Mgmt Comp (foundation)
1. Add `geography()` method in fs_notes_factory.py
   - Pattern: "รายได้จำแนกตามภูมิศาสตร์" or "geographic segments"
   - Extract: domestic (ในประเทศ) / export (ต่างประเทศ) revenue
   - Tie: total = rev_sales
   - Add to build_facts.py FACTORY_ITEMS: `("rev_dom_note", "...")`, `("rev_exp_note", "...")`

2. Add `mgmt_compensation()` method 
   - Extract from NATURE note rows (already in INV_ROWS)
   - Row: "ค่าตอบแทนผู้บริหาร" / "management remuneration"
   - Tie: check reasonableness (should be < SG&A)
   - Add to build_facts.py: `("mgmt_comp", "...")`

### Phase B: Related-Party + Commitments (optional for initial)
3. Add `related_party()` method
   - Extract account balances from "รายการกับบุคคลที่เกี่ยวโยง" note
   - Requires: nested table parsing (by customer/supplier/other entity type)
   - Complexity: 🔴 High (table structure varies by company)

4. Add `commitments()` method  
   - Extract capital commitments from balance sheet footnote
   - Requires: OCR text parsing, not structured table
   - Complexity: 🔴 High (free-form text)

**Testing**: Add test_fs_notes_factory.py tests for each section (tie-out, edge cases)

---

## L41 — Add Unit Tests for lake_gap Functions

**Current state**: No tests for owner_sectors() / papers_gap() pairing

**To do**: Add test_lake_gap.py tests

```python
# test_lake_gap.py
class OwnerSectorsPaperGap:
    def test_owner_sectors_reads_assumptions_json():
        """owner_sectors(T) loads sectors list from <T>_assumptions.json"""
        # Mock assumptions.json with sectors: ["Digital-camera", "Auto-part"]
        # Assert returns list (not empty for factories with sectors)
    
    def test_owner_sectors_fallback():
        """owner_sectors(T) returns [] if no assumptions file found"""
        # For stocks without assumptions.json
    
    def test_papers_gap_skips_non_matching():
        """papers_gap filters seed papers to only those in owner sectors"""
        # Given seed papers from multiple sectors
        # When called with ["Digital-camera"] sectors
        # Then only Digital-camera papers remain
    
    def test_papers_gap_no_duplicate():
        """papers_gap result has no duplicate papers by id"""
        # Both seed_files and lake_files might have overlaps
```

**Timeline**: Phase A (Geo + Mgmt) fits in retro; Phase B (RelPy + Cap Commitments) for future retro

---

## Changes Made (This Commit)

| File | Change |
|------|--------|
| fs_notes_factory.py | Added L33 TODO comment detailing 5 sections + status |
| lake_gap.py | Added L41 TODO comment in owner_sectors() |
| (this file) | Planning document for full implementation |

**Tests**: All 384 existing tests pass ✅

---

## Next Steps (Retro S2)

1. **Implement Phase A** (Geography + Mgmt Comp) → adds 2 facts to FACTS.md
2. **Write corresponding tests** in test_fs_notes_factory.py
3. **Re-verify tie-out** with TMW/UTP/HTECH (regress_extract.py)
4. **Phase B** only if factory reports indicate missing information

