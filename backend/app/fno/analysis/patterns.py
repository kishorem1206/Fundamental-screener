"""Well-known candlestick patterns in daily candles, and what the price did after each one.

Definitions differ a little from book to book; these are the common ones. "Small", "long" and so on
are judged against the average body of the ten candles before. Pure calculation, no I/O.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Sequence

BEFORE = 10  # candles used to judge size and the trend coming in
AFTER = 5  # sessions looked ahead
Bar = tuple[float, float, float, float]  # open, high, low, close


def _body(b: Bar) -> float:
    return abs(b[3] - b[0])


def _up(b: Bar) -> bool:
    return b[3] > b[0]


def _wicks(b: Bar) -> tuple[float, float]:
    """(above the body, below it)"""
    return b[1] - max(b[0], b[3]), min(b[0], b[3]) - b[2]


def _doji(b: list[Bar], size: float, trend: float) -> bool:
    return _body(b[-1]) <= 0.1 * (b[-1][1] - b[-1][2])


def _hammer_shape(b: Bar) -> bool:
    above, below = _wicks(b)
    return below >= 2 * _body(b) > 0 and above <= 0.4 * _body(b)


def _star_shape(b: Bar) -> bool:
    above, below = _wicks(b)
    return above >= 2 * _body(b) > 0 and below <= 0.4 * _body(b)


def _marubozu(b: Bar, size: float) -> bool:
    return _body(b) >= max(1.2 * size, 0.95 * (b[1] - b[2]))


def _engulfs(a: Bar, b: Bar) -> bool:
    return _up(a) != _up(b) and _body(b) > _body(a) > 0 and max(b[0], b[3]) >= max(a[0], a[3]) and min(b[0], b[3]) <= min(a[0], a[3])


def _inside(a: Bar, b: Bar, size: float) -> bool:
    return (_up(a) != _up(b) and _body(a) > size and 0 < _body(b) <= 0.5 * _body(a)
            and max(b[0], b[3]) <= max(a[0], a[3]) and min(b[0], b[3]) >= min(a[0], a[3]))


def _middle(b: Bar) -> float:
    return (b[0] + b[3]) / 2


# name -> (direction it is said to point, meaning, candles used, test). `trend` is the move over the candles before.
PATTERNS: dict[str, tuple[int, str, int, Callable[[list[Bar], float, float], bool]]] = {
    "Morning star": (1, "A long fall, a small pause, then a strong rise", 3, lambda b, size, trend: trend < 0 and not _up(b[-3]) and _body(b[-3]) > size
                     and _body(b[-2]) < 0.5 * size and _up(b[-1]) and b[-1][3] > _middle(b[-3])),
    "Evening star": (-1, "A long rise, a small pause, then a strong fall", 3, lambda b, size, trend: trend > 0 and _up(b[-3]) and _body(b[-3]) > size
                     and _body(b[-2]) < 0.5 * size and not _up(b[-1]) and b[-1][3] < _middle(b[-3])),
    "Three white soldiers": (1, "Three long rising candles in a row", 3, lambda b, size, trend: all(_up(x) and _body(x) > 0.8 * size for x in b[-3:])
                             and b[-3][3] < b[-2][3] < b[-1][3] and all(x[0] <= y[0] <= x[3] for x, y in zip(b[-3:], b[-2:]))),
    "Three black crows": (-1, "Three long falling candles in a row", 3, lambda b, size, trend: all(not _up(x) and _body(x) > 0.8 * size for x in b[-3:])
                          and b[-3][3] > b[-2][3] > b[-1][3] and all(x[3] <= y[0] <= x[0] for x, y in zip(b[-3:], b[-2:]))),
    "Bullish engulfing": (1, "After a fall, a rising body covers the falling one before it", 2, lambda b, size, trend: trend < 0 and _up(b[-1]) and _engulfs(b[-2], b[-1])),
    "Bearish engulfing": (-1, "After a rise, a falling body covers the rising one before it", 2, lambda b, size, trend: trend > 0 and not _up(b[-1]) and _engulfs(b[-2], b[-1])),
    "Piercing line": (1, "Opens below a long falling candle and closes above its middle", 2, lambda b, size, trend: trend < 0 and not _up(b[-2]) and _body(b[-2]) > size
                      and _up(b[-1]) and b[-1][0] < b[-2][3] and _middle(b[-2]) < b[-1][3] < b[-2][0]),
    "Dark cloud cover": (-1, "Opens above a long rising candle and closes below its middle", 2, lambda b, size, trend: trend > 0 and _up(b[-2]) and _body(b[-2]) > size
                         and not _up(b[-1]) and b[-1][0] > b[-2][3] and b[-2][0] < b[-1][3] < _middle(b[-2])),
    "Bullish harami": (1, "After a fall, a small rising body sits inside a long falling one", 2, lambda b, size, trend: trend < 0 and _up(b[-1]) and _inside(b[-2], b[-1], size)),
    "Bearish harami": (-1, "After a rise, a small falling body sits inside a long rising one", 2, lambda b, size, trend: trend > 0 and not _up(b[-1]) and _inside(b[-2], b[-1], size)),
    "Hammer": (1, "After a fall, a long lower wick under a small body", 1, lambda b, size, trend: trend < 0 and _hammer_shape(b[-1])),
    "Hanging man": (-1, "After a rise, a long lower wick under a small body", 1, lambda b, size, trend: trend > 0 and _hammer_shape(b[-1])),
    "Inverted hammer": (1, "After a fall, a long upper wick over a small body", 1, lambda b, size, trend: trend < 0 and _star_shape(b[-1])),
    "Shooting star": (-1, "After a rise, a long upper wick over a small body", 1, lambda b, size, trend: trend > 0 and _star_shape(b[-1])),
    "Bullish marubozu": (1, "A long rising candle with almost no wicks", 1, lambda b, size, trend: _up(b[-1]) and _marubozu(b[-1], size)),
    "Bearish marubozu": (-1, "A long falling candle with almost no wicks", 1, lambda b, size, trend: not _up(b[-1]) and _marubozu(b[-1], size)),
    "Doji": (0, "Opened and closed at almost the same price: neither side won", 1, _doji),
}


def find(days: Sequence[str], bars: Sequence[Bar]) -> list[tuple[int, str]]:
    """(index of the last candle, name), oldest first. On one day a longer pattern hides the shorter ones."""
    out = []
    for i in range(BEFORE + 2, len(bars)):
        for name, (_, _, used, test) in PATTERNS.items():
            start = i - used + 1  # the pattern's own candles say nothing about what came before
            earlier = bars[start - BEFORE:start]
            size, trend = sum(map(_body, earlier)) / BEFORE, bars[start - 1][3] - earlier[0][3]
            if size and test(list(bars[start:i + 1]), size, trend):
                out.append((i, name))
                break
    return out


def report(days: Sequence[str], bars: Sequence[Bar], recent: int = 30) -> dict:
    """Patterns of the last `recent` sessions, each with its own record over all the candles given."""
    found = find(days, bars)
    later: dict[str, list[float]] = defaultdict(list)
    for i, name in found:
        if i + AFTER < len(bars):
            later[name].append(bars[i + AFTER][3] / bars[i][3] - 1)
    every = [bars[i + AFTER][3] / bars[i][3] - 1 for i in range(BEFORE + 2, len(bars) - AFTER)]
    share = lambda moves: sum(m > 0 for m in moves) / len(moves) if moves else None  # noqa: E731
    return {"after": AFTER, "sessions": len(bars), "since": days[0] if days else None, "usual": share(every),
            "found": [{"day": days[i], "name": name, "side": PATTERNS[name][0], "means": PATTERNS[name][1],
                       "times": len(later[name]), "rose": share(later[name])}
                      for i, name in reversed(found) if i >= len(bars) - recent]}
