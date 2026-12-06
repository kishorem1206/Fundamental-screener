"""Multi-timeframe confluence score (0–100) and entry readiness (brief §7, §8, §12), from one stock's ten
classified timeframes (scan.py). A research ranking of technical alignment, not a prediction or a buy call.

SCORE: five parts, weights in `Weights` (configurable; brief's suggested split). Every point comes with a reason.
  Higher timeframe context (30)  1M 8, 1W 11, 1D 11. Each timeframe earns: middle band rising 50%, price at or above
                                 the middle band 30%, price not in the bottom fifth of the bands (%B ≥ 0.2) 20%.
                                 A bearish class there (breakdown, lower band pressure) earns nothing.
  Setup quality (25)             the better of the daily setup (weight 1) and the weekly setup (weight 0.8), from a
                                 fixed table per class (SETUP_POINTS); a squeeze earns its points only with a rising
                                 weekly or daily middle band (a squeeze has no direction of its own), plus up to 20%
                                 more for a tighter squeeze.
  Momentum (20)                  daily 5-candle price change > 0 (25%), RSI(14) daily 50–70 (25%; 70–80 half; above 80
                                 none: stretched), 4H/2H/1H middle bands rising (each ~17%).
  Volume (15)                    daily relative volume (≥ 1.5 full, ≥ 1.0 half); on a breakout or release, its volume flag
                                 (strong full, normal half, unconfirmed none); in a squeeze, quiet volume (≤ 0.8) is
                                 the healthy kind and earns the volume part.
  Entry refinement (10)          30M/15M/10M/5M: price at or above a rising or flat middle band (each 15%), and a lower
                                 timeframe trigger: a bullish breakout that is not extended, a bullish squeeze
                                 release or a recovering pullback on 15M/10M/5M (40%).
  Penalties                      extension (a 1D or 4H breakout marked extended, or daily %B > 1.2): −10; lower
                                 timeframes bullish against a bearish daily or weekly: −10 (§12).

MISSING DATA is never counted as bullish or bearish: a part with no data is left out and the score is scaled to the
parts that exist (`coverage` says which). A stock without intraday candles is scored on 1M/1W/1D only, and says so.
A stock with fewer than two readable higher timeframes (a recent listing: too few monthly/weekly candles) is marked
`limited_history`: its score rests on the daily chart alone, so the screen hides it by default (212 stocks, 20 Nov 2026).

ENTRY READINESS (explainable rules, checked in this order; the score alone never makes an entry):
  Bearish                    daily breakdown or lower band pressure with a falling weekly middle band, or a bearish
                             daily squeeze release.
  Extended / Chase risk      the extension penalty applies.
  Entry trigger confirmed    higher timeframes bullish (2+ of 1M/1W/1D), a constructive daily or weekly setup, a lower
                             timeframe trigger (see above), and 1H at or above its middle band.
  Breakout confirmed         daily breakout confirmed.
  Entry trigger developing   higher timeframes bullish, constructive daily/weekly setup, and a lower timeframe squeeze
                             or approaching pullback, without a trigger yet.
  Strong confluence          score ≥ 75, all three higher timeframes bullish.
  Pullback entry watch       daily middle band pullback, higher timeframes bullish.
  Breakout watch             daily bullish squeeze release, a daily squeeze in the top fifth of the bands, or a
                             developing daily breakout.
  Squeeze watch              daily or weekly squeeze or squeeze building.
  Setup developing           score ≥ 55, higher timeframes bullish.
  Weak alignment             at most one higher timeframe bullish.
  Neutral                    otherwise.
Each status sits in one of the brief's five stages: research candidate, setup developing, entry approaching, entry
trigger confirmed, already extended (plus bearish).
"""
from __future__ import annotations

from dataclasses import dataclass, field

