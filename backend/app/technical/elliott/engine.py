"""Strict structural screening by default. Exploratory mode retains the legacy templates for research."""
from __future__ import annotations

from datetime import date, datetime

import numpy as np

from app.technical.elliott import counts as cn
from app.technical.elliott import fib, strict
from app.technical.elliott import settings as S
from app.technical.elliott import status as stt
from app.technical.elliott.momentum import ewo
from app.technical.elliott.swings import Pivot, swings

PREVIOUS = {"W3": "W2", "W4": "W3", "W5": "W4", "W5_DONE": "W5", "C": "B", "ABC_DONE": "C", "Y": "X", "WXY_DONE": "Y",
            "TRI_E": "TRI_D", "TRI_DONE": "TRI_E"}
DIR = {1: "up", -1: "down"}
DEVELOPING = ("W3", "W5", "C", "Y", "TRI_DONE")          # the zone ahead is where the wave now developing could end


def _iso(x) -> str:
    return x.isoformat() if isinstance(x, (date, datetime)) else str(x)


def _swing_levels(minor: list[Pivot], dates: list[str], before: int) -> list[dict]:
    out = []
    for x in minor:
        if x.confirmed and x.i < before:
            out.append({"price": round(x.price, 4), "label": f"swing {'high' if x.kind == 'H' else 'low'} {dates[x.i][:10]}",
                        "base": f"swing:{x.i}", "kind": "swing"})
    return out[-40:]


def _prior4(c: cn.Count, minor: list[Pivot]) -> float | None:
    """The last lower-degree correction low (high) inside W3: the previous fourth wave of one lower degree."""
    if c.family != "impulse" or len(c.pts) < 4:
        return None
    i2, i3 = c.pts[2].i, c.pts[3].i
    kind = "L" if c.s > 0 else "H"
    inside = [x for x in minor if x.confirmed and x.kind == kind and i2 < x.i < i3]
    return inside[-1].price if inside else None


def _zone_for(setup: str, c: cn.Count, pts: list[Pivot], minor, dates, a, htf_levels, prior) -> tuple[list[dict], dict]:
    p = [x.price for x in pts]
    prior4 = _prior4(c, minor) if setup in ("W4",) else None
    rel = fib.relationships(setup, c.pattern, p, c.s, prior=prior, prior4=prior4, ix=[x.i for x in pts])
    extra = _swing_levels(minor, dates, pts[-2].i) + list(htf_levels or [])
    # An earlier swing or higher timeframe repeating a level is not an independent observation.
    seen = {x["price"] for x in rel}
    unique = []
    for x in extra:
        if x["price"] not in seen:
            unique.append(x)
            seen.add(x["price"])
    at = float(a[pts[-1].i])
    return rel, fib.zone(rel, unique, p[-1], at, setup, p, c.s)


