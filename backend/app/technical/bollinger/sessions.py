"""NSE's trading session in IST, and how intraday candles sit inside it.

Every intraday candle starts at 09:15 plus a whole number of its own length and ends at its length or at 15:30,
whichever comes first, so the last candle of a day can be short (TradingView draws NSE the same way):
  5M  09:15 … 15:25        10M 09:15 … 15:25 (last 5 min)   15M 09:15 … 15:15   30M 09:15 … 15:15 (last 15 min)
  1H  09:15 … 15:15 (last 15 min)   2H 09:15, 11:15, 13:15, 15:15 (last 15 min)   4H 09:15–13:15, 13:15–15:30
A candle never crosses into the next day.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
OPEN, CLOSE = time(9, 15), time(15, 30)
MINUTES = {"5M": 5, "10M": 10, "15M": 15, "30M": 30, "1H": 60, "2H": 120, "4H": 240}
INTRADAY = tuple(MINUTES)
DAILY = ("1D", "1W", "1M")
TIMEFRAMES = ("1M", "1W", "1D", "4H", "2H", "1H", "30M", "15M", "10M", "5M")


def ist(ts: datetime) -> datetime:
    return ts.astimezone(IST) if ts.tzinfo else ts.replace(tzinfo=IST)


def session_bounds(day: date) -> tuple[datetime, datetime]:
    return datetime.combine(day, OPEN, IST), datetime.combine(day, CLOSE, IST)


def in_session(ts: datetime) -> bool:
    t = ist(ts)
    start, end = session_bounds(t.date())
    return start <= t < end


def bucket(ts: datetime, minutes: int) -> tuple[datetime, datetime] | None:
    """(start, end) of the `minutes`-long candle holding `ts`, or None outside the session."""
    t = ist(ts)
    start, close = session_bounds(t.date())
    if not start <= t < close:
        return None
    k = int((t - start).total_seconds() // (minutes * 60))
    b = start + timedelta(minutes=k * minutes)
    return b, min(b + timedelta(minutes=minutes), close)


def complete(end: datetime, now: datetime | None = None) -> bool:
    """A candle is complete once its end has passed (no candle is complete while it is still forming)."""
    return (now or datetime.now(IST)) >= end
