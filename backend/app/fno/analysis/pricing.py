"""Black-76 pricing, implied volatility and Greeks (standard library only).

Indian index and stock options are European and cash/physically settled at expiry,
so the closed form applies. Prices are quoted off the *forward*, not spot: the
forward is what the option market is actually pricing, and using spot instead
makes call IV and put IV at the same strike disagree.

Units: volatility and rates are decimals (0.13 = 13%); `t` is in years.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
MARKET_OPEN = time(9, 15)
MARKET_CLOSE = time(15, 30)
MINUTES_PER_YEAR = 365.0 * 24 * 60
DEFAULT_RATE = 0.065

_SQRT_2PI = math.sqrt(2 * math.pi)
_MIN_VOL, _MAX_VOL = 1e-4, 5.0


def _cdf(x: float) -> float:
    return 0.5 * math.erfc(-x / math.sqrt(2))


def _pdf(x: float) -> float:
    return math.exp(-0.5 * x * x) / _SQRT_2PI


def check_right(right: str) -> str:
    if right not in ("CE", "PE"):
        raise ValueError(f"right must be 'CE' or 'PE', got {right!r}")
    return right


def years_to_expiry(now: datetime, expiry: date) -> float:
    """Calendar time from `now` to the 15:30 IST close on `expiry`, never negative."""
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    end = datetime.combine(expiry, MARKET_CLOSE, IST)
    return max((end - now).total_seconds() / 60, 0.0) / MINUTES_PER_YEAR


def intrinsic(right: str, underlying: float, strike: float) -> float:
    sign = 1 if check_right(right) == "CE" else -1
    return max(sign * (underlying - strike), 0.0)


def _d1(forward: float, strike: float, t: float, vol: float) -> float:
    sd = vol * math.sqrt(t)
    return math.log(forward / strike) / sd + 0.5 * sd


def price(right: str, forward: float, strike: float, t: float, vol: float,
          rate: float = DEFAULT_RATE) -> float:
    """Black-76 premium. At expiry (or zero vol) this is discounted intrinsic."""
    check_right(right)
    if forward <= 0 or strike <= 0:
        raise ValueError("forward and strike must be positive")
    disc = math.exp(-rate * max(t, 0.0))
    if t <= 0 or vol <= 0:
        return disc * intrinsic(right, forward, strike)
    d1 = _d1(forward, strike, t, vol)
    d2 = d1 - vol * math.sqrt(t)
    if right == "CE":
        return disc * (forward * _cdf(d1) - strike * _cdf(d2))
    return disc * (strike * _cdf(-d2) - forward * _cdf(-d1))


def implied_vol(right: str, premium: float, forward: float, strike: float, t: float,
                rate: float = DEFAULT_RATE) -> float | None:
    """Volatility that reproduces `premium`, or None when no volatility can.

    None is the honest answer for a price at or below intrinsic (stale quote,
    crossed market) or above the no-arbitrage ceiling; callers show a blank rather
    than a made-up number. Bisection: slower than Newton but cannot diverge.
    """
    if t <= 0 or premium <= 0:
        return None
    if premium <= price(right, forward, strike, t, _MIN_VOL, rate) + 1e-9:
        return None
    if premium >= price(right, forward, strike, t, _MAX_VOL, rate):
        return None
    lo, hi = _MIN_VOL, _MAX_VOL
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if price(right, forward, strike, t, mid, rate) < premium:
            lo = mid
        else:
            hi = mid
        if hi - lo < 1e-7:
            break
    return 0.5 * (lo + hi)


@dataclass(frozen=True)
class Greeks:
    """Per-share sensitivities in the units traders quote.

    delta: premium change per 1-point underlying move
    gamma: delta change per 1-point underlying move
    theta: premium change per *calendar day* (negative for a long option)
    vega:  premium change per 1 volatility point (1% absolute)
    """

    delta: float
    gamma: float
    theta: float
    vega: float


def greeks(right: str, forward: float, strike: float, t: float, vol: float,
           rate: float = DEFAULT_RATE) -> Greeks:
    check_right(right)
    if t <= 0 or vol <= 0:
        itm = intrinsic(right, forward, strike) > 0
        return Greeks((1.0 if right == "CE" else -1.0) if itm else 0.0, 0.0, 0.0, 0.0)
    disc = math.exp(-rate * t)
    root = math.sqrt(t)
    d1 = _d1(forward, strike, t, vol)
    delta = disc * (_cdf(d1) if right == "CE" else _cdf(d1) - 1.0)
    gamma = disc * _pdf(d1) / (forward * vol * root)
    vega = disc * forward * _pdf(d1) * root
    decay = -disc * forward * _pdf(d1) * vol / (2 * root)
    theta = decay + rate * price(right, forward, strike, t, vol, rate)
    return Greeks(delta, gamma, theta / 365.0, vega / 100.0)


def prob_above(level: float, forward: float, t: float, vol: float) -> float:
    """Risk-neutral probability the underlying finishes above `level`."""
    if level <= 0:
        return 1.0
    if t <= 0 or vol <= 0:
        return 1.0 if forward > level else 0.0
    return _cdf(_d1(forward, level, t, vol) - vol * math.sqrt(t))
