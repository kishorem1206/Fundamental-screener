"""Fibonacci inside the count: for the wave now forming, the levels its guidelines point to, the zone where independent
relationships meet, the first projection and the price beyond which the count fails.

Relationships per setup (EWF; p0 … pm are the count's points, s its direction, Lk the length of wave k):
  W2        50 / 61.8 / 76.4 / 85.4 % retracement of W1                                       base W1
  W3        161.8 / 200 / 261.8 / 323.6 % of W1, measured from the end of W2                   base W1
  W4        14.6 / 23.6 / 38.2 / 50 % retracement of W3; the previous minor fourth wave        bases W3, prior4
  W5        W5 = W1 from the end of W4; 61.8 % of the 0→3 move from the end of W4;
            inverse 123.6 / 161.8 % of W4                                                     bases W1, W0-3, W4
  W5_DONE   38.2 / 50 / 61.8 % retracement of the whole 0→5 impulse; the end of W4             bases W0-5, W4end
  B         50 / 61.8 / 76.4 / 85.4 % retracement of A                                         base A
  C         61.8 / 100 / 123.6 / 161.8 % of A from the end of B; for flats also 61.8 / 100 /
            123.6 % of B; 38.2 / 50 / 61.8 % retracement of the wave before the correction       bases A, B, prior
  ABC_DONE  the end of B; 38.2 / 50 / 61.8 % retracement of the A→C move                        bases Bend, A-C
  X         50 / 61.8 / 76.4 / 85.4 % retracement of W (EWF)                                     base W
  Y         61.8 / 100 / 123.6 % of W from the end of X (EWF); 38.2 / 50 / 61.8 % retracement
            of the wave before the double three                                                 bases W, prior
  WXY_DONE  the end of X; 38.2 / 50 / 61.8 % retracement of the W→Y move                        bases Xend, W-Y
  TRI_D     d = 61.8 / 76.4 % of b (F&P: alternate waves near 61.8 %); d = 61.8 / 76.4 % of c   bases b, c
  TRI_E     e = 61.8 / 76.4 % of c; e = 61.8 / 76.4 % of d; the line through the ends of a and c bases c, d, a-c line
  TRI_DONE  the thrust = 61.8 / 100 % of the widest part (wave a) from the end of e (EWF)        base a
Every setup also takes earlier swing highs and lows and the higher timeframe's levels as members.

Confluence (HOUSE): levels within max(0.5 ATR, 0.75 % of price) cluster; a zone needs at least two INDEPENDENT bases
(two ratios of the same swing are one relationship, not confluence). A higher timeframe's level weighs 1.5. Without
two bases the zone is the setup's core band, marked single.
"""
from __future__ import annotations

from app.technical.elliott import settings as S


def _lv(price: float, label: str, base: str, kind: str, ratio: float | None = None) -> dict:
    return {"price": round(float(price), 4), "label": label, "base": base, "kind": kind, "ratio": ratio}


def _r(x: float) -> str:
    return f"{x * 100:g}%"


