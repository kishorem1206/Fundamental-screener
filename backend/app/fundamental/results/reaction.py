"""How the stock has moved on its results days (R7, docs/analysis/trade-reference/IMPLEMENTATION_ROADMAP.md).

**Results dates and times.** Read from NSE's results feed per stock when asked (app/ingestion/nse_filings.py
`NseFilings.results`, the integrated and legacy feeds), cached for 7 days. No bulk download and no table; the user's
choice, 7 Dec 2026. Each quarter's event is its earliest broadcast across bases (consolidated, standalone).

**NSE's times are Indian clock times (IST).** The reader tags them IST (fixed 7 Dec 2026; they were tagged UTC
before), and they are compared here on the Indian clock.

**The reaction:**
  - Broadcast at or after 15:30 IST: the reaction session is the next trading day. Otherwise (before the open, or
    during the session) it is that day, or the next trading day if that day had no session.
  - stock move = close on the reaction session ÷ close on the session before − 1
  - relative move = stock move − the Nifty 50's move over the same two closes (where index history exists:
    `index_bars_daily`, from Sep 2023)
  - typical move = the median size (absolute value) of the relative moves over the last 12 results; also the count
    that beat or lagged the Nifty

Display only. A results day bundles everything known that day (the numbers, guidance, the market), so this describes
past reactions and says nothing about the next one.
"""
from __future__ import annotations

import statistics
from bisect import bisect_left, bisect_right
from datetime import date, datetime, time

from sqlalchemy import text
from sqlalchemy.orm import Session

CLOSE = time(15, 30)
CACHE_DAYS = 7
NIFTY = "NIFTY 50"
LAST = 12


def broadcasts(symbol: str) -> list[tuple[date, datetime]]:
    """(quarter end, earliest broadcast as IST wall clock) per quarter, newest first. Cached 7 days."""
    from app.infrastructure.redis.client import cache_get_json, cache_set_json
    key = f"results:broadcasts:v1:{symbol.upper()}"
    hit = cache_get_json(key)
    if hit is not None:
        return [(date.fromisoformat(p), datetime.fromisoformat(t)) for p, t in hit]
    from app.ingestion.nse_filings import NseFilings
    earliest: dict[date, datetime] = {}
    for f in NseFilings().results(symbol):
        if f.published_at is None:
            continue
        from app.ingestion.nse_filings import IST
        wall = f.published_at.astimezone(IST).replace(tzinfo=None)   # on the Indian clock
        if f.period_end not in earliest or wall < earliest[f.period_end]:
            earliest[f.period_end] = wall
    out = sorted(earliest.items(), reverse=True)
    cache_set_json(key, [[p.isoformat(), t.isoformat()] for p, t in out], CACHE_DAYS * 24 * 3600)
    return out


def sessions_for(when: datetime, days: list[date]) -> tuple[date, date] | None:
    """(session before, reaction session) for a broadcast at `when` (IST), given the trading days in order."""
    d = when.date()
    i = bisect_right(days, d) if when.time() >= CLOSE else bisect_left(days, d)
    if i >= len(days) or i == 0:
        return None
    return days[i - 1], days[i]


def reactions(events: list[tuple[date, datetime]], closes: dict[date, float], nifty: dict[date, float]) -> list[dict]:
    days = sorted(closes)
    out = []
    for quarter, when in events:
        s = sessions_for(when, days)
        if s is None:
            continue
        before, on = s
        move = closes[on] / closes[before] - 1
        idx = nifty[on] / nifty[before] - 1 if before in nifty and on in nifty else None
        out.append({"quarter": quarter.isoformat(), "broadcast": when.isoformat(timespec="minutes"), "before": before.isoformat(), "on": on.isoformat(),
                    "move": round(move, 5), "nifty": round(idx, 5) if idx is not None else None,
                    "relative": round(move - idx, 5) if idx is not None else None})
    return out


def summarise(rows: list[dict]) -> dict | None:
    rel = [r["relative"] for r in rows[:LAST] if r["relative"] is not None]
    raw = [r["move"] for r in rows[:LAST]]
    if len(rel) < 4:
        return None
    return {"events": len(rel), "typical_relative": statistics.median(abs(x) for x in rel), "typical_move": statistics.median(abs(x) for x in raw),
            "beat": sum(1 for x in rel if x > 0), "lagged": sum(1 for x in rel if x < 0), "largest_up": max(rel), "largest_down": min(rel)}


def for_stock(db: Session, stock) -> dict:
    events = broadcasts(stock.symbol)
    if not events:
        return {"events": [], "summary": None, "note": "NSE lists no results with a broadcast time for this stock."}
    since = min(e[0] for e in events)
    closes = {d: float(c) for d, c in db.execute(text("select bar_date, close from price_bars_daily where stock_id = :s and close is not null and bar_date >= :d"),
                                                 {"s": stock.id, "d": since})}
    nifty = {d: float(c) for d, c in db.execute(text("select bar_date, close from index_bars_daily where upper(index_name) = :n and close is not null and bar_date >= :d"),
                                                {"n": NIFTY, "d": since})}
    rows = reactions(events, closes, nifty)
    nxt = db.execute(text("select board_date, purpose from results_calendar where stock_id = :c and board_date >= current_date order by board_date limit 1"),
                     {"c": stock.id}).first()
    return {"events": rows[:LAST], "all_events": len(rows), "summary": summarise(rows),
            "next_results": {"date": nxt[0].isoformat(), "purpose": nxt[1]} if nxt else None,
            "source": "NSE results feed (broadcast times, read when asked, cached 7 days); NSE daily closes; Nifty 50 from Sep 2023"}
