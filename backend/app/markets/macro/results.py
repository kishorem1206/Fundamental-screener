"""One date of the results calendar: who reports, what was expected and what came."""
from __future__ import annotations

from collections.abc import Collection
from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.fundamental.framework.screener_series import quarterly
from app.fundamental.results.estimates import different_basis, doubtful
from app.infrastructure.database.models import ResultsCalendar, Stock

STRONG_FUNDAMENTAL = 70


def _num(v) -> float | None:
    return float(v) if v is not None else None


def _group(held: bool, fundamental: float | None) -> str:
    return "held" if held else "strong" if fundamental is not None and fundamental >= STRONG_FUNDAMENTAL else "other"


def _surprise(actual: float | None, estimate: float | None) -> float | None:
    return None if actual is None or not estimate else round((actual - estimate) / abs(estimate) * 100, 1)


def day(db: Session, on: date, held: Collection[str] = ()) -> list[dict]:
    """Holdings first, then strong fundamentals, then the rest. `held`: the stocks of the person who asks, for the page only."""
    rows = db.query(ResultsCalendar, Stock).join(Stock, Stock.id == ResultsCalendar.stock_id).filter(ResultsCalendar.board_date == on).all()
    scores = {sid: (_num(f), _num(q), c) for sid, f, q, c in db.execute(text(
        "select distinct on (stock_id) stock_id, fundamental, quality, classification from fw_scores where stock_id = any(:ids) "
        "order by stock_id, as_of desc, (basis = 'FULL') desc"), {"ids": [s.id for _, s in rows]})} if rows else {}
    out = []
    for r, s in rows:
        fundamental, quality, classification = scores.get(s.id, (None, None, None))
        actual_eps = actual_sales = None
        if r.status == "DONE" and r.quarter:
            row = quarterly(db, s.id)["rows"].get(r.quarter) or {}
            actual_eps, actual_sales = row.get("eps"), row.get("sales")
        is_held, wild, other = s.id in held, doubtful(_num(r.eps_low), _num(r.eps_high)), different_basis(actual_eps, _num(r.eps_actual_yahoo))
        out.append({"symbol": s.symbol, "company_name": s.company_name, "basic_industry": s.basic_industry, "group": _group(is_held, fundamental),
                    "held": is_held, "fundamental": fundamental, "quality": quality, "classification": classification, "status": r.status, "quarter": r.quarter,
                    "eps_estimate": _num(r.eps_estimate), "eps_low": _num(r.eps_low), "eps_high": _num(r.eps_high), "eps_year_ago": _num(r.eps_year_ago), "eps_analysts": r.eps_analysts,
                    "revenue_estimate_cr": _num(r.revenue_estimate_cr), "revenue_year_ago_cr": _num(r.revenue_year_ago_cr), "revenue_analysts": r.revenue_analysts,
                    "actual_eps": actual_eps, "actual_sales_cr": actual_sales, "eps_doubtful": wild, "eps_actual_yahoo": _num(r.eps_actual_yahoo), "eps_different_basis": other,
                    "eps_surprise_pct": None if wild or other else _surprise(actual_eps, _num(r.eps_estimate)), "revenue_surprise_pct": _surprise(actual_sales, _num(r.revenue_estimate_cr)), "market_cap": _num(s.market_cap)})
    return sorted(out, key=lambda x: (not x["held"], -(x["fundamental"] if x["fundamental"] is not None else -1), -(x["market_cap"] or 0)))
