"""How many stocks are taking part, from the stored prices of every stock.

Moving averages run on NSE's calendar, because the stock table can have gaps. A stock counts
as advancing or declining only on a day it has a bar, and a gap of up to five days is carried
so one missing day does not drop it from an average. A day when few stocks have a bar, such
as a special session Yahoo did not record, gives no reading.

Past readings for an index use its members today, as membership is only stored from Oct 2026.
"""
from __future__ import annotations

from datetime import date

import pandas as pd
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.prices import breaks

_AVERAGES = (20, 50, 150, 200)
_YEAR = 252
_CARRY = 5
_MOST_OF_THEM = 0.5
_ROUND = 2


def matrices(db: Session, calendar: list) -> dict[str, pd.DataFrame]:
    """Adjusted close, high and low by day and stock, on the NSE calendar."""
    # only the calendar's days (the store reaches 1994 since 2026-12-07; reading it all would be ~10M rows)
    rows = pd.read_sql(text("select stock_id, bar_date, high, low, close, adj_close from price_bars_daily where bar_date >= :a"), db.bind,
                       params={"a": min(calendar) if len(calendar) else date.today()})
    rows = breaks.clean_frame(db, rows).copy()
    for name in ("high", "low", "close", "adj_close"):
        rows[name] = rows[name].astype(float)
    scale = rows["adj_close"] / rows["close"]
    rows["high"], rows["low"] = rows["high"] * scale, rows["low"] * scale
    return {name: rows.pivot(index="bar_date", columns="stock_id", values=col).reindex(calendar) for name, col in (("raw", "adj_close"), ("high", "high"), ("low", "low"))}


def _shares(raw: pd.DataFrame, high: pd.DataFrame, low: pd.DataFrame) -> dict[str, pd.DataFrame]:
    close = raw.ffill(limit=_CARRY)
    change = close - close.shift(1)
    traded = raw.notna()
    out = {"traded": traded, "up": (change > 0) & traded, "down": (change < 0) & traded, "flat": (change == 0) & traded, "priced": close.notna()}
    for n in _AVERAGES:
        average = close.rolling(n, min_periods=int(n * 0.9)).mean()
        out[f"has_{n}"], out[f"above_{n}"] = close.notna() & average.notna(), close > average
    full = high.shift(1).notna().rolling(_YEAR - 1, min_periods=1).sum() >= 200
    out["new_high"] = (high > high.shift(1).rolling(_YEAR - 1, min_periods=1).max()) & full
    out["new_low"] = (low < low.shift(1).rolling(_YEAR - 1, min_periods=1).min()) & full
    return out


def _pct(part: pd.Series, whole: pd.Series) -> pd.Series:
    return (part / whole.where(whole > 0) * 100).round(_ROUND)


def table(shares: dict[str, pd.DataFrame], universe: str, members: list[str] | None) -> pd.DataFrame:
    pick = (lambda f: f) if members is None else (lambda f: f[members])
    count = lambda name: pick(shares[name]).sum(axis=1)
    traded = count("traded")
    rows = pd.DataFrame({"universe": universe, "stocks": traded, "advances": count("up"), "declines": count("down"), "unchanged": count("flat"), "new_highs": count("new_high"), "new_lows": count("new_low")})
    for n in _AVERAGES:
        rows[f"above_{n}"] = _pct(count(f"above_{n}"), count(f"has_{n}"))
    both = pick(shares["above_50"]) & pick(shares["above_200"])
    neither = ~pick(shares["above_50"]) & ~pick(shares["above_200"]) & pick(shares["has_200"])
    rows["bullish"], rows["bearish"] = _pct(both.sum(axis=1), count("has_200")), _pct(neither.sum(axis=1), count("has_200"))
    return rows[traded >= _MOST_OF_THEM * traded.median()]


def build(db: Session, calendar: list, universes: dict[str, list[str] | None]) -> pd.DataFrame:
    """One row per universe and day. `universes`: name to its stock ids, None meaning every stock."""
    m = matrices(db, calendar)
    shares = _shares(m["raw"], m["high"].reindex_like(m["raw"]), m["low"].reindex_like(m["raw"]))
    have = set(m["raw"].columns)
    frames = [table(shares, name, None if ids is None else [i for i in ids if i in have]) for name, ids in universes.items()]
    out = pd.concat(frames)
    out.index.name = "bar_date"
    return out.reset_index()
