"""Core comparison logic.

The idea: when you rewrite a legacy ETL (SSIS, stored procedures, ...) you keep the
old output as the *reference* and compare the new output against it, row by row,
before switching over. This module does that comparison on two pandas DataFrames.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Iterable, Sequence

import pandas as pd
from sqlalchemy import create_engine, text


@dataclass
class ColumnDiff:
    key: tuple
    column: str
    left: object
    right: object


@dataclass
class ParityResult:
    keys: list[str]
    left_rows: int
    right_rows: int
    missing_in_right: list[tuple] = field(default_factory=list)
    extra_in_right: list[tuple] = field(default_factory=list)
    duplicated_keys_left: list[tuple] = field(default_factory=list)
    duplicated_keys_right: list[tuple] = field(default_factory=list)
    mismatched_rows: int = 0
    diffs: list[ColumnDiff] = field(default_factory=list)
    column_totals: dict[str, tuple[float, float]] = field(default_factory=dict)
    only_in_left_columns: list[str] = field(default_factory=list)
    only_in_right_columns: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not (
            self.missing_in_right
            or self.extra_in_right
            or self.duplicated_keys_left
            or self.duplicated_keys_right
            or self.mismatched_rows
            or self.only_in_left_columns
            or self.only_in_right_columns
        )


def fetch(url: str, query: str) -> pd.DataFrame:
    """Run a query on any SQLAlchemy URL and return a DataFrame."""
    engine = create_engine(url)
    try:
        with engine.connect() as conn:
            return pd.read_sql(text(query), conn)
    finally:
        engine.dispose()


def _normalize_value(value, decimals: int | None):
    if value is None or (isinstance(value, float) and pd.isna(value)) or value is pd.NaT:
        return None
    if isinstance(value, str):
        value = value.strip()
        return value or None  # legacy systems often store '' and NULL interchangeably
    if isinstance(value, (pd.Timestamp,)):
        return value.to_pydatetime().replace(microsecond=0).isoformat()
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if isinstance(value, (Decimal, float, int)) and not isinstance(value, bool):
        number = float(value)
        return round(number, decimals) if decimals is not None else number
    return value


def _normalize(df: pd.DataFrame, decimals: int | None) -> pd.DataFrame:
    df = df.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]
    df = df.astype(object)
    for col in df.columns:
        df[col] = [_normalize_value(v, decimals) for v in df[col]]
    return df


def _row_hash(values: Iterable) -> str:
    payload = "\x1f".join("\x00" if v is None else repr(v) for v in values)
    return hashlib.md5(payload.encode("utf-8")).hexdigest()


def _equal(a, b, tolerance: float) -> bool:
    if a is None or b is None:
        return a is b
    if isinstance(a, float) and isinstance(b, float):
        return abs(a - b) <= tolerance
    return a == b


def compare(
    left: pd.DataFrame,
    right: pd.DataFrame,
    keys: Sequence[str],
    *,
    tolerance: float = 0.0,
    decimals: int | None = 6,
    ignore_columns: Sequence[str] = (),
    max_diffs: int = 1000,
) -> ParityResult:
    """Compare *left* (reference) with *right* (candidate) on the given key columns."""
    keys = [k.lower() for k in keys]
    ignore = {c.lower() for c in ignore_columns}

    left_n = _normalize(left, decimals)
    right_n = _normalize(right, decimals)
    left_n = left_n[[c for c in left_n.columns if c not in ignore]]
    right_n = right_n[[c for c in right_n.columns if c not in ignore]]

    for name, df in (("left", left_n), ("right", right_n)):
        missing = [k for k in keys if k not in df.columns]
        if missing:
            raise ValueError(f"{name} side is missing key column(s): {missing}")

    result = ParityResult(keys=list(keys), left_rows=len(left_n), right_rows=len(right_n))
    result.only_in_left_columns = sorted(set(left_n.columns) - set(right_n.columns))
    result.only_in_right_columns = sorted(set(right_n.columns) - set(left_n.columns))
    common = [c for c in left_n.columns if c in set(right_n.columns)]
    values = [c for c in common if c not in keys]

    def key_of(row) -> tuple:
        return tuple(row[k] for k in keys)

    result.duplicated_keys_left = [
        tuple(r) for r in left_n.loc[left_n.duplicated(keys, keep="first"), keys].itertuples(index=False)
    ]
    result.duplicated_keys_right = [
        tuple(r) for r in right_n.loc[right_n.duplicated(keys, keep="first"), keys].itertuples(index=False)
    ]

    left_idx = {key_of(r): r for r in left_n[common].to_dict("records")}
    right_idx = {key_of(r): r for r in right_n[common].to_dict("records")}

    result.missing_in_right = sorted(set(left_idx) - set(right_idx), key=repr)
    result.extra_in_right = sorted(set(right_idx) - set(left_idx), key=repr)

    for key in sorted(set(left_idx) & set(right_idx), key=repr):
        lrow, rrow = left_idx[key], right_idx[key]
        # Fast path: identical hashes mean identical rows (when tolerance is zero).
        if tolerance == 0 and _row_hash(lrow[c] for c in values) == _row_hash(rrow[c] for c in values):
            continue
        row_diffs = [
            ColumnDiff(key, c, lrow[c], rrow[c]) for c in values if not _equal(lrow[c], rrow[c], tolerance)
        ]
        if row_diffs:
            result.mismatched_rows += 1
            room = max_diffs - len(result.diffs)
            result.diffs.extend(row_diffs[: max(room, 0)])

    for col in values:
        lnum = pd.to_numeric(left_n[col], errors="coerce")
        rnum = pd.to_numeric(right_n[col], errors="coerce")
        if lnum.notna().any() and rnum.notna().any() and lnum.notna().mean() > 0.9:
            result.column_totals[col] = (float(lnum.sum()), float(rnum.sum()))

    return result
