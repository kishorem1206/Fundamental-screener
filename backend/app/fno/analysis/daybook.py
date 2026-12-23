"""What the day's option and futures orders cost, order by order. No I/O."""
from __future__ import annotations

from dataclasses import fields
from datetime import date

from ..config import CostConfig
from ..costs import CostBreakdown
from ..instruments import Side
from .payoff import order_costs


def priced(rows: list[dict], day: date, cfg: CostConfig) -> list[dict]:
    """`rows` as `KiteData.day_orders` gives them, with the six charges of what was filled. None where the app does not know the rates."""
    out = []
    for r in rows:
        costs = None
        if r["right"] and r["filled"] and r["average"]:
            charged_as = "SENSEX" if r["exchange"] == "BFO" else "NIFTY"  # only tells which exchange's rates apply
            costs = order_costs(charged_as, r["right"], day, Side(r["side"]), r["average"], r["filled"], cfg)
        out.append({**r, "parts": costs and {f.name: getattr(costs, f.name) for f in fields(CostBreakdown)}})
    return out