def _view(c: cn.Count, prior: float | None, arr: dict, minor, dates, htf_levels, last: dict) -> dict:
    a = arr["atr"]
    p = [x.price for x in c.pts]
    close, atr_now = last["close"], last["atr"]
    rel, zone = _zone_for(c.setup, c, c.pts, minor, dates, a, htf_levels, prior)
    inv = fib.invalidation(c.setup, c.pattern, p, c.s, c.cap)
    st = stt.status(zone, c.leg, p[-1], last["high"], last["low"], close, atr_now, projection=c.setup in DEVELOPING)
    in_zone = None
    prev = PREVIOUS.get(c.setup)
    if prev and len(c.pts) >= 3:
        _, z = _zone_for(prev, c, c.pts[:-1], minor, dates, a, htf_levels, prior)
        if z:
            tol = fib.tolerance(p[-2], float(a[c.pts[-2].i]))
            in_zone = bool(z["low"] - tol <= p[-2] <= z["high"] + tol)
    proj = fib.first_projection(rel, close, c.leg)
    zone_near = (zone["low"] if c.leg > 0 else zone["high"]) if zone else None
    sref = fib.structure_ref(_swing_levels(minor, dates, c.pts[-2].i), close, zone_near, c.leg)
    labels = c.labels
    why = []
    held = [x for x in c.checks if x["ok"]]
    why.append(f"{len(held)} of {len(c.checks)} rules hold" if c.checks else "No rule can be checked yet")
    for r in c.ratios:
        if "best" not in r or r["best"]:
            why.append(f"{r['name']} = {r['value']:.3f} (nearest guideline {r['nearest']}, fit {r['fit']:.2f})")
    if in_zone is not None and prev:
        name = {"TRI_D": "triangle wave D", "TRI_E": "triangle wave E"}.get(prev, prev.replace("_", " "))
        why.append(f"{name} ended {'inside' if in_zone else 'outside'} its Fibonacci zone")
    parts = sorted(((k, v / S.WEIGHTS[k]) for k, v in c.fit.items()), key=lambda kv: kv[1])
    why.append(f"strongest guideline: {parts[-1][0]}; weakest: {parts[0][0]}")
    return {
        "setup": c.setup, "name": cn.SETUP_NAME[c.setup], "family": c.family, "pattern": c.pattern,
        "pattern_name": cn.PATTERN_NAME[c.pattern], "direction": DIR[c.s], "degree": c.degree, "rare": c.rare, "early": c.early,
        "points": [{"i": x.i, "date": dates[x.i], "price": round(x.price, 4), "label": lb, "confirmed": x.confirmed}
                   for x, lb in zip(c.pts, labels)],
        "rules": c.checks, "ratios": c.ratios, "fit": c.fit, "validity": c.validity,
        "zone": zone, "levels": rel, "projection": proj, "structure_ref": sref,
        "invalidation": inv, "state": st["state"],
        "distance": {"zone_pct": st["zone_pct"], "zone_atr": st["zone_atr"], **stt.to_invalidation(inv, close, atr_now)},
        "implication": DIR[cn.implication(c)], "context": DIR[cn.context(c)], "completed_in_zone": in_zone, "why": why,
    }


def _choose(cands: list[cn.Count], htf_context: str | None, atr_now: float, views: dict, keep: tuple | None = None) -> tuple:
    """`keep` (anchor candle index, family, sign): the count shown last time. While it still holds and fits within
    CLOSE_CALL of the best, it stays primary: a count changes when a rule breaks or a clearly better fit appears, not
    on a one-point wobble (EWF-M: neither too rigid nor too loose)."""
    valid = [x for x in cands if x.ok]
    common = [x for x in valid if not x.rare]
    agree = lambda x: 1 if htf_context and DIR[cn.implication(x)] == htf_context else 0
    order = lambda x: (round(x.validity), agree(x), len(x.pts), x.pts[0].i)
    seen, rejected = set(), []
    # a near miss broke exactly one rule and kept at least one other (a two-point count failing its only rule is no news)
    near_misses = [x for x in cands if not x.ok and len(x.checks) >= 2 and sum(1 for c in x.checks if not c["ok"]) == 1]
    for x in sorted(near_misses, key=lambda x: x.validity, reverse=True):
        k = (x.setup, x.s, x.pattern)
        if k in seen:
            continue
        seen.add(k)
        rejected.append(x)
        if len(rejected) >= S.MAX_REJECTED:
            break
    pool = sorted(common or valid, key=order, reverse=True)
    if not pool:
        return None, [], rejected
    primary = pool[0]
    if keep is not None:
        same = [x for x in pool if (x.pts[0].i, x.family, x.s) == keep and x.validity >= primary.validity - S.CLOSE_CALL]
        if same:
            primary = same[0]
    chosen = [primary]
    alts = []
    for x in sorted(valid, key=order, reverse=True):
        if x is primary or len(alts) >= S.MAX_ALTERNATES or x.validity < S.ALT_MIN_SHARE * primary.validity:
            continue
        inv_x = views[id(x)]["invalidation"]["price"]
        differs = all((x.setup, x.s) != (y.setup, y.s) or (x.pattern != y.pattern and abs(inv_x - views[id(y)]["invalidation"]["price"]) > atr_now)
                      for y in chosen)
        if differs:
            alts.append(x)
            chosen.append(x)
    return primary, alts, rejected


def _rejected_view(c: cn.Count, dates: list[str]) -> dict:
    return {"setup": c.setup, "name": cn.SETUP_NAME[c.setup], "pattern": c.pattern, "direction": DIR[c.s], "degree": c.degree,
            "points": [{"i": x.i, "date": dates[x.i], "price": round(x.price, 4), "label": lb} for x, lb in zip(c.pts, c.labels)],
            "broken": [x for x in c.checks if not x["ok"]], "validity": c.validity}


