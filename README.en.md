# etl-parity-checker

[![tests](https://github.com/Hiago-Dantas/etl-parity-checker/actions/workflows/tests.yml/badge.svg)](https://github.com/Hiago-Dantas/etl-parity-checker/actions)

[🇧🇷 Português](README.md) · 🇺🇸 English

A tool to **validate the migration of a legacy ETL** (SSIS, stored procedures, spreadsheets…) by comparing, row by row, the old output (the reference) with the new one, **before the cutover**.

> Study project based on a practice I use at work: when rewriting SSIS packages in Python, a table only switches to the new pipeline after the checker matches the legacy output 100%.

## What it checks

| Check | Why |
|---|---|
| Row count | First sign of a wrong filter or join |
| Duplicated keys (both sides) | A join that multiplies rows can hide inside a total |
| Keys present on one side only | Lost or extra records |
| Different values per column | Rounding, type conversion, business rules |
| Numeric totals per column | Quick view for business users |
| Schema differences | Renamed or forgotten columns |

Normalization before comparing: lowercase column names, trimmed strings, `''` treated as `NULL` (common in ERPs), ISO dates and rounded numbers. Numeric tolerance is configurable.

## Usage

```bash
pip install -e ".[mssql,postgres]"

parity \
  --left-url  "mssql+pyodbc://user:password@server/dw?driver=ODBC+Driver+18+for+SQL+Server" \
  --left-query "SELECT * FROM dbo.fact_sales_legacy WHERE sale_date >= '2026-01-01'" \
  --right-url "postgresql+psycopg://user:password@localhost/dw" \
  --right-query queries/fact_sales_new.sql \
  --keys sale_id \
  --tolerance 0.01 \
  --ignore loaded_at \
  --report parity.md
```

Exit code is `0` when everything matches and `1` otherwise, so it can run in CI or inside a Prefect/Airflow flow as a *quality gate*.

It also works as a library:

```python
from parity import compare, fetch
from parity.report import to_markdown

legacy = fetch(legacy_url, "SELECT * FROM fact_legacy")
new    = fetch(new_url,    "SELECT * FROM fact_new")
result = compare(legacy, new, keys=["sale_id"], tolerance=0.01)
print(to_markdown(result))
```

## Tests

```bash
pip install -e ".[dev]"
pytest
```

## Stack
Python · pandas · SQLAlchemy 2 · pytest · works with SQL Server, PostgreSQL, SQLite and any database supported by SQLAlchemy.

## License
MIT
