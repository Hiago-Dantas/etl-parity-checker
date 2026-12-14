import pandas as pd
import pytest
from sqlalchemy import create_engine, text

from parity import compare, fetch
from parity.cli import main
from parity.report import to_markdown


def df(rows, cols=("id", "customer", "amount", "due_date")):
    return pd.DataFrame(rows, columns=list(cols))


def test_identical_frames_pass():
    rows = [(1, "Ana", 10.0, "2026-01-10"), (2, "Bruno", 20.5, "2026-01-11")]
    assert compare(df(rows), df(rows), keys=["id"]).ok


def test_detects_missing_extra_and_value_diffs():
    left = df([(1, "Ana", 10.0, "2026-01-10"), (2, "Bruno", 20.5, "2026-01-11"), (3, "Caio", 5, None)])
    right = df([(1, "Ana", 10.0, "2026-01-10"), (2, "Bruno", 99.0, "2026-01-11"), (4, "Duda", 1, None)])
    result = compare(left, right, keys=["id"])
    assert not result.ok
    assert result.missing_in_right == [(3,)]
    assert result.extra_in_right == [(4,)]
    assert result.mismatched_rows == 1
    assert result.diffs[0].column == "amount"


def test_normalization_trims_strings_and_treats_blank_as_null():
    left = df([(1, "Ana  ", 10.0, "")])
    right = df([(1, "Ana", 10.0, None)])
    assert compare(left, right, keys=["ID"]).ok


def test_numeric_tolerance():
    left = df([(1, "Ana", 10.00, None)])
    right = df([(1, "Ana", 10.004, None)])
    assert not compare(left, right, keys=["id"]).ok
    assert compare(left, right, keys=["id"], tolerance=0.01).ok


def test_duplicated_keys_fail():
    rows = [(1, "Ana", 10.0, None), (1, "Ana", 10.0, None)]
    result = compare(df(rows), df(rows[:1]), keys=["id"])
    assert result.duplicated_keys_left == [(1,)]
    assert not result.ok


def test_schema_difference_and_ignore_columns():
    left = df([(1, "Ana", 10.0, None)])
    right = left.assign(loaded_at="2026-12-01")
    assert compare(left, right, keys=["id"]).only_in_right_columns == ["loaded_at"]
    assert compare(left, right, keys=["id"], ignore_columns=["loaded_at"]).ok


def test_missing_key_column_raises():
    with pytest.raises(ValueError):
        compare(df([]), df([]), keys=["nope"])


def test_report_and_cli_end_to_end(tmp_path):
    db = tmp_path / "demo.db"
    engine = create_engine(f"sqlite:///{db}")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE legacy (id INT, amount REAL)"))
        conn.execute(text("CREATE TABLE modern (id INT, amount REAL)"))
        conn.execute(text("INSERT INTO legacy VALUES (1, 10), (2, 20)"))
        conn.execute(text("INSERT INTO modern VALUES (1, 10), (2, 21)"))
    url = f"sqlite:///{db}"
    assert len(fetch(url, "SELECT * FROM legacy")) == 2

    report_file = tmp_path / "report.md"
    code = main([
        "--left-url", url, "--left-query", "SELECT * FROM legacy",
        "--right-query", "SELECT * FROM modern", "--keys", "id", "--report", str(report_file),
    ])
    assert code == 1
    assert "FAIL" in report_file.read_text()
    assert "PASS" in to_markdown(compare(pd.DataFrame({"id": [1]}), pd.DataFrame({"id": [1]}), keys=["id"]))
