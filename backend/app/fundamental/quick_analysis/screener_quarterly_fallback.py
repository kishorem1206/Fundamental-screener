"""Screener's quarterly results for quick analysis's quarterly growth score.
Read first since 23 Dec 2026: Yahoo stopped sending quarterly revenue and EPS
for Indian companies, which left its own version
(`fundamental/quick_analysis/quarterly_growth.py`, now the fallback) with
profit alone. It began on 2026-09-28 as a consolidated-only fallback at the
user's request, so that a group is never judged on its parent's own results.
That still holds: standalone results are read only for a company that files no
consolidated ones (or stopped, years ago), where they are its only results. If
Screener doesn't have enough quarters, this returns None.

DB-first, ingest-on-miss (2026-09-28 follow-up correction — the first
version of this module fetched Screener live on every call, every scan;
the user pointed out that's needlessly slow on a repeat scan). Reads the
`qtr_*` ledger first (`app.fundamental.calculations.quarterly_growth.compute_quarterly_growth()`
— the SAME function the full pipeline uses); only on a genuine miss does it
call `quarterly_results_client.py::ingest_quarterly_results()` (the
existing, already-tested Screener ingestion path — persists to
`fa_metric_data_points`, both statement types, same as a full analysis
would) and then re-read from the now-populated ledger. A later manual
re-scan of the same company finds the ledger already populated and never
re-fetches Screener at all, until the whole scoring run is re-triggered."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.fundamental.calculations.quarterly_growth import compute_quarterly_growth as _compute_from_ledger
from app.logger import logger


def compute_quarterly_growth_from_screener(db: Session, company_id: str, symbol: str, screener_pacer=None) -> dict | None:
    """None on any fetch failure or insufficient data (from the ledger OR
    from a fresh Screener ingest) — never raises. Commits after a fresh
    ingest (matching every other ingestion call site's convention); rolls
    back and returns None if the ingest itself fails.

    `screener_pacer` (optional — an `app.fundamental.quick_analysis.runner._Pacer`
    instance, shared across a bulk run's worker threads): paces the ingest
    call below. Real 429s confirmed live 2026-09-29 without this — a
    `--force` full rescore fires this fallback for nearly every company,
    and 4 worker threads hitting Screener with no shared pacing is the
    exact failure mode the Yahoo-side `_Pacer` already exists to prevent."""
    result = _compute_from_ledger(db, company_id)
    if result is not None:
        return result

    if screener_pacer is not None:
        screener_pacer.wait_turn()
    try:
        from app.ingestion.quarterly_results_client import ingest_quarterly_results
        ingest_quarterly_results(db, company_id=company_id, symbol=symbol)
        db.commit()
    except Exception as e:
        db.rollback()
        logger.warning("quick_analysis: Screener quarterly fallback ingest failed", symbol=symbol, error=str(e))
        return None

    return _compute_from_ledger(db, company_id)
