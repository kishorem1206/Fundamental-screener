"""Accumulation signs for the Daily Market Intelligence page (phase 3): OBV, the accumulation /
distribution line, up- and down-day volume, delivery participation, support, volume dry-up and range
contraction, and an early-accumulation score that says which signs are present.

The score ranks how many signs of quiet buying a *consolidating* stock shows. It is not a forecast and
has not been tested against later returns. A stock that is not consolidating gets no score, so a single
high-volume day is never called accumulation.

All on the split-adjusted series of completed sessions (window = the last 20 sessions):

  consolidating     20-session range (highest high − lowest low) ≤ 15% of the close, the net 20-session move
                    at most 60% of that range (back and forth, not a trend), and the 20-session return
                    between −8% and +15%; at least 50 sessions traded
  up/down volume    total volume on up days ÷ total volume on down days, last 20 sessions
  up / down-day volume trend  mean up-day (down-day) volume of the last 10 sessions against the 10 before
  OBV change        On-Balance Volume over 20 sessions, in days of average volume (20-session mean)
  A/D change        Chaikin accumulation/distribution: Σ CLV × volume over 20 sessions, in days of average
                    volume (CLV = 0 on a day with no range)
  delivery trend    mean delivery % of the last 10 sessions − the 40 before, percentage points
  delivery qty      mean delivery quantity of the last 10 sessions ÷ the 40 before
  delivery vs usual today's delivery % − its mean of the 60 sessions before (and in standard deviations)
  support           close above its 50-session average, and the last 10 sessions' low not below the 10 before
  range contraction ATR 14 now ÷ ATR 14 twenty sessions ago (below 1: the daily swings are narrowing)
  volume dry-up     mean volume of the last 5 sessions ÷ the 50-session average

Score points (rescaled to 100 over the signs that have data, delivery being the one that can be missing):
  up/down volume 20 (ratio 1 → 0, 2 or more → 20); OBV 20 (0 → 0, 5 days of volume → 20);
  A/D 15 (0 → 0, 3 days → 15); volume shape 10 (5 for rising up-day volume, 5 for falling down-day volume);
  delivery 15 (0 → 0, +6 pp → 15); support 10 (5 + 5); range contraction 10 (ATR ratio 1 → 0, 0.7 → 10)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

WEIGHTS = {"updown": 20, "obv": 20, "adl": 15, "shape": 10, "delivery": 15, "support": 10, "contraction": 10}
MAX_RANGE, MIN_RET, MAX_RET, MIN_SESSIONS, MAX_NET = 15.0, -8.0, 15.0, 50, 0.6


def _clip(v, lo=0.0, hi=1.0):
    return v.clip(lower=lo, upper=hi)


def compute(close: pd.DataFrame, high: pd.DataFrame, low: pd.DataFrame, volume: pd.DataFrame,
            deliv_pct: pd.DataFrame, deliv_qty: pd.DataFrame) -> pd.DataFrame:
    """One row per symbol with the measures, the score and its parts (columns as in the module docstring)."""
    c, h, lo, v = (x.tail(80) for x in (close, high, low, volume))
    dp, dq = deliv_pct.tail(80).reindex(columns=c.columns), deliv_qty.tail(80).reindex(columns=c.columns)
    prev = c.shift(1)
    up, down = c > prev, c < prev
    out = pd.DataFrame(index=c.columns)
    last = c.iloc[-1]
    avg20 = v.iloc[:-1].tail(20).mean()
    avg50 = v.iloc[:-1].tail(50).mean()
    traded = c.notna().sum()

    span = h.tail(20).max() - lo.tail(20).min()
    out["range20_pct"] = span / last * 100
    out["ret20"] = (last / c.iloc[-21] - 1) * 100
    out["net_move_share"] = (last - c.iloc[-21]).abs() / span.where(span > 0)
    upv, downv = v.where(up).tail(20).sum(min_count=1), v.where(down).tail(20).sum(min_count=1)
    ratio = upv / downv.where(downv > 0)
    only_up = pd.Series(np.where(upv > 0, 5.0, np.nan), index=upv.index)   # no down-day volume at all
    out["updown_vol"] = ratio.where(ratio.notna(), only_up).clip(upper=5)
    out["upday_vol_rising"] = v.where(up).tail(10).mean() > v.where(up).iloc[-20:-10].mean()
    out["downday_vol_falling"] = v.where(down).tail(10).mean() < v.where(down).iloc[-20:-10].mean()

    obv = (np.sign(c.diff()).fillna(0) * v.fillna(0)).cumsum()
    out["obv_days"] = (obv.iloc[-1] - obv.iloc[-21]) / avg20.where(avg20 > 0)
    rng = h - lo
    mfm = (((c - lo) - (h - c)) / rng.where(rng > 0)).fillna(0)
    out["adl_days"] = (mfm * v.fillna(0)).tail(20).sum() / avg20.where(avg20 > 0)

    dp10, dp40 = dp.tail(10).mean().where(dp.tail(10).notna().sum() >= 7), dp.iloc[-50:-10].mean().where(dp.iloc[-50:-10].notna().sum() >= 30)
    out["deliv_trend_pp"] = dp10 - dp40
    dq10, dq40 = dq.tail(10).mean(), dq.iloc[-50:-10].mean()
    out["deliv_qty_ratio"] = dq10 / dq40.where(dq40 > 0)
    hist = dp.iloc[-61:-1]
    out["deliv_vs_usual_pp"] = dp.iloc[-1] - hist.mean()
    out["deliv_z"] = (dp.iloc[-1] - hist.mean()) / hist.std().where(hist.std() > 0)

    sma50 = c.tail(50).mean().where(c.tail(50).notna().sum() >= 45)
    out["above_sma50"] = last > sma50
    out["higher_low"] = lo.tail(10).min() >= lo.iloc[-20:-10].min()
    tr = np.fmax(np.fmax(h - lo, (h - prev).abs()), (lo - prev).abs())
    atr = tr.rolling(14, min_periods=12).mean()
    out["atr_ratio"] = atr.iloc[-1] / atr.iloc[-21].where(atr.iloc[-21] > 0)
    out["dryup"] = v.tail(5).mean() / avg50.where(avg50 > 0)

    consolidating = ((out["range20_pct"] <= MAX_RANGE) & (out["net_move_share"] <= MAX_NET) & out["ret20"].between(MIN_RET, MAX_RET)
                     & (traded >= MIN_SESSIONS))
    out["consolidating"] = consolidating
    parts = pd.DataFrame(index=out.index)
    parts["updown"] = _clip((out["updown_vol"] - 1) / 1.0) * WEIGHTS["updown"]
    parts["obv"] = _clip(out["obv_days"] / 5) * WEIGHTS["obv"]
    parts["adl"] = _clip(out["adl_days"] / 3) * WEIGHTS["adl"]
    parts["shape"] = out["upday_vol_rising"].astype(float) * 5 + out["downday_vol_falling"].astype(float) * 5
    parts["delivery"] = _clip(out["deliv_trend_pp"] / 6) * WEIGHTS["delivery"]
    parts["support"] = out["above_sma50"].astype(float) * 5 + out["higher_low"].astype(float) * 5
    parts["contraction"] = _clip((1 - out["atr_ratio"]) / 0.3) * WEIGHTS["contraction"]
    have = parts.notna()
    possible = sum(have[k].astype(float) * w for k, w in WEIGHTS.items())
    out["acc_score"] = (parts.fillna(0).sum(axis=1) / possible.where(possible > 0) * 100).where(consolidating)
    for k in WEIGHTS:
        out[f"acc_{k}"] = parts[k]
    return out


def reasons(m: dict) -> list[list]:
    """[met, text] per sign, for a scored stock: what the score is made of, in words."""
    def f(v, d=1):
        return "—" if v is None or (isinstance(v, float) and not np.isfinite(v)) else f"{v:.{d}f}"
    out = [
        [(m.get("updown_vol") or 0) >= 1.3, f"Up-day volume {f(m.get('updown_vol'), 2)}x down-day volume over 20 sessions"],
        [(m.get("obv_days") or 0) > 0, f"OBV {'+' if (m.get('obv_days') or 0) >= 0 else ''}{f(m.get('obv_days'))} days of average volume over 20 sessions"],
        [(m.get("adl_days") or 0) > 0, f"Accumulation/distribution {'+' if (m.get('adl_days') or 0) >= 0 else ''}{f(m.get('adl_days'))} days of volume"],
        [bool(m.get("upday_vol_rising")), "Up-day volume rising (last 10 sessions against the 10 before)"],
        [bool(m.get("downday_vol_falling")), "Down-day volume falling"],
    ]
    if m.get("deliv_trend_pp") is not None:
        out.append([(m["deliv_trend_pp"] or 0) >= 2, f"Delivery {'+' if m['deliv_trend_pp'] >= 0 else ''}{f(m['deliv_trend_pp'])} pp (last 10 sessions against the 40 before)"])
    else:
        out.append([None, "Delivery: not enough NSE delivery data"])
    out += [
        [bool(m.get("above_sma50")), "Close above its 50-session average"],
        [bool(m.get("higher_low")), "Last 10 sessions' low holding above the 10 before"],
        [(m.get("atr_ratio") or 9) < 0.9, f"Daily swings narrowing: ATR {f(m.get('atr_ratio'), 2)}x its level 20 sessions ago"],
    ]
    return out
