"""Falling resistance lines and their lifecycle, and the setup around the active one. Pure
functions over one stock's bars.

`structure` builds every candidate line once and walks forward through time choosing which
is active, using only what was known on each date. A line's life is a fact of the bars up to
its end, so `read(bars, cfg, upto)` gives the same answer with or without later bars, and a
past date can be replayed without hindsight.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import numpy as np

from app.fundamental.calculations.scoring import _score_metric

_PROXIMITY = [(-8, 25), (-3, 60), (0, 100), (2, 100), (5, 80), (8, 50), (15, 20), (30, 5)]
_DRY_UP = [(0.5, 100), (0.7, 85), (0.9, 60), (1.1, 35), (1.4, 10)]
_RS = [(-25, 5), (-10, 30), (0, 50), (10, 75), (25, 95)]
_ATR_FALL = [(0.6, 100), (0.8, 80), (1.0, 50), (1.2, 25), (1.5, 5)]
_RANGE_SHARE = [(0.25, 100), (0.4, 80), (0.6, 50), (0.8, 25), (1.0, 5)]
_BAND_RANK = [(10, 100), (25, 80), (50, 50), (75, 25), (100, 5)]
_FLOW = [(-0.3, 5), (-0.1, 30), (0, 50), (0.1, 70), (0.3, 95)]
_UP_DOWN = [(0.6, 10), (0.9, 35), (1.0, 50), (1.2, 70), (1.6, 95)]


@dataclass
class Bars:
    dates: list[str]
    open: np.ndarray
    high: np.ndarray
    low: np.ndarray
    close: np.ndarray
    volume: np.ndarray
    unfinished: bool = False    # the last bar is a week still trading: its close confirms nothing

    def __len__(self) -> int:
        return len(self.close)


def from_ohlcv(bars, timeframe: str = "1D") -> Bars:
    """A weekly bar carries its last trading day, so one ending before Friday may still be open."""
    a = lambda f: np.array([getattr(b, f) for b in bars], float)
    dates = [b.date for b in bars]
    return Bars(dates, a("open"), a("high"), a("low"), a("close"), a("volume"), timeframe == "1W" and bool(dates) and date.fromisoformat(dates[-1]).weekday() < 4)


def atr(b: Bars, n: int = 14) -> np.ndarray:
    prev = np.concatenate(([b.close[0]], b.close[:-1]))
    true_range = np.maximum.reduce([b.high - b.low, np.abs(b.high - prev), np.abs(b.low - prev)])
    out = np.full(len(b), np.nan)
    for i in range(n - 1, len(b)):
        out[i] = true_range[i - n + 1:i + 1].mean()
    return out


def _mean(a: np.ndarray, end: int, n: int) -> float | None:
    """Average of the `n` bars ending at `end`, included."""
    return float(a[end - n + 1:end + 1].mean()) if end - n + 1 >= 0 else None


def pivot_highs(b: Bars, ranges: np.ndarray, cfg: dict) -> list[tuple[int, float, int]]:
    """(bar, high, the bar it became known) for swing highs. Known means the bars to its right
    have printed and price has fallen far enough from it to count as a real swing."""
    left, right, n = cfg["pivot_left"], cfg["pivot_right"], len(b)
    found = []
    for i in range(left, n - right):
        h = b.high[i]
        if np.isnan(ranges[i]) or h <= b.high[i - left:i].max() or h < b.high[i + 1:i + right + 1].max():
            continue
        need = h - cfg["min_prominence_atr"] * ranges[i]
        if b.low[max(0, i - 30):i + 1].min() > need:
            continue
        fell = np.nonzero(b.low[i:min(n - 1, i + 30) + 1] <= need)[0]
        if len(fell):
            found.append((i, float(h), max(i + right, i + int(fell[0]))))
    return found


def pivot_lows(b: Bars, cfg: dict, upto: int) -> list[tuple[int, float]]:
    left, right = cfg["pivot_left"], cfg["pivot_right"]
    return [(i, float(b.low[i])) for i in range(left, upto - right + 1)
            if b.low[i] < b.low[i - left:i].min() and b.low[i] <= b.low[i + 1:i + right + 1].min()]


def first_break(b: Bars, value, start: int, upto: int, cfg: dict | None = None, ctx: dict | None = None) -> tuple[int | None, list[int]]:
    """(the bar the line broke, highs above it before that). Only closes break a line: a wick
    never does. `cfg` adds the page's optional rules: clearing it by some ATRs, on volume, on
    more than one close in a row."""
    if upto < start:
        return None, []
    t = np.arange(start, upto + 1)
    line = value(t) * (1 + 1e-9)    # a high exactly on the line is a touch, not a poke
    above = b.close[t] > line
    closes = 1
    if cfg:
        if cfg["break_atr"]:
            above = above & (b.close[t] > line + cfg["break_atr"] * np.nan_to_num(ctx["ranges"][t]))
        if cfg["require_volume"]:
            above = above & (b.volume[t] >= cfg["breakout_volume"] * ctx["volume_avg"][t])
        closes = int(cfg["confirm_closes"])
    hits = np.nonzero(above)[0] if closes == 1 else np.nonzero(np.convolve(above, np.ones(closes), "valid") == closes)[0] + closes - 1
    stop = int(hits[0]) if len(hits) else len(t)
    return (int(t[stop]) if len(hits) else None), [int(x) for x in t[:stop][b.high[t[:stop]] > line[:stop]]]


def _score(rows: dict, count: int) -> dict:
    """Six parts adding to 100, led by how significant the starting high is, so a line
    that only fits the latest small consolidation cannot outrank the main structure."""
    parts = {"start": rows["start_share"] * 30, "touches": 8 if count == 2 else 15 if count == 3 else 20, "rejection": min(rows["rejection_atr"] / 3.0, 1.0) * 15,
             "span": min(rows["span_share"], 1.0) * 15, "fit": max(0.0, 1 - rows["miss_atr"] / 0.25) * 10, "recency": rows["recency"] * 10}
    return {"score": round(sum(parts.values()), 1), "parts": {k: round(v, 1) for k, v in parts.items()}}


def _ends(b: Bars, line: dict, cfg: dict, ctx: dict, last: int) -> None:
    """Fill in how the line's life ends, if it has. Each test reads only bars up to that end."""
    a, slope, pa, ib = line["a"], line["slope"], line["pa"], line["b"]
    value = lambda t: pa + slope * (t - a)
    brk, wicks = first_break(b, value, ib + 1, last, cfg, ctx)
    ending = [(brk, "BREAK")] if brk is not None else []
    line["wicks"], cut = wicks, brk if brk is not None else len(b) - 1
    # a touch past a wick would mean the line cuts that candle
    until = wicks[0] - 1 if wicks else cut
    tol, touches = cfg["touch_tolerance_atr"], []
    for i, h, known in line["pivots"]:
        if a <= i <= until and -1e-9 <= value(i) - h <= tol * ctx["ranges"][i]:
            if touches and i - touches[-1][0] < cfg["min_separation"]:
                if i != ib:
                    continue
                touches.pop()
            touches.append((i, h, known))
    line["all_touches"] = touches
    t = np.arange(ib + 1, cut + 1)
    far = t[(value(t) - b.close[t]) / b.close[t] * 100 > cfg["retire_distance_pct"]]
    if len(far):
        ending.append((int(far[0]), "FAR"))
    seen = ib                                         # the gap between its own two highs is what makes a long line
    for i, _, known in touches:
        if i > ib:
            if known - seen > cfg["max_stale"]:
                break
            seen = i
    if seen + cfg["max_stale"] <= len(b) - 1:
        ending.append((seen + cfg["max_stale"], "STALE"))
    line["end"], line["ended_by"] = min(ending) if ending else (None, None)


