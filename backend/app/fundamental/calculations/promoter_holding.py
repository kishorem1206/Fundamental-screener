"""Promoter holding: Screener.in's quarterly shareholding table is the single source for every figure the app shows or
scores (user, 23 Dec 2026: "PE, ROCE and promoter holdings should be same as in Screener"). NSE's own filing is read
only for what Screener does not carry, the pledge.

A fall is flagged only between two consecutive quarters, and says which two. Until 23 Dec 2026 it was worked out from
the NSE rows on file, compared one after the other without looking at the gap. NSE's list was sorted by its text date
("30-JUN-2026"), so mostly December and March quarters were kept, and a change over six months or a year was reported
as a drop "in one quarter" and cost points (Airtel, IndiGo: 6.0 points each). 32 of the 35 stored falls were wrong
this way. Falls are now worked out here on every read, so those old rows are never used again."""
from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from app.infrastructure.database.models import Shareholding, ShareholdingScreener
from app.fundamental.calculations.display import shown

SOURCE_LABEL = "Screener.in (shareholding pattern)"
DECLINE_EVENT = "PROMOTER_HOLDING_DECLINE"
DECLINE_POINTS = 1.0        # a fall of at least this many percentage points between two consecutive quarters
SEVERE_POINTS = 3.0
_QUARTER_DAYS = 100         # two quarter ends are 90 to 92 days apart


def quarters(db: Session, company_id: str) -> list[ShareholdingScreener]:
    """Screener's quarterly rows, oldest first."""
    return (db.query(ShareholdingScreener).filter_by(company_id=company_id, frequency="quarterly")
            .order_by(ShareholdingScreener.period_end).all())


def _month(period_end: str) -> str:
    return date.fromisoformat(str(period_end)).strftime("%b %Y")


def declines(rows: list) -> list[dict]:
    """Falls of at least one point between two consecutive quarters, oldest first. `rows` have `period_end` and
    `promoter_pct`."""
    known = [r for r in rows if r.promoter_pct is not None]
    out = []
    for prev, curr in zip(known, known[1:]):
        if (date.fromisoformat(str(curr.period_end)) - date.fromisoformat(str(prev.period_end))).days > _QUARTER_DAYS:
            continue
        before, now = float(prev.promoter_pct), float(curr.promoter_pct)
        fall = before - now
        if fall < DECLINE_POINTS:
            continue
        out.append({
            "event_type": DECLINE_EVENT, "severity": "HIGH" if fall >= SEVERE_POINTS else "MEDIUM", "event_date": str(curr.period_end),
            "description": f"Promoter holding fell from {shown(before, 2)}% ({_month(prev.period_end)}) to {shown(now, 2)}% ({_month(curr.period_end)}), "
                           f"{shown(fall, 2)} percentage points in one quarter.",
            "evidence": {"prior_period": str(prev.period_end), "prior_promoter_pct": before, "current_period": str(curr.period_end),
                         "current_promoter_pct": now, "change_pct_points": round(-fall, 3), "source": SOURCE_LABEL},
        })
    return out


def history(db: Session, company_id: str) -> list[dict]:
    """Newest first: Screener's promoter, FII, DII and public holding, with NSE's pledge for the quarters it was read."""
    pledge = {str(r.period_end): r for r in db.query(Shareholding).filter_by(company_id=company_id)}

    def num(v) -> float | None:
        return float(v) if v is not None else None

    out = []
    for r in reversed(quarters(db, company_id)):
        nse = pledge.get(str(r.period_end))
        out.append({"period_end": str(r.period_end), "promoter_pct": num(r.promoter_pct), "fii_pct": num(r.fii_pct), "dii_pct": num(r.dii_pct),
                    "public_pct": num(r.public_pct), "pledge_pct": num(nse.pledge_pct) if nse else None, "source": SOURCE_LABEL,
                    "pledge_source_url": nse.source_url if nse else None, "retrieved_at": r.retrieved_at.isoformat() if r.retrieved_at else None})
    return out
