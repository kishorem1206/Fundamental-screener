"""W6: the chart patterns the Phase 8 engine did not have: triple top and bottom, bullish and bearish pennants, inverted
cup and handle, and a five-wave Elliott impulse. Same output as charts.py (`_pat`), same honesty rules: shapes that need
an eye are marked for manual confirmation, and nothing here is a forecast."""
from __future__ import annotations

import numpy as np

from app.technical.chart.patterns.charts import SEARCH, _pat, _status
from app.technical.opportunities import structure as st


def triples(d: st.Daily, hi, lo, a) -> list[dict]:
    """Three swing highs (lows) within 0.75 ATR of their average, 10–150 candles from first to last, with the swings
    between them at least 2.5 ATR deep."""
    out, n, c = [], len(d), d.close
    for top, piv in ((True, hi), (False, lo)):
        for (i1, p1), (i2, p2), (i3, p3) in zip(piv, piv[1:], piv[2:]):
            if i3 < n - SEARCH or not 10 <= i3 - i1 <= 150 or np.isnan(a[i3]):
                continue
            avg = (p1 + p2 + p3) / 3
            if max(abs(p - avg) for p in (p1, p2, p3)) > 0.75 * a[i3]:
                continue
            seg = d.low[i1:i3 + 1] if top else d.high[i1:i3 + 1]
            neck = float(seg.min() if top else seg.max())
            if abs(avg - neck) < 2.5 * a[i3]:
                continue
            m = int(np.argmin(seg) if top else np.argmax(seg)) + i1
            extreme = max(p1, p2, p3) + 0.75 * a[i3] if top else min(p1, p2, p3) - 0.75 * a[i3]
            status, at = _status(c, i3 + 1, extreme if top else neck, neck if top else extreme, bullish=not top)
            out.append(_pat("triple_top" if top else "triple_bottom", "Triple top" if top else "Triple bottom", "bearish" if top else "bullish",
                            [[i1, p1], [i2, p2], [i3, p3]], [[[i1, p1], [i2, p2], [i3, p3]]], status, at, "normal",
                            [f"Three {'peaks' if top else 'troughs'} within {max(abs(p - avg) for p in (p1, p2, p3)) / a[i3]:.2f} ATR of each other over {i3 - i1} candles",
                             "Confirmed only by a close through the neckline."], levels=[{"price": neck, "label": "Neckline", "from": m}]))
    return out


def pennants(d: st.Daily, a) -> list[dict]:
    """A pole of ≥ 5 ATR within 15 candles, then 5–25 candles whose highs fall and lows rise (a small symmetrical
    triangle) inside half the pole."""
    out, n = [], len(d)
    for bull in (True, False):
        seek = d.high[-30:] if bull else d.low[-30:]
        b = int(np.argmax(seek) if bull else np.argmin(seek)) + n - len(seek)
        k = n - 1 - b
        if not 5 <= k <= 25 or b < 15 or np.isnan(a[b]):
            continue
        base = d.low[b - 15:b] if bull else d.high[b - 15:b]
        s = int(np.argmin(base) if bull else np.argmax(base)) + b - 15
        pole = (d.high[b] - d.low[s]) if bull else (d.high[s] - d.low[b])
        if pole < 5 * a[b]:
            continue
        xs = np.arange(b, n)
        hs, ls = np.polyfit(xs, d.high[b:], 1)[0], np.polyfit(xs, d.low[b:], 1)[0]
        width = float(d.high[b:].max() - d.low[b:].min())
        if not (hs < 0 < ls) or width > 0.5 * pole:
            continue
        hi0, lo0 = float(d.high[b]), float(d.low[b])
        out.append(_pat("bull_pennant" if bull else "bear_pennant", "Bullish pennant" if bull else "Bearish pennant", "bullish" if bull else "bearish",
                        [[s, float(d.low[s] if bull else d.high[s])], [b, float(d.high[b] if bull else d.low[b])]],
                        [[[s, float(d.low[s] if bull else d.high[s])], [b, float(d.high[b] if bull else d.low[b])]],
                         [[b, hi0], [n - 1, hi0 + hs * k]], [[b, lo0], [n - 1, lo0 + ls * k]]],
                        "forming", None, "lower",
                        [f"Pole {pole / a[b]:.1f} ATR; {k} candles converging", "Confirmed by a close beyond the pennant in the pole's direction."], manual=True))
    return out


