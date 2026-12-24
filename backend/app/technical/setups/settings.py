"""Every number the setups use, in one place.

Sources:
  REF   the user's saved reference pages (Mindful Finance, "Qullamaggie breakout", 24 Dec 2026)
  FW    financialwisdomtv.com, "Qullamaggie breakout setup: case study" (read 24 Dec 2026). It reports Qullamaggie's
        rules second-hand; its results come from the year's 100 best stocks, so they are not used here.
  USER  chosen by the user on 24 Dec 2026, because FW's limits (range above 5%, $10 million a day) leave NSE empty
  HOUSE ours, where the sources give no number. Set by what the words mean, never fitted to forward returns.
"""
from __future__ import annotations

from dataclasses import dataclass, fields, replace


@dataclass(frozen=True)
class Qullamaggie:
    # who is looked at
    min_adr_pct: float = 3.0            # USER   average daily range over 20 sessions (FW: above 5)
    min_value_cr: float = 5.0           # USER   median traded value a day over 20 sessions, Rs crore (FW: $10 million)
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

    def with_(self, **changes) -> "Qullamaggie":
        """A copy with some values changed; None is ignored. Raises ValueError for an unknown name or a value out of range."""
        names = {f.name: type(getattr(self, f.name)) for f in fields(self)}
        out = {}
        for k, v in changes.items():
            if v is None:
                continue
            if k not in names:
                raise ValueError(f"unknown setting {k}")
            lo, hi = BOUNDS[k]
            if not lo <= v <= hi:
                raise ValueError(f"{k} must be between {lo:g} and {hi:g}")
            out[k] = names[k](v)
        return replace(self, **out)


BOUNDS: dict[str, tuple[float, float]] = {
    "min_adr_pct": (0, 15), "min_value_cr": (0, 500), "min_move_pct": (10, 200), "move_sessions": (21, 126),
    "min_base": (3, 20), "short_base": (3, 20), "max_base": (15, 90), "min_held": (0, 0.9), "tight_ratio": (0.3, 1.5), "dry_ratio": (0.3, 1.5),
    "min_signs": (0, 3), "near_pct": (0.5, 15), "extended_pct": (1, 20), "breakout_days": (1, 10), "volume_ratio": (1, 5),
    "max_risk_adr": (0.5, 5),
}

# ── the score that orders the list ───────────────────────────────────────────────────────────────────────────────────
CHECK_POINTS = 70.0        # HOUSE for the share of checks passed
LENGTH_POINTS = 30.0       # USER  "the lengthier the wait, the more score" (24 Dec 2026); the 70 to 30 split is HOUSE

# ── how past breakouts are judged (history.py) ───────────────────────────────────────────────────────────────────────
FAST_ADR_PCT = 10.0        # FW    above this range the exit is the 10-day average, otherwise the 20-day
COST_PCT = 0.5             # HOUSE taxes, charges and slippage for one buy and one sell
FORWARD = (20, 60)         # HOUSE sessions after the breakout, compared with every other liquid stock over the same days