def candidates(b: Bars, ranges: np.ndarray, cfg: dict, known: list, ctx: dict) -> list[dict]:
    """Every pair of swing highs, the later one lower, with no high above the line between them.
    Looking along the highs from a start, only the ones that beat every earlier slope qualify,
    so this is a short list without testing every pair: major high to A, B and C, A to B, B to C."""
    n, lines, last = len(b), [], len(b) - 2 if b.unfinished else len(b) - 1
    for p, (ia, pa, ka) in enumerate(known):
        end = min(n - 1, ia + cfg["lookback"])
        later = np.arange(ia + 1, end + 1)
        if not len(later):
            continue
        slopes = (b.high[later] - pa) / (later - ia)
        roof = np.maximum.accumulate(slopes)
        rise = float(b.low[max(0, ia - cfg["advance_window"]):ia + 1].min())
        for ib, pb, kb in known[p + 1:]:
            if ib > end:
                break
            k = ib - ia - 1
            if roof[k] >= 0:
                break                                 # a high at or above the start: nothing can fall from it
            if slopes[k] < roof[k] - 1e-12 or ib - ia < cfg["min_span"] or abs(slopes[k]) / pa * 100 > cfg["max_slope_pct"]:
                continue                              # a candle stands above the line between its own two highs
            slope = float(slopes[k])
            fell = np.nonzero(b.low[ib + 1:] <= pb - cfg["rejection_atr"] * ranges[ib])[0]
            line = {"a": ia, "b": ib, "pa": pa, "pb": pb, "slope": slope, "rise": rise, "pivots": known[p:], "replaced": None,
                    "born": max(ka, kb, ia + int(np.ceil(cfg["min_drop_pct"] / 100 * pa / -slope))), "confirmed": ib + 1 + int(fell[0]) if len(fell) else None}
            _ends(b, line, cfg, ctx, last)
            if line["end"] is None or line["end"] > line["born"]:
                lines.append(line)
    return lines


