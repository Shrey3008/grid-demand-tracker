# Learn this project step by step

This guide explains every piece in plain English, so you can explain it in an interview. Do one part per day, and run the commands yourself.

---

## Day 1: the big picture

A **data pipeline** moves data from where it is created to where people use it, and cleans it along the way. This one has three stages, a pattern called **ELT** (Extract, Load, Transform):

1. **Extract + Load:** Python downloads data from the EIA website and saves it into a database as-is (`raw` schema).
2. **Transform:** dbt runs SQL that turns the raw rows into clean tables made for analysis (`analytics_marts` schema).
3. **Serve:** the clean tables are exported to CSV, and Tableau turns them into charts.

**Interview line:** "I built an ELT pipeline: Python loads hourly grid data from the EIA API into Postgres, dbt models and tests it, and Tableau shows it. It all runs in Docker and refreshes daily through GitHub Actions."

## Day 2: Docker

**Problem Docker solves:** "It works on my machine." A Docker **image** is a frozen box holding a program plus everything it needs (Python version, libraries). A **container** is a running copy of an image.

- [`pipeline/Dockerfile`](../pipeline/Dockerfile) is the recipe for the Python image: start from `python:3.12-slim`, install `requirements.txt`, copy the code.
- [`dbt/Dockerfile`](../dbt/Dockerfile) does the same for dbt. (dbt's official image doesn't run on Apple Silicon Macs, so we build our own.)
- [`docker-compose.yml`](../docker-compose.yml) runs **several containers together**: the database, ingest, dbt and export. `depends_on` makes each step wait for the one before it.
- A **volume** (`pgdata`) is where Postgres keeps its files, so data survives when the container stops.

Try it:
```bash
docker compose ps          # what is running?
docker compose logs db     # the database's log
make psql                  # open a SQL prompt inside the db container
```

**Interview question:** *What's the difference between an image and a container?* An image is the template; a container is a running instance of it. You can run many containers from one image (this project runs `ingest` and `export` from the same image).

## Day 3: the API and Python ingest

Open [`pipeline/eia_client.py`](../pipeline/eia_client.py).

- An **API** is a URL that returns data instead of a web page. Paste this into your browser:
  `https://api.eia.gov/v2/electricity/rto/region-data/data/?api_key=DEMO_KEY&frequency=hourly&data[0]=value&facets[respondent][]=DUK&length=5`
- The API returns at most 5,000 rows per request, so `fetch_all` asks for page after page (**pagination**) using `offset`.
- If the API says "too many requests" (HTTP 429), the code waits longer each time and retries (**exponential backoff**).

Then open [`pipeline/ingest.py`](../pipeline/ingest.py).

- **Incremental load:** the first run loads from `START_DATE`. Later runs check the newest date already in the database and only re-pull the last 3 days.
- **Upsert:** `insert ... on conflict do update`. A new row gets inserted; a row that already exists (same hour, region, metric) gets updated. Running it twice never creates duplicates. This is called being **idempotent**.

## Day 4: dbt

dbt lets you write each transformation as a `select` statement in its own file. dbt figures out the order and creates the tables.

- **Staging models** ([`models/staging`](../dbt/models/staging)): rename columns and fix types. One staging model per source table. Built as **views** (saved queries).
- **Mart models** ([`models/marts`](../dbt/models/marts)): the tables people analyze. Built as **tables**.
- `{{ ref('stg_eia__region_hourly') }}` points to another model. That's how dbt knows the build order (its **lineage graph**).
- `fct_hourly_demand.sql` **pivots** the data: the raw table has one row per metric (D, DF, NG, TI); the mart has one row per hour with a column for each metric.
- `fct_daily_demand.sql` uses a **self-join** to compare each day with the same weekday 364 days earlier (year-over-year).
- `fct_daily_generation_mix.sql` uses a **window function** (`sum(...) over (partition by ...)`) to get each fuel's share of the day's total.

**Data tests** in `_marts.yml` and `tests/`: `unique`, `not_null`, `accepted_values`, `relationships`, plus custom SQL tests. `dbt build` runs models and tests together, so bad data stops the pipeline before it reaches the dashboard.

Try it:
```bash
docker compose run --rm --no-deps dbt build --profiles-dir .
docker compose run --rm --no-deps dbt docs generate --profiles-dir .
```

## Day 5: GitHub Actions

[`.github/workflows/refresh.yml`](../.github/workflows/refresh.yml) is a recipe GitHub runs on its own computers every day at 7 AM Eastern:

1. check out the code and run `make run` (ingest → dbt → export),
2. commit the new CSVs,
3. log in to Google and copy the CSVs into a Google Sheet ([`pipeline/sheets_export.py`](../pipeline/sheets_export.py)), one tab per table.

The EIA API key is stored as a GitHub **secret**, never in the code. The `.env` file is in `.gitignore` for the same reason.

**How does GitHub log in to Google without a password or key file?** This is called **Workload Identity Federation**. Think of it like a hotel key card:

- GitHub gives each run a signed, short-lived ID card (an **OIDC token**) that says "I am a run of the repo `Shrey3008/grid-demand-tracker`".
- Google Cloud has been told once: "trust ID cards from GitHub, but only for that repo" (a *workload identity pool* and *provider*).
- Google checks the card and hands back a login for the robot account `grid-sheets-writer` that works for one hour.
- The Google Sheet is shared with that robot account as Editor, so it can write the data.

Nothing secret is stored, so nothing can leak. Google often blocks downloadable key files for this reason, and it happened in this project. The `google-github-actions/auth` step does the swap; `permissions: id-token: write` in the workflow is what allows the run to ask GitHub for the ID card.

Interview line: *"The daily job authenticates to Google with keyless Workload Identity Federation: GitHub's OIDC token is exchanged for short-lived credentials scoped to one repo, so there are no long-lived service account keys."*

One more lesson from this project: the EIA API sometimes answers slowly or with a 504 error. [`eia_client.py`](../pipeline/eia_client.py) waits and **retries** (5 s, 10 s, 20 s, …) instead of failing the whole run.

## Day 6–7: Tableau

See [TABLEAU.md](TABLEAU.md) for how the charts were built.

How the live dashboard stays fresh: the published workbook reads the **Google Sheet**, not the CSV files. On public.tableau.com the viz has **"Keep this data in sync"** turned on, so Tableau re-reads the sheet about once a day. The daily GitHub job fills the sheet in the morning, so the dashboard updates by itself and nobody needs to open Tableau.

Why not connect Tableau straight to the CSVs or to Postgres? Tableau Public (the free version) can't refresh from either one. A Google Sheet is the only source it refreshes on its own.

## Words to know

| Term | Meaning |
|---|---|
| MW / MWh | Megawatt (power at a moment) / megawatt-hour (energy over an hour). For hourly data they're the same number. |
| Balancing authority | The operator that keeps supply = demand in one grid region (e.g. Duke Energy Carolinas). |
| Day-ahead forecast | The utility's prediction, made the day before, of each hour's demand. |
| MAPE | Mean Absolute Percentage Error: the average size of the forecast miss, as a %. Lower is better. |
| Interchange | Power sent to (or received from) neighbouring regions. |
