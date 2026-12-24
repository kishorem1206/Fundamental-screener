"""The added opportunity screens (phase 1 of the expansion): trendline breakout watch, volume buildup, Bollinger
squeeze, relative strength leaders and breakout retest. Same shape as categories.py, and like it they compute no
indicator: they read the trendline engine's stored reading (trendline_scores), the daily structure (daily_structure,
structure.py), the stage scan (stage_scores), the Bollinger scan and the RSI/MACD scan.

A stock's extra readings (`st`): tl[tf] trendline score row (with `detail`), ds daily structure metrics, stage row.
"""
from __future__ import annotations

from datetime import date

from app.technical.bollinger.confluence import bullish_tf
from app.technical.opportunities.categories import _n, _rs, base, clamp, extension, liquid, ok, trend_of
from app.technical.opportunities.rules import Settings, given


def _f(v):
    return None if v is None else float(v)


def _weekly_up(st: dict) -> bool:
    return bullish_tf(st["bb"].get("1W"))


def _stage_words(stg: dict | None) -> str:
    return f"{stg['sub_stage'] or 'Stage ' + str(stg['stage'])}" if stg and stg.get("stage") else "no stage reading"


def _volume_evidence(st: dict) -> list[str]:
    """Signs that participation is improving, each from a different measure. Raw volume alone is never one: a rise
    only counts with up-day volume ahead of down-day volume (otherwise it may be selling)."""
    ds = st.get("ds") or {}
    ev = []
    ud = ds.get("up_down_volume_20")
    if ud is not None and ud >= 1.2:
        ev.append(f"up-day volume {ud:.2f}× down-day volume over 20 sessions")
    vt = ds.get("volume_trend_10_20")
    if vt is not None and vt >= 1.15 and (ud or 0) >= 1.0:
        ev.append(f"volume of the last 10 sessions {vt:.2f}× the 20 before, with up days leading")
    dv = ds.get("delivery") or {}
    if dv.get("deliv_trend_pp") is not None and dv["deliv_trend_pp"] >= 3:
        ev.append(f"delivery {dv['deliv_10']}% over 10 sessions vs {dv['deliv_prior_40']}% before (+{dv['deliv_trend_pp']} pp)")
    tl = (st.get("tl") or {}).get("1D")
    acc = ((tl or {}).get("detail") or {}).get("accumulation") or {}
    if acc.get("positive") and (acc.get("obv_flow") or 0) > 0:
        ev.append(f"on-balance volume rising (OBV flow {acc.get('obv_flow')}, A/D flow {acc.get('ad_flow')})")
    pv = ds.get("pullback_volume_ratio")
    if pv is not None and (ds.get("pullback_sessions") or 0) >= 2 and pv <= 0.8:
        ev.append(f"lighter volume on the pullback ({pv:.2f}× the advance before it)")
    return ev


