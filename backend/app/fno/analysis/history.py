"""What past closes say about today's option prices. Pure calculation, no I/O.

Inputs are the rows `marketdata.eod.EodStore` returns, oldest first:
  daily      (day, close, future OI)
  by_expiry  (day, expiry, lot, strike, iv, straddle, call OI, put OI, volume)
"""
from __future__ import annotations

import math
from collections import defaultdict
from datetime import date
from statistics import stdev

from . import verdicts

YEAR = 252
MIN_HISTORY = 60  # fewer days than this and a percentile means little
RV_WINDOW = 20


def constant_iv(term: list[tuple[int, float]], target: int = 30) -> float | None:
    """Volatility for a fixed number of days ahead, so one day can be compared with another.

    Interpolates total variance between the expiries either side. The last days of a
    contract are left out: a few paise there move its volatility by whole points.
    """
    points = sorted((d, iv) for d, iv in term if d >= 4)
    below = [p for p in points if p[0] <= target]
    above = [p for p in points if p[0] > target]
    if below and above:
        (d0, v0), (d1, v1) = below[-1], above[0]
        w = (target - d0) / (d1 - d0)
        return math.sqrt((v0 * v0 * d0 * (1 - w) + v1 * v1 * d1 * w) / target)
    if below and below[-1][0] >= target / 2:
        return below[-1][1]
    if above and above[0][0] <= target * 1.5:
        return above[0][1]
    return None


def split_between(lots0: dict[str, int], close0: float, lots1: dict[str, int], close1: float) -> float:
    """How many shares one share became between two sessions, or 1. Lots are by expiry.

    In a split or bonus the lot size grows exactly as the price shrinks, on the same day and for the same contract.
    That is what tells it apart from a real fall. The share can also rise or fall up to a fifth that day.
    """
    grown = next((lots1[e] / lots0[e] for e in sorted(lots1) if lots0.get(e)), 1.0)
    if grown <= 1.1 or not close0 or not close1:
        return 1.0
    off = abs(math.log(close1 * grown / close0))
    return grown if off < 0.12 or off < min(math.log(1.25), math.log(grown) / 2) else 1.0


def split_factors(daily: list[tuple], by_expiry: list[tuple]) -> list[float]:
    """Multiplier per day that puts old closes on today's share count."""
    lots: dict[str, dict[str, int]] = defaultdict(dict)
    for day, expiry, lot, *_ in by_expiry:
        lots[day][expiry] = lot
    factors, f = [1.0] * len(daily), 1.0
    for i in range(len(daily) - 1, 0, -1):
        (d0, c0, *_), (d1, c1, *_) = daily[i - 1], daily[i]
        f /= split_between(lots[d0], c0, lots[d1], c1)
        factors[i - 1] = f
    return factors


def iv_chart(daily: list[tuple], by_expiry: list[tuple], candles: dict[str, tuple]) -> list[dict]:
    """One record per day for the IV chart: the day's candle, and at-the-money IV of the nearest expiry after it.

    Prices are on today's share count. The close is the candle's own where there is one: `daily` holds the
    price named in the derivatives file, which can sit just outside the day's range. What is not known is None, never filled in from another day.
    """
    nearest: dict[str, tuple] = {}
    for day, expiry, _, _, iv, *_ in by_expiry:
        if expiry > day and (day not in nearest or expiry < nearest[day][0]):
            nearest[day] = (expiry, iv)
    out = []
    for (day, close, *_), f in zip(daily, split_factors(daily, by_expiry)):
        expiry, iv = nearest.get(day, (None, None))
        o, h, l, c = (p * f for p in candles[day]) if day in candles else (None, None, None, close * f)
        out.append({"day": day, "open": o, "high": h, "low": l, "close": c, "iv": iv, "expiry": expiry})
    return out


def realised_vol(closes: list[float]) -> list[float | None]:
    """Annualised volatility of the last 20 daily moves, for each day."""
    moves = [math.log(b / a) for a, b in zip(closes, closes[1:])]
    return [stdev(moves[i - RV_WINDOW:i]) * math.sqrt(YEAR) if i >= RV_WINDOW else None for i in range(len(closes))]


def series(daily: list[tuple], by_expiry: list[tuple]) -> list[dict]:
    """One record per day: close, 30-day IV, realised volatility and open interest, all on today's share count."""
    term: dict[str, list[tuple[int, float]]] = defaultdict(list)
    oi: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
    for day, expiry, _, _, iv, _, calls, puts, volume in by_expiry:
        if iv:
            term[day].append(((date.fromisoformat(expiry) - date.fromisoformat(day)).days, iv))
        for i, v in enumerate((calls, puts, volume)):
            oi[day][i] += v
    factors = split_factors(daily, by_expiry)
    closes = [d[1] * f for d, f in zip(daily, factors)]
    now = lambda shares, f: shares and round(shares / f)  # noqa: E731
    return [{"day": d[0], "close": c, "iv": constant_iv(term[d[0]]), "rv": rv, "future_oi": now(d[2], f),
             "call_oi": now(oi[d[0]][0], f), "put_oi": now(oi[d[0]][1], f), "volume": now(oi[d[0]][2], f)}
            for d, c, rv, f in zip(daily, closes, realised_vol(closes), factors)]


