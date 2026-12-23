"""Option figures drawn over time: straddles, open interest, PCR, max pain and volatility. No I/O.

A `Board` holds one symbol on a shared time axis, either one point a day from stored closes or one per
candle from Kite (see marketdata.live). Everything here gives one value per point, or None when it is not known.
"""
from __future__ import annotations

import math
from bisect import bisect_left, bisect_right
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

import numpy as np

from .history import MIN_HISTORY, YEAR
from .pricing import DEFAULT_RATE, implied_vol

SIDES = ("CE", "PE")
MAX_GAP = 0.03  # a strike further than this from the forward is not "at the money"
Line = list[float | None]


@dataclass(frozen=True)
class Slice:
    """One expiry at one moment. Columns are CE and PE; a price is NaN where the option has not traded."""
    strikes: np.ndarray
    price: np.ndarray
    volume: np.ndarray
    oi: np.ndarray

    def find(self, strike: float) -> int | None:
        i = int(np.searchsorted(self.strikes, strike - 1e-6))
        return i if i < len(self.strikes) and abs(self.strikes[i] - strike) < 1e-6 else None


@dataclass(frozen=True)
class Money:
    strike: float
    iv: float | None
    forward: float


@dataclass
class Board:
    at: list[str]
    day: list[str]
    spot: Line
    spot_before: Line  # the close of the session before each point
    vix: Line
    nearest: list[str | None]  # the expiry "Automatic" uses at each point
    slice: Callable[[int, str], Slice | None]
    before: Callable[[int, str], Slice | None]  # the same expiry at the close of the session before
    years: Callable[[int, str], float]
    futures: dict[str, Line] = field(default_factory=dict)  # expiry -> open interest
    known: Callable[[int, str], Money | None] | None = None  # already stored at-the-money figures
    intraday: bool = False
    future: Line | None = None  # price of the nearest future
    listed: list[list[str]] = field(default_factory=list)  # expiries at each point, with one that ends that day
    months: list[dict[str, float] | None] = field(default_factory=list)  # futures expiry -> open interest, None where only the total is stored
    _money: dict = field(default_factory=dict)

    def __len__(self) -> int:
        return len(self.at)

    def money(self, t: int, expiry: str | None) -> Money | None:
        """The strike nearest the forward where both sides have a price, and its volatility."""
        if expiry is None:
            return None
        if (t, expiry) not in self._money:
            self._money[t, expiry] = (self.known and self.known(t, expiry)) or self._work_out(t, expiry)
        return self._money[t, expiry]

    def _work_out(self, t: int, expiry: str) -> Money | None:
        s, spot, years = self.slice(t, expiry), self.spot[t], self.years(t, expiry)
        if s is None or not spot:
            return None
        both = np.nonzero(np.isfinite(s.price).all(axis=1))[0]
        if not len(both):
            return None
        growth = math.exp(DEFAULT_RATE * years)
        near = both[np.argsort(np.abs(s.strikes[both] - spot * growth), kind="stable")[:5]]
        forward = spot * growth
        if len(near) >= 3:  # put-call parity on the strikes nearest the price
            parity = float(np.median(s.strikes[near] + growth * (s.price[near, 0] - s.price[near, 1])))
            forward = parity if abs(parity / spot - 1) < 0.05 else forward
        i = both[np.argmin(np.abs(s.strikes[both] - forward))]
        strike = float(s.strikes[i])
        if abs(strike / forward - 1) > MAX_GAP:
            return None
        ivs = [v for r, p in zip(SIDES, s.price[i]) if (v := implied_vol(r, float(p), forward, strike, years))]
        return Money(strike, sum(ivs) / len(ivs) if ivs else None, forward)


def _clean(v: float | None) -> float | None:
    return None if v is None or not math.isfinite(v) else float(v)


def expiries_at(b: Board, expiry: str | None) -> list[str | None]:
    return b.nearest if expiry is None else [expiry] * len(b)


