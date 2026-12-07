"""Past intraday candles from Yahoo, once, for the intraday universe (source YAHOO).

NSE publishes no intraday history, so the past comes from Yahoo: 5-minute candles for its maximum of 60 days and
60-minute candles for 2 years. Yahoo's NSE candles start at 09:15 like NSE's. Only completed candles inside the
09:15–15:30 session are stored. This first fill never replaces a stored candle (insert … on conflict do nothing); since
7 Dec 2026 completed candles are then replaced by Yahoo's own (yahoo_bars.py, user decision).

Run:  cd backend && .venv/bin/python -m app.technical.bollinger.backfill            # whole intraday universe
      cd backend && .venv/bin/python -m app.technical.bollinger.backfill RELIANCE   # one or more symbols
"""
from __future__ import annotations

import sys
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.technical.bollinger.sessions import IST, bucket, complete
from app.logger import logger

PERIODS = {"5m": "60d", "60m": "720d"}   # 730d is refused for some tickers ("must be within the last 730 days")
BATCH = 40


def frames(symbols: list[str], interval: str, period: str | None = None):
    """(symbol, Yahoo frame) per stock, downloaded in batches of BATCH; `period` defaults to Yahoo's maximum."""
    import yfinance as yf

    for i in range(0, len(symbols), BATCH):
        batch = symbols[i:i + BATCH]
        try:
            data = yf.download([f"{s}.NS" for s in batch], period=period or PERIODS[interval], interval=interval, group_by="ticker",
                               threads=True, progress=False, auto_adjust=False)
        except Exception as exc:  # noqa: BLE001 — one failed batch must not stop the rest
            logger.warning("bollinger backfill: yahoo batch failed", interval=interval, first=batch[0], error=str(exc))
            continue
        for s in batch:
            try:
                # group_by="ticker" gives ticker-level columns even for a one-symbol batch
                df = data[f"{s}.NS"] if getattr(data.columns, "nlevels", 1) > 1 else data
                yield s, df.dropna(subset=["Close"])
            except Exception:  # noqa: BLE001
                continue


def rows_from_frame(stock_id: str, interval: str, df, now: datetime | None = None) -> list[dict]:
    minutes = 5 if interval == "5m" else 60
    out = []
    for ts, r in df.iterrows():
        t = ts.to_pydatetime()
        t = t.astimezone(IST) if t.tzinfo else t.replace(tzinfo=IST)
        b = bucket(t, minutes)
        if b is None or b[0] != t or not complete(b[1], now):
            continue   # outside the session, off the NSE grid, or still forming
        vol = r.get("Volume")
        out.append({"s": stock_id, "i": interval, "t": t, "o": float(r["Open"]), "h": float(r["High"]), "l": float(r["Low"]),
                    "c": float(r["Close"]), "v": int(vol) if vol == vol and vol is not None else None})
    return out


def backfill(db: Session, stock_ids: list[str], intervals=("5m", "60m")) -> dict:
    symbols = [s.split(":", 1)[1] for s in stock_ids]
    done: dict[str, int] = {}
    for interval in intervals:
        written = 0
        for sym, df in frames(symbols, interval):
            rows = rows_from_frame(f"NSE:{sym}", interval, df)
            if not rows:
                continue
            db.execute(text(
                "insert into intraday_bars (stock_id, interval, bar_start, open, high, low, close, volume, source) "
                "values (:s, :i, :t, :o, :h, :l, :c, :v, 'YAHOO') on conflict (stock_id, interval, bar_start) do nothing"), rows)
            db.commit()
            written += len(rows)
        done[interval] = written
    return done


def main() -> None:
    from app.technical.bollinger.universe import intraday_universe
    from app.infrastructure.database.client import get_db

    db = get_db()
    try:
        ids = [f"NSE:{s.upper()}" for s in sys.argv[1:]] or intraday_universe(db)
        print(f"backfilling {len(ids)} stocks from Yahoo …", flush=True)
        print(backfill(db, ids), flush=True)
    finally:
        db.close()


if __name__ == "__main__":
    main()

