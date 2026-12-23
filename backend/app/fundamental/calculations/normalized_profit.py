"""Reported → normalized profit bridge (R4, docs/analysis/trade-reference/IMPLEMENTATION_ROADMAP.md).

Some reported profit can come from unusually large other income (a one-off gain, a big treasury year). This bridge
takes that part out, after tax, and shows a P/E on what is left. It is labelled "normalized" beside the reported
P/E, which stays as it is. It replaces nothing: the framework's `core_ttm` (which drops a one-off *quarter*) and P&L
Intelligence's income-quality checks are unchanged.

**Rule:**
  - one-off other income = max(0, other income (TTM) − 1.5 × median(other income, the last five fiscal years))
  - normalized profit    = reported net profit (TTM) − one-off × (1 − tax rate (TTM))
  - normalized P/E       = Screener's P/E × reported profit ÷ normalized profit; none when either profit is ≤ 0.
                           So it equals the reported P/E when nothing is taken out.
  - tax rate             = TTM where filed, else the latest fiscal year's

Inputs are Screener's stored figures, consolidated first, one value per period (the latest retrieved), the same
selection as peer_stats. At least three fiscal years of other income are needed for the median.

**What it flags.** Other income above 1.5 × its own five-year median: unusual size, not a proven one-off. Other income
that rises steadily with a growing cash pile can be flagged too, which is why the screen shows the median and the
threshold beside the result.

**Not for lenders.** A bank's or NBFC's other income is fee income, part of the business, so the bridge is not built
for them.

**Limits.** One-offs booked inside operating lines are not caught here. P&L Intelligence's income-quality checks
cover those.
"""
from __future__ import annotations

import statistics

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.fundamental.calculations.statement_type_resolution import choose_basis

KEYS = ["pnl_other_income", "pnl_net_profit", "pnl_tax_pct", "sr_market_cap", "sr_pe_ratio"]
MULTIPLE = 1.5


def bridge(series: dict[str, list[tuple[str, float]]]) -> dict | None:
    """`series`: key → [(period, value)] newest first, TTM first (peer_stats._choose output for one company)."""
    def ttm(key: str) -> float | None:
        return next((v for p, v in series.get(key, []) if p.upper() == "TTM"), None)

    annual = [v for p, v in series.get("pnl_other_income", []) if p.upper() != "TTM"][:5]
    oi, pat = ttm("pnl_other_income"), ttm("pnl_net_profit")
    tax = ttm("pnl_tax_pct")
    if tax is None:   # Screener files the tax rate by fiscal year: the latest one
        tax = next((v for p, v in series.get("pnl_tax_pct", []) if p.upper() != "TTM"), None)
    if oi is None or pat is None or len(annual) < 3:
        return None
    med = statistics.median(annual)
    one_off = max(0.0, oi - MULTIPLE * med) if med > 0 else max(0.0, oi)
    rate = (tax if tax is not None else 25.0) / 100
    normalized = pat - one_off * (1 - rate)
    mcap = next((v for _, v in series.get("sr_market_cap", [])), None)
    pe = next((v for _, v in series.get("sr_pe_ratio", [])), None)
    return {"other_income_ttm": oi, "other_income_median_5y": med, "years": len(annual), "threshold": MULTIPLE * med, "one_off": one_off,
            "tax_rate_pct": rate * 100, "tax_assumed": tax is None, "reported_profit": pat, "one_off_after_tax": one_off * (1 - rate),
            "normalized_profit": normalized, "market_cap": mcap,
            # Screener's own P/E scaled by the adjustment, so it equals the reported P/E when nothing is taken out
            "normalized_pe": pe * pat / normalized if pe and pat > 0 and normalized > 0 else None, "reported_pe": pe}


def for_stock(db: Session, stock_id: str) -> dict | None:
    from app.fundamental.framework.peer_stats import _choose, is_lender
    from app.infrastructure.database.models import Stock
    stock = db.get(Stock, stock_id)
    if stock is None or is_lender(db, stock):
        return None
    rows = db.execute(text("select company_id, metric_key, period, statement_type, value, retrieved_at from fa_metric_data_points "
                           "where company_id = :c and metric_key = any(:k)"), {"c": stock_id, "k": KEYS}).all()
    # one basis for every input (consolidated when the company files consolidated profit), so the lines add up
    basis = choose_basis({b: [r[2] for r in rows if r[1] == "pnl_net_profit" and r[3] == b and len(r[2] or "") == 10] for b in ("CONSOLIDATED", "STANDALONE")})
    rows = [r for r in rows if r[3] == basis or r[1].startswith("sr_")]       # Screener's headline figures carry no basis of their own
    series = _choose(rows).get(stock_id)
    if series:
        from app.fundamental.calculations import screener_pe
        now = screener_pe.for_stock(db, stock_id)       # the P/E every other page shows; none for a loss
        if now["as_of"]:
            series["sr_pe_ratio"] = [(now["as_of"], now["pe"])] if now["pe"] else []
    out = bridge(series) if series else None
    return {**out, "basis": basis.lower()} if out else None