def inverted_cup(d: st.Daily, lo, a) -> list[dict]:
    """The cup and handle upside down: a left low, a rounded top 12–40% above it, a right low within 5%, then a handle
    that bounces less than half the cup's height."""
    n, c = len(d), d.close
    for il, pl in reversed([p for p in lo if p[0] >= n - SEARCH]):
        after = d.high[il + 1:]
        if len(after) < 25:
            continue
        it = int(np.argmax(after)) + il + 1
        top = float(d.high[it])
        height = (top - pl) / pl
        if not 0.12 <= height <= 0.40:
            continue
        right = d.low[it + 1:]
        if not len(right):
            continue
        ir = int(np.argmin(right)) + it + 1
        pr = float(d.low[ir])
        if not (0.95 * pl <= pr <= 1.05 * pl) or not 20 <= ir - il <= 250:
            continue
        third = top - (top - pl) / 3
        if np.mean(d.high[il:ir + 1] >= third) < 0.2:
            continue
        handle = d.high[ir + 1:]
        if not 3 <= len(handle) <= 30:
            continue
        hh = float(handle.max())
        if (hh - pr) > 0.5 * (top - pl) or hh > top - (top - pl) / 2:
            continue
        status, at = _status(c, ir + 1, top - (top - pl) / 2, pr, bullish=False)
        return [_pat("inverted_cup_handle", "Inverted cup and handle", "bearish", [[il, pl], [it, top], [ir, pr]],
                     [[[il, pl], [it, top], [ir, pr]], [[ir, pr], [n - 1, pr]]], status, at, "lower",
                     [f"Dome {height * 100:.0f}% high over {ir - il} candles; handle {len(handle)} candles", "Check the roundness by eye."], manual=True)]
    return []


def elliott(d: st.Daily, hi, lo, a) -> list[dict]:
    """A five-wave impulse in the last alternating swings: wave 2 stays above the start, wave 3 is not the shortest of
    1, 3 and 5, and wave 4 stays out of wave 1's range (the mirror for a falling impulse). Wave counts are subjective;
    this is one count, marked for manual confirmation."""
    piv = sorted([(i, p, "H") for i, p in hi] + [(i, p, "L") for i, p in lo])
    alt: list[tuple[int, float, str]] = []
    for x in piv:
        if alt and alt[-1][2] == x[2]:
            if (x[2] == "H" and x[1] > alt[-1][1]) or (x[2] == "L" and x[1] < alt[-1][1]):
                alt[-1] = x
            continue
        alt.append(x)
    n = len(d)
    for k in range(len(alt) - 6, -1, -1):
        w = alt[k:k + 6]
        if w[-1][0] < n - SEARCH:
            break
        p = [x[1] for x in w]
        up = w[0][2] == "L"
        s = 1 if up else -1
        w1, w3, w5 = s * (p[1] - p[0]), s * (p[3] - p[2]), s * (p[5] - p[4])
        if min(w1, w3, w5) <= 0:
            continue
        if s * (p[2] - p[0]) <= 0 or w3 < min(w1, w5) or s * (p[4] - p[1]) <= 0:
            continue
        return [_pat("elliott_impulse", "Elliott impulse (one count)", "bullish" if up else "bearish", [[i, v] for i, v, _ in w],
                     [[[i, v] for i, v, _ in w]], "forming", None, "lower",
                     ["Waves 0–5 from the latest alternating swings; wave 3 not the shortest, wave 4 clear of wave 1.",
                      "Elliott counts are subjective: other counts fit the same candles."], manual=True)]
    return []


def detect_more(d: st.Daily, hi, lo, a) -> list[dict]:
    return triples(d, hi, lo, a) + pennants(d, a) + inverted_cup(d, lo, a) + elliott(d, hi, lo, a)
