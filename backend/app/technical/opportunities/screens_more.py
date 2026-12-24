"""The remaining opportunity screens (phase 3 of the expansion). Same shape and the same rule as screens.py: no
indicator is computed here; each reads the stored daily structure (`ds`), the Bollinger scan, the RSI/MACD scan, the
trendline scores and the stage scan. Overlapping ideas are merged rather than repeated:
  tight consolidation + ATR compression       one screen (consolidation)
  MACD reversal + momentum reversal           one screen (macd_reversal)
  entry trigger developing, LTF confirmation  views of the refined list (built in build.py, not here)
"""
from __future__ import annotations

from app.technical.bollinger.confluence import bullish_tf
from app.technical.opportunities.categories import _n, _rs, base, clamp, extension, liquid, ok
from app.technical.opportunities.rules import Settings, given
from app.technical.opportunities.screens import _f, _stage_words, _volume_evidence


def _item(st: dict, tf: str, label: str, parts: dict, why: list, pending: list, invalid: list, cols: dict, **extra) -> dict:
    return {**base(st, tf), "label": label, "score": round(sum(parts.values()), 1), "parts": {k: round(v, 1) for k, v in parts.items()},
            "why": [w for w in why if w], "pending": [p for p in pending if p], "invalidation": [i for i in invalid if i], "cols": cols, **extra}


def _ds(st: dict) -> dict:
    return st.get("ds") or {}


def _stage(st: dict) -> int | None:
    return (st.get("stage") or {}).get("stage")


def _htf(st: dict) -> float:
    """0–1: weekly Stage 2 counts most, then a bullish weekly and monthly Bollinger structure."""
    return clamp((0.5 if _stage(st) == 2 else 0) + (0.3 if bullish_tf(st["bb"].get("1W")) else 0) + (0.2 if bullish_tf(st["bb"].get("1M")) else 0))


def _daily_ext(st: dict) -> str:
    d = st["bb"].get("1D")
    return extension(d["metrics"]) if ok(d) else "Low"


# ── Pre-breakout ──────────────────────────────────────────────────────────────────────────────────────────────────
def resistance_watch(st: dict, cfg: Settings) -> dict | None:
    ds = _ds(st)
    res = ds.get("resistance") or {}
    if not res or res.get("state") == "below" or not liquid(st, cfg):
        return None
    state = res["state"]
    fresh = state in ("developing", "confirmed") and (res.get("broken_ago") or 0) <= 5
    if state in ("developing", "confirmed") and not fresh:
        return None                     # an older breakout belongs to the retest and trend lists, not here
    label = {"approaching": "Resistance approaching", "developing": "Breakout developing", "confirmed": "Breakout confirmed",
             "retest": "Breakout retest", "failed": "Failed breakout"}[state]
    ev = _volume_evidence(st)
    hl = bool(ds.get("higher_lows"))
    tight = (ds.get("atr_change_20_pct") or 0) < 0
    dist = res.get("dist_pct") or 0
    parts = {
        "closeness": 25 * clamp(1 - abs(dist) / 5) if state == "approaching" else 20,
        "touches": 15 * clamp(((res.get("touches") or 2) - 1) / 3),
        "higher_lows": 15 if hl else 0,
        "volume": 15 * clamp(len(ev) / 3) if state == "approaching" else 15 * clamp(((res.get("break_volume") or 0) - 0.8) / 1.2),
        "contraction": 10 if tight else 0,
        "higher_trend": 20 * _htf(st),
    }
    if state == "failed":
        parts = {k: 0.0 for k in parts}
    why = [f"horizontal resistance {_rs(res.get('top'))} ({res.get('touches')} swing highs within 1.5%, {res.get('first_touch')} → {res.get('last_touch')}, zone {res.get('age_sessions')} sessions old)",
           f"{label.lower()}: close {_rs(ds.get('close'))}, {_n(dist)}% from the zone" + (f"; first close above on {res.get('break_date')} ({res.get('broken_ago')} sessions ago), {res.get('closes_above')} closes above, break-day volume {_n(res.get('break_volume'))}×" if res.get("break_date") else ""),
           f"price structure: {'higher lows' if hl else 'no higher lows'}; ATR {'contracting' if tight else 'not contracting'} ({_n(ds.get('atr_change_20_pct'), 1)}% over 20 sessions)",
           f"volume: {'; '.join(ev) if ev else 'no sign of participation building'}", f"higher timeframe: {_stage_words(st.get('stage'))}"]
    pending = {"approaching": [f"a daily close above {_rs(res.get('top'))} on relative volume of 1.5 or more"],
               "developing": ["a second close above the zone, or one on relative volume of 1.5 or more"],
               "retest": ["the zone holding as support with a close back up and away"]}.get(state, [])
    return _item(st, "1D", label, parts, why, pending, [f"a daily close below {_rs((res.get('top') or 0) * 0.99)}" if state != "approaching" else f"a close below the latest swing low {_rs(ds.get('last_swing_low'))}"],
                 {"level": res.get("top"), "touches": res.get("touches"), "dist_pct": dist, "age": res.get("age_sessions"), "broken_ago": res.get("broken_ago"),
                  "break_volume": res.get("break_volume"), "higher_lows": hl, "evidence": len(ev), "last_completed": ds.get("as_of")}, rankable=state != "failed")