LOWER = ("30M", "15M", "10M", "5M")
TRIGGER_TFS = ("15M", "10M", "5M")
CONSTRUCTIVE = {"SQUEEZE", "SQUEEZE_BUILDING", "SQUEEZE_RELEASE", "BULLISH_BREAKOUT", "UPPER_BAND_RIDE", "MIDDLE_BAND_PULLBACK"}
BEARISH = {"BEARISH_BREAKDOWN", "LOWER_BAND_PRESSURE"}

SETUP_POINTS = {  # share of the setup part, per class (and detail)
    "SQUEEZE_RELEASE:bullish": 1.0, "BULLISH_BREAKOUT:confirmed": 1.0, "MIDDLE_BAND_PULLBACK:recovering": 0.9,
    "SQUEEZE": 0.8, "UPPER_BAND_RIDE": 0.8, "BULLISH_BREAKOUT:developing": 0.75, "MIDDLE_BAND_PULLBACK:approaching": 0.6,
    "SQUEEZE_BUILDING": 0.5, "BAND_EXPANSION:bullish": 0.5, "BULLISH_BREAKOUT:extended": 0.3, "LOWER_BAND_REVERSAL_WATCH": 0.3,
    "NEUTRAL": 0.2, "SQUEEZE_RELEASE:neutral": 0.3,
}

STAGE = {
    "BEARISH": "Bearish", "EXTENDED": "Already extended", "ENTRY_TRIGGER_CONFIRMED": "Entry trigger confirmed",
    "BREAKOUT_CONFIRMED": "Entry trigger confirmed", "ENTRY_TRIGGER_DEVELOPING": "Entry approaching", "STRONG_CONFLUENCE": "Entry approaching",
    "PULLBACK_ENTRY_WATCH": "Entry approaching", "BREAKOUT_WATCH": "Setup developing", "SQUEEZE_WATCH": "Setup developing",
    "SETUP_DEVELOPING": "Setup developing", "WEAK_ALIGNMENT": "Research candidate", "NEUTRAL": "Research candidate",
}
LABEL = {
    "BEARISH": "Bearish", "EXTENDED": "Extended / chase risk", "ENTRY_TRIGGER_CONFIRMED": "Entry trigger confirmed",
    "BREAKOUT_CONFIRMED": "Breakout confirmed", "ENTRY_TRIGGER_DEVELOPING": "Entry trigger developing", "STRONG_CONFLUENCE": "Strong confluence",
    "PULLBACK_ENTRY_WATCH": "Pullback entry watch", "BREAKOUT_WATCH": "Breakout watch", "SQUEEZE_WATCH": "Squeeze watch",
    "SETUP_DEVELOPING": "Setup developing", "WEAK_ALIGNMENT": "Weak alignment", "NEUTRAL": "Neutral",
}


@dataclass(frozen=True)
class Weights:
    htf: float = 30
    setup: float = 25
    momentum: float = 20
    volume: float = 15
    entry: float = 10
    htf_split: dict = field(default_factory=lambda: {"1M": 8, "1W": 11, "1D": 11})
    extension_penalty: float = 10
    against_trend_penalty: float = 10
    strong_score: float = 75
    developing_score: float = 55


WEIGHTS = Weights()


def _key(cell: dict | None) -> str | None:
    if not cell:
        return None
    sig, d, det = cell["signal"], cell["direction"], (cell.get("detail") or "")
    if sig in ("SQUEEZE_RELEASE", "BAND_EXPANSION"):
        return f"{sig}:{d}"
    if sig == "BULLISH_BREAKOUT":
        return f"{sig}:{det.split(';')[0]}"
    if sig == "MIDDLE_BAND_PULLBACK":
        return f"{sig}:{'recovering' if det == 'recovering' else 'approaching'}"
    return sig


def _ok(cell: dict | None) -> bool:
    return bool(cell) and cell["signal"] != "INSUFFICIENT_DATA"