def strategy(b: Board, legs: list[tuple[str, float, str, int]] | None, expiry: str | None) -> dict:
    """What a set of options cost over time, per share. `legs` holds (CE or PE, strike, expiry, quantity), sold ones
    as minus. Without legs it is one straddle, moved to the at-the-money strike of each moment."""
    out: dict = {k: [] for k in ("price", "before", "vwap", "strike", "volume", "ce_oi", "pe_oi")}
    count = 2 if legs is None else len(legs)
    each: list[Line] = [[] for _ in range(count)]
    paid = traded = 0.0
    for t, e in enumerate(expiries_at(b, expiry)):
        if legs is None:
            m = b.money(t, e)
            now = [("CE", m.strike, e, 1), ("PE", m.strike, e, 1)] if m else []
        else:
            m, now = None, legs
        price, volume, oi, before = 0.0 if now else math.nan, 0.0, {"CE": 0.0, "PE": 0.0}, 0.0 if now else math.nan
        seen = {"CE": False, "PE": False}
        for j in range(count):
            each[j].append(None)
        for j, (right, strike, x, quantity) in enumerate(now):
            s, side = b.slice(t, x), SIDES.index(right)
            i = s.find(strike) if s else None
            p = float(s.price[i, side]) if i is not None else math.nan
            each[j][-1] = _clean(p)
            price += quantity * p
            if i is not None:
                volume += abs(quantity) * float(s.volume[i, side])
                oi[right] += float(s.oi[i, side])
                seen[right] = True
            was = b.before(t, x)
            k = was.find(strike) if was else None
            before += quantity * (float(was.price[k, side]) if k is not None else math.nan)
        if t and b.day[t] != b.day[t - 1]:
            paid = traded = 0.0
        if math.isfinite(price) and volume:
            paid, traded = paid + price * volume, traded + volume
        out["price"].append(_clean(price))
        out["before"].append(_clean(before))
        out["vwap"].append(paid / traded if b.intraday and traded else None)
        out["strike"].append(m.strike if m else None)
        out["volume"].append(volume)
        for right in SIDES:
            out[f"{right.lower()}_oi"].append(oi[right] if seen[right] else None)
    return {**out, "legs": each}


def open_interest(b: Board, expiries: list[str] | None, strikes: set[float] | None, ahead: int = 0) -> tuple[Line, Line]:
    """Total CE and PE open interest. `expiries` None means the nearest expiry at each point, or with `ahead` 1
    the one that is nearest at the point after."""
    ce: Line = []
    pe: Line = []
    masks: dict[int, np.ndarray] = {}
    wanted = np.array(sorted(strikes)) if strikes is not None else None
    for t in range(len(b)):
        slices = [s for e in (expiries if expiries is not None else [b.nearest[min(t + ahead, len(b) - 1)]]) if e and (s := b.slice(t, e))]
        if not slices or (wanted is not None and not len(wanted)):
            ce.append(None)
            pe.append(None)
            continue
        total = np.zeros(2)
        for s in slices:
            if wanted is None:
                total += s.oi.sum(axis=0)
                continue
            key = id(s.strikes)
            if key not in masks:
                masks[key] = np.isin(s.strikes, wanted)
            total += s.oi[masks[key]].sum(axis=0)
        ce.append(float(total[0]))
        pe.append(float(total[1]))
    return ce, pe


def change(values: Line, before: Line | None = None) -> Line:
    """Each point less the one before it, which may come from another line."""
    return [None] + [b - a if a is not None and b is not None else None for a, b in zip(before or values, values[1:])]


def open_interest_change(b: Board, expiries: list[str] | None, strikes: set[float] | None) -> tuple[Line, Line]:
    """Since the point before, in the same contracts: when the nearest expiry moves on, the new one is compared with itself."""
    now, was = open_interest(b, expiries, strikes), open_interest(b, expiries, strikes, ahead=1)
    return change(now[0], was[0]), change(now[1], was[1])


def by_strike(b: Board, expiries: list[str] | None, start: str | None, end: str | None) -> dict:
    """CE and PE open interest of every strike at two moments. No start means the close of the session before the end,
    and no end means the latest. A strike that was not listed at the start had none then."""
    last = len(b) - 1 if end is None else max(bisect_right(b.at, end) - 1, 0)
    first = None if start is None else min(max(bisect_right(b.at, start) - 1, 0), last)
    now: dict[float, np.ndarray] = {}
    was: dict[float, np.ndarray] = {}
    unlisted = []
    for e in expiries if expiries is not None else [b.nearest[last]]:
        s = b.slice(last, e) if e else None
        if s is None:
            continue
        old = b.before(last, e) if first is None else b.slice(first, e)
        if old is None:
            unlisted.append(e)
        for i, k in enumerate(s.strikes.tolist()):
            now[k] = now.get(k, 0) + s.oi[i]
            j = old.find(k) if old is not None else None
            was[k] = was.get(k, 0) + (old.oi[j] if j is not None else 0)
        for i, k in enumerate(old.strikes.tolist() if old is not None else ()):  # closed completely in between
            if s.find(k) is None:
                now[k], was[k] = now.get(k, 0) + np.zeros(2), was.get(k, 0) + old.oi[i]
    strikes = sorted(now)
    side = lambda held, i: [float(held[k][i]) if isinstance(held[k], np.ndarray) else 0.0 for k in strikes]  # noqa: E731
    return {"start": None if first is None else b.at[first], "end": b.at[last], "strikes": strikes, "unlisted": unlisted, "expiries": b.listed[last] if b.listed else [],
            "spot": [b.spot_before[last] if first is None else b.spot[first], b.spot[last]],
            "was": {"ce": side(was, 0), "pe": side(was, 1)}, "now": {"ce": side(now, 0), "pe": side(now, 1)}}


