"""The scanner's thresholds. Weekly and daily differ only where a bar means a different time.
The page can override the ones in EDITABLE (table `trendline_settings`)."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.infrastructure.database.models import TrendlineSetting

COMMON = {
    "pivot_left": 3, "pivot_right": 3, "min_prominence_atr": 1.0, "touch_tolerance_atr": 0.15, "major_rise_atr": 12.0, "max_secondary": 3,
    "rejection_atr": 2.0, "redraw_atr": 2.0, "retire_distance_pct": 40.0, "supersede_margin": 10.0, "break_atr": 0.0, "confirm_closes": 1, "require_volume": 0,
    "max_slope_pct": 1.2, "min_drop_pct": 3.0, "min_advance_pct": 20.0, "very_close_pct": 2.0, "near_pct": 5.0, "developing_pct": 8.0, "min_quality": 40.0,
    "breakout_volume": 1.5, "extended_pct": 8.0, "floor_margin_atr": 0.5, "vcp_contractions": 3, "vcp_shrink": 0.9, "vcp_last_depth": 15.0,
}
TIMEFRAMES = {
    "1W": {**COMMON, "lookback": 130, "min_separation": 2, "min_span": 4, "full_span": 40, "max_stale": 52, "min_life": 8, "fresh_break": 4, "failed_window": 4, "advance_window": 40, "rejection_bars": 3, "min_bars": 60, "replay_step": 2},
    "1D": {**COMMON, "lookback": 300, "min_separation": 5, "min_span": 8, "full_span": 150, "max_stale": 180, "min_life": 40, "fresh_break": 10, "failed_window": 10, "advance_window": 120, "rejection_bars": 5, "min_bars": 120, "replay_step": 8},
}
WEIGHTS = {"quality": 25, "proximity": 20, "dry_up": 15, "accumulation": 15, "contraction": 15, "relative_strength": 10}

_PARTS = "Pressure Score weights (must add up to 100)"
# key: (default, lowest allowed, highest allowed, group, label)
EDITABLE: dict[str, tuple[float, float, float, str, str]] = {
    "weight_quality": (25, 0, 100, _PARTS, "Trendline quality"), "weight_proximity": (20, 0, 100, _PARTS, "Closeness to the line"), "weight_dry_up": (15, 0, 100, _PARTS, "Volume dry-up"),
    "weight_accumulation": (15, 0, 100, _PARTS, "Accumulation"), "weight_contraction": (15, 0, 100, _PARTS, "Tightening"), "weight_relative_strength": (10, 0, 100, _PARTS, "Relative strength"),
    "very_close_pct": (2, 0.5, 5, "Distance to the line", "Very close, within %"), "near_pct": (5, 2, 10, "Distance to the line", "Near, within %"), "developing_pct": (8, 4, 20, "Distance to the line", "Developing, within %"),
    "pivot_left": (3, 2, 6, "Finding a line", "Candles before a swing high"), "pivot_right": (3, 2, 6, "Finding a line", "Candles after a swing high"), "min_prominence_atr": (1, 0.5, 3, "Finding a line", "A swing high stands out by, in ATRs"),
    "touch_tolerance_atr": (0.15, 0.02, 0.5, "Finding a line", "A third touch sits under the line by at most, in ATRs"), "min_quality": (40, 0, 90, "Status rules", "Developing needs quality of"), "min_advance_pct": (20, 0, 100, "Status rules", "Rise before the first high, %"),
    "breakout_volume": (1.5, 1, 4, "Status rules", "A breakout needs volume of, times the 20-bar average"),
    "break_atr": (0, 0, 2, "Breakout confirmation", "A close must clear the line by, in ATRs"), "confirm_closes": (1, 1, 3, "Breakout confirmation", "Closes above in a row needed"),
    "require_volume": (0, 0, 1, "Breakout confirmation", "Must break on volume (1 = yes, 0 = no)"), "rejection_atr": (2, 0.5, 5, "Line lifecycle", "Price must fall from a lower high by, in ATRs, to confirm a line"),
    "redraw_atr": (2, 0, 5, "Line lifecycle", "A new high within this many ATRs of a broken line re-draws it"), "retire_distance_pct": (40, 15, 70, "Line lifecycle", "Retire a line when price is this % below it"),
}
_WEIGHT_KEYS = [k for k in EDITABLE if k.startswith("weight_")]


def load(db: Session) -> dict[str, float]:
    saved = {r.key: float(r.value) for r in db.query(TrendlineSetting).filter(TrendlineSetting.key.in_(EDITABLE))}
    return {**{k: float(v[0]) for k, v in EDITABLE.items()}, **saved}


def configs(values: dict[str, float]) -> tuple[dict[str, dict], dict[str, float]]:
    """(settings per timeframe, Pressure Score weights) with the page's overrides applied."""
    scan = {k: (int(v) if k.startswith("pivot_") or k == "confirm_closes" else v) for k, v in values.items() if not k.startswith("weight_")}
    return {tf: {**cfg, **scan} for tf, cfg in TIMEFRAMES.items()}, {k.removeprefix("weight_"): values[k] for k in _WEIGHT_KEYS}


def check(current: dict[str, float], changes: dict[str, float]) -> None:
    for key, value in changes.items():
        if key not in EDITABLE:
            raise ValueError(f"Unknown setting {key}")
        low, high = EDITABLE[key][1:3]
        if not low <= float(value) <= high:
            raise ValueError(f"{EDITABLE[key][4]} must be between {low:g} and {high:g}")
    merged = {**current, **changes}
    if abs(sum(merged[k] for k in _WEIGHT_KEYS) - 100) > 0.01:
        raise ValueError(f"The six weights must add up to 100, not {sum(merged[k] for k in _WEIGHT_KEYS):g}")
    if not merged["very_close_pct"] < merged["near_pct"] < merged["developing_pct"]:
        raise ValueError("Distances must rise: Very close, then Near, then Developing")


def save(db: Session, changes: dict[str, float]) -> dict[str, float]:
    check(load(db), changes)
    now = datetime.now(timezone.utc)
    for key, value in changes.items():
        if float(value) == EDITABLE[key][0]:
            db.query(TrendlineSetting).filter(TrendlineSetting.key == key).delete()
            continue
        stmt = insert(TrendlineSetting).values(key=key, value=value, updated_at=now)
        db.execute(stmt.on_conflict_do_update(index_elements=["key"], set_={"value": value, "updated_at": now}))
    db.commit()
    return load(db)
