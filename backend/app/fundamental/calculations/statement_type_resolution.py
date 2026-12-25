"""Shared helper for the CONSOLIDATED/STANDALONE auto-detect path used by
`pl_intelligence`, `balance_sheet_intelligence` and `cash_flow_intelligence`'s
`compute_*` orchestrators.

Real bug found live on GPT Healthcare (2026-09-20): its Screener CONSOLIDATED
balance sheet and P&L stop at FY2022 (it deconsolidated a subsidiary), while
STANDALONE runs current through FY2026. Every one of these three modules'
auto-detect path only checked "does this statement type have ANY data" —
never which one is more CURRENT — so a stale-but-nonempty CONSOLIDATED side
was always preferred over a current STANDALONE one, silently. This is why
GPT Healthcare's default (no explicit toggle) view showed a 4-year-old
balance sheet with `cash`/`current_liabilities` reading MISSING_INPUT (the
cross-sourced yfinance series only go back to FY2023).

This only applies to the auto-detect path — a company with data on only one
side (`single_statement_source`) and an explicit frontend-toggle request
both bypass this entirely, unchanged.
"""
from __future__ import annotations


def prefer_current_statement_type(latest_period_by_type: dict[str, str | None]) -> str:
    """`latest_period_by_type` is {"CONSOLIDATED": "2022-03-31"|None,
    "STANDALONE": "2026-03-31"|None} — each side's own latest period (ISO
    date strings sort correctly by date). Returns whichever is later;
    CONSOLIDATED wins on a tie or when both are None, preserving this
    codebase's existing "prefer CONSOLIDATED" default for the common case
    where both sides are equally current."""
    consolidated, standalone = latest_period_by_type.get("CONSOLIDATED"), latest_period_by_type.get("STANDALONE")
    if standalone and (not consolidated or standalone > consolidated):
        return "STANDALONE"
    return "CONSOLIDATED"


def choose_basis(periods_by_type: dict[str, list[str]], minimum: int = 1) -> str:
    """The basis to read a company's Screener history on, from the ISO period ends it has on each side: consolidated,
    unless the standalone accounts are more current, or the consolidated history is shorter than `minimum` periods while the
    standalone one is not.

    The second half matters: 167 listed companies stopped filing consolidated accounts years ago (Colgate-Palmolive after
    FY10, Tata Elxsi after FY15). Until 23 Dec 2026 the P&L engine and the quality framework took any consolidated history
    they found, so those companies were measured on accounts from a decade earlier."""
    consolidated, standalone = periods_by_type.get("CONSOLIDATED") or [], periods_by_type.get("STANDALONE") or []
    basis = prefer_current_statement_type({"CONSOLIDATED": max(consolidated, default=None), "STANDALONE": max(standalone, default=None)})
    if basis == "CONSOLIDATED" and len(consolidated) < minimum <= len(standalone):
        return "STANDALONE"
    return basis


_SAME_SALES, _SAME_PROFIT = 0.05, 0.10


def with_parent_years(group: dict[str, float], parent: dict[str, float], group_sales: dict[str, float], parent_sales: dict[str, float],
                      tolerance: float = _SAME_PROFIT) -> tuple[dict[str, float], str | None]:
    """(yearly figures, first group year or None): the group's, with the parent's own for the years before group accounts began, when the two
    were practically the same company in that first year (sales within 5%, this figure within `tolerance`). For growth rates only.

    118 listed companies have two or three years of group accounts after a longer history of their own, 72 of them the same size on both
    (Nestlé India, Timken, Rushil Decor): their 3-year growth is known. Where the two differ the parent's past is not the group's, and nothing
    is added."""
    first = min(group, default=None)
    if first is None or first not in parent or first not in group_sales or not parent_sales.get(first):
        return group, None
    earlier = {p: v for p, v in parent.items() if p < first}
    alike = lambda a, b, by: abs(a - b) <= by * abs(b) if b else a == b
    if not earlier or not alike(parent_sales[first], group_sales[first], _SAME_SALES) or not alike(parent[first], group[first], tolerance):
        return group, None
    return earlier | group, first


def basis_of(db, company_id: str, metric_key: str = "pnl_sales", minimum: int = 1) -> str:
    """`choose_basis` for the periods the ledger holds of one Screener figure ("pnl_sales" for the annual accounts,
    "qtr_sales" for the quarterly results)."""
    return choose_basis(stored_periods(db, company_id, metric_key), minimum)


def stored_periods(db, company_id: str, metric_key: str = "pnl_sales") -> dict[str, list[str]]:
    """{"CONSOLIDATED": [...], "STANDALONE": [...]}: the ISO period ends on file, only the sides that have any."""
    from sqlalchemy import text

    periods: dict[str, list[str]] = {}
    for basis, period in db.execute(text(
            "select distinct statement_type, period from fa_metric_data_points where company_id = :c and metric_key = :k "
            "and value is not null and period ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'"), {"c": company_id, "k": metric_key}):
        periods.setdefault(basis, []).append(period)
    return periods
