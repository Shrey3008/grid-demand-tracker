"""Step 3 of the pipeline: export the finished tables to CSV for Tableau.

Tableau Public (the free version) cannot connect to a Postgres database,
so the pipeline writes the final "mart" tables to CSV files in exports/.
Tableau Public reads those files.
"""

from __future__ import annotations

import os
from pathlib import Path

import psycopg

DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://grid:grid@localhost:5433/grid")
EXPORT_DIR = Path(os.environ.get("EXPORT_DIR", "exports"))
MART_SCHEMA = "analytics_marts"
# Daily tables keep full history (small). The hourly table keeps only the
# last 90 days so the CSV stays small enough to commit to GitHub every day.
TABLES = {
    "fct_hourly_demand": "where period_utc >= now() - interval '90 days'",
    "fct_daily_demand": "",
    "fct_daily_generation_mix": "",
    "dim_regions": "",
}


def main() -> None:
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    with psycopg.connect(DATABASE_URL) as conn, conn.cursor() as cur:
        for table, where in TABLES.items():
            path = EXPORT_DIR / f"{table}.csv"
            query = f"select * from {MART_SCHEMA}.{table} {where} order by 1"
            sql = f"copy ({query}) to stdout with csv header"
            with path.open("wb") as f, cur.copy(sql) as copy:
                for chunk in copy:
                    f.write(chunk)
            rows = cur.execute(f"select count(*) from ({query}) as q").fetchone()[0]
            print(f"wrote {path} ({rows:,} rows)")


if __name__ == "__main__":
    main()
