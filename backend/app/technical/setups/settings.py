"""Every number the setups use, in one place.

Sources:
  REF   the user's saved reference pages (Mindful Finance, "Qullamaggie breakout", 24 Dec 2026)
  FW    financialwisdomtv.com, "Qullamaggie breakout setup: case study" (read 24 Dec 2026). It reports Qullamaggie's
        rules second-hand; its results come from the year's 100 best stocks, so they are not used here.
  MREF  the user's saved reference pages (Mindful Finance, "Minervini VCP", 24 Dec 2026)
  ART   finermarketpoints.com, "What is a VCP pattern" (read 24 Dec 2026). Its success rates are not used here.
  TV    tradingview.com, "Minervini VCP Pattern - Indian Context" by kingshukghosh71 (read 24 Dec 2026): its trend rules
  USER  chosen by the user on 24 and 25 Dec 2026. 25 Dec: "take each and every stock into consideration", so no method leaves
        a stock out for its daily range, traded value or price; those limits are 0 and can be raised on the page
  HOUSE ours, where the sources give no number. Set by what the words mean, never fitted to forward returns.
"""
from __future__ import annotations

from dataclasses import dataclass, fields, replace
from typing import ClassVar


BOUNDS: dict[str, tuple[float, float]] = {
    "min_adr_pct": (0, 15), "min_value_cr": (0, 500), "min_move_pct": (10, 200), "move_sessions": (21, 126),
    "min_base": (3, 20), "short_base": (3, 20), "max_base": (15, 90), "min_held": (0, 0.9), "tight_ratio": (0.3, 1.5), "dry_ratio": (0.3, 1.5),
    "min_signs": (0, 3), "near_pct": (0.5, 15), "extended_pct": (1, 20), "breakout_days": (1, 10), "volume_ratio": (1, 5),
    "max_risk_adr": (0.5, 5),
}

MINERVINI_BOUNDS: dict[str, tuple[float, float]] = {
    "min_value_cr": (0, 500), "min_price": (0, 5000), "min_rs": (1, 99), "below_high_pct": (5, 60), "above_low_pct": (0, 200), "min_move_pct": (10, 200),
    "move_sessions": (21, 252), "min_base": (10, 60), "max_base": (30, 130), "dip_ranges": (0.5, 3), "min_dip_pct": (1, 10), "min_recovery": (0, 1), "min_dips": (1, 6),
    "max_first_pct": (10, 60), "max_last_pct": (3, 30), "dry_ratio": (0.3, 1.5), "near_pct": (0.5, 15), "extended_pct": (1, 20), "breakout_days": (1, 10), "volume_ratio": (1, 5),
    "max_risk_pct": (3, 20),
}


class Limits:
    """What the settings of every method share."""
    bounds: ClassVar[dict[str, tuple[float, float]]]

    def with_(self, **changes) -> "Limits":
        """A copy with some values changed; None is ignored. Raises ValueError for an unknown name or a value out of range."""
        names = {f.name: type(getattr(self, f.name)) for f in fields(self)}
        out = {}
        for k, v in changes.items():
            if v is None:
                continue
            if k not in names:
                raise ValueError(f"unknown setting {k}")
            lo, hi = self.bounds[k]
            if not lo <= v <= hi:
                raise ValueError(f"{k} must be between {lo:g} and {hi:g}")
            out[k] = names[k](v)
        return replace(self, **out)


