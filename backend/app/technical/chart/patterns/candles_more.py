"""W6: the rest of the standard candlestick set (24 rules), with the same terms, trend test, volume test and
confirmation as candles.py. "Gap" means the bodies (or, for windows, the ranges) do not overlap; NSE cash stocks gap
less than the textbook markets these patterns come from, so the gap patterns are rare here."""
from __future__ import annotations

import numpy as np

from app.technical.chart.patterns.candles import LOOK, Rule, _avg

RULES_MORE: dict[str, Rule] = {r.id: r for r in [
    Rule("dragonfly_doji", "Dragonfly doji", "bullish", 1, "down", "After a fall: a doji (body ≤ 10% of range) with an upper shadow ≤ 10% and a lower shadow ≥ 60% of the range.",
         "A close above its high within 3 candles.", "Sellers pushed down and buyers recovered all of it; one candle only."),
    Rule("gravestone_doji", "Gravestone doji", "bearish", 1, "up", "After a rise: a doji with a lower shadow ≤ 10% and an upper shadow ≥ 60% of the range.",
         "A close below its low within 3 candles.", "Buyers pushed up and sellers took it all back; one candle only."),
    Rule("long_lower_shadow", "Long lower shadow", "bullish", 1, None, "Lower shadow ≥ 2/3 of the range.", "A close above its high within 3 candles.", "Frequent; weak alone."),
    Rule("long_upper_shadow", "Long upper shadow", "bearish", 1, None, "Upper shadow ≥ 2/3 of the range.", "A close below its low within 3 candles.", "Frequent; weak alone."),
    Rule("spinning_top", "Spinning top", "neutral", 1, None, "A small body (10–30% of range) with both shadows longer than the body.",
         "Direction from the next candles.", "Indecision only."),
    Rule("bullish_doji_star", "Doji star (bullish)", "bullish", 2, "down", "After a fall: a long bearish candle, then a doji whose body sits below the first close.",
         "A close above the pattern's high within 3 candles.", "Needs a gap that NSE stocks rarely make."),
    Rule("bearish_doji_star", "Doji star (bearish)", "bearish", 2, "up", "After a rise: a long bullish candle, then a doji whose body sits above the first close.",
         "A close below the pattern's low within 3 candles.", "Needs a gap that NSE stocks rarely make."),
    Rule("morning_doji_star", "Morning doji star", "bullish", 3, "down", "A morning star whose middle candle is a doji.", "A close above the pattern's high within 3 candles.", "As the morning star."),
    Rule("evening_doji_star", "Evening doji star", "bearish", 3, "up", "An evening star whose middle candle is a doji.", "A close below the pattern's low within 3 candles.", "As the evening star."),
    Rule("bullish_abandoned_baby", "Abandoned baby (bullish)", "bullish", 3, "down", "After a fall: a bearish candle, a doji whose high is below the first low, then a bullish candle whose low is above the doji's high.",
         "A close above the pattern's high within 3 candles.", "Two full gaps: very rare on NSE."),
    Rule("bearish_abandoned_baby", "Abandoned baby (bearish)", "bearish", 3, "up", "After a rise: a bullish candle, a doji whose low is above the first high, then a bearish candle whose high is below the doji's low.",
         "A close below the pattern's low within 3 candles.", "Two full gaps: very rare on NSE."),
    Rule("bullish_harami_cross", "Harami cross (bullish)", "bullish", 2, "down", "After a fall: a long bearish candle, then a doji inside its body.",
         "A close above the pattern's high within 3 candles.", "A pause; needs confirmation."),
    Rule("bearish_harami_cross", "Harami cross (bearish)", "bearish", 2, "up", "After a rise: a long bullish candle, then a doji inside its body.",
         "A close below the pattern's low within 3 candles.", "A pause; needs confirmation."),
    Rule("bullish_kicking", "Kicking (bullish)", "bullish", 2, None, "A bearish marubozu, then a bullish marubozu opening above the first open.",
         "None needed.", "Rare; usually news-driven."),
    Rule("bearish_kicking", "Kicking (bearish)", "bearish", 2, None, "A bullish marubozu, then a bearish marubozu opening below the first open.",
         "None needed.", "Rare; usually news-driven."),
    Rule("rising_window", "Rising window", "bullish", 2, None, "The second candle's low is above the first candle's high (a gap up).",
         "The gap holding as support.", "Gaps are often filled within days."),
    Rule("falling_window", "Falling window", "bearish", 2, None, "The second candle's high is below the first candle's low (a gap down).",
         "The gap holding as resistance.", "Gaps are often filled within days."),
    Rule("upside_tasuki_gap", "Upside Tasuki gap", "bullish", 3, "up", "Two bullish candles with a gap up between them, then a bearish candle opening inside the second body and closing inside the gap without filling it.",
         "The gap not being filled.", "A continuation pattern; rare without gaps."),
    Rule("downside_tasuki_gap", "Downside Tasuki gap", "bearish", 3, "down", "Two bearish candles with a gap down between them, then a bullish candle opening inside the second body and closing inside the gap without filling it.",
         "The gap not being filled.", "A continuation pattern; rare without gaps."),
    Rule("rising_three_methods", "Rising three methods", "bullish", 5, "up", "A long bullish candle, three small candles inside its range, then a long bullish candle closing above the first close.",
         "None needed; it is itself the continuation.", "Rare; the three small candles may drift either way."),
    Rule("falling_three_methods", "Falling three methods", "bearish", 5, "down", "A long bearish candle, three small candles inside its range, then a long bearish candle closing below the first close.",
         "None needed.", "Rare."),
    Rule("on_neck", "On neck", "bearish", 2, "down", "After a fall: a long bearish candle, then a bullish candle opening below its low and closing at its low (within 5% of the average range).",
         "A close below the pattern's low within 3 candles.", "A weak bounce; continuation of the fall."),
    Rule("bullish_tri_star", "Tri-star (bullish)", "bullish", 3, "down", "After a fall: three dojis, the middle one's body below the other two.", "A close above the pattern's high within 3 candles.", "Very rare."),
    Rule("bearish_tri_star", "Tri-star (bearish)", "bearish", 3, "up", "After a rise: three dojis, the middle one's body above the other two.", "A close below the pattern's low within 3 candles.", "Very rare."),
]}