def consolidation(st: dict, cfg: Settings) -> dict | None:
    """Tight consolidation and ATR compression, one screen: low ATR for its own history, a narrow range, quieter volume."""
    ds = _ds(st)
    if not ds or ds.get("atr_percentile") is None or not liquid(st, cfg):
        return None
    pctl, run, rng = ds["atr_percentile"], ds.get("atr_compressed_sessions") or 0, ds.get("range20_pct")
    if not (pctl <= 25 and (run >= 5 or (rng is not None and rng <= 8))):
        return None
    d = st["bb"].get("1D")
    bwp = d["metrics"].get("bandwidth_percentile") if ok(d) else None
    dry = ds.get("last5_vs_50")
    near_res = (ds.get("resistance") or {}).get("state") == "approaching"
    above50, s200 = ds.get("above_sma50"), ds.get("above_sma200")
    deteriorating = (s200 is False and (ds.get("sma50_slope_pct") or 0) < 0) or (not ds.get("higher_lows") and (ds.get("dist_52w_high_pct") or 0) < -30)
    if deteriorating:
        label = "Deteriorating (weak trend)"
    elif near_res:
        label = "Consolidating below resistance"
    elif above50 and given(ds.get("dist_52w_high_pct"), -99) >= -15:
        label = "Constructive, in an uptrend"
    else:
        label = "Contracting, trend unclear"
    parts = {
        "atr_low": 25 * clamp((25 - pctl) / 25 + 0.2),
        "duration": 15 * clamp(run / 20),
        "range": 15 * clamp(1 - ((rng or 20) - 3) / 12),
        "bands": 10 * clamp((30 - (bwp if bwp is not None else 30)) / 30),
        "volume": 10 if dry is not None and dry < 0.8 else 5 if dry is not None and dry < 1 else 0,
        "structure": 15 if label.startswith(("Constructive", "Consolidating")) else 0,
        "higher_trend": 10 * _htf(st),
    }
    why = [f"ATR {_rs(ds.get('atr'))} = {_n(ds.get('atr_pct'), 2)}% of price, percentile {_n(pctl, 0)} of the last year; {_n(ds.get('atr_change_20_pct'), 1)}% over 20 sessions",
           f"compressed (lowest quarter of its year) for {run} sessions in a row; 20-session range {_n(rng, 1)}%",
           f"Bollinger bandwidth percentile {_n(bwp, 0)}; volume of the last 5 sessions {_n(dry)}× the 50 before",
           f"{label.lower()}: {'above' if above50 else 'below'} the 50-day, {'above' if s200 else 'below'} the 200-day, {_n(ds.get('dist_52w_high_pct'), 1)}% from the 52-week high"
           + ("; just below horizontal resistance" if near_res else ""),
           "low volatility says a move may be near, not its direction"]
    return _item(st, "1D", label, parts, why, ["volatility expanding: a close out of the 20-session range on volume"],
                 [f"a close below the 20-session low (structure breaking down)"],
                 {"atr": ds.get("atr"), "atr_pct": ds.get("atr_pct"), "atr_percentile": pctl, "atr_change": ds.get("atr_change_20_pct"), "duration": run,
                  "range20": rng, "bw_percentile": bwp, "dry_up": dry, "last_completed": ds.get("as_of")}, rankable=not deteriorating)


# ── Momentum & strength ───────────────────────────────────────────────────────────────────────────────────────────
def fresh_breakouts(st: dict, cfg: Settings) -> dict | None:
    ds = _ds(st)
    if not ds or not liquid(st, cfg):
        return None
    events = []        # (kind, sessions ago, level, break-day volume)
    res = ds.get("resistance") or {}
    if res.get("state") in ("developing", "confirmed") and given(res.get("broken_ago"), 99) <= 3:
        events.append(("horizontal resistance", res["broken_ago"], res.get("top"), res.get("break_volume")))
    if ds.get("range_break_ago") is not None and ds["range_break_ago"] <= 3:
        events.append(("20-session range", ds["range_break_ago"], ds.get("range_level"), ds.get("range_break_volume")))
    if ds.get("swing_break_ago") is not None and ds["swing_break_ago"] <= 3:
        events.append(("previous swing high", ds["swing_break_ago"], ds.get("swing_level"), ds.get("swing_break_volume")))
    if ds.get("new_high_ago") is not None and ds["new_high_ago"] <= 3:
        events.append(("52-week high", ds["new_high_ago"], ds.get("high_52w"), ds.get("rvol") if ds["new_high_ago"] == 0 else None))
    tl = (st.get("tl") or {}).get("1D")
    if tl and tl["status"] in ("BREAKING_OUT", "CONFIRMED"):
        events.append(("trendline", 0, _f(tl["resistance"]), _f(tl.get("volume_ratio"))))
    d = st["bb"].get("1D")
    if ok(d) and (d["signal"] == "BULLISH_BREAKOUT" or (d["signal"] == "SQUEEZE_RELEASE" and d["direction"] == "bullish")):
        events.append(("Bollinger expansion", 0, d["metrics"].get("upper"), d["metrics"].get("relative_volume")))
    if not events:
        return None
    newest = min(e[1] for e in events)
    level = max((e[2] for e in events if e[2]), default=None)
    over = ((ds.get("close") or 0) / level - 1) * 100 if level else None
    ext = _daily_ext(st)
    extended = ext == "High" or (over is not None and over > 8)
    label = "Extended breakout" if extended else "Fresh breakout" if newest <= 1 else "Recent breakout"
    vol = max((e[3] for e in events if e[3]), default=None)
    loc = ds.get("close_location")
    parts = {
        "freshness": {0: 20, 1: 16, 2: 10, 3: 6}.get(newest, 0),
        "closing": 15 * clamp(((loc or 0) - 0.4) / 0.5),
        "volume": 20 * clamp(((vol or 0) - 0.8) / 1.2),
        "higher_trend": 20 * _htf(st),
        "levels": 10 * clamp((len({e[0] for e in events}) - 1) / 3),
        "extension": 15 * clamp(1 - (over or 0) / 8) if not extended else 0,
    }
    why = [f"broke above: " + "; ".join(f"{k} {_rs(lv)} ({'last session' if ago == 0 else f'{ago} sessions ago'}{f', volume {v:.2f}×' if v else ''})" for k, ago, lv, v in sorted(events, key=lambda e: e[1])),
           f"close {_rs(ds.get('close'))}, {_n(over)}% above the highest level broken; candle closed at {_n(loc)} of its range",
           f"higher timeframe: {_stage_words(st.get('stage'))}; extension {ext.lower()}",
           "a close (not a wick) above the level counts; levels break once and the newest break sets the freshness"]
    return _item(st, "1D", label, parts, why, ["a retest of the broken level that holds, for a lower-risk reference"] if not extended else ["a pullback toward the broken level before any fresh reference"],
                 [f"a close back below {_rs(level)}: a failed breakout"] if level else [],
                 {"kinds": [e[0] for e in events], "newest": newest, "level": level, "over_pct": round(over, 2) if over is not None else None, "volume": vol,
                  "close_loc": loc, "extension": ext, "last_completed": ds.get("as_of")}, rankable=not extended)


