"""Ratios from stored annual statements: one company, one basis, one complete fiscal year at a time. Screener's statements,
and the company's own results filed with NSE (already stored for the deep report) for what Screener does not break out:
current liabilities, cash, and regulatory figures. A ratio uses one of the two, never both.

- Consolidated and standalone are never mixed: a `Series` holds one basis, and callers ask for a basis by name.
- Only fiscal-year rows are read, never TTM, so a new quarter does not change a figure.
- "Previous year" is the statement dated exactly one year earlier; "five years" is five such steps. A gap, or a changed
  year end, gives no figure rather than a shorter window.
- A missing input, or a denominator that makes the ratio meaningless, gives None with the reason."""
from __future__ import annotations

import statistics
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.fundamental.bie.latest import LATEST_FILED
from app.fundamental.ratios import registry

CONSOLIDATED, STANDALONE = "CONSOLIDATED", "STANDALONE"
_ANNUAL = ["pnl_sales", "pnl_operating_profit", "pnl_other_income", "pnl_depreciation", "pnl_interest", "pnl_net_profit", "pnl_opm",
           "total_assets", "equity_capital", "reserves", "borrowings", "cf_operating_cash_flow", "cf_free_cash_flow",
           "bs_ratio_roce_percent", "bs_ratio_working_capital_days", "bs_ratio_debtor_days", "bs_ratio_cash_conversion_cycle"]


# NSE results filing (bie_facts) → the name used here. Flows are fiscal-year figures, balances are at the year end.
_FILED = {"Assets": "x_assets", "CurrentLiabilities": "x_current_liabilities", "CashAndCashEquivalents": "x_cash",
          "BankBalanceOtherThanCashAndCashEquivalents": "x_bank", "CurrentInvestments": "x_current_investments",
          "BorrowingsCurrent": "x_debt_short", "BorrowingsNoncurrent": "x_debt_long", "FinanceCosts": "x_finance_costs",
          "DepreciationDepletionAndAmortisationExpense": "x_depreciation", "OtherIncome": "x_other_income",
          "RevenueFromOperations": "x_revenue", "ProfitBeforeExceptionalItemsAndTax": "x_pbt",
          "CashFlowsFromUsedInOperatingActivities": "x_ocf", "solvency_multiple": "x_solvency", "claims_ratio": "x_claims",
          "combined_ratio": "x_combined", "GrossPremiumsWritten": "x_premium", "PercentageOfGrossNpa": "x_gnpa", "PercentageOfNpa": "x_nnpa"}


@dataclass(frozen=True)
class Value:
    value: float | None
    reason: str | None = None     # set exactly when value is None


def _no(reason: str) -> Value:
    return Value(None, reason)


@dataclass
class Series:
    """One company's annual figures on one basis: {metric: {fiscal year end: value}}."""
    basis: str
    data: dict[str, dict[str, float]] = field(default_factory=dict)

    def at(self, key: str, fy: str) -> float | None:
        return self.data.get(key, {}).get(fy)

    def latest_fy(self) -> str | None:
        return max(self.data.get("pnl_sales", {}), default=None)


def years_before(fy: str, n: int) -> str:
    d = date.fromisoformat(fy)
    if (d.month, d.day) in {(2, 28), (2, 29)}:       # a February year end falls on the month's last day
        y = d.year - n
        return f"{y}-02-{29 if y % 4 == 0 and (y % 100 != 0 or y % 400 == 0) else 28}"
    return d.replace(year=d.year - n).isoformat()


