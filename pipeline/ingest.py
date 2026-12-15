"""Step 1 of the pipeline: pull data from the EIA API into Postgres.

Raw data lands in the `raw` schema exactly as EIA sends it (with clean
types). dbt then cleans and models it in step 2.

The load is *incremental*: on later runs we only ask for recent days, and
"upsert" them (insert new rows, update changed ones), because EIA revises
the last few days of data after first publishing it.
"""

from __future__ import annotations

import os
from datetime import date, timedelta

import psycopg

from eia_client import DATASETS, fetch_all

API_KEY = os.environ.get("EIA_API_KEY") or "DEMO_KEY"
REGIONS = [r.strip() for r in os.environ.get("REGIONS", "DUK,CPLE").split(",") if r.strip()]
START_DATE = os.environ.get("START_DATE", "2024-01-01")
REVISION_DAYS = 3  # re-pull this many recent days on every run
DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://grid:grid@localhost:5433/grid")

TABLES = {
    "region_hourly": ("eia_region_hourly", "timestamptz"),
    "fuel_daily": ("eia_fuel_daily", "date"),
}


def create_tables(conn: psycopg.Connection) -> None:
    conn.execute("create schema if not exists raw")
    for table, period_type in TABLES.values():
        conn.execute(
            f"""
            create table if not exists raw.{table} (
                period          {period_type} not null,
                respondent      text not null,
                respondent_name text,
                category        text not null,
                category_name   text,
                value           numeric,
                value_units     text,
                loaded_at       timestamptz not null default now(),
                primary key (period, respondent, category)
            )
            """
        )


def start_for(conn: psycopg.Connection, table: str) -> str:
    """First run: START_DATE. Later runs: latest loaded day minus a few days."""
    latest = conn.execute(f"select max(period)::date from raw.{table}").fetchone()[0]
    if latest is None:
        return START_DATE
    return max(date.fromisoformat(START_DATE), latest - timedelta(days=REVISION_DAYS)).isoformat()


def upsert(conn: psycopg.Connection, table: str, rows: list[dict]) -> None:
    with conn.cursor() as cur:
        cur.executemany(
            f"""
            insert into raw.{table}
                (period, respondent, respondent_name, category, category_name, value, value_units)
            values
                (%(period)s, %(respondent)s, %(respondent_name)s, %(category)s,
                 %(category_name)s, %(value)s, %(value_units)s)
            on conflict (period, respondent, category) do update set
                value = excluded.value,
                respondent_name = excluded.respondent_name,
                category_name = excluded.category_name,
                loaded_at = now()
            """,
            rows,
        )


def main() -> None:
    if API_KEY == "DEMO_KEY":
        print("No EIA_API_KEY set: using DEMO_KEY (only ~10 requests/hour).")
    with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
        create_tables(conn)
        for dataset in DATASETS:
            table, _ = TABLES[dataset]
            start = start_for(conn, table)
            # Hourly data wants 'YYYY-MM-DDTHH'; daily data wants 'YYYY-MM-DD'.
            api_start = f"{start}T00" if DATASETS[dataset]["frequency"] == "hourly" else start
            print(f"{dataset}: loading {','.join(REGIONS)} from {start}")
            total = 0
            for page in fetch_all(dataset, API_KEY, REGIONS, api_start):
                with conn.transaction():
                    upsert(conn, table, page)
                total += len(page)
                print(f"  ...{total:,} rows")
            print(f"{dataset}: done, {total:,} rows upserted into raw.{table}")


if __name__ == "__main__":
    main()
