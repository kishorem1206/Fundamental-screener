"""Bollinger signal class for one stock on one timeframe (brief §5 and §12), from engine.metrics output.

Every class is decided by explicit rules on COMPLETED candles, and every result carries the reasons, with numbers,
that decided it. Thresholds are in `Rules` (configurable; defaults below).

Checked in this order; the first that matches is the class:
  INSUFFICIENT_DATA   fewer than 20 completed candles.
  BEARISH_BREAKDOWN   close below the lower band, bandwidth expanding, price falling over 5 candles.
  UPPER_BAND_RIDE     close in the top 20% of the bands (%B ≥ 0.8) on 5+ of the last 10 candles, none below the
                      middle band, middle band rising. A strong trend, not "overbought".
  BULLISH_BREAKOUT    close above the upper band AND bandwidth expanding or a squeeze in the last 10 candles; an upper
                      band touch alone is not a breakout. Detail:
                        extended        %B ≥ 1.2 (closed far beyond the band: chase risk)
                        confirmed       a second close above the band, or one with relative volume ≥ 1.5
                        developing      a first close above the band without volume confirmation
                      plus a volume flag: strong (rel. volume ≥ 1.5), normal, or unconfirmed (< 1.0 or unknown).
  SQUEEZE_RELEASE     bandwidth percentile ≤ 20 at some point in the last 10 candles, now expanding (+10% over 5);
                      direction bullish (above middle, rising) / bearish (below, falling) / unclear.
  LOWER_BAND_REVERSAL_WATCH  a close or low at/below the lower band in the last 5 candles AND at least two signs of
                      recovery: RSI turning up from below 35, a bullish candle (close above open, upper half of the
                      range), %B up 0.1 from its low, the close back above the lower band after closing below it,
                      relative volume ≥ 1.2 on an up candle. With fewer than two it is LOWER_BAND_PRESSURE (bearish
                      lean): a lower band touch alone is never bullish.
  MIDDLE_BAND_PULLBACK  middle band rising, 3+ of the last 10 candles in the top 20% of the bands, now back near the
                      middle (%B 0.3–0.65), no close below the lower band in the last 5. Detail: recovering (closed up
                      and above the middle after dipping to it) or approaching.
  SQUEEZE             bandwidth percentile ≤ 20 and not expanding. No direction: a squeeze does not predict one.
  SQUEEZE_BUILDING    bandwidth contracting (−15% over 10 candles, falling over 5) with percentile ≤ 40.
  BAND_EXPANSION      bandwidth up 20%+ over 5 candles without a breakout; direction from price vs the middle band.
  NEUTRAL             none of the above.
"""
from __future__ import annotations

from dataclasses import dataclass

LABELS = {
    "INSUFFICIENT_DATA": "Insufficient data", "BEARISH_BREAKDOWN": "Bearish breakdown", "UPPER_BAND_RIDE": "Upper band ride",
    "BULLISH_BREAKOUT": "Bullish breakout", "SQUEEZE_RELEASE": "Squeeze release", "LOWER_BAND_REVERSAL_WATCH": "Lower band reversal watch",
    "LOWER_BAND_PRESSURE": "Lower band pressure", "MIDDLE_BAND_PULLBACK": "Middle band pullback", "SQUEEZE": "Squeeze",
    "SQUEEZE_BUILDING": "Squeeze building", "BAND_EXPANSION": "Band expansion", "NEUTRAL": "Neutral",
}


@dataclass(frozen=True)
class Rules:
    squeeze_pct: float = 20.0
    building_pct: float = 40.0
    building_change10: float = -15.0
    expanding5: float = 10.0
    material_expansion5: float = 20.0
    ride_pct_b: float = 0.8
    ride_count: int = 5
    extended_pct_b: float = 1.2
    strong_volume: float = 1.5
    weak_volume: float = 1.0
    reversal_rsi: float = 35.0
    reversal_volume: float = 1.2


RULES = Rules()


def _f(v, d=1):
    return "—" if v is None else f"{v:.{d}f}"