def load(db: Session, company_ids: Iterable[str]) -> dict[str, dict[str, Series]]:
    """{company: {basis: Series}} of stored annual figures. The most recently read row wins for a period."""
    company_ids = list(company_ids)
    rows = db.execute(text(
        "select distinct on (company_id, statement_type, metric_key, period) company_id, statement_type, metric_key, period, value "
        "from fa_metric_data_points where company_id = any(:ids) and metric_key = any(:k) and source = 'SCREENER' "
        "and period ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' and value is not null and statement_type in ('CONSOLIDATED', 'STANDALONE') "
        "order by company_id, statement_type, metric_key, period, retrieved_at desc nulls last"),
        {"ids": list(company_ids), "k": _ANNUAL}).all()
    out: dict[str, dict[str, Series]] = {}
    for cid, basis, key, period, value in rows:
        s = out.setdefault(cid, {}).setdefault(basis, Series(basis))
        s.data.setdefault(key, {})[period] = float(value)
    for cid, basis, key, period, value in db.execute(text(
            "select distinct on (company_id, statement_type, key, period_end) company_id, statement_type, key, period_end, value_num from bie_facts "
            "where company_id = any(:ids) and fact_type = 'financial' and key = any(:k) and coalesce(dimension, '') = '' and value_num is not null "
            "and period_type in ('FY', 'INSTANT') and verification_status = 'VERIFIED' and statement_type in ('CONSOLIDATED', 'STANDALONE') "
            f"order by company_id, statement_type, key, period_end, {LATEST_FILED}"), {"ids": list(company_ids), "k": list(_FILED)}).all():
        s = out.setdefault(cid, {}).setdefault(basis, Series(basis))
        s.data.setdefault(_FILED[key], {})[period.isoformat()] = float(value)
    return out


# ── formulas ──────────────────────────────────────────────────────────────────
def _need(s: Series, fy: str, *keys: str) -> tuple[list[float], Value | None]:
    vals = [s.at(k, fy) for k in keys]
    if any(v is None for v in vals):
        return [], _no(f"Not reported for the year to {fy}")
    return vals, None     # type: ignore[return-value]


def _equity(s: Series, fy: str) -> float | None:
    e, r = s.at("equity_capital", fy), s.at("reserves", fy)
    return None if e is None or r is None else e + r


def _window(s: Series, key: str, fy: str, n: int) -> list[float] | None:
    vals = [s.at(key, years_before(fy, i)) for i in range(n)]
    return None if any(v is None for v in vals) else vals     # type: ignore[return-value]


def _mean_provider(key: str, n: int) -> Callable[[Series, str], Value]:
    def f(s: Series, fy: str) -> Value:
        w = _window(s, key, fy, n)
        return Value(statistics.fmean(w)) if w else _no(f"Needs {n} fiscal years in a row")
    return f


def _margin_stability(s: Series, fy: str) -> Value:
    w = _window(s, "pnl_opm", fy, 5)
    return Value(statistics.pstdev(w)) if w else _no("Needs 5 fiscal years in a row")


def _ebit_margin(s: Series, fy: str) -> Value:
    v, miss = _need(s, fy, "pnl_operating_profit", "pnl_depreciation", "pnl_sales")
    if miss:
        return miss
    return Value(100 * (v[0] - v[1]) / v[2]) if v[2] > 0 else _no("No sales in the year")


def _ocf_to_op(s: Series, fy: str) -> Value:
    v, miss = _need(s, fy, "cf_operating_cash_flow", "pnl_operating_profit")
    if miss:
        return miss
    return Value(v[0] / v[1]) if v[1] > 0 else _no("Operating profit is zero or negative")


def _fcf_to_pat_5y(s: Series, fy: str) -> Value:
    fcf, pat = _window(s, "cf_free_cash_flow", fy, 5), _window(s, "pnl_net_profit", fy, 5)
    if not fcf or not pat:
        return _no("Needs 5 fiscal years in a row")
    return Value(sum(fcf) / sum(pat)) if sum(pat) > 0 else _no("Profit over the five years is zero or negative")


def _growth(key: str, n: int) -> Callable[[Series, str], Value]:
    def f(s: Series, fy: str) -> Value:
        now, then = s.at(key, fy), s.at(key, years_before(fy, n))
        if now is None or then is None:
            return _no("No previous fiscal year to compare" if n == 1 else f"Needs the figure {n} fiscal years earlier")
        if then <= 0 or (n > 1 and now <= 0):
            return _no("The starting or ending figure is zero or negative")
        return Value(100 * ((now / then) ** (1 / n) - 1))
    return f


def _asset_turnover(s: Series, fy: str) -> Value:
    v, miss = _need(s, fy, "pnl_sales", "total_assets")
    prev = s.at("total_assets", years_before(fy, 1))
    if miss:
        return miss
    if prev is None:
        return _no("Needs the previous year's balance sheet")
    return Value(v[0] / ((v[1] + prev) / 2)) if v[1] + prev > 0 else _no("No assets")