# ── Trendline breakout watch ──────────────────────────────────────────────────────────────────────────────────────
def trendline_watch(st: dict, cfg: Settings) -> dict | None:
    tf = cfg.trend_tf
    tl = (st.get("tl") or {}).get(tf)
    if not tl or tl["status"] not in ("PRE_BREAKOUT", "DEVELOPING") or not liquid(st, cfg):
        return None
    dist = _f(tl["distance_pct"])
    if dist is None or dist < 0 or dist > cfg.trend_max_dist or (tl["touches"] or 0) < 2:
        return None
    det = tl.get("detail") or {}
    line, vol, acc, con = det.get("line") or {}, det.get("volume") or {}, det.get("accumulation") or {}, det.get("contraction") or {}
    ds = st.get("ds") or {}
    try:
        age = (date.fromisoformat(tl["as_of"].isoformat() if hasattr(tl["as_of"], "isoformat") else str(tl["as_of"])) - date.fromisoformat(line["start"])).days
    except (KeyError, TypeError, ValueError):
        age = None
    vev = _volume_evidence(st)
    building = len(vev) >= 2
    hl = bool(tl.get("improving") or ds.get("higher_lows"))
    r = st["rsi"].get("1D")
    rsi_up = ok(r) and r["metrics"].get("direction") == "Rising"
    stage = tl.get("stage")
    label = "Pre-breakout" if tl["status"] == "PRE_BREAKOUT" else "Approaching the line"
    parts = {
        "proximity": 25 * clamp(1 - dist / cfg.trend_max_dist),
        "line_quality": 15 * clamp(_f(tl["quality"] or 0) / 100),
        "touches": 10 * clamp((tl["touches"] or 0) / 4),
        "volume": 8 * (1 if building else 0) + 7 * clamp(_f(acc.get("score") or 0) / 100),
        "higher_lows": 10 if hl else 0,
        "compression": 10 * clamp(_f(con.get("score") or 0) / 100),
        "momentum": 5 if rsi_up else 0,
        "higher_trend": 10 if stage == 2 else 6 if stage == 1 else 0,
    }
    score = round(sum(parts.values()), 1)
    why = [f"{tf} {tl['status'].replace('_', ' ').lower()}: active trendline {line.get('number')} at {_rs(_f(tl['resistance']))} today, price {_rs(_f(tl['close']))} is {dist:.2f}% below it",
           f"{tl['touches']} touches of the line's highs (" + ", ".join(f"{t['date']} {_rs(t['price'])}" for t in (det.get('touches') or [])[:4]) + f"); line from {line.get('start')} ({age} days), quality {_n(_f(tl['quality']), 0)}/100",
           f"volume: {'; '.join(vev) if vev else 'no sign of participation building yet'}",
           f"recent volume {_n(_f(vol.get('ratio')))}× its average ({'drying up' if vol.get('dried') else 'not drying up'}); relative volume {_n(ds.get('rvol'))}",
           f"price structure: {'higher lows' if hl else 'no higher lows yet'}; range {'tightening' if tl.get('tightening') else 'not tightening'} (contraction {_n(_f(con.get('score')), 0)}/100, ATR share {con.get('atr_share')})",
           f"momentum: daily RSI {_n(_f(tl.get('rsi')), 1)}{' rising' if rsi_up else ''}; higher timeframe {_stage_words(st.get('stage'))}",
           "the line is the trendline engine's active line: it touches real highs exactly, a close (never a wick) breaks it, and a broken line hands over to the next one"]
    pending = [f"a {tf} close above the line ({_rs(_f(tl['resistance']))} today, falling {abs(line.get('slope') or 0):.2f} a session)"]
    if not building:
        pending.append("participation building: up-day volume leading, rising OBV or delivery")
    invalid = [f"a close below the setup's support {_rs(_f(tl.get('support')))}" if tl.get("support") else "a close well below the base",
               "the line being broken and failing: the engine then reads the next line"]
    return {**base(st, tf), "label": label, "score": score, "parts": {k: round(v, 1) for k, v in parts.items()}, "why": why, "pending": pending, "invalidation": invalid,
            "cols": {"line": _f(tl["resistance"]), "dist_pct": dist, "touches": tl["touches"], "age_days": age, "volume_trend": ds.get("volume_trend_10_20"),
                     "rvol": ds.get("rvol"), "up_down": ds.get("up_down_volume_20"), "compression": _f(con.get("score")), "higher_lows": hl,
                     "building": building, "quality": _f(tl["quality"]), "stage": stage, "last_completed": str(tl["as_of"])}}