def relationships(setup: str, pattern: str, p: list[float], s: int, prior: float | None = None,
                  prior4: float | None = None, ix: list[int] | None = None) -> list[dict]:
    """Guideline levels for the wave now forming. `prior`: the start of the wave before the count's anchor (for a
    correction's retracement of it); `prior4`: the previous minor fourth wave inside W3 (for W4); `ix`: the points'
    candle indexes (for a triangle's a–c line, read at the running point's candle)."""
    L = [0.0] + [abs(p[k] - p[k - 1]) for k in range(1, len(p))]
    out: list[dict] = []
    if setup == "W2":
        out += [_lv(p[1] - s * r * L[1], f"{_r(r)} of W1", "W1", "retracement", r) for r in S.W2_RETRACE]
    elif setup == "W3":
        out += [_lv(p[2] + s * r * L[1], f"{_r(r)} of W1 from W2's end", "W1", "projection", r) for r in S.W3_PROJECT]
    elif setup == "W4":
        out += [_lv(p[3] - s * r * L[3], f"{_r(r)} of W3", "W3", "retracement", r) for r in S.W4_RETRACE]
        if prior4 is not None:
            out.append(_lv(prior4, "previous fourth wave (lower degree)", "prior4", "structure"))
    elif setup == "W5":
        out.append(_lv(p[4] + s * L[1], "W5 = W1", "W1", "projection", 1.0))
        out.append(_lv(p[4] + s * 0.618 * abs(p[3] - p[0]), "61.8% of 0→3 from W4's end", "W0-3", "projection", 0.618))
        out += [_lv(p[4] + s * r * L[4], f"inverse {_r(r)} of W4", "W4", "projection", r) for r in S.W5_INVERSE_W4]
    elif setup == "W5_DONE":
        span = abs(p[5] - p[0])
        out += [_lv(p[5] - s * r * span, f"{_r(r)} of the 0→5 impulse", "W0-5", "retracement", r) for r in S.AFTER_W5_RETRACE]
        out.append(_lv(p[4], "end of W4", "W4end", "structure"))
    elif setup == "B":
        out += [_lv(p[1] - s * r * L[1], f"{_r(r)} of A", "A", "retracement", r) for r in S.B_RETRACE]
    elif setup == "C":
        out += [_lv(p[2] + s * r * L[1], f"C = {_r(r)} of A", "A", "projection", r) for r in S.C_PROJECT]
        if pattern.startswith("flat"):
            out += [_lv(p[2] + s * r * L[2], f"C = {_r(r)} of B", "B", "projection", r) for r in (0.618, 1.0, 1.236)]
        if prior is not None:
            span = abs(p[0] - prior)
            out += [_lv(p[0] + s * r * span, f"{_r(r)} of the wave before", "prior", "retracement", r) for r in S.PRIOR_RETRACE]
    elif setup == "ABC_DONE":
        out.append(_lv(p[2], "end of B", "Bend", "structure"))
        span = abs(p[3] - p[0])
        out += [_lv(p[3] - s * r * span, f"{_r(r)} of the A→C move", "A-C", "retracement", r) for r in S.AFTER_W5_RETRACE]
    elif setup == "X":
        out += [_lv(p[1] - s * r * L[1], f"{_r(r)} of W", "W", "retracement", r) for r in S.X_RETRACE]
    elif setup == "Y":
        out += [_lv(p[2] + s * r * L[1], f"Y = {_r(r)} of W", "W", "projection", r) for r in S.Y_PROJECT]
        if prior is not None:
            span = abs(p[0] - prior)
            out += [_lv(p[0] + s * r * span, f"{_r(r)} of the wave before", "prior", "retracement", r) for r in S.PRIOR_RETRACE]
    elif setup == "WXY_DONE":
        out.append(_lv(p[2], "end of X", "Xend", "structure"))
        span = abs(p[3] - p[0])
        out += [_lv(p[3] - s * r * span, f"{_r(r)} of the W→Y move", "W-Y", "retracement", r) for r in S.AFTER_W5_RETRACE]
    elif setup == "TRI_D":
        out += [_lv(p[3] - s * r * L[2], f"D = {_r(r)} of B", "b", "projection", r) for r in S.TRI_NEXT]
        out += [_lv(p[3] - s * r * L[3], f"{_r(r)} of C", "c", "retracement", r) for r in S.TRI_NEXT]
    elif setup == "TRI_E":
        out += [_lv(p[4] + s * r * L[3], f"E = {_r(r)} of C", "c", "projection", r) for r in S.TRI_NEXT]
        out += [_lv(p[4] + s * r * L[4], f"{_r(r)} of D", "d", "retracement", r) for r in S.TRI_NEXT]
        if ix is not None and len(ix) >= 5 and ix[3] != ix[1]:
            line = p[1] + (p[3] - p[1]) / (ix[3] - ix[1]) * (ix[-1] - ix[1])
            out.append(_lv(line, "line through the ends of A and C", "a-c line", "structure"))
    elif setup == "TRI_DONE":
        out += [_lv(p[5] - s * r * L[1], f"thrust = {_r(r)} of the widest part (A)", "a", "projection", r) for r in S.THRUST]
    return [x for x in out if x["price"] > 0]          # a falling projection past zero is no level


