"""A stock's sector reading, for other pages to show and filter on. Only for showing: no score
reads it. The sector index comes from the mapping every other page uses. A stock with no NSE
index for its sector gets no reading, never a stand-in."""
from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.infrastructure.database.models import MarketIndex, MarketReading, Stock
from app.prices.benchmarks import MARKET, sector_benchmark


def latest(db: Session, benchmark: str = MARKET, timeframe: str = "1D") -> dict[str, dict]:
    day = db.query(func.max(MarketReading.bar_date)).filter(MarketReading.benchmark == benchmark, MarketReading.timeframe == timeframe).scalar()
    if day is None:
        return {}
    labels = dict(db.query(MarketIndex.index_name, MarketIndex.label))
    rows = db.query(MarketReading).filter(MarketReading.benchmark == benchmark, MarketReading.timeframe == timeframe, MarketReading.bar_date == day)
    return {r.index_name: {"index": labels.get(r.index_name, r.index_name), "index_name": r.index_name, "quadrant": r.quadrant, "opportunity": r.opportunity, "price_state": r.price_state,
                           "rs_ratio": float(r.rs_ratio), "rs_momentum": float(r.rs_momentum), "rank": r.rank} for r in rows}


def _view(reading: dict | None, kind: str) -> dict | None:
    return {**reading, "kind": kind} if reading else None


def for_all(db: Session) -> dict[str, dict]:
    reads = latest(db)
    out = {}
    for sid, sector, industry in db.query(Stock.id, Stock.sector, Stock.industry).filter(Stock.is_active.is_(True)):
        b = sector_benchmark(sector, industry)
        view = _view(reads.get(b["index"]), b["kind"])
        if view:
            out[sid] = view
    return out


def for_stock(db: Session, stock: Stock) -> dict | None:
    b = sector_benchmark(stock.sector, stock.industry)
    return _view(latest(db).get(b["index"]), b["kind"])


def in_quadrant(sectors: dict[str, dict], quadrant: str) -> list[str]:
    return [sid for sid, v in sectors.items() if v["quadrant"] == quadrant]
