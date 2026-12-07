"""Candles for the chart workspace, from the stored tables, on request (docs/specs/tradingview/CONTRACTS.md).

Reuses app/technical/bollinger/candles.py, so the chart shows exactly the screener's candles:
  5M … 4H   intraday_all(): NSE-recorded 5-minute bars first, Yahoo where NSE has none, split/bonus factors applied
            at read time, session-aligned aggregation (bollinger/sessions.py).
  45M       the same 5-minute bars aggregated into 45-minute session buckets (09:15 + k×45; the last one is short).
  1W, 1M    daily() as the screener builds them.
  1D        every stored daily row (the screener's daily() keeps only 800 days; the chart shows all of them), built
            the same way as daily() builds 1D.
  Your own intervals (W1): any multiple of 5 minutes up to a session (5m … 375m), 1–6H, N days (consecutive
            sessions), N weeks (anchored to 5 Jan 1970, a Monday), N months (1M, 2M, 3M quarter, 4M, 6M, 12M year).
            Notation (user, 7 Dec): small m = minutes, capital M = months. The earlier forms still read: `15M` (a
            multiple of 5 = minutes; no month count is one) and `3MO`. Built by grouping the standard candles.
Prices: the stored close (split/bonus-adjusted), never the dividend-adjusted column (tests/technical/
test_price_adjustment_rule.py). The optional dividend view (`adj=True`, the chart's ADJ button) is computed here from
NSE's dividend amounts in nse_corporate_actions; it is off unless asked for. Nothing here writes.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.technical.bollinger import candles as cd
from app.technical.bollinger.sessions import IST, MINUTES

TIMEFRAMES = ("5M", "10M", "15M", "30M", "45M", "1H", "2H", "4H", "1D", "1W", "1M")
INTRADAY = ("5M", "10M", "15M", "30M", "45M", "1H", "2H", "4H")
_ALL_DAILY_DAYS = 365 * 25
_RX = re.compile(r"^(\d{1,3})(m|M|H|D|W|MO)$")
_MONTHS = (1, 2, 3, 4, 6, 12)
_WEEK0 = date(1970, 1, 5)            # a Monday: N-week candles are counted from here, so they never move


def parse_tf(tf: str) -> tuple[str, int] | None:
    """("min" | "day" | "week" | "month", n) for a timeframe the chart can build, else None."""
    m = _RX.match(tf or "")
    if not m:
        return None
    n, unit = int(m.group(1)), m.group(2)
    if unit == "m":
        return ("min", n) if 5 <= n <= 375 and n % 5 == 0 else None
    if unit == "M":
        if n in _MONTHS:
            return ("month", n)
        return ("min", n) if 5 <= n <= 375 and n % 5 == 0 else None      # the earlier notation: 15M = 15 minutes
    if unit == "H":
        return ("min", 60 * n) if 1 <= n <= 6 else None
    if unit == "D":
        return ("day", n) if 1 <= n <= 30 else None
    if unit == "W":
        return ("week", n) if 1 <= n <= 26 else None
    return ("month", n) if n in _MONTHS else None                       # NMO, the earlier month notation


def canonical(tf: str) -> str | None:
    """The chart's notation for a timeframe: 15m, 1H, 2D, 1W, 3M (None if it is not one)."""
    p = parse_tf(tf)
    if p is None:
        return None
    kind, n = p
    if kind == "min":
        return f"{n // 60}H" if n % 60 == 0 and n // 60 <= 6 and tf.endswith("H") else f"{n}m"
    return f"{n}{ {'day': 'D', 'week': 'W', 'month': 'M'}[kind] }"


def valid_tf(tf: str) -> bool:
    return parse_tf(tf) is not None


def is_intraday(tf: str) -> bool:
    p = parse_tf(tf)
    return p is not None and p[0] == "min"


def _group(cands: list[cd.Candle], key, size: int, ends=None, now: datetime | None = None) -> list[cd.Candle]:
    """Combine consecutive candles sharing `key(i, candle)` into one. The last group is complete only when all its
    candles are complete and either it holds `size` of them or its period has ended (`ends(first) <= today`)."""
    groups: list[list[cd.Candle]] = []
    keys: list = []
    for i, c in enumerate(cands):
        k = key(i, c)
        if not keys or keys[-1] != k:
            keys.append(k)
            groups.append([])
        groups[-1].append(c)
    out = []
    today = (now or datetime.now(IST)).date()
    for j, g in enumerate(groups):
        done = all(c.complete for c in g)
        if j == len(groups) - 1 and done:
            done = len(g) >= size or (ends is not None and ends(g[0].start) <= today)
        vols = [c.volume for c in g if c.volume is not None]
        srcs = sorted({c.source for c in g})
        out.append(cd.Candle(g[0].start, g[0].open, max(c.high for c in g), min(c.low for c in g), g[-1].close,
                             float(sum(vols)) if vols else None, complete=done, source="+".join(srcs),
                             partial=any(c.partial for c in g), parts=len(g)))
    return out


