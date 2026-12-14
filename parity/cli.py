"""Command line interface.

Example:
    parity --left-url "mssql+pyodbc://..." --left-query "SELECT * FROM dw.fact_sales_legacy" \
           --right-url "postgresql+psycopg://..." --right-query "SELECT * FROM dw.fact_sales" \
           --keys sale_id --tolerance 0.01 --report parity.md
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .core import compare, fetch
from .report import to_markdown


def _read_query(value: str) -> str:
    path = Path(value)
    return path.read_text(encoding="utf-8") if path.suffix == ".sql" and path.exists() else value


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="parity", description="Compare a legacy ETL output with its replacement.")
    p.add_argument("--left-url", required=True, help="SQLAlchemy URL of the reference (legacy) side")
    p.add_argument("--left-query", required=True, help="SQL text or path to a .sql file")
    p.add_argument("--right-url", help="SQLAlchemy URL of the candidate side (defaults to --left-url)")
    p.add_argument("--right-query", required=True, help="SQL text or path to a .sql file")
    p.add_argument("--keys", required=True, help="Comma separated business key columns")
    p.add_argument("--tolerance", type=float, default=0.0, help="Absolute tolerance for numeric columns")
    p.add_argument("--ignore", default="", help="Comma separated columns to ignore (e.g. load timestamps)")
    p.add_argument("--report", help="Write the Markdown report to this file")
    args = p.parse_args(argv)

    left = fetch(args.left_url, _read_query(args.left_query))
    right = fetch(args.right_url or args.left_url, _read_query(args.right_query))
    result = compare(
        left,
        right,
        keys=[k.strip() for k in args.keys.split(",") if k.strip()],
        tolerance=args.tolerance,
        ignore_columns=[c.strip() for c in args.ignore.split(",") if c.strip()],
    )
    report = to_markdown(result)
    if args.report:
        Path(args.report).write_text(report, encoding="utf-8")
    print(report)
    return 0 if result.ok else 1


if __name__ == "__main__":
    sys.exit(main())
