"""A company's revenue by business segment, by fiscal year.

The segment note in its results filing with NSE comes first (read for the deep report). TradingView's list is used only where
no filing has been read, and only when it covers most of the company's revenue: it left out coal for Coal India, generation
for NTPC and fuel for BPCL, so the report showed "Other", "Surface Transportation Charges" or a 0.3% oil-field business as
the company's segments (23 Dec 2026)."""
from __future__ import annotations

import re

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.fundamental.bie.latest import LATEST_FILED
from app.fundamental.calculations import screener_statements
from app.fundamental.consolidated import choose
from app.infrastructure.database.models import BusinessSegment

_ADJUSTMENT = re.compile(r"^\s*[(]?\s*(less|add|inter[- ]?segment|unallocat|eliminat|share of|exceptional|total)\b|inter[- ]?segment|unallocable", re.I)
MIN_COVERAGE = 0.6
NSE, TRADINGVIEW = "NSE", "TRADINGVIEW"


def _filed(db: Session, company_id: str) -> dict[str, list[dict]]:
    rows = db.execute(text(
        "select distinct on (period_end, statement_type, dimension) period_end, statement_type, dimension, value_num, attributes from bie_facts "
        "where company_id = :c and fact_type = 'segment' and key = 'SegmentRevenue' and period_type = 'FY' and value_num is not null "
        f"and statement_type in ('CONSOLIDATED', 'STANDALONE') order by period_end, statement_type, dimension, {LATEST_FILED}"), {"c": company_id}).all()
    ends: dict[str, list[str]] = {}
    for r in rows:
        ends.setdefault(r.statement_type, []).append(r.period_end.isoformat())
    basis = choose(ends)
    out: dict[str, list[dict]] = {}
    for r in rows:
        if r.statement_type != basis or float(r.value_num) <= 0 or _ADJUSTMENT.search(r.dimension or "") \
                or not (r.attributes or {}).get("is_business_segment", True):
            continue
        out.setdefault(r.period_end.isoformat(), []).append({"name": r.dimension, "revenue": float(r.value_num)})
    return out


def yearly(db: Session, company_id: str) -> dict:
    """{"source": "NSE" | "TRADINGVIEW" | None, "years": {year end: [{"name", "revenue" in rupees}] largest first}}"""
    years, source = _filed(db, company_id), NSE
    if not years:
        source = TRADINGVIEW
        for s in db.query(BusinessSegment).filter_by(company_id=company_id).all():
            years.setdefault(str(s.fiscal_year), []).append({"name": s.segment_name, "revenue": float(s.revenue)})
        stmts = screener_statements.load(db, company_id) if years else None
        for year in list(years):
            sales = ((stmts or {}).get("rows") or {}).get(year, {}).get("sales")
            if sales and sum(r["revenue"] for r in years[year]) < MIN_COVERAGE * sales * screener_statements.CR:
                del years[year]
    if not years:
        return {"source": None, "years": {}}
    return {"source": source, "years": {y: sorted(rows, key=lambda r: -r["revenue"]) for y, rows in sorted(years.items())}}
