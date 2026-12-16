from datetime import datetime, timezone

from eia_client import build_params, parse_period, parse_rows, to_number


def test_build_params_repeats_region_facet():
    params = build_params("region_hourly", "KEY", ["DUK", "CPLE"], "2026-01-01T00")
    regions = [v for k, v in params if k == "facets[respondent][]"]
    assert regions == ["DUK", "CPLE"]
    assert ("frequency", "hourly") in params
    assert ("length", "5000") in params


def test_build_params_daily_adds_timezone_facet():
    params = build_params("fuel_daily", "KEY", ["DUK"], "2026-01-01", offset=5000)
    assert ("facets[timezone][]", "Eastern") in params
    assert ("offset", "5000") in params


def test_parse_period_hourly_is_utc():
    assert parse_period("2026-12-14T05", "hourly") == datetime(2026, 12, 14, 5, tzinfo=timezone.utc)


def test_parse_period_daily():
    assert parse_period("2026-12-14", "daily") == datetime(2026, 12, 14)


def test_to_number_handles_blanks_and_text():
    assert to_number("12511") == 12511.0
    assert to_number("-3") == -3.0
    assert to_number(None) is None
    assert to_number("") is None
    assert to_number("n/a") is None


def test_parse_rows_region():
    rows = [
        {
            "period": "2026-12-16T05",
            "respondent": "DUK",
            "respondent-name": "Duke Energy Carolinas",
            "type": "DF",
            "type-name": "Day-ahead demand forecast",
            "value": "12511",
            "value-units": "megawatthours",
        }
    ]
    [row] = parse_rows("region_hourly", rows)
    assert row["category"] == "DF"
    assert row["value"] == 12511.0
    assert row["period"].tzinfo == timezone.utc


def test_parse_rows_fuel_uses_fueltype():
    rows = [
        {
            "period": "2026-12-14",
            "respondent": "CPLE",
            "fueltype": "NUC",
            "type-name": "Nuclear",
            "value": "65000",
        }
    ]
    [row] = parse_rows("fuel_daily", rows)
    assert row["category"] == "NUC"
    assert row["category_name"] == "Nuclear"


def test_fetch_all_retries_after_a_timeout(monkeypatch):
    """One slow answer from EIA should be retried, not crash the daily run."""
    import requests

    import eia_client

    monkeypatch.setattr(eia_client.time, "sleep", lambda s: None)

    class Resp:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return {"response": {"total": 1, "data": [{
                "period": "2026-01-01T05", "respondent": "DUK", "type": "D", "value": "100"}]}}

    class FlakySession:
        calls = 0

        def get(self, url, params, timeout):
            self.calls += 1
            if self.calls == 1:
                raise requests.ReadTimeout("slow")
            return Resp()

    session = FlakySession()
    pages = list(eia_client.fetch_all("region_hourly", "key", ["DUK"], "2026-01-01", session=session))
    assert session.calls == 2
    assert pages[0][0]["value"] == 100.0