def standing(days: list[dict], years: int = 1) -> dict | None:
    """Where the latest 30-day IV sits in its own past year, or past few years."""
    past = [d["iv"] for d in days[-YEAR * years:] if d["iv"]]
    if len(past) < MIN_HISTORY or not days[-1]["iv"]:
        return None
    now, lo, hi = past[-1], min(past), max(past)
    percentile = sum(v < now for v in past[:-1]) / (len(past) - 1)
    return {"day": days[-1]["day"], "iv": now, "low": lo, "high": hi, "days": len(past), "rv": days[-1]["rv"],
            "percentile": percentile, "place": verdicts.volatility(percentile),
            "rank": (now - lo) / (hi - lo) if hi > lo else None}


def term_structure(by_expiry: list[tuple], horizon: int = 200) -> list[dict]:
    last = by_expiry[-1][0] if by_expiry else None
    out = []
    for day, expiry, _, _, iv, straddle, *_ in by_expiry:
        ahead = (date.fromisoformat(expiry) - date.fromisoformat(day)).days
        if day == last and iv and ahead <= horizon:
            out.append({"expiry": expiry, "days": ahead, "iv": iv, "straddle": straddle})
    return out


def scorecard(daily: list[tuple], by_expiry: list[tuple]) -> list[dict]:
    """For each finished expiry: what the at-the-money straddle cost at the close of the
    expiry before it, and how far the price then ended from that strike. Before charges."""
    close = {d[0]: d[1] for d in daily}
    factor = dict(zip(close, split_factors(daily, by_expiry)))
    rows = {(r[0], r[1]): r for r in by_expiry}
    # A date that was later moved for a holiday never traded as an expiry day, so skip it.
    ended = sorted({r[1] for r in by_expiry if r[1] in close})
    out = []
    for start, end in zip(ended, ended[1:]):
        r = rows.get((start, end))
        if r and r[5] and factor[start] == factor[end]:
            out.append({"start": start, "expiry": end, "strike": r[3], "cost": r[5], "move": abs(close[end] - r[3]),
                        "close": close[end]})
    return out


def expiry_oi(daily: list[tuple], by_expiry: list[tuple], expiry: str) -> list[dict]:
    factor = dict(zip((d[0] for d in daily), split_factors(daily, by_expiry)))
    return [{"day": r[0], **{k: round(v / factor.get(r[0], 1)) for k, v in (("call_oi", r[6]), ("put_oi", r[7]))}} for r in by_expiry if r[1] == expiry]


def buildup(price_change: float | None, oi_change: float | None) -> str | None:
    """The usual reading of price and open interest moving together or apart."""
    if not price_change or not oi_change:
        return None
    if oi_change > 0:
        return "Long build-up" if price_change > 0 else "Short build-up"
    return "Short covering" if price_change > 0 else "Long unwinding"


def screen(daily: dict[str, list[tuple]], by_expiry: dict[str, list[tuple]]) -> list[dict]:
    """One line per symbol, as of its latest close."""
    newest = date.fromisoformat(max((rows[-1][0] for rows in daily.values()), default="2000-01-01"))
    out = []
    for symbol, rows in daily.items():
        days = series(rows, by_expiry.get(symbol, []))
        # Leave out names that have since dropped out of the F&O list.
        if len(days) < 2 or (newest - date.fromisoformat(days[-1]["day"])).days > 7:
            continue
        now, before = days[-1], days[-2]
        at = standing(days)

        def ret(n: int) -> float | None:
            return now["close"] / days[-1 - n]["close"] - 1 if len(days) > n else None

        lot = by_expiry[symbol][-1][2] if by_expiry.get(symbol) else None
        future_oi = now["future_oi"] / before["future_oi"] - 1 if now["future_oi"] and before["future_oi"] else None
        out.append({
            "symbol": symbol, "day": now["day"], "close": now["close"], "change": ret(1), "change_5d": ret(5), "change_20d": ret(20),
            "iv": now["iv"], "rv": now["rv"], "percentile": at and at["percentile"],
            "pcr": now["put_oi"] / now["call_oi"] if now["call_oi"] else None,
            "future_oi_change": future_oi, "buildup": buildup(ret(1), future_oi),
            "lots": now["volume"] // lot if lot else None, "spark": [round(d["close"], 2) for d in days[-30:]],
        })
    return out
