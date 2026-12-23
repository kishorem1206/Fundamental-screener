"""Governance/integrity read + trigger endpoints — Architecture v2 Stage 3.
Sector-agnostic (unlike app/routes/analysis/banking_data.py): shareholding pattern is
filed by every listed company, not just banks.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.infrastructure.database.client import get_db
from app.fundamental.calculations import governance_scoring, promoter_holding
from app.infrastructure.database.models import ShareholdingScreener, Stock
from app.logger import logger

router = APIRouter(prefix="/api/governance")


def _shareholding_screener_to_dict(row: ShareholdingScreener) -> dict:
    return {
        "period_end": row.period_end,
        "promoter_pct": float(row.promoter_pct) if row.promoter_pct is not None else None,
        "fii_pct": float(row.fii_pct) if row.fii_pct is not None else None,
        "dii_pct": float(row.dii_pct) if row.dii_pct is not None else None,
        "public_pct": float(row.public_pct) if row.public_pct is not None else None,
        "shareholder_count": row.shareholder_count,
        "retrieved_at": row.retrieved_at.isoformat(),
    }


@router.get("/{company_id:path}/credit-ratings")
def get_credit_ratings(company_id: str):
    """What the rating agencies say, for the full analysis report. Never used in any score."""
    from app.fundamental.risk.record import credit_for_stock

    db = get_db()
    try:
        return credit_for_stock(db, company_id)
    finally:
        db.close()


@router.get("/{company_id:path}/shareholding")
def get_shareholding_history(company_id: str):
    """Promoter, FII, DII and public % by quarter from Screener, with the pledge from NSE's filing; newest first."""
    db = get_db()
    try:
        return {"company_id": company_id, "shareholding": promoter_holding.history(db, company_id)}
    finally:
        db.close()


@router.get("/{company_id:path}/shareholding-screener")
def get_shareholding_screener_history(company_id: str):
    """Screener's quarterly and yearly shareholding tables, newest first (the app's promoter holding). Screener has no
    pledge figure: /shareholding adds NSE's."""
    db = get_db()
    try:
        rows = (
            db.query(ShareholdingScreener)
            .filter_by(company_id=company_id)
            .order_by(ShareholdingScreener.period_end.desc())
            .all()
        )
        quarterly = [_shareholding_screener_to_dict(r) for r in rows if r.frequency == "quarterly"]
        yearly = [_shareholding_screener_to_dict(r) for r in rows if r.frequency == "yearly"]
        return {
            "company_id": company_id,
            "disclaimer": "Source: Screener.in. No pledge figure.",
            "quarterly": quarterly,
            "yearly": yearly,
        }
    finally:
        db.close()


@router.get("/{company_id:path}/events")
def get_governance_events(company_id: str):
    """Governance flags, newest first: pledges from NSE's filings, falls in promoter holding from Screener's quarters."""
    db = get_db()
    try:
        return {"company_id": company_id, "events": governance_scoring.events(db, company_id)}
    finally:
        db.close()


@router.post("/{company_id:path}/ingest")
def trigger_shareholding_ingest(company_id: str, quarters: int = 8):
    """Fetch/refresh shareholding history and re-run event detection for one
    company, synchronously (a handful of NSE calls — fast enough not to
    need a background task, unlike the multi-quarter OCR backfills). Also
    refreshes the supplementary Screener.in trend data in the same call."""
    from app.ingestion.shareholding_client import ingest_shareholding
    from app.ingestion.screener_shareholding_client import ingest_screener_shareholding

    db = get_db()
    try:
        stock = db.query(Stock).filter_by(id=company_id).first()
        if stock is None:
            raise HTTPException(status_code=404, detail=f"Stock {company_id} not found")
        result = ingest_shareholding(db, company_id=company_id, symbol=stock.symbol, quarters=quarters)
        result["screener"] = ingest_screener_shareholding(db, company_id=company_id, symbol=stock.symbol)
        db.commit()
        return result
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        logger.warning("governance: ingest trigger failed", company_id=company_id, error=str(e))
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        db.close()
