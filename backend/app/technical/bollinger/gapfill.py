"""Fill missing or partial 5-minute sessions from Yahoo (user, 7 Dec: "find a way").

NSE's minute feed is recorded only while the backend runs during market hours, so days the app was off have no
5-minute candles, and days it started late are partial. Yahoo keeps 60 days of 5-minute candles, so every evening (and
when a chart is opened) the trading days in that window that are missing or partial are filled from Yahoo. An
NSE-recorded candle is never replaced (backfill inserts with `on conflict do nothing`), so a partial NSE day gets
Yahoo candles only in its empty slots.

Run:  cd backend && .venv/bin/python -m app.technical.bollinger.gapfill            # the whole intraday universe
      cd backend && .venv/bin/python -m app.technical.bollinger.gapfill RELIANCE   # one or more symbols
"""
from __future__ import annotations

import sys
from datetime import date, datetime, timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.technical.bollinger.sessions import IST

WINDOW_DAYS = 58          # inside Yahoo's 60 days of 5-minute candles
FULL_SESSION = 75         # 09:15 … 15:25
PARTIAL_BELOW = 70        # a day with fewer candles than this is treated as partial
_tried: dict[str, date] = {}    # chart opens: one attempt per stock per day


def trading_days(db: Session, since: date, until: date) -> list[date]:
    """NSE's calendar from its own Nifty 50 file (holidays are absent)."""
    rows = db.execute(text("select bar_date from index_bars_daily where index_name = 'Nifty 50' and bar_date between :a and :b "
                           "order by bar_date"), {"a": since, "b": until}).all()
    return [r[0] for r in rows]


def gaps(db: Session, stock_ids: list[str], now: datetime | None = None) -> dict[str, list[date]]:
    """Stock → the trading days in the window with no or too few 5-minute candles (today excluded: it is still open)."""
    now = now or datetime.now(IST)
    since = now.date() - timedelta(days=WINDOW_DAYS)
    days = [d for d in trading_days(db, since, now.date()) if d < now.date()]
    if not days or not stock_ids:
        return {}
    counts: dict[tuple[str, date], int] = {}
    for sid, d, n in db.execute(text(
            "select stock_id, (bar_start at time zone 'Asia/Kolkata')::date d, count(*) from intraday_bars "
            "where interval = '5m' and stock_id = any(:ids) and bar_start >= :a group by 1, 2"),
            {"ids": stock_ids, "a": datetime.combine(since, datetime.min.time(), IST)}).all():
        counts[(sid, d)] = n
    tried = _tried_days(stock_ids)
    out = {}
    for sid in stock_ids:
        missing = [d for d in days if counts.get((sid, d), 0) < PARTIAL_BELOW and d not in tried.get(sid, set())]
        if missing:
            out[sid] = missing
    return out


# Days Yahoo could not complete (a special session it does not carry, such as the Diwali Muhurat hour, or a thinly
# traded stock with no trade in many 5-minute slots) are remembered for the window, so they are not asked for again
# every night. Kept in Redis under the technical prefix; nothing about prices is stored there.
_TRIED_TTL = (WINDOW_DAYS + 3) * 86400


def _tried_days(stock_ids: list[str]) -> dict[str, set[date]]:
    try:
        from app.infrastructure.redis.technical_client import get_redis, _KEY_PREFIX
        vals = get_redis().mget([f"{_KEY_PREFIX}gapfill:tried:{sid}" for sid in stock_ids]) if stock_ids else []
    except Exception:  # noqa: BLE001 — Redis down: ask Yahoo again
        return {}
    out = {}
    for sid, raw in zip(stock_ids, vals):
        if raw:
            out[sid] = {date.fromisoformat(x) for x in raw.split(",") if x}
    return out


def _remember(left: dict[str, list[date]]) -> None:
    try:
        from app.infrastructure.redis.technical_client import get_redis, _KEY_PREFIX
        r = get_redis()
        old = _tried_days(list(left))
        pipe = r.pipeline()
        for sid, days in left.items():
            keep = sorted({*old.get(sid, set()), *days})
            pipe.set(f"{_KEY_PREFIX}gapfill:tried:{sid}", ",".join(d.isoformat() for d in keep), ex=_TRIED_TTL)
        pipe.execute()
    except Exception:  # noqa: BLE001
        pass


def fill(db: Session, stock_ids: list[str], now: datetime | None = None) -> dict:
    from app.technical.bollinger.backfill import backfill
    found = gaps(db, stock_ids, now)
    if not found:
        return {"stocks_with_gaps": 0, "days": 0, "written": {}}
    written = backfill(db, sorted(found), intervals=("5m",))
    after = gaps(db, sorted(found), now)
    _remember(after)
    return {"stocks_with_gaps": len(found), "days": sum(len(v) for v in found.values()), "written": written,
            "still_missing_days": sum(len(v) for v in after.values()),
            "still_missing_sample": {k: [d.isoformat() for d in v[:5]] for k, v in list(after.items())[:5]}}


def fill_on_open(db: Session, stock_id: str, now: datetime | None = None) -> dict | None:
    """When a chart opens: fill this stock's gaps once a day (a few seconds from Yahoo); None if already tried."""
    today = (now or datetime.now(IST)).date()
    if _tried.get(stock_id) == today:
        return None
    _tried[stock_id] = today
    if not gaps(db, [stock_id], now):
        return None
    try:
        return fill(db, [stock_id], now)
    except Exception as exc:  # noqa: BLE001 — Yahoo unreachable: the chart shows what is stored
        db.rollback()
        return {"error": str(exc)[:200]}


def main() -> None:
    from app.infrastructure.database.client import get_db
    from app.technical.bollinger.universe import intraday_universe

    db = get_db()
    try:
        ids = [f"NSE:{s.upper()}" for s in sys.argv[1:]] or intraday_universe(db)
        print("GAPFILL:", fill(db, ids), flush=True)
    finally:
        db.close()


if __name__ == "__main__":
    main()
