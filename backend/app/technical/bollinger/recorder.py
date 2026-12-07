"""5-minute candles recorded from NSE's minute feed (source NSE), for the intraday universe.

NSE has no intraday history, so the app keeps its own (user decision, 19 Nov 2026). The live-price job
(app/prices/live.py) reads NSE's traded-stocks feed every minute while the market is open: last price and the
day's running volume for every stock. Each reading goes into the 5-minute candle it falls in:

  open   the first reading in the candle      close  the last reading
  high / low  the highest / lowest reading, raised (lowered) to NSE's day high (low) when that moved since the
         previous read of NSE's MCP day figures (every 5 minutes), so a new high of the day is not missed
  volume the running volume at the last reading minus the running volume at the end of the previous candle
         (0 at 09:15). When the previous candle was not recorded, the volume is unknown and the candle is
         marked `partial`.

Highs and lows are close but not exact (a spike between two readings can be missed); open is the first reading,
not the first trade. These limits are why every candle is labelled NSE and the screener shows its source.
A candle stays in progress until its 5 minutes have passed (candles.py decides completeness by the clock).
"""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import text

from app.technical.bollinger.sessions import IST, OPEN, bucket
from app.logger import logger


class Recorder:
    def __init__(self) -> None:
        self.bars: dict[str, dict] = {}          # stock_id -> the candle being built
        self.day_hl: dict[str, tuple] = {}       # stock_id -> last NSE day (high, low) seen
        self.universe: set[str] = set()
        self.universe_day = None

    def _universe(self, db, day) -> set[str]:
        if self.universe_day != day:
            from app.technical.bollinger.universe import intraday_universe
            self.universe, self.universe_day = set(intraday_universe(db)), day
        return self.universe

    def _resume(self, db, stock_id: str, start: datetime) -> dict | None:
        """After a restart: the last NSE candle recorded today, so volume can carry on."""
        # any source: a candle Yahoo replaced keeps the running volume NSE recorded with it
        r = db.execute(text("select bar_start, cum_volume from intraday_bars where stock_id = :s and interval = '5m' and cum_volume is not null "
                            "and bar_start >= :d and bar_start < :t order by bar_start desc limit 1"),
                       {"s": stock_id, "d": start.replace(hour=OPEN.hour, minute=OPEN.minute), "t": start}).first()
        return {"start": r[0].astimezone(IST), "cum_last": r[1]} if r else None

    def record(self, db, stocks: dict[str, dict], day_ohlc: dict[str, dict] | None, now: datetime | None = None) -> int:
        """`stocks`: {symbol: {last, volume}} from live.nse_snapshot; `day_ohlc`: {symbol: {high, low}} from NSE's MCP."""
        now = (now or datetime.now(IST)).astimezone(IST)
        b = bucket(now, 5)
        if b is None:
            return 0
        start = b[0]
        universe = self._universe(db, now.date())
        rows = []
        for symbol, q in stocks.items():
            sid = f"NSE:{symbol}"
            price, cum = q.get("last"), q.get("volume")
            if sid not in universe or not price:
                continue
            bar = self.bars.get(sid)
            if bar is None or bar["start"] != start:
                prev = bar if bar is not None else self._resume(db, sid, start)
                if start.time() == OPEN:
                    cum_start = 0
                elif prev is not None and prev["start"] == start - timedelta(minutes=5) and prev.get("cum_last") is not None:
                    cum_start = prev["cum_last"]
                else:
                    cum_start = None
                bar = {"start": start, "open": price, "high": price, "low": price, "close": price, "samples": 0,
                       "cum_start": cum_start, "cum_last": cum, "partial": cum_start is None}
                self.bars[sid] = bar
            bar["high"], bar["low"], bar["close"] = max(bar["high"], price), min(bar["low"], price), price
            bar["samples"] += 1
            if cum is not None:
                bar["cum_last"] = cum
            hl = (day_ohlc or {}).get(symbol) or {}
            dh, dl = hl.get("high"), hl.get("low")
            seen = self.day_hl.get(sid)
            if dh and dl:
                if seen is not None and seen[0] and dh > seen[0]:
                    bar["high"] = max(bar["high"], dh)
                if seen is not None and seen[1] and dl < seen[1]:
                    bar["low"] = min(bar["low"], dl)
                self.day_hl[sid] = (dh, dl)
            vol = bar["cum_last"] - bar["cum_start"] if bar["cum_start"] is not None and bar["cum_last"] is not None else None
            rows.append({"s": sid, "t": start, "o": bar["open"], "h": bar["high"], "l": bar["low"], "c": bar["close"],
                         "v": vol, "n": bar["samples"], "cv": bar["cum_last"], "p": bar["partial"]})
        if rows:
            db.execute(text(
                "insert into intraday_bars (stock_id, interval, bar_start, open, high, low, close, volume, source, samples, cum_volume, partial, updated_at) "
                "values (:s, '5m', :t, :o, :h, :l, :c, :v, 'NSE', :n, :cv, :p, now()) "
                "on conflict (stock_id, interval, bar_start) do update set open = excluded.open, high = excluded.high, low = excluded.low, "
                "close = excluded.close, volume = excluded.volume, source = 'NSE', samples = excluded.samples, cum_volume = excluded.cum_volume, "
                "partial = excluded.partial, updated_at = now() where intraday_bars.source <> 'YAHOO'"), rows)   # never over Yahoo's completed candle
            db.commit()
        return len(rows)


recorder = Recorder()


def record_safely(db, stocks: dict, day_ohlc: dict | None) -> None:
    """Called by the live-price job each minute; a failure here never stops the live prices."""
    try:
        n = recorder.record(db, stocks, day_ohlc)
        if n:
            logger.debug("bollinger: recorded 5-minute candles", stocks=n)
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.warning("bollinger: recording failed", error=str(exc))