# ── Volume buildup before a breakout ──────────────────────────────────────────────────────────────────────────────
def volume_buildup(st: dict, cfg: Settings) -> dict | None:
    ds = st.get("ds") or {}
    if not ds or not liquid(st, cfg):
        return None
    res = ds.get("resistance") or {}
    tl = (st.get("tl") or {}).get("1D")
    near = []
    if res.get("state") == "approaching" and given(res.get("dist_pct"), -99) >= -cfg.trend_max_dist:
        near.append(("horizontal resistance", res.get("top"), abs(res["dist_pct"])))
    if tl and tl["status"] in ("PRE_BREAKOUT", "DEVELOPING") and 0 <= _f(given(tl["distance_pct"], 99)) <= cfg.trend_max_dist:
        near.append(("trendline", _f(tl["resistance"]), _f(tl["distance_pct"])))
    if not near:
        return None
    ev = _volume_evidence(st)
    ud = ds.get("up_down_volume_20")
    dv0 = ds.get("delivery") or {}
    growing = (ds.get("volume_trend_10_20") or 0) >= 1.15 or (dv0.get("deliv_trend_pp") or 0) >= 3
    # up-day dominance and OBV move together, so a buildup also needs participation actually growing
    if len(ev) < cfg.volume_min_evidence or ud is None or ud < 1.0 or not growing:
        return None
    kind, level, dist = min(near, key=lambda x: x[2])
    dv = ds.get("delivery") or {}
    tight = (ds.get("atr_change_20_pct") or 0) < 0 or (ds.get("range20_pct") or 99) <= 12
    parts = {
        "evidence": 30 * clamp(len(ev) / 4),
        "up_down": 20 * clamp((ud - 1) / 1),
        "volume_trend": 15 * clamp(((ds.get("volume_trend_10_20") or 1) - 1) / 0.6),
        "delivery": 10 * clamp((dv.get("deliv_trend_pp") or 0) / 8),
        "proximity": 15 * clamp(1 - dist / cfg.trend_max_dist),
        "contraction": 10 if tight else 0,
    }
    score = round(sum(parts.values()), 1)
    label = "Building at resistance" if dist <= 3 else "Building below resistance"
    why = [f"price {_rs(ds.get('close'))} is {dist:.2f}% below {kind} {_rs(level)}" + (f" ({res.get('touches')} touches since {res.get('first_touch')})" if kind == 'horizontal resistance' else ""),
           *[f"participation: {e}" for e in ev],
           f"range: ATR {'falling' if (ds.get('atr_change_20_pct') or 0) < 0 else 'not falling'} over 20 sessions ({_n(ds.get('atr_change_20_pct'), 1)}%), 20-session range {_n(ds.get('range20_pct'), 1)}%",
           f"delivery {('%s%% today, %s%% over 10 sessions' % (dv.get('deliv_pct'), dv.get('deliv_10'))) if dv else 'not available for this stock'}",
           "limits: volume shows how much traded, not who bought; up-day vs down-day volume, OBV and NSE delivery % are the evidence used, and none proves accumulation"]
    return {**base(st, "1D"), "label": label, "score": score, "parts": {k: round(v, 1) for k, v in parts.items()}, "why": why,
            "pending": [f"a daily close above the {kind} ({_rs(level)}) on relative volume of 1.5 or more"],
            "invalidation": ["down-day volume overtaking up-day volume", f"a close below the latest swing low {_rs(ds.get('last_swing_low'))}"],
            "cols": {"level": level, "kind": kind, "dist_pct": round(dist, 2), "evidence": len(ev), "up_down": ud, "volume_trend": ds.get("volume_trend_10_20"),
                     "rvol": ds.get("rvol"), "delivery": dv.get("deliv_10"), "delivery_trend": dv.get("deliv_trend_pp"), "atr_change": ds.get("atr_change_20_pct"),
                     "last_completed": ds.get("as_of")}}


# ── Bollinger Band squeeze ────────────────────────────────────────────────────────────────────────────────────────
def squeeze(st: dict, cfg: Settings) -> dict | None:
    tf = cfg.squeeze_tf
    c = st["bb"].get(tf)
    if not ok(c) or not liquid(st, cfg):
        return None
    m = c["metrics"]
    pct = m.get("bandwidth_percentile")
    if pct is None or pct > cfg.squeeze_max_pct or m.get("bandwidth_status") == "Expanding":
        return None
    pb, mdir = m.get("percent_b") or 0.5, m.get("middle_direction")
    bull, readable, trend_txt = trend_of(st, {"1D": ("1W", "1M"), "1W": ("1M",)}.get(tf, ("1D", "1W")))
    # in a squeeze the middle band is usually flat, so direction leans on where price sits and the higher timeframes
    if mdir != "Falling" and pb >= 0.5 and bull >= 1:
        direction = "Bullish squeeze"
    elif mdir != "Rising" and pb < 0.5 and bull == 0:
        direction = "Bearish squeeze"
    else:
        direction = "Direction-neutral squeeze"
    ds = st.get("ds") or {}
    dry = ds.get("last5_vs_50")
    parts = {
        "tightness": 30 * clamp((cfg.squeeze_max_pct - pct) / cfg.squeeze_max_pct + 0.25),
        "duration": 10 * clamp((ds.get("atr_compressed_sessions") or 0) / 15),
        "price_range": 15 * clamp(1 - ((ds.get("range20_pct") or 30) - 4) / 16),
        "higher_trend": 20 * (bull / readable if readable else 0),
        "position": 10 if pb >= 0.5 else 3,
        "volume": 10 if dry is not None and dry < 0.8 else 5 if dry is not None and dry < 1 else 0,
        "direction": {"Bullish squeeze": 5, "Direction-neutral squeeze": 2}.get(direction, 0),
    }
    score = round(sum(parts.values()), 1)
    why = [f"{tf} bandwidth {_n(m.get('bandwidth_pct'))}% of price, percentile {_n(pct, 0)} of its range (squeeze at {cfg.squeeze_max_pct:g} or below), {(m.get('bandwidth_status') or 'unmeasured').lower()}",
           f"{direction.lower()}: middle band {(mdir or 'unmeasured').lower()}, %B {_n(pb)}; higher timeframes {trend_txt}",
           f"price range of the last 20 sessions {_n(ds.get('range20_pct'), 1)}%; ATR in the lowest quarter of its year for {ds.get('atr_compressed_sessions', 0)} sessions",
           f"volume: last 5 sessions {_n(dry)}× the 50 before ({'drying up' if dry is not None and dry < 0.8 else 'not drying up'})",
           "a squeeze says volatility is low, not which way it will expand"]
    return {**base(st, tf), "label": direction, "score": score, "parts": {k: round(v, 1) for k, v in parts.items()}, "why": why,
            "pending": [f"bandwidth expanding with a {tf} close outside the bands ({_rs(m.get('upper'))} / {_rs(m.get('lower'))})"],
            "invalidation": [f"a {tf} close below the lower band ({_rs(m.get('lower'))}) resolves it down" if direction != "Bearish squeeze" else f"a {tf} close above the upper band ({_rs(m.get('upper'))}) resolves it up"],
            "cols": {"bandwidth": m.get("bandwidth_pct"), "percentile": pct, "percent_b": pb, "middle": mdir, "trend": f"{bull}/{readable}" if readable else "—",
                     "range20": ds.get("range20_pct"), "compressed": ds.get("atr_compressed_sessions"), "dry_up": dry, "upper": m.get("upper"), "lower": m.get("lower"),
                     "last_completed": m.get("last_completed")}}


