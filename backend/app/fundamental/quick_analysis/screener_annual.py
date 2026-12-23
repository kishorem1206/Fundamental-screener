"""Screener first, Yahoo as fallback — the same order the full analysis uses.

`refresh()` reads a company's two Screener pages once (app/ingestion/
screener_pages.py) and runs the existing Screener ingests over them, writing
the same ledger rows a full analysis writes: about 12 years of annual P&L,
balance sheet, cash flow and ratios, the quarterly results, shareholding and
the top-ratio strip. `apply()` then runs the full analysis's own
`apply_screener_primary_overrides()` on the Yahoo-computed metrics, so a
Screener figure replaces the Yahoo one wherever Screener has it.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.infrastructure.database.models import MetricDataPoint, Stock
from app.ingestion.pnl_history_client import ingest_pnl_history
from app.ingestion.quarterly_results_client import ingest_quarterly_results
from app.ingestion.screener_client import (
    SOURCE, ingest_balance_sheet, ingest_cash_flow, ingest_ratios, ingest_statement_schedules, ingest_top_ratios,
)
from app.ingestion.screener_pages import prefetched
from app.ingestion.screener_shareholding_client import ingest_screener_shareholding
from app.logger import logger

FRESH_DAYS = 7


def _cash_and_working_capital(db: Session, company_id: str, symbol: str) -> list:
    """Cash, inventories, receivables, payables and the outside shareholders' interest: the two breakdowns a bulk run needs
    (net debt and enterprise value on Screener's own basis)."""
    return ingest_statement_schedules(db, company_id, symbol, parents=("Other Assets", "Other Liabilities"))


_STEPS = (
    ("annual P&L", ingest_pnl_history), ("balance sheet", ingest_balance_sheet), ("cash flow", ingest_cash_flow),
    ("ratios", ingest_ratios), ("quarterly results", ingest_quarterly_results),
    ("shareholding", ingest_screener_shareholding), ("top ratios", ingest_top_ratios),
    ("cash and working capital", _cash_and_working_capital),
)


def last_read(db: Session, company_id: str) -> datetime | None:
    return (db.query(func.max(MetricDataPoint.retrieved_at))
            .filter(MetricDataPoint.company_id == company_id, MetricDataPoint.metric_key == "pnl_sales",
                    MetricDataPoint.source == SOURCE).scalar())


def refresh(db: Session, stock: Stock, max_age_days: float = FRESH_DAYS) -> dict:
    """Never raises. Skips a company read within `max_age_days`."""
    seen = last_read(db, stock.id)
    if seen and seen > datetime.now(timezone.utc) - timedelta(days=max_age_days):
        return {"skipped": "fresh", "last_read": seen.isoformat()}
    out: dict = {}
    with prefetched(stock.symbol) as pages:
        if all(isinstance(p, Exception) for p in pages.values()):
            return {"error": str(next(iter(pages.values())))}
        for name, step in _STEPS:
            try:
                step(db, company_id=stock.id, symbol=stock.symbol)
                db.commit()
                out[name] = "ok"
            except Exception as exc:  # noqa: BLE001 — one section failing must not lose the others
                db.rollback()
                out[name] = f"failed: {exc}"[:160]
                logger.warning("screener annual refresh step failed", symbol=stock.symbol, step=name, error=str(exc))
    return out


def apply(metrics: dict, db: Session, company_id: str, sector_framework: str) -> dict:
    from app.fundamental.calculations.screener_metrics_override import apply_screener_primary_overrides

    return apply_screener_primary_overrides(metrics, db, company_id, sector_name=sector_framework)
