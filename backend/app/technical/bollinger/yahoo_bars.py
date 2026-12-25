"""Completed 5-minute candles from Yahoo (user, 2026-12-07: "Yes do it this way").

NSE publishes no free intraday candles: the live feed only sees one price per stock each minute, so a 5-minute candle
built from it has an approximate open, high and low, and a gap in the readings piles the missed volume onto the next
candle. Yahoo's 5-minute candles carry the real open, high, low, close and volume (they match TradingView), so once a
5-minute candle has closed, Yahoo's replaces the one built from NSE's readings. NSE's readings still make the candle
that is forming, and every candle of a stock Yahoo has no intraday data for (DPEL, for example).

When: a chart opening or refreshing an intraday timeframe (at most once a minute per stock), and every evening for the
whole intraday universe (the last 5 sessions; run once with --days 60 to correct older history).

Run:  cd backend && .venv/bin/python -m app.technical.bollinger.yahoo_bars                 # universe, last 5 sessions
      cd backend && .venv/bin/python -m app.technical.bollinger.yahoo_bars --days 60       # universe, Yahoo's whole 60 days
      cd backend && .venv/bin/python -m app.technical.bollinger.yahoo_bars RELIANCE TCS    # some stocks
"""
from __future__ import annotations

import sys
import time
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.jobs import progress
from app.logger import logger
from app.technical.bollinger.sessions import IST

_REFRESHED: dict[str, float] = {}         # stock_id -> monotonic time of the last refresh from a chart
REFRESH_SECONDS = 60
UPSERT = ("insert into intraday_bars (stock_id, interval, bar_start, open, high, low, close, volume, source, partial, updated_at) "
          "values (:s, :i, :t, :o, :h, :l, :c, :v, 'YAHOO', false, now()) "
          "on conflict (stock_id, interval, bar_start) do update set open = excluded.open, high = excluded.high, low = excluded.low, "
          "close = excluded.close, volume = excluded.volume, source = 'YAHOO', partial = false, updated_at = now()")


def replace(db: Session, stock_ids: list[str], period: str = "5d") -> dict:
    """Yahoo's completed 5-minute candles over `period` replace what is stored for those times (NSE-built or an
    older Yahoo copy). A candle still forming is never written, so NSE's live one stays."""
    from app.technical.bollinger.backfill import frames, rows_from_frame
    symbols = [s.split(":", 1)[1] for s in stock_ids if s.startswith("NSE:")]
    written, stocks = 0, 0
    for sym, df in progress.each(frames(symbols, "5m", period), total=len(symbols)):
        rows = rows_from_frame(f"NSE:{sym}", "5m", df)
        if not rows:
            continue
        db.execute(text(UPSERT), rows)
        db.commit()
        written += len(rows)
        stocks += 1
    return {"stocks": stocks, "candles": written, "period": period}


def refresh_on_open(db: Session, stock_id: str) -> dict | None:
    """For a chart: this stock's completed candles of the last few sessions, at most once a minute. Never raises."""
    if not stock_id.startswith("NSE:"):
        return None
    now = time.monotonic()
    if now - _REFRESHED.get(stock_id, 0) < REFRESH_SECONDS:
        return None
    _REFRESHED[stock_id] = now
    try:
        return replace(db, [stock_id], "5d")
    except Exception as exc:  # noqa: BLE001 — Yahoo unreachable: the chart shows what is stored
        db.rollback()
        logger.warning("yahoo 5m refresh failed", stock=stock_id, error=str(exc)[:200])
        return {"error": str(exc)[:200]}


def main() -> None:
    from app.infrastructure.database.client import get_db
    from app.technical.bollinger.universe import intraday_universe
    args = sys.argv[1:]
    days = 5
    if "--days" in args:
        k = args.index("--days")
        days = int(args[k + 1])
        args = args[:k] + args[k + 2:]
    db = get_db()
    try:
        ids = [f"NSE:{s.upper()}" for s in args] or intraday_universe(db)
        started = datetime.now(IST)
        print("YAHOO 5M:", replace(db, ids, f"{min(60, max(1, days))}d"), "started", started.isoformat(timespec="seconds"), flush=True)
    finally:
        db.close()


if __name__ == "__main__":
    main()
