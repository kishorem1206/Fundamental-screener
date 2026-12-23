"""The "big move" signal: a Bollinger squeeze that breaks with RSI and MACD behind it.

Signals only. Nothing here places, prepares or suggests an order.

Base rules, on 5-minute candles (long; shorts mirror them)
  squeeze  (upper - lower) / middle is among the lowest 20 of the last 100 candles, on at
           least one of the 5 candles before the signal
  signal   close above the upper band and the previous high, RSI(14) > 60, MACD above its
           signal line, histogram higher than on the previous candle
  entry    the signal candle's close, if that is between 09:30 and 14:45
  stop     the signal candle's low
  exit     the first 5-minute close below the middle band, or 15:15

What the rules left open, settled before any result was seen
  - One trade at a time per symbol. A signal during a trade is ignored.
  - The stop is watched on 1-minute candles. If the stop and target fall in the same
    minute, the stop counts. A gap through the stop fills at that minute's open.
  - A value from another timeframe is taken from its last candle closed by then.
  - A "false signal" is a trade that ended without ever being 1 x ATR ahead.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from datetime import date
from functools import cached_property

import numpy as np

from ..marketdata.candles import DAY, Candles, day_of

OPEN, FIRST_ENTRY, LAST_ENTRY, FLAT = 9 * 60 + 15, 9 * 60 + 30, 14 * 60 + 45, 15 * 60 + 15
SQUEEZE_WINDOW, SQUEEZE_SHARE, SQUEEZE_LOOKBACK = 100, 0.20, 5
HORIZON = 10  # candles allowed for the 2 x ATR move
SWING, SWING_WINDOW, BREAK_WITHIN = 3, 50, 20


# ---------- indicators: each value uses only that candle and earlier ones ----------

def bollinger(close: np.ndarray, n: int = 20, k: float = 2.0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    mid, sd = np.full(len(close), np.nan), np.full(len(close), np.nan)
    if len(close) >= n:
        windows = np.lib.stride_tricks.sliding_window_view(close, n)
        mid[n - 1:], sd[n - 1:] = windows.mean(axis=1), windows.std(axis=1)
    return mid, mid + k * sd, mid - k * sd


def _smooth(x: np.ndarray, weight: float, seed: float, first: int) -> np.ndarray:
    out = np.full(len(x), np.nan)
    if len(x) > first:
        value = out[first] = seed
        for i, v in enumerate(x[first + 1:].tolist(), first + 1):
            value += weight * (v - value)
            out[i] = value
    return out


def ema(x: np.ndarray, n: int) -> np.ndarray:
    return _smooth(x, 2 / (n + 1), x[0] if len(x) else 0.0, 0)


def wilder(x: np.ndarray, n: int) -> np.ndarray:
    return _smooth(x, 1 / n, x[1:n + 1].mean() if len(x) > n else 0.0, n)


def rsi(close: np.ndarray, n: int = 14) -> np.ndarray:
    d = np.diff(close, prepend=close[:1])
    up, down = wilder(np.maximum(d, 0), n), wilder(np.maximum(-d, 0), n)
    total = up + down
    return np.where(total > 0, 100 * up / np.where(total > 0, total, 1), np.where(np.isnan(total), np.nan, 50.0))


def squeezed(width: np.ndarray) -> np.ndarray:
    """Is each width among the narrowest fifth of the last 100, itself included?"""
    out = np.zeros(len(width), dtype=bool)
    if len(width) >= SQUEEZE_WINDOW:
        windows = np.lib.stride_tricks.sliding_window_view(width, SQUEEZE_WINDOW)
        narrower = (windows < windows[:, -1:]).sum(axis=1)
        out[SQUEEZE_WINDOW - 1:] = (narrower < SQUEEZE_SHARE * SQUEEZE_WINDOW) & ~np.isnan(windows).any(axis=1)
    return out


class Frame:
    """One timeframe with its indicators. `end` is the minute a candle closes."""

    def __init__(self, one: Candles, minutes: int) -> None:
        self.minutes = minutes
        clock = one.start % DAY
        bucket = one.start - (clock - OPEN) % minutes
        first = np.flatnonzero(np.diff(bucket, prepend=-1))
        last = np.append(first[1:], len(bucket)) - 1
        self.start, self.end = bucket[first], bucket[first] + minutes
        self.open, self.close = one.open[first], one.close[last]
        self.high, self.low = np.maximum.reduceat(one.high, first), np.minimum.reduceat(one.low, first)
        self.volume = np.add.reduceat(one.volume, first)
        self.mid, self.upper, self.lower = bollinger(self.close)
        self.width = (self.upper - self.lower) / self.mid
        self.rsi = rsi(self.close)
        self.macd = ema(self.close, 12) - ema(self.close, 26)
        self.macd_signal = ema(self.macd, 9)
        self.hist = self.macd - self.macd_signal
        before = np.concatenate([self.close[:1], self.close[:-1]])
        self.atr = wilder(np.maximum(self.high, before) - np.minimum(self.low, before), 14)
        self.squeeze = squeezed(self.width)

    def __len__(self) -> int:
        return len(self.start)

    @cached_property
    def recent_squeeze(self) -> np.ndarray:
        out = np.zeros(len(self), dtype=bool)
        for back in range(1, SQUEEZE_LOOKBACK + 1):
            out[back:] |= self.squeeze[:-back]
        return out

    def last_closed(self, minute: int) -> int:
        """Index of the last candle already closed at `minute`, or -1."""
        return int(np.searchsorted(self.end, minute, side="right")) - 1

    def conditions(self, side: int) -> dict[str, np.ndarray]:
        """Each base condition for every candle; side is +1 for long, -1 for short."""
        prev = lambda x: np.concatenate([[np.nan], x[:-1]])  # noqa: E731
        band, extreme = (self.upper, self.high) if side > 0 else (self.lower, self.low)
        with np.errstate(invalid="ignore"):
            return {
                "squeeze": self.recent_squeeze,
                "band": side * (self.close - band) > 0,
                "previous": side * (self.close - prev(extreme)) > 0,
                "rsi": side * (self.rsi - 50) > 10,
                "macd": side * self.hist > 0,
                "histogram": side * (self.hist - prev(self.hist)) > 0,
            }

    def fires(self, side: int, without: Iterable[str] = ()) -> np.ndarray:
        c = self.conditions(side)
        return np.logical_and.reduce([v for k, v in c.items() if k not in without])

    @cached_property
    def swings(self) -> dict[int, np.ndarray]:
        """Swing highs (+1) and lows (-1): beyond the 3 candles on each side. Known 3 candles later."""
        n, out = 2 * SWING + 1, {}
        for side, x in ((1, self.high), (-1, -self.low)):
            if len(x) < n:
                out[side] = np.array([], dtype=int)
                continue
            w = np.lib.stride_tricks.sliding_window_view(x, n)
            others = np.delete(w, SWING, axis=1).max(axis=1)
            out[side] = np.flatnonzero(w[:, SWING] > others) + SWING
        return out

    def divergence(self, i: int, side: int) -> tuple[int, int] | None:
        """The last two confirmed swings, if they show price and RSI disagreeing in favour of `side`.
        side +1: a lower low with a higher RSI. side -1: a higher high with a lower RSI."""
        known = self.swings[-side]
        k = int(np.searchsorted(known, i - SWING, side="right"))
        if k < 2:
            return None
        a, b = int(known[k - 2]), int(known[k - 1])
        price = self.low if side > 0 else self.high
        if i - a > SWING_WINDOW or np.isnan(self.rsi[a]):
            return None
        return (a, b) if side * (price[b] - price[a]) < 0 < side * (self.rsi[b] - self.rsi[a]) else None


@dataclass(frozen=True)
class Signal:
    minute: int  # when the candle closed, which is the earliest anyone could act
    side: int
    price: float  # that close
    stop: float
    atr: float
    step: int  # minutes per candle, for the 10-candle horizon


@dataclass(frozen=True)
class Trade:
    symbol: str
    side: int
    entry_minute: int
    exit_minute: int
    entry: float  # before slippage
    exit: float
    stop: float
    atr: float
    reason: str  # stop, band, target or close of day
    best: float  # furthest in favour before the exit, in ATR
    big_move: bool  # moved 2 x ATR in favour within 10 candles, whatever the trade did
    wrong_way: bool  # moved 2 x ATR against it in the same time
    cost: float  # charges and slippage per share

    @property
    def gross(self) -> float:
        return self.side * (self.exit - self.entry)

    @property
    def net(self) -> float:
        return self.gross - self.cost

    @property
    def net_pct(self) -> float:
        return self.net / self.entry


class Market:
    """One symbol's minutes, with every timeframe built from them on demand."""

    def __init__(self, symbol: str, one: Candles) -> None:
        self.symbol, self.one = symbol, one
        self._frames: dict[int, Frame] = {}

    def frame(self, minutes: int) -> Frame:
        if minutes not in self._frames:
            self._frames[minutes] = Frame(self.one, minutes)
        return self._frames[minutes]

    def base(self, minutes: int = 5, sides: tuple[int, ...] = (1, -1), without: dict[int, tuple[str, ...]] | None = None,
             keep: Callable[[Frame, int, int], bool] | None = None, any_time: bool = False) -> list[Signal]:
        """Signals inside the entry window, oldest first. `keep(frame, i, side)` can drop one."""
        f = self.frame(minutes)
        clock = f.end % DAY
        window = ((clock >= FIRST_ENTRY) & (clock <= LAST_ENTRY)) | any_time
        out = []
        for side in sides:
            for i in np.flatnonzero(f.fires(side, (without or {}).get(side, ())) & window):
                if keep is None or keep(f, int(i), side):
                    out.append(self.signal(f, int(i), side))
        return sorted(out, key=lambda s: s.minute)

    @staticmethod
    def signal(f: Frame, i: int, side: int) -> Signal:
        return Signal(int(f.end[i]), side, float(f.close[i]), float((f.low if side > 0 else f.high)[i]), float(f.atr[i]), f.minutes)

    # ---------- following a trade ----------

    def reach(self, minute: int, side: int, price: float, atr: float, step: int) -> bool:
        """Did price move 2 x ATR in favour within 10 candles, before 15:15?"""
        until = min(minute + HORIZON * step, minute // DAY * DAY + FLAT)
        a, b = np.searchsorted(self.one.start, [minute, until])
        x = (self.one.high if side > 0 else self.one.low)[a:b]
        return bool(len(x) and side * ((x.max() if side > 0 else x.min()) - price) >= 2 * atr)

    def follow(self, s: Signal, cost: "Costs", target: float | None = None, band_exit: bool = True) -> Trade | None:
        one, five = self.one, self.frame(5)
        flat = s.minute // DAY * DAY + FLAT
        a, b = np.searchsorted(one.start, [s.minute, flat])
        if a == b:
            return None
        goal = s.price + s.side * target * s.atr if target else None
        best, price, minute, reason = 0.0, s.price, s.minute, "close of day"
        for j in range(a, b):
            worst, top = (one.low[j], one.high[j]) if s.side > 0 else (one.high[j], one.low[j])
            minute, price = int(one.start[j]) + 1, float(one.close[j])
            if s.side * (worst - s.stop) <= 0:
                price, reason = float(s.side * min(s.side * s.stop, s.side * one.open[j])), "stop"
                break
            best = max(best, s.side * (top - s.price) / s.atr)
            if goal is not None and s.side * (top - goal) >= 0:
                price, reason = float(s.side * max(s.side * goal, s.side * one.open[j])), "target"
                break
            if band_exit and (minute % DAY - OPEN) % 5 == 0:
                k = five.last_closed(minute)
                if five.end[k] == minute and s.side * (five.close[k] - five.mid[k]) < 0:
                    reason = "middle band"
                    break
        return Trade(self.symbol, s.side, s.minute, minute, s.price, price, s.stop, s.atr, reason, best,
                     self.reach(s.minute, s.side, s.price, s.atr, s.step), self.reach(s.minute, -s.side, s.price, s.atr, s.step),
                     cost.per_share(self.symbol, day_of(s.minute), s.side, s.price, price))

    def trades(self, signals: Iterable[Signal], cost: "Costs", target: float | None = None, band_exit: bool = True) -> list[Trade]:
        out: list[Trade] = []
        for s in signals:
            if out and s.minute < out[-1].exit_minute:
                continue
            if t := self.follow(s, cost, target, band_exit):
                out.append(t)
        return out

    # ---------- the six changes to the base ----------

    def three_minute(self) -> list[Signal]:
        """1. The base rules on 3-minute candles, with the last closed 5-minute MACD on the same side."""
        five = self.frame(5)
        return self.base(3, keep=lambda f, i, side: side * five.hist[five.last_closed(int(f.end[i]))] > 0)

    def agrees(self, minute: int, side: int, bias: bool = True, confirm: bool = True) -> bool:
        """2. Bias: 1h and 30m closes beyond their middle bands. Confirm: 15m and 10m MACD on the same side."""
        def last(m: int, value: Callable[[Frame], np.ndarray]) -> bool:
            f = self.frame(m)
            k = f.last_closed(minute)
            return k >= 0 and side * value(f)[k] > 0
        return ((not bias or all(last(m, lambda f: f.close - f.mid) for m in (60, 30)))
                and (not confirm or all(last(m, lambda f: f.hist) for m in (15, 10))))

    def top_down(self, confirm: bool = True, three: bool = True, timed: bool = True) -> list[Signal]:
        """2. Bias, then confirmation, then a 5m or 3m base signal, then a 1m and 2m entry."""
        found = {s.minute: s for m in ((3, 5) if three else (5,)) for s in self.base(m)}
        out = [s for _, s in sorted(found.items()) if self.agrees(s.minute, s.side, confirm=confirm)]
        return [t for s in out if (t := self.better_entry(s))] if timed else out

    def better_entry(self, s: Signal, wait: int = 5) -> Signal | None:
        """Wait up to 5 minutes for a 1-minute dip that turns back, while the last 2-minute close is beyond
        its middle band. Otherwise enter at the end of the wait. No entry if the stop is hit first."""
        one, two = self.one, self.frame(2)
        a = int(np.searchsorted(one.start, s.minute))
        dipped, last = False, None
        over = len(one) > 0 and one.start[-1] + 1 >= s.minute + wait  # else the wait is still running
        for j in range(a, min(a + wait, len(one))):
            if one.start[j] >= s.minute + wait:
                break
            if s.side * ((one.low if s.side > 0 else one.high)[j] - s.stop) <= 0:
                return None
            last, body = j, s.side * (one.close[j] - one.open[j])
            k = two.last_closed(int(one.start[j]) + 1)
            if dipped and body > 0 and s.side * (two.close[k] - two.mid[k]) > 0:
                over = True
                break
            dipped = dipped or body < 0
        return None if last is None or not over else replace(s, minute=int(one.start[last]) + 1, price=float(one.close[last]))

    def without_opposing_divergence(self) -> list[Signal]:
        """3a. Skip a signal when the last two confirmed swings diverge against it."""
        return self.base(keep=lambda f, i, side: f.divergence(i, -side) is None)

    def divergence_only(self) -> list[Signal]:
        """3b. Two confirmed swings diverge, then a close breaks the swing between them. No other rule."""
        f, out = self.frame(5), []
        clock = f.end % DAY
        for side in (1, -1):
            beyond, limit, against = (f.high, f.low, f.swings[1]) if side > 0 else (f.low, f.high, f.swings[-1])
            for b in f.swings[-side]:
                seen = int(b) + SWING
                if seen >= len(f) or (pair := f.divergence(seen, side)) is None or pair[1] != b:
                    continue
                between = against[(against > pair[0]) & (against < b)]
                level = beyond[between[-1]] if len(between) else side * (side * beyond[pair[0]:b + 1]).max()
                for i in range(seen, min(int(b) + BREAK_WITHIN + 1, len(f))):
                    if side * (limit[i] - limit[b]) < 0:
                        break  # a new extreme cancels the pattern
                    if side * (f.close[i] - level) > 0:
                        if FIRST_ENTRY <= clock[i] <= LAST_ENTRY:
                            out.append(self.signal(f, i, side))
                        break
        return sorted(out, key=lambda s: s.minute)

    def busy(self, times: float = 1.5) -> list[Signal]:
        """6. Signal candle volume at least 1.5 times the average of the 20 candles before it."""
        return self.base(keep=lambda f, i, side: i >= 20 and f.volume[i] >= times * f.volume[i - 20:i].mean())

    # ---------- what ordinary candles do ----------

    def usual_reach(self, minutes: int) -> Callable[[Trade], float]:
        """Share of all candles, same direction and half hour, that go on to move 2 x ATR in 10 candles."""
        f = self.frame(minutes)
        clock = f.end % DAY
        ok = np.flatnonzero((clock >= FIRST_ENTRY) & (clock <= LAST_ENTRY) & ~np.isnan(f.atr) & (np.arange(len(f)) >= SQUEEZE_WINDOW + 25))
        rate = {}
        for side in (1, -1):
            hit = np.array([self.reach(int(f.end[i]), side, float(f.close[i]), float(f.atr[i]), minutes) for i in ok], dtype=float)
            for slot in np.unique(clock[ok] // 30):
                rate[side, int(slot)] = float(hit[clock[ok] // 30 == slot].mean())
        return lambda t: rate[t.side, t.entry_minute % DAY // 30]


@dataclass(frozen=True)
class Costs:
    """Charges from zerodha.com/charges (read 23 Dec 2026), plus slippage on every fill.

    NIFTY can't be traded itself, so it is costed as one lot of the future. Stocks are costed as
    an intraday share trade of `position` rupees."""
    index_slippage: float = 1.0  # points, each way
    stock_slippage: float = 0.0003  # share of the price, each way
    position: float = 500_000.0
    lot: Callable[[date], int] = lambda day: 65

    def per_share(self, symbol: str, day: date, side: int, entry: float, exit_: float) -> float:
        future = symbol == "NIFTY"
        shares = self.lot(day) if future else max(1, int(self.position / entry))
        buy, sell = (entry, exit_) if side > 0 else (exit_, entry)
        # Budget 2026 raised the tax on selling futures from 0.02% to 0.05% on 1 April 2026.
        stt = sell * ((0.0005 if day >= date(2026, 4, 1) else 0.0002) if future else 0.00025)
        stamp = buy * (0.00002 if future else 0.00003)
        exchange = (buy + sell) * (0.0000183 if future else 0.0000307)
        sebi = (buy + sell) * 0.000001
        brokerage = sum(min(20.0, 0.0003 * p * shares) for p in (buy, sell)) / shares
        slip = 2 * self.index_slippage if future else (buy + sell) * self.stock_slippage
        return stt + stamp + exchange + sebi + brokerage + 0.18 * (brokerage + exchange + sebi) + slip
