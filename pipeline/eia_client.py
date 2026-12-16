"""Small client for the EIA Open Data API (v2).

EIA = U.S. Energy Information Administration. Its "Hourly Electric Grid
Monitor" (Form EIA-930) publishes demand, forecasts and generation for every
U.S. grid operator. Docs: https://www.eia.gov/opendata/

The functions that build requests and parse rows are "pure" (no network), so
they are easy to unit test. Only `fetch_all` talks to the internet.
"""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Iterator

import requests

BASE_URL = "https://api.eia.gov/v2"
PAGE_SIZE = 5000  # the API returns at most 5,000 rows per JSON request

# Two datasets we load. Each entry says which API route to call, how often
# the data is measured, and which columns make a row unique.
DATASETS = {
    "region_hourly": {
        "route": "electricity/rto/region-data/data/",
        "frequency": "hourly",  # timestamps are in UTC
        "category_field": "type",  # D, DF, NG, TI
    },
    "fuel_daily": {
        "route": "electricity/rto/daily-fuel-type-data/data/",
        "frequency": "daily",  # one row per local (Eastern) day
        "category_field": "fueltype",  # NG, NUC, SUN, COL, ...
        "extra_facets": {"timezone": ["Eastern"]},
    },
}


def build_params(
    dataset: str,
    api_key: str,
    regions: list[str],
    start: str,
    offset: int = 0,
) -> list[tuple[str, str]]:
    """Return the query-string parameters for one page of one dataset.

    A list of tuples (not a dict) because the API repeats keys such as
    facets[respondent][] once per region.
    """
    cfg = DATASETS[dataset]
    params: list[tuple[str, str]] = [
        ("api_key", api_key),
        ("frequency", cfg["frequency"]),
        ("data[0]", "value"),
        ("start", start),
        ("offset", str(offset)),
        ("length", str(PAGE_SIZE)),
        # A fixed sort order keeps pages stable while we page through them.
        ("sort[0][column]", "period"),
        ("sort[0][direction]", "asc"),
        ("sort[1][column]", "respondent"),
        ("sort[1][direction]", "asc"),
        ("sort[2][column]", cfg["category_field"]),
        ("sort[2][direction]", "asc"),
    ]
    for region in regions:
        params.append(("facets[respondent][]", region))
    for facet, values in cfg.get("extra_facets", {}).items():
        for value in values:
            params.append((f"facets[{facet}][]", value))
    return params


def parse_period(period: str, frequency: str) -> datetime:
    """Turn EIA's period text into a Python datetime.

    hourly -> '2026-12-14T05' (UTC hour)  -> timezone-aware UTC datetime
    daily  -> '2026-12-14'    (local day) -> naive datetime at midnight
    """
    if frequency == "hourly":
        return datetime.strptime(period, "%Y-%m-%dT%H").replace(tzinfo=timezone.utc)
    return datetime.strptime(period, "%Y-%m-%d")


def to_number(value) -> float | None:
    """EIA sends numbers as strings and sometimes sends null or ''."""
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def parse_rows(dataset: str, rows: list[dict]) -> list[dict]:
    """Keep only the fields we need, with clean types."""
    cfg = DATASETS[dataset]
    category = cfg["category_field"]
    parsed = []
    for row in rows:
        parsed.append(
            {
                "period": parse_period(row["period"], cfg["frequency"]),
                "respondent": row["respondent"],
                "respondent_name": row.get("respondent-name"),
                "category": row[category],
                "category_name": row.get("type-name"),
                "value": to_number(row.get("value")),
                "value_units": row.get("value-units"),
            }
        )
    return parsed


def fetch_all(
    dataset: str,
    api_key: str,
    regions: list[str],
    start: str,
    session: requests.Session | None = None,
    max_retries: int = 5,
) -> Iterator[list[dict]]:
    """Yield parsed pages of rows until the API has no more data."""
    session = session or requests.Session()
    url = f"{BASE_URL}/{DATASETS[dataset]['route']}"
    offset = 0
    while True:
        params = build_params(dataset, api_key, regions, start, offset)
        for attempt in range(max_retries):
            wait = 2**attempt * 5
            try:
                resp = session.get(url, params=params, timeout=60)
            except (requests.Timeout, requests.ConnectionError) as err:
                # EIA sometimes takes over a minute to answer: wait and retry.
                print(f"  EIA did not answer ({type(err).__name__}); retrying in {wait}s")
                time.sleep(wait)
                continue
            # 429 = too many requests, 5xx = server trouble: wait and retry.
            if resp.status_code == 429 or resp.status_code >= 500:
                print(f"  EIA returned {resp.status_code}; retrying in {wait}s")
                time.sleep(wait)
                continue
            resp.raise_for_status()
            break
        else:
            raise RuntimeError(f"EIA API kept failing after {max_retries} tries")

        body = resp.json()["response"]
        rows = body.get("data", [])
        if not rows:
            return
        yield parse_rows(dataset, rows)
        offset += len(rows)
        if offset >= int(body.get("total", 0)):
            return
