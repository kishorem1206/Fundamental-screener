"""Chart patterns (BRIEF §5.8) built on the screeners' existing structure code, not a separate engine:
  swing highs and lows   app/technical/opportunities/structure.py::pivots (confirmed; the last w candles hold none)
  resistance breakouts   structure.resistance (the Opportunity Dashboard's zone rule)
  range and swing breaks structure.breaks
  trendline breakouts    app/technical/trendlines/engine.read with the Trendline Pressure page's settings (1D and 1W)
Geometric patterns are rules over those pivots, measured in ATR (14) so they scale across stocks and timeframes.
Rules are deliberately strict and every detection carries a confidence; patterns that depend on shape (cup and handle,
rounding bottom, flags) are always marked "needs manual confirmation". No price targets are drawn.
"""
from __future__ import annotations

import numpy as np

from app.technical.opportunities import structure as st

SEARCH = 250        # candles searched back from the latest


def _atr(h: np.ndarray, l: np.ndarray, c: np.ndarray, n: int = 14) -> np.ndarray:
    prev = np.concatenate([[c[0]], c[:-1]])
    tr = np.maximum(h - l, np.maximum(abs(h - prev), abs(l - prev)))
    out = np.full(len(c), np.nan)
    if len(c) >= n:
        cs = np.cumsum(np.insert(tr, 0, 0.0))
        out[n - 1:] = (cs[n:] - cs[:-n]) / n
    return out


def _after(c: np.ndarray, start: int, above: float | None = None, below: float | None = None) -> int | None:
    for x in range(start, len(c)):
        if above is not None and c[x] > above:
            return x
        if below is not None and c[x] < below:
            return x
    return None


def _status(c: np.ndarray, start: int, up_level, down_level, bullish: bool) -> tuple[str, int | None]:
    """The first close beyond either level after `start`: the pattern's own direction confirms it, the other fails it."""
    lv = lambda f, x: f(x) if callable(f) else f
    for x in range(start, len(c)):
        if up_level is not None and c[x] > lv(up_level, x):
            return ("confirmed" if bullish else "failed"), x
        if down_level is not None and c[x] < lv(down_level, x):
            return ("failed" if bullish else "confirmed"), x
    return "forming", None


def _pat(kind, name, direction, points, lines, status, at, confidence, notes, manual=False, levels=None) -> dict:
    return {"id": kind, "name": name, "direction": direction, "points": points, "lines": lines, "levels": levels or [],
            "status": status, "status_at": at, "confidence": confidence, "notes": notes, "needs_manual_confirmation": manual}


def doubles(d: st.Daily, hi, lo, a) -> list[dict]:
    out, n, c = [], len(d), d.close
    for top, pivots in ((True, hi), (False, lo)):
        for (i1, p1), (i2, p2) in zip(pivots, pivots[1:]):
            if i2 < n - SEARCH or not (10 <= i2 - i1 <= 120) or np.isnan(a[i2]):
                continue
            tol = 0.75 * a[i2]
            if abs(p2 - p1) > tol:
                continue
            seg = d.low[i1:i2 + 1] if top else d.high[i1:i2 + 1]
            m = int(np.argmin(seg) if top else np.argmax(seg)) + i1
            neck = float(seg.min() if top else seg.max())
            depth = (min(p1, p2) - neck) if top else (neck - max(p1, p2))
            if depth < 2.5 * a[i2]:
                continue
            # the swing must not have been exceeded between the two peaks
            between = d.high[i1 + 1:i2] if top else d.low[i1 + 1:i2]
            if len(between) and ((between.max() > max(p1, p2) + 0.1 * a[i2]) if top else (between.min() < min(p1, p2) - 0.1 * a[i2])):
                continue
            extreme = max(p1, p2) + tol if top else min(p1, p2) - tol
            status, at = _status(c, i2 + 1, extreme if top else neck, neck if top else extreme, bullish=not top)
            name = "Double top" if top else "Double bottom"
            out.append(_pat("double_top" if top else "double_bottom", name, "bearish" if top else "bullish",
                            [[i1, p1], [m, neck], [i2, p2]], [[[i1, p1], [m, neck], [i2, p2]]], status, at,
                            "normal", [f"{'Peaks' if top else 'Troughs'} {abs(p2 / p1 - 1) * 100:.1f}% apart, {i2 - i1} candles apart; depth {depth / a[i2]:.1f} ATR",
                                       "Confirmed only by a close through the neckline (the extreme between the two swings)."],
                            levels=[{"price": neck, "label": "Neckline", "from": m}]))
    return out


