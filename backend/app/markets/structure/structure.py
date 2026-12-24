"""An index's price state, what it means alongside relative strength, and the market's
condition. Price and relative strength stay separate: an index can lead the market while
falling, and these labels never treat one as the other. Rules are in the plan document,
section 7. The first rule that fits wins."""
from __future__ import annotations

import numpy as np
import pandas as pd

from app.markets.structure import rs, settings
from app.technical.stages.indicators import _rsi
from app.technical.trendlines import engine

BREAKOUT, BREAKDOWN, UPTREND, DOWNTREND, PULLBACK, CONSOLIDATION = "Breakout", "Breakdown", "Uptrend", "Downtrend", "Pullback", "Consolidation"
EMERGING, LEADER, WEAKENING_LEADER, IMPROVING, UNDERPERFORMING, LAGGING, CONSOLIDATING = (
    "Emerging Leader", "Leading", "Weakening Leader", "Improving", "Avoid / Underperforming", "Lagging", "Consolidating")
NEW, PERSISTENT, RECOVERING = "NEW", "PERSISTENT", "RECOVERING"
STRONG_BULLISH, BULLISH, MARKET_CONSOLIDATION, MARKET_WEAKENING, BEARISH = "Strong Bullish", "Bullish", "Consolidation", "Weakening", "Bearish"


def _swings(bars: engine.Bars) -> tuple[list, list]:
    """(swing highs, swing lows) as (known on bar, value). A swing is known only after the
    candles to its right have printed, so a date sees only the swings it could have seen."""
    cfg, right = settings.PIVOTS, settings.PIVOTS["pivot_right"]
    highs = [(known, h) for _, h, known in engine.pivot_highs(bars, engine.atr(bars), cfg)]
    return highs, [(i + right, low) for i, low in engine.pivot_lows(bars, cfg, len(bars) - 1)]


def _two_before(swings: list, t: int) -> list[float]:
    return [v for known, v in swings if known <= t][-2:]


def _fresh(level: np.ndarray, close: np.ndarray, t: int, bars: int, sign: int) -> float | None:
    """The level crossed within the last `bars`, if price is still beyond it."""
    for j in range(t, max(t - bars, -1), -1):
        if not np.isnan(level[j]) and sign * close[j] > sign * level[j]:
            return float(level[j]) if sign * close[t] > sign * level[j] else None
    return None


