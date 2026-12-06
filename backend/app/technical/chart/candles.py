"""Candles for the chart workspace, from the stored tables, on request (docs/specs/tradingview/CONTRACTS.md).

Reuses app/technical/bollinger/candles.py, so the chart shows exactly the screener's candles:
  5M … 4H   intraday_all(): NSE-recorded 5-minute bars first, Yahoo where NSE has none, split/bonus factors applied
            at read time, session-aligned aggregation (bollinger/sessions.py).
  45M       the same 5-minute bars aggregated into 45-minute session buckets (09:15 + k×45; the last one is short).
  1W, 1M    daily() as the screener builds them.
  1D        every stored daily row (the screener's daily() keeps only 800 days; the chart shows all of them), built
            the same way as daily() builds 1D.
Prices: the stored close (split/bonus-adjusted), never the dividend-adjusted column (tests/technical/
test_price_adjustment_rule.py). Nothing here writes.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.technical.bollinger import candles as cd
from app.technical.bollinger.sessions import IST, MINUTES

TIMEFRAMES = ("5M", "10M", "15M", "30M", "45M", "1H", "2H", "4H", "1D", "1W", "1M")
INTRADAY = ("5M", "10M", "15M", "30M", "45M", "1H", "2H", "4H")
_ALL_DAILY_DAYS = 365 * 25


def epoch(start: datetime | date) -> int:
    """The candle start as the IST wall-clock time written as UTC seconds (Lightweight Charts has no time zones)."""
    if isinstance(start, datetime):
        wall = start.astimezone(IST).replace(tzinfo=None)
    else:
        wall = datetime.combine(start, datetime.min.time())
    return int(wall.replace(tzinfo=timezone.utc).timestamp())


def daily_1d(db: Session, stock_id: str) -> list[cd.Candle]:
    rows = cd.daily_rows(db, stock_id, date.today() - timedelta(days=_ALL_DAILY_DAYS))
    out = []
    for r in rows:
        live = str(r.source).startswith("live")
        c = float(r.close)
        out.append(cd.Candle(r.bar_date, float(r.open or c), float(r.high or c), float(r.low or c), c,
                             float(int(r.volume or 0)), complete=not live, source="NSE (live)" if live else "NSE"))
    return out


def series(db: Session, stock_id: str, tf: str, now: datetime | None = None) -> list[cd.Candle]:
    """Every candle of one timeframe, oldest first."""
    now = now or datetime.now(IST)
    if stock_id.startswith("IDX:"):                 # an NSE index: daily file only (app/technical/chart/sector.py)
        from app.technical.chart.sector import index_series
        return index_series(db, stock_id[4:], tf, now)
    if tf == "1D":
        return daily_1d(db, stock_id)
    if tf in ("1W", "1M"):
        return cd.daily(db, stock_id, tf, now.date())
    if tf == "45M":
        five = cd.intraday_all(db, stock_id, now, {"5M"})["5M"]
        return cd.aggregate(five, 45, 5, now)
    if tf in MINUTES:
        return cd.intraday_all(db, stock_id, now, {tf})[tf]
    raise ValueError(f"unknown timeframe {tf}")


def has_intraday(db: Session, stock_id: str) -> bool:
    if stock_id.startswith("IDX:"):
        return False
    return db.execute(text("select 1 from intraday_bars where stock_id = :s limit 1"), {"s": stock_id}).first() is not None


def window(cands: list[cd.Candle], limit: int, to: int | None, since: int | None) -> tuple[list[cd.Candle], bool]:
    """`since`: candles starting at or after it (live refresh). Otherwise the newest `limit` before `to`."""
    if since is not None:
        return [c for c in cands if epoch(c.start) >= since], False
    if to is not None:
        cands = [c for c in cands if epoch(c.start) < to]
    return cands[-limit:], len(cands) > limit


def to_json(c: cd.Candle) -> dict:
    return {"t": epoch(c.start), "o": round(c.open, 4), "h": round(c.high, 4), "l": round(c.low, 4), "c": round(c.close, 4),
            "v": c.volume, "done": bool(c.complete), "partial": bool(c.partial), "src": c.source}


def corporate_actions(db: Session, stock_id: str) -> list[dict]:
    if stock_id.startswith("IDX:"):
        return []
    rows = db.execute(text("select ex_date, action_type, adjustment_factor from nse_corporate_actions where stock_id = :s "
                           "and action_type in ('SPLIT', 'BONUS') and adjustment_factor is not null order by ex_date"),
                      {"s": stock_id}).all()
    return [{"date": r.ex_date.isoformat(), "type": r.action_type, "factor": float(r.adjustment_factor)} for r in rows]