def head_shoulders(d: st.Daily, hi, lo, a) -> list[dict]:
    out, n, c = [], len(d), d.close
    for inverse, pivots in ((False, hi), (True, lo)):
        for (l_, pl), (m_, pm), (r_, pr) in zip(pivots, pivots[1:], pivots[2:]):
            if r_ < n - SEARCH or np.isnan(a[r_]) or r_ - l_ > 200 or m_ - l_ < 5 or r_ - m_ < 5:
                continue
            A = a[r_]
            head_out = (pm - max(pl, pr)) if not inverse else (min(pl, pr) - pm)
            if head_out < 0.5 * A or abs(pl - pr) > 1.5 * A:
                continue
            seg1 = d.low[l_:m_ + 1] if not inverse else d.high[l_:m_ + 1]
            seg2 = d.low[m_:r_ + 1] if not inverse else d.high[m_:r_ + 1]
            t1 = int(np.argmin(seg1) if not inverse else np.argmax(seg1)) + l_
            t2 = int(np.argmin(seg2) if not inverse else np.argmax(seg2)) + m_
            v1, v2 = (d.low[t1], d.low[t2]) if not inverse else (d.high[t1], d.high[t2])
            if t2 == t1:
                continue
            slope = (v2 - v1) / (t2 - t1)
            neck = lambda x, v1=v1, t1=t1, slope=slope: float(v1 + slope * (x - t1))
            shoulder_height = (min(pl, pr) - max(v1, v2)) if not inverse else (min(v1, v2) - max(pl, pr))
            if shoulder_height < 1.5 * A:
                continue
            extreme = pm if not inverse else pm
            if not inverse:
                status, at = _status(c, r_ + 1, extreme, neck, bullish=False)
            else:
                status, at = _status(c, r_ + 1, neck, extreme, bullish=True)
            end = at if at is not None else n - 1
            out.append(_pat("inverse_head_shoulders" if inverse else "head_shoulders", "Inverse head and shoulders" if inverse else "Head and shoulders",
                            "bullish" if inverse else "bearish", [[l_, pl], [t1, float(v1)], [m_, pm], [t2, float(v2)], [r_, pr]],
                            [[[l_, pl], [t1, float(v1)], [m_, pm], [t2, float(v2)], [r_, pr]], [[t1, float(v1)], [end, neck(end)]]],
                            status, at, "normal",
                            [f"Head clears the shoulders by {head_out / A:.1f} ATR; shoulders {abs(pl - pr) / A:.1f} ATR apart",
                             "Confirmed only by a close through the neckline (the line through the two troughs)."]))
    return out


def _fit(pts: list[tuple[int, float]]) -> tuple[float, float, float]:
    x = np.array([p[0] for p in pts], float)
    y = np.array([p[1] for p in pts], float)
    if len(pts) == 2:
        s = (y[1] - y[0]) / (x[1] - x[0])
        return float(s), float(y[0] - s * x[0]), 0.0
    s, b = np.polyfit(x, y, 1)
    return float(s), float(b), float(np.abs(y - (s * x + b)).max())


