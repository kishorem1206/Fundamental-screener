"""End-of-day bars from the price store (app/prices/), for scans of every stock.

A scan of a named index asks Yahoo for each stock in turn. At about 2,600 stocks that
takes minutes and invites a block, so ALL_STOCKS reads what the daily job stored
instead: the same adjusted Yahoo prices, up to the last close. Hourly bars are not
stored, so ALL_STOCKS offers daily, weekly and monthly only.
"""
from __future__ import annotations

from collections.abc import Callable
from datetime import date, timedelta

from sqlalchemy import text

from app.infrastructure.database.client import get_db
from app.prices import breaks
from app.technical.data.market_data import get_ohlcv
from app.technical.indicators.plugin import OHLCVBar
from app.technical.shared.errors import DataUnavailableError, ValidationError

ALL_STOCKS = "ALL_STOCKS"
_STORED = ("1D", "1W", "1M")


def _period(day: date, timeframe: str) -> date:
    if timeframe == "1W":
        return day + timedelta(days=4 - day.weekday())
    return day.replace(day=1) if timeframe == "1M" else day


def to_bars(rows, timeframe: str) -> list[OHLCVBar]:
    """`rows`: (bar_date, open, high, low, close, adj_close, volume), oldest first. Open, high
    and low are scaled by adj_close / close, as Yahoo's auto_adjust does."""
    periods: dict[date, list[OHLCVBar]] = {}
    for d, o, h, l, c, adj, v in rows:
        c, adj = float(c), float(adj)
        k = adj / c if c else 1.0
        periods.setdefault(_period(d, timeframe), []).append(
            OHLCVBar(d.isoformat(), float(o or c) * k, float(h or c) * k, float(l or c) * k, adj, float(v or 0)))
    return [OHLCVBar(b[-1].date, b[0].open, max(x.high for x in b), min(x.low for x in b), b[-1].close, sum(x.volume for x in b))
            for _, b in sorted(periods.items())]


def get_stored_ohlcv(exchange: str, symbol: str, timeframe: str = "1D") -> list[OHLCVBar]:
    db = get_db()
    try:
        rows = db.execute(text("select bar_date, open, high, low, close, adj_close, volume from price_bars_daily "
                               "where stock_id = :s order by bar_date"), {"s": f"{exchange}:{symbol}"}).all()
        rows = breaks.clean(db, f"{exchange}:{symbol}", rows)
    finally:
        db.close()
    if not rows:
        raise DataUnavailableError(symbol, "No stored prices")
    return to_bars(rows, timeframe.upper())


def bars_source(universe: str, *timeframes: str) -> Callable[..., list[OHLCVBar]]:
    """Where a scan gets its bars. Raises when All Stocks is asked for hourly bars."""
    if universe != ALL_STOCKS:
        return get_ohlcv
    hourly = sorted({tf.upper() for tf in timeframes} - set(_STORED))
    if hourly:
        raise ValidationError(f"All Stocks runs on end-of-day prices, so it has no {', '.join(hourly)} bars. "
                              "Use daily or weekly, or pick Total Market for hourly.")
    return get_stored_ohlcv


def cache_scope(key: str, load: Callable) -> str:
    """Stored and live results stay apart, so an All Stocks scan cannot hand an
    end-of-day value to a live index scan during market hours."""
    return key if load is get_ohlcv else f"eod:{key}"
