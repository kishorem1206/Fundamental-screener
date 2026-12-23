"""Multi-leg payoff of options and futures, break-evens, Greeks and charges.

All money is in rupees for the whole position. Charges cover the entry orders and
an exit by selling/buying back each leg that still has value; a leg that ends
worthless needs no exit order. Slippage is not included: use the price you expect
to be filled at.
"""
from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from ..config import CostConfig
from ..costs import CostBreakdown, Fill, fill_costs, futures_costs
from ..instruments import Side
from .pricing import DEFAULT_RATE, IST, MARKET_CLOSE, check_right, greeks, price, prob_above, years_to_expiry

CURVE_POINTS = 161
GRID_STEPS = (0.0025, 0.005, 0.01, 0.015, 0.02, 0.025, 0.03, 0.04, 0.05, 0.075, 0.1)
MAX_LEGS = 20
FUTURE = "FUT"


@dataclass(frozen=True)
class Leg:
    right: str
    side: str  # "BUY" | "SELL"
    strike: float  # 0 for a future
    expiry: date
    lots: int
    lot_size: int
    entry: float  # premium per share, or the futures price
    iv: float | None = None  # needed only to value the leg before its expiry
    iv_shift: float = 0.0  # added to this leg's volatility, on top of the shift of the whole position

    def __post_init__(self) -> None:
        if self.right != FUTURE:
            check_right(self.right)
        if self.side not in ("BUY", "SELL"):
            raise ValueError(f"side must be BUY or SELL, got {self.side!r}")
        if self.lots < 1 or self.lot_size < 1:
            raise ValueError("lots and lot size must be at least 1")
        if (self.strike <= 0 and self.right != FUTURE) or self.entry < 0:
            raise ValueError("strike must be positive and entry price cannot be negative")

    @property
    def shares(self) -> int:
        return self.lots * self.lot_size

    @property
    def sign(self) -> int:
        return 1 if self.side == "BUY" else -1


@dataclass(frozen=True)
class CurvePoint:
    underlying: float
    at_expiry: float  # net of charges, at the first expiry among the legs
    scenario: float  # net of charges, on the chosen day at the chosen volatility


@dataclass(frozen=True)
class LegValue:
    """One leg at the target price, day and volatility. Per share; Greeks and decay count a sold leg as minus."""

    price: float
    delta: float
    gamma: float
    theta: float
    vega: float
    decay: float  # change in one more day if nothing else moves


@dataclass(frozen=True)
class Grid:
    """Profit or loss for each price move (rows) at each time (columns)."""

    moves: tuple[float, ...]
    times: tuple[datetime, ...]
    pnl: tuple[tuple[float, ...], ...]


@dataclass(frozen=True)
class PayoffResult:
    curve: tuple[CurvePoint, ...]
    grid: Grid
    horizon: date
    net_premium: float  # positive = you pay, negative = you receive
    entry_charges: float
    exit_charges: float  # if closed at the current mark
    max_profit: float | None  # None = unlimited
    max_loss: float | None  # negative number; None = unlimited
    breakevens: tuple[float, ...]
    prob_profit: float | None
    delta: float  # rupees per 1-point move
    gamma: float
    theta: float  # rupees per calendar day
    vega: float  # rupees per 1 volatility point
    warnings: tuple[str, ...]
    sd: float  # one standard deviation of the price by the horizon, in points
    when: datetime  # the moment the scenario is valued at
    target: float
    target_pnl: float  # at the target price in the scenario
    target_expiry_pnl: float
    legs: tuple[LegValue, ...]
    table: tuple[CurvePoint, ...]  # around the target, at round prices
    target_breakevens: tuple[float, ...]  # in the scenario, within the plotted range
    target_forwards: tuple[tuple[date, float], ...]  # expiry -> the futures price that goes with the target


def order_costs(symbol: str, right: str, day: date, side: Side, price: float, shares: int, cfg: CostConfig) -> CostBreakdown:
    return (futures_costs if right == FUTURE else fill_costs)(Fill(day, side, price, shares, symbol), cfg)