def bullish_tf(cell: dict | None) -> bool:
    """A timeframe in a bullish structure: rising middle band with price at or above it, and no bearish class."""
    if not _ok(cell):
        return False
    m = cell["metrics"]
    return cell["signal"] not in BEARISH and m.get("middle_direction") == "Rising" and (m.get("percent_b") or 0) >= 0.5


def _trigger(cells: dict) -> tuple[str, str] | None:
    for tf in TRIGGER_TFS:
        k = _key(cells.get(tf))
        if k in ("BULLISH_BREAKOUT:confirmed", "BULLISH_BREAKOUT:developing", "SQUEEZE_RELEASE:bullish", "MIDDLE_BAND_PULLBACK:recovering"):
            return tf, k
    return None


def score(cells: dict[str, dict], w: Weights = WEIGHTS) -> dict:
    """`cells`: {timeframe: {signal, direction, detail, metrics}} for whatever timeframes were scanned."""
    parts: dict[str, dict] = {}
    reasons: list[str] = []

    # higher timeframe context
    got = avail = 0.0
    for tf, wt in w.htf_split.items():
        c = cells.get(tf)
        if not _ok(c):
            reasons.append(f"{tf}: no reading (left out)")
            continue
        m, share = c["metrics"], 0.0
        avail += wt
        if c["signal"] not in BEARISH:
            share += 0.5 if m.get("middle_direction") == "Rising" else 0
            share += 0.3 if (m.get("percent_b") or 0) >= 0.5 else 0
            share += 0.2 if (m.get("percent_b") or 0) >= 0.2 else 0
        got += wt * share
        reasons.append(f"{tf}: middle band {(m.get('middle_direction') or '—').lower()}, %B {m.get('percent_b')} → {wt * share:.1f}/{wt}")
    if avail:
        parts["htf"] = {"points": got / avail * w.htf, "max": w.htf}

    # setup quality
    best, why = None, None
    for tf, mult in (("1D", 1.0), ("1W", 0.8)):
        c = cells.get(tf)
        if not _ok(c):
            continue
        k = _key(c)
        share = SETUP_POINTS.get(k, 0.0)
        if c["signal"] in ("SQUEEZE", "SQUEEZE_BUILDING"):
            direction_ok = any(bullish_tf(cells.get(t)) for t in ("1W", "1D")) or any((cells.get(t) or {}).get("metrics", {}).get("middle_direction") == "Rising" for t in ("1W", "1D"))
            share = share * (1 + 0.2 * (1 - (c["metrics"].get("bandwidth_percentile") or 100) / 100)) if direction_ok else 0.2
        share *= mult
        if best is None or share > best:
            best, why = share, f"{tf} {c['signal'].replace('_', ' ').lower()}{' (' + c['detail'] + ')' if c.get('detail') else ''}"
    if best is not None:
        parts["setup"] = {"points": min(best, 1.0) * w.setup, "max": w.setup}
        reasons.append(f"setup: {why} → {min(best, 1.0) * w.setup:.1f}/{w.setup:g}")

    # momentum
    d = cells.get("1D")
    mom_got = mom_avail = 0.0
    if _ok(d):
        dm = d["metrics"]
        mom_avail += 0.5
        mom_got += 0.25 if (dm.get("momentum_5_pct") or 0) > 0 else 0
        rsi = dm.get("rsi14")
        mom_got += 0 if rsi is None else 0.25 if 50 <= rsi <= 70 else 0.125 if 70 < rsi <= 80 else 0
        reasons.append(f"momentum: daily 5-candle change {dm.get('momentum_5_pct')}%, RSI(14) {rsi}")
    for tf in ("4H", "2H", "1H"):
        c = cells.get(tf)
        if _ok(c):
            mom_avail += 0.5 / 3
            mom_got += 0.5 / 3 if c["metrics"].get("middle_direction") == "Rising" else 0
    if mom_avail:
        parts["momentum"] = {"points": mom_got / mom_avail * w.momentum, "max": w.momentum}

    # volume
    if _ok(d):
        dm, sig = d["metrics"], d["signal"]
        rv = dm.get("relative_volume")
        if rv is not None:
            if sig in ("SQUEEZE", "SQUEEZE_BUILDING"):
                share = 1.0 if rv <= 0.8 else 0.5
                note = f"quiet volume in a squeeze ({rv})" if rv <= 0.8 else f"volume {rv} in a squeeze"
            elif sig in ("BULLISH_BREAKOUT", "SQUEEZE_RELEASE"):
                flag = dm.get("volume_flag")
                share = {"strong": 1.0, "normal": 0.5}.get(flag, 0.0)
                note = f"{sig.replace('_', ' ').lower()} volume {flag} ({rv})"
            else:
                share = 1.0 if rv >= 1.5 else 0.5 if rv >= 1.0 else 0.2
                note = f"daily relative volume {rv}"
            parts["volume"] = {"points": share * w.volume, "max": w.volume}
            reasons.append(f"volume: {note} → {share * w.volume:.1f}/{w.volume:g}")

    # entry refinement
    lower = [t for t in LOWER if _ok(cells.get(t))]
    if lower:
        share = sum(0.15 for t in lower if (cells[t]["metrics"].get("percent_b") or 0) >= 0.5 and cells[t]["metrics"].get("middle_direction") in ("Rising", "Flat"))
        share = share / (0.15 * len(lower)) * 0.6
        trig = _trigger(cells)
        share += 0.4 if trig else 0
        parts["entry"] = {"points": share * w.entry, "max": w.entry}
        reasons.append(f"entry: lower timeframes at or above the middle band {sum(1 for t in lower if (cells[t]['metrics'].get('percent_b') or 0) >= 0.5)}/{len(lower)}"
                       + (f"; trigger {trig[1].replace('_', ' ').lower()} on {trig[0]}" if trig else "; no trigger yet") + f" → {share * w.entry:.1f}/{w.entry:g}")

    # penalties
    penalties = []
    extended = any((cells.get(t) or {}).get("metrics", {}).get("extended") for t in ("1D", "4H")) or ((_ok(d) and (d["metrics"].get("percent_b") or 0) > 1.2))
    if extended:
        penalties.append(("extension", w.extension_penalty, "extended breakout or daily %B above 1.2: chase risk"))
    htf_bear = any(_ok(cells.get(t)) and cells[t]["signal"] in BEARISH for t in ("1W", "1D"))
    if htf_bear and (_trigger(cells) or sum(1 for t in lower if cells[t]["direction"] == "bullish") >= 2):
        penalties.append(("against_trend", w.against_trend_penalty, "lower timeframes bullish against a bearish daily or weekly"))
    for _, p, txt in penalties:
        reasons.append(f"penalty −{p:g}: {txt}")

    readable = [t for t in w.htf_split if _ok(cells.get(t))]
    limited = len(readable) < 2
    if limited:
        missing = [t for t in w.htf_split if t not in readable]
        reasons.append(f"limited history: {', '.join(missing)} have too few candles; the score rests on {', '.join(readable) or 'no'} higher timeframe")
    have = sum(p["max"] for p in parts.values())
    raw = sum(p["points"] for p in parts.values())
    total = max(0.0, (raw / have * 100 if have else 0.0) - sum(p for _, p, _ in penalties))
    coverage = [k for k in ("htf", "setup", "momentum", "volume", "entry") if k in parts]
    status, status_why = readiness(cells, total, extended, w)
    return {"score": round(total, 1), "parts": {k: {"points": round(v["points"], 1), "max": v["max"]} for k, v in parts.items()},
            "penalties": [{"kind": k, "points": p, "why": t} for k, p, t in penalties], "coverage": coverage,
            "intraday": bool(lower), "limited_history": limited, "status": status, "status_label": LABEL[status], "stage": STAGE[status],
            "status_reasons": status_why, "reasons": reasons}