ROLLS = ("week", "next_week", "month", "next_month")


def rolling(b: Board, t: int, wanted: Iterable[str]) -> list[str]:
    """The expiries that the current and next week, and the current and next month, stood for at one point. An expiry
    counts through its last day. Weeks are simply the two nearest, whatever they are."""
    listed = b.listed[t]
    # A future ends with every monthly expiry. Without them, the last expiry of a calendar month is the monthly one.
    ends = b.months[t] or [e for e, after in zip(listed, [*listed[1:], None]) if not after or after[:7] != e[:7]]
    months = sorted(e for e in ends if e in listed)
    found = dict(zip(ROLLS, (*listed[:2], *[None] * (2 - len(listed[:2])), *months[:2])))
    return sorted({e for w in wanted if (e := found.get(w))})


def rolling_oi(b: Board, wanted: Iterable[str]) -> tuple[Line, Line]:
    """CE and PE open interest of those expiries at each point."""
    totals = []
    for t in range(len(b)):
        slices = [s for e in rolling(b, t, wanted) if (s := b.slice(t, e))]
        totals.append(sum(s.oi.sum(axis=0) for s in slices) if slices else (None, None))
    return [_clean(x[0]) for x in totals], [_clean(x[1]) for x in totals]


BUILDUPS = {(1, 1): "Long buildup", (1, -1): "Short covering", (-1, 1): "Short buildup", (-1, -1): "Long unwinding"}


def rolling_futures(b: Board, wanted: Iterable[str]) -> tuple[Line, Line, list[str | None]]:
    """Open interest of the current and next month's futures, its change since the point before in the same months,
    and what that says together with the price. Days with only a stored total use that."""
    oi: Line = []
    moved: Line = []
    kinds: list[str | None] = []
    sign = lambda v: (v > 0) - (v < 0)  # noqa: E731
    for t in range(len(b)):
        now, was = b.months[t], b.months[t - 1] if t else None
        if now is None:
            total, before = b.futures["all"][t], b.futures["all"][t - 1] if t else None
        else:
            picked = [e for w, e in zip(("month", "next_month"), sorted(now)) if w in wanted]
            total = sum(now[e] for e in picked) if picked else None
            before = sum(was.get(e, 0) for e in picked) if picked and was else None
        oi.append(total)
        moved.append(total - before if total is not None and before is not None else None)
        a, z = b.spot_before[t], b.spot[t]
        kinds.append(None if moved[t] is None or a is None or z is None else BUILDUPS.get((sign(z - a), sign(moved[t])), "No change"))
    return oi, moved, kinds


def ratio(ce: Line, pe: Line) -> Line:
    return [p / c if c and p is not None else None for c, p in zip(ce, pe)]


def max_pain(b: Board, expiry: str | None) -> Line:
    """The expiry level at which option holders in total would collect the least."""
    out: Line = []
    for t, e in enumerate(expiries_at(b, expiry)):
        s = b.slice(t, e) if e else None
        if s is None or not s.oi.any():
            out.append(None)
            continue
        k, (ce, pe) = s.strikes, s.oi.T
        # Sums over the strikes below and above each level, instead of comparing every pair.
        below, above = np.cumsum(ce), pe.sum() - np.cumsum(pe)
        paid = k * below - np.cumsum(ce * k) + ((pe * k).sum() - np.cumsum(pe * k)) - k * above
        out.append(float(k[np.argmin(paid)]))
    return out


def option_iv(b: Board, expiry: str | None, strike: float | None = None) -> Line:
    """Volatility at the money, or at one strike from its out-of-the-money side."""
    out: Line = []
    for t, e in enumerate(expiries_at(b, expiry)):
        m = b.money(t, e)
        if strike is None or m is None:
            out.append(m.iv if m else None)
            continue
        s = b.slice(t, e)
        i, side = (s.find(strike) if s else None), 0 if strike >= m.forward else 1
        p = float(s.price[i, side]) if i is not None else math.nan
        out.append(implied_vol(SIDES[side], p, m.forward, strike, b.years(t, e)) if math.isfinite(p) else None)
    return out


def iv_percentile(b: Board, iv: Line, past: list[tuple[str, float]]) -> Line:
    """Share of the year before each point on which at-the-money volatility closed lower. `past` is (day, IV), oldest first."""
    days = [d for d, _ in past]
    out: Line = []
    for day, v in zip(b.day, iv):
        end = bisect_left(days, day)
        year = [x for _, x in past[max(0, end - YEAR):end]]
        out.append(sum(x < v for x in year) / len(year) if v is not None and len(year) >= MIN_HISTORY else None)
    return out
