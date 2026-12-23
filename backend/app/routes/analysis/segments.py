"""Business segment revenue by fiscal year, read-only: the company's own filing first (fundamental/calculations/business_segments.py)."""
from __future__ import annotations

from fastapi import APIRouter

from app.fundamental.calculations import business_segments
from app.infrastructure.database.client import get_db

router = APIRouter(prefix="/api/segments")


@router.get("/{company_id:path}")
def get_business_segments(company_id: str):
    db = get_db()
    try:
        found = business_segments.yearly(db, company_id)
        return {
            "company_id": company_id,
            "source": found["source"],
            "segments": [{"segment_name": r["name"], "fiscal_year": year, "revenue": r["revenue"], "currency": "INR"}
                         for year, rows in found["years"].items() for r in rows],
        }
    finally:
        db.close()
