"""Windows and thresholds for the market structure screen. The starting values follow the
method in `Important md files/market_structure_audit_and_plan.md`; none was tuned to returns.
The page can override the ones in EDITABLE (table `market_settings`)."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.infrastructure.database.models import MarketSetting

_RS, _STATE, _CONDITION = "Relative strength", "Price state", "Market condition"
# key: (default, lowest allowed, highest allowed, group, label)
EDITABLE: dict[str, tuple[float, float, float, str, str]] = {
    "rs_window": (20, 5, 100, _RS, "RS-Ratio average, bars"), "momentum_window": (10, 3, 50, _RS, "RS-Momentum average, bars"), "lagging_floor": (98, 90, 100, _RS, "Lagging under this RS-Ratio"),
    "fast_ma": (50, 10, 100, _STATE, "Fast average, days"), "slow_ma": (200, 100, 250, _STATE, "Slow average, days"), "slope_bars": (20, 5, 60, _STATE, "An average is rising over, days"),
    "range_bars": (55, 20, 252, _STATE, "Breakout level is the high of, days"), "fresh_bars": (5, 1, 20, _STATE, "A breakout stays fresh for, days"), "new_weakening_bars": (10, 3, 40, _STATE, "Newly weakening for up to, days"),
    "strong_pct": (60, 50, 90, _CONDITION, "Strong Bullish needs % of stocks above"), "bullish_pct": (50, 40, 80, _CONDITION, "Bullish needs % above the 200-day"), "weak_pct": (40, 10, 50, _CONDITION, "Weak under % of stocks above"),
    "highs_lows_bars": (10, 3, 40, _CONDITION, "New highs and lows counted over, days"),
}
MONTHLY_WINDOWS = (10, 5)       # three years is only 37 months: a 20-month average would leave a few readings
PIVOTS = {"pivot_left": 5, "pivot_right": 5, "min_prominence_atr": 1.0}     # swing points on an index
MIN_BARS = 300                  # an index newer than this is left out until it has a real history
BENCHMARKS = ("Nifty 50", "Nifty 500")
PERIODS = {"1M": 21, "3M": 63, "6M": 126, "12M": 252}


def load(db: Session) -> dict[str, float]:
    saved = {r.key: float(r.value) for r in db.query(MarketSetting).filter(MarketSetting.key.in_(EDITABLE))}
    return {**{k: float(v[0]) for k, v in EDITABLE.items()}, **saved}


def check(current: dict[str, float], changes: dict[str, float]) -> None:
    for key, value in changes.items():
        if key not in EDITABLE:
            raise ValueError(f"Unknown setting {key}")
        low, high = EDITABLE[key][1:3]
        if not low <= float(value) <= high:
            raise ValueError(f"{EDITABLE[key][4]} must be between {low:g} and {high:g}")
    merged = {**current, **changes}
    if merged["fast_ma"] >= merged["slow_ma"]:
        raise ValueError("The fast average must be shorter than the slow one")
    if not merged["weak_pct"] < merged["bullish_pct"] <= merged["strong_pct"]:
        raise ValueError("Breadth thresholds must rise: Weak, then Bullish, then Strong Bullish")


def save(db: Session, changes: dict[str, float]) -> dict[str, float]:
    check(load(db), changes)
    now = datetime.now(timezone.utc)
    for key, value in changes.items():
        if float(value) == EDITABLE[key][0]:
            db.query(MarketSetting).filter(MarketSetting.key == key).delete()
            continue
        stmt = insert(MarketSetting).values(key=key, value=value, updated_at=now)
        db.execute(stmt.on_conflict_do_update(index_elements=["key"], set_={"value": value, "updated_at": now}))
    db.commit()
    return load(db)
