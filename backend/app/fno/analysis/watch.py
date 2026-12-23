"""Prices for a watchlist: names, single contracts, and sets of contracts followed as one price."""
from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from .drafts import Prices
from .signals import Dated

Contract = tuple[str, date, str, float]  # symbol, expiry, CE | PE | FUT, strike


def name(bars: Sequence[Dated], live: dict | None) -> dict:
    """Price, day's candle and close before of an index or share. `live` is Kite's day, otherwise the last stored candle counts."""
    if live:
        (o, h, l, c), before, day = live["bar"], live["before"], live["day"]
    elif bars:
        (day, (o, h, l, c)), before = bars[-1], bars[-2][1][3] if len(bars) > 1 else None
    else:
        return {"price": None, "before": None, "note": "No prices are stored for this name."}
    return {"price": c, "before": before, "open": o, "high": h, "low": l, "day": day, "note": None}


def combined(legs: Sequence[tuple[Contract, int, int]], prices: Prices) -> dict:
    """(contract, lots, lot size) followed together; sold ones have minus lots and take away from the price.

    Contracts of one lot size are priced per share, as options are quoted. Otherwise the figure is in rupees."""
    each = len({size for _, _, size in legs}) == 1
    weigh = [(n if each else n * size) for _, n, size in legs]
    quotes = [prices.quote(c) for c, _, _ in legs]
    total = lambda key: None if any(q[key] is None for q in quotes) else sum(w * q[key] for w, q in zip(weigh, quotes))  # noqa: E731
    return {"price": total("price"), "before": total("before"), "per_share": each, "note": next((q["note"] for q in quotes if q["note"]), None),
            "legs": [{k: q[k] for k in ("price", "before", "iv", "delta", "oi")} for q in quotes]}