def core(setup: str, p: list[float], s: int) -> tuple[float, float] | None:
    """The setup's core band, used as the zone when no two independent relationships meet."""
    lo_r, hi_r = S.CORE.get(setup, (None, None))
    if lo_r is None:
        return None
    L = [0.0] + [abs(p[k] - p[k - 1]) for k in range(1, len(p))]
    f = {"W2": lambda r: p[1] - s * r * L[1], "W3": lambda r: p[2] + s * r * L[1], "W4": lambda r: p[3] - s * r * L[3],
         "W5": lambda r: p[4] + s * r * L[1], "W5_DONE": lambda r: p[5] - s * r * abs(p[5] - p[0]),
         "B": lambda r: p[1] - s * r * L[1], "C": lambda r: p[2] + s * r * L[1],
         "ABC_DONE": lambda r: p[3] - s * r * abs(p[3] - p[0]),
         "X": lambda r: p[1] - s * r * L[1], "Y": lambda r: p[2] + s * r * L[1],
         "WXY_DONE": lambda r: p[3] - s * r * abs(p[3] - p[0]),
         "TRI_D": lambda r: p[3] - s * r * L[2], "TRI_E": lambda r: p[4] + s * r * L[3],
         "TRI_DONE": lambda r: p[5] - s * r * L[1]}[setup]
    a, b = f(lo_r), f(hi_r)
    return min(a, b), max(a, b)


def tolerance(price: float, atr: float) -> float:
    return min(max(S.CLUSTER_ATR * atr, S.CLUSTER_PCT / 100 * price), S.CLUSTER_MAX_PCT / 100 * price)


def _family(base: str) -> str:
    """Independence: every earlier swing together is one relationship (support/resistance), and each higher
    timeframe is one; the count's own bases (W1, W3, A, prior …) are each their own."""
    if base.startswith("swing:"):
        return "swing"
    if base.startswith("htf:"):
        return ":".join(base.split(":")[:2])
    return base


def _floor(low: float, pad: float) -> float:
    """A zone's lower edge: padded, unless the padding would reach zero (then the lowest level itself)."""
    return low - pad if low - pad > 0 else low


def zone(rel: list[dict], extra: list[dict], price: float, atr: float, setup: str, p: list[float], s: int) -> dict:
    """The strongest cluster that holds at least one of the setup's own relationships and two independent bases,
    beyond the running leg's start. A cluster the leg's extreme has already passed only wins when none lies ahead.
    `extra`: swing and higher-timeframe levels (base "swing:…" / "htf:…")."""
    tol = tolerance(price, atr)
    pad = S.ZONE_PAD_ATR * atr
    if not rel:
        return {}
    leg = 1 if p[-1] > p[-2] else -1
    start, ext = p[-2], p[-1]
    lo_band = min(x["price"] for x in rel) - 2 * tol
    hi_band = max(x["price"] for x in rel) + 2 * tol
    pool = sorted(rel + [x for x in extra if lo_band <= x["price"] <= hi_band], key=lambda x: x["price"])
    groups: list[list[dict]] = []
    for x in pool:
        if groups and x["price"] - groups[-1][0]["price"] <= 2 * tol:
            groups[-1].append(x)
        else:
            groups.append([x])
    own = {id(x) for x in rel}
    best, best_key = None, None
    for g in groups:
        if not any(id(x) in own for x in g):
            continue
        bases: dict[str, float] = {}
        for x in g:
            f = _family(x["base"])
            bases[f] = max(bases.get(f, 0), S.HTF_WEIGHT if f.startswith("htf:") else 1.0)
        if len(bases) < 2:
            continue
        lo_g, hi_g = min(x["price"] for x in g), max(x["price"] for x in g)
        mid = (lo_g + hi_g) / 2
        if leg * (mid - start) <= 0:
            continue
        ahead = leg * ((hi_g if leg > 0 else lo_g) - ext) >= 0
        key = (ahead, sum(bases.values()), -abs(mid - price))
        if best_key is None or key > best_key:
            best, best_key = (g, bases), key
    if best is not None:
        g, bases = best
        return {"low": round(_floor(min(x["price"] for x in g), pad), 4), "high": round(max(x["price"] for x in g) + pad, 4),
                "n": len(bases), "strength": round(sum(bases.values()), 2), "single": False,
                "members": [{k: x[k] for k in ("price", "label", "base", "kind")} for x in g]}
    band = core(setup, p, s)
    if band is None or band[0] <= 0:
        return {}
    inside = [x for x in rel if band[0] - 1e-9 <= x["price"] <= band[1] + 1e-9]
    return {"low": round(_floor(band[0], pad), 4), "high": round(band[1] + pad, 4), "n": 1, "strength": 1.0, "single": True,
            "members": [{k: x[k] for k in ("price", "label", "base", "kind")} for x in inside]}


