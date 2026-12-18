# EV Charging Demand and Grid Bottleneck Finder

# EV Charging Demand and Grid Bottleneck Finder

<!-- badge:start -->
[![CI](https://github.com/Nahian1504/ev-charging-gap-finder/actions/workflows/ci.yml/badge.svg)](https://github.com/Nahian1504/ev-charging-gap-finder/actions/workflows/ci.yml)
<!-- badge:end -->
![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-data%20cleaning-150458?logo=pandas&logoColor=white)
![SQL](https://img.shields.io/badge/SQL-SQLite%20%7C%20PostgreSQL-336791)
![Excel](https://img.shields.io/badge/Excel-revenue%20model-217346)
![Tableau](https://img.shields.io/badge/Tableau-Public%20dashboard-E97627)

**Where should the next public EV charging stations in Washington State go?**

This project matches **304,884 registered electric vehicles** with **9,218 public charging ports** to find the ZIP codes where EVs most outnumber chargers. It then estimates what a new station there could earn and how much extra load it would put on the local utility.

## Dashboard

<!-- dashboard:start -->
**[Open the interactive dashboard on Tableau Public](https://public.tableau.com/app/profile/nahian.tasnim2112/viz/EVChargerDesertsWashington/ChargerDeserts)**

[![Dashboard screenshot](assets/dashboard.png)](https://public.tableau.com/app/profile/nahian.tasnim2112/viz/EVChargerDesertsWashington/ChargerDeserts)
<!-- dashboard:end -->

Pick a county in the dropdown to update the KPIs, map and charts.

## Key findings

<!-- results:start -->
- Washington averages **33.1 EVs per public charging port** (304,884 EVs, 9,218 ports).
- **76 ZIP codes are real charger deserts**: they have too few ports both inside the ZIP and within 5 miles of it.
- The top 10 ZIPs hold **34,307 EVs (11% of the state)** but only **148 ports (1.6%)**. They would need about **890 more ports** to reach the state average.
- The worst ratio is in **Maple Valley (98038)**: 641 EVs per port, about 19 times the state average.
- The gaps cluster in **suburban neighborhoods north and east of Seattle**. Sammamish alone has two top-10 ZIPs (98074 and 98075), together short of about 180 ports.
- Closing every gap would add about **51 MW of peak demand**. **Puget Sound Energy** would carry about 72% of it (36.8 MW).

| Rank | ZIP | Area | County | EVs | Public ports | EVs per port | Ports missing |
|---:|---|---|---|---:|---:|---:|---:|
| 1 | 98012 | Bothell / Mill Creek | Snohomish | 5,755 | 33 | 174 | 141 |
| 2 | 98115 | Northeast Seattle | King | 4,200 | 9 | 467 | 118 |
| 3 | 98074 | Sammamish | King | 3,858 | 18 | 214 | 99 |
| 4 | 98059 | Renton | King | 3,199 | 10 | 320 | 87 |
| 5 | 98075 | Sammamish | King | 3,264 | 16 | 204 | 83 |
| 6 | 98053 | Redmond | King | 2,696 | 6 | 449 | 76 |
| 7 | 98021 | Bothell | Snohomish | 3,281 | 24 | 137 | 75 |
| 8 | 98038 | Maple Valley | King | 2,563 | 4 | 641 | 74 |
| 9 | 98117 | Ballard, Seattle | King | 2,832 | 13 | 218 | 73 |
| 10 | 98110 | Bainbridge Island | Kitsap | 2,659 | 15 | 177 | 65 |
<!-- results:end -->

## Recommendations

1. **Start with Bothell (98012) and Northeast Seattle (98115).** They have the largest shortfalls, and 98115 has only 9 ports for 4,200 EVs.
2. **Treat Sammamish as one market.** Its two neighboring ZIPs could share one well-placed fast-charging hub.
3. **Talk to Puget Sound Energy early.** Most of the added load falls in its territory, and grid upgrades can take longer than building the station.
4. **Check home charging before investing.** Many of these suburbs have single-family homes with garages, so drivers may need public chargers less than the ratio suggests. Areas with many apartments, such as Ballard (98117), are the safer bets.

## How it works

```mermaid
flowchart LR
    A[WA vehicle registrations] --> D[Python: clean ZIPs, filter, check coordinates]
    B[DOE charging stations] --> D
    C[Census ZIP centers] --> D
    D --> E[(SQL: join, ratios, ranking)]
    E --> F[Excel: revenue and utilization]
    E --> G[Tableau: interactive dashboard]
```

| Step | Tool | What happens |
|---|---|---|
| 1 | Python (pandas) | Downloads the data, standardizes ZIP codes, keeps open public chargers, and removes duplicates, out-of-state records and bad coordinates |
| 2 | SQL | Counts EVs and ports per ZIP, calculates EVs per port and the port gap, applies the 5-mile check, and ranks the priority ZIPs |
| 3 | Excel | Models daily revenue, utilization and payback for the top 10 ZIPs, with Low, Base and High scenarios |
| 4 | Tableau Public | Maps the charger deserts, with a county filter and KPI cards |

**Data cleaning in numbers**

| | Raw | After cleaning |
|---|---:|---:|
| EV registrations | 305,661 | 304,884 (Washington addresses only) |
| Charging stations | 3,587 | 3,267 (open, public, valid Washington ZIP) |

## Method

- **Ports, not stations.** One station can have 1 port or 40, so the ratio counts Level 2 and DC fast ports.
- **Port gap.** The ports a ZIP would need to match the state average, minus the ports it has. Unlike a plain ratio, this still works for ZIPs with no chargers, and it favors places with many EVs.
- **Aggregate before joining.** EVs and ports are counted per ZIP first, then joined. Joining raw vehicles to raw stations would multiply rows and inflate both counts.
- **5-mile check.** ZIP lines are arbitrary. A ZIP counts as a real gap only if it is also short of ports across the surrounding 5 miles.
- **Minimum size.** ZIPs with fewer than 500 EVs are not ranked, because their ratios swing on a handful of cars.
- **Grid view.** Estimates the extra peak load per utility if every priority gap were filled, using today's mix of Level 2 and DC fast ports.

## Excel model

`outputs/charging_revenue_model.xlsx` has live formulas, so every number updates when an input changes.

- **Top 10 Model:** public charging demand, potential revenue, utilization and payback per ZIP
- **Assumptions:** every input with its source, and a Low / Base / High switch
- **All ZIPs:** the full ranked list, with filters

Base inputs from published sources: a DC fast price of $0.54/kWh and 15.9% average utilization (Paren, Q3 2026), and an electricity cost of 11.83¢/kWh (EIA, Washington commercial, January to September 2026). The other inputs are planning assumptions and are labeled that way.

## Run it yourself

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt

python run_pipeline.py           # downloads the real data and builds every output
python run_pipeline.py --sample  # quick run on a small made-up dataset, no internet needed
pytest                           # runs the tests
```

Optional: get a free API key at [developer.nlr.gov/signup](https://developer.nlr.gov/signup/) and save it in a `.env` file as `AFDC_API_KEY=your-key`. The file is in `.gitignore`. Without a key, the shared `DEMO_KEY` is used.

GitHub Actions runs the code style check, the tests and the full sample pipeline on every push.

## Project structure

```
ev_gap/            Python package: download, clean, database, revenue, Excel, exports
sql/               Schema, analysis views and business questions
tests/             Unit and end-to-end tests
data/sample/       Small made-up dataset for tests and CI
outputs/           Excel model and Tableau CSV files
assets/            Dashboard screenshot
docs/              GitHub Pages site with the live dashboard
run_pipeline.py    Runs everything
```

## Limitations

- Registrations show where EVs are kept, not where they are driven. Highway and workplace charging demand is not captured.
- No charger usage data is public, so revenue and utilization are modeled from the inputs on the Excel `Assumptions` sheet.
- The grid view estimates added demand. It does not measure spare capacity on local circuits, which only the utility can confirm.
- Where several utilities serve an area, vehicles are assigned to the first local utility listed.

## Next steps

- Add apartment share from Census data, to separate drivers who can charge at home from those who can't
- Add highway traffic counts to capture through-travel demand
- Repeat the analysis for another state with ZIP-level registration data
- Compare with utility hosting-capacity maps where they are published

## Data sources

- [Electric Vehicle Population Data](https://data.wa.gov/d/f6w7-q2d2), Washington State Department of Licensing (ODbL license)
- [Alternative Fueling Station Locator](https://afdc.energy.gov/stations), U.S. Department of Energy
- [ZIP Code Tabulation Area Gazetteer, 2020](https://www.census.gov/geographies/reference-files/2020/geo/gazetter-file.html), U.S. Census Bureau

Data downloaded in December 2026. Code is under the [MIT License](LICENSE).