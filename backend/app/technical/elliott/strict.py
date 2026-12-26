"""Conservative, one-child-degree Elliott profile. No guideline scores in this module.

Only contiguous confirmed swings are evidence. All legs must resolve on the
same finer zigzag, including both boundaries. Leaves are observed swings,
not claims about subdivisions below the available resolution.
"""
from dataclasses import dataclass
from math import isclose

import numpy as np

from ..elliott_profile import CURRENT, VERSION
from .swings import Pivot, thresholds, zigzag

LABELS = "012345ABC"


class Rejected(ValueError):
    """A candidate lacks a required observation or violates a mandatory rule."""


@dataclass
class Evidence:
    degree: str
    points: list[Pivot]
    pattern: str
    rules: list[dict]
    segments: list[dict]
    review: list[str]


def point(x, dates, label):
    return dict(i=x.i, date=dates[x.i], price=x.price, kind=x.kind, label=label,
                confirmed=True, known=x.known, confirmed_at=dates[x.known])


def geometry(prices, review):
    """Impulse or prefix, in actual (positive) prices. Return auditable checks."""
    sign = 1 if prices[1] > prices[0] else -1
    q = [sign * x for x in prices]
    checks = []

    def require(name, ok, detail):
        if not ok:
            raise Rejected(f"{name}: {detail}")
        checks.append(dict(rule=name, ok=True, detail=detail))

    require("Wave 1 advances", q[1] > q[0], f"{prices[0]} → {prices[1]}")
    require("Wave 2 stays inside Wave 1", q[0] < q[2] < q[1], str(prices[:3]))
    if len(q) >= 4:
        require("Wave 3 exceeds Wave 1", q[3] > q[1], f"{prices[3]} vs {prices[1]}")
    if len(q) >= 5:
        require("Wave 4 clears Wave 1", q[1] < q[4] < q[3], f"{prices[4]} vs {prices[1]}")
    if len(q) == 6:
        require("Wave 5 exceeds Wave 3", q[5] > q[3], f"{prices[5]} vs {prices[3]}")
        lengths = [q[i] - q[i-1] for i in (1, 3, 5)]
        percent = [100 * length / prices[i] for length, i in zip(lengths, (0, 2, 4))]
        detail = f"1, 3, 5 travel {[round(x, 6) for x in lengths]}, percentages {[round(x, 4) for x in percent]}"
        margins = [v[1] - min(v[0], v[2]) for v in (lengths, percent)]
        if any(isclose(x, 0, abs_tol=1e-9) for x in margins) or min(margins) < 0 < max(margins):
            review.append("Wave 3 shortest comparison tied or inconsistent. " + detail)
        else:
            require("Wave 3 is not shortest", min(margins) > 0, detail)
    return checks


def correction(p, flat=False):
    """Oriented A, B, C. Regular flats use a 90% B threshold. No running flats."""
    start, a, b, c = p
    sign = 1 if a > start else -1
    if sign * (c - a) <= 0 or a == start:
        raise Rejected("C must pass A")
    retrace = (a - b) / (a - start)
    if flat:
        if retrace < .90:
            raise Rejected("Flat B retraced less than 90%")
        return "flat_expanded" if retrace > 1 else "flat_regular"
    if not 0 < retrace < 1:
        raise Rejected("Zigzag B must stay inside A")
    return "zigzag"


def validate_path(points, arr, dates):
    """Require exact, alternating wick anchors and no skipped extreme, including boundary candles."""
    h, l = arr["h"], arr["l"]
    for x in points:
        if x.known is None or not 0 <= x.i < x.known < len(dates):
            raise Rejected("Missing reversal confirmation")
        if x.price != (h if x.kind == "H" else l)[x.i]:
            raise Rejected(f"Off-wick anchor at {dates[x.i]}")
    for a, b in zip(points, points[1:]):
        if a.i >= b.i or a.kind == b.kind or a.known > b.i:
            raise Rejected("Unordered or overlapping pivots")
        low, high = (a, b) if a.kind == "L" else (b, a)
        span = slice(a.i, b.i + 1)
        bad = np.flatnonzero((l[span] < low.price) | (h[span] > high.price))
        if high.price <= low.price or len(bad):
            at = a.i + int(bad[0]) if len(bad) else a.i
            raise Rejected(f"Wick outside {low.price}–{high.price} at {dates[at]}")