def _swings_out(piv: list[Pivot], dates: list[str]) -> list[dict]:
    return [{"i": x.i, "date": dates[x.i], "price": round(x.price, 4), "kind": x.kind, "confirmed": x.confirmed}
            for x in piv[-S.KEEP_SWINGS:]]


def _verified(ev, sw, dates, arr, out, htf_levels):
    # The existing fit and projection functions take a running leg after the
    # completed pattern. Never publish that provisional endpoint as a label.
    cycle = len(ev.points) == 9
    pts = ev.points[5:] if cycle else ev.points
    sign = 1 if pts[0].kind == "L" else -1
    count = cn.Count("correction" if cycle else "impulse", "ABC_DONE" if cycle else "W5_DONE",
                     ev.pattern, sign, ev.degree, pts + [sw[ev.degree][-1]], ev.rules, True, False)
    count.ratios = cn._measure(count)
    count.fit = cn._score(count, arr, sw["minor"])
    count.validity = round(sum(count.fit.values()), 2)
    last = {k: float(arr[key][-1]) for k, key in (("close", "c"), ("high", "h"), ("low", "l"), ("atr", "atr"))}
    pv = _view(count, None, arr, sw["minor"], dates, htf_levels, last)
    pv.update(points=[strict.point(x, dates, label) for x, label in zip(ev.points, strict.LABELS)],
              segments=ev.segments, depth=1, close_call=False, close_call_against=False,
              age=len(dates) - 1 - pts[-1].i, kept=False)
    tf = out["tf"]
    pv["count_id"] = ":".join([strict.VERSION, tf, ev.degree, ev.pattern] +
                              [f"{q['date']}@{q['price']}" for q in pv["points"]])
    levels = [{"price": x["price"], "label": f"{tf} {x['label']}", "base": f"htf:{tf}:{x['base']}", "kind": "htf"}
              for x in pv["levels"]]
    return {**out, "status": "OK", "primary": pv, "alternates": [], "rejected": [], "levels": levels}