def _trend(c: np.ndarray, at: int) -> str | None:
    """The trend before candle `at` (the same test as candles.py)."""
    if at - 1 < LOOK or at - 6 < 0:
        return None
    sma = float(c[at - LOOK:at].mean())
    return "down" if c[at - 1] < sma and c[at - 1] < c[at - 6] else "up" if c[at - 1] > sma and c[at - 1] > c[at - 6] else None


def hits_more(o, h, l, c, i: int) -> list[tuple[str, int, str]]:
    """Rules ending at candle i: (rule id, first candle, direction)."""
    body, rng = np.abs(c - o), h - l
    top, bot = np.maximum(o, c), np.minimum(o, c)
    up_sh, lo_sh = h - top, bot - l
    ab, ar = _avg(body, i, LOOK), _avg(rng, i, LOOK)
    if not ab or not ar:
        return []
    bull, bear = c > o, c < o
    doji = lambda x: rng[x] > 0 and body[x] <= 0.1 * rng[x]
    maru = lambda x: rng[x] > 0 and body[x] >= ab and up_sh[x] <= 0.05 * rng[x] and lo_sh[x] <= 0.05 * rng[x]
    out: list[tuple[str, int, str]] = []
    R = rng[i]
    t1 = _trend(c, i)
    if R > 0:
        if doji(i) and up_sh[i] <= 0.1 * R and lo_sh[i] >= 0.6 * R and t1 == "down":
            out.append(("dragonfly_doji", i, "bullish"))
        if doji(i) and lo_sh[i] <= 0.1 * R and up_sh[i] >= 0.6 * R and t1 == "up":
            out.append(("gravestone_doji", i, "bearish"))
        if lo_sh[i] >= 2 / 3 * R:
            out.append(("long_lower_shadow", i, "bullish"))
        if up_sh[i] >= 2 / 3 * R:
            out.append(("long_upper_shadow", i, "bearish"))
        if 0.1 * R < body[i] <= 0.3 * R and up_sh[i] > body[i] and lo_sh[i] > body[i]:
            out.append(("spinning_top", i, "neutral"))
    j = i - 1
    if j >= LOOK:
        t2 = _trend(c, j)
        if t2 == "down" and bear[j] and body[j] >= ab and doji(i) and top[i] < c[j]:
            out.append(("bullish_doji_star", j, "bullish"))
        if t2 == "up" and bull[j] and body[j] >= ab and doji(i) and bot[i] > c[j]:
            out.append(("bearish_doji_star", j, "bearish"))
        inside = top[i] <= top[j] and bot[i] >= bot[j]
        if t2 == "down" and bear[j] and body[j] >= ab and doji(i) and inside:
            out.append(("bullish_harami_cross", j, "bullish"))
        if t2 == "up" and bull[j] and body[j] >= ab and doji(i) and inside:
            out.append(("bearish_harami_cross", j, "bearish"))
        if maru(j) and maru(i) and bear[j] and bull[i] and o[i] > o[j]:
            out.append(("bullish_kicking", j, "bullish"))
        if maru(j) and maru(i) and bull[j] and bear[i] and o[i] < o[j]:
            out.append(("bearish_kicking", j, "bearish"))
        if l[i] > h[j]:
            out.append(("rising_window", j, "bullish"))
        if h[i] < l[j]:
            out.append(("falling_window", j, "bearish"))
        if t2 == "down" and bear[j] and body[j] >= ab and bull[i] and o[i] < l[j] and abs(c[i] - l[j]) <= 0.05 * ar:
            out.append(("on_neck", j, "bearish"))
    k = i - 2
    if k >= LOOK:
        t3 = _trend(c, k)
        mid = (o[k] + c[k]) / 2
        if t3 == "down" and bear[k] and body[k] >= ab and doji(j) and top[j] < c[k] and bull[i] and c[i] > mid:
            out.append(("morning_doji_star", k, "bullish"))
        if t3 == "up" and bull[k] and body[k] >= ab and doji(j) and bot[j] > c[k] and bear[i] and c[i] < mid:
            out.append(("evening_doji_star", k, "bearish"))
        if t3 == "down" and bear[k] and doji(j) and h[j] < l[k] and bull[i] and l[i] > h[j]:
            out.append(("bullish_abandoned_baby", k, "bullish"))
        if t3 == "up" and bull[k] and doji(j) and l[j] > h[k] and bear[i] and h[i] < l[j]:
            out.append(("bearish_abandoned_baby", k, "bearish"))
        if t3 == "up" and bull[k] and bull[j] and bot[j] > top[k] and bear[i] and bot[j] < o[i] < top[j] and top[k] < c[i] < bot[j]:
            out.append(("upside_tasuki_gap", k, "bullish"))
        if t3 == "down" and bear[k] and bear[j] and top[j] < bot[k] and bull[i] and bot[j] < o[i] < top[j] and top[j] < c[i] < bot[k]:
            out.append(("downside_tasuki_gap", k, "bearish"))
        if t3 == "down" and doji(k) and doji(j) and doji(i) and top[j] < bot[k] and top[j] < bot[i]:
            out.append(("bullish_tri_star", k, "bullish"))
        if t3 == "up" and doji(k) and doji(j) and doji(i) and bot[j] > top[k] and bot[j] > top[i]:
            out.append(("bearish_tri_star", k, "bearish"))
    f = i - 4
    if f >= LOOK:
        t5 = _trend(c, f)
        small = all(body[x] <= 0.5 * ab and h[x] <= h[f] and l[x] >= l[f] for x in (f + 1, f + 2, f + 3))
        if t5 == "up" and bull[f] and body[f] >= ab and small and bull[i] and body[i] >= ab and c[i] > c[f]:
            out.append(("rising_three_methods", f, "bullish"))
        small_d = all(body[x] <= 0.5 * ab and h[x] <= h[f] and l[x] >= l[f] for x in (f + 1, f + 2, f + 3))
        if t5 == "down" and bear[f] and body[f] >= ab and small_d and bear[i] and body[i] >= ab and c[i] < c[f]:
            out.append(("falling_three_methods", f, "bearish"))
    return out