# ── Relative strength leaders ─────────────────────────────────────────────────────────────────────────────────────
def rs_leaders(st: dict, cfg: Settings, fresh: set[str] | None = None) -> dict | None:
    ds = st.get("ds") or {}
    if not ds or not liquid(st, cfg):
        return None
    r1w, r1m, r3m, r6m = (ds.get(f"rs_n500_{k}") for k in ("1w", "1m", "3m", "6m"))
    if r3m is None or r1m is None or r3m < cfg.rs_min_3m:
        return None
    kinds = []
    if all(x is not None and x > 0 for x in (r1m, r3m, r6m)) and (ds.get("rs_line_slope_21") or 0) > 0:
        kinds.append("Consistent outperformer")
    if r1m > 0 and (r1w or 0) > 0 and (r6m is None or r6m <= 0):
        kinds.append("Newly improving")
    corr = ds.get("correction")
    if corr and corr.get("stock_pct") is not None and corr["stock_pct"] - corr["index_pct"] >= 5:
        kinds.append("Held up in the correction")
    if not kinds:
        return None
    if fresh and st["id"] in fresh:
        kinds.append("Strength with a fresh setup")
    label = kinds[-1] if kinds[-1] == "Strength with a fresh setup" else kinds[0]
    sec3 = ds.get("rs_sector_3m")
    parts = {
        "excess_1w": 10 * clamp((r1w or 0) / 8), "excess_1m": 20 * clamp(r1m / 20), "excess_3m": 25 * clamp(r3m / 40), "excess_6m": 15 * clamp((r6m or 0) / 60),
        "rs_line": 10 if ds.get("rs_line_at_high") else 0, "sector": 10 if sec3 is not None and sec3 > 0 else 0,
        "consistency": 10 if "Consistent outperformer" in kinds else 0,
    }
    score = round(sum(parts.values()), 1)
    row = lambda name, key: f"{name}: " + ", ".join(f"{k} {_n(ds.get(f'rs_{key}_{k}'), 1)}%" for k in ("1w", "1m", "3m", "6m"))
    why = [f"{', '.join(k.lower() for k in kinds)}", f"stock returns: " + ", ".join(f"{k} {_n(ds.get(f'ret_{k}'), 1)}%" for k in ("1w", "1m", "3m", "6m")),
           row("excess over the Nifty 500", "n500"), row("excess over the Nifty 50", "n50"),
           row(f"excess over {ds.get('sector_index')}", "sector") if ds.get("sector_index") else "no official NSE sector index for this sector",
           f"RS line (stock ÷ Nifty 500) {'at' if ds.get('rs_line_at_high') else 'below'} its 52-week high, {_n(ds.get('rs_line_slope_21'), 1)}% over 21 sessions",
           (f"in the Nifty 500's fall of {corr['index_pct']}% ({corr['from']} → {corr['to']}) the stock moved {corr['stock_pct']}%" if corr else "no market fall of 5% or more in the last 3 months to test it"),
           "outperformance is the return over the benchmark on the same dates, so a stock rising with the market is not counted"]
    return {**base(st, "1D"), "label": label, "kinds": kinds, "score": score, "parts": {k: round(v, 1) for k, v in parts.items()}, "why": why,
            "pending": [] if "Strength with a fresh setup" in kinds else ["a fresh technical setup (breakout watch, squeeze or retest) to act on the strength"],
            "invalidation": ["the 1-month excess return turning negative", "the RS line falling below its 21-session level"],
            "cols": {"rs_1w": r1w, "rs_1m": r1m, "rs_3m": r3m, "rs_6m": r6m, "rs_n50_3m": ds.get("rs_n50_3m"), "rs_sector_3m": sec3, "sector_index": ds.get("sector_index"),
                     "rs_line_high": ds.get("rs_line_at_high"), "ret_3m": ds.get("ret_3m"), "last_completed": ds.get("as_of")}}