def first_projection(rel: list[dict], price: float, dl: int) -> dict | None:
    """The nearest relationship level still ahead of price in the running leg's direction."""
    ahead = [x for x in rel if dl * (x["price"] - price) > 0 and x["kind"] != "structure"]
    if not ahead:
        return None
    x = min(ahead, key=lambda x: abs(x["price"] - price))
    return {"price": x["price"], "label": x["label"]}


def structure_ref(swing_levels: list[dict], price: float, zone_near: float | None, dl: int) -> dict | None:
    """An earlier swing that price meets before the zone: the projection is qualified by it (EWF-M: no ideal targets)."""
    if zone_near is None:
        return None
    between = [x for x in swing_levels if dl * (x["price"] - price) > 0 and dl * (zone_near - x["price"]) > 0]
    if not between:
        return None
    x = min(between, key=lambda x: abs(x["price"] - price))
    return {"price": x["price"], "label": x["label"]}


def _side(direction: int) -> str:
    return "above" if direction > 0 else "below"


def invalidation(setup: str, pattern: str, p: list[float], s: int, cap: float | None) -> dict:
    """The price beyond which the count fails, which side, and the rule; `cap` when W5 may not outgrow W3."""
    L1 = abs(p[1] - p[0]) if len(p) > 1 else 0.0
    if setup == "W2":
        out = {"price": p[0], "side": _side(-s), "rule": "W2 may not go beyond the start of W1"}
    elif setup == "W3":
        out = {"price": p[2], "side": _side(-s), "rule": "a move back beyond W2's end means W2 is still running",
               "hard": {"price": p[0], "side": _side(-s), "rule": "beyond the start of W1 the impulse is gone"}}
    elif setup == "W4":
        out = {"price": p[1], "side": _side(-s), "rule": "W4 may not enter W1's territory"}
    elif setup == "W5":
        out = {"price": p[4], "side": _side(-s), "rule": "a move back beyond W4's end fails this W5"}
    elif setup == "W5_DONE":
        out = {"price": p[5], "side": _side(s), "rule": "a new extreme beyond W5's end means W5 is still running"}
    elif setup == "B":
        if pattern == "zigzag":
            out = {"price": p[0], "side": _side(-s), "rule": "a zigzag's B may not go beyond the start of A"}
        else:
            out = {"price": max(0.0, p[1] - s * S.B_MAX * L1), "side": _side(-s), "rule": "B may not exceed 161.8% of A"}
    elif setup == "C":
        out = {"price": p[2], "side": _side(-s), "rule": "a move back beyond B's end means B is still running"}
    elif setup == "X":
        out = {"price": max(0.0, p[1] - s * S.B_MAX * L1), "side": _side(-s), "rule": "X may not exceed 161.8% of W"}
    elif setup == "Y":
        out = {"price": p[2], "side": _side(-s), "rule": "a move back beyond X's end means X is still running"}
    elif setup == "WXY_DONE":
        out = {"price": p[3], "side": _side(s), "rule": "a new extreme beyond Y's end means Y is still running"}
    elif setup == "TRI_D":
        out = {"price": p[2], "side": _side(-s), "rule": "a triangle's D may not go beyond the end of B"}
    elif setup == "TRI_E":
        out = {"price": p[3], "side": _side(s), "rule": "a triangle's E may not go beyond the end of C"}
    elif setup == "TRI_DONE":
        out = {"price": p[5], "side": _side(s), "rule": "a move back beyond E's end means the triangle is not done"}
    else:   # ABC_DONE
        out = {"price": p[3], "side": _side(s), "rule": "a new extreme beyond C's end means C is still running"}
    out["price"] = round(float(out["price"]), 4)
    if cap is not None:
        rule = "Y may not pass 161.8% of W" if setup == "Y" else "W5 may not outgrow W3 when W3 is shorter than W1"
        out["cap"] = {"price": round(float(cap), 4), "side": _side(s), "rule": rule}
    return out


def broken(inv: dict, close: float) -> bool:
    """Is the close beyond the invalidation level (or the W5 cap)?"""
    def past(x):
        return close > x["price"] if x["side"] == "above" else close < x["price"]
    return past(inv) or ("cap" in inv and past(inv["cap"]))