def analyse_arrays(dates: list, o, h, l, c, v, tf: str, *, htf_levels: list[dict] | None = None,
                   htf_context: str | None = None, min_history: int | None = None, prev: dict | None = None, exploratory: bool = False) -> dict:
    """Arrays of COMPLETED candles, oldest first. `htf_levels`: the higher timeframe's levels (base "htf:…") joining
    this timeframe's zones; `htf_context`: its larger direction ("up"/"down"), used only to break ties;
    `min_history`: overrides the timeframe's minimum (for exploratory tests);
    Only exploratory mode considers a previous primary or uses higher timeframe context to resolve ties."""
    dates = [_iso(x) for x in dates]
    o, h, l, c = (np.asarray(x, dtype=float) for x in (o, h, l, c))
    v = np.asarray(v, dtype=float) if v is not None else np.full(len(c), np.nan)
    n = len(c)
    cfg = S.swing(tf)
    base = {"profile": "exploratory" if exploratory else strict.VERSION, "tf": tf, "as_of": dates[-1] if dates else None, "candles": n, "disclaimer": S.DISCLAIMER}
    need = cfg.min_history if min_history is None else min_history
    if not exploratory and (any(len(x) != n for x in (dates, o, h, l, v))
                            or any(x >= y for x, y in zip(dates, dates[1:]))
                            or not np.isfinite([o, h, l, c]).all() or np.any(l <= 0)
                            or np.any(l > np.minimum(o, c)) or np.any(h < np.maximum(o, c))):
        return {**base, "status": "INSUFFICIENT_DATA", "limited": True, "reason": "Invalid OHLC or candle order"}
    if n < need:
        return {**base, "status": "INSUFFICIENT_DATA", "limited": True,
                "reason": f"{n} completed candles; a count needs at least {need}"}
    sw = swings(o, h, l, c, tf)
    a = sw["atr"]
    arr = {"h": h, "l": l, "c": c, "v": v, "atr": a, "ewo": ewo(h, l)}
    minor, inter = sw["minor"], sw["intermediate"]
    out = {**base, "price": round(float(c[-1]), 4), "atr": round(float(a[-1]), 4),
           "swings": {"minor": _swings_out(minor, dates), "intermediate": _swings_out(inter, dates)},
           "leg": DIR[1 if minor and minor[-1].kind == "H" else -1] if minor else None,     # the running minor leg
           "ewo": {"now": None if np.isnan(arr["ewo"][-1]) else round(float(arr["ewo"][-1]), 4),
                   "rising": None if n < 2 or np.isnan(arr["ewo"][-2]) else bool(arr["ewo"][-1] > arr["ewo"][-2])}}
    minimum = S.MIN_SWINGS if exploratory else 3
    if sum(x.confirmed for x in minor) < minimum:
        return {**out, "status": "INSUFFICIENT_DATA", "limited": True, "reason": f"fewer than {minimum} confirmed swings"}
    if not exploratory:
        ev, status, reason = strict.select(sw, cfg, o, arr, dates)
        if ev is None:
            return {**out, "status": status, "reason": reason, "primary": None, "alternates": [], "rejected": []}
        return _verified(ev, sw, dates, arr, out, htf_levels)
    cands: dict[tuple, cn.Count] = {}
    priors: dict[int, float | None] = {}
    for degree, piv in (("minor", minor), ("intermediate", inter)):
        index = {x.i: k for k, x in enumerate(piv)}
        for x in cn.candidates(piv, degree, arr, minor):
            k = x.key()
            if k not in cands or x.validity > cands[k].validity:
                cands[k] = x
                a0 = index.get(x.pts[0].i)
                priors[id(x)] = piv[a0 - 1].price if a0 else None
    last = {"close": float(c[-1]), "high": float(h[-1]), "low": float(l[-1]), "atr": float(a[-1])}
    allc = list(cands.values())
    views = {id(x): _view(x, priors.get(id(x)), arr, minor, dates, htf_levels, last) for x in allc if x.ok}
    keep = None
    if prev and prev.get("anchor") in dates:
        keep = (dates.index(prev["anchor"]), prev.get("family"), 1 if prev.get("direction") == "up" else -1)
    primary, alts, rejected = _choose(allc, htf_context, last["atr"], views, keep)
    if primary is None:
        return {**out, "status": "NO_COUNT", "reason": "no candidate count passes the rules", "primary": None, "alternates": [],
                "rejected": [_rejected_view(x, dates) for x in rejected]}
    pv = views[id(primary)]
    av = [views[id(x)] for x in alts]
    close_alt = [x for x in av if pv["validity"] - x["validity"] <= S.CLOSE_CALL]
    pv["close_call"] = bool(close_alt)
    pv["close_call_against"] = any(x["implication"] != pv["implication"] for x in close_alt)
    pv["kept"] = keep is not None and (primary.pts[0].i, primary.family, primary.s) == keep
    levels = [{"price": x["price"], "label": f"{tf} {x['label']}", "base": f"htf:{tf}:{x['base']}", "kind": "htf"} for x in pv["levels"]]
    levels.append({"price": pv["invalidation"]["price"], "label": f"{tf} invalidation", "base": f"htf:{tf}:inv", "kind": "htf"})
    return {**out, "status": "OK", "primary": pv, "alternates": av, "rejected": [_rejected_view(x, dates) for x in rejected],
            "levels": levels}


def analyse(cands: list, tf: str, *, htf_levels: list[dict] | None = None, htf_context: str | None = None,
            prev: dict | None = None, exploratory: bool = False) -> dict:
    """Bollinger-store candles (bollinger/candles.py::Candle), oldest first. Only completed candles are counted; an
    open last candle's close is reported as the live price."""
    done = [x for x in cands if x.complete]
    if not exploratory and (len(done) != len(cands) - int(bool(cands and not cands[-1].complete))
                            or any(getattr(x, "partial", False) or getattr(x, "missing_ohlc", False) for x in done)):
        return {"profile": strict.VERSION, "tf": tf, "status": "INSUFFICIENT_DATA", "limited": True,
                "reason": "Incomplete candle inside the observation window", "candles": len(done),
                "as_of": _iso(done[-1].start) if done else None}
    live = cands[-1] if cands and not cands[-1].complete else None
    out = analyse_arrays([x.start for x in done], [x.open for x in done], [x.high for x in done], [x.low for x in done],
                         [x.close for x in done], [np.nan if x.volume is None else x.volume for x in done], tf,
                         htf_levels=htf_levels, htf_context=htf_context, prev=prev, exploratory=exploratory)
    out["live_price"] = round(float(live.close), 4) if live else None
    out["intraday_partial"] = sum(1 for x in done[-50:] if getattr(x, "partial", False))
    return out
