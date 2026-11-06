"""A stock's trendline reading in one line, for other pages to show beside their own scores.
Only for showing: no other score reads it."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.infrastructure.database.models import TrendlineScore

ACTIVE = ("PRE_BREAKOUT", "DEVELOPING", "BREAKING_OUT", "CONFIRMED")
_RANK = {"PRE_BREAKOUT": 0, "CONFIRMED": 1, "BREAKING_OUT": 2, "DEVELOPING": 3}


def _view(t: TrendlineScore) -> dict:
    return {"status": t.status, "timeframe": t.timeframe, "distance_pct": float(t.distance_pct), "pressure": float(t.pressure) if t.pressure is not None else None}


def best(rows: list[TrendlineScore]) -> dict | None:
    """The strongest active reading of a stock's timeframes, weekly first when level."""
    live = sorted((t for t in rows if t.status in ACTIVE), key=lambda t: (_RANK[t.status], t.timeframe != "1W"))
    return _view(live[0]) if live else None


def for_all(db: Session) -> dict[str, dict]:
    by_stock: dict[str, list[TrendlineScore]] = {}
    for t in db.query(TrendlineScore).filter(TrendlineScore.status.in_(ACTIVE)):
        by_stock.setdefault(t.stock_id, []).append(t)
    return {sid: best(rows) for sid, rows in by_stock.items()}


def for_stock(db: Session, stock_id: str) -> dict | None:
    return best(db.query(TrendlineScore).filter(TrendlineScore.stock_id == stock_id).all())
