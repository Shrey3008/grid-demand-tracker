"""Step 4 (optional): copy the exported CSVs into a Google Sheet.

Why: Tableau Public (the free version) can't read CSV files on GitHub or a
Postgres database on a schedule. The one source it re-reads by itself is a
Google Sheet ("Keep this data in sync", about once a day). So the daily
GitHub Action runs this script after export.py, and the published dashboard
picks up the new numbers without anyone opening Tableau.

Each CSV becomes one tab named like the file (e.g. "fct_daily_demand.csv"),
so the Tableau workbook keeps the same table and field names it had when it
read the CSVs directly.

How it logs in to Google (no password, no key file in the repo):
  In GitHub Actions the google-github-actions/auth step trades GitHub's
  short-lived OIDC token for short-lived Google credentials ("Workload
  Identity Federation") and points GOOGLE_APPLICATION_CREDENTIALS at them.
  This script then picks them up with google.auth.default().
  GOOGLE_SERVICE_ACCOUNT_JSON (a downloaded key file's contents) also works,
  for Google accounts that still allow service account keys.

Also needs GOOGLE_SHEET_ID, the long id in the sheet's URL.
If the sheet id or both kinds of credentials are missing, the script prints a
note and exits without error, so the pipeline still works for anyone who
hasn't set up Google Sheets.
"""

from __future__ import annotations

import csv
import json
import os
import sys
from pathlib import Path

EXPORT_DIR = Path(os.environ.get("EXPORT_DIR", "exports"))
TABLES = ["dim_regions", "fct_daily_demand", "fct_daily_generation_mix", "fct_hourly_demand"]
# Postgres writes booleans to CSV as t / f. Google Sheets needs real
# TRUE / FALSE, or Tableau would read these columns as text.
BOOLEAN_PREFIXES = ("is_", "had_")
CHUNK_ROWS = 5000
SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]


def to_cell(column: str, value: str):
    """Turn one CSV value into what we send to Google Sheets."""
    if value == "":
        return ""  # an empty cell; Tableau reads it as null
    if column.startswith(BOOLEAN_PREFIXES) and value in ("t", "f"):
        return value == "t"
    # Numbers and dates are sent as text with value_input_option USER_ENTERED,
    # so Sheets parses them exactly as if a person had typed them in.
    return value


def read_table(path: Path) -> list[list]:
    """Read one CSV into rows of cells, header first."""
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader)
        rows = [[to_cell(col, val) for col, val in zip(header, row)] for row in reader]
    return [header] + rows


def credentials_kind() -> str | None:
    """Which login we can use: "key" (key file contents), "adc" (keyless,
    set up by the auth step in GitHub Actions), or None."""
    if os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON", "").strip():
        return "key"
    if os.environ.get("GOOGLE_APPLICATION_CREDENTIALS", "").strip():
        return "adc"
    return None


def connect():
    """Log in to Google Sheets and return a gspread client."""
    import gspread  # imported here so the tests don't need it

    if credentials_kind() == "key":
        return gspread.service_account_from_dict(
            json.loads(os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"]), scopes=SCOPES)
    import google.auth

    creds, _project = google.auth.default(scopes=SCOPES)
    return gspread.authorize(creds)


def main() -> int:
    sheet_id = os.environ.get("GOOGLE_SHEET_ID", "").strip()
    if not sheet_id or credentials_kind() is None:
        print("Google Sheets export skipped: GOOGLE_SHEET_ID or Google credentials not set.")
        return 0

    sheet = connect().open_by_key(sheet_id)
    tabs = {ws.title: ws for ws in sheet.worksheets()}

    for name in TABLES:
        values = read_table(EXPORT_DIR / f"{name}.csv")
        title = f"{name}.csv"
        n_rows, n_cols = len(values), len(values[0])
        ws = tabs.get(title) or sheet.add_worksheet(title=title, rows=n_rows, cols=n_cols)
        ws.clear()
        ws.resize(rows=n_rows, cols=n_cols)
        # send rows in chunks so no single request gets too large
        for start in range(0, n_rows, CHUNK_ROWS):
            ws.update(range_name=f"A{start + 1}", values=values[start:start + CHUNK_ROWS],
                      value_input_option="USER_ENTERED")
        print(f"wrote {title}: {n_rows - 1:,} rows")

    # A new Google Sheet starts with an empty "Sheet1"; drop it so Tableau
    # doesn't list it as a table.
    if "Sheet1" in tabs and len(sheet.worksheets()) > 1:
        sheet.del_worksheet(tabs["Sheet1"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