def readiness(cells: dict, total: float, extended: bool, w: Weights = WEIGHTS) -> tuple[str, list[str]]:
    d, wk, h1 = cells.get("1D"), cells.get("1W"), cells.get("1H")
    htf_bull = sum(1 for t in ("1M", "1W", "1D") if bullish_tf(cells.get(t)))
    dk, wkk = _key(d), _key(wk)
    setup = (_ok(d) and d["signal"] in CONSTRUCTIVE and d["direction"] != "bearish") or (_ok(wk) and wk["signal"] in CONSTRUCTIVE and wk["direction"] != "bearish")
    trig = _trigger(cells)
    lower_prep = any(_ok(cells.get(t)) and (cells[t]["signal"] in ("SQUEEZE", "SQUEEZE_BUILDING") or _key(cells[t]) == "MIDDLE_BAND_PULLBACK:approaching") for t in LOWER)
    readable = [t for t in ("1M", "1W", "1D") if _ok(cells.get(t))]
    short = [t for t in ("1M", "1W", "1D") if t not in readable]
    htf_txt = f"{htf_bull} of {len(readable)} readable higher timeframes bullish" + (f" ({', '.join(short)}: too little history)" if short else "")
    if _ok(d) and (d["signal"] in BEARISH and _ok(wk) and wk["metrics"].get("middle_direction") == "Falling" or dk == "SQUEEZE_RELEASE:bearish"):
        return "BEARISH", [f"daily {d['signal'].replace('_', ' ').lower()}", "weekly middle band falling" if d["signal"] in BEARISH else "bearish daily release"]
    if extended:
        return "EXTENDED", ["extended breakout or daily %B above 1.2: wait for a pullback rather than chase"]
    if htf_bull >= 2 and setup and trig and _ok(h1) and (h1["metrics"].get("percent_b") or 0) >= 0.5:
        return "ENTRY_TRIGGER_CONFIRMED", [htf_txt, f"constructive setup ({dk or wkk})", f"trigger: {trig[1].replace('_', ' ').lower()} on {trig[0]}", "1H at or above its middle band"]
    if dk == "BULLISH_BREAKOUT:confirmed":
        return "BREAKOUT_CONFIRMED", ["daily close above the upper band, confirmed", htf_txt]
    if htf_bull >= 2 and setup and lower_prep:
        return "ENTRY_TRIGGER_DEVELOPING", [htf_txt, f"constructive setup ({dk or wkk})", "a lower timeframe is consolidating or pulling back; no trigger yet"]
    if total >= w.strong_score and htf_bull == 3:
        return "STRONG_CONFLUENCE", [f"score {total:.0f} ≥ {w.strong_score:g}", "all three higher timeframes bullish"]
    if dk and dk.startswith("MIDDLE_BAND_PULLBACK") and htf_bull >= 2:
        return "PULLBACK_ENTRY_WATCH", ["daily pullback to a rising middle band", htf_txt]
    if dk == "SQUEEZE_RELEASE:bullish" or (dk == "SQUEEZE" and (d["metrics"].get("percent_b") or 0) >= 0.8) or dk == "BULLISH_BREAKOUT:developing":
        return "BREAKOUT_WATCH", [f"daily {d['signal'].replace('_', ' ').lower()}{' (' + d['detail'] + ')' if d.get('detail') else ''}"]
    if (dk in ("SQUEEZE", "SQUEEZE_BUILDING")) or (wkk in ("SQUEEZE", "SQUEEZE_BUILDING")):
        return "SQUEEZE_WATCH", [f"{'daily' if dk in ('SQUEEZE', 'SQUEEZE_BUILDING') else 'weekly'} volatility compressed; direction not yet decided"]
    if total >= w.developing_score and htf_bull >= 2:
        return "SETUP_DEVELOPING", [f"score {total:.0f} ≥ {w.developing_score:g}", htf_txt]
    if htf_bull <= 1:
        return "WEAK_ALIGNMENT", [htf_txt]
    return "NEUTRAL", [htf_txt, "no setup rule met"]
