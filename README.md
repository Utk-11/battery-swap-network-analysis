# Battery-Swap Network Analysis (SQL, Excel, Python)

This is an operations analysis of a 24-station battery-swapping network for electric two- and three-wheelers in Delhi NCR, covering one quarter (Jul–Sep 2026). It answers the questions an operations team asks every week:

- Where are we losing swaps?
- When do we lose them?
- What does that cost us?
- What should we change first?

**The data is synthetic.** A Python simulation generates it, and no real company's data is used. Each swap request was served, served after a wait, or lost to a stock-out because no charged battery was free within 20 minutes.

**Read the [one-page memo](memo.md) for the findings and recommendations.**

## Headline results

| | |
|---|---|
| Swap requests in the quarter | 221,210 |
| Lost to stock-outs | 13,482 (6.1%), worth Rs 14.7 lakh |
| Share of stock-outs at the 2 worst stations | 48.7% |
| Share of stock-outs between 17:00 and 21:00 | 60.7% |
| 60-day retention of new drivers: no early stock-outs vs 2 or more | 83.7% vs 45.9% |
| What-if: move 30 batteries from 5 quiet stations to the 5 busiest | stock-outs −28.8%, revenue +Rs 17.3 lakh in the quarter |

## How it works

```
generate_data.py  ->  data/*.csv + data/swap_network.db (SQLite)
                         |
sql/01-09 *.sql   ->  run_queries.py  ->  results/*.csv
                         |
build_excel.py    ->  excel/swap_network_dashboard.xlsx  (formulas on top of the SQL export)
                         |
memo.md              one-page findings and recommendations
```

**The simulation, in brief.**
- There are 24 stations in 6 zones; four of them open during the quarter.
- E-rickshaw drivers swap mostly in the morning and evening, and two-wheeler delivery riders around lunch and dinner.
- A returned battery takes 2 hours to recharge.
- Drivers who hit stock-outs are more likely to stop using the network.

## Run it

You need Python 3, which comes with macOS's command-line tools. No extra packages are needed, except `openpyxl` for rebuilding the Excel file.

```sh
python3 generate_data.py --what-if   # about 10 s: builds the data, the database and the what-if
python3 run_queries.py               # runs all 9 queries, prints them, saves results/*.csv
sqlite3 -header -column data/swap_network.db < sql/02_station_utilisation.sql   # one query
pip3 install openpyxl && python3 build_excel.py                                 # optional
```

## The SQL

| File | Business question | SQL used |
|---|---|---|
| `01_network_overview.sql` | Demand, served, lost and revenue by month | `GROUP BY`, `CASE` inside `SUM` |
| `02_station_utilisation.sql` | Which stations are over- or under-used? | CTEs, `JOIN`, `CROSS JOIN`, `RANK()` |
| `03_peak_hours.sql` | When do stock-outs happen? | Grouping by an extracted hour |
| `04_stockout_concentration.sql` | How concentrated are the losses? | `ROW_NUMBER()`, running `SUM() OVER` |
| `05_zone_demand_vs_capacity.sql` | Does any zone lack capacity? | Two CTEs joined, date maths |
| `06_driver_retention.sql` | Do stock-outs drive drivers away? | `LEFT JOIN`, cohort buckets |
| `07_unit_economics.sql` | Is each station profitable, and where is breakeven? | Station P&L built with CTEs |
| `08_rebalancing_candidates.sql` | Which stations should give or receive batteries? | `RANK()`, `CASE` tagging |
| `09_station_day_export.sql` | Station-day table for Excel | Export |

## The Excel dashboard

`excel/swap_network_dashboard.xlsx` has these sheets:

- **Dashboard:** headline numbers and three charts.
- **Stations:** utilisation, stock-out rate, revenue and a suggested action for each station.
- **Sep P&L:** contribution and breakeven swaps per day for each station.
- **Zones:** the same numbers by zone.
- **Hours, Retention and What-if:** the results of those queries and of the what-if run.
- **Assumptions:** prices, costs and thresholds. Change a blue input and every sheet updates.

Apart from the exported data, every number is a formula (`SUMIFS`, `COUNTIFS`, `LARGE`, `IF`): 607 in all, with no errors.

## Limitations

- The data is synthetic, and prices and costs are assumptions listed in `Assumptions`.
- The model uses one battery type for both vehicle types, and a fixed 2-hour charge time.
- Battery health and the cost of moving batteries between stations are not modelled.
- The what-if result comes from re-running the simulation, not from a real trial.
