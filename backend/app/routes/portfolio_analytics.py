"""Trade analytics for the signed-in person (app/portfolio/trade_reports.py). Dates are YYYY-MM-DD;
`from`/`to` limit a report to sales (or trades) in that period."""
from datetime import date

from fastapi import APIRouter, Body, Depends, HTTPException, Query

from app.auth import CurrentUser, current_user
from app.infrastructure.database.client import get_db
from app.portfolio import trade_reports as tr

router = APIRouter(prefix="/api/portfolio/analytics")


def _day(v: str | None) -> date | None:
    if not v:
        return None
    try:
        return date.fromisoformat(v)
    except ValueError:
        raise HTTPException(422, f"'{v}' is not a date (YYYY-MM-DD)") from None


def _run(fn, *args, **kwargs):
    db = get_db()
    try:
        return fn(db, *args, **kwargs)
    finally:
        db.close()


@router.get("/overview")
def overview(start: str | None = Query(None, alias="from"), end: str | None = Query(None, alias="to"), symbol: str | None = None,
             user: CurrentUser = Depends(current_user)):
    return _run(tr.overview, user.id, _day(start), _day(end), symbol)


@router.get("/holdings")
def holdings(sector: str | None = None, show: str | None = None, user: CurrentUser = Depends(current_user)):
    return _run(tr.holdings, user.id, sector, show)


@router.get("/journal")
def journal(start: str | None = Query(None, alias="from"), end: str | None = Query(None, alias="to"), symbol: str | None = None,
            result: str | None = None, period: str | None = None, page: int = 1, limit: int = 50, user: CurrentUser = Depends(current_user)):
    return _run(tr.journal, user.id, _day(start), _day(end), symbol, result, period, page, limit)


@router.get("/performance")
def performance(start: str | None = Query(None, alias="from"), end: str | None = Query(None, alias="to"), symbol: str | None = None,
                user: CurrentUser = Depends(current_user)):
    return _run(tr.performance, user.id, _day(start), _day(end), symbol)


@router.get("/tax")
def tax(fy: str | None = None, user: CurrentUser = Depends(current_user)):
    return _run(tr.tax, user.id, fy)


@router.get("/anomalies")
def anomalies(user: CurrentUser = Depends(current_user)):
    return {"anomalies": _run(tr.anomalies, user.id)}


@router.post("/anomalies/fix")
def fix_anomaly(symbol: str = Body(...), trades: list[dict] = Body(...), user: CurrentUser = Depends(current_user)):
    added = _run(tr.add_missing_trades, user.id, symbol, trades)
    if not added:
        raise HTTPException(400, "No trade could be read: each needs trade_date, trade_type (BUY or SELL), quantity and price")
    return {"added": added}


@router.get("/behaviour")
def behaviour(user: CurrentUser = Depends(current_user)):
    return _run(tr.behaviour, user.id)


@router.get("/alpha")
def alpha(user: CurrentUser = Depends(current_user)):
    return _run(tr.alpha, user.id)


@router.get("/market-comparison")
def market_comparison(user: CurrentUser = Depends(current_user)):
    return _run(tr.market_comparison, user.id)


@router.get("/strategy")
def strategy(user: CurrentUser = Depends(current_user)):
    return _run(tr.strategy, user.id)


@router.get("/stocks")
def stocks(sort: str = "profit", limit: int | None = None, user: CurrentUser = Depends(current_user)):
    return {"stocks": _run(tr.stocks, user.id, sort, limit)}


@router.get("/equity-curve")
def equity_curve(start: str | None = Query(None, alias="from"), end: str | None = Query(None, alias="to"), symbol: str | None = None,
                 user: CurrentUser = Depends(current_user)):
    return {"points": _run(tr.equity_curve, user.id, _day(start), _day(end), symbol)}


@router.get("/monthly-pnl")
def monthly_pnl(start: str | None = Query(None, alias="from"), end: str | None = Query(None, alias="to"), symbol: str | None = None,
                user: CurrentUser = Depends(current_user)):
    return {"months": _run(tr.monthly_pnl, user.id, _day(start), _day(end), symbol)}


@router.get("/intraday")
def intraday(user: CurrentUser = Depends(current_user)):
    return _run(tr.intraday, user.id)


@router.get("/daily")
def daily(start: str | None = Query(None, alias="from"), end: str | None = Query(None, alias="to"), user: CurrentUser = Depends(current_user)):
    return _run(tr.daily_log, user.id, _day(start), _day(end))


@router.get("/insights")
def insights(user: CurrentUser = Depends(current_user)):
    return _run(tr.insights, user.id)
