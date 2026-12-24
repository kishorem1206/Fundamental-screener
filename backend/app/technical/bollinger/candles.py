"""The ten timeframes of one stock, oldest first, each candle marked complete or in progress.

  1M / 1W / 1D  stored NSE daily prices (price_bars_daily: split- and bonus-adjusted). Today's live row (source
                live_nse / live_kite) is in progress, and so is the week and month it belongs to.
  5M            intraday_bars '5m': an NSE-recorded candle wins over a Yahoo one with the same start.
  10M 15M 30M 1H  built from 5M inside each session (sessions.bucket). A candle short of 5M parts is kept and
                marked `partial`: no trade in a 5-minute slot leaves no 5M candle, and the price did not move.
  1H older than the 5M history  stored 60-minute candles (Yahoo, aligned at :15 like NSE).
  2H / 4H       built from 1H inside each session.
No candle is invented: a slot with no data is simply absent.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.prices import breaks
from app.technical.bollinger.sessions import IST, MINUTES, bucket, complete

_DAILY_DAYS = {"1D": 800, "1W": 365 * 6, "1M": 365 * 16}


@dataclass
class Candle:
    start: datetime | date
    open: float
    high: float
    low: float
    close: float
    volume: float | None
    complete: bool = True
    source: str = "NSE"
    partial: bool = False
    parts: int = 1
    sources: set = field(default_factory=set)


def _period(day: date, tf: str) -> date:
    if tf == "1W":
        return day - timedelta(days=day.weekday())      # week starts Monday
    return day.replace(day=1) if tf == "1M" else day


def daily_rows(db: Session, stock_id: str, since: date):
    return db.execute(text(
        "select bar_date, open, high, low, close, volume, source from price_bars_daily where stock_id = :s and bar_date >= :d "
        "order by bar_date"), {"s": stock_id, "d": since}).all()


def daily(db: Session, stock_id: str, tf: str, today: date | None = None, rows=None, days: int | None = None) -> list[Candle]:
    """`rows` (from daily_rows, oldest first) lets one read serve 1D, 1W and 1M. `days`: a longer (or shorter) window
    than the default for this timeframe (the Elliott scan reads about six years of daily candles)."""
    since = (today or date.today()) - timedelta(days=days or _DAILY_DAYS[tf])
    rows = [r for r in rows if r.bar_date >= since] if rows is not None else daily_rows(db, stock_id, since)
    groups: dict[date, list] = {}
    for r in rows:
        groups.setdefault(_period(r.bar_date, tf), []).append(r)
    out = []
    for start, rs in sorted(groups.items()):
        live = any(str(r.source).startswith("live") for r in rs)
        c = float(rs[-1].close)
        # a week or month is complete once a later period has started (the stored daily file closes each day)
        last_period = start == max(groups)
        done = not live and not (last_period and tf != "1D" and _still_open(start, tf, today))
        out.append(Candle(start, float(rs[0].open or c), max(float(r.high or r.close) for r in rs), min(float(r.low or r.close) for r in rs),
                          c, float(sum(int(r.volume or 0) for r in rs)), complete=done, source="NSE (live)" if live else "NSE", parts=len(rs)))
    return out


def _still_open(start: date, tf: str, today: date | None) -> bool:
    today = today or datetime.now(IST).date()
    if tf == "1W":
        return today < start + timedelta(days=7)
    nxt = (start.replace(day=28) + timedelta(days=4)).replace(day=1)
    return today < nxt


def _rows(db: Session, stock_id: str, interval: str, since: datetime | None = None, last: int | None = None) -> list[Candle]:
    """Stored candles of one interval. One row per start (the table's key): an NSE candle replaces a Yahoo one when
    recorded. `last`: only the newest `last` candles (a count, not a date range, so a thinly traded stock still gets
    enough of them); read backwards along the key's index."""
    q = ("select bar_start, open, high, low, close, volume, source, partial from intraday_bars "
         "where stock_id = :s and interval = :i" + (" and bar_start >= :since" if since else "") +
         (" order by bar_start desc limit :last" if last else " order by bar_start"))
    rows = db.execute(text(q), {"s": stock_id, "i": interval, "since": since, "last": last}).all()
    if last:
        rows = list(reversed(rows))
    return [Candle(ist(r.bar_start), float(r.open), float(r.high), float(r.low), float(r.close),
                   float(r.volume) if r.volume is not None else None, source=r.source, partial=bool(r.partial), sources={r.source})
            for r in rows]


def ist(ts: datetime) -> datetime:
    return ts.astimezone(IST)


def aggregate(parts: list[Candle], minutes: int, base_minutes: int, now: datetime | None = None) -> list[Candle]:
    """Combine candles into session-aligned `minutes`-long candles. A combined candle is complete when its end
    has passed and every part it holds is complete."""
    groups: dict[datetime, list[Candle]] = {}
    ends: dict[datetime, datetime] = {}
    for c in parts:
        b = bucket(c.start, minutes)
        if b is None:
            continue
        groups.setdefault(b[0], []).append(c)
        ends[b[0]] = b[1]
    out = []
    for start in sorted(groups):
        g = groups[start]
        expected = max(1, round((ends[start] - start).total_seconds() / 60 / base_minutes))
        vols = [c.volume for c in g if c.volume is not None]
        srcs = set().union(*(c.sources or {c.source} for c in g))
        out.append(Candle(start, g[0].open, max(c.high for c in g), min(c.low for c in g), g[-1].close, float(sum(vols)) if vols else None,
                          complete=complete(ends[start], now) and all(c.complete for c in g), source="+".join(sorted(srcs)),
                          partial=len(g) < expected or any(c.partial for c in g), parts=len(g), sources=srcs))
    return out


def _mark_open(cands: list[Candle], minutes: int, now: datetime | None) -> list[Candle]:
    for c in cands:
        b = bucket(c.start, minutes)
        c.complete = b is not None and complete(b[1], now)
    return cands


def intraday(db: Session, stock_id: str, tf: str, now: datetime | None = None) -> list[Candle]:
    return intraday_all(db, stock_id, now, {tf})[tf]


# How much a scan reads, as candle COUNTS (a thinly traded stock has fewer candles a day, so a date range would
# starve it). Each timeframe needs its last ~150 candles (20 for the bands, 120 for the bandwidth percentile, 10 for
# the recent path) and, for intraday relative volume, the same time of day in the 20 sessions before: about 35 full
# sessions of 5-minute candles (75 a day). 4H needs ~150 candles ≈ 75 sessions of 60-minute candles (7 a day).
LEAN_5M_CANDLES = 2600
LEAN_60M_CANDLES = 1600


def _adjust(db: Session, stock_id: str, cands: list[Candle]) -> list[Candle]:
    """Splits and bonuses inside the intraday history: candles before an ex-date are scaled by NSE's factor (prices ×,
    volume ÷), the way the daily store is adjusted, so a split does not look like a crash. NSE and Yahoo intraday
    candles are both stored unadjusted."""
    if not cands:
        return cands
    first = cands[0].start.date()
    acts = db.execute(text("select ex_date, adjustment_factor from nse_corporate_actions where stock_id = :s and ex_date > :d "
                           "and action_type in ('SPLIT', 'BONUS') and adjustment_factor is not null"), {"s": stock_id, "d": first}).all()
    if not acts:
        return cands
    for c in cands:
        f = 1.0
        for ex, adj in acts:
            if c.start.date() < ex:
                f *= float(adj)
        if f != 1.0:
            c.open, c.high, c.low, c.close = c.open * f, c.high * f, c.low * f, c.close * f
            c.volume = c.volume / f if c.volume is not None else None
    return cands


def intraday_all(db: Session, stock_id: str, now: datetime | None = None, tfs: set[str] | None = None,
                 lean: bool = False) -> dict[str, list[Candle]]:
    """The intraday timeframes asked for (all seven by default) from one read of the stored candles: only as much
    5-minute history as they need, and the 60-minute candles only for 1H/2H/4H. `lean` (scans): hourly candles take
    only the last LEAN_HOURLY_5M_DAYS from 5-minute candles and LEAN_HOURLY_DAYS in all; charts read everything."""
    tfs = set(tfs or MINUTES)
    hourly_needed = bool(tfs & {"1H", "2H", "4H"})
    five = _rows(db, stock_id, "5m", last=LEAN_5M_CANDLES if lean or not hourly_needed else None)
    if five and (lean or not hourly_needed):   # start the window on a whole day
        first_day = five[0].start.date()
        five = [c for c in five if c.start.date() > first_day] or five
    five = _adjust(db, stock_id, _mark_open(five, 5, now))
    out: dict[str, list[Candle]] = {}
    if "5M" in tfs:
        out["5M"] = five
    for tf in ("10M", "15M", "30M"):
        if tf in tfs:
            out[tf] = aggregate(five, MINUTES[tf], 5, now)
    if hourly_needed:
        # 1H: from 5M where the 5M history reaches, stored 60-minute candles before that
        from_five = aggregate(five, 60, 5, now)
        first_five_day = min((c.start.date() for c in from_five), default=None)
        older = _adjust(db, stock_id, [c for c in _mark_open(_rows(db, stock_id, "60m", last=LEAN_60M_CANDLES if lean else None), 60, now)
                                       if first_five_day is None or c.start.date() < first_five_day])
        hourly = older + from_five
        if "1H" in tfs:
            out["1H"] = hourly
        if "2H" in tfs:
            out["2H"] = aggregate(hourly, 120, 60, now)
        if "4H" in tfs:
            out["4H"] = aggregate(hourly, 240, 60, now)
    return out


def all_timeframes(db: Session, stock_id: str, now: datetime | None = None, with_intraday: bool = True,
                   tfs: set[str] | None = None, lean: bool = False, days: dict[str, int] | None = None) -> dict[str, list[Candle]]:
    """`tfs`: only these timeframes (the live scan asks only for those that just completed a candle). `days`: per
    daily timeframe, a window other than the default (e.g. {"1D": 1500})."""
    now = now or datetime.now(IST)
    today = now.date()
    want = set(tfs) if tfs else {"1M", "1W", "1D", *MINUTES}
    days = days or {}
    out: dict[str, list[Candle]] = {}
    first = breaks.start(db, stock_id)            # nothing from before an unexplained price break (app/prices/breaks.py)
    daily_tfs = [t for t in ("1M", "1W", "1D") if t in want]
    if daily_tfs:
        rows = daily_rows(db, stock_id, today - timedelta(days=max(days.get(t) or _DAILY_DAYS[t] for t in daily_tfs)))
        rows = [r for r in rows if r.bar_date >= first] if first else rows
        out.update({tf: daily(db, stock_id, tf, today, rows, days.get(tf)) for tf in daily_tfs})
    intraday_tfs = want & set(MINUTES)
    if with_intraday and intraday_tfs:
        got = intraday_all(db, stock_id, now, intraday_tfs, lean)
        out.update({tf: [c for c in cs if c.start.date() >= first] for tf, cs in got.items()} if first else got)
    return out


def candles(db: Session, stock_id: str, tf: str, now: datetime | None = None) -> list[Candle]:
    return daily(db, stock_id, tf, (now or datetime.now(IST)).date()) if tf in ("1D", "1W", "1M") else intraday(db, stock_id, tf, now)