def validate(points, children, degree, arr, dates):
    """Validate a prefix, a completed five or a continuous eight-leg cycle."""
    validate_path(points, arr, dates)
    prices = [x.price for x in points]
    review, segments = [], []
    rules = geometry(prices[:6], review)
    expected = [5, 3, 5, 3, 5]
    pattern = "impulse"
    if len(points) == 9:
        a_size = sum(points[5].i < x.i < points[6].i for x in children) + 1
        pattern = correction(prices[5:], flat=a_size == 3)
        expected += [3 if pattern.startswith("flat") else 5, 3, 5]
        rules.append(dict(rule=pattern.replace("_", " "), ok=True, detail=f"5, A, B, C at {prices[5:]}"))
    for k, (a, b) in enumerate(zip(points, points[1:])):
        label = LABELS[k+1]
        sub = [x for x in children if a.i <= x.i <= b.i]
        size = expected[k]
        if len(sub) != size + 1 or any((x.i, x.kind, x.price) != (y.i, y.kind, y.price)
                                      for x, y in ((a, sub[0]), (b, sub[-1]))):
            raise Rejected(f"Wave {label} lacks {size} aligned child swings")
        validate_path(sub, arr, dates)
        values = [x.price for x in sub]
        if size == 5:
            child_rules = geometry(values, review)
            names = ("0", "i", "ii", "iii", "iv", "v")
        else:
            correction(values)
            child_rules = [dict(rule="Simple corrective three", ok=True, detail=f"B inside A and C beyond A at {values}")]
            names = "0abc"
        rules.append(dict(rule=f"Wave {label} · {size} child swings", ok=True, detail=f"{dates[a.i]} → {dates[b.i]} at {values}"))
        segments.append(dict(label=label, children=[point(x, dates, name) for x, name in zip(sub, names)], rules=child_rules))
    return Evidence(degree, points, pattern, rules, segments, review)


def select(sw, cfg, o, arr, dates):
    h, l, c = arr["h"], arr["l"], arr["c"]
    fine = zigzag(o, h, l, c, thresholds(h, l, c, cfg.minor / 2, cfg.floor_pct / 2, sw["atr"]), 1)
    verified, watch, failures = {}, [], []
    for degree, children in (("intermediate", sw["minor"]), ("minor", fine)):
        piv = [x for x in sw[degree] if x.confirmed]
        for n in (9, 6, 5, 4, 3):
            if len(piv) < n:
                continue
            pts = piv[-n:]
            end = pts[-1]
            tail = h[end.i+1:] if end.kind == "H" else l[end.i+1:]
            if np.any(tail > end.price if end.kind == "H" else tail < end.price):
                failures.append(f"{degree} terminal pivot breached")
                break
            try:
                ev = validate(pts, children, degree, arr, dates)
            except Rejected as exc:
                failures.append(f"{degree} {LABELS[n-1]} · {exc}")
                continue
            if n >= 6:
                verified[tuple(x.i for x in pts)] = ev
            elif not ev.review:
                sign = 1 if pts[0].kind == "L" else -1
                if n == 4:  # a developing fourth must already respect Wave 1
                    adverse = l[end.i+1:].min() if sign > 0 else h[end.i+1:].max()
                    if sign * (adverse - pts[1].price) <= 0:
                        continue
                if n == 5:
                    one = abs(pts[1].price - pts[0].price)
                    three = abs(pts[3].price - pts[2].price)
                    five = sign * (sw[degree][-1].price - end.price)
                    if three < min(one, five):
                        continue
                watch.append(f"{degree} waves 1–{n-1} verified. Wave {n} pending confirmation and subdivision.")
                break
    if len(verified) > 1:
        return None, "REVIEW", "Competing verified paths: " + " / ".join(
            f"{x.degree} {x.pattern} from {dates[x.points[0].i]}" for x in verified.values())
    if verified:
        ev = next(iter(verified.values()))
        if ev.review:
            return None, "REVIEW", " ".join(ev.review)
        return ev, "OK", None
    if watch:
        return None, "DEVELOPING", " ".join(watch)
    return None, "NO_COUNT", " | ".join(failures) or "Too few confirmed pivots"