def standing(line: dict, b: Bars, ranges: np.ndarray, cfg: dict, top: float, t: int) -> dict:
    """The line as it stood at bar `t`: touches known by then, and its quality that day."""
    touches = [(i, h) for i, h, known in line["all_touches"] if known <= t]
    width = float(ranges[t]) if ranges[t] and not np.isnan(ranges[t]) else 1e-9
    value = lambda i: line["pa"] + line["slope"] * (i - line["a"])
    window, broken = cfg["rejection_bars"], line["end"] is not None and line["end"] <= t and line["ended_by"] == "BREAK"
    rejection = float(np.mean([(h - b.low[i:min(i + window + 1, t + 1)].min()) / max(ranges[i], 1e-9) for i, h in touches]))
    since = (line["end"] if broken else t) - touches[-1][0]
    rows = {"start_share": 0.5 * (line["pa"] >= top) + 0.5 * min((line["pa"] - line["rise"]) / width / cfg["major_rise_atr"], 1.0), "rejection_atr": rejection,
            "miss_atr": float(np.mean([value(i) - h for i, h in touches])) / width, "span_share": (touches[-1][0] - touches[0][0]) / cfg["full_span"],
            "recency": max(0.0, 1 - since / cfg["max_stale"])}
    return {**line, "touches": touches, "break": line["end"] if broken else None, "pokes": sum(w <= t for w in line["wicks"]), "quality": _score(rows, len(touches)), "evidence": rows}


def _top(known: list, cfg: dict, t: int) -> float:
    return max((h for i, h, k in known if k <= t and i >= t - cfg["lookback"]), default=0.0)


def line_value(line: dict, t: int) -> float:
    return line["pa"] + line["slope"] * (t - line["a"])


def _is_redraw(old: dict, new: dict, cfg: dict, ranges: np.ndarray) -> bool:
    """The same resistance, moved, so it keeps its number: the old line did not last long
    enough to count as a line of its own, or the new one starts from the same high and its
    new high barely cleared the old line."""
    if old["to"] - old["from"] < cfg["min_life"]:
        return True
    return bool(new["line"]["a"] == old["line"]["a"] and new["line"]["pb"] - line_value(old["line"], new["line"]["b"]) <= cfg["redraw_atr"] * ranges[new["line"]["b"]])


