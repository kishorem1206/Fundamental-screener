"""Your ratios (R10, docs/analysis/trade-reference/IMPLEMENTATION_ROADMAP.md): the user's own formulas over a
company's yearly figures. Saved per user, shown on every stock.

**The language.** The same server-checked expression language as My scripts (app/technical/chart/studies_w6.py
`run_script`): arithmetic, comparisons, `prev(x, n)`, `change`, `sum`, `sma`, `abs`, `min`, `max`, `log`, `sqrt`,
`nz`, and `name = …` lines. It runs over the fields below, one value per fiscal year. Price series and atr are
refused. Nothing but these expressions is ever run.

**The fields.** Screener's stored figures (`fa_metric_data_points`), ₹ crore unless stated. One basis per company
(consolidated when it files consolidated profit), one value per fiscal year (the latest retrieved), fiscal years only.
Two fields are derived: capex = cfo − fcf (Screener's own FCF definition), and equity = equity_capital + reserves.

Display only: none of this feeds a score.
"""
from __future__ import annotations

import re

import numpy as np
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.fundamental.calculations.statement_type_resolution import choose_basis

FIELDS: dict[str, tuple[str, str]] = {   # name → (metric key, what it is)
    "revenue": ("pnl_sales", "Revenue (sales)"),
    "expenses": ("pnl_expenses", "Operating expenses"),
    "ebitda": ("pnl_operating_profit", "Operating profit (Screener's, before depreciation)"),
    "opm": ("pnl_opm", "Operating margin, %"),
    "other_income": ("pnl_other_income", "Other income"),
    "interest": ("pnl_interest", "Interest"),
    "dep": ("pnl_depreciation", "Depreciation"),
    "pbt": ("pnl_pbt", "Profit before tax"),
    "tax_pct": ("pnl_tax_pct", "Tax rate, %"),
    "pat": ("pnl_net_profit", "Net profit"),
    "eps": ("pnl_eps", "Earnings per share, ₹"),
    "payout": ("pnl_dividend_payout", "Dividend payout, %"),
    "cfo": ("cf_operating_cash_flow", "Cash from operations"),
    "fcf": ("cf_free_cash_flow", "Free cash flow"),
    "cfi": ("cf_investing_cash_flow", "Cash from investing"),
    "cff": ("cf_financing_cash_flow", "Cash from financing"),
    "equity_capital": ("equity_capital", "Equity share capital"),
    "reserves": ("reserves", "Reserves"),
    "debt": ("borrowings", "Borrowings"),
    "total_assets": ("total_assets", "Total assets"),
    "fixed_assets": ("fixed_assets", "Net block"),
    "cwip": ("capital_work_in_progress", "Capital work in progress"),
    "investments": ("investments", "Investments"),
    "roce": ("bs_ratio_roce_percent", "ROCE, % (Screener's)"),
    "debtor_days": ("bs_ratio_debtor_days", "Debtor days"),
}
DERIVED = {"capex": "Capex = cfo − fcf", "equity": "Net worth = equity_capital + reserves"}
MAX_RATIOS, MAX_NAME, MAX_FORMULA = 30, 40, 200
EXAMPLES = [("Cash conversion", "cfo / pat"), ("Capex to depreciation", "capex / dep"), ("Net debt to EBITDA", "(debt - investments) / ebitda"),
            ("Revenue growth %", "(revenue / prev(revenue, 1) - 1) * 100")]


def yearly(db: Session, stock_id: str) -> tuple[list[str], dict[str, np.ndarray], str]:
    """Fiscal years (oldest first) and each field's values on them (NaN where not filed)."""
    from app.fundamental.framework.peer_stats import _choose
    keys = [k for k, _ in FIELDS.values()]
    rows = db.execute(text("select company_id, metric_key, period, statement_type, value, retrieved_at from fa_metric_data_points "
                           "where company_id = :c and metric_key = any(:k)"), {"c": stock_id, "k": keys}).all()
    basis = choose_basis({b: [r[2] for r in rows if r[1] == "pnl_net_profit" and r[3] == b and len(r[2] or "") == 10] for b in ("CONSOLIDATED", "STANDALONE")})
    s = _choose([r for r in rows if r[3] == basis]).get(stock_id, {})
    # dated periods only (TTM left out); the fiscal years are those of the profit and loss account, and every other
    # field is read on those year-end dates (a half-year balance sheet has no matching year and drops out)
    by = {k: {p: v for p, v in s.get(k, []) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", p)} for k in keys}
    years = sorted({p for k in ("pnl_sales", "pnl_net_profit") for p in by.get(k, {})})
    fields = {name: np.array([by.get(key, {}).get(y, np.nan) for y in years], dtype=float) for name, (key, _) in FIELDS.items()}
    with np.errstate(invalid="ignore"):
        fields["capex"] = fields["cfo"] - fields["fcf"]
        fields["equity"] = fields["equity_capital"] + fields["reserves"]
    return years, fields, basis.lower()


def check(formula: str) -> None:
    """Raise ValueError (ScriptError) with the line and the problem when the formula is not valid."""
    from app.technical.chart.studies import Bars
    from app.technical.chart.studies_w6 import run_script
    if len(formula) > MAX_FORMULA:
        raise ValueError(f"at most {MAX_FORMULA} characters")
    n = 12
    nan = np.full(n, np.nan)
    sample = {k: np.linspace(100, 200, n) for k in list(FIELDS) + list(DERIVED)}
    run_script(formula, Bars(np.arange(n) * 86400.0, nan, nan, nan, nan, nan, False), fields=sample)


def evaluate(years: list[str], fields: dict[str, np.ndarray], formula: str) -> list[float | None]:
    from app.technical.chart.studies import Bars
    from app.technical.chart.studies_w6 import run_script
    n = len(years)
    nan = np.full(n, np.nan)
    out = run_script(formula, Bars(np.arange(n) * 86400.0, nan, nan, nan, nan, nan, False), fields=fields)
    v = list(out.values())[-1]
    return [None if not np.isfinite(x) else round(float(x), 4) for x in v]


def for_stock(db: Session, stock_id: str, ratios: dict[str, str]) -> dict:
    years, fields, basis = yearly(db, stock_id)
    out = []
    for name, formula in ratios.items():
        try:
            out.append({"name": name, "formula": formula, "values": evaluate(years, fields, formula), "error": None})
        except ValueError as exc:
            out.append({"name": name, "formula": formula, "values": [], "error": str(exc)})
    return {"symbol": stock_id, "years": [y[:4] for y in years], "basis": basis, "ratios": out}
