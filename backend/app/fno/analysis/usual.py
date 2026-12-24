"""What open interest looked like on earlier days that were as far from expiry as this one. Read from stored closes; no I/O of its own."""
from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import date, timedelta

import numpy as np

from .timecharts import Board, Slice, rolling

NEAR = 2  # strikes each side of the one at the money that count as close to the price
AROUND = 10  # strikes each side that the Open interest pages show at first


def days_to(expiry: str, day: str) -> int:
    return (date.fromisoformat(expiry) - date.fromisoformat(day)).days


def alike(days: int) -> tuple[int, int]:
    """Days to expiry that may be compared with this one. Open interest grows through a contract's life, so only near ones are."""
    return next(((a, z) for a, z in ((0, 0), (1, 2), (3, 4), (5, 7)) if a <= days <= z), (max(days - 3, 8), days + 3))


def first_expiry(b: Board, t: int) -> str | None:
    """The nearest expiry at one point, with one that ends that day."""
    return b.listed[t][0] if b.listed and b.listed[t] else b.nearest[t]


def past(b: Board, day: str, days: int, length: int, wanted: Iterable[str] = ("week",)) -> list[tuple[int, list[str]]]:
    """(point, expiries) of the days before `day` that were alike, over the last `length` calendar days."""
    low, high = alike(days)
    since, wanted = (date.fromisoformat(day) - timedelta(days=length)).isoformat(), tuple(wanted)
    out = []
    for t, d in enumerate(b.day):
        if since <= d < day and (expiries := rolling(b, t, wanted)) and low <= days_to(expiries[0], d) <= high:
            out.append((t, expiries))
    return out


def totals(b: Board, days: list[tuple[int, list[str]]]) -> list[tuple[float, float]]:
    """CE and PE open interest on each of those days."""
    out = []
    for t, expiries in days:
        if held := [s for e in expiries if (s := b.slice(t, e))]:
            ce, pe = sum(s.oi.sum(axis=0) for s in held)
            out.append((float(ce), float(pe)))
    return out


def top_share(held: Iterable[float], most: int = 3) -> float | None:
    v = sorted(held, reverse=True)
    return sum(v[:most]) / sum(v) if sum(v) else None


def top_shares(b: Board, days: list[tuple[int, list[str]]], side: int, fewest: int) -> list[float]:
    """The share the three largest strikes held on each of those days, of the nearest expiry."""
    slices = [s for t, expiries in days if (s := b.slice(t, expiries[0]))]
    return [v for s in slices if np.count_nonzero(s.oi[:, side]) >= fewest and (v := top_share(s.oi[:, side].tolist())) is not None]


def near_shares(b: Board, days: list[tuple[int, list[str]]], side: int) -> list[float]:
    """The share of a day's additions that lay close to the price, on the strikes the page shows. Expiry days and the day after are left out."""
    out = []
    for t, (e, *_) in days:
        if not t or b.day[t] in b.listed[t] or b.day[t - 1] in b.listed[t - 1]:
            continue
        now, was, money = b.slice(t, e), b.slice(t - 1, e), b.money(t, e)
        if now is None or was is None or money is None or (at := now.find(money.strike)) is None or at < AROUND or at + AROUND >= len(now.strikes):
            continue
        moved = [_moved(now, was, i, side) for i in range(at - AROUND, at + AROUND + 1)]
        rises = [max(m, 0) for m in moved]
        if sum(rises) > 0 and sum(moved) >= 0:
            out.append(sum(rises[AROUND - NEAR:AROUND + NEAR + 1]) / sum(rises))
    return out


def _moved(now: Slice, was: Slice, i: int, side: int) -> float:
    j = was.find(float(now.strikes[i]))
    return float(now.oi[i, side] - (was.oi[j, side] if j is not None else 0))


def reader(b: Board, day: str, days: int, length: int, wanted: Iterable[str] = ("week",)) -> Callable[..., list]:
    """`past` once, then any of the figures above over the same days."""
    found = past(b, day, days, length, wanted)
    return lambda of, *more: of(b, found, *more)
