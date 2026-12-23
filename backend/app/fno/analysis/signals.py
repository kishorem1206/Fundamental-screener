"""Technical signals: prices meeting a moving average, and candle patterns, by day, week, month or hour. No I/O.

Checked against Sensibull on 23 Dec 2026: a moving-average signal is a candle whose range, low to high, holds the simple
average of its own and the earlier closes. Weekly and monthly candles carry the date of their last trading day. All four
NIFTY signals listed there came out the same, and 14 of 15 daily ones, with prices taken a little earlier in the day.
The candle rules below give every pattern listed for SBIN and for the names up to DIXON on two of those pages, and no
marubozu that was not listed. Sensibull lists no candle patterns for an index.
"""
from __future__ import annotations

from collections.abc import Sequence
from datetime import date, timedelta
from itertools import groupby

from .patterns import BEFORE, PATTERNS, Bar, _body, _engulfs, _up

AVERAGES = (50, 100, 200)
AFTER = 5  # candles looked ahead when judging a signal
FRAMES = {"H": "Hourly", "D": "Daily", "W": "Weekly", "M": "Monthly"}
SHOWN = {"H": 21, "D": 22, "W": 13, "M": 12}  # latest candles searched
Dated = tuple[str, Bar]


def _strong(b: Bar, share: float) -> bool:
    return b[1] > b[2] and _body(b) >= share * (b[1] - b[2])


def _spans(bars: Sequence[Bar]) -> float:
    """Average true range: how far the price usually travels in one candle."""
    return sum(max(b[1], a[3]) - min(b[2], a[3]) for a, b in zip(bars, bars[1:])) / (len(bars) - 1)


def _long(b: Sequence[Bar], span: float) -> bool:
    """A long body that closes beyond everything the candle before traded at."""
    a, z = b[-2:]
    return _body(z) >= 0.9 * span and _strong(z, 0.7) and (z[3] > a[1] if _up(z) else z[3] < a[2])


def _held(a: Bar, z: Bar, size: float) -> bool:
    """The small body of `z` is strictly inside the long one of `a`, and of the other colour."""
    return _up(a) != _up(z) and _body(a) >= size and _body(z) <= 0.5 * _body(a) and min(a[0], a[3]) < min(z[0], z[3]) and max(z[0], z[3]) < max(a[0], a[3])


# name -> (side, meaning, candles used, test). These are the ones Sensibull lists. `size` is the usual body and `span` the usual range.
MAIN = {
    "Bullish engulfing": (1, "A strong rising candle covers the falling one before it", 2, lambda b, size, span: _up(b[-1]) and _engulfs(b[-2], b[-1]) and _strong(b[-1], 0.6)),
    "Bearish engulfing": (-1, "A strong falling candle covers the rising one before it", 2, lambda b, size, span: not _up(b[-1]) and _engulfs(b[-2], b[-1]) and _strong(b[-1], 0.6)),
    "Bullish marubozu": (1, "A long rising candle with short wicks that closes above the high of the one before", 2, lambda b, size, span: _up(b[-1]) and _long(b, span)),
    "Bearish marubozu": (-1, "A long falling candle with short wicks that closes below the low of the one before", 2, lambda b, size, span: not _up(b[-1]) and _long(b, span)),
    "Bullish harami": (1, "A small rising body sits inside the long falling one before it", 2, lambda b, size, span: _up(b[-1]) and _held(b[-2], b[-1], size)),
    "Bearish harami": (-1, "A small falling body sits inside the long rising one before it", 2, lambda b, size, span: not _up(b[-1]) and _held(b[-2], b[-1], size)),
    "Bullish piercing": (1, PATTERNS["Piercing line"][1], 2, None),
    "Dark cloud cover": (-1, PATTERNS["Dark cloud cover"][1], 2, None),
    "Hammer": (1, PATTERNS["Hammer"][1], 1, None),
    "Shooting star": (-1, PATTERNS["Shooting star"][1], 1, None),
}
SAME = {n: "Piercing line" if n == "Bullish piercing" else n for n, x in MAIN.items() if x[3] is None}  # tested as in patterns.py
MORE = [n for n, (side, *_) in PATTERNS.items() if side and n not in {*MAIN, *SAME.values()}]