def structure(b: Bars, cfg: dict) -> dict:
    """Walk forward choosing the active line. It holds until it ends, then the best confirmed
    unbroken line takes over. Before that, only a re-draw through a high that poked it, or a
    stronger line from a high at least as major, may replace it. Shorter lines underneath stay
    candidates, so the main structure leads. Only bars up to each step are read."""
    ranges = atr(b)
    avg = np.array([np.nan if i < 20 else b.volume[i - 20:i].mean() for i in range(len(b))])
    ctx = {"ranges": ranges, "volume_avg": np.nan_to_num(avg, nan=np.inf)}
    known = pivot_highs(b, ranges, cfg)
    lines = candidates(b, ranges, cfg, known, ctx)
    for x in lines:
        x["ready"] = None if x["confirmed"] is None else max(x["born"], x["confirmed"])
    steps = sorted(t for t in {x["ready"] for x in lines if x["ready"] is not None} | {x["born"] for x in lines} | {x["end"] for x in lines if x["end"] is not None} if t < len(b))
    versions: list[dict] = []
    cur, number = None, 0

    def choose(pool: list[dict], t: int) -> dict | None:
        top = _top(known, cfg, t)
        return max(pool, key=lambda x: (standing(x, b, ranges, cfg, top, t)["quality"]["score"], x["b"]), default=None)

    def activate(line: dict, t: int, previous: dict | None, same: bool = False) -> dict:
        nonlocal number
        v = {"line": line, "from": t, "to": None, "how": None, "reason": None, "number": 0, "next": None}
        v["number"] = number if same or (previous is not None and _is_redraw(previous, v, cfg, ranges)) else number + 1
        number = v["number"]
        if previous is not None and previous["number"] != number:
            previous["next"] = number
        versions.append(v)
        return v

    for t in steps:
        if cur is not None and cur["line"]["end"] is not None and cur["line"]["end"] <= t:
            cur["to"], cur["how"] = cur["line"]["end"], cur["line"]["ended_by"]
            cur = None
        ready = [x for x in lines if x["ready"] is not None and x["ready"] <= t and (x["end"] is None or x["end"] > t) and x["replaced"] is None]
        if cur is None:
            pick = choose(ready, t)
            if pick is not None:
                cur = activate(pick, t, versions[-1] if versions else None)
            continue
        fresh = [x for x in ready if x["ready"] == t and x is not cur["line"]]
        # a known high above the line moves it, as on a chart, with no wait for a further fall
        moved = [x for x in lines if x["born"] <= t and (x["end"] is None or x["end"] > t) and x["replaced"] is None and x["a"] == cur["line"]["a"] and x["b"] > cur["line"]["b"] and x["pb"] > line_value(cur["line"], x["b"]) * (1 + 1e-9)]
        top = _top(known, cfg, t)
        here = standing(cur["line"], b, ranges, cfg, top, t)["quality"]["score"]
        better = [x for x in fresh if x["pa"] >= cur["line"]["pa"] and standing(x, b, ranges, cfg, top, t)["quality"]["score"] >= here + cfg["supersede_margin"]]
        pick = choose(moved or better, t)
        if pick is not None:
            cur["to"], cur["how"] = t, "SUPERSEDED"
            cur["reason"] = f"Re-drawn through the high of {pick['pb']:,.2f}" if moved else f"A stronger line from {pick['pa']:,.2f} took over"
            cur["line"]["replaced"] = t
            cur = activate(pick, t, cur, same=bool(moved))
    return {"ranges": ranges, "known": known, "lines": lines, "versions": versions, "ctx": ctx}


def _kind(b: Bars, line: dict, cfg: dict, ctx: dict) -> str:
    t = line["end"]
    return "VOLUME" if ctx["volume_avg"][t] != np.inf and b.volume[t] >= cfg["breakout_volume"] * ctx["volume_avg"][t] else "CLOSE"


def _failed(b: Bars, line: dict, cfg: dict, e: int) -> bool:
    """Closed back under within the failed-breakout window, as far as `e` shows."""
    t = np.arange(line["end"] + 1, min(line["end"] + cfg["failed_window"], e) + 1)
    return bool(len(t) and (b.close[t] < line_value(line, t)).any())


_RETIRED = {"FAR": "Price fell too far below it to be relevant", "STALE": "Not touched for too long"}


