# Leading Data Sources — Plugin Pattern (System-wide)

External leading indicators สำหรับหุ้นต่างๆ เก็บตามโครงสร้าง Lake:
```
D:\data_lake\TH\<TICKER>\references\leading-indices\<category>\<source>/
```

**CRITICAL**: ห้ามเก็บข้อมูลเฉพาะหุ้น (profit drivers, leading indicators) ใน memory.md ← memory.md เก็บเฉพาะบทเรียนเชิงระบบ (memory.md L4)

---

## Current plugins

### 1. leading_cipa.py (TMW)

**Type**: Customer Demand

| Field | Value |
|---|---|
| **Data** | Digital camera shipments (monthly) |
| **Source** | D:\data_lake\etc\sectors\Digital-camera\cipa\cipa_monthly.csv (Tier 3) |
| **Mapping** | Magnesium → camera bodies (One Report 2568 L1142–1148) |
| **Output file** | reports\TMW\TMW_leading_<Q>.md |
| **Lake storage** | D:\data_lake\TH\TMW\references\leading-indices\customer_demand\cipa\ |
| **Script** | `.claude\skills\js_th_factory\scripts\leading_cipa.py` |
| **Usage** | `python -X utf8 leading_cipa.py TMW [--scenario]` |

**Display location** (Mode 1–2 narrative):
- Section 2 (Priority 1) — ส่วน "leading indicator" ของ profit engine
- Cite: "CIPA YoY vs segment revenue YoY (backtest: ...)"

---

### 2. sector_paper.py (UTP)

**Type**: Input Cost + Capacity & Supply

| Field | Value |
|---|---|
| **Data** | Paper-packaging supply + tariffs + production capacity (Tier 3) |
| **Sources** | MOC import/export · OIE pricing · MPI production data |
| **Output file** | reports\UTP\UTP_sector_<Q>.md |
| **Lake storage** | D:\data_lake\TH\UTP\references\leading-indices\{input_costs, capacity_supply}\ |
| **Script** | `.claude\skills\js_th_factory\scripts\sector_paper.py` |
| **Usage** | `python -X utf8 sector_paper.py UTP [--scenario]` |

**Sub-sources**:

#### MOC import/export (Input Cost)
- **Category**: `input_costs/thai_customs/`
- **Data**: Kraft paper / testliner / fluting / OCC import tariffs (Tier 3)
- **Updates**: Monthly (T+15 from customs clearance)
- **Cite in report**: "MOC tariff data (Ministry of Commerce) — cost per ton trending ..."

#### OIE pricing (Input Cost)
- **Category**: `input_costs/oie/` (if separate from MOC)
- **Data**: Kraft / testliner / fluting / OCC pricing
- **Updates**: As reported

#### MPI production capacity (Capacity & Supply)
- **Category**: `capacity_supply\mpi\`
- **Data**: Production capacity ISIC 1701 (pulp) + 1702 (paper) — Thailand (Tier 3)
- **Cite in report**: "MPI capacity utilization (% of installed) — industry benchmark"

**Display location** (Mode 1–2 narrative):
- Section 2 (Priority 1) — ส่วน profit drivers + leading indicator
- Section 2 (Priority 2) — raw materials (input costs)
- Section 2 (Priority 4) — capacity utilization

---

## Data taxonomy

| Category | Purpose | Stock(s) | Example |
|---|---|---|---|
| `customer_demand/` | Downstream market volume | TMW | CIPA digital camera shipments |
| `input_costs/` | Upstream material pricing + tariffs | UTP | MOC kraft/testliner import tariffs |
| `capacity_supply/` | Industry production capacity | UTP | MPI paper production capacity |

---

## Adding a new plugin

### Step 1: Create Lake folder

```
D:\data_lake\TH\<NEW_TICKER>\references\leading-indices\<category>\<source>/
```

Allowed categories:
- `customer_demand/` ← ตลาดปลายทาง demand / shipments
- `input_costs/` ← วัตถุดิบ / tariffs / input pricing
- `capacity_supply/` ← กำลังการผลิต / industry supply
- Other: `market_sentiment/`, `regulatory/` (if approved)

### Step 2: Store data as .csv or .json

Example: `D:\data_lake\TH\UTP\references\leading-indices\input_costs\thai_customs\moc_monthly.csv`

Columns should include: Date, Item, Price/Quantity, Unit, Source URL

### Step 3: Create script: scripts/leading_<source>.py

Template:

```python
"""
Leading indicator: <Descriptive Name>
Stock: <TICKER>
Category: <customer_demand|input_costs|capacity_supply>
Source: <Tier 3 source>
Output: reports/<TICKER>/<TICKER>_leading_<Q>.md
"""