def high_52w(st: dict, cfg: Settings) -> dict | None:
    ds = _ds(st)
    if not ds or ds.get("high_52w") is None or not liquid(st, cfg):
        return None
    dist = ds.get("dist_52w_high_pct")
    if dist is None or dist < -5:
        return None
    nh = ds.get("new_high_ago")
    if nh is not None and nh <= 2:
        label = "Fresh 52-week high"
    elif ds.get("base_near_high") and (ds.get("range20_pct") or 99) <= 8:
        label = "Tight base near the high"
    elif ds.get("base_near_high"):
        label = "Consolidating near the high"
    else:
        label = "Near the 52-week high"
    rs3 = ds.get("rs_n500_3m")
    e20 = ds.get("dist_ema20_pct")
    parts = {
        "closeness": 15 * clamp(1 + dist / 5),
        "strength": 25 * clamp((rs3 or 0) / 30),
        "volume": 15 * clamp(((ds.get("up_down_volume_20") or 1) - 0.8) / 1),
        "base": 15 if label.startswith("Tight") else 8 if label.startswith("Consolidating") else 5,
        "trend": 15 if ds.get("stacked") else 5 if ds.get("above_sma50") else 0,
        "extension": 15 * clamp(1 - max((e20 or 0) - 3, 0) / 12),     # far above the 20 EMA is stretched; at the high is not penalised
    }
    why = [f"close {_rs(ds.get('close'))} is {_n(dist)}% from the 52-week high {_rs(ds.get('high_52w'))}" + (f"; last new high {nh} sessions ago" if nh is not None else ""),
           f"20-session range {_n(ds.get('range20_pct'), 1)}%{' — a tight base' if label.startswith('Tight') else ''}",
           f"relative strength: {_n(rs3, 1)}% over the Nifty 500 in 3 months; RS line {'at' if ds.get('rs_line_at_high') else 'below'} its high",
           f"up-day vs down-day volume {_n(ds.get('up_down_volume_20'))}; {_n(e20, 1)}% above the 20 EMA",
           "being near a high is not penalised: strong stocks often keep making them"]
    return _item(st, "1D", label, parts, why, [] if label == "Fresh 52-week high" else [f"a close above {_rs(ds.get('high_52w'))}"],
                 [f"a close below the 50-day average ({_rs(ds.get('sma50'))})"],
                 {"high": ds.get("high_52w"), "dist_pct": dist, "new_high_ago": nh, "range20": ds.get("range20_pct"), "rs_3m": rs3, "rs_line_high": ds.get("rs_line_at_high"),
                  "up_down": ds.get("up_down_volume_20"), "dist_ema20": e20, "last_completed": ds.get("as_of")})


