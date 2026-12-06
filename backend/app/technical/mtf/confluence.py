"""The multi-timeframe score (0–100) and readiness for the RSI and MACD screeners: the Bollinger screener's shape
(app/technical/bollinger/confluence.py), with each indicator's own rules (rsi.py / macd.py: tf_points, SETUP_POINTS, TRIGGERS,
PREPARING, BEARISH, bullish_tf, extended, risk_share, bearish_htf). A research ranking of alignment, not a forecast.

SCORE (weights configurable in `Weights`):
  Higher timeframes (30)    1M 8, 1W 11, 1D 11: each timeframe's share from the indicator's tf_points
                            (RSI: ≥ 50 · not falling · no bearish class; MACD: above signal · above zero · histogram not falling)
  Setup (25)                the better of the daily (×1) and weekly (×0.8) class, from the indicator's SETUP_POINTS table
  Intermediate (20)         4H / 2H / 1H, each by tf_points
  Entry refinement (15)     30M/15M/10M/5M in a bullish state (60%) and a trigger class on 15M/10M/5M (40%)
  Risk (10)                 the indicator's risk_share on the daily (RSI not stretched above 70/80; MACD histogram
                            not easing) — high when the daily reading leaves room
  Penalties                 a bearish daily or weekly reading (bearish_htf) −10; lower timeframes triggering against
                            it −10 more. Missing parts are left out and the score scaled to the rest; fewer than two
                            readable higher timeframes marks `limited_history`.

READINESS (first that applies; the score alone never makes an entry):
  BEARISH                   bearish daily and weekly
  EXTENDED                  the indicator's extended() on the daily
  ENTRY_TRIGGER_CONFIRMED   2+ higher timeframes bullish, a constructive daily or weekly class, a trigger on 15M/10M/5M,
                            and 1H bullish
  SETUP_CONFIRMED           a trigger on the daily itself (the indicator's is_trigger: RSI fresh breakout above 60 or a
                            confirmed bullish divergence; MACD bullish cross or zero cross up)
  ENTRY_TRIGGER_DEVELOPING  2+ higher timeframes bullish, constructive daily/weekly, a lower timeframe preparing
  STRONG_CONFLUENCE         score ≥ 75 and all three higher timeframes bullish
  SETUP_DEVELOPING          score ≥ 55 and 2+ higher timeframes bullish
  WEAK_ALIGNMENT            at most one higher timeframe bullish
  NEUTRAL
"""
from __future__ import annotations

from dataclasses import dataclass, field

LOWER = ("30M", "15M", "10M", "5M")
TRIGGER_TFS = ("15M", "10M", "5M")
INTERMEDIATE = ("4H", "2H", "1H")

STAGE = {"BEARISH": "Bearish", "EXTENDED": "Already extended", "ENTRY_TRIGGER_CONFIRMED": "Entry trigger confirmed",
         "SETUP_CONFIRMED": "Entry trigger confirmed", "ENTRY_TRIGGER_DEVELOPING": "Entry approaching", "STRONG_CONFLUENCE": "Entry approaching",
         "SETUP_DEVELOPING": "Setup developing", "WEAK_ALIGNMENT": "Research candidate", "NEUTRAL": "Research candidate"}
LABEL = {"BEARISH": "Bearish", "EXTENDED": "Extended / chase risk", "ENTRY_TRIGGER_CONFIRMED": "Entry trigger confirmed",
         "SETUP_CONFIRMED": "Daily trigger confirmed", "ENTRY_TRIGGER_DEVELOPING": "Entry trigger developing", "STRONG_CONFLUENCE": "Strong confluence",
         "SETUP_DEVELOPING": "Setup developing", "WEAK_ALIGNMENT": "Weak alignment", "NEUTRAL": "Neutral"}


@dataclass(frozen=True)
class Weights:
    htf: float = 30
    setup: float = 25
    intermediate: float = 20
    entry: float = 15
    risk: float = 10
    htf_split: dict = field(default_factory=lambda: {"1M": 8, "1W": 11, "1D": 11})
    bearish_penalty: float = 10
    against_trend_penalty: float = 10
    strong_score: float = 75
    developing_score: float = 55


WEIGHTS = Weights()


def _ok(c: dict | None) -> bool:
    return bool(c) and c.get("status") == "OK"


def _trigger(ind, cells: dict) -> tuple[str, str] | None:
    for tf in TRIGGER_TFS:
        c = cells.get(tf)
        if _ok(c) and ind.is_trigger(c):
            return tf, c["signal"]["label"]
    return None