@dataclass(frozen=True)
class Qullamaggie(Limits):
    bounds: ClassVar = BOUNDS
    # who is looked at
    min_adr_pct: float = 0.0            # USER   average daily range over 20 sessions (FW: above 5)
    min_value_cr: float = 0.0           # USER   median traded value a day over 20 sessions, Rs crore (FW: $10 million)
    # the rise before the rest
    min_move_pct: float = 30.0          # FW, USER   (REF: 25)
    move_sessions: int = 63             # REF    the rise is looked for in the three months before the rest
    # the rest
    min_base: int = 10                  # FW, USER  two weeks (24 Dec 2026: "2 weeks to 2 months, shorter if very tight")
    short_base: int = 5                 # HOUSE  the shorter rest allowed when very tight: all three tightness signs
    max_base: int = 45                  # FW, USER  two months
    min_held: float = 0.5               # HOUSE  "holds most of the prior gain"
    tight_ratio: float = 0.85           # REF    later daily ranges at or under 85% of the earlier ones
    dry_ratio: float = 0.8              # HOUSE  later volume under 80% of the 50-day average when the rest began
    min_signs: int = 2                  # REF    two of: higher lows, narrower range, quieter volume
    # the breakout level
    near_pct: float = 4.0               # REF    this close under the level is "ready"
    extended_pct: float = 5.0           # REF    further than this above the level is "well past"
    breakout_days: int = 5              # HOUSE  a breakout stays listed this many sessions
    volume_ratio: float = 1.5           # HOUSE  "increased volume": against the 50-day average
    max_risk_adr: float = 1.5           # HOUSE  the reference stop, in average daily ranges


@dataclass(frozen=True)
class Minervini(Limits):
    bounds: ClassVar = MINERVINI_BOUNDS
    # who is looked at
    min_value_cr: float = 0.0           # USER   (TV: 100,000 shares)
    min_price: float = 0.0              # USER   Rs (TV: 50, to leave out penny stocks)
    # the uptrend: price > 50-day > 150-day > 200-day average, all three rising (common.py, stage_two)
    min_rs: int = 70                    # MREF, ART  the app's RS Rating; both call 90 and over better
    below_high_pct: float = 25.0        # TV     within this of the highest high of a year
    above_low_pct: float = 30.0         # TV     at least this above the lowest low of a year
    # the rise before the rest
    min_move_pct: float = 30.0          # ART
    move_sessions: int = 126            # HOUSE  the rise is looked for in the six months before the rest
    # the rest and its pullbacks
    min_base: int = 10                  # USER   two weeks, as in the first method (ART: four)
    max_base: int = 65                  # ART    twelve weeks, "occasionally longer": thirteen
    dip_ranges: float = 1.25            # HOUSE  a pullback is a fall of at least this many average daily ranges
    min_dip_pct: float = 3.0            # ART    and at least this: its smallest last pullback
    min_recovery: float = 0.5           # HOUSE  a pullback is over once this share of the fall is won back
    min_dips: int = 2                   # MREF, ART  each smaller than the one before, and each low higher than the last
    max_first_pct: float = 35.0         # HOUSE  ART gives 10 to 25% as typical; past this the rise is broken, not resting
    max_last_pct: float = 10.0          # MREF   (ART: 3 to 8%)
    dry_ratio: float = 0.8              # HOUSE  volume since the last pullback began, against the 50-day average when the rest began
    # the breakout level
    near_pct: float = 5.0               # MREF
    extended_pct: float = 5.0           # MREF
    breakout_days: int = 5              # HOUSE  as for the first method
    volume_ratio: float = 1.4           # ART    "40 to 50% above average"
    max_risk_pct: float = 8.0           # ART, TV  the reference stop is never further away than this


# ── the score that orders the list ───────────────────────────────────────────────────────────────────────────────────
CHECK_POINTS = 70.0        # HOUSE for the share of checks passed
LENGTH_POINTS = 30.0       # USER  "the lengthier the wait, the more score" (24 Dec 2026, both methods 25 Dec); the 70 to 30 split is HOUSE

# ── how past breakouts are judged (history.py) ───────────────────────────────────────────────────────────────────────
FAST_ADR_PCT = 10.0        # FW    above this range the exit is the 10-day average, otherwise the 20-day
COST_PCT = 0.5             # HOUSE taxes, charges and slippage for one buy and one sell
FORWARD = (20, 60)         # HOUSE sessions after the breakout, compared with every other stock over the same days