def band_expansion(st: dict, cfg: Settings) -> dict | None:
    d = st["bb"].get("1D")
    if not ok(d) or not liquid(st, cfg):
        return None
    m = d["metrics"]
    if not ((d["signal"] in ("BAND_EXPANSION", "SQUEEZE_RELEASE") and d["direction"] == "bullish") or (d["signal"] == "BULLISH_BREAKOUT" and (m.get("bandwidth_change_5_pct") or 0) >= 20)):
        return None
    ch5, rvol, ext = m.get("bandwidth_change_5_pct") or 0, m.get("relative_volume"), extension(m)
    label = "Squeeze release" if d["signal"] == "SQUEEZE_RELEASE" else "Expansion with breakout" if d["signal"] == "BULLISH_BREAKOUT" else "Bullish band expansion"
    parts = {"expansion": 25 * clamp(ch5 / 60), "volume": 20 * clamp(((rvol or 0) - 0.8) / 1.2), "higher_trend": 25 * _htf(st),
             "position": 10 if (m.get("percent_b") or 0) >= 0.8 else 5, "from_squeeze": 10 if d["signal"] == "SQUEEZE_RELEASE" else 0,
             "extension": {"High": -15, "Moderate": -5}.get(ext, 0)}
    why = [f"daily {d['signal'].replace('_', ' ').lower()} ({d['direction']}): bandwidth {_n(m.get('bandwidth_pct'))}%, {_n(ch5, 1)}% wider over 5 sessions, percentile {_n(m.get('bandwidth_percentile'), 0)}",
           f"price %B {_n(m.get('percent_b'))}, middle band {(m.get('middle_direction') or '').lower()}; relative volume {_n(rvol)}",
           f"higher timeframe: {_stage_words(st.get('stage'))}; extension {ext.lower()}"]
    return _item(st, "1D", label, parts, why, [], [f"a close back below the middle band ({_rs(m.get('middle'))})"],
                 {"bw_change": ch5, "bandwidth": m.get("bandwidth_pct"), "percent_b": m.get("percent_b"), "rvol": rvol, "extension": ext, "last_completed": m.get("last_completed")},
                 rankable=ext != "High")


# ── Pullback & continuation ───────────────────────────────────────────────────────────────────────────────────────
def healthy_pullback(st: dict, cfg: Settings) -> dict | None:
    ds = _ds(st)
    if not ds or ds.get("ema20") is None or ds.get("sma200") is None or not liquid(st, cfg):
        return None
    uptrend = ds.get("above_sma200") and (ds.get("sma200_slope_pct") or 0) > 0 and (ds.get("ema50_slope_pct") or 0) > 0
    depth, atrs = ds.get("pullback_pct"), ds.get("pullback_atrs")
    if not uptrend or depth is None or not (-15 <= depth <= -2) or (ds.get("pullback_sessions") or 0) < 2:
        return None
    close = ds["close"]
    supports = {"20 EMA": ds.get("ema20"), "50 EMA": ds.get("ema50")}
    d = st["bb"].get("1D")
    if ok(d):
        supports["daily middle band"] = d["metrics"].get("middle")
    near = {k: (close / v - 1) * 100 for k, v in supports.items() if v}
    at = [k for k, x in near.items() if -1.5 <= x <= 1.5]
    pv = ds.get("pullback_volume_ratio")
    lower = [t for t in ("1H", "30M") if ok(st["bb"].get(t)) and (st["bb"][t]["metrics"].get("percent_b") or 0) >= 0.5]
    damaged = (near.get("50 EMA") or 0) < -2 or not ds.get("higher_lows")
    if damaged:
        label = "Trend damaged"
    elif at and (ds.get("close_location") or 0) >= 0.6 and lower:
        label = "Recovery developing"
    elif at:
        label = "Pullback at support"
    else:
        label = "Pullback approaching support"
    parts = {"trend": 25 * _htf(st) + 5, "depth": 15 * clamp(1 - abs(abs(depth) - 6) / 9), "quiet_volume": 20 * clamp((1.1 - (pv or 1.1)) / 0.5),
             "support": 15 if at else 7, "recovery": 10 * len(lower) / 2, "structure": 10 if ds.get("higher_lows") else 0}
    why = [f"uptrend: above a rising 200-day ({_rs(ds.get('sma200'))}, {_n(ds.get('sma200_slope_pct'), 2)}% over 20 sessions), 50 EMA rising",
           f"pullback {_n(depth, 1)}% ({_n(atrs, 1)} ATRs) from the 20-session closing high {_rs(ds.get('swing_high_close'))}, {ds.get('pullback_sessions')} sessions ago",
           "distance from support: " + ", ".join(f"{k} {_rs(supports[k])} ({x:+.1f}%)" for k, x in near.items()),
           f"volume on the pullback {_n(pv)}× the advance before it ({'lighter: orderly' if pv is not None and pv < 1 else 'not lighter'})",
           f"{'higher lows intact' if ds.get('higher_lows') else 'higher lows broken'}; 1H/30M at or above the middle band: {', '.join(lower) or 'none (or no intraday candles)'}"]
    return _item(st, "1D", label, parts, why, [] if label == "Recovery developing" else ["the lower timeframes turning up from support"],
                 [f"a close more than 2% below the 50 EMA ({_rs(ds.get('ema50'))})", "a lower low below the last swing low"],
                 {"depth": depth, "atrs": atrs, "sessions": ds.get("pullback_sessions"), "ema20_dist": near.get("20 EMA"), "ema50_dist": near.get("50 EMA"),
                  "volume": pv, "ltf": lower, "last_completed": ds.get("as_of")}, rankable=not damaged)