def converging(d: st.Daily, hi, lo, a) -> list[dict]:
    """Triangles, wedges and rectangles from the latest 2–4 swing highs and lows within the last 120 candles."""
    n, c = len(d), d.close
    A = a[-1]
    if np.isnan(A) or A <= 0:
        return []
    recent_hi = [p for p in hi if p[0] >= n - 120]
    recent_lo = [p for p in lo if p[0] >= n - 120]
    best = None
    for kh in (4, 3, 2):
        for kl in (4, 3, 2):
            if len(recent_hi) < kh or len(recent_lo) < kl:
                continue
            H, L = recent_hi[-kh:], recent_lo[-kl:]
            start, last_pivot = min(H[0][0], L[0][0]), max(H[-1][0], L[-1][0])
            if last_pivot - start < 15:
                continue
            sh, bh, eh = _fit(H)
            sl, bl, el = _fit(L)
            if eh > 0.6 * A or el > 0.6 * A:
                continue
            up = lambda x, sh=sh, bh=bh: sh * x + bh
            dn = lambda x, sl=sl, bl=bl: sl * x + bl
            xs = np.arange(start, last_pivot + 1)
            if np.mean(c[xs] > up(xs) + 0.3 * A) > 0.1 or np.mean(c[xs] < dn(xs) - 0.3 * A) > 0.1:
                continue
            w0, w1 = up(start) - dn(start), up(last_pivot) - dn(last_pivot)
            if w0 <= 0 or w1 <= 0:
                continue
            best = (kh + kl, H, L, sh, sl, up, dn, start, last_pivot, w0, w1)
            break
        if best:
            break
    if not best:
        return []
    _, H, L, sh, sl, up, dn, start, last_pivot, w0, w1 = best
    flat = 0.02 * A          # ATR per candle
    sH, sL = sh, sl
    conv = w1 < 0.8 * w0
    kind = None
    if abs(sH) <= flat and sL > flat:
        kind = ("ascending_triangle", "Ascending triangle", "bullish")
    elif sH < -flat and abs(sL) <= flat:
        kind = ("descending_triangle", "Descending triangle", "bearish")
    elif sH < -flat and sL > flat:
        kind = ("symmetrical_triangle", "Symmetrical triangle", "neutral")
    elif sH > flat and sL > flat and conv and sL > sH:
        kind = ("rising_wedge", "Rising wedge", "bearish")
    elif sH < -flat and sL < -flat and conv and sH < sL:
        kind = ("falling_wedge", "Falling wedge", "bullish")
    elif abs(sH) <= flat and abs(sL) <= flat and w1 >= 2 * A:
        kind = ("rectangle", "Rectangle", "neutral")
    if not kind:
        return []
    bullish = kind[2] != "bearish"
    status, at = _status(c, last_pivot + 1, up, dn, bullish=bullish)
    if kind[2] == "neutral" and at is not None:
        status = "broke up" if c[at] > up(at) else "broke down"
    end = at if at is not None else n - 1
    touches = len(H) + len(L)
    return [_pat(kind[0], kind[1], kind[2], [[i, p] for i, p in H] + [[i, p] for i, p in L],
                 [[[start, float(up(start))], [end, float(up(end))]], [[start, float(dn(start))], [end, float(dn(end))]]],
                 status, at, "normal" if touches >= 5 else "lower",
                 [f"{len(H)} swing highs and {len(L)} swing lows fitted within 0.6 ATR; upper slope {sH / A:+.3f}, lower slope {sL / A:+.3f} ATR per candle",
                  "A pattern with only two touches on a side is a weaker fit." if touches < 5 else "Touches on both sides."],
                 manual=touches < 5)]