def score(ind, cells: dict[str, dict], w: Weights = WEIGHTS) -> dict:
    """`ind`: the rsi or macd module; `cells`: {timeframe: analyse() output} for the timeframes scanned."""
    parts: dict[str, dict] = {}
    reasons: list[str] = []

    got = avail = 0.0
    for tf, wt in w.htf_split.items():
        c = cells.get(tf)
        if not _ok(c):
            reasons.append(f"{tf}: no reading (left out)")
            continue
        share, txt = ind.tf_points(c)
        got, avail = got + wt * share, avail + wt
        reasons.append(f"{tf}: {txt} → {wt * share:.1f}/{wt}")
    if avail:
        parts["htf"] = {"points": got / avail * w.htf, "max": w.htf}

    best, why = None, None
    for tf, mult in (("1D", 1.0), ("1W", 0.8)):
        c = cells.get(tf)
        if _ok(c):
            share = ind.SETUP_POINTS.get(ind.setup_key(c), 0.0) * mult
            if best is None or share > best:
                best, why = share, f"{tf} {c['signal']['label'].lower()}{' (' + c['signal']['detail'] + ')' if c['signal'].get('detail') else ''}"
    if best is not None:
        parts["setup"] = {"points": best * w.setup, "max": w.setup}
        reasons.append(f"setup: {why} → {best * w.setup:.1f}/{w.setup:g}")

    mid = [t for t in INTERMEDIATE if _ok(cells.get(t))]
    if mid:
        share = sum(ind.tf_points(cells[t])[0] for t in mid) / len(mid)
        parts["intermediate"] = {"points": share * w.intermediate, "max": w.intermediate}
        reasons.append(f"intermediate: {', '.join(f'{t} {ind.tf_points(cells[t])[1]}' for t in mid)} → {share * w.intermediate:.1f}/{w.intermediate:g}")

    low = [t for t in LOWER if _ok(cells.get(t))]
    trig = _trigger(ind, cells)
    if low:
        bull = [t for t in low if ind.bullish_tf(cells[t])]
        share = len(bull) / len(low) * 0.6 + (0.4 if trig else 0)
        parts["entry"] = {"points": share * w.entry, "max": w.entry}
        reasons.append(f"entry: {len(bull)}/{len(low)} lower timeframes bullish" + (f"; trigger {trig[1].lower()} on {trig[0]}" if trig else "; no trigger yet")
                       + f" → {share * w.entry:.1f}/{w.entry:g}")

    rk = ind.risk_share(cells.get("1D"))
    if rk:
        parts["risk"] = {"points": rk[0] * w.risk, "max": w.risk}
        reasons.append(f"risk: {rk[1]} → {rk[0] * w.risk:.1f}/{w.risk:g}")

    penalties = []
    bear = [t for t in ("1W", "1D") if ind.bearish_htf(cells.get(t))]
    if bear:
        penalties.append(("bearish", w.bearish_penalty, f"bearish reading on {', '.join(bear)}"))
        if trig or (low and sum(1 for t in low if ind.bullish_tf(cells[t])) >= 2):
            penalties.append(("against_trend", w.against_trend_penalty, "lower timeframes bullish against a bearish daily or weekly"))
    for _, p, t in penalties:
        reasons.append(f"penalty −{p:g}: {t}")

    readable = [t for t in w.htf_split if _ok(cells.get(t))]
    limited = len(readable) < 2
    if limited:
        reasons.append(f"limited history: {', '.join(t for t in w.htf_split if t not in readable)} have too few candles")
    have = sum(p["max"] for p in parts.values())
    total = max(0.0, (sum(p["points"] for p in parts.values()) / have * 100 if have else 0.0) - sum(p for _, p, _ in penalties))
    status, status_why = readiness(ind, cells, total, w)
    return {"score": round(total, 1), "parts": {k: {"points": round(v["points"], 1), "max": v["max"]} for k, v in parts.items()},
            "penalties": [{"kind": k, "points": p, "why": t} for k, p, t in penalties], "coverage": list(parts), "intraday": bool(low),
            "limited_history": limited, "status": status, "status_label": LABEL[status], "stage": STAGE[status],
            "status_reasons": status_why, "reasons": reasons}


def readiness(ind, cells: dict, total: float, w: Weights = WEIGHTS) -> tuple[str, list[str]]:
    d, wk, h1 = cells.get("1D"), cells.get("1W"), cells.get("1H")
    readable = [t for t in ("1M", "1W", "1D") if _ok(cells.get(t))]
    bull = [t for t in readable if ind.bullish_tf(cells.get(t))]
    htf_txt = f"{len(bull)} of {len(readable)} readable higher timeframes bullish" + (
        f" ({', '.join(t for t in ('1M', '1W', '1D') if t not in readable)}: too little history)" if len(readable) < 3 else "")
    constructive = [t for t in ("1D", "1W") if _ok(cells.get(t)) and cells[t]["signal"]["direction"] == "bullish"
                    and ind.SETUP_POINTS.get(ind.setup_key(cells[t]), 0) >= 0.6]
    trig = _trigger(ind, cells)
    prep = [t for t in LOWER if _ok(cells.get(t)) and cells[t]["signal"]["class"] in ind.PREPARING]
    if ind.bearish_htf(d) and ind.bearish_htf(wk):
        return "BEARISH", [f"daily {d['signal']['label'].lower()}", f"weekly {wk['signal']['label'].lower()}"]
    if ind.extended(d):
        return "EXTENDED", ["the daily reading is stretched: wait for it to cool rather than chase"]
    if len(bull) >= 2 and constructive and trig and ind.bullish_tf(h1):
        return "ENTRY_TRIGGER_CONFIRMED", [htf_txt, f"constructive {', '.join(constructive)}", f"trigger: {trig[1].lower()} on {trig[0]}", "1H bullish"]
    if _ok(d) and ind.is_trigger(d):
        return "SETUP_CONFIRMED", [f"daily {d['signal']['label'].lower()}", htf_txt]
    if len(bull) >= 2 and constructive and prep:
        return "ENTRY_TRIGGER_DEVELOPING", [htf_txt, f"constructive {', '.join(constructive)}", f"preparing on {', '.join(prep)}; no trigger yet"]
    if total >= w.strong_score and len(bull) == 3:
        return "STRONG_CONFLUENCE", [f"score {total:.0f} ≥ {w.strong_score:g}", "all three higher timeframes bullish"]
    if total >= w.developing_score and len(bull) >= 2:
        return "SETUP_DEVELOPING", [f"score {total:.0f} ≥ {w.developing_score:g}", htf_txt]
    if len(bull) <= 1:
        return "WEAK_ALIGNMENT", [htf_txt]
    return "NEUTRAL", [htf_txt, "no setup rule met"]