def _roe(s: Series, fy: str) -> Value:
    pat, now, prev = s.at("pnl_net_profit", fy), _equity(s, fy), _equity(s, years_before(fy, 1))
    if pat is None or now is None:
        return _no(f"Not reported for the year to {fy}")
    if prev is None:
        return _no("Needs the previous year's balance sheet")
    if now <= 0 or prev <= 0:
        return _no("Equity is zero or negative")
    return Value(100 * pat / ((now + prev) / 2))


def _roe_3y(s: Series, fy: str) -> Value:
    vals = [_roe(s, years_before(fy, i)).value for i in range(3)]
    return _no("Needs ROE for 3 fiscal years in a row") if any(v is None for v in vals) else Value(statistics.fmean(vals))  # type: ignore[type-var]


def _roa_5y(s: Series, fy: str) -> Value:
    pat, ta = _window(s, "pnl_net_profit", fy, 5), _window(s, "total_assets", fy, 5)
    if not pat or not ta or min(ta) <= 0:
        return _no("Needs 5 fiscal years in a row")
    return Value(statistics.fmean(100 * p / a for p, a in zip(pat, ta)))


def _debt_to_equity(s: Series, fy: str) -> Value:
    debt, eq = s.at("borrowings", fy), _equity(s, fy)
    if debt is None or eq is None:
        return _no(f"Not reported for the year to {fy}")
    return Value(debt / eq) if eq > 0 else _no("Equity is zero or negative")


def _interest_coverage(s: Series, fy: str) -> Value:
    v, miss = _need(s, fy, "pnl_operating_profit", "pnl_other_income", "pnl_depreciation", "pnl_interest")
    if miss:
        return miss
    return Value((v[0] + v[1] - v[2]) / v[3]) if v[3] > 0 else _no("No interest cost in the year")


def _equity_to_assets(s: Series, fy: str) -> Value:
    eq, ta = _equity(s, fy), s.at("total_assets", fy)
    if eq is None or ta is None:
        return _no(f"Not reported for the year to {fy}")
    return Value(100 * eq / ta) if ta > 0 else _no("No assets")


_NOT_FILED = "Not in the results filing the app holds from NSE"


def _filed(s: Series, fy: str, *keys: str) -> list[float] | None:
    vals = [s.at(k, fy) for k in keys]
    return None if any(v is None for v in vals) else vals     # type: ignore[return-value]


def _filed_ebitda(s: Series, fy: str) -> float | None:
    v = _filed(s, fy, "x_pbt", "x_finance_costs", "x_depreciation", "x_other_income")
    return None if v is None else v[0] + v[1] + v[2] - v[3]


def _roce_avg_capital(s: Series, fy: str) -> Value:
    ebitda, dep = _filed_ebitda(s, fy), s.at("x_depreciation", fy)
    now, prev = _filed(s, fy, "x_assets", "x_current_liabilities"), _filed(s, years_before(fy, 1), "x_assets", "x_current_liabilities")
    if ebitda is None or dep is None or now is None:
        return _no(_NOT_FILED)
    if prev is None:
        return _no("Needs the previous year's balance sheet from NSE")
    a, b = now[0] - now[1], prev[0] - prev[1]
    return Value(100 * (ebitda - dep) / ((a + b) / 2)) if a > 0 and b > 0 else _no("Capital employed is zero or negative")


def _ebitda_margin(s: Series, fy: str) -> Value:
    ebitda, revenue = _filed_ebitda(s, fy), s.at("x_revenue", fy)
    if ebitda is None or revenue is None:
        return _no(_NOT_FILED)
    return Value(100 * ebitda / revenue) if revenue > 0 else _no("No revenue in the year")


def _ocf_to_ebitda(s: Series, fy: str) -> Value:
    ebitda, ocf = _filed_ebitda(s, fy), s.at("x_ocf", fy)
    if ebitda is None or ocf is None:
        return _no(_NOT_FILED)
    return Value(ocf / ebitda) if ebitda > 0 else _no("EBITDA is zero or negative")


def _filed_net_debt(s: Series, fy: str) -> float | None:
    v = _filed(s, fy, "x_debt_short", "x_debt_long", "x_cash", "x_bank", "x_current_investments")
    return None if v is None else v[0] + v[1] - v[2] - v[3] - v[4]


def _net_debt_to_ebitda(s: Series, fy: str) -> Value:
    ebitda, debt = _filed_ebitda(s, fy), _filed_net_debt(s, fy)
    if ebitda is None or debt is None:
        return _no(_NOT_FILED)
    return Value(debt / ebitda) if ebitda > 0 else _no("EBITDA is zero or negative")


