# Building the Tableau Public dashboard

Tableau Public is already installed on your Mac. Build the dashboard after a full data load (with your own EIA key, since 2024-01-01), so the charts show real trends.

## 1. Connect the data

1. Open **Tableau Public** → *Connect* → **Text file** → choose `exports/fct_daily_demand.csv`.
2. Drag `dim_regions.csv` next to it. Tableau creates a **relationship** on `region_code`.
3. Add `fct_daily_generation_mix.csv` and `fct_hourly_demand.csv` the same way, each related to `dim_regions` on `region_code`.
4. Check the types: `date_local` and `period_local` must be dates (calendar icon). Click the icon to change one if needed.

## 2. Build five sheets

| Sheet | How to build it | What it shows |
|---|---|---|
| **KPI tiles** | Text marks: latest 30-day total demand, all-time peak, average MAPE, YoY change % | Headline numbers |
| **Demand trend** | `date_local` (continuous, by week) on Columns, `SUM(total_demand_mwh)` on Rows, `short_name` on Color | Demand over time, per region |
| **Year-over-year** | `date_local` (month) on Columns, `AVG(yoy_change_pct)` on Rows, bars colored by positive/negative | Is demand growing? |
| **Generation mix** | `date_local` (month) on Columns, `SUM(generation_mwh)` on Rows, `fuel_group` on Color, area chart | Gas vs nuclear vs renewables |
| **Forecast vs actual** | From the hourly table: `period_local` on Columns, `demand_mwh` and `forecast_mwh` as dual-axis lines (synchronize the axes) | How good Duke's forecast is |

Bonus sheet: a **heatmap** with `hour_local` on Columns, weekday of `date_local` on Rows and `AVG(demand_mwh)` as color. It shows when demand peaks.

## 3. Dashboard

1. *New Dashboard* → size **Automatic** (or 1200 × 900).
2. Title: "North Carolina Grid Demand Tracker". Subtitle: "Data: U.S. EIA Hourly Electric Grid Monitor · Updated daily".
3. Put the KPI tiles across the top, the trend chart big in the middle, and mix + forecast side by side at the bottom.
4. Add a **region filter** (`short_name`) and set it to *Apply to all worksheets using this data source*.
5. Keep colors consistent: one color per region, and one color per fuel group everywhere.

## 4. Publish

*File → Save to Tableau Public*. Copy the public link and paste it into:
- the `📊 Dashboard` line at the top of `README.md`
- your portfolio and CV project entry

## 5. Refreshing the published dashboard

Tableau Public can't pull CSVs from GitHub by itself. To update: `git pull` (gets the CSVs the daily job committed) → open the workbook → *Data → Refresh All Extracts* → *Save to Tableau Public*. About 2 minutes; doing it once a week is plenty.