def group(days: Sequence[Dated], frame: str) -> list[Dated]:
    """Daily candles as weekly or monthly ones, each dated by its last trading day."""
    if frame in ("D", "H"):
        return list(days)
    key = (lambda d: d - timedelta(days=d.weekday())) if frame == "W" else (lambda d: (d.year, d.month))
    out = []
    for _, some in groupby(days, key=lambda x: key(date.fromisoformat(x[0]))):
        held = list(some)
        out.append((held[-1][0], (held[0][1][0], max(b[1] for _, b in held), min(b[2] for _, b in held), held[-1][1][3])))
    return out


def unfinished(day: str, frame: str) -> bool:
    """Whether more weekdays follow `day` in its week or month."""
    d = date.fromisoformat(day[:10])
    ahead = d + timedelta(days=3 if d.weekday() == 4 else 2 if d.weekday() == 5 else 1)
    return ahead.isocalendar()[:2] == d.isocalendar()[:2] if frame == "W" else ahead.month == d.month if frame == "M" else False


def average(closes: Sequence[float], i: int, n: int) -> float | None:
    return sum(closes[i - n + 1:i + 1]) / n if i >= n - 1 else None


def _patterns(bars: Sequence[Bar], i: int, names: Sequence[str]) -> list[str]:
    out = []
    for name in names:
        used = MAIN[name][2] if name in MAIN else PATTERNS[name][2]
        start = i - used + 1
        if start < BEFORE:
            continue
        earlier, own = bars[start - BEFORE:start], list(bars[start:i + 1])
        size, trend = sum(map(_body, earlier)) / BEFORE, bars[start - 1][3] - earlier[0][3]
        test = MAIN[name][3] if name in MAIN else None
        if size and (test(own, size, _spans(bars[max(0, i - 15):i])) if test else PATTERNS[SAME.get(name, name)][3](own, size, trend)):
            out.append(name)
    return out


def at(dated: Sequence[Dated], first: int) -> list[dict]:
    """Every signal of the candles from index `first` on, oldest first."""
    bars, out = [b for _, b in dated], []
    closes = [b[3] for b in bars]
    for i in range(max(first, 0), len(bars)):
        day, b = dated[i]
        for n in AVERAGES:
            m = average(closes, i, n)
            if m is not None and b[2] <= m <= b[1]:
                out.append({"i": i, "day": day, "kind": "ma", "name": str(n), "side": 0, "level": m, "above": b[3] >= m, "more": False})
        for name in _patterns(bars, i, (*MAIN, *MORE)):
            out.append({"i": i, "day": day, "kind": "candle", "name": name, "side": MAIN[name][0] if name in MAIN else PATTERNS[name][0],
                        "level": None, "above": None, "more": name not in MAIN})
    return out


def recent(days: Sequence[Dated], frame: str, index: bool = False) -> list[dict]:
    """The latest signals of one symbol, newest first. Sensibull lists no candle patterns for an index, so those count as more."""
    dated = group(days, frame)
    found = at(dated, len(dated) - SHOWN[frame])
    return [{**{k: v for k, v in s.items() if k != "i"}, "more": s["more"] or (index and s["kind"] == "candle"), "frame": frame, "so_far": s["i"] == len(dated) - 1 and unfinished(s["day"], frame)} for s in reversed(found)]


def record(days: Sequence[Dated], frame: str, kind: str, name: str, shown: int = 90) -> dict:
    """The candles to draw, and what the price did after every earlier signal of this kind."""
    dated = group(days, frame)
    bars, closes = [b for _, b in dated], [b[3] for _, b in dated]
    if kind == "ma":
        n = int(name)
        found = [i for i in range(n - 1, len(bars)) if bars[i][2] <= average(closes, i, n) <= bars[i][1]]
        line = [average(closes, i, n) for i in range(max(0, len(bars) - shown), len(bars))]
        means = f"The price range of the candle held the average of the last {n} closes"
    else:
        found, line = [i for i in range(len(bars)) if name in _patterns(bars, i, (name,))], None
        means = (MAIN.get(name) or PATTERNS[name])[1]
    rose = lambda some: [closes[i + AFTER] > closes[i] for i in some if i + AFTER < len(closes)]  # noqa: E731
    after, every = rose(found), rose(range(BEFORE, len(closes)))
    return {"means": means, "candles": [{"day": d, "close": b[3], "high": b[1], "low": b[2]} for d, b in dated[-shown:]], "average": line,
            "signals": [dated[i][0] for i in found if i >= len(dated) - shown], "after": AFTER, "since": dated[0][0] if dated else None,
            "times": len(after), "rose": sum(after) / len(after) if after else None, "usual": sum(every) / len(every) if every else None}
