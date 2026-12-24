"""Market & Macro page (app/markets/macro/): context only, nothing here feeds a score."""
from fastapi import APIRouter, Depends

from app.auth import CurrentUser, current_user

from app.infrastructure.database.client import get_db
from app.markets.macro import results
from app.markets.macro.overview import overview

router = APIRouter(prefix="/api/macro")


def _held(db, user_id: int) -> set[str]:
    """The stocks this person holds (each person sees "held" only for their own portfolio)."""
    from app.infrastructure.database.models import PortfolioHolding

    return {sid for (sid,) in db.query(PortfolioHolding.stock_id).filter(PortfolioHolding.user_id == user_id,
                                                                         PortfolioHolding.stock_id.isnot(None)).distinct()}


@router.get("/results-calendar")
def results_calendar(month: str | None = None, user: CurrentUser = Depends(current_user)):
    """A month of results dates, and how the daily re-reads are getting on. `month`: YYYY-MM."""
    from datetime import date

    from sqlalchemy import func

    from app.infrastructure.database.models import ResultsCalendar as RC

    db = get_db()
    try:
        today = date.today()
        year, mon = (int(x) for x in month.split("-")) if month else (today.year, today.month)
        start, end = date(year, mon, 1), date(year + mon // 12, mon % 12 + 1, 1)
        held = _held(db, user.id)
        days: dict[str, dict] = {}
        for sid, on in db.query(RC.stock_id, RC.board_date).filter(RC.board_date >= start, RC.board_date < end):
            d = days.setdefault(on.isoformat(), {"date": on.isoformat(), "count": 0, "held": 0})
            d["count"] += 1
            d["held"] += sid in held
        counts = dict(db.query(RC.status, func.count()).filter(RC.board_date < today).group_by(RC.status).all())
        first, last = db.query(func.min(RC.board_date), func.max(RC.board_date)).one()
        return {"month": f"{year:04d}-{mon:02d}", "today": today.isoformat(), "days": sorted(days.values(), key=lambda d: d["date"]),
                "first": first.isoformat()[:7] if first else None, "last": last.isoformat()[:7] if last else None,
                "updated": counts.get("DONE", 0), "waiting": counts.get("PENDING", 0), "gave_up": counts.get("GAVE_UP", 0)}
    finally:
        db.close()


@router.get("/results-calendar/day")
def results_day(on: str, user: CurrentUser = Depends(current_user)):
    """One date's results: holdings first, then strong fundamentals, then the rest."""
    from datetime import date

    db = get_db()
    try:
        return {"date": on, "stocks": results.day(db, date.fromisoformat(on), _held(db, user.id))}
    finally:
        db.close()


@router.get("/overview")
def macro_overview():
    db = get_db()
    try:
        return overview(db)
    finally:
        db.close()


@router.get("/watch")
def macro_watch():
    """World indices, GIFT Nifty, currencies, commodities and Indian ADRs, kept a minute."""
    from app.markets.macro.watch import watch

    return watch()