class _Position:
    def __init__(self, legs: list[Leg], spot: float, forwards: dict[date, float], now: datetime,
                 rate: float, cfg: CostConfig, iv_shift: float, charged: bool = True, booked: float = 0.0, symbol: str = "NIFTY") -> None:
        self.charged, self.booked, self.symbol = charged, booked, symbol
        self.legs, self.spot, self.now, self.rate, self.cfg = legs, spot, now, rate, cfg
        self.iv_shift = iv_shift
        self.years0 = {leg.expiry: years_to_expiry(now, leg.expiry) for leg in legs}
        # Carry is stored as an annual rate so the forward premium melts away towards expiry.
        self.carry = {
            e: math.log(forwards.get(e, spot * math.exp(rate * t)) / spot) / t if t > 0 else 0.0
            for e, t in self.years0.items()
        }
        self.entry_charges = sum(
            order_costs(symbol, leg.right, now.date(), Side(leg.side), leg.entry, leg.shares, cfg).total for leg in legs)

    def forward(self, leg: Leg, spot: float, when: datetime) -> tuple[float, float]:
        t = years_to_expiry(when, leg.expiry)
        return spot * math.exp(self.carry[leg.expiry] * t), t

    def mark(self, leg: Leg, spot: float, when: datetime) -> float:
        fwd, t = self.forward(leg, spot, when)
        if leg.right == FUTURE:
            return fwd
        if t > 0 and not leg.iv:
            raise ValueError(f"{leg.strike:g} {leg.right} needs an IV to be valued before its expiry")
        return price(leg.right, fwd, leg.strike, t, self.vol(leg), self.rate)

    def vol(self, leg: Leg) -> float:
        return max(leg.iv + self.iv_shift + leg.iv_shift, 0.01) if leg.iv else 0.0

    def exit_charges(self, marks: list[float], day: date) -> float:
        return sum(
            order_costs(self.symbol, leg.right, day, Side.SELL if leg.side == "BUY" else Side.BUY, m, leg.shares, self.cfg).total
            for leg, m in zip(self.legs, marks) if m >= 0.05)

    def pnl(self, spot: float, when: datetime) -> float:
        marks = [self.mark(leg, spot, when) for leg in self.legs]
        gross = sum(leg.sign * (m - leg.entry) * leg.shares for leg, m in zip(self.legs, marks))
        gross += self.booked
        return gross - self.entry_charges - self.exit_charges(marks, when.date()) if self.charged else gross

    def value(self, leg: Leg, spot: float, when: datetime, end: datetime) -> LegValue:
        now = self.mark(leg, spot, when)
        later = self.mark(leg, spot, max(min(when + timedelta(days=1), end), when))
        fwd, t = self.forward(leg, spot, when)
        if leg.right == FUTURE:
            g = (fwd / spot, 0.0, 0.0, 0.0)
        else:
            x = greeks(leg.right, fwd, leg.strike, t, self.vol(leg), self.rate)
            g = (x.delta, x.gamma, x.theta, x.vega)
        return LegValue(now, *(leg.sign * v for v in g), leg.sign * (later - now))


def _grid(pos: _Position, sd: float, close: datetime) -> Grid:
    step = next((s for s in GRID_STEPS if s >= 0.45 * sd / pos.spot), GRID_STEPS[-1])
    moves = tuple(i * step for i in range(4, -5, -1))
    today = pos.now.astimezone(IST).date()
    days = [d for i in range(1, (close.astimezone(IST).date() - today).days)
            if (d := today + timedelta(days=i)).weekday() < 5]
    picked = [days[round(i * (len(days) - 1) / 3)] for i in range(4)] if len(days) > 4 else days
    times = (pos.now, *(datetime.combine(d, MARKET_CLOSE, IST) for d in picked), close)
    return Grid(moves, times, tuple(tuple(pos.pnl(pos.spot * (1 + m), t) for t in times) for m in moves))


