"""Render a ParityResult as Markdown (good for CI logs and pull requests)."""
from __future__ import annotations

from .core import ParityResult


def _fmt_keys(keys: list[tuple], limit: int = 20) -> str:
    shown = ", ".join(str(k if len(k) > 1 else k[0]) for k in keys[:limit])
    more = f" … (+{len(keys) - limit})" if len(keys) > limit else ""
    return shown + more


def to_markdown(result: ParityResult, title: str = "Parity report", limit: int = 50) -> str:
    status = "✅ PASS" if result.ok else "❌ FAIL"
    lines = [
        f"# {title}",
        "",
        f"**Status:** {status}",
        "",
        "| Check | Left (reference) | Right (candidate) |",
        "|---|---:|---:|",
        f"| Rows | {result.left_rows:,} | {result.right_rows:,} |",
        f"| Duplicated keys | {len(result.duplicated_keys_left)} | {len(result.duplicated_keys_right)} |",
        f"| Keys only on this side | {len(result.missing_in_right)} | {len(result.extra_in_right)} |",
        f"| Rows with different values | {result.mismatched_rows} | |",
        "",
    ]
    if result.only_in_left_columns or result.only_in_right_columns:
        lines += [
            "## Schema differences",
            f"- Only in left: {', '.join(result.only_in_left_columns) or '—'}",
            f"- Only in right: {', '.join(result.only_in_right_columns) or '—'}",
            "",
        ]
    if result.missing_in_right:
        lines += ["## Missing in right", _fmt_keys(result.missing_in_right), ""]
    if result.extra_in_right:
        lines += ["## Extra in right", _fmt_keys(result.extra_in_right), ""]
    if result.diffs:
        lines += ["## Value differences", "", "| Key | Column | Left | Right |", "|---|---|---|---|"]
        for d in result.diffs[:limit]:
            key = d.key if len(d.key) > 1 else d.key[0]
            lines.append(f"| {key} | {d.column} | {d.left!r} | {d.right!r} |")
        if len(result.diffs) > limit:
            lines.append(f"\n… {len(result.diffs) - limit} more differences not shown.")
        lines.append("")
    if result.column_totals:
        lines += ["## Numeric totals", "", "| Column | Left | Right | Δ |", "|---|---:|---:|---:|"]
        for col, (left, right) in result.column_totals.items():
            lines.append(f"| {col} | {left:,.2f} | {right:,.2f} | {right - left:,.2f} |")
        lines.append("")
    return "\n".join(lines)