def flags(d: st.Daily, a) -> list[dict]:
    """A pole of ≥ 5 ATR within 15 candles, then 4–25 candles drifting against it, retracing ≤ half the pole."""
    out, n, c = [], len(d), d.close
    for bull in (True, False):
        seek = d.high[-30:] if bull else d.low[-30:]
        b = int(np.argmax(seek) if bull else np.argmin(seek)) + n - len(seek)
        flag_len = n - 1 - b
        if not 4 <= flag_len <= 25 or b < 15 or np.isnan(a[b]):
            continue
        base_seg = d.low[b - 15:b] if bull else d.high[b - 15:b]
        s = int(np.argmin(base_seg) if bull else np.argmax(base_seg)) + b - 15
        pole = (d.high[b] - d.low[s]) if bull else (d.high[s] - d.low[b])
        if pole < 5 * a[b]:
            continue
        fl_lo, fl_hi = float(d.low[b + 1:].min()), float(d.high[b + 1:].max())
        retrace = (d.high[b] - fl_lo) if bull else (fl_hi - d.low[b])
        if retrace > 0.5 * pole or (fl_hi - fl_lo) > 0.6 * pole:
            continue
        xs = np.arange(b + 1, n)
        slope = float(np.polyfit(xs, c[b + 1:], 1)[0]) if len(xs) >= 2 else 0.0
        if (bull and slope > 0.05 * a[b]) or (not bull and slope < -0.05 * a[b]):
            continue
        out.append(_pat("bull_flag" if bull else "bear_flag", "Bull flag" if bull else "Bear flag", "bullish" if bull else "bearish",
                        [[s, float(d.low[s] if bull else d.high[s])], [b, float(d.high[b] if bull else d.low[b])]],
                        [[[s, float(d.low[s] if bull else d.high[s])], [b, float(d.high[b] if bull else d.low[b])]],
                         [[b, fl_hi], [n - 1, fl_hi]], [[b, fl_lo], [n - 1, fl_lo]]],
                        "forming", None, "lower",
                        [f"Pole {pole / a[b]:.1f} ATR in {b - s} candles; flag {flag_len} candles retracing {retrace / pole * 100:.0f}% of it",
                         "Confirmed by a close beyond the flag's range in the pole's direction."], manual=True))
    return out


def cup_handle(d: st.Daily, hi, a) -> list[dict]:
    """Left lip (a swing high), a rounded base 12–40% deep over 20–250 candles, a right lip within 5% of the left, then a
    handle of 3–30 candles that pulls back less than half the cup's depth and stays in the upper half."""
    n, c = len(d), d.close
    for il, pl in reversed([p for p in hi if p[0] >= n - SEARCH]):
        after = d.low[il + 1:]
        if len(after) < 25:
            continue
        ib = int(np.argmin(after)) + il + 1
        bottom = float(d.low[ib])
        depth = (pl - bottom) / pl
        if not 0.12 <= depth <= 0.40:
            continue
        right = d.high[ib + 1:]
        if not len(right):
            continue
        ir = int(np.argmax(right)) + ib + 1
        pr = float(d.high[ir])
        if not (0.95 * pl <= pr <= 1.05 * pl) or not 20 <= ir - il <= 250:
            continue
        third = bottom + (pl - bottom) / 3
        if np.mean(d.low[il:ir + 1] <= third) < 0.2:      # a V, not a U
            continue
        handle = d.low[ir + 1:]
        if not 3 <= len(handle) <= 30:
            continue
        hl = float(handle.min())
        if (pr - hl) > 0.5 * (pl - bottom) or hl < bottom + (pl - bottom) / 2:
            continue
        status, at = _status(c, ir + 1, pr, bottom + (pl - bottom) / 2, bullish=True)
        return [_pat("cup_handle", "Cup and handle", "bullish", [[il, pl], [ib, bottom], [ir, pr]],
                     [[[il, pl], [ib, bottom], [ir, pr]], [[ir, pr], [n - 1, pr]]], status, at, "lower",
                     [f"Cup {depth * 100:.0f}% deep over {ir - il} candles; handle {len(handle)} candles",
                      "The cup's roundness is judged only roughly (time spent in its lower third); check the shape by eye."], manual=True)]
    return []