def valuation(ratio_id: str, series: Series, fy: str, market: dict | None) -> Value:
    """P/E, P/B and EV ÷ EBITDA on one closing price. `market`: the company's row of framework.valuation.universe
    (`mcap` in ₹ crore; `pe` is Screener's, moved to that closing price, None for a loss)."""
    if not market:
        return _no("No recent market value is stored")
    if ratio_id == "pe":
        return Value(market["pe"]) if market.get("pe") else _no("Screener gives no P/E for a loss over the last four quarters")
    if ratio_id == "pb":
        eq = _equity(series, fy)
        return Value(market["mcap"] / eq) if eq is not None and eq > 0 else _no("No positive equity on record")
    ebitda, debt = _filed_ebitda(series, fy), _filed_net_debt(series, fy)
    if ebitda is None or debt is None:
        return _no(_NOT_FILED)
    return Value((market["mcap"] * 1e7 + debt) / ebitda) if ebitda > 0 else _no("EBITDA is zero or negative")


def _entity(key: str, scale: float = 1.0) -> Callable[[Series, str], Value]:
    def f(s: Series, fy: str) -> Value:
        v = s.at(key, fy)
        # filings leave a zero where a figure was not disclosed (banks' consolidated NPA, for one)
        return Value(v * scale) if v else _no(_NOT_FILED)
    return f


ENTITY = {"solvency_ratio": _entity("x_solvency"), "claims_ratio": _entity("x_claims", 100), "combined_ratio": _entity("x_combined", 100),
          "premium_growth": _growth("x_premium", 1), "gross_npa": _entity("x_gnpa", 100), "net_npa": _entity("x_nnpa", 100)}
FORMULAS: dict[str, Callable[[Series, str], Value]] = {
    "roce_avg_5y": _mean_provider("bs_ratio_roce_percent", 5), "opm_avg_5y": _mean_provider("pnl_opm", 5),
    "margin_stability": _margin_stability, "ebit_margin": _ebit_margin, "ocf_to_operating_profit": _ocf_to_op,
    "fcf_to_pat_5y": _fcf_to_pat_5y, "revenue_growth_yoy": _growth("pnl_sales", 1), "revenue_cagr_5y": _growth("pnl_sales", 5),
    "pat_cagr_5y": _growth("pnl_net_profit", 5), "asset_turnover_avg": _asset_turnover, "roe_avg": _roe, "roe_avg_3y": _roe_3y,
    "roa_5y": _roa_5y, "debt_to_equity": _debt_to_equity, "interest_coverage": _interest_coverage, "equity_to_assets": _equity_to_assets,
    "roce_avg_capital": _roce_avg_capital, "ebitda_margin": _ebitda_margin, "ocf_to_ebitda": _ocf_to_ebitda,
    "net_debt_to_ebitda": _net_debt_to_ebitda,
}


def filed_figures(db: Session, company_id: str) -> dict[str, float]:
    """A lender's or insurer's regulatory figures from its latest full-year NSE filing (standalone), where present."""
    s = load(db, [company_id]).get(company_id, {}).get(STANDALONE)
    years = {fy for k in ("x_solvency", "x_combined", "x_claims", "x_premium", "x_gnpa", "x_nnpa") for fy in (s.data.get(k, {}) if s else {})}
    if not years:
        return {}
    return {rid: round(v.value, 2) for rid in ENTITY if (v := compute(rid, s, max(years))).value is not None}


def compute(ratio_id: str, series: Series, fy: str) -> Value:
    """One ratio for one basis and one fiscal year. Reported and current figures are not annual: see `context.py`."""
    r = registry.get(ratio_id)
    if r.kind == "missing":
        return _no(r.why or "Not available")
    if r.kind == "provider":
        v = series.at(r.key or "", fy)
        return Value(v) if v is not None else _no(f"Screener gives no figure for the year to {fy}")
    if r.kind == "calculated":
        return FORMULAS[ratio_id](series, fy)
    if r.kind == "entity":
        if series.basis != STANDALONE:
            raise ValueError(f"{ratio_id} is a figure for the company itself: use its standalone series")
        return ENTITY[ratio_id](series, fy)
    raise ValueError(f"{ratio_id} is not an annual statement ratio")
