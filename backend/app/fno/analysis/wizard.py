"""Trades that make money if a price prediction comes true on a chosen day. No I/O.

The rules are worked out from 50 of the 249 trades Sensibull's Strategy Wizard listed for "NIFTY above 25600 on 5 Jan"
on 23 December 2026:
- Two expiries are searched: the first on or after the target day, and the last of that month.
- Strikes run from ten below to ten above the one at or just under the price, and spreads are 4 to 10 strikes wide.
- A spread that is paid for starts at or out of the money. The others gain the same as a credit spread already listed,
  through options that trade less, and none is among the 50 though their profit would have put them there.
- Profit is before charges, at the target price on the target day with volatility unchanged. Break-even is at expiry.
- Where the expiry is the target day, a sold option must not end in the money at the target.
- Capital is an estimate that comes within 1% of every trade listed. The broker's own figure can differ, for shares most of all.
"""
from __future__ import annotations

import math
from bisect import bisect_right
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime

from .chain import ChainAnalysis, OptionView
from .pricing import IST, MARKET_CLOSE, intrinsic, price, prob_above, years_to_expiry

VIEWS = ("above", "below", "between")
AROUND, WIDTHS = 10, range(4, 11)  # in strikes
# Shares of the contract's value blocked for a sold option by itself, and beside a spread's own worst loss.
SOLD, HEDGED = {"index": 0.0998, "stock": 0.177}, {"index": 0.0185, "stock": 0.035}


def expiries(listed: Iterable[date], target: date) -> list[date]:
    """The first expiry on or after the day and the last of that month, or the first two when those are the same."""
    ahead = sorted(e for e in listed if e >= target)
    if not ahead:
        return []
    month = [e for e in ahead if (e.year, e.month) == (ahead[0].year, ahead[0].month)][-1]
    return [ahead[0], month] if month != ahead[0] else ahead[:2] if len(ahead) > 1 and (ahead[1].year, ahead[1].month) != (month.year, month.month) else ahead[:1]


@dataclass(frozen=True)
class Option:
    right: str
    strike: float
    entry: float
    iv: float | None
    lot: int


class Board:
    """The options of one expiry that have a price, and what they are worth when the target is reached."""

    def __init__(self, a: ChainAnalysis, when: datetime) -> None:
        c = a.snapshot
        self.expiry, self.spot, self.atm_iv, self.years, self.forward = c.expiry, c.spot, a.atm_iv, a.years, a.forward
        self.left = years_to_expiry(when, c.expiry)
        self.carry = math.log(a.forward / c.spot) / a.years if a.years > 0 else 0.0
        strikes = [r.strike for r in a.rows]
        at = max(bisect_right(strikes, c.spot) - 1, 0)
        self.middle = strikes[at] if strikes else 0.0
        self.rows = a.rows[max(0, at - AROUND):at + AROUND + 1]
        self.options = {(r, row.strike): Option(r, row.strike, v.price, v.iv or row.iv or a.atm_iv, v.quote.lot_size)
                        for row in self.rows for r, v in (("CE", row.call), ("PE", row.put)) if usable(v)}

    def worth(self, o: Option, level: float) -> float:
        if self.left <= 0 or not o.iv:
            return intrinsic(o.right, level, o.strike)
        return price(o.right, level * math.exp(self.carry * self.left), o.strike, self.left, o.iv)

    def chance(self, evens: list[float], inside: bool) -> float | None:
        """That the price ends between two break-evens, or beyond one, on the day of expiry."""
        if not self.atm_iv or self.years <= 0:
            return None
        over = [prob_above(b, self.forward, self.years, self.atm_iv) for b in evens]
        return over[0] - over[1] if inside else over[0]


def usable(v: OptionView | None) -> bool:
    return v is not None and v.price is not None and v.price > 0 and v.quote.oi > 0


def capital(kind: str, spot: float, legs: list[tuple[str, Option]]) -> float:
    """About what a broker blocks for one lot: `legs` are (BUY | SELL, option) of one expiry."""
    sold, bought = [o for s, o in legs if s == "SELL"], [o for s, o in legs if s == "BUY"]
    lot, paid = legs[0][1].lot, sum(o.entry for o in bought)
    if not sold:
        return paid * lot
    if not bought:  # only one side of a pair can go wrong, but every premium counts
        return SOLD[kind] * spot * lot + sum(o.entry for o in sold) * lot
    risk = max((max((s.strike - b.strike if s.right == "PE" else b.strike - s.strike), 0) for s in sold for b in bought if s.right == b.right), default=0)
    return HEDGED[kind] * spot * lot * len(sold) + (risk + paid) * lot


