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

## 5. Keeping the published dashboard up to date (automatic)

Tableau Public can't read files from GitHub, but it **can** re-read a Google Sheet every day. So the daily GitHub Actions job also copies the four CSVs into one Google Sheet (one tab per table, see `pipeline/sheets_export.py`), and the published dashboard reads that sheet.

How the dashboard was switched over (a one-time job, already done):

1. Open `tableau/grid_demand_tracker.twb` → *Data → New Data Source* → **Google Drive** → sign in → pick the sheet.
2. Build the same relationships as in step 1: `fct_daily_demand` → `dim_regions`, and from `dim_regions` to `fct_daily_generation_mix` and `fct_hourly_demand`, all on `region_code`.
3. *Data → Replace Data Source*: old CSV source → new Google source.
4. **Fix the red fields.** A field that exists in several tables gets the table name added. With CSVs that was `Date Local (Fct Daily Generation Mix.csv)`; with Google Sheets it is `Date Local (Fct!Daily!Generation!Mix.csv)`. Drag the new field onto every red pill. In calculated fields such as *Is Complete Month*, swap in the new name.
5. *File → Save to Tableau Public* with the **same name** (`grid_demand_tracker`), so the link stays the same. Tick **Keep this data in sync with Google Sheets**.

After that nobody has to do anything: GitHub refreshes the sheet at 12:00 UTC and Tableau Public re-reads it once a day. To force an update right away, open the viz on public.tableau.com while signed in and click **Request Update**.