def ema_reclaim(st: dict, cfg: Settings) -> dict | None:
    ds = _ds(st)
    if not ds or not liquid(st, cfg):
        return None
    got = [(name, ds.get(key)) for name, key in (("200-day", "reclaim_sma200_ago"), ("50 EMA", "reclaim_ema50_ago"), ("20 EMA", "reclaim_ema20_ago")) if ds.get(key) is not None and ds.get(key) <= 5]
    cross = ds.get("ema20_50_cross_ago")
    if not got and (cross is None or cross > 5):
        return None
    r, mc = st["rsi"].get("1D"), st["macd"].get("1D")
    rsi_up = ok(r) and r["metrics"].get("direction") == "Rising"
    macd_up = ok(mc) and (mc["metrics"].get("histogram_direction") == "Rising" or (mc["metrics"].get("last_cross") or "").startswith("BULLISH"))
    major = any(n == "200-day" for n, _ in got) or (any(n == "50 EMA" for n, _ in got) and (ds.get("sma200_slope_pct") or -1) >= 0) or ds.get("golden_cross_approaching")
    label = "Trend reversal developing" if major else "Short-term recovery"
    newest = min([a for _, a in got] + ([cross] if cross is not None and cross <= 5 else []))
    parts = {"which": 25 if any(n == "200-day" for n, _ in got) else 15 if any(n == "50 EMA" for n, _ in got) else 8, "freshness": 15 * clamp(1 - newest / 6),
             "rsi": 10 if rsi_up else 0, "macd": 10 if macd_up else 0, "volume": 10 * clamp(((ds.get("rvol") or 0) - 0.8) / 1.2),
             "cross": 10 if cross is not None and cross <= 5 else 0, "higher_trend": 20 * _htf(st)}
    why = [f"reclaimed " + ", ".join(f"the {n} ({'last session' if a == 0 else f'{a} sessions ago'})" for n, a in got) + " after at least 10 of the 20 sessions before below it" if got else "",
           f"20 EMA crossed above the 50 EMA {cross} sessions ago" if cross is not None and cross <= 5 else "",
           f"averages: 20 EMA {_rs(ds.get('ema20'))}, 50 EMA {_rs(ds.get('ema50'))}, 200-day {_rs(ds.get('sma200'))} ({_n(ds.get('sma200_slope_pct'), 2)}% over 20 sessions)",
           f"daily RSI {'rising' if rsi_up else 'not rising'} ({_n(r['metrics'].get('rsi'), 1) if ok(r) else '—'}); MACD {'improving' if macd_up else 'not improving'}; relative volume {_n(ds.get('rvol'))}",
           f"{label.lower()}: " + ("the 200-day or a rising longer trend is involved" if major else "only the shorter averages; the longer trend has not turned")]
    return _item(st, "1D", label, parts, why, [] if major else ["the 50 EMA and 200-day following"],
                 [f"a close back below the reclaimed average ({_rs(ds.get('ema20') if got and got[-1][0] == '20 EMA' else ds.get('ema50'))})"],
                 {"reclaimed": [n for n, _ in got], "newest": newest, "cross_ago": cross, "rsi_up": rsi_up, "macd_up": macd_up, "rvol": ds.get("rvol"),
                  "sma200_slope": ds.get("sma200_slope_pct"), "last_completed": ds.get("as_of")})


def middle_recovery(st: dict, cfg: Settings) -> dict | None:
    d = st["bb"].get("1D")
    if not ok(d) or d["signal"] != "MIDDLE_BAND_PULLBACK" or not liquid(st, cfg):
        return None
    m = d["metrics"]
    rec = d.get("detail") == "recovering"
    label = "Recovering from the middle band" if rec else "At the middle band"
    parts = {"recovering": 25 if rec else 8, "higher_trend": 30 * _htf(st), "volume": 15 * clamp(((m.get("relative_volume") or 0) - 0.8) / 1.2),
             "slope": 15 * clamp((m.get("middle_slope_pct") or 0) / 3), "position": 15 * clamp(((m.get("percent_b") or 0) - 0.3) / 0.4)}
    why = [f"daily middle band pullback ({d.get('detail')}): a rising middle band {_rs(m.get('middle'))} ({_n(m.get('middle_slope_pct'), 2)}% over 5 sessions), %B {_n(m.get('percent_b'))}",
           f"relative volume {_n(m.get('relative_volume'))}; higher timeframe {_stage_words(st.get('stage'))}"]
    return _item(st, "1D", label, parts, why, [] if rec else ["a close up and away from the middle band"], [f"a daily close below the middle band ({_rs(m.get('middle'))}) that holds"],
                 {"middle": m.get("middle"), "percent_b": m.get("percent_b"), "slope": m.get("middle_slope_pct"), "rvol": m.get("relative_volume"), "last_completed": m.get("last_completed")})


