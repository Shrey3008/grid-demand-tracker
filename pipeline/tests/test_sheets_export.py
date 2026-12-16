from pathlib import Path

from sheets_export import main, read_table, to_cell


def test_booleans_become_true_false():
    assert to_cell("is_complete_day", "t") is True
    assert to_cell("had_zero_forecast", "f") is False


def test_text_t_is_not_a_boolean():
    # only is_/had_ columns are booleans
    assert to_cell("fuel_code", "t") == "t"


def test_empty_and_numbers_pass_through():
    assert to_cell("forecast_mwh", "") == ""
    assert to_cell("demand_mwh", "8065") == "8065"
    assert to_cell("date_local", "2026-09-16") == "2026-09-16"


def test_read_table_keeps_header_and_rows(tmp_path: Path):
    f = tmp_path / "t.csv"
    f.write_text("day_key,is_complete_day,mape_pct\nDUK_1,t,2.5\nDUK_2,f,\n")
    assert read_table(f) == [
        ["day_key", "is_complete_day", "mape_pct"],
        ["DUK_1", True, "2.5"],
        ["DUK_2", False, ""],
    ]


def test_skips_without_credentials(monkeypatch, capsys):
    monkeypatch.delenv("GOOGLE_SERVICE_ACCOUNT_JSON", raising=False)
    monkeypatch.delenv("GOOGLE_APPLICATION_CREDENTIALS", raising=False)
    monkeypatch.delenv("GOOGLE_SHEET_ID", raising=False)
    assert main() == 0
    assert "skipped" in capsys.readouterr().out


class FakeWorksheet:
    def __init__(self, title):
        self.title, self.updates = title, []

    def clear(self):
        self.updates.clear()

    def resize(self, rows, cols):
        self.size = (rows, cols)

    def update(self, range_name, values, value_input_option):
        assert value_input_option == "USER_ENTERED"
        self.updates.append((range_name, len(values)))


class FakeSheet:
    def __init__(self):
        self.tabs = [FakeWorksheet("Sheet1")]

    def worksheets(self):
        return list(self.tabs)

    def add_worksheet(self, title, rows, cols):
        ws = FakeWorksheet(title)
        self.tabs.append(ws)
        return ws

    def del_worksheet(self, ws):
        self.tabs.remove(ws)


def test_main_writes_one_tab_per_table_in_chunks(tmp_path, monkeypatch):
    import sys
    import types

    import sheets_export

    for name in sheets_export.TABLES:
        (tmp_path / f"{name}.csv").write_text("a,is_x\n" + "1,t\n" * 7)
    sheet = FakeSheet()
    fake = types.SimpleNamespace(
        service_account_from_dict=lambda info, scopes: types.SimpleNamespace(open_by_key=lambda key: sheet))
    monkeypatch.setitem(sys.modules, "gspread", fake)
    monkeypatch.setattr(sheets_export, "EXPORT_DIR", tmp_path)
    monkeypatch.setattr(sheets_export, "CHUNK_ROWS", 3)
    monkeypatch.setenv("GOOGLE_SERVICE_ACCOUNT_JSON", "{}")
    monkeypatch.setenv("GOOGLE_SHEET_ID", "abc")

    assert sheets_export.main() == 0
    titles = [ws.title for ws in sheet.tabs]
    assert titles == [f"{n}.csv" for n in sheets_export.TABLES]  # Sheet1 removed
    # 8 rows (header + 7) in chunks of 3 -> A1, A4, A7
    assert sheet.tabs[0].updates == [("A1", 3), ("A4", 3), ("A7", 2)]


def test_keyless_login_uses_application_default_credentials(monkeypatch):
    """In GitHub Actions the auth step sets GOOGLE_APPLICATION_CREDENTIALS
    (Workload Identity Federation, no key file); we must use it."""
    import sys
    import types

    import sheets_export

    calls = {}

    def fake_default(scopes):
        calls["scopes"] = scopes
        return "creds", "my-project"

    fake_auth = types.SimpleNamespace(default=fake_default)
    fake_google = types.ModuleType("google")
    fake_google.auth = fake_auth
    monkeypatch.setitem(sys.modules, "google", fake_google)
    monkeypatch.setitem(sys.modules, "google.auth", fake_auth)
    monkeypatch.setitem(sys.modules, "gspread", types.SimpleNamespace(
        authorize=lambda creds: ("client for", creds)))
    monkeypatch.delenv("GOOGLE_SERVICE_ACCOUNT_JSON", raising=False)
    monkeypatch.setenv("GOOGLE_APPLICATION_CREDENTIALS", "/tmp/gha-creds.json")

    assert sheets_export.credentials_kind() == "adc"
    assert sheets_export.connect() == ("client for", "creds")
    assert calls["scopes"] == sheets_export.SCOPES


def test_skips_without_sheet_id_even_with_credentials(monkeypatch, capsys):
    monkeypatch.setenv("GOOGLE_APPLICATION_CREDENTIALS", "/tmp/gha-creds.json")
    monkeypatch.delenv("GOOGLE_SHEET_ID", raising=False)
    assert main() == 0
    assert "skipped" in capsys.readouterr().out