def stateline_value(s: dict, b: Bars, cfg: dict, e: int) -> dict:
    """Every line as it stood at bar `e`: the active one, those that ended, and candidates."""
    ranges, close, top = s["ranges"], float(b.close[e]), _top(s["known"], cfg, e)
    rows, active = [], None
    for v in s["versions"]:
        if v["from"] > e:
            break
        line = standing(v["line"], b, ranges, cfg, top, min(e, v["to"]) if v["to"] is not None else e)
        ended = v["to"] is not None and v["to"] <= e
        how = v["how"] if ended else None
        row = {"line": line, "number": v["number"], "from": v["from"], "to": v["to"] if ended else None, "next": v["next"] if ended else None, "lead": False}
        if how == "BREAK":
            kind, failed = _kind(b, v["line"], cfg, s["ctx"]), _failed(b, v["line"], cfg, e)
            row.update(state="BROKEN", kind="FAILED" if failed else kind, reason=("Closed back under after a close above" if failed else "Closed above on volume" if kind == "VOLUME" else "Closed above the line"))
        elif how == "SUPERSEDED":
            row.update(state="SUPERSEDED", kind=None, reason=v["reason"])
        elif how:
            row.update(state="RETIRED", kind=None, reason=_RETIRED[how])
        else:
            distance = (line_value(line, e) - close) / close * 100
            row.update(state="APPROACHING" if 0 <= distance <= cfg["near_pct"] else "ACTIVE", kind=None, reason=None)
            active = row
        rows.append(row)
    for number in {r["number"] for r in rows}:     # what a number stands for: its line from the most major high
        same = [r for r in rows if r["number"] == number]
        max(same, key=lambda r: (r["line"]["pa"], r["from"]))["lead"] = True
    best: dict[int, dict] = {}
    for x in s["lines"]:
        if x["born"] > e or (x["end"] is not None and x["end"] <= e) or (x["replaced"] is not None and x["replaced"] <= e) or (active and x["a"] < active["line"]["b"]):
            continue                                  # a candidate is a newer structure, not this line's own highs again
        view = standing(x, b, ranges, cfg, top, e)
        if x["a"] not in best or view["quality"]["score"] > best[x["a"]]["quality"]["score"]:
            best[x["a"]] = view
    waiting = sorted(best.values(), key=lambda x: -x["quality"]["score"])[:cfg["max_secondary"]]
    last = rows[-1]["number"] if rows else 0
    return {"rows": rows, "active": active, "candidates": [{"line": x, "number": last + n, "state": "CANDIDATE", "confirmed": x["confirmed"] is not None and x["confirmed"] <= e, "from": x["born"], "to": None, "next": None, "kind": None, "reason": None, "lead": True}
                                                           for n, x in enumerate(waiting, 1)]}


def _volume(b: Bars, e: int) -> dict:
    v50, v20, v10, v5 = _mean(b.volume, e, 50), _mean(b.volume, e, 20), _mean(b.volume, e, 10), _mean(b.volume, e, 5)
    if not v50 or not v20:
        return {"score": None, "dried": False, "ratio": None}
    share = (v5 + v10) / 2 / v50
    down = np.diff(b.close, prepend=b.close[0]) < 0
    recent, earlier = b.volume[max(0, e - 9):e + 1][down[max(0, e - 9):e + 1]], b.volume[max(0, e - 29):e - 9][down[max(0, e - 29):e - 9]]
    selling_fell = bool(len(recent) and len(earlier) and recent.mean() < earlier.mean())
    return {"score": round(_score_metric(share, _DRY_UP), 1), "dried": bool(share < 0.9 and selling_fell), "ratio": round(float(b.volume[e]) / v20, 2),
            "recent_share": round(share, 2), "selling_fell": selling_fell}


def _accumulation(b: Bars, e: int, n: int = 20) -> dict:
    if e < n + 1:
        return {"score": None, "positive": False}
    i = np.arange(e - n + 1, e + 1)
    move = b.close[i] - b.close[i - 1]
    total = b.volume[i].sum()
    if not total:
        return {"score": None, "positive": False}
    obv = float((np.sign(move) * b.volume[i]).sum() / total)
    span = np.where(b.high[i] > b.low[i], b.high[i] - b.low[i], 1)
    ad = float((((b.close[i] - b.low[i]) - (b.high[i] - b.close[i])) / span * b.volume[i]).sum() / total)
    up, down = b.volume[i][move > 0], b.volume[i][move < 0]
    ratio = float(up.mean() / down.mean()) if len(up) and len(down) and down.mean() > 0 else None
    parts = [_score_metric(obv, _FLOW), _score_metric(ad, _FLOW)] + ([_score_metric(ratio, _UP_DOWN)] if ratio else [])
    score = round(float(np.mean(parts)), 1)
    return {"score": score, "positive": score >= 58, "obv_flow": round(obv, 2), "ad_flow": round(ad, 2), "up_down": round(ratio, 2) if ratio else None}


