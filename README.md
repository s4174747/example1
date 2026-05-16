# V-Tracker — Part B: Infection Data

**Tech stack: Python · Flask · HTML · CSS only (zero JavaScript)**  
Charts generated server-side via **matplotlib** → embedded as base64 PNG.

---

## Pages

| Level | Route | Description |
|-------|-------|-------------|
| 1B | `/` or `/mission` | Mission statement + personas + team (from DB) |
| 2B | `/infection/burden` | Disease burden by income tier — table / bar chart / cross-tier comparison |
| 3B | `/infection/above-average` | Countries above global rate — table / multiplier chart / scatter chart |

---

## Setup

```bash
pip install flask matplotlib
python app.py          # → http://localhost:5051
```

---

## SQL Criteria (all 5 demonstrated)

| # | Criterion | Where |
|---|-----------|-------|
| 1 | Raw retrieval — `SELECT` explicit columns | `get_infection_types()`, `get_economies()`, team/persona query |
| 2 | Filtering — `WHERE` driven by user input | `/infection/burden` (disease, year, economy); `/infection/above-average` (disease, year, above-global filter) |
| 3 | Sorting — `ORDER BY` user-selected col + dir | Burden sort by rate/cases/country; Above-average sort by multiplier/rate/country |
| 4 | Aggregation — `AVG`, `SUM`, `COUNT`, `GROUP BY` | Cross-tier comparison, global rate calculation, low-income top-10 count |
| 5 | Joins — multi-table `JOIN` | InfectionData ⟶ Country ⟶ Economy ⟶ Region ⟶ CountryPopulation ⟶ Infection_Type (5-table joins) |

---

## Nielsen Heuristics Applied

| # | Heuristic | Implementation |
|---|-----------|----------------|
| 4 | Consistency | Shared nav/footer/breadcrumb on every page |
| 5 | Error Prevention | Whitelisted ORDER BY columns to prevent SQL injection |
| 6 | Visibility of System Status | Global rate anchor banner, active filter chips, breadcrumbs |
| 7 | Flexibility & Efficiency | Table / Chart / Scatter tabs; sort links on column headers |
| 8 | Aesthetic & Minimalist Design | Policy brief cards, clean tier comparison bar chart |
| 9 | Help Users Recover | Blank-slate with corrective suggestions when no data found |

---

## Project Structure

```
part_b/
├── app.py                        # Flask routes + SQL + matplotlib charts
├── immunisation.db               # WHO SQLite database
├── templates/
│   ├── base.html                 # Shared nav/footer (Nielsen #4)
│   ├── mission.html              # 1B
│   ├── burden.html               # 2B
│   ├── above_average.html        # 3B
│   └── partials/
│       └── pagination.html       # Reusable pagination (pure HTML links)
└── static/
    └── css/
        └── main.css              # All styles, zero JS dependencies
```