# ── Trend & structure ─────────────────────────────────────────────────────────────────────────────────────────────
def stage2(st: dict, cfg: Settings) -> dict | None:
    stg = st.get("stage") or {}
    ds = _ds(st)
    s = stg.get("stage")
    entering = s == 1 and stg.get("next_stage") == 2
    if s != 2 and not entering or not liquid(st, cfg):
        return None
    sub = stg.get("sub_stage") or ("Entering Stage 2 (watch)" if entering else "Stage 2")
    label = "Entering Stage 2 (watch)" if entering else sub
    template = [ds.get("above_sma150"), ds.get("above_sma200"), (ds.get("sma200_slope_pct") or 0) > 0,
                (ds.get("sma150") or 0) > (ds.get("sma200") or 0), given(ds.get("dist_52w_high_pct"), -99) >= -25, bool(ds.get("higher_highs")), bool(ds.get("higher_lows"))]
    met = sum(1 for x in template if x)
    weeks = stg.get("weeks_in_stage")
    parts = {"confidence": 25 * clamp(_f(stg.get("confidence") or 0) / 100), "early": 15 if (weeks or 99) <= 8 else 8 if (weeks or 99) <= 20 else 3,
             "template": 25 * met / 7, "strength": 20 * clamp(_f(stg.get("rs") or 0) / 30), "volume": 15 * clamp(((ds.get("up_down_volume_20") or 1) - 0.8) / 1)}
    why = [f"Weinstein stage (weekly, 30-week average with structure, relative strength and volume): {sub}" + (f", {weeks} weeks in" if weeks else "") + f"; confidence {_n(_f(stg.get('confidence')), 0)}",
           f"daily template {met}/7: above the 150- and 200-day, 200-day rising, 150 above 200, within 25% of the 52-week high, higher highs, higher lows",
           f"Mansfield RS {_n(_f(stg.get('rs')), 1)}; up-day vs down-day volume {_n(ds.get('up_down_volume_20'))}",
           "the stage reads price action and structure, not moving averages alone"]
    return _item(st, "1W", label, parts, why, ["the Stage 1 base breaking out on volume"] if entering else [], ["a weekly close below the 30-week average with it flattening (Stage 3 risk)"],
                 {"stage": s, "sub": sub, "weeks": weeks, "confidence": _f(stg.get("confidence")), "template": met, "rs": _f(stg.get("rs")),
                  "dist_high": ds.get("dist_52w_high_pct"), "last_completed": ds.get("as_of")})


def golden_cross(st: dict, cfg: Settings) -> dict | None:
    ds = _ds(st)
    if not ds or not liquid(st, cfg):
        return None
    ago, near = ds.get("golden_cross_ago"), ds.get("golden_cross_approaching")
    if ago is None and not near:
        return None
    both_up = (ds.get("sma50_slope_pct") or 0) > 0 and (ds.get("sma200_slope_pct") or 0) > 0
    above = ds.get("above_sma50") and ds.get("above_sma200")
    label = ("Golden cross confirmed" if both_up and above else "Fresh golden cross") if ago is not None else "Golden cross approaching"
    parts = {"stage": 30 if ago is not None else 15, "freshness": 15 * clamp(1 - (ago or 0) / 20) if ago is not None else 5, "both_rising": 20 if both_up else 0,
             "price_above": 15 if above else 0, "strength": 20 * clamp((ds.get("rs_n500_3m") or 0) / 20)}
    why = [f"50-day {_rs(ds.get('sma50'))} {'crossed above' if ago is not None else 'within ' + _n(abs(ds.get('sma50_200_gap_pct') or 0)) + '% of'} the 200-day {_rs(ds.get('sma200'))}"
           + (f" {ago} sessions ago" if ago is not None else ", closing the gap with the 50 rising"),
           f"slopes over the period: 50-day {_n(ds.get('sma50_slope_pct'), 2)}%, 200-day {_n(ds.get('sma200_slope_pct'), 2)}%; price {'above both' if above else 'not above both'}",
           f"3-month excess over the Nifty 500 {_n(ds.get('rs_n500_3m'), 1)}%"]
    return _item(st, "1D", label, parts, why, [] if label == "Golden cross confirmed" else ["both averages rising with price above them"],
                 ["the 50-day turning back below the 200-day"],
                 {"ago": ago, "gap": ds.get("sma50_200_gap_pct"), "sma50_slope": ds.get("sma50_slope_pct"), "sma200_slope": ds.get("sma200_slope_pct"), "above": above,
                  "rs_3m": ds.get("rs_n500_3m"), "last_completed": ds.get("as_of")})


def strong_trend(st: dict, cfg: Settings) -> dict | None:
    ds = _ds(st)
    if not ds or not ds.get("stacked") or not liquid(st, cfg):
        return None
    if not ((ds.get("ema20_slope_pct") or 0) > 0 and (ds.get("ema50_slope_pct") or 0) > 0 and (ds.get("sma200_slope_pct") or 0) > 0 and ds.get("higher_highs") and ds.get("higher_lows")):
        return None
    e20 = ds.get("dist_ema20_pct") or 0
    stretched = e20 > 10
    label = "Strong trend, stretched" if stretched else "Strong trend"
    parts = {"slope": 25 * clamp((ds.get("ema50_slope_pct") or 0) / 6), "strength": 25 * clamp((ds.get("rs_n500_3m") or 0) / 30), "structure": 15,
             "close_to_ema": 20 * clamp(1 - max(e20 - 2, 0) / 8), "volume": 15 * clamp(((ds.get("up_down_volume_20") or 1) - 0.8) / 1)}
    why = [f"price above a rising 20 EMA {_rs(ds.get('ema20'))} > 50 EMA {_rs(ds.get('ema50'))} > 200-day {_rs(ds.get('sma200'))}, all rising",
           "higher highs and higher lows on the last two swings", f"{_n(e20, 1)}% above the 20 EMA{' — stretched' if stretched else ''}",
           f"3-month excess over the Nifty 500 {_n(ds.get('rs_n500_3m'), 1)}%; up-day vs down-day volume {_n(ds.get('up_down_volume_20'))}"]
    return _item(st, "1D", label, parts, why, ["a pullback toward the 20 EMA"] if stretched else [], [f"a close below the 50 EMA ({_rs(ds.get('ema50'))})"],
                 {"ema20_dist": e20, "ema50_slope": ds.get("ema50_slope_pct"), "sma200_slope": ds.get("sma200_slope_pct"), "rs_3m": ds.get("rs_n500_3m"),
                  "up_down": ds.get("up_down_volume_20"), "last_completed": ds.get("as_of")}, rankable=not stretched)