def _contraction(b: Bars, ranges: np.ndarray, e: int) -> dict:
    if e < 130 and e < 70:
        return {"score": None, "tightening": False}
    close = float(b.close[e])
    now, then = ranges[e] / close, ranges[e - 50] / float(b.close[e - 50]) if e >= 50 else None
    parts, facts = [], {}
    if then and not np.isnan(then) and then > 0:
        facts["atr_share"] = round(float(now / then), 2)
        parts.append(_score_metric(facts["atr_share"], _ATR_FALL))
    wide = b.high[e - 49:e + 1].max() - b.low[e - 49:e + 1].min()
    if wide > 0:
        facts["range_share"] = round(float((b.high[e - 9:e + 1].max() - b.low[e - 9:e + 1].min()) / wide), 2)
        parts.append(_score_metric(facts["range_share"], _RANGE_SHARE))
    widths = np.array([b.close[max(0, i - 19):i + 1].std() / b.close[max(0, i - 19):i + 1].mean() for i in range(max(19, e - 120), e + 1)])
    facts["band_rank"] = round(float((widths < widths[-1]).mean() * 100), 0)
    parts.append(_score_metric(facts["band_rank"], _BAND_RANK))
    score = round(float(np.mean(parts)), 1)
    return {"score": score, "tightening": score >= 58, "atr_pct": round(float(now * 100), 2), **facts}


def vcp(b: Bars, line: dict, known: list, e: int, cfg: dict) -> dict:
    """Volatility contraction: pullbacks since the line began, each smaller than the last, with
    quieter volume in the latest. A bonus reading: a setup does not need it."""
    highs = [(i, h) for i, h, k in known if k <= e and i >= line["a"]]
    drops = []
    for (i, h), (j, _) in zip(highs, highs[1:] + [(e + 1, 0.0)]):
        low = int(i + np.argmin(b.low[i:j]))
        drops.append({"depth": round(float((h - b.low[low]) / h * 100), 1), "volume": float(b.volume[i:low + 1].mean())})
    recent = drops[-cfg["vcp_contractions"]:]
    shrinking = len(recent) >= 2 and all(y["depth"] < x["depth"] * cfg["vcp_shrink"] for x, y in zip(recent, recent[1:]))
    return {"found": bool(shrinking and recent[-1]["depth"] <= cfg["vcp_last_depth"]), "depths": [d["depth"] for d in recent],
            "quieter": bool(len(recent) >= 2 and recent[-1]["volume"] < recent[0]["volume"])}


def _status(line: dict, b: Bars, ranges: np.ndarray, cfg: dict, e: int, distance: float, advance, volume: dict, flow: dict, squeeze: dict) -> str:
    brk, value, close = line["break"], line["pa"] + line["slope"] * (e - line["a"]), float(b.close[e])
    start = line["a"]
    floor = float(b.low[start:max(start + 1, e - 4)].min())
    if close < floor - cfg["floor_margin_atr"] * float(ranges[e]):
        return "INVALIDATED"
    if brk is not None:
        since = e - brk
        if close <= value:
            return "FAILED" if since <= cfg["failed_window"] * 2 else "INVALIDATED"
        avg = _mean(b.volume, brk - 1, 20)
        span = b.high[brk] - b.low[brk]
        strong = bool(avg and b.volume[brk] >= cfg["breakout_volume"] * avg and b.close[brk] > b.open[brk] and (span == 0 or (b.close[brk] - b.low[brk]) / span >= 0.5))
        if since > cfg["fresh_break"]:
            return "EXTENDED"
        return "CONFIRMED" if strong else "EXTENDED" if distance < -cfg["extended_pct"] else "BREAKING_OUT"
    if distance < 0:
        return "BREAKING_OUT"                   # above it, but not yet confirmed by the rules
    if distance > cfg["developing_pct"]:
        return "EARLY"
    ready = distance <= cfg["near_pct"] and advance is not None and advance >= cfg["min_advance_pct"] and volume["dried"] and flow["positive"] and squeeze["tightening"]
    return "PRE_BREAKOUT" if ready else "DEVELOPING" if line["quality"]["score"] >= cfg["min_quality"] else "EARLY"


