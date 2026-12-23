"""Small trades with a limited loss, for a view on where an index closes at expiry.

Each trade makes its most when the index closes past the named level, or between two of them. The levels and
the strike widths follow what Sensibull's Expiry Trades page showed on 23 December 2026: the strike nearest the
price and one on each side of it, one about 1% away for the boldest, and spreads about 0.5% of the price wide.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import date, timedelta

from .chain import ChainAnalysis, OptionView

RISKS = ("Defensive", "Moderate", "Aggressive", "YOLO")
WIDTH, FAR = 0.005, 0.01  # shares of the price
RANGES = (("Defensive", -2, 2), ("Moderate", -1, 1), ("Aggressive", 0, 1))  # strikes away from the nearest one
SESSIONS = 3  # trading days before the close at expiry, counting the expiry day


def trading_days(start: date, end: date, closed: Iterable[date]) -> list[date]:
    shut = set(closed)
    days = (start + timedelta(n) for n in range((end - start).days + 1))
    return [d for d in days if d.weekday() < 5 and d not in shut]


def opens(expiry: date, closed: Iterable[date]) -> date:
    """The first of the last few trading days, when Sensibull starts to offer these trades."""
    return trading_days(expiry - timedelta(21), expiry, closed)[-SESSIONS]


def _entry(v: OptionView | None, side: str) -> float | None:
    if v is None or v.price is None:
        return None
    touch = (v.quote.ask if side == "BUY" else v.quote.bid) if v.price_basis == "mid" else None
    return round(touch or v.price, 2)


def ideas(a: ChainAnalysis) -> dict[str, list[dict]]:
    """Bullish, bearish and neutral trades, most careful first. A trade without usable prices has no legs."""
    spot, rows = a.snapshot.spot, {r.strike: r for r in a.rows}
    strikes = sorted(rows)
    at = min(range(len(strikes)), key=lambda i: abs(strikes[i] - spot), default=0)
    if at < 2 or at > len(strikes) - 3:
        return {"bullish": [], "bearish": [], "neutral": []}
    step = strikes[at + 1] - strikes[at]
    width = max(1, round(spot * WIDTH / step)) * step
    near = lambda target, some: min(some, key=lambda k: abs(k - target), default=None)  # noqa: E731

    def made(risk: str, name: str, low: float | None, high: float | None, legs: list[tuple[str, str, float]]) -> dict:
        out = {"risk": risk, "name": name, "low": low, "high": high, "legs": [], "profit": None, "loss": None, "premium": None}
        priced = [(r, s, k, _entry(getattr(rows[k], "call" if r == "CE" else "put"), s) if k in rows else None) for r, s, k in legs]
        if any(p is None for *_, p in priced):
            return out
        paid = sum(p if s == "BUY" else -p for _, s, _, p in priced)
        most = width - paid if low is None or high is None else -paid
        lost = width - most
        if most <= 0 or lost <= 0:  # prices from different moments can leave no loss at all, which is not real
            return out
        view = lambda r, k: getattr(rows[k], "call" if r == "CE" else "put")  # noqa: E731
        lot = view(legs[0][0], legs[0][2]).quote.lot_size
        return {**out, "profit": most * lot, "loss": lost * lot, "premium": paid * lot,
                "legs": [{"right": r, "side": s, "strike": k, "price": p, "lot_size": lot, "iv": view(r, k).iv or a.atm_iv} for r, s, k, p in priced]}

    text: Callable[[float], str] = lambda k: f"{k:,.2f}" if k % 1 else f"{k:,.0f}"
    up, down = strikes[at - 1:at + 2], strikes[at - 1:at + 2][::-1]
    up += [k for k in [near(spot * (1 + FAR), strikes)] if k > up[-1]]
    down += [k for k in [near(spot * (1 - FAR), strikes)] if k < down[-1]]
    bullish = [made(r, f"Above {text(k)}", k, None, [("CE", "BUY", k - width), ("CE", "SELL", k)]) for r, k in zip(RISKS, up)]
    bearish = [made(r, f"Below {text(k)}", None, k, [("PE", "BUY", k + width), ("PE", "SELL", k)]) for r, k in zip(RISKS, down)]
    neutral = []
    for risk, down_by, up_by in RANGES:
        low, high = strikes[at + down_by], strikes[at + up_by]
        neutral.append(made(risk, f"Between {text(low)} and {text(high)}", low, high,
                            [("PE", "BUY", low - width), ("PE", "SELL", low), ("CE", "SELL", high), ("CE", "BUY", high + width)]))
    return {"bullish": bullish, "bearish": bearish, "neutral": neutral}
