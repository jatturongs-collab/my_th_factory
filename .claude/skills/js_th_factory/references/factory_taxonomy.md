# Factory taxonomy — revenue and cost dimensions (replaces hospital D1–D7 for factory stocks)

Owner decision 27 Nov 2569: the analysis order is `factory_playbook.md` priorities 1–5. This file says **which splits a
factory filing can give** and where each comes from. A split the company does not disclose is written "ไม่เปิดเผย" —
never estimated. Tier ladder: `scripts/tiers.py` (T1 filings decide every figure; T2 company words with a label; T3 context).

## Revenue dimensions (F1–F6)

| Dim | Key | Values | Tier 1 home | Used for |
|---|---|---|---|---|
| F1 product segment | `segN_rev`, `segN_gp` | segments as the note names them (TMW seg1 พลาสติก, seg2 แมกนีเซียม, seg3 แม่พิมพ์) | หมายเหตุ "ข้อมูลทางการเงินจำแนกตามส่วนงาน" (`fs_notes_factory.py`, ties to sales ±1) | priority 1: GP share, GPM, growth |
| F2 geography | `rev_dom`, `rev_exp` | ในประเทศ / ส่งออก (by country only if the note gives it) | หมายเหตุส่วนงาน / ข้อมูลเขตภูมิศาสตร์; One Report | export share = FX and end-market exposure |
| F3 customer | (text) | major customers with revenue ≥ 10% (count and baht; names only if disclosed) | หมายเหตุ "ลูกค้ารายใหญ่", One Report โครงสร้างรายได้ | priority 5: concentration |
| F4 end market | (text) | camera, automotive, electrical appliance, … | One Report ลักษณะธุรกิจ; MD&A | priority 1 leading indicator choice |
| F5 related-party channel | (text) | sales via / to the parent (TMW: MEI markets 100% of magnesium) | หมายเหตุรายการกับบุคคลที่เกี่ยวข้อง; IFA report | priority 5: dependence; kill criteria |
| F6 volume / price | (text, T2) | units, average price, utilization | rarely T1; AGM / Oppday = Tier 2 with label | priority 4 |

## Cost dimensions (C1–C4)

| Dim | Key | Tier 1 home | Used for |
|---|---|---|---|
| C1 raw material used | `exp_rm` (+ `exp_chg_inv`) | หมายเหตุค่าใช้จ่ายตามลักษณะ | priority 2: raw material / revenue |
| C2 inventory by stage | `inv_rm`, `inv_wip`, `inv_fg`, `inv_transit`, NRV | หมายเหตุสินค้าคงเหลือ (ties to the balance sheet) | priority 2: stocking ahead of price moves; DIO |
| C3 conversion cost | `exp_staff`, `exp_utilities`, `exp_da`, `exp_mold`, `exp_freight` | หมายเหตุค่าใช้จ่ายตามลักษณะ | priority 3–4: fixed vs variable, operating leverage |
| C4 fees to the parent | `exp_tech_fee` (+ IFA report) | หมายเหตุรายการกับบุคคลที่เกี่ยวข้อง | priority 3 and 5 |

## Reading rules
- Priority one = the segment with the largest **gross-profit share** in the last full year, not the highest GPM.
- Compare a segment's GPM only with its own history and the company total; there are no peers when assumptions `peers` = [].
- MD&A cost-mix sentences ("ต้นทุนวัตถุดิบหลัก 49% … ต้นทุนแปรสภาพ 51%") are Tier 1 text: quote with `src`.
- A figure from AGM / Oppday / company visit = Tier 2: allowed with the label, the statements win when they differ.
- Fiscal periods: always the company label + month range (memory.md L17), e.g. FY2568 (เม.ย.68–มี.ค.69).