def proximity_label(distance: float, cfg: dict) -> str:
    if distance < 0:
        return "Above the line"
    return "Very close" if distance <= cfg["very_close_pct"] else "Near" if distance <= cfg["near_pct"] else "Developing" if distance <= cfg["developing_pct"] else "Early formation"


_LINE_STATUS = {"CANDIDATE": "EARLY", "RETIRED": "INVALIDATED", "SUPERSEDED": "INVALIDATED"}     # only an active line can be a setup


def _focus(state: dict, cfg: dict, close: float, e: int) -> dict | None:
    """The line the status reads. The active line, except while a real break is still news."""
    active = state["active"]
    broken = next((r for r in reversed(state["rows"]) if r["state"] == "BROKEN"), None)
    if broken is None:
        return active
    since, value = e - broken["to"], line_value(broken["line"], e)
    fresh = since <= cfg["fresh_break"] or (close <= value and since <= cfg["failed_window"] * 2)
    if active is None or (fresh and active["number"] != broken["number"]):
        return broken
    return active


def read(b: Bars, cfg: dict, upto: int | None = None, known: dict | None = None) -> dict | None:
    """The stock at bar `upto`, judged on its active line, or None. `known`: `structure` of
    these bars, so a replay of many dates builds it once."""
    e = len(b) - 1 if upto is None else upto
    if e + 1 < cfg["min_bars"]:
        return None
    s = known or structure(b, cfg)
    ranges, close = s["ranges"], float(b.close[e])
    state = stateline_value(s, b, cfg, e)
    focus = _focus(state, cfg, close, e) or next(iter(state["candidates"]), None) or next(iter(state["rows"][::-1]), None)
    if focus is None:
        return None
    line = focus["line"]
    value = line_value(line, e)
    distance = (value - close) / close * 100
    before = b.low[max(0, line["a"] - cfg["advance_window"]):line["a"] + 1]
    advance = float((line["pa"] / before.min() - 1) * 100) if len(before) and before.min() > 0 else None
    volume, flow, squeeze = _volume(b, e), _accumulation(b, e), _contraction(b, ranges, e)
    lows = [p for p in pivot_lows(b, cfg, e) if p[1] < close]
    support = lows[-1][1] if lows else None
    then = e - 5
    was = (line_value(line, then) - b.close[then]) / b.close[then] * 100 if then > line["b"] else None
    earlier = _accumulation(b, e - 10)
    shorter = [{**c, "resistance": line_value(c["line"], e), "distance": (line_value(c["line"], e) - close) / close * 100} for c in state["candidates"]]
    return {"lines": state["rows"], "candidates": shorter, "number": focus["number"], "active_number": state["active"]["number"] if state["active"] else None,
            "vcp": vcp(b, line, s["known"], e, cfg), "status": _LINE_STATUS.get(focus["state"]) or _status(line, b, ranges, cfg, e, distance, advance, volume, flow, squeeze), "line": line, "resistance": value, "close": close, "distance": distance,
            "proximity": proximity_label(distance, cfg), "advance": advance, "volume": volume, "accumulation": flow, "contraction": squeeze, "support": support,
            "support_distance": (close - support) / close * 100 if support else None, "newly_near": bool(was is not None and 0 <= distance <= cfg["near_pct"] and was > cfg["near_pct"]),
            "improving": bool(flow["score"] is not None and earlier["score"] is not None and flow["score"] > earlier["score"] + 5), "as_of": b.dates[e]}


def pressure(reading: dict, relative_strength: float | None, weights: dict) -> tuple[float | None, dict]:
    """Setup quality, 0 to 100. Not the chance of a breakout."""
    parts = {"quality": reading["line"]["quality"]["score"], "proximity": _score_metric(reading["distance"], _PROXIMITY), "dry_up": reading["volume"]["score"],
             "accumulation": reading["accumulation"]["score"], "contraction": reading["contraction"]["score"],
             "relative_strength": None if relative_strength is None else _score_metric(relative_strength, _RS)}
    have = {k: v for k, v in parts.items() if v is not None}
    total = sum(weights[k] for k in have)
    return (round(sum(v * weights[k] for k, v in have.items()) / total, 1) if total else None), {k: None if v is None else round(float(v), 1) for k, v in parts.items()}