# ── Reversal & recovery ───────────────────────────────────────────────────────────────────────────────────────────
TF_WEIGHT = {"1W": 1.0, "1D": 0.85, "4H": 0.65}


def rsi_divergence(st: dict, cfg: Settings) -> dict | None:
    if not liquid(st, cfg):
        return None
    best = None
    for tf in ("1W", "1D", "4H"):
        r = st["rsi"].get(tf)
        if not ok(r):
            continue
        for x in r["metrics"].get("divergences") or []:
            if x["type"] == "REGULAR_BULLISH" and x["age"] <= cfg.div_max_age:
                q = x["strength"] * TF_WEIGHT[tf] * (1.15 if x["status"] != "DEVELOPING" else 1)
                if best is None or q > best[0]:
                    best = (q, tf, x, r)
    if not best:
        return None
    _, tf, x, r = best
    confirmed = x["status"] != "DEVELOPING"
    label = f"{tf} bullish divergence, {'confirmed' if confirmed else 'developing'}"
    parts = {"strength": 35 * clamp(x["strength"] / 10), "timeframe": 20 * TF_WEIGHT[tf], "confirmed": 15 if confirmed else 0,
             "freshness": 15 * clamp(1 - x["age"] / (cfg.div_max_age + 1)), "rsi_turning": 15 if r["metrics"].get("direction") == "Rising" else 0}
    why = [f"{tf} regular bullish divergence ({x['status'].replace('_', ' ').lower()}): price low {_rs(x['p1']['price'])} → {_rs(x['p2']['price'])}, RSI low {_n(x['p1']['rsi'], 1)} → {_n(x['p2']['rsi'], 1)}",
           f"pivots {x['p1']['date'][:16]} → {x['p2']['date'][:16]}; strength {_n(x['strength'], 1)}/10, {x['age']} candles ago",
           f"RSI now {_n(r['metrics'].get('rsi'), 1)}, {(r['metrics'].get('direction') or '').lower()}", "swing pivots are confirmed by 3 candles each side; unmatched candles are never joined"]
    return _item(st, tf, label, parts, why, [] if confirmed else ["the divergence confirming: RSI turning up from the second low"],
                 [f"a close below the latest pivot low {_rs(x['p2']['price'])}"],
                 {"tf": tf, "strength": x["strength"], "age": x["age"], "status": x["status"], "prev_low": x["p1"]["price"], "latest_low": x["p2"]["price"],
                  "prev_rsi": x["p1"]["rsi"], "latest_rsi": x["p2"]["rsi"], "rsi": r["metrics"].get("rsi"), "last_completed": r["metrics"].get("last_completed")})


def macd_reversal(st: dict, cfg: Settings) -> dict | None:
    """MACD momentum reversal, merging the "momentum reversal" idea: the earliest improvement first, extended moves out."""
    mc = st["macd"].get("1D")
    if not ok(mc) or not liquid(st, cfg):
        return None
    m, sig = mc["metrics"], mc["signal"]
    ago = m.get("last_cross_ago")
    if sig == "BEARISH_FADING":
        label = "Early turn: histogram rising below zero"
    elif sig == "BULLISH_CROSS" and mc.get("detail") == "below zero":
        label = "Bullish cross below zero"
    elif sig == "BULLISH_CROSS":
        label = "Bullish cross above zero"
    elif sig == "ZERO_CROSS_UP":
        label = "MACD crossed above zero"
    else:
        return None
    streak = m.get("histogram_rising_candles") or 0
    if streak >= 8:
        return None                      # already a long move: not an early reversal
    aligned = [tf for tf in ("1W", "4H") if ok(st["macd"].get(tf)) and (st["macd"][tf]["metrics"].get("histogram_direction") == "Rising" or st["macd"][tf]["metrics"].get("above_signal"))]
    early = {"Early turn: histogram rising below zero": 20, "Bullish cross below zero": 25, "MACD crossed above zero": 15, "Bullish cross above zero": 10}[label]
    parts = {"earliness": early, "improving": 15 * clamp(streak / 4), "freshness": 15 * clamp(1 - (ago or 0) / 6) if ago is not None else 8,
             "alignment": 20 * len(aligned) / 2, "higher_trend": 15 * _htf(st), "not_extended": 10 if streak <= 4 else 4}
    why = [f"daily {label.lower()}: MACD {_n(m.get('macd'), 3)} vs signal {_n(m.get('signal_line'), 3)}, histogram {_n(m.get('histogram'), 3)} rising {streak} candles"
           + (f"; last cross {m.get('last_cross', '').lower()} {ago} candles ago ({(m.get('last_cross_date') or '')[:10]})" if m.get("last_cross") else ""),
           f"other timeframes improving or above signal: {', '.join(aligned) or 'none'}", f"higher timeframe: {_stage_words(st.get('stage'))}"]
    return _item(st, "1D", label, parts, why, ["the MACD line crossing above zero"] if not m.get("above_zero") else [], ["the histogram turning down again", "a cross back below the signal line"],
                 {"macd": m.get("macd"), "histogram": m.get("histogram"), "streak": streak, "cross_ago": ago, "aligned": aligned, "above_zero": m.get("above_zero"),
                  "last_completed": m.get("last_completed")})


