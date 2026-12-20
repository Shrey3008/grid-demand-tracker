# Grid Demand Tracker ⚡

**How fast is electricity demand growing in North Carolina, what's generating it, and how accurate are the utility's own forecasts?**

AI data centers, new factories and population growth are pushing up U.S. power demand faster than it has grown in decades. This project tracks it for the two Duke Energy grid regions that serve North Carolina, using public hourly data from the U.S. Energy Information Administration (EIA).

It is a small but complete data pipeline: **Python → Postgres → dbt → Google Sheets → Tableau**, packaged with **Docker Compose** and refreshed every day by **GitHub Actions**, so the live dashboard updates itself.

> 📊 **Live dashboard:** [NC Grid Demand Tracker on Tableau Public](https://public.tableau.com/app/profile/shrey.patel8668/viz/grid_demand_tracker/NCGridDemandTracker) · workbook: [`tableau/grid_demand_tracker.twb`](tableau/grid_demand_tracker.twb)

[![NC Grid Demand Tracker dashboard](docs/img/dashboard.jpg)](https://public.tableau.com/app/profile/shrey.patel8668/viz/grid_demand_tracker/NCGridDemandTracker)

The dashboard has five views:

| View | Question it answers |
|---|---|
| **Key Numbers** | All-time peak, average daily demand, demand growth this year vs the same days last year, and average forecast error, per region |
| **Demand Trend** | Weekly demand since 2024: summer and winter peaks, rising year over year (partial weeks excluded with a calculated field) |
| **Generation Mix** | Monthly generation by fuel group: steady nuclear base load, seasonal gas swings, small renewable share |
| **Forecast Accuracy** | Monthly average error of Duke's day-ahead forecast (MAPE) |
| **Peak Hours** | Heatmap of average demand by weekday and hour, both regions combined (last 90 days) |

## What the data shows (Jan 2024 – Dec 2026)

- **Demand is growing every year.** Comparing the same Jan 1 – Dec 14 window, combined demand in the two Duke regions rose from 161.6 TWh (2024) to 164.9 TWh (2025, +2.0%) to 168.0 TWh (2026, +1.9%).
- **Both regions set all-time peaks in 2026:** 22,348 MW for Duke Energy Carolinas (Aug 17, 5 PM) and 14,329 MW for Duke Energy Progress East (Jan 31, 9 PM, a winter cold snap).
- **Nuclear is the backbone:** about 52% of Duke Carolinas' and 45% of Duke Progress East's 2026 generation. Gas and coal make up most of the rest.
- **Duke's day-ahead forecasts are good:** they're off by about 2.5–4% per hour on average (MAPE).

---

## Architecture

```mermaid
flowchart LR
    A[EIA Open Data API<br/>hourly grid data] -->|Python ingest<br/>incremental upsert| B[(Postgres<br/>raw schema)]
    B -->|dbt models<br/>+ 18 data tests| C[(Postgres<br/>analytics_marts)]
    C -->|Python export| D[CSV files<br/>exports/]
    D -->|Python + keyless<br/>Google login| G[Google Sheet<br/>one tab per table]
    G -->|daily sync| E[Tableau Public<br/>dashboard]
    F[GitHub Actions<br/>daily 7 AM ET] -.runs.-> A
```

Everything runs in four Docker containers defined in [`docker-compose.yml`](docker-compose.yml):

| Step | Container | What it does |
|---|---|---|
| 1 | `db` | Postgres 16 database. Data lives in a Docker volume, so it survives restarts. |
| 2 | `ingest` | [`pipeline/ingest.py`](pipeline/ingest.py) calls the EIA API page by page and **upserts** rows into `raw` tables. Later runs re-pull only the last 3 days, because EIA revises recent data. |
| 3 | `dbt` | [`dbt/models`](dbt/models) clean the raw data (staging views) and build analysis tables (marts). dbt **data tests** check for duplicates, missing keys, invalid categories and impossible values. |
| 4 | `export` | [`pipeline/export.py`](pipeline/export.py) writes the mart tables to [`exports/`](exports) as CSV. |

In GitHub Actions one more step runs after these: [`pipeline/sheets_export.py`](pipeline/sheets_export.py) copies each CSV into its own tab of a Google Sheet, which the Tableau Public dashboard reads.

## Data model

| Table | Grain | Key columns |
|---|---|---|
| `fct_hourly_demand` | region × hour | actual demand, Duke's day-ahead forecast, forecast error %, net generation, interchange |
| `fct_daily_demand` | region × day | total and peak demand, forecast accuracy (MAPE), year-over-year change |
| `fct_daily_generation_mix` | region × day × fuel | MWh by fuel (gas, nuclear, solar, coal…), share of the day's generation, fuel group |
| `dim_regions` | region | name and area served (from a dbt seed) |

**Regions:** `DUK` = Duke Energy Carolinas (Charlotte, Greensboro, Durham), `CPLE` = Duke Energy Progress East (Raleigh, eastern NC).

## Run it yourself

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/) and a free [EIA API key](https://www.eia.gov/opendata/register.php).

```bash
git clone https://github.com/Shrey3008/grid-demand-tracker.git
cd grid-demand-tracker
cp .env.example .env        # then paste your EIA key into .env
make run                    # ingest -> dbt build -> export
```

The first run loads everything since `START_DATE` (default 2024-01-01) and takes a few minutes. Later runs take seconds.

Other commands: `make test` (Python unit tests), `make psql` (SQL prompt on the database), `make down` (stop), `make reset` (delete the database).

## Automation

- [`ci.yml`](.github/workflows/ci.yml): on every push, runs the unit tests and builds the Docker images.
- [`refresh.yml`](.github/workflows/refresh.yml): every day at 7 AM Eastern, runs the full pipeline in Docker, commits updated CSVs to `exports/`, and copies them into the Google Sheet. Tableau Public re-reads that sheet about once a day, so the published dashboard stays current with no manual step.
- **No Google key file anywhere.** The workflow logs in to Google with **Workload Identity Federation**: GitHub gives the job a short-lived token that proves "I am a run of `Shrey3008/grid-demand-tracker`", and Google trades it for a one-hour login as the `grid-sheets-writer` service account. Nothing long-lived can leak, and only this repository is trusted.

## Design notes

- **Why a Google Sheet between the CSVs and Tableau?** Tableau Public (the free version) can't connect to Postgres, and it can't re-read CSV files on its own. The one source it refreshes by itself is a Google Sheet ("Keep this data in sync"). So the daily job exports the final tables to CSV (kept in git as a readable history) and copies them into a sheet, one tab per table, named like the CSV files so the workbook kept its relationships. The tables are small (about 23,000 rows in all), well within Google Sheets' limits.
- **Why upsert instead of insert?** EIA publishes data within hours and then corrects it. Re-pulling the last 3 days and updating changed rows keeps the data correct without reloading everything.
- **Bad readings:** EIA-930 data sometimes has zero or missing demand for an hour. These hours are flagged (`is_missing_demand`) and left out of daily totals instead of being silently deleted.
- **Missing values in disguise:** in Jan–Feb 2026, EIA published a forecast of **0** for hundreds of Duke Progress East hours. Counted as real forecasts, they made 2026 accuracy look 2.5× worse than it was (9.3% vs 3.8% MAPE). The model now treats a zero forecast as missing, and a dbt warning test (`warn_zero_forecasts_from_source`) reports how many such hours exist on every run (504 today).
- **Storage is not generation:** from March 2025 EIA reports Duke's pumped-storage hydro and batteries as their own fuel types. Their net output is usually negative (pumping water uphill uses more power than it later returns), which pulled the stacked "Other" area below zero. They now have their own `Storage` group, negative values never count toward daily shares, and the generation-mix chart leaves storage out.
- **Time zones:** hourly data arrives in UTC and is converted to Eastern time for daily totals, so a "day" matches what people in North Carolina experience.

## Tech stack

Python 3.12 (requests, psycopg, gspread, pytest) · PostgreSQL 16 · dbt Core 1.8 · Docker Compose · GitHub Actions · Google Sheets API + Workload Identity Federation · Tableau Public

## Data source

U.S. Energy Information Administration, [Hourly Electric Grid Monitor (Form EIA-930)](https://www.eia.gov/electricity/gridmonitor/), via the [EIA Open Data API v2](https://www.eia.gov/opendata/). Public domain.