def classify(m: dict, r: Rules = RULES) -> dict:
    if m.get("status") != "OK":
        return _out("INSUFFICIENT_DATA", "neutral", None, [m.get("reason") or "not enough completed candles"])
    rec = m.get("recent") or {}
    pb = [x for x in rec.get("percent_b") or [] if x is not None]
    pct_hist = [x for x in rec.get("bandwidth_percentile") or [] if x is not None]
    closes, opens = rec.get("close") or [], rec.get("open") or []
    highs, lows, lowers = rec.get("high") or [], rec.get("low") or [], rec.get("lower") or []
    rsi = [x for x in rec.get("rsi14") or [] if x is not None]
    price, pctile, ch5, ch10 = m["price"], m.get("bandwidth_percentile"), m.get("bandwidth_change_5_pct"), m.get("bandwidth_change_10_pct")
    direction, mom5, rvol, b = m.get("middle_direction"), m.get("momentum_5_pct"), m.get("relative_volume"), m["percent_b"]
    expanding = ch5 is not None and ch5 > r.expanding5
    recent_squeeze = min(pct_hist, default=None)
    vol_flag = "unknown" if rvol is None else "strong" if rvol >= r.strong_volume else "unconfirmed" if rvol < r.weak_volume else "normal"
    vol_txt = f"relative volume {_f(rvol, 2)}" if rvol is not None else "volume comparison unavailable"

    # 1. bearish breakdown
    if m.get("closed_outside") == "below" and expanding and (mom5 or 0) < 0:
        return _out("BEARISH_BREAKDOWN", "bearish", f"volume {vol_flag}",
                    [f"closed {abs(m['dist_lower_pct']):.2f}% below the lower band", f"bandwidth +{_f(ch5)}% over 5 candles",
                     f"price {_f(mom5, 2)}% over 5 candles", vol_txt], volume=vol_flag)

    # 2. upper band ride (a trend, judged before a fresh breakout)
    top = sum(1 for x in pb if x >= r.ride_pct_b)
    if top >= r.ride_count and min(pb, default=0) >= 0.5 and direction == "Rising" and b >= 0.7:
        return _out("UPPER_BAND_RIDE", "bullish", f"{top} of the last {len(pb)} closes in the top 20% of the bands",
                    [f"%B {_f(b, 2)} now; lowest %B in 10 candles {_f(min(pb), 2)} (never below the middle band)",
                     f"middle band rising ({_f(m['middle_slope_pct'], 2)}% over 5 candles)", vol_txt], volume=vol_flag)

    # 3. bullish breakout
    if m.get("closed_outside") == "above":
        squeezed = recent_squeeze is not None and recent_squeeze <= r.squeeze_pct
        if expanding or squeezed:
            prev_above = len(pb) >= 2 and pb[-2] > 1
            detail = ("extended" if b >= r.extended_pct_b else
                      "confirmed" if prev_above or (rvol or 0) >= r.strong_volume else "developing")
            why = [f"closed {m['dist_upper_pct']:.2f}% above the upper band (%B {_f(b, 2)})",
                   f"bandwidth {'+' if (ch5 or 0) >= 0 else ''}{_f(ch5)}% over 5 candles" + (f"; squeeze within 10 candles (percentile {_f(recent_squeeze)})" if squeezed else ""),
                   vol_txt + ("" if vol_flag != "unconfirmed" else ": breakout without volume confirmation"),
                   f"middle band {(direction or 'unknown').lower()}"]
            if detail == "extended":
                why.append(f"%B {_f(b, 2)} ≥ {r.extended_pct_b}: far beyond the band, chase risk")
            return _out("BULLISH_BREAKOUT", "bullish", f"{detail}; volume {vol_flag}", why, volume=vol_flag, extended=detail == "extended")

    # 4. squeeze release
    if recent_squeeze is not None and recent_squeeze <= r.squeeze_pct and expanding and (pctile or 0) > recent_squeeze:
        d = "bullish" if price > m["middle"] and (mom5 or 0) > 0 else "bearish" if price < m["middle"] and (mom5 or 0) < 0 else "unclear"
        return _out("SQUEEZE_RELEASE", "bullish" if d == "bullish" else "bearish" if d == "bearish" else "neutral", f"direction {d}; volume {vol_flag}",
                    [f"bandwidth percentile fell to {_f(recent_squeeze)} within 10 candles, now {_f(pctile)}",
                     f"bandwidth +{_f(ch5)}% over 5 candles", f"price {m['position'].lower()}, {_f(mom5, 2)}% over 5 candles", vol_txt], volume=vol_flag)

    # 5. lower band: reversal watch only with evidence
    touched = any((lo is not None and lw is not None and lo <= lw) for lo, lw in zip(lows[-5:], lowers[-5:])) or any(x < 0 for x in pb[-5:])
    if touched:
        signs = []
        if len(rsi) >= 4 and min(rsi[-5:]) < r.reversal_rsi and rsi[-1] > rsi[-4]:
            signs.append(f"RSI turning up ({_f(min(rsi[-5:]))} → {_f(rsi[-1])})")
        if closes and opens and highs and lows and closes[-1] > opens[-1] and closes[-1] >= (highs[-1] + lows[-1]) / 2:
            signs.append("bullish last candle (closed up, in the upper half of its range)")
        if pb and pb[-1] >= min(pb[-5:]) + 0.1:
            signs.append(f"%B recovering ({_f(min(pb[-5:]), 2)} → {_f(pb[-1], 2)})")
        if len(pb) >= 2 and pb[-2] < 0 <= pb[-1]:
            signs.append("closed back above the lower band after closing below it")
        if rvol is not None and rvol >= r.reversal_volume and len(closes) >= 2 and closes[-1] > closes[-2]:
            signs.append(f"relative volume {_f(rvol, 2)} on an up candle")
        if len(signs) >= 2:
            return _out("LOWER_BAND_REVERSAL_WATCH", "neutral", f"{len(signs)} signs of recovery",
                        ["at or below the lower band within 5 candles", *signs, "a watch, not a reversal: the trend has not turned"], volume=vol_flag)
        return _out("LOWER_BAND_PRESSURE", "bearish", f"{len(signs)} sign of recovery" if signs else "no sign of recovery",
                    ["at or below the lower band within 5 candles", *(signs or ["no RSI turn, bullish candle or %B recovery yet"]),
                     "a lower band touch alone is not a buy signal"], volume=vol_flag)

    # 6. middle band pullback in an uptrend
    if direction == "Rising" and sum(1 for x in pb if x >= r.ride_pct_b) >= 3 and 0.3 <= b <= 0.65:
        recovering = len(closes) >= 2 and closes[-1] > closes[-2] and price > m["middle"] and min(pb[-3:]) <= 0.55
        return _out("MIDDLE_BAND_PULLBACK", "bullish", "recovering" if recovering else "approaching the middle band",
                    [f"middle band rising ({_f(m['middle_slope_pct'], 2)}% over 5 candles)",
                     f"{sum(1 for x in pb if x >= r.ride_pct_b)} of the last {len(pb)} closes in the top 20% of the bands",
                     f"now %B {_f(b, 2)}, {_f(m['dist_middle_pct'], 2)}% from the middle band",
                     "closed up and back above the middle band" if recovering else "no recovery close yet"], volume=vol_flag)

    # 7. squeeze, squeeze building
    if pctile is not None and pctile <= r.squeeze_pct and not expanding:
        return _out("SQUEEZE", "neutral", f"intensity {_f(m.get('squeeze_intensity'))}",
                    [f"bandwidth {_f(m['bandwidth_pct'], 2)}% is in the lowest {_f(pctile)}% of its last {m['percentile_window']} candles",
                     f"bandwidth {(m.get('bandwidth_status') or 'unknown').lower()} over 5 candles", "a squeeze does not predict direction"], volume=vol_flag)
    if ch10 is not None and ch10 <= r.building_change10 and (ch5 or 0) <= 0 and pctile is not None and pctile <= r.building_pct:
        return _out("SQUEEZE_BUILDING", "neutral", f"percentile {_f(pctile)}",
                    [f"bandwidth {_f(ch10)}% over 10 candles and {_f(ch5)}% over 5", f"percentile {_f(pctile)}, not yet in the lowest {r.squeeze_pct:.0f}%"],
                    volume=vol_flag)

    # 8. expansion without a breakout
    if ch5 is not None and ch5 >= r.material_expansion5:
        d = "bullish" if price > m["middle"] and (mom5 or 0) > 0 else "bearish" if price < m["middle"] and (mom5 or 0) < 0 else "neutral"
        return _out("BAND_EXPANSION", d, f"direction {d}",
                    [f"bandwidth +{_f(ch5)}% over 5 candles", f"price {m['position'].lower()}, {_f(mom5, 2)}% over 5 candles",
                     "expansion alone is not a breakout"], volume=vol_flag)

    return _out("NEUTRAL", "neutral", None, [f"%B {_f(b, 2)}, bandwidth percentile {_f(pctile)}, middle band {(direction or 'unknown').lower()}"], volume=vol_flag)


def _out(cls: str, direction: str, detail: str | None, reasons: list[str], volume: str | None = None, extended: bool = False) -> dict:
    return {"class": cls, "label": LABELS[cls], "direction": direction, "detail": detail, "reasons": reasons, "volume": volume, "extended": extended}
