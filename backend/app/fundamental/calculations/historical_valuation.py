"""Historical valuation position — Architecture v2 Stage 4.

Answers "is the current P/E expensive relative to THIS COMPANY's own
history," not just an absolute cutoff — the gap Architecture v2
chatgpt.md's source doc emphasizes most heavily (section 13). Pure
deterministic statistics over app/ingestion/valuation_history_client.py's
stored rows; the LLM layer explains this, it doesn't compute it, per the
doc's System A/B/C separation (section 20).
"""
from __future__ import annotations

import statistics
from types import SimpleNamespace

from sqlalchemy.orm import Session

from app.infrastructure.database.models import ValuationHistory

# Premium/discount beyond this many percentage points from the historical
# median is labeled EXPENSIVE/CHEAP rather than FAIR. Symmetric, deliberately
# simple — a company-specific band would need more history than most stocks
# here have yet.
_BAND_PCT = 15.0


def _percentile_rank(value: float, population: list[float]) -> float:
    """% of `population` at or below `value` — 100 means the current value
    is the highest ever seen, 0 means the lowest."""
    if not population:
        return 50.0
    below_or_equal = sum(1 for v in population if v <= value)
    return round(below_or_equal / len(population) * 100, 1)


def _position(current: float, median: float) -> tuple[float, str]:
    premium_pct = round((current - median) / median * 100, 1) if median else 0.0
    if premium_pct > _BAND_PCT:
        label = "EXPENSIVE"
    elif premium_pct < -_BAND_PCT:
        label = "CHEAP"
    else:
        label = "FAIR"
    return premium_pct, label


def current_multiples(db: Session, company_id: str) -> dict:
    """{"pe", "pb"} today: Screener's P/E, and the market cap over Screener's latest equity."""
    from app.fundamental.calculations import screener_pe, screener_statements
    from app.infrastructure.database.models import Stock

    stock = db.get(Stock, company_id)
    stmts = screener_statements.load(db, company_id)
    market = screener_statements.market_ratios({"market_cap": float(stock.market_cap)}, stmts) if stock and stock.market_cap and stmts else {}
    return {"pe": screener_pe.for_stock(db, company_id)["pe"], "pb": market.get("price_to_book")}


def _book_values(db: Session, company_id: str) -> dict[str, float | None] | None:
    """{year end: book value a share, on today's share count}, or None when Screener's statements are not on file."""
    from app.reporting.research_more import annual_per_share

    rows = annual_per_share(db, company_id)
    return {str(end): bv for end, _, bv in rows} if rows else None


def past_years(db: Session, company_id: str) -> list[SimpleNamespace]:
    """The stored years, oldest first. The only way to read `ValuationHistory`: a price, P/E or P/B is left blank when its price is
    from after the year end. A company listed later has no price for that year; Lohia Corp's FY25 P/E of 48 was its price of 31 July
    2026, the day after it listed, over the profit of a year that had ended sixteen months before (26 Dec 2026: 164 of 650 rows).

    The book value a share is put on today's share count, as the stored prices are. The stored one is that of its day, so after a bonus
    or a split the P/B of every earlier year was too low by its ratio (HDFC Bank FY25 1.34x for 2.7x, Bajaj Finance 1.13x for 5.7x)."""
    today = _book_values(db, company_id)
    out = []
    for r in db.query(ValuationHistory).filter_by(company_id=company_id).order_by(ValuationHistory.period_end).all():
        in_time = bool(r.price_date) and str(r.price_date) <= str(r.period_end)
        row = SimpleNamespace(**{f: getattr(r, f) for f in ("period_end", "eps", "eps_source", "book_value_per_share", "bvps_source")},
                              **{f: getattr(r, f) if in_time else None for f in ("price", "price_date", "pe", "pb")})
        if today is not None:       # a year Screener's statements do not hold has no figure on today's shares: blank, not guessed
            row.book_value_per_share = today.get(str(r.period_end))
            row.bvps_source = "SCREENER" if row.book_value_per_share is not None else None
            row.pb = round(float(row.price) / row.book_value_per_share, 2) if row.price is not None and (row.book_value_per_share or 0) > 0 else None
        out.append(row)
    return out


def compute_valuation_position(
    db: Session, company_id: str, current_pe: float | None, current_pb: float | None = None
) -> dict:
    """Historical P/E and (if available) P/B context for the given current
    values. `years_of_data` tells the caller how much history this is
    actually based on — this is rarely a true "10 years" (see
    valuation_history_client.py's module docstring on yfinance's shallow
    EPS depth for Indian stocks), so every result states its own depth
    rather than implying a fixed window."""
    rows = past_years(db, company_id)

    pe_history = [float(r.pe) for r in rows if r.pe is not None]
    pb_history = [float(r.pb) for r in rows if r.pb is not None]

    result: dict = {
        "years_of_data": len({r.period_end for r in rows if r.price is not None}),
        "pe": None,
        "pb": None,
    }

    if current_pe is not None and pe_history:
        median_pe = round(statistics.median(pe_history), 2)
        premium_pct, position = _position(current_pe, median_pe)
        result["pe"] = {
            "current": round(current_pe, 2),
            "median": median_pe,
            "min": round(min(pe_history), 2),
            "max": round(max(pe_history), 2),
            "percentile": _percentile_rank(current_pe, pe_history),
            "premium_to_median_pct": premium_pct,
            "position": position,
            "sample_size": len(pe_history),
        }

    if current_pb is not None and pb_history:
        median_pb = round(statistics.median(pb_history), 2)
        premium_pct, position = _position(current_pb, median_pb)
        result["pb"] = {
            "current": round(current_pb, 2),
            "median": median_pb,
            "min": round(min(pb_history), 2),
            "max": round(max(pb_history), 2),
            "percentile": _percentile_rank(current_pb, pb_history),
            "premium_to_median_pct": premium_pct,
            "position": position,
            "sample_size": len(pb_history),
        }

    return result
