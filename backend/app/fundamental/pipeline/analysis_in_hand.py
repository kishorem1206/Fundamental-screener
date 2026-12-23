"""Which analysis the report sections read. On screen: the company's latest completed one. While a report is being written: the
analysis the report is of, finished or not.

The PDF is drawn just before a run is marked complete, so sections that asked for "the latest completed analysis" read the
*previous* one, or on a first run none at all: 30 of 36 first reports had no price chart, no peer-performance chart and no
cash or working-capital lines (23 Dec 2026)."""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from sqlalchemy.orm import Session

from app.infrastructure.database.models import FundamentalAnalysis

_READING: ContextVar[str | None] = ContextVar("analysis_being_reported", default=None)


@contextmanager
def reporting_on(analysis_id: str) -> Iterator[None]:
    token = _READING.set(analysis_id)
    try:
        yield
    finally:
        _READING.reset(token)


def latest(db: Session, stock_id: str) -> FundamentalAnalysis | None:
    chosen = _READING.get()
    if chosen:
        analysis = db.get(FundamentalAnalysis, chosen)
        if analysis is not None and analysis.stock_id == stock_id:
            return analysis
    return (db.query(FundamentalAnalysis).filter_by(stock_id=stock_id, status="COMPLETED")
            .order_by(FundamentalAnalysis.completed_at.desc()).first())