def states(frame: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """`frame`: high, low, close by day. One state and reason per day, once there is enough history."""
    h, low, c = frame["high"].fillna(frame["close"]), frame["low"].fillna(frame["close"]), frame["close"]
    fast, slow = c.rolling(int(cfg["fast_ma"])).mean(), c.rolling(int(cfg["slow_ma"])).mean()
    span, slope = int(cfg["range_bars"]), int(cfg["slope_bars"])
    top, bottom = h.shift(1).rolling(span).max().to_numpy(), low.shift(1).rolling(span).min().to_numpy()
    close, f, s = c.to_numpy(float), fast.to_numpy(float), slow.to_numpy(float)
    bars = engine.Bars(list(map(str, frame.index)), close, h.to_numpy(float), low.to_numpy(float), close, np.zeros(len(close)))
    swing_highs, swing_lows = _swings(bars)
    strength, fresh = _rsi(close, 14), int(cfg["fresh_bars"])
    out = []
    for t in range(len(close)):
        if np.isnan(s[t]) or t < slope or np.isnan(s[t - slope]):
            out.append((None, None))
            continue
        fast_up, slow_up = f[t] > f[t - slope], s[t] > s[t - slope]
        lows, highs = _two_before(swing_lows, t), _two_before(swing_highs, t)
        where = f"Close {close[t]:,.0f}, {int(cfg['fast_ma'])}-day {f[t]:,.0f}, {int(cfg['slow_ma'])}-day {s[t]:,.0f}, RSI {strength[t]:.0f}."
        up, down = _fresh(top, close, t, fresh, 1), _fresh(bottom, close, t, fresh, -1)
        if up is not None:
            out.append((BREAKOUT, f"Closed above the {span}-day high of {up:,.0f} within {fresh} days and is still above it. {where}"))
        elif down is not None:
            out.append((BREAKDOWN, f"Closed below the {span}-day low of {down:,.0f} within {fresh} days and is still below it. {where}"))
        elif close[t] > f[t] > s[t] and fast_up and len(lows) == 2 and lows[1] > lows[0] and strength[t] >= 50:
            out.append((UPTREND, f"Above both rising averages, with higher swing lows. {where}"))
        elif close[t] < f[t] < s[t] and not fast_up and len(highs) == 2 and highs[1] < highs[0] and strength[t] < 50:
            out.append((DOWNTREND, f"Below both averages, with the fast one falling and lower swing highs. {where}"))
        elif close[t] > s[t] and close[t] < f[t] and slow_up:
            out.append((PULLBACK, f"Under the fast average but above a rising slow one. {where}"))
        else:
            out.append((CONSOLIDATION, f"No clear trend or fresh break. {where}"))
    return pd.DataFrame(out, index=frame.index, columns=["price_state", "state_reason"])


def opportunity(quadrant: str, state: str | None, ratio: float, ratio_rising: bool, cfg: dict) -> tuple[str, str]:
    """(label, why). A research classification of an index, from its two separate readings."""
    fell = state in (BREAKDOWN, DOWNTREND)
    if quadrant == rs.IMPROVING and ratio_rising and state in (BREAKOUT, UPTREND):
        return EMERGING, f"Relative strength is below the market but rising, and price is in {state.lower()}."
    if quadrant == rs.LEADING and not fell:
        return LEADER, "Ahead of the benchmark with momentum still rising, and price is not breaking down."
    if quadrant == rs.WEAKENING:
        return WEAKENING_LEADER, "Still ahead of the benchmark, but its relative momentum has turned down."
    if quadrant == rs.IMPROVING:
        return IMPROVING, "Behind the benchmark, but its relative momentum has turned up."
    if quadrant == rs.LAGGING and fell:
        return UNDERPERFORMING, f"Behind the benchmark with falling momentum, and price is in {state.lower()}."
    if quadrant == rs.LAGGING and ratio < cfg["lagging_floor"]:
        return LAGGING, f"Behind the benchmark, with RS-Ratio under {cfg['lagging_floor']:g} and falling momentum."
    if quadrant == rs.LEADING:
        return CONSOLIDATING, f"Ahead of the benchmark, but its own price is in {state.lower()}."
    if quadrant == rs.LAGGING:
        return CONSOLIDATING, f"Slightly behind the benchmark, with RS-Ratio of {cfg['lagging_floor']:g} or more."
    return CONSOLIDATING, "Close to the benchmark, with no clear relative trend."


def weakening_kinds(quadrants: pd.Series, new_bars: int) -> list[str | None]:
    """For each day: newly or persistently weakening, or a leader recovering from it."""
    out: list[str | None] = []
    run, since = 0, None
    for q in quadrants:
        if q == rs.WEAKENING:
            run, since = run + 1, 0
            out.append(NEW if run <= new_bars else PERSISTENT)
            continue
        run = 0
        since = None if since is None else since + 1
        out.append(RECOVERING if q == rs.LEADING and since is not None and since <= new_bars else None)
        if q != rs.LEADING:
            since = None
    return out


def condition(price: dict, breadth: dict, cfg: dict) -> tuple[str, list[str]]:
    """The market as a whole. `price`: close, fast and slow averages and whether each is rising,
    on the Nifty 500. `breadth`: share of stocks above each average, highs and lows lately."""
    c, f, s = price["close"], price["fast"], price["slow"]
    above_f, above_s, highs, lows = breadth["above_fast"], breadth["above_slow"], breadth["highs"], breadth["lows"]
    days = int(cfg["highs_lows_bars"])
    facts = [f"Nifty 500 {c:,.0f}, {'above' if c > s else 'below'} its {'rising' if price['slow_up'] else 'falling'} {int(cfg['slow_ma'])}-day of {s:,.0f}.",
             f"{above_s:.0f}% of stocks are above their {int(cfg['slow_ma'])}-day and {above_f:.0f}% above their {int(cfg['fast_ma'])}-day.", f"{highs} new highs against {lows} new lows over {days} days."]
    if c > f and c > s and price["fast_up"] and price["slow_up"] and min(above_f, above_s) >= cfg["strong_pct"] and highs > lows:
        return STRONG_BULLISH, facts
    if c < s and not price["slow_up"] and above_s < cfg["weak_pct"]:
        return BEARISH, facts
    if c > s and (above_f < cfg["weak_pct"] or lows > highs):
        return MARKET_WEAKENING, facts
    if c > s and above_s >= cfg["bullish_pct"]:
        return BULLISH, facts
    return MARKET_CONSOLIDATION, facts


def decided_by(label: str, breadth: dict, cfg: dict) -> str:
    """The rule in `condition` that gave this label, in words. `breadth` as there; it tells which half of the weakening rule fits."""
    fast, slow, days = int(cfg["fast_ma"]), int(cfg["slow_ma"]), int(cfg["highs_lows_bars"])
    if label == STRONG_BULLISH:
        return f"the Nifty 500 is above its rising {fast}-day and {slow}-day averages, at least {cfg['strong_pct']:g}% of stocks are above each of theirs, and new highs outnumber new lows"
    if label == BEARISH:
        return f"the Nifty 500 is below its falling {slow}-day average and under {cfg['weak_pct']:g}% of stocks are above theirs"
    if label == BULLISH:
        return f"the Nifty 500 is above its {slow}-day average and at least {cfg['bullish_pct']:g}% of stocks are above theirs"
    if label == MARKET_WEAKENING:
        why = [f"under {cfg['weak_pct']:g}% of stocks are above their {fast}-day average"] * (breadth["above_fast"] < cfg["weak_pct"]) + [f"new lows outnumber new highs over {days} days"] * (breadth["lows"] > breadth["highs"])
        return f"the Nifty 500 is above its {slow}-day average, but {' and '.join(why)}" if why else ""
    return "none of the app’s other conditions fits"