# ── Breakout retest ───────────────────────────────────────────────────────────────────────────────────────────────
def breakout_retest(st: dict, cfg: Settings) -> dict | None:
    ds = st.get("ds") or {}
    if not ds or not liquid(st, cfg):
        return None
    res = ds.get("resistance") or {}
    tl = (st.get("tl") or {}).get("1D")
    close = ds.get("close")
    source = None
    if res.get("state") in ("retest", "failed") and res.get("broken_ago", 99) >= 3:
        source = "horizontal"
        level, dist, low_dist = res["top"], res.get("dist_pct"), res.get("retest_low_dist_pct")
    elif tl and tl["status"] in ("CONFIRMED", "EXTENDED") and -cfg.retest_max_dist <= _f(given(tl["distance_pct"], -99)) <= 0.5:
        source = "trendline"
        level, dist, low_dist = _f(tl["resistance"]), -_f(tl["distance_pct"]), None
    if source is None:
        return None
    failed = source == "horizontal" and res.get("state") == "failed"
    loc = ds.get("close_location")
    holding = not failed and (dist or 0) >= 0.5 and (loc or 0) >= 0.5
    status = "Failed breakout" if failed else "Holding the level" if holding else "Retesting the level"
    lower = [t for t in ("1H", "30M") if ok(st["bb"].get(t)) and (st["bb"][t]["metrics"].get("percent_b") or 0) >= 0.5]
    pv = res.get("post_break_volume") if source == "horizontal" else None
    stage = (st.get("stage") or {}).get("stage")
    parts = {
        "closeness": 20 * clamp(1 - abs(low_dist if low_dist is not None else dist or 0) / max(cfg.retest_max_dist, 0.5)),
        "breakout_quality": (12 if (res.get("break_volume") or 0) >= 1.5 else 6) + 8 * clamp(((res.get("touches") or 2) - 1) / 3) if source == "horizontal" else 14,
        "quiet_retest": 15 * clamp((1.2 - pv) / 0.5) if pv is not None else 7,
        "stabilising": 15 if holding else 7 if not failed else 0,
        "higher_trend": 15 if stage == 2 else 8 if _weekly_up(st) else 0,
        "lower_timeframe": 15 * len(lower) / 2,
    }
    score = round(sum(parts.values()), 1) if not failed else 0.0
    if source == "horizontal":
        why = [f"broke above horizontal resistance {_rs(level)} ({res.get('touches')} touches, {res.get('first_touch')} → {res.get('last_touch')}) on {res.get('break_date')}, {res.get('broken_ago')} sessions ago; break-day volume {_n(res.get('break_volume'))}× average",
               f"retest: the last 5 sessions' low came within {_n(low_dist)}% of the level; close {_rs(close)} is {_n(dist)}% {'above' if (dist or 0) >= 0 else 'below'} it",
               f"volume since the break {_n(pv)}× the 20 sessions before it ({'lighter: no heavy selling into the retest' if pv is not None and pv < 1 else 'not lighter'})"]
    else:
        why = [f"broke above trendline resistance (status {tl['status'].lower()}); price {_rs(close)} is back within {_n(dist)}% of the line {_rs(level)}"]
    why += [f"stabilising: last candle closed in the {'upper' if (loc or 0) >= 0.5 else 'lower'} half of its range ({_n(loc)})",
            f"higher timeframe: {_stage_words(st.get('stage'))}", f"lower timeframes at or above the middle band: {', '.join(lower) or 'none (or no intraday candles)'}"]
    return {**base(st, "1D"), "label": status, "score": score, "parts": {k: round(v, 1) for k, v in parts.items()}, "why": why,
            "pending": [] if holding else [f"a close back up and away from {_rs(level)} with the lower timeframes turning up"],
            "invalidation": [f"a daily close below {_rs(level * 0.99)}: the old resistance not holding as support"],
            "cols": {"level": level, "source": source, "dist_pct": dist, "retest_low_dist_pct": low_dist, "broken_ago": res.get("broken_ago") if source == "horizontal" else None,
                     "break_volume": res.get("break_volume") if source == "horizontal" else None, "post_volume": pv, "status": status, "ltf": lower,
                     "stage": stage, "last_completed": ds.get("as_of")}}
