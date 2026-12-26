"""Across timeframes, and the ranking parts. Pure: readings in, numbers out.

Agreement (the higher timeframe gives the direction, EWF-M). Each count has an implication (the next expected move)
and each timeframe's primary a context (its larger trend). A timeframe's agreement is the weighted share of the
timeframes above it whose context matches its implication: 0.5 for the next one up, 0.3 for the one after, 0.2 for the
third. Timeframes with no count drop out of the weights. Those that point the other way are named.

Lower-timeframe turn: the next lower timeframe's running leg already moves the implied way.

Ranking, shown as separate parts with the total labelled "sum of parts" (it ranks, it decides nothing):
  structure     30   the count's guideline fit; −5 when a close alternate points the other way
  confluence    25   independent bases in the zone: 1 → 6, 2 → 14, 3 → 20, 4+ → 25; +3 with a higher-timeframe level;
                     up to −8 for a zone wider than 2 ATR
  confirmation  20   EWO, RSI and MACD each moving the implied way (10 together), the count's volume fit (5), the lower
                     timeframe's turn (5)
  agreement     15   the agreement share above
  room          10   distance to the invalidation: full from 0.5 to 3 ATR, less when tighter or wider, 0 once beyond
A part with no evidence (no higher or lower timeframe, no RSI row) earns zero.
"""
from __future__ import annotations

from app.technical.elliott import settings as S

ORDER = ("1M", "1W", "1D", "4H", "1H")
WEIGHTS_UP = (0.5, 0.3, 0.2)
PARTS = {"structure": 30, "confluence": 25, "confirmation": 20, "agreement": 15, "room": 10}
CONFLUENCE_BY_N = {1: 6, 2: 14, 3: 20}


def agreement(tf: str, implication: str | None, contexts: dict[str, str | None]) -> dict:
    """`contexts`: timeframe → its primary's context ("up"/"down"), None when it has no count."""
    if implication is None:
        return {"share": None, "with": [], "against": []}
    above = list(reversed(ORDER[:ORDER.index(tf)]))           # nearest first
    got = w_sum = 0.0
    agree, against = [], []
    for w, up in zip(WEIGHTS_UP, above):
        ctx = contexts.get(up)
        if ctx is None:
            continue
        w_sum += w
        if ctx == implication:
            got += w
            agree.append(up)
        else:
            against.append(up)
    return {"share": round(got / w_sum, 3) if w_sum else None, "with": agree, "against": against}


def lower_turn(tf: str, implication: str | None, legs: dict[str, str | None]) -> bool | None:
    """Has the next lower timeframe's running leg turned the implied way? None when there is no lower timeframe."""
    i = ORDER.index(tf)
    if implication is None or i + 1 >= len(ORDER):
        return None
    leg = legs.get(ORDER[i + 1])
    return None if leg is None else leg == implication


def _confluence(zone: dict, atr: float) -> float:
    if not zone:
        return 0.0
    n = int(zone.get("n") or 0)
    pts = 25.0 if n >= 4 else float(CONFLUENCE_BY_N.get(n, 0))
    if any(m.get("kind") == "htf" for m in zone.get("members") or []):
        pts += 3
    if atr > 0:
        width = (zone["high"] - zone["low"]) / atr
        if width > 2:
            pts -= min(8.0, 2 * (width - 2))
    return max(0.0, min(25.0, pts))


def _room(inval_atr: float | None) -> float:
    if inval_atr is None:
        return 0.0
    if inval_atr <= 0:
        return 0.0
    if inval_atr < 0.5:
        return 10 * inval_atr / 0.5
    if inval_atr <= 3:
        return 10.0
    return max(0.0, 10 * (1 - (inval_atr - 3) / 5))


def _moves(direction: str | None, implication: str) -> float | None:
    """An indicator's direction word ("Rising"/"Falling", or a bool for rising) against the implied move."""
    if direction is None:
        return None
    if not isinstance(direction, bool) and not str(direction).lower().startswith(("ris", "fall")):
        return None
    rising = direction if isinstance(direction, bool) else str(direction).lower().startswith("ris")
    return 1.0 if rising == (implication == "up") else 0.0


def rank(reading: dict, share: float | None, turn: bool | None, rsi_dir: str | None, macd_dir: str | None) -> dict:
    """The five parts for one timeframe's primary count, and their sum."""
    p = reading["primary"]
    imp = p["implication"]
    parts: dict[str, float] = {}
    parts["structure"] = max(0.0, PARTS["structure"] * p["validity"] / 100 - (5 if p.get("close_call_against") else 0))
    parts["confluence"] = _confluence(p.get("zone") or {}, reading.get("atr") or 0)
    ind = [_moves((reading.get("ewo") or {}).get("rising"), imp), _moves(rsi_dir, imp), _moves(macd_dir, imp)]
    ind_pts = sum(0.0 if x is None else x for x in ind) / 3 * 10
    vol = p["fit"].get("volume", 0.0) / S.WEIGHTS["volume"] * 5
    turn_pts = 5.0 if turn else 0.0
    parts["confirmation"] = ind_pts + vol + turn_pts
    parts["agreement"] = 0.0 if share is None else PARTS["agreement"] * share
    parts["room"] = _room(p["distance"].get("inval_atr"))
    parts = {k: round(v, 1) for k, v in parts.items()}
    return {"parts": parts, "total": round(sum(parts.values()), 1),
            "confirmation": {"ewo": ind[0], "rsi": ind[1], "macd": ind[2], "lower_turn": turn}}