def _day(d) -> date:
    return d.date() if isinstance(d, datetime) else d


def _group_days(cands, n, now):
    return _group(cands, lambda i, c: i // n, n, None, now)


def _group_weeks(cands, n, now):
    week = lambda d: (_day(d) - _WEEK0).days // 7
    return _group(cands, lambda i, c: week(c.start) // n, n, lambda d: _WEEK0 + timedelta(days=7 * n * (week(d) // n + 1)), now)


def _group_months(cands, n, now):
    month = lambda d: _day(d).year * 12 + _day(d).month - 1
    def ends(d):
        k = (month(d) // n + 1) * n
        return date(k // 12, k % 12 + 1, 1)
    return _group(cands, lambda i, c: month(c.start) // n, n, ends, now)


def dividend_factors(db: Session, stock_id: str, closes: dict[date, float]) -> list[tuple[date, float]]:
    """(ex-date, factor) for each NSE dividend: factor = (close before ex-date − dividend) ÷ that close, the dividend
    restated to today's share count by any later split or bonus (as ingestion/nse_mcp/corporate_actions does). Prices
    before an ex-date are multiplied by every later factor."""
    rows = db.execute(text("select ex_date, action_type, adjustment_factor, dividend_per_share from nse_corporate_actions "
                           "where stock_id = :s and ((action_type = 'DIVIDEND' and dividend_per_share > 0) or "
                           "(action_type in ('SPLIT', 'BONUS') and adjustment_factor is not null))"), {"s": stock_id}).all()
    changes = [(r.ex_date, float(r.adjustment_factor)) for r in rows if r.action_type in ("SPLIT", "BONUS")]
    paid: dict[date, float] = {}
    for r in rows:
        if r.action_type == "DIVIDEND":
            f = 1.0
            for ex, a in changes:
                if ex > r.ex_date:
                    f *= a
            paid[r.ex_date] = paid.get(r.ex_date, 0.0) + float(r.dividend_per_share) * f
    days = sorted(closes)
    out = []
    for ex, amount in sorted(paid.items()):
        before = [d for d in days if d < ex]
        if not before:
            continue
        prev = closes[before[-1]]
        if 0 < amount < prev:
            out.append((ex, (prev - amount) / prev))
    return out


def _multiplier(day: date, factors: list[tuple[date, float]]) -> float:
    f = 1.0
    for ex, k in factors:
        if day < ex:
            f *= k
    return f


def _scale(cands: list[cd.Candle], factors) -> list[cd.Candle]:
    """Dividend view: prices scaled, volume unchanged (a dividend does not change the share count)."""
    if not factors:
        return cands
    for c in cands:
        f = _multiplier(_day(c.start), factors)
        if f != 1.0:
            c.open, c.high, c.low, c.close = c.open * f, c.high * f, c.low * f, c.close * f
    return cands


def epoch(start: datetime | date) -> int:
    """The candle start as the IST wall-clock time written as UTC seconds (Lightweight Charts has no time zones)."""
    if isinstance(start, datetime):
        wall = start.astimezone(IST).replace(tzinfo=None)
    else:
        wall = datetime.combine(start, datetime.min.time())
    return int(wall.replace(tzinfo=timezone.utc).timestamp())


def daily_1d(db: Session, stock_id: str) -> list[cd.Candle]:
    rows = cd.daily_rows(db, stock_id, date.today() - timedelta(days=_ALL_DAILY_DAYS))
    out = []
    for r in rows:
        live = str(r.source).startswith("live")
        c = float(r.close)
        out.append(cd.Candle(r.bar_date, float(r.open or c), float(r.high or c), float(r.low or c), c,
                             float(int(r.volume or 0)), complete=not live, source="NSE (live)" if live else "NSE"))
    return out


def _standard(db: Session, stock_id: str, tf: str, now: datetime) -> list[cd.Candle]:
    """The 11 standard timeframes, exactly as before W1 (the screeners' candles)."""
    if stock_id.startswith("IDX:"):                 # an NSE index: daily file only (app/technical/chart/sector.py)
        from app.technical.chart.sector import index_series
        return index_series(db, stock_id[4:], tf, now)
    if tf == "1D":
        return daily_1d(db, stock_id)
    if tf in ("1W", "1M"):
        return cd.daily(db, stock_id, tf, now.date())
    if tf in MINUTES:
        return cd.intraday_all(db, stock_id, now, {tf})[tf]
    raise ValueError(f"unknown timeframe {tf}")


def _minutes(db: Session, stock_id: str, n: int, now: datetime) -> list[cd.Candle]:
    if stock_id.startswith("IDX:"):
        return []
    std = {v: k for k, v in MINUTES.items()}
    if n in std:
        return _standard(db, stock_id, std[n], now)
    five = cd.intraday_all(db, stock_id, now, {"5M"})["5M"]
    return cd.aggregate(five, n, 5, now)


def series(db: Session, stock_id: str, tf: str, now: datetime | None = None, adj: bool = False) -> list[cd.Candle]:
    """Every candle of one timeframe, oldest first. `adj`: the dividend view (stocks only)."""
    now = now or datetime.now(IST)
    spec = parse_tf(tf)
    if spec is None:
        raise ValueError(f"unknown timeframe {tf}")
    kind, n = spec
    adj = adj and not stock_id.startswith("IDX:")
    factors = None
    if adj:
        factors = dividend_factors(db, stock_id, {c.start: c.close for c in daily_1d(db, stock_id)})
    if kind == "min":
        return _scale(_minutes(db, stock_id, n, now), factors)
    if kind == "day":
        base = _scale(_standard(db, stock_id, "1D", now), factors)
        return base if n == 1 else _group_days(base, n, now)
    base_tf = "1W" if kind == "week" else "1M"
    if factors:                                     # weeks and months rebuilt from the dividend-scaled daily rows
        rows = []
        for r in cd.daily_rows(db, stock_id, date.today() - timedelta(days=_ALL_DAILY_DAYS)):
            f = _multiplier(r.bar_date, factors)
            sc = lambda v: None if v is None else float(v) * f
            rows.append(SimpleNamespace(bar_date=r.bar_date, open=sc(r.open), high=sc(r.high), low=sc(r.low), close=float(r.close) * f,
                                        volume=r.volume, source=r.source))
        base = cd.daily(db, stock_id, base_tf, now.date(), rows=rows)
    else:
        base = _standard(db, stock_id, base_tf, now)
    if n == 1:
        return base
    return _group_weeks(base, n, now) if kind == "week" else _group_months(base, n, now)


def has_intraday(db: Session, stock_id: str) -> bool:
    if stock_id.startswith("IDX:"):
        return False
    return db.execute(text("select 1 from intraday_bars where stock_id = :s limit 1"), {"s": stock_id}).first() is not None


def window(cands: list[cd.Candle], limit: int, to: int | None, since: int | None) -> tuple[list[cd.Candle], bool]:
    """`since`: candles starting at or after it (live refresh). Otherwise the newest `limit` before `to`."""
    if since is not None:
        return [c for c in cands if epoch(c.start) >= since], False
    if to is not None:
        cands = [c for c in cands if epoch(c.start) < to]
    return cands[-limit:], len(cands) > limit


def to_json(c: cd.Candle) -> dict:
    return {"t": epoch(c.start), "o": round(c.open, 4), "h": round(c.high, 4), "l": round(c.low, 4), "c": round(c.close, 4),
            "v": c.volume, "done": bool(c.complete), "partial": bool(c.partial), "src": c.source}


def corporate_actions(db: Session, stock_id: str) -> list[dict]:
    if stock_id.startswith("IDX:"):
        return []
    rows = db.execute(text("select ex_date, action_type, adjustment_factor from nse_corporate_actions where stock_id = :s "
                           "and action_type in ('SPLIT', 'BONUS') and adjustment_factor is not null order by ex_date"),
                      {"s": stock_id}).all()
    return [{"date": r.ex_date.isoformat(), "type": r.action_type, "factor": float(r.adjustment_factor)} for r in rows]



# ── replay "as of" a moment (W8) ──────────────────────────────────────────────────────────────────────────────────────
def as_of(db: Session, stock_id: str, tf: str, full: list, upto: int, adj: bool = False) -> list:
    """The candles a replay at `upto` may see: those starting at or before it, with the last one rebuilt from the
    5-minute candles up to `upto` when it runs past it (a daily candle while stepping by 5 minutes). `upto` is the
    start of the latest step candle, shown complete, in the chart's epoch (IST wall clock as UTC seconds); a daily
    candle's start is midnight, so stepping by days never rebuilds it. Without
    5-minute history for that period (older than Yahoo's 60 days) the candle stays whole: then step by the chart's own
    candles, which never runs past."""
    from dataclasses import replace
    cut = [c for c in full if epoch(c.start) <= upto]
    if not cut or (is_intraday(tf) and parse_tf(tf) == ("min", 5)):
        return cut
    last = cut[-1]
    t0 = epoch(last.start)
    fives = [c for c in series(db, stock_id, "5m", datetime.now(IST), adj=adj) if t0 <= epoch(c.start) <= upto]
    if not fives:
        return cut
    vols = [c.volume for c in fives if c.volume is not None]
    cut[-1] = replace(last, open=fives[0].open, high=max(c.high for c in fives), low=min(c.low for c in fives), close=fives[-1].close,
                      volume=sum(vols) if vols else None, complete=False)
    return cut