def _around(target: float, step: float, each: int = 10) -> list[float]:
    """Round prices on both sides of the target, with the target itself in its place."""
    middle = round(target / step)
    return sorted({k * step for k in range(middle - each, middle + each + 1) if k > 0} | {target})


def _crossings(path: list[tuple[float, float]], pnl: Callable[[float], float]) -> tuple[float, ...]:
    """Prices at which profit turns into loss or back."""
    out = []
    for (a, v0), (b, v1) in zip(path, path[1:]):
        if (neg := v0 < 0) != (v1 < 0):
            for _ in range(60):
                m = 0.5 * (a + b)
                a, b = (m, b) if (pnl(m) < 0) == neg else (a, m)
            out.append(0.5 * (a + b))
    return tuple(out)


def analyse_payoff(
    legs: list[Leg], spot: float, now: datetime, *, forwards: dict[date, float] | None = None,
    atm_iv: float | None = None, is_stock: bool = False, rate: float = DEFAULT_RATE,
    cfg: CostConfig = CostConfig(), days_ahead: int = 0, iv_shift: float = 0.0,
    target: float | None = None, interval: float | None = None, charged: bool = True, booked: float = 0.0,
    symbol: str = "NIFTY",
) -> PayoffResult:
    """`days_ahead` moves the scenario curve forward in time. `iv_shift` (0.01 = one point)
    applies wherever an option is valued before its own expiry, except the position's Greeks,
    which are for now. `charged` takes brokerage and taxes off every profit, and `booked` adds
    profit already taken. `symbol` only decides which exchange's charges apply."""
    if not 1 <= len(legs) <= MAX_LEGS:
        raise ValueError(f"a position needs 1 to {MAX_LEGS} legs")
    if spot <= 0:
        raise ValueError("spot must be positive")
    horizon = min(leg.expiry for leg in legs)
    if horizon < now.date():
        raise ValueError("a leg has already expired")
    pos = _Position(legs, spot, forwards or {}, now, rate, cfg, iv_shift, charged, booked, symbol)
    target = target or spot
    if interval is not None and target / interval > 100_000:
        raise ValueError("the interval is too small for this price")
    close = max(datetime.combine(horizon, MARKET_CLOSE, IST), now)

    when = min(datetime.combine(now.astimezone(IST).date() + timedelta(days=days_ahead), MARKET_CLOSE, IST), close) \
        if days_ahead else now

    years = years_to_expiry(now, horizon)
    vol = atm_iv or next((leg.iv for leg in legs if leg.iv), None)
    sd = spot * vol * math.sqrt(years) if vol and years else 0.0
    strikes = sorted({leg.entry if leg.right == FUTURE else leg.strike for leg in legs})
    reach = max(3 * sd, 0.03 * spot, 1.3 * max(abs(k - spot) for k in strikes))
    lo, hi = max(spot - reach, 0.0), spot + reach
    grid = {lo + (hi - lo) * i / (CURVE_POINTS - 1) for i in range(CURVE_POINTS)} | set(strikes) | {spot}
    curve = tuple(
        CurvePoint(s, pos.pnl(s, close), pos.pnl(s, when)) for s in sorted(grid) if s > 0)

    # Extremes sit at strikes or at the ends of the price range. Follow the price beyond
    # the plotted range only where P&L keeps moving with it: a hedged spread is flat out
    # there, and its only change would be exit tax on absurd prices.
    call_slope = sum(leg.sign * leg.shares for leg in legs if leg.right != "PE")  # above every strike
    put_slope = sum((1 if leg.right == "PE" else -1) * leg.sign * leg.shares for leg in legs if leg.right != "CE")  # below
    path = [(p.underlying, p.at_expiry) for p in curve]
    # A calendar is not flat there yet: the later option still has time value just outside the plotted range, and in a
    # deep fall a later PE is worth less than the near one. So look on to where the later option has none left, and to zero.
    calendar, rights = len({leg.expiry for leg in legs}) > 1, {leg.right for leg in legs}
    if calendar:
        far = 4 * spot * (vol or 0.0) * math.sqrt(max(pos.years0.values()))
        beyond = [lo + (spot - far - lo) * i / 8 for i in range(1, 9)] if spot - far < lo else []
        beyond += [hi + (spot + far - hi) * i / 8 for i in range(1, 9)] if spot + far > hi else []
        path = sorted(path + [(s, pos.pnl(s, close)) for s in beyond if s > 0.01])
    if put_slope or calendar:
        path.insert(0, (0.01, pos.pnl(0.01, close)))
    if call_slope or (calendar and rights == {"PE"}):
        path.append((hi * 4, pos.pnl(hi * 4, close)))
    max_profit = None if call_slope > 0 else max(v for _, v in path)
    max_loss = None if call_slope < 0 else min(v for _, v in path)

    breakevens = _crossings(path, lambda s: pos.pnl(s, close))

    prob = None
    if vol and years > 0:
        fwd = spot * math.exp(pos.carry[horizon] * years)
        edges = [0.0, *breakevens, math.inf]
        prob = 0.0
        for a, b in zip(edges, edges[1:]):
            left, right = (a if a > lo else min(lo, b)), (b if b < hi else max(hi, a))
            if pos.pnl(max(0.5 * (left + right), 0.01), close) > 0:
                prob += prob_above(a, fwd, years, vol) - (prob_above(b, fwd, years, vol) if b < math.inf else 0.0)

    totals = [0.0] * 4
    for leg in legs:
        fwd_leg, t = pos.forward(leg, spot, now)
        if leg.right == FUTURE:
            totals[0] += leg.sign * leg.shares * fwd_leg / spot
            continue
        g = greeks(leg.right, fwd_leg, leg.strike, t, leg.iv or 0.0, rate)
        for i, v in enumerate((g.delta, g.gamma, g.theta, g.vega)):
            totals[i] += leg.sign * leg.shares * v

    marks = [pos.mark(leg, spot, now) for leg in legs]
    return PayoffResult(
        curve=curve, grid=_grid(pos, sd, close), horizon=horizon,
        net_premium=sum(leg.sign * leg.entry * leg.shares for leg in legs if leg.right != FUTURE),
        entry_charges=pos.entry_charges, exit_charges=pos.exit_charges(marks, now.date()),
        max_profit=max_profit, max_loss=max_loss, breakevens=breakevens, prob_profit=prob,
        delta=totals[0], gamma=totals[1], theta=totals[2], vega=totals[3],
        warnings=tuple(_warnings(legs, max_loss, is_stock)),
        sd=sd, when=when, target=target, target_pnl=pos.pnl(target, when), target_expiry_pnl=pos.pnl(target, close),
        legs=tuple(pos.value(leg, target, when, max(datetime.combine(leg.expiry, MARKET_CLOSE, IST), when)) for leg in legs),
        table=tuple(CurvePoint(s, pos.pnl(s, close), pos.pnl(s, when)) for s in _around(target, interval)) if interval else (),
        target_breakevens=_crossings([(p.underlying, p.scenario) for p in curve], lambda s: pos.pnl(s, when)),
        target_forwards=tuple((e, pos.forward(next(leg for leg in legs if leg.expiry == e), target, when)[0]) for e in sorted(pos.years0)),
    )


def _warnings(legs: list[Leg], max_loss: float | None, is_stock: bool) -> list[str]:
    out, futures = [], any(leg.right == FUTURE for leg in legs)
    if max_loss is None:
        out.append(f"Loss is unlimited if the price rises: more CE{' or futures' if futures else ''} are sold than bought.")
    if futures:
        out.append("Futures need margin, and daily losses are paid in cash. Check the amount in your broker's margin calculator.")
    elif any(leg.side == "SELL" for leg in legs):
        out.append("Sold options need margin. Check the amount in your broker's margin calculator.")
    if len({leg.expiry for leg in legs}) > 1:
        out.append("Legs expire on different days. Figures are for the first expiry, with later legs "
                   "valued at today's volatility.")
    if is_stock:
        out.append("Stock options settle in shares. Close in-the-money legs before expiry unless you "
                   "want to give or take delivery.")
    return out
