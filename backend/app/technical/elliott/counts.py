"""Candidate counts and their guideline fit.

Every candidate ends at the latest point (the running leg's extreme), so it always describes the present. It starts at
one of the last ANCHORS confirmed pivots of a degree, and the number of legs from there decides the template:

  impulse (anchor low → rising, anchor high → falling)    correction (A runs from the anchor)
    2 legs  W2       W1 done, W2 forming                     2 legs  B         A done, B forming
    3 legs  W3       W3 developing                           3 legs  C         C developing (zigzag or flat)
    4 legs  W4       W4 forming                              4 legs  ABC_DONE  correction done, a new leg running
    5 legs  W5       W5 developing
    6 legs  W5_DONE  impulse done, a correction starting

  contracting triangle (a runs from the anchor; E7)       double three W-X-Y (W runs from the anchor; E7)
    4 legs  TRI_D     a, b, c done, d forming               2 legs  X         W done, X forming
    5 legs  TRI_E     e forming                             3 legs  Y         Y developing
    6 legs  TRI_DONE  triangle done, the thrust running     4 legs  WXY_DONE  double three done, a new leg running
  A double three is counted on the intermediate degree only, and only when W holds a corrective number of minor legs
  (3, or 7 when W is itself a double three): on one degree a W-X-Y is three legs, and only the subdivision tells it
  from a zigzag. Triple threes (W-X-Y-X-Z) and expanding triangles are not counted.

Simplest first (EWF-M): impulse, zigzag and flat. Diagonals, running flats, truncated Cs, triangles and double threes
are rare: they score RARE_FACTOR lower and are only alternates while a common count exists.

Guideline fit, 0–100 (weights in settings.WEIGHTS), measured on completed waves only:
  fib          each measured ratio against its nearest ideal (full within ±0.03, falling to 0.5 at the band's edge or
               halfway to the next ideal, 0 outside the band); W5 and C take their best relationship
  proportion   each finished correction lasts 0.25–4× the wave before it
  alternation  W2 and W4 differ in depth (one deeper than 50 %, one shallower) and in time (1.5× or more)
  extension    one wave clearly the longest (1.382× the next); if W3 extends, W1 ≈ W5
  momentum     EWO strongest in W3, back near zero at W4's end, lower in W5 than in W3; C weaker than A
  volume       W2 lighter than W1, W3 heavier than W2 and than W5
               triangle: c, d and e lighter than a, b and c (EWF: "decreasing volume and volatility")
  channel      W4 near the parallel through W2 of the 1–3 line; W5 near the parallel through W3 of the 2–4 line;
               a triangle's e near the line through the ends of a and c
  context      the anchor is the extreme of the span before it; on the intermediate degree each impulsive leg holds
               an impulsive number of lower-degree legs (three looks corrective), and each leg of a triangle and the
               W and Y of a double three a corrective number (EWF: "each subdivided into three waves")
A part with nothing to measure yet scores half, so an early count is neither rewarded nor punished for it.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from app.technical.elliott import momentum as mo
from app.technical.elliott import rules
from app.technical.elliott import settings as S
from app.technical.elliott.swings import Pivot

IMPULSE = {2: "W2", 3: "W3", 4: "W4", 5: "W5", 6: "W5_DONE"}
CORRECTION = {2: "B", 3: "C", 4: "ABC_DONE"}
IMPULSE_LABELS = ("0", "1", "2", "3", "4", "5", "A")
CORRECTION_LABELS = ("0", "A", "B", "C", "1")
TRIANGLE = {4: "TRI_D", 5: "TRI_E", 6: "TRI_DONE"}
WXY = {2: "X", 3: "Y", 4: "WXY_DONE"}
TRIANGLE_LABELS = ("0", "A", "B", "C", "D", "E", "thrust")
WXY_LABELS = ("0", "W", "X", "Y", "1")
SETUP_NAME = {"W2": "Wave 2 forming", "W3": "Wave 3 developing", "W4": "Wave 4 forming", "W5": "Wave 5 developing",
              "W5_DONE": "Impulse complete, correction starting", "B": "Wave B forming", "C": "Wave C developing",
              "ABC_DONE": "ABC correction complete, new leg starting",
              "TRI_D": "Triangle wave D forming", "TRI_E": "Triangle wave E forming",
              "TRI_DONE": "Triangle complete, thrust starting", "X": "Wave X forming", "Y": "Wave Y developing",
              "WXY_DONE": "Double three complete, new leg starting"}
PATTERN_NAME = {"impulse": "impulse", "diagonal": "diagonal", "zigzag": "zigzag", "flat_regular": "regular flat",
                "flat_expanded": "expanded flat", "flat_running": "running flat", "triangle": "contracting triangle",
                "double_three": "double three"}


@dataclass
class Count:
    family: str                 # impulse | correction
    setup: str
    pattern: str
    s: int                      # +1 rising, −1 falling (a correction: the direction of A)
    degree: str                 # minor | intermediate
    pts: list[Pivot]
    checks: list[dict]
    ok: bool
    rare: bool
    cap: float | None = None
    ratios: list[dict] = field(default_factory=list)
    fit: dict = field(default_factory=dict)
    validity: float = 0.0
    early: bool = False         # W3 that has not yet passed W1's end

    @property
    def labels(self) -> tuple[str, ...]:
        names = (IMPULSE_LABELS if self.family == "impulse" else TRIANGLE_LABELS if self.pattern == "triangle"
                 else WXY_LABELS if self.pattern == "double_three" else CORRECTION_LABELS)
        return names[:len(self.pts)]

    @property
    def leg(self) -> int:
        """Direction of the running leg."""
        return 1 if self.pts[-1].price > self.pts[-2].price else -1

    def key(self) -> tuple:
        return (self.setup, self.pattern, tuple(x.i for x in self.pts[:-1]))


def ratio_fit(name: str, value: float, ratios: dict | None = None) -> float:
    ideals, (lo, hi) = (ratios or S.RATIOS)[name]
    if value < lo or value > hi:
        return 0.0
    nearest = min(ideals, key=lambda x: abs(value - x))
    d = abs(value - nearest)
    if d <= S.FIT_FULL:
        return 1.0
    side = [x for x in ideals if (x > nearest if value > nearest else x < nearest)]
    nxt = min(side, key=lambda x: abs(x - nearest)) if side else None
    boundary = abs((nxt + nearest) / 2 - nearest) if nxt is not None else abs((hi if value > nearest else lo) - nearest)
    if boundary <= S.FIT_FULL:
        return 1.0
    return float(min(1.0, max(0.5, 1 - 0.5 * (d - S.FIT_FULL) / (boundary - S.FIT_FULL))))


def _ratio(name: str, num: float, den: float) -> dict | None:
    if den <= 0:
        return None
    v = num / den
    ideals, band = S.RATIOS[name]
    return {"name": name, "value": round(v, 4), "nearest": min(ideals, key=lambda x: abs(v - x)), "band": list(band),
            "fit": round(ratio_fit(name, v), 3)}


def _measure(c: Count) -> list[dict]:
    """Ratios of the completed waves (the running leg is not measured)."""
    p = [x.price for x in c.pts]
    m = len(p) - 1
    L = [0.0] + [abs(p[k] - p[k - 1]) for k in range(1, m + 1)]
    out: list[dict | None] = []
    if c.family == "impulse":
        if m >= 3:
            out.append(_ratio("W2/W1", L[2], L[1]))
        if m >= 4:
            out.append(_ratio("W3/W1", L[3], L[1]))
        if m >= 5:
            out.append(_ratio("W4/W3", L[4], L[3]))
        if m >= 6:
            w5 = [_ratio("W5/W1", L[5], L[1]), _ratio("W5/W0-3", L[5], abs(p[3] - p[0])), _ratio("W5/W4", L[5], L[4])]
            w5 = [x for x in w5 if x]
            best = max(w5, key=lambda x: x["fit"]) if w5 else None
            for x in w5:
                x["best"] = x is best
            out += w5
    elif c.pattern == "triangle":
        for need, name, num, den in ((4, "c/a triangle", 3, 1), (5, "d/b triangle", 4, 2), (6, "e/c triangle", 5, 3)):
            if m >= need:
                out.append(_ratio(name, L[num], L[den]))
    elif c.pattern == "double_three":
        if m >= 3:
            out.append(_ratio("X/W", L[2], L[1]))
        if m >= 4:
            out.append(_ratio("Y/W", L[3], L[1]))
    else:
        flat = c.pattern.startswith("flat")
        if m >= 3:
            out.append(_ratio("B/A flat" if flat else "B/A zigzag", L[2], L[1]))
        if m >= 4:
            cs = [_ratio("C/A flat" if flat else "C/A zigzag", L[3], L[1])] + ([_ratio("C/B flat", L[3], L[2])] if flat else [])
            cs = [x for x in cs if x]
            best = max(cs, key=lambda x: x["fit"]) if cs else None
            for x in cs:
                x["best"] = x is best
            out += cs
    return [x for x in out if x]


def _part(earned: float, avail: float, weight: float) -> float:
    return weight * (earned / avail) if avail > 0 else weight / 2


def _score(c: Count, arr: dict, minor: list[Pivot]) -> dict:
    W = S.WEIGHTS
    p = [x.price for x in c.pts]
    ix = [x.i for x in c.pts]
    m = len(p) - 1
    done = m - 1                                    # completed waves (the last leg is running)
    L = [0.0] + [abs(p[k] - p[k - 1]) for k in range(1, m + 1)]
    dur = [0] + [ix[k] - ix[k - 1] for k in range(1, m + 1)]
    e, v, a, h, l = arr["ewo"], arr["v"], arr["atr"], arr["h"], arr["l"]
    imp = c.family == "impulse"
    tri = c.pattern == "triangle"
    wxy = c.pattern == "double_three"
    fit: dict[str, float] = {}

    # fib: plain ratios plus the best of W5's (C's) relationships
    rs = [x for x in c.ratios if "best" not in x] + [x for x in c.ratios if x.get("best")]
    fit["fib"] = _part(sum(x["fit"] for x in rs), len(rs), W["fib"]) if rs else W["fib"] / 2

    # proportion: finished corrections against the wave before them
    corr = [k for k in ((2, 4) if imp else (2, 3, 4, 5) if tri else (2,)) if k <= done]
    ok = sum(1 for k in corr if dur[k - 1] > 0 and 0.25 <= dur[k] / dur[k - 1] <= 4)
    fit["proportion"] = _part(ok, len(corr), W["proportion"])

    # alternation: W2 vs W4, both finished
    if imp and done >= 4 and L[1] and L[3]:
        d2, d4 = L[2] / L[1], L[4] / L[3]
        pts = 5 if (d2 >= 0.5) != (d4 >= 0.5) else 3 if abs(d2 - d4) >= 0.2 else 0
        t = max(dur[2], dur[4]) / max(1, min(dur[2], dur[4]))
        pts += 5 if t >= 1.5 else 2 if t >= 1.2 else 0
        fit["alternation"] = W["alternation"] * pts / 10
    else:
        fit["alternation"] = W["alternation"] / 2

    # extension
    if imp and done >= 5:
        ls = sorted([L[1], L[3], L[5]], reverse=True)
        pts = 6 if ls[1] and ls[0] / ls[1] >= 1.382 else 3 if ls[1] and ls[0] / ls[1] >= 1.2 else 0
        if max(L[1], L[3], L[5]) == L[3] and L[5] and 0.8 <= L[1] / L[5] <= 1.25:
            pts += 4
        fit["extension"] = W["extension"] * min(pts, 10) / 10
    elif imp and done >= 3 and L[1]:
        r = L[3] / L[1]
        fit["extension"] = W["extension"] * (1.0 if r >= 1.382 else 0.6 if r >= 1.0 else 0.3)
    else:
        fit["extension"] = W["extension"] / 2

    # momentum (EWO). A running leg is only compared once it has passed the end of the leg it is measured against: a
    # leg still short of it has not had its strongest stretch yet, so it would always look weaker (C over W3, W5 over W3)
    earned = avail = 0.0
    past = lambda k: m > k or c.s * (p[k] - p[k - 2]) > 0
    if imp:
        if m >= 3 and past(3):  # W3 stronger than W1: the mirror of C weaker than A below
            x1, x3 = mo.extreme(e, ix[0], ix[1], c.s), mo.extreme(e, ix[2], ix[3], c.s)
            if x1 is not None and x3 is not None:
                avail += 6
                earned += 6 if c.s * x3 >= c.s * x1 else 0
        if done >= 4:
            x3 = mo.extreme(e, ix[2], ix[3], c.s)
            at4 = e[ix[4]] if not np.isnan(e[ix[4]]) else None
            if x3 is not None and at4 is not None and x3 != 0:
                avail += 4
                earned += 4 if c.s * at4 <= 0.35 * abs(x3) else 0
        if m >= 5 and past(5):
            x3, x5 = mo.extreme(e, ix[2], ix[3], c.s), mo.extreme(e, ix[4], ix[5], c.s)
            if x3 is not None and x5 is not None:
                avail += 5
                earned += 5 if c.s * x5 < c.s * x3 else 0
    elif m >= 3 and past(3):
        xa, xc = mo.extreme(e, ix[0], ix[1], c.s), mo.extreme(e, ix[2], ix[3], c.s)
        if xa is not None and xc is not None:
            avail += 5
            earned += 5 if c.s * xc < c.s * xa else 0
    fit["momentum"] = _part(earned, avail, W["momentum"])

    # volume
    earned = avail = 0.0
    mv = lambda k: mo.mean_volume(v, ix[k - 1], ix[k])
    # (needs this many legs, the wave that should be lighter, the wave that should be heavier)
    pairs = (((3, 2, 1), (4, 2, 3), (6, 5, 3)) if imp else ((4, 3, 1), (5, 4, 2), (6, 5, 3)) if tri
             else ((3, 2, 1),))
    for need, light, heavy in pairs:
        if m >= need:
            lv, hv = mv(light), mv(heavy)
            if lv is not None and hv is not None:
                avail += 1
                earned += 1 if lv < hv else 0
    fit["volume"] = _part(earned, avail, W["volume"])

    # channel
    earned = avail = 0.0
    def near(i0, p0, i1, p1, ia, pa, ix_, px, lim_full, lim_half):
        if i1 == i0:
            return None
        slope = (p1 - p0) / (i1 - i0)
        line = pa + slope * (ix_ - ia)
        at = a[ix_] if a[ix_] > 0 else None
        if at is None:
            return None
        dist = abs(px - line) / at
        return 1.0 if dist <= lim_full else 0.5 if dist <= lim_half else 0.0
    if imp and done >= 4:
        r = near(ix[1], p[1], ix[3], p[3], ix[2], p[2], ix[4], p[4], 1.0, 2.5)
        if r is not None:
            avail += 1
            earned += r
    if imp and done >= 5:
        r = near(ix[2], p[2], ix[4], p[4], ix[3], p[3], ix[5], p[5], 1.5, 3.0)
        if r is not None:
            avail += 1
            earned += r
    if tri and done >= 5:          # e ends near the line through the ends of a and c
        r = near(ix[1], p[1], ix[3], p[3], ix[1], p[1], ix[5], p[5], 1.0, 2.5)
        if r is not None:
            avail += 1
            earned += r
    fit["channel"] = _part(earned, avail, W["channel"])

    # context: the anchor is the extreme of the span before it; subdivision on the intermediate degree
    span = ix[-1] - ix[0]
    w0 = max(0, ix[0] - span)
    before = (l[w0:ix[0]] if c.s > 0 else h[w0:ix[0]])
    anchor_ok = (not len(before)) or (before.min() >= p[0] if c.s > 0 else before.max() <= p[0])
    ctx = 2.5 if anchor_ok else 0.0
    if c.degree == "intermediate":
        legs = lambda k: _legs(minor, ix[k - 1], ix[k])
        impulsive = [k for k in ((1, 3, 5) if imp else ((1, 3) if c.pattern == "zigzag" else ())) if k <= done]
        corrective = [k for k in ((1, 2, 3, 4, 5) if tri else (1, 3) if wxy else ()) if k <= done]
        judged = [legs(k) != 3 for k in impulsive] + [legs(k) in S.CORRECTIVE_LEGS for k in corrective]
        if judged:
            ctx += 2.5 * sum(judged) / len(judged)
        else:
            ctx += 1.25
    else:
        ctx += 1.25
    fit["context"] = W["context"] * ctx / 5
    return {k: round(float(x), 2) for k, x in fit.items()}


def _legs(minor: list[Pivot], i0: int, i1: int) -> int:
    """How many lower-degree (minor) legs run between candles i0 and i1."""
    return sum(1 for x in minor if x.confirmed and i0 < x.i < i1) + 1


def candidates(piv: list[Pivot], degree: str, arr: dict, minor: list[Pivot]) -> list[Count]:
    """Every template that fits a count from one of the last ANCHORS confirmed pivots to the latest point, rule-checked
    and scored. Rule-broken candidates are kept (ok False) for the near-miss list."""
    if len(piv) < 3 or piv[-1].confirmed:
        return []
    confirmed = [k for k, x in enumerate(piv) if x.confirmed]
    out: list[Count] = []
    for a in confirmed[-S.ANCHORS:]:
        pts = piv[a:]
        m = len(pts) - 1
        s = 1 if pts[0].kind == "L" else -1
        p = [x.price for x in pts]
        if m in IMPULSE:
            checks, diagonal, cap = rules.impulse(p, s)
            c = Count("impulse", IMPULSE[m], "diagonal" if diagonal else "impulse", s, degree, pts, checks,
                      all(x["ok"] for x in checks), diagonal, cap)
            c.early = m == 3 and s * (p[3] - p[1]) <= 0
            out.append(c)
        if m in CORRECTION:
            checks, pattern, rare = rules.correction(p)
            out.append(Count("correction", CORRECTION[m], pattern, s, degree, pts, checks, all(x["ok"] for x in checks), rare))
        if m in TRIANGLE:
            checks = rules.triangle(p)
            out.append(Count("correction", TRIANGLE[m], "triangle", s, degree, pts, checks, all(x["ok"] for x in checks), True))
        if degree == "intermediate" and m in WXY and _legs(minor, pts[0].i, pts[1].i) in S.CORRECTIVE_LEGS:
            checks, cap = rules.double_three(p)
            out.append(Count("correction", WXY[m], "double_three", s, degree, pts, checks, all(x["ok"] for x in checks),
                             True, cap))
    for c in out:
        c.ratios = _measure(c)
        c.fit = _score(c, arr, minor)
        c.validity = round(sum(c.fit.values()) * (S.RARE_FACTOR if c.rare else 1.0), 2)
    return out


def implication(c: Count) -> int:
    """The move expected next: after the zone of a forming wave, or the direction of the wave now developing."""
    return {"W2": c.s, "W3": c.s, "W4": c.s, "W5": -c.s, "W5_DONE": -c.s, "B": c.s, "C": -c.s, "ABC_DONE": -c.s,
            "X": c.s, "Y": -c.s, "WXY_DONE": -c.s,
            "TRI_D": c.s, "TRI_E": -c.s, "TRI_DONE": -c.s}[c.setup]      # after e: the thrust, against wave a


def context(c: Count) -> int:
    """The larger trend the count implies (a triangle's thrust runs with it, against wave a)."""
    if c.family == "impulse":
        return -c.s if c.setup == "W5_DONE" else c.s
    return -c.s
