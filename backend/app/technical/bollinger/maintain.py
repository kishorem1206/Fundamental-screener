"""Weekly upkeep of the intraday candles (phase 6). Run:  cd backend && .venv/bin/python -m app.technical.bollinger.maintain

  roll up   NSE-recorded 5-minute candles older than ROLLUP_DAYS become 60-minute candles (source NSE), so the hourly,
            2H and 4H history keeps growing from NSE's own data once the 5-minute rows are gone. A rolled-up hour keeps
            the 5-minute candles' open, high, low, close and summed volume, and is marked partial if any part was.
  prune     5-minute candles older than KEEP_5M_DAYS are deleted (the 5M–30M readings need about 25 days; 1H is
            read from 60-minute candles before the 5-minute history begins).
  retire    candles of stocks no longer on the intraday list (Nifty 500, flagged, opened) whose newest candle is older
            than RETIRE_DAYS are deleted.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.technical.bollinger.sessions import IST

ROLLUP_DAYS = 80
KEEP_5M_DAYS = 90
RETIRE_DAYS = 30


def roll_up(db: Session, before: datetime) -> int:
    """NSE 5-minute candles before `before` into 60-minute candles aligned at :15 (09:15 … 15:15), NSE beating Yahoo."""
    res = db.execute(text("""
        insert into intraday_bars (stock_id, interval, bar_start, open, high, low, close, volume, source, partial, updated_at)
        select stock_id, '60m', hour_start,
               (array_agg(open order by bar_start))[1], max(high), min(low), (array_agg(close order by bar_start desc))[1],
               sum(volume), 'NSE', bool_or(partial) or count(*) < case when extract(hour from hour_start at time zone 'Asia/Kolkata') = 15 then 3 else 12 end,
               now()
        from (select *, date_trunc('hour', (bar_start at time zone 'Asia/Kolkata') - interval '15 minutes') + interval '15 minutes' as local_hour
              from intraday_bars where interval = '5m' and source = 'NSE' and bar_start < :b) x
        cross join lateral (select (local_hour at time zone 'Asia/Kolkata') as hour_start) h
        group by stock_id, hour_start
        on conflict (stock_id, interval, bar_start) do update set open = excluded.open, high = excluded.high, low = excluded.low,
            close = excluded.close, volume = excluded.volume, source = 'NSE', partial = excluded.partial, updated_at = now()"""), {"b": before})
    return res.rowcount or 0


def maintain(db: Session, now: datetime | None = None) -> dict:
    from app.technical.bollinger.universe import intraday_universe

    now = now or datetime.now(IST)
    rolled = roll_up(db, now - timedelta(days=ROLLUP_DAYS))
    pruned = db.execute(text("delete from intraday_bars where interval = '5m' and bar_start < :b"), {"b": now - timedelta(days=KEEP_5M_DAYS)}).rowcount
    keep = intraday_universe(db)
    retired = db.execute(text(
        "delete from intraday_bars where stock_id <> all(:keep) and stock_id in (select stock_id from intraday_bars group by stock_id "
        "having max(bar_start) < :b)"), {"keep": keep, "b": now - timedelta(days=RETIRE_DAYS)}).rowcount
    db.commit()
    return {"rolled_up_hours": rolled, "pruned_5m": pruned, "retired_rows": retired}


def main() -> None:
    from app.infrastructure.database.client import get_db

    db = get_db()
    try:
        print(f"bollinger maintenance: {maintain(db)}", flush=True)
    finally:
        db.close()


if __name__ == "__main__":
    main()
