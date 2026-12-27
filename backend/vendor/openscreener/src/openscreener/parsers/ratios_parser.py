"""Parser for ratios."""

from __future__ import annotations

from ._helpers import parse_transposed_table, require_node


def parse_ratios_history(html: str) -> list[dict[str, object]]:
    """Every year Screener's Ratios section reports (Debtor/Inventory/
    Payable Days, Cash Conversion Cycle, Working Capital Days, ROCE%),
    same shape and same underlying table-parsing helper as
    parse_balance_sheet()/parse_profit_loss() — the Ratios section is a
    real multi-year table on the page (same "Mar 2022 .. Mar 2026" column
    layout), not a single-period snapshot. `parse_ratios()` below used to
    be the only entry point and discarded every year but the last."""
    section = require_node(html, "ratios")
    return parse_transposed_table(section, "year")


def parse_ratios(html: str) -> dict[str, object]:
    history = parse_ratios_history(html)
    return history[-1] if history else {}