def oversold_recovery(st: dict, cfg: Settings) -> dict | None:
    r, mc, d = st["rsi"].get("1D"), st["macd"].get("1D"), st["bb"].get("1D")
    ds = _ds(st)
    if not ok(r) or not liquid(st, cfg):
        return None
    rm = r["metrics"]
    rsi, low20 = rm.get("rsi"), rm.get("rsi_min_20")
    if rsi is None or low20 is None or low20 > 32 or rsi > 55:
        return None
    rising = rm.get("direction") == "Rising"
    hist_up = ok(mc) and mc["metrics"].get("histogram_direction") == "Rising"
    lower_touch = ok(d) and (d["metrics"].get("lower_touch_last_ago") if d["metrics"].get("lower_touch_last_ago") is not None else 99) <= 5
    above_mid = ok(d) and (d["metrics"].get("percent_b") or 0) >= 0.5
    if rsi <= 30 and not rising:
        label = "Oversold, still falling"
    elif rsi <= 30:
        label = "Oversold"
    elif rising and hist_up and (above_mid or (ds.get("above_ema20") and rsi >= 45)):
        label = "Recovery confirmed"
    elif rising or hist_up:
        label = "Stabilising"
    else:
        label = "Oversold, still falling"
    reversal_candle = (ds.get("close_location") or 0) >= 0.6 and (ds.get("close") or 0) > 0
    vol_ok = (ds.get("up_down_volume_20") or 0) >= 0.8
    tier = {"Recovery confirmed": 30, "Stabilising": 20, "Oversold": 8, "Oversold, still falling": 0}[label]
    parts = {"state": tier, "rsi_turn": 15 if rising else 0, "macd": 15 if hist_up else 0, "lower_band": 10 if lower_touch else 0,
             "candle": 10 if reversal_candle else 0, "volume": 10 if vol_ok else 0, "stretch": 10 * clamp(-(ds.get("dist_ema50_pct") or 0) / 15)}
    why = [f"daily RSI {_n(rsi, 1)} ({(rm.get('direction') or '').lower()}), its 20-candle low {_n(low20, 1)}",
           f"MACD histogram {'rising' if hist_up else 'not rising'}; {'touched the lower Bollinger Band in the last 5 sessions' if lower_touch else 'no recent lower band touch'}",
           f"{_n(ds.get('dist_ema50_pct'), 1)}% from the 50 EMA; last candle closed at {_n(ds.get('close_location'))} of its range; up/down volume {_n(ds.get('up_down_volume_20'))}",
           "oversold is a condition, not a buy signal"]
    return _item(st, "1D", label, parts, why, [] if label == "Recovery confirmed" else ["RSI back above 45 with a close above the daily middle band"],
                 [f"a new low below the 20-session low"],
                 {"rsi": rsi, "rsi_low": low20, "rising": rising, "hist_up": hist_up, "lower_touch": lower_touch, "ema50_dist": ds.get("dist_ema50_pct"),
                  "last_completed": rm.get("last_completed")}, rankable=label in ("Recovery confirmed", "Stabilising"))


# ── Entry ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def favorable_rr(st: dict, cfg: Settings, setups: set[str] | None = None) -> dict | None:
    ds = _ds(st)
    rr = ds.get("rr") or {}
    if rr.get("ratio") is None or rr["ratio"] < cfg.min_struct_rr or (rr.get("risk_pct") or 99) > cfg.max_risk_pct or not liquid(st, cfg):
        return None
    if setups is not None and st["id"] not in setups:
        return None                      # a ratio needs a setup behind it
    d = st["bb"].get("1D")
    if (ok(d) and d["signal"] in ("BEARISH_BREAKDOWN", "LOWER_BAND_PRESSURE")) or _daily_ext(st) == "High":
        return None
    label = "Strong reward:risk" if rr["ratio"] >= 3 else "Favourable reward:risk"
    parts = {"ratio": 40 * clamp(rr["ratio"] / 5), "tight_risk": 25 * clamp(1 - rr["risk_pct"] / cfg.max_risk_pct), "higher_trend": 20 * _htf(st),
             "confluence": ((st.get("conf") or {}).get("score") or 0) * 0.15}
    why = [f"entry reference {_rs(rr.get('entry_ref'))} (last close); invalidation {_rs(rr.get('invalidation_ref'))} — {rr.get('invalidation_basis')} — {_n(rr.get('risk_pct'), 1)}% away",
           f"target reference {_rs(rr.get('target_ref'))} — {rr.get('target_basis')} — {_n(rr.get('reward_pct'), 1)}% away: reward:risk {_n(rr['ratio'])}",
           "levels come from the chart's swing points and resistance; with nothing overhead no target is set and the stock is not listed",
           f"a setup is behind it (it is on another constructive list); higher timeframe {_stage_words(st.get('stage'))}"]
    return _item(st, "1D", label, parts, why, [], [f"a close below {_rs(rr.get('invalidation_ref'))}"],
                 {"entry": rr.get("entry_ref"), "stop": rr.get("invalidation_ref"), "stop_basis": rr.get("invalidation_basis"), "target": rr.get("target_ref"),
                  "target_basis": rr.get("target_basis"), "risk": rr.get("risk_pct"), "reward": rr.get("reward_pct"), "ratio": rr["ratio"], "last_completed": ds.get("as_of")})
