"""Where price stands against the running wave's zone, from the last completed candle (the live price is shown apart).

  FORMING      the wave is under way, its zone still more than 2 ATR and 3 % away
  APPROACHING  within 2 ATR or 3 % of the zone's near edge, moving towards it
  TESTING      the last completed candle's range overlaps the zone
  NEAR_PROJECTION  the same for a wave still developing (W3, W5, C), whose zone is where that wave could end
  PAST_ZONE    the close is beyond the zone's far edge (the count still holds until its invalidation level)
  TURNING      the running leg's extreme was made in or near the zone and the close has come back at least 1 ATR
"Completed" is never a status here: it needs the reversal to be confirmed as a swing, and then the count itself moves
on (W2 → W3 with `completed_in_zone`). "Invalidated" comes from the stored history in the scan (E2).
"""
from __future__ import annotations

from app.technical.elliott import settings as S
from app.technical.elliott.fib import tolerance


def status(zone: dict, leg: int, extreme: float, high: float, low: float, close: float, atr: float,
           projection: bool = False) -> dict:
    """`leg`: direction of the running leg; `extreme`: its extreme so far; high/low/close: the last completed candle;
    `projection`: the zone is a developing wave's projection, so testing it reads "near projection" (user, 11 Dec 2026)."""
    if not zone or atr <= 0:
        return {"state": "FORMING", "zone_pct": None, "zone_atr": None}
    lo, hi = zone["low"], zone["high"]
    near = lo if leg > 0 else hi
    far = hi if leg > 0 else lo
    dist = leg * (near - close)                 # > 0: the zone is still ahead
    tol = tolerance(close, atr)
    in_or_near = lo - tol <= extreme <= hi + tol
    if in_or_near and leg * (extreme - close) >= S.TURN_ATR * atr and not lo <= close <= hi:
        state = "TURNING"
    elif high >= lo and low <= hi:
        state = "TESTING"
    elif dist > 0:
        state = "APPROACHING" if dist <= S.APPROACH_ATR * atr or dist / close * 100 <= S.APPROACH_PCT else "FORMING"
    else:
        state = "PAST_ZONE" if leg * (close - far) > 0 else "TESTING"
    if state == "TESTING" and projection:
        state = "NEAR_PROJECTION"
    return {"state": state, "zone_pct": round(dist / close * 100, 2), "zone_atr": round(dist / atr, 2)}


def to_invalidation(inv: dict, close: float, atr: float) -> dict:
    """Room left before the count fails, in % of price and in ATR (negative: already beyond it)."""
    sign = 1 if inv["side"] == "below" else -1
    room = sign * (close - inv["price"])
    return {"inval_pct": round(room / close * 100, 2), "inval_atr": round(room / atr, 2) if atr > 0 else None}
