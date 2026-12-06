"""The candlestick patterns: the 17 in the brief, plus 24 more in candles_more.py (W6). The 17 in the brief (docs/specs/tradingview/BRIEF.md §5.7), each a fixed rule over completed
candles. Terms, for candle i:
  body = |close − open|, range = high − low, upper = high − max(open, close), lower = min(open, close) − low
  long body   body ≥ the average body of the 10 candles before it
  prior trend down: the close before the pattern is below its 10-candle average and below the close 5 candles earlier
              (up: the mirror). Reversal patterns need the trend they reverse; without it they are not reported.
  volume      confirms when the pattern's last candle has ≥ 1.2 × the average volume of the 20 candles before it
  confirmation (reversal patterns) within the next 3 candles: bullish confirmed by a close above the pattern's high,
              bearish by a close below its low; failed if the opposite extreme closes first; pending while fewer than 3
              candles have followed; otherwise unconfirmed
Confidence is lowered where the candles are approximate: 5-minute and higher intraday candles built from Yahoo bars or
from NSE minute readings marked partial (highs and lows can miss spikes between readings).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

LOOK = 10          # candles for the average body and the trend context
VOL_N, VOL_X = 20, 1.2
CONFIRM_N = 3


@dataclass(frozen=True)
class Rule:
    id: str
    name: str
    direction: str            # bullish | bearish | neutral | colour (the candle's own colour)
    candles: int              # candles in the pattern
    trend: str | None         # the prior trend it needs: "down" | "up" | None
    conditions: str
    confirmation: str
    limits: str


RULES: dict[str, Rule] = {r.id: r for r in [
    Rule("doji", "Doji", "neutral", 1, None, "Body ≤ 10% of the candle's range.",
         "Direction comes from the next candle: a close above the doji's high (bullish) or below its low (bearish).",
         "Very common on quiet days and on short timeframes; on its own it only says buyers and sellers were balanced."),
    Rule("hammer", "Hammer", "bullish", 1, "down", "After a fall: lower shadow ≥ 2 × body, upper shadow ≤ 15% of range, body in the top 40% of the range.",
         "A close above the hammer's high within 3 candles.", "Fails often inside a strong downtrend; needs the next candles to agree."),
    Rule("inverted_hammer", "Inverted hammer", "bullish", 1, "down", "After a fall: upper shadow ≥ 2 × body, lower shadow ≤ 15% of range, body in the bottom 40%.",
         "A close above the candle's high within 3 candles.", "Weaker than a hammer: the session's buying did not hold to the close."),
    Rule("shooting_star", "Shooting star", "bearish", 1, "up", "After a rise: upper shadow ≥ 2 × body, lower shadow ≤ 15% of range, body in the bottom 40%.",
         "A close below the candle's low within 3 candles.", "Common in steady uptrends without any reversal following."),
    Rule("hanging_man", "Hanging man", "bearish", 1, "up", "After a rise: the hammer's shape (long lower shadow, small body at the top).",
         "A close below the candle's low within 3 candles.", "Unreliable without confirmation; the same shape as a hammer."),
    Rule("bullish_engulfing", "Bullish engulfing", "bullish", 2, "down", "After a fall: a bearish candle, then a bullish candle whose body covers the previous body (opens at or below its close, closes at or above its open) and is larger.",
         "A close above the pattern's high within 3 candles.", "Indian cash stocks rarely gap, so the open condition is met often; weigh the size of the second body."),
    Rule("bearish_engulfing", "Bearish engulfing", "bearish", 2, "up", "After a rise: a bullish candle, then a bearish candle whose body covers the previous body and is larger.",
         "A close below the pattern's low within 3 candles.", "Indian cash stocks rarely gap, so the open condition is met often; weigh the size of the second body."),
    Rule("piercing_line", "Piercing line", "bullish", 2, "down", "After a fall: a long bearish candle, then a bullish candle opening below its close and closing above the midpoint of its body but below its open.",
         "A close above the pattern's high within 3 candles.", "Weaker than an engulfing; the open below the previous close is usually small on NSE."),
    Rule("dark_cloud_cover", "Dark cloud cover", "bearish", 2, "up", "After a rise: a long bullish candle, then a bearish candle opening above its close and closing below the midpoint of its body but above its open.",
         "A close below the pattern's low within 3 candles.", "Weaker than an engulfing; the open above the previous close is usually small on NSE."),
    Rule("morning_star", "Morning star", "bullish", 3, "down", "After a fall: a long bearish candle, a small-bodied candle (≤ half the average body) whose body sits below the first close, then a bullish candle closing above the midpoint of the first body.",
         "A close above the pattern's high within 3 candles.", "Textbook versions gap; NSE versions usually do not, which makes them more frequent and less telling."),
    Rule("evening_star", "Evening star", "bearish", 3, "up", "After a rise: a long bullish candle, a small-bodied candle whose body sits above the first close, then a bearish candle closing below the midpoint of the first body.",
         "A close below the pattern's low within 3 candles.", "Textbook versions gap; NSE versions usually do not, which makes them more frequent and less telling."),
    Rule("three_white_soldiers", "Three white soldiers", "bullish", 3, None, "Three bullish candles with bodies ≥ half the average body, each closing higher, each opening inside the previous body, upper shadows ≤ 30% of range.",
         "None needed; it is itself the follow-through. Watch for exhaustion after a long rise.", "After an extended rise it often marks a short-term top rather than a start."),
    Rule("three_black_crows", "Three black crows", "bearish", 3, None, "Three bearish candles with bodies ≥ half the average body, each closing lower, each opening inside the previous body, lower shadows ≤ 30% of range.",
         "None needed. Watch for exhaustion after a long fall.", "After an extended fall it often marks a short-term low."),
    Rule("harami", "Harami", "colour", 2, None, "A long candle, then a candle of the opposite colour whose body (≤ half the first body) sits inside the first body. Bullish after a fall with a bearish first candle; bearish after a rise with a bullish first candle.",
         "A close beyond the pattern's high (bullish) or low (bearish) within 3 candles.", "Only says momentum paused; frequent and weak alone."),
    Rule("tweezer_top", "Tweezer top", "bearish", 2, "up", "After a rise: a bullish candle then a bearish candle with highs within 5% of the average range of each other.",
         "A close below the pattern's low within 3 candles.", "Equal highs happen by chance often on short timeframes."),
    Rule("tweezer_bottom", "Tweezer bottom", "bullish", 2, "down", "After a fall: a bearish candle then a bullish candle with lows within 5% of the average range of each other.",
         "A close above the pattern's high within 3 candles.", "Equal lows happen by chance often on short timeframes."),
    Rule("marubozu", "Marubozu", "colour", 1, None, "A long candle (body ≥ the average body) with upper and lower shadows each ≤ 5% of its range. Bullish if it closed up, bearish if down.",
         "None; it shows one side in control for the whole candle.", "Says nothing about the next candle by itself; common on news days."),
]}


def catalog() -> list[dict]:
    return [{"id": r.id, "name": r.name, "direction": r.direction, "candles": r.candles, "prior_trend": r.trend,
             "conditions": r.conditions, "confirmation": r.confirmation, "limits": r.limits} for r in RULES.values()]


def _avg(a: np.ndarray, i: int, n: int) -> float | None:
    s = a[max(0, i - n):i]
    s = s[~np.isnan(s)]
    return float(s.mean()) if len(s) >= max(3, n // 2) else None


def detect(o: np.ndarray, h: np.ndarray, l: np.ndarray, c: np.ndarray, v: np.ndarray, approx: np.ndarray | None = None,
           start: int = 0) -> list[dict]:
    """Every pattern ending at candle i ≥ start (and ≥ LOOK, so its context exists). Arrays are completed candles,
    oldest first. `approx[i]` marks candles whose highs and lows are approximate."""
    n = len(c)
    body = np.abs(c - o)
    rng = h - l
    up_sh = h - np.maximum(o, c)
    lo_sh = np.minimum(o, c) - l
    bull, bear = c > o, c < o
    out: list[dict] = []
    for i in range(max(LOOK, start), n):
        ab, ar = _avg(body, i, LOOK), _avg(rng, i, LOOK)
        if not ab or not ar:
            continue
        sma = float(c[i - LOOK:i].mean())
        prior = "down" if c[i - 1] < sma and c[i - 1] < c[i - 6] else "up" if c[i - 1] > sma and c[i - 1] > c[i - 6] else None
        # for a 2- or 3-candle pattern the trend is judged before its first candle
        prior2 = None
        if i - 1 >= LOOK:
            s2 = float(c[i - 1 - LOOK:i - 1].mean())
            prior2 = "down" if c[i - 2] < s2 and c[i - 2] < c[i - 7] else "up" if c[i - 2] > s2 and c[i - 2] > c[i - 7] else None
        prior3 = None
        if i - 2 >= LOOK:
            s3 = float(c[i - 2 - LOOK:i - 2].mean())
            prior3 = "down" if c[i - 3] < s3 and c[i - 3] < c[i - 8] else "up" if c[i - 3] > s3 and c[i - 3] > c[i - 8] else None
        R, B, U, L = rng[i], body[i], up_sh[i], lo_sh[i]
        hits: list[tuple[str, int, str]] = []        # (rule, first candle index, direction)
        if R > 0:
            if B <= 0.1 * R:
                hits.append(("doji", i, "neutral"))
            hammer_shape = L >= 2 * B and U <= 0.15 * R and min(o[i], c[i]) >= l[i] + 0.6 * R and B > 0
            inv_shape = U >= 2 * B and L <= 0.15 * R and max(o[i], c[i]) <= l[i] + 0.4 * R and B > 0
            if hammer_shape and prior == "down":
                hits.append(("hammer", i, "bullish"))
            if hammer_shape and prior == "up":
                hits.append(("hanging_man", i, "bearish"))
            if inv_shape and prior == "down":
                hits.append(("inverted_hammer", i, "bullish"))
            if inv_shape and prior == "up":
                hits.append(("shooting_star", i, "bearish"))
            if B >= ab and U <= 0.05 * R and L <= 0.05 * R:
                hits.append(("marubozu", i, "bullish" if bull[i] else "bearish"))
        j = i - 1
        if j >= 0:
            if prior2 == "down" and bear[j] and bull[i] and o[i] <= c[j] and c[i] >= o[j] and body[i] > body[j]:
                hits.append(("bullish_engulfing", j, "bullish"))
            if prior2 == "up" and bull[j] and bear[i] and o[i] >= c[j] and c[i] <= o[j] and body[i] > body[j]:
                hits.append(("bearish_engulfing", j, "bearish"))
            mid = (o[j] + c[j]) / 2
            if prior2 == "down" and bear[j] and body[j] >= ab and bull[i] and o[i] < c[j] and mid < c[i] < o[j]:
                hits.append(("piercing_line", j, "bullish"))
            if prior2 == "up" and bull[j] and body[j] >= ab and bear[i] and o[i] > c[j] and o[j] < c[i] < mid:
                hits.append(("dark_cloud_cover", j, "bearish"))
            inside = max(o[i], c[i]) <= max(o[j], c[j]) and min(o[i], c[i]) >= min(o[j], c[j]) and body[i] <= 0.5 * body[j] and body[i] > 0
            if inside and body[j] >= ab and prior2 == "down" and bear[j] and bull[i]:
                hits.append(("harami", j, "bullish"))
            if inside and body[j] >= ab and prior2 == "up" and bull[j] and bear[i]:
                hits.append(("harami", j, "bearish"))
            if prior2 == "up" and bull[j] and bear[i] and abs(h[i] - h[j]) <= 0.05 * ar:
                hits.append(("tweezer_top", j, "bearish"))
            if prior2 == "down" and bear[j] and bull[i] and abs(l[i] - l[j]) <= 0.05 * ar:
                hits.append(("tweezer_bottom", j, "bullish"))
        k = i - 2
        if k >= 0:
            mid1 = (o[k] + c[k]) / 2
            if prior3 == "down" and bear[k] and body[k] >= ab and body[j] <= 0.5 * ab and max(o[j], c[j]) < c[k] and bull[i] and c[i] > mid1:
                hits.append(("morning_star", k, "bullish"))
            if prior3 == "up" and bull[k] and body[k] >= ab and body[j] <= 0.5 * ab and min(o[j], c[j]) > c[k] and bear[i] and c[i] < mid1:
                hits.append(("evening_star", k, "bearish"))
            three = (k, j, i)
            if all(bull[x] and body[x] >= 0.5 * ab and rng[x] > 0 and up_sh[x] <= 0.3 * rng[x] for x in three) \
                    and c[k] < c[j] < c[i] and o[k] < o[j] <= c[k] and o[j] < o[i] <= c[j]:
                hits.append(("three_white_soldiers", k, "bullish"))
            if all(bear[x] and body[x] >= 0.5 * ab and rng[x] > 0 and lo_sh[x] <= 0.3 * rng[x] for x in three) \
                    and c[k] > c[j] > c[i] and o[k] > o[j] >= c[k] and o[j] > o[i] >= c[j]:
                hits.append(("three_black_crows", k, "bearish"))
        hits += hits_more(o, h, l, c, i)          # W6: the rest of the standard set
        if not hits:
            continue
        va = _avg(v, i, VOL_N)
        vol_conf = None if va is None or np.isnan(v[i]) or va == 0 else bool(v[i] >= VOL_X * va)
        for rid, first, direction in hits:
            rule = RULES[rid]
            hi, lo = float(h[first:i + 1].max()), float(l[first:i + 1].min())
            status = None
            if rid not in NO_CONFIRM:
                status = "pending" if i + 1 >= n else "unconfirmed"
                for x in range(i + 1, min(n, i + 1 + CONFIRM_N)):
                    up_ok, down_ok = c[x] > hi, c[x] < lo
                    if direction == "neutral" and (up_ok or down_ok):
                        status = "confirmed bullish" if up_ok else "confirmed bearish"
                        break
                    if (direction == "bullish" and up_ok) or (direction == "bearish" and down_ok):
                        status = "confirmed"
                        break
                    if (direction == "bullish" and down_ok) or (direction == "bearish" and up_ok):
                        status = "failed"
                        break
                if status == "unconfirmed" and n - (i + 1) < CONFIRM_N:
                    status = "pending"
            reasons = []
            if approx is not None and bool(approx[first:i + 1].any()):
                reasons.append("approximate highs and lows (Yahoo or partial minute readings)")
            out.append({"id": rid, "name": rule.name, "first": first, "last": i, "direction": direction, "high": hi, "low": lo,
                        "volume_confirms": vol_conf, "confirmation": status, "prior_trend": prior3 if rule.candles == 3 else prior2 if rule.candles == 2 else prior,
                        "confidence": "lower" if reasons else "normal", "reasons": reasons})
    return out


# W6: the rest of the standard set (candles_more.py), detected in the same loop
from app.technical.chart.patterns.candles_more import RULES_MORE, hits_more  # noqa: E402

RULES.update(RULES_MORE)
NO_CONFIRM = {"three_white_soldiers", "three_black_crows", "marubozu", "bullish_kicking", "bearish_kicking", "rising_window", "falling_window",
              "upside_tasuki_gap", "downside_tasuki_gap", "rising_three_methods", "falling_three_methods"}