def search(chains: list[ChainAnalysis], view: str, low: float, high: float | None, day: date, kind: str) -> list[dict]:
    """Trades that profit from the price being above or below `low`, or anywhere from `low` to `high`, best first."""
    if view not in VIEWS or (view == "between") != (high is not None) or (high is not None and high <= low):
        raise ValueError("that is not a prediction")
    out = []
    for a in chains:
        when = datetime.combine(day, MARKET_CLOSE, IST)
        b = Board(a, when)
        o, strikes = b.options, [r.strike for r in b.rows]
        levels = [low] if high is None else [low, high]

        def add(name: str, tag: str, legs: list[tuple[str, Option]], evens: list[float], most: float | None, lost: float | None) -> None:
            lot = legs[0][1].lot
            sign = [1 if s == "BUY" else -1 for s, _ in legs]
            tested = [*levels, *(x.strike for _, x in legs if high is not None and low < x.strike < high)]
            profit = min(sum(n * (b.worth(x, level) - x.entry) for n, (_, x) in zip(sign, legs)) for level in tested) * lot  # noqa: B023
            held = capital(kind, b.spot, legs)  # noqa: B023
            if profit <= 0 or held <= 0 or (lost is not None and lost <= 0) or (most is not None and most <= 0):
                return  # prices from different moments can leave no loss at all, which is not real
            chance = b.chance(evens, len(evens) > 1)  # noqa: B023
            if chance is not None and view == "below":
                chance = 1 - chance
            out.append({"name": name, "tag": tag, "expiry": b.expiry, "profit": profit, "breakevens": evens, "capital": held, "share": profit / held,  # noqa: B023
                        "most": None if most is None else most * lot, "loss": None if lost is None else lost * lot, "chance": chance,
                        "legs": [{"right": x.right, "side": s, "strike": x.strike, "price": x.entry, "iv": x.iv, "lot_size": x.lot} for s, x in legs]})

        ends = b.left <= 0
        if view != "between":
            up = view == "above"
            long, short, way = ("CE", "PE", 1) if up else ("PE", "CE", -1)
            tag, limit = ("BULL" if up else "BEAR"), lambda k: not ends or (k - low) * way <= 0  # noqa: B023, E731
            for k in strikes:
                if (x := o.get((short, k))) and limit(k):
                    add(short, "SELL", [("SELL", x)], [k - way * x.entry], x.entry, k - x.entry if up else None)
                if x := o.get((long, k)):
                    add(long, "BUY", [("BUY", x)], [k + way * x.entry], None if up else k - x.entry, x.entry)
            for i, k in enumerate(strikes):
                for w in WIDTHS:
                    j = i - way * w
                    if not 0 <= j < len(strikes):
                        continue
                    far, width = strikes[j], abs(k - strikes[j])
                    # The nearer strike to the target is sold: as a credit in the short right, as a debit in the long one.
                    if (s := o.get((short, k))) and (h := o.get((short, far))) and limit(k):
                        got = s.entry - h.entry
                        add(f"{short} spread", tag, [("SELL", s), ("BUY", h)], [k - way * got], got, width - got)
                    if (far - b.middle) * way >= 0 and (s := o.get((long, k))) and (h := o.get((long, far))):
                        paid = h.entry - s.entry
                        add(f"{long} spread", tag, [("BUY", h), ("SELL", s)], [far + way * paid], width - paid, paid)
            continue
        for i, p in enumerate(strikes):
            for j in range(i, len(strikes)):
                k = strikes[j]
                pe, ce = o.get(("PE", p)), o.get(("CE", k))
                if not pe or not ce or p > (low + high) / 2 or k < (low + high) / 2:
                    continue
                got = pe.entry + ce.entry
                add("Straddle" if p == k else "Strangle", "SELL", [("SELL", pe), ("SELL", ce)], [p - got, k + got], got, None)
                for w in WIDTHS:
                    if i - w < 0 or j + w >= len(strikes) or not (lo := o.get(("PE", strikes[i - w]))) or not (hi := o.get(("CE", strikes[j + w]))):
                        continue
                    net, wide = got - lo.entry - hi.entry, max(p - strikes[i - w], strikes[j + w] - k)
                    add("Iron butterfly" if p == k else "Iron condor", "NEUTRAL", [("BUY", lo), ("SELL", pe), ("SELL", ce), ("BUY", hi)], [p - net, k + net], net, wide - net)
    return sorted(out, key=lambda t: -t["profit"])