def run(ticker, quarter):
    # Read from lake
    data_path = f"D:\\data_lake\\TH\\{ticker}\\references\\leading-indices\\{category}\\{source}\\..."
    # Compute backtest + current status
    # Output to reports/<T>/<T>_leading_<Q>.md
    pass
```

### Step 4: Add to preflight.py

Add line to L390–391:

```python
(r"%s_leading_<source>_Q[1-4]-25\d\d\.md" % T, "leading_<source>.py (Tier 3)"),
```

### Step 5: Add to factory_playbook.md

Document in `references\factory_playbook.md` section "ค่าที่ใส่ใน `<T>_assumptions.json`":

```
| `leading_sources` | หรือ `leading_<source>` | TMW: leading_cipa; UTP: leading_sector_paper |
```

### Step 6: Output → Mode 1–2 narrative

Script writes to: `reports\<T>\<T>_leading_<source>_<Q>.md`

Narrative includes in Section 2 (Priority 1–4 as relevant):
```markdown
## <Priority>. Profit drivers / Raw materials / Capacity
- [Leading indicator text with backtest + current Now value]
- Source: <leading_<source>.py>, Tier 3
- Cite: "MOC tariff data ... trending ..."
```

---

## Per-stock persistent storage (NOT in memory.md)

Each stock's quarterly snapshot + thesis stored in Lake only:

| File | Purpose | Update frequency | Owner |
|---|---|---|---|
| `D:\data_lake\TH\<T>\references\thesis.md` | Living hypothesis + kill criteria | Each quarter + ad-hoc | Owner (manual edit) |
| `D:\data_lake\TH\<T>\references\<T>_leading_<source>_<Q>.md` | Backtest + Now of leading indicator | Per script run | AI (script) |
| `D:\data_lake\TH\<T>\references\leading-indices\` | Raw data for plugins | As source updates | External (manual fetch or bot) |

**memory.md** ← System-wide lessons only (apply to all factories or all stocks)
- Example: "Factory analysis priorities 1–5" (memory.md L28), "Fiscal year conventions" (memory.md L14)
- NOT: "TMW profit drivers are ...", "UTP leading indicator is ..." ← goes to lake

---

## Governance

- **Tier 1** (Tier 1 source file & page): FS, MD&A, One Report — enters thesis directly
- **Tier 2** (Company unaudited): Oppday, AGM, company visit — Tier 2 label in tables
- **Tier 3** (External): CIPA, MOC, OIE, MPI, broker, guru — leading indicator + context only, never table figures

Validation: Every Q, compare Tier 3 leading indicator against Tier 1 FS to verify backtest still holds.

---

## Troubleshooting

| Issue | Root cause | Fix |
|---|---|---|
| Script cannot find data | Lake folder not created | Create: `D:\data_lake\TH\<T>\references\leading-indices\<category>\<source>\` |
| Output .md missing | Script not in preflight allowed list | Add line to `preflight.py` L390–391 |
| Tier 3 data not in report | Narrative writer didn't read leading_<source>.md | Check Mode 1–2 render reads from report folder |

---

**Last updated**: 2026-11-30
**Status**: Factory Phase 1 implementation (TMW CIPA ✓, UTP sector_paper ✓)