def rounding_bottom(d: st.Daily, a) -> list[dict]:
    n, c = len(d), d.close
    for span in (200, 120, 60):
        if n < span:
            continue
        y = c[-span:]
        x = np.linspace(0, 1, span)
        coef = np.polyfit(x, y, 2)
        if coef[0] <= 0:
            continue
        fit = np.polyval(coef, x)
        r2 = 1 - float(((y - fit) ** 2).sum()) / float(((y - y.mean()) ** 2).sum() or 1)
        vx = -coef[1] / (2 * coef[0])
        bottom = float(np.polyval(coef, vx))
        depth = min(y[0], y[-1]) - bottom
        if r2 < 0.8 or not 0.3 <= vx <= 0.7 or np.isnan(a[-1]) or depth < 4 * a[-1]:
            continue
        idx = list(range(n - span, n, max(1, span // 20))) + [n - 1]
        return [_pat("rounding_bottom", "Rounding bottom", "bullish", [], [[[i, float(np.polyval(coef, (i - (n - span)) / (span - 1)))] for i in idx]],
                     "forming", None, "lower", [f"Closes over the last {span} candles fit a bowl with R² {r2:.2f}; depth {depth / a[-1]:.1f} ATR"],
                     manual=True)]
    return []


def support_resistance(d: st.Daily, hi, a) -> list[dict]:
    out = []
    z = st.resistance(d, hi, a)
    if z and z.get("broken_ago") is not None:
        i = len(d) - 1 - z["broken_ago"]
        out.append(_pat("resistance_breakout", "Resistance breakout", "bullish", [[i, float(d.close[i])]], [], z["state"], i, "normal",
                        [f"A resistance zone at {z['top']} touched {z['touches']} times was closed above {z['broken_ago']} candles ago "
                         f"(the Opportunity Dashboard's zone rule); state: {z['state']}."],
                        levels=[{"price": z["top"], "label": "Resistance zone", "from": max(0, i - (z.get('age_sessions') or 0))}]))
    elif z:
        out.append(_pat("resistance", "Resistance zone", "neutral", [], [], z["state"], None, "normal",
                        [f"Nearest resistance zone above at {z['top']} ({z['touches']} touches); {z['dist_pct']}% away."],
                        levels=[{"price": z["top"], "label": "Resistance zone", "from": len(d) - 1 - (z.get('age_sessions') or 0)}]))
    br = st.breaks(d, hi)
    for key, name in (("range", "20-candle range breakout"), ("swing", "Swing-high breakout")):
        ago = br.get(f"{key}_break_ago")
        if ago is not None:
            i = len(d) - 1 - ago
            lvl = br.get(f"{key}_level")
            vol = br.get(f"{key}_break_volume")
            out.append(_pat(f"{key}_breakout", name, "bullish", [[i, float(d.close[i])]], [], "confirmed" if d.close[-1] > lvl else "failed", i, "normal",
                            [f"First close above {lvl} {ago} candles ago" + (f" on {vol}× the 20-candle volume" if vol else "")],
                            levels=[{"price": lvl, "label": name, "from": max(0, i - 20)}]))
    return out


def support_breakdown(d: st.Daily, lo, a) -> list[dict]:
    """The mirror of the resistance zone rule for supports: swing lows within 1.5% of each other (≥ 2 touches, latest in
    the last 120 candles) closed below in the last 25 candles."""
    n = len(d)
    recent = [(i, p) for i, p in lo if i >= n - 250]
    used, zones = set(), []
    for i, p in sorted(recent, key=lambda x: x[1]):
        if i in used:
            continue
        members = [(j, x) for j, x in recent if j not in used and abs(x / p - 1) * 100 <= st.ZONE_TOL]
        if len(members) < 2:
            continue
        used.update(j for j, _ in members)
        last = max(j for j, _ in members)
        if last >= n - st.ZONE_RECENT:
            zones.append((min(x for _, x in members), len(members), last))
    for floor, touches, last in sorted(zones, key=lambda z: -z[2]):
        x = _after(d.close, last + 1, below=floor * 0.995)
        if x is not None and x >= n - st.RETEST_WINDOW:
            state = "recovered" if d.close[-1] > floor * 1.01 else "confirmed"
            return [_pat("support_breakdown", "Support breakdown", "bearish", [[x, float(d.close[x])]], [], state, x, "normal",
                         [f"A support zone at {floor:.2f} touched {touches} times was closed below {n - 1 - x} candles ago."],
                         levels=[{"price": floor, "label": "Support zone", "from": max(0, last - 60)}])]
    return []


def trendline(dates: list[str], d: st.Daily, tf: str, cfgs: dict) -> list[dict]:
    if tf not in cfgs:
        return []
    from app.technical.trendlines import engine
    cfg = cfgs[tf]
    b = engine.Bars(dates, d.open, d.high, d.low, d.close, d.volume)
    r = engine.read(b, cfg)
    if not r:
        return []
    line = r["line"]
    e = len(d) - 1
    end = line.get("end") if line.get("end") is not None else e
    status = r["status"]
    names = {"PRE_BREAKOUT": "pre-breakout", "DEVELOPING": "developing", "EARLY": "early formation", "BREAKING_OUT": "breaking out",
             "CONFIRMED": "breakout confirmed", "FAILED": "failed breakout", "EXTENDED": "extended", "INVALIDATED": "invalidated"}
    broke = status in ("BREAKING_OUT", "CONFIRMED", "FAILED", "EXTENDED")
    return [_pat("trendline_breakout" if broke else "trendline", "Trendline breakout" if broke else "Falling trendline",
                 "bullish" if broke else "neutral", [[line["a"], line["pa"]], [line["b"], line["pb"]]],
                 [[[line["a"], line["pa"]], [int(end), float(engine.line_value(line, int(end)))]]],
                 names.get(status, status.lower()), int(line["end"]) if broke and line.get("end") is not None else None, "normal",
                 [f"The Trendline Pressure page's active falling line on {tf} (from {dates[line['a']]}); status: {names.get(status, status)}; "
                  f"the close is {abs(r['distance']):.1f}% {'above' if r['distance'] < 0 else 'below'} the line."])]


def _more(d, hi, lo, a, tf: str = "1D") -> list[dict]:
    from app.technical.chart.patterns.charts_more import detect_more     # W6: triples, pennants, inverted cup, Elliott
    return detect_more(d, hi, lo, a, tf)


def detect(dates: list[str], o, h, l, c, v, tf: str, trend_cfgs: dict | None = None) -> list[dict]:
    """All chart patterns on completed candles. Point indices refer to these arrays."""
    d = st.Daily(dates, o, h, l, c, v)
    if len(d) < 60:
        return []
    w = 3 if tf in ("1W", "1M") else st.PIVOT
    hi, lo = st.pivots(d, w)
    a = _atr(h, l, c)
    found = []
    for fn in (lambda: doubles(d, hi, lo, a), lambda: head_shoulders(d, hi, lo, a), lambda: converging(d, hi, lo, a), lambda: flags(d, a),
               lambda: cup_handle(d, hi, a), lambda: rounding_bottom(d, a), lambda: support_resistance(d, hi, a),
               lambda: support_breakdown(d, lo, a), lambda: trendline(dates, d, tf, trend_cfgs or {}),
               lambda: _more(d, hi, lo, a, tf)):
        try:
            found += fn()
        except Exception as exc:  # noqa: BLE001 — one rule's failure must not hide the others
            found.append({"id": "error", "name": "error", "notes": [str(exc)[:200]]})
    # keep the two most recent of each kind
    by: dict[str, list] = {}
    for p in found:
        by.setdefault(p["id"], []).append(p)
    keep = []
    for kind, ps in by.items():
        ps.sort(key=lambda p: max((pt[0] for pt in p.get("points") or [[0]]), default=0))
        keep += ps[-2:]
    return keep
