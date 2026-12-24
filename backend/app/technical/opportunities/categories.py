"""The five opportunity categories. Each function takes one stock's stored readings and returns its entry for that
category (or None when it does not qualify): a label, the category's own rank score, the conditions it met with their
values (`why`), what is still pending, what would invalidate it, and the table columns.

A stock's readings (`st`):
  bb[tf]      Bollinger cell {signal, direction, detail, metrics} (technical/bollinger/engine.py + classify.py)
  conf        Bollinger confluence {score, status, status_label, stage, intraday, limited, reasons}
  rsi[tf]     RSI cell, macd[tf] MACD cell (technical/mtf/rsi.py, technical/mtf/macd.py); rsi_conf / macd_conf their scores
Every reading is from completed candles; a forming candle is never part of a qualification.
"""
from __future__ import annotations

from app.technical.bollinger.confluence import BEARISH as BB_BEARISH, CONSTRUCTIVE, bullish_tf
from app.technical.bollinger.refine import refine
from app.technical.opportunities.rules import Settings, given

HIGHER = {"1M": (), "1W": ("1M",), "1D": ("1W", "1M"), "4H": ("1D", "1W"), "2H": ("1D", "1W"), "1H": ("1D", "1W"),
          "30M": ("1D", "4H"), "15M": ("1D", "1H"), "10M": ("1D", "1H"), "5M": ("1D", "1H")}
TIMING = {"ENTRY_TRIGGER_CONFIRMED": 4, "ENTRY_TRIGGER_DEVELOPING": 3, "APPROACHING_ENTRY": 2, "SETUP_DEVELOPING": 1, "EXTENDED": 0, "INVALIDATED": -1}
TIMING_LABEL = {"ENTRY_TRIGGER_CONFIRMED": "Entry trigger confirmed", "ENTRY_TRIGGER_DEVELOPING": "Entry trigger developing",
                "APPROACHING_ENTRY": "Approaching entry", "SETUP_DEVELOPING": "Setup developing", "EXTENDED": "Extended / chase risk",
                "INVALIDATED": "Setup invalidated"}


def ok(cell: dict | None) -> bool:
    return bool(cell) and cell["signal"] != "INSUFFICIENT_DATA" and (cell.get("metrics") or {}).get("status") == "OK"


def _rs(v) -> str:
    return "—" if v is None else f"₹{v:,.2f}"


def _n(v, d=2) -> str:
    return "—" if v is None else f"{v:.{d}f}"


def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def value_cr(st: dict) -> float | None:
    d = st["bb"].get("1D")
    m = (d or {}).get("metrics") or {}
    return round(m["price"] * m["volume"] / 1e7, 2) if m.get("price") and m.get("volume") else None


def liquid(st: dict, cfg: Settings) -> bool:
    v = value_cr(st)
    return v is not None and v >= cfg.min_value_cr


def half_bands(m: dict) -> float | None:
    """Distance from the middle band in units of half a band (upper − middle), as the refinement engine measures extension."""
    if m.get("upper") is None or m.get("middle") is None or m.get("price") is None:
        return None
    half = m["upper"] - m["middle"]
    return (m["price"] - m["middle"]) / half if half else None


def extension(m: dict) -> str:
    hb = half_bands(m)
    if m.get("extended") or (m.get("percent_b") or 0) > 1.2 or (hb is not None and hb > 1.5):
        return "High"
    return "Moderate" if hb is not None and hb > 1 else "Low"


def trend_of(st: dict, tfs: tuple[str, ...]) -> tuple[int, int, str]:
    """(bullish, readable, words) for the Bollinger structure on these timeframes."""
    readable = [t for t in tfs if ok(st["bb"].get(t))]
    bull = [t for t in readable if bullish_tf(st["bb"][t])]
    if not readable:
        return 0, 0, "no higher timeframe history"
    word = "Up" if len(bull) == len(readable) else "Down" if not bull else "Mixed"
    each = ", ".join(t + (" up" if t in bull else " not up") for t in readable)
    return len(bull), len(readable), f"{word} ({each})"


def base(st: dict, tf: str | None = None) -> dict:
    d = (st["bb"].get("1D") or {}).get("metrics") or {}
    return {"id": st["id"], "sym": st["sym"], "name": st["name"], "sector": st["sector"], "mcap_cat": st["mcap_cat"], "idx": st["idx"],
            "price": d.get("price"), "chg": d.get("change_pct"), "value_cr": value_cr(st), "timeframe": tf,
            "conf_score": (st.get("conf") or {}).get("score"), "readiness": (st.get("conf") or {}).get("status_label")}


# ── 1. Fresh upper Bollinger Band touch ────────────────────────────────────────────────────────────────────────────
def upper_touch(st: dict, cfg: Settings) -> dict | None:
    tf = cfg.upper_tf
    c = st["bb"].get(tf)
    if not ok(c) or not liquid(st, cfg):
        return None
    m = c["metrics"]
    run = m.get("upper_touch_run")
    if not run or run > cfg.fresh_window:
        return None
    before = m.get("upper_touches_before_run_10") or 0
    if before > cfg.ride_touches:
        return None
    kind = m.get("upper_touch")                       # touch type of the last completed candle
    pb, rvol, ch5 = m.get("percent_b") or 0, m.get("relative_volume"), m.get("bandwidth_change_5_pct")
    ext = extension(m)
    bull, readable, trend_txt = trend_of(st, HIGHER[tf])
    if ext == "High":
        label = "Extended / chase risk"
    elif c["signal"] == "UPPER_BAND_RIDE":
        label = "Upper band ride"
    elif kind == "close_above" and (rvol or 0) >= 1.5:
        label = "Strong volume breakout"
    elif kind == "close_above":
        label = "Upper band breakout"
    else:
        label = "Fresh upper band touch"
    fresh = "first touch on the last completed candle" if run == 1 else f"touching for {run} candles (began {run - 1} candle{'s' if run > 2 else ''} ago)"
    dist = m.get("dist_upper_pct")
    parts = {
        "freshness": {1: 25, 2: 15, 3: 8}.get(run, 4),
        "breakout": 15 if kind == "close_above" else 7,
        "volume": 15 * clamp((rvol or 0) / 2),
        "bandwidth": 10 * clamp((ch5 or 0) / 30),
        "higher_trend": 15 * (bull / readable if readable else 0),
        "confluence": ((st.get("conf") or {}).get("score") or 0) / 10,
        "near_level": 5 * clamp(1 - abs(dist or 0) / 5),
        "extension": {"High": -15, "Moderate": -7}.get(ext, 0),
    }
    score = round(sum(parts.values()), 1)
    why = [f"{tf} {'closed above' if kind == 'close_above' else 'high reached'} the upper band {_rs(m.get('upper'))} (close {_rs(m.get('price'))}, %B {_n(pb)})",
           f"fresh: {fresh}; {before} touch{'es' if before != 1 else ''} in the 10 candles before (rides above {cfg.ride_touches} are left out)",
           f"relative volume {_n(rvol)} ({m.get('volume_basis')})",
           f"bandwidth {_n(m.get('bandwidth_pct'))}%, {(m.get('bandwidth_status') or 'unmeasured').lower()} ({_n(ch5, 1)}% over 5 candles), percentile {_n(m.get('bandwidth_percentile'), 0)}",
           f"higher timeframe trend: {trend_txt}",
           f"extension risk {ext.lower()} ({_n(half_bands(m))} half-bands from the middle band)",
           f"traded value ₹{_n(value_cr(st))} Cr (minimum {cfg.min_value_cr:g})"]
    pending = []
    if kind != "close_above":
        pending.append(f"a {tf} close above the upper band ({_rs(m.get('upper'))}); so far only the high reached it")
    elif (rvol or 0) < 1.5 and run == 1:
        pending.append(f"a second {tf} close above the upper band, or one on relative volume of 1.5 or more")
    if bull < readable:
        pending.append("the higher timeframes turning up as well")
    invalid = ([f"a {tf} close back below the upper band ({_rs(m.get('upper'))}) in the next candles: a failed breakout"] if kind == "close_above" else []) \
        + [f"a {tf} close below the middle band ({_rs(m.get('middle'))})"]
    return {**base(st, tf), "label": label, "score": score, "parts": {k: round(v, 1) for k, v in parts.items()}, "why": why, "pending": pending,
            "invalidation": invalid, "cols": {"upper": m.get("upper"), "percent_b": pb, "bandwidth": m.get("bandwidth_pct"), "rvol": rvol,
                                              "trend": f"{bull}/{readable}" if readable else "—", "touch": kind, "run": run, "extension": ext,
                                              "dist_upper_pct": dist, "last_completed": m.get("last_completed")}}


# ── 2. Monthly lower Bollinger Band ────────────────────────────────────────────────────────────────────────────────
def _reversal_evidence(st: dict) -> list[str]:
    """Signs of recovery, each counted once. Weekly RSI and the weekly MACD histogram turn up together so often that
    they count as one sign, and only when both have turned (20 Nov 2026: counted apart, 165 of 180 stocks "reversed")."""
    ev = []
    w, wm = st["rsi"].get("1W"), st["macd"].get("1W")
    if ok(w) and ok(wm) and w["metrics"].get("direction") == "Rising" and wm["metrics"].get("histogram_direction") == "Rising":
        ev.append(f"weekly momentum turning up (RSI {_n(w['metrics'].get('rsi'), 1)} rising, MACD histogram rising)")
    d = st["bb"].get("1D")
    if ok(d) and (d["metrics"].get("percent_b") or 0) >= 0.5 and d["metrics"].get("middle_direction") != "Falling":
        ev.append(f"daily close above a daily middle band that is no longer falling ({_rs(d['metrics'].get('middle'))})")
    rw = [tf for tf in ("1W", "1D") if ok(st["bb"].get(tf)) and st["bb"][tf]["signal"] == "LOWER_BAND_REVERSAL_WATCH"]
    if rw:
        ev.append(f"Bollinger lower band reversal watch on {', '.join(rw)}")
    dv = [tf for tf in ("1W", "1D") if ok(st["rsi"].get(tf)) and any(x["type"] == "REGULAR_BULLISH" for x in st["rsi"][tf]["metrics"].get("divergences") or [])]
    if dv:
        ev.append(f"bullish RSI divergence on {', '.join(dv)}")
    cx = [tf for tf in ("1W", "1D") if ok(st["macd"].get(tf)) and (st["macd"][tf]["metrics"].get("last_cross") or "").startswith("BULLISH")
          and (st["macd"][tf]["metrics"].get("last_cross_ago") if st["macd"][tf]["metrics"].get("last_cross_ago") is not None else 99) <= 5]
    if cx:
        ev.append(f"MACD bullish cross on {', '.join(cx)} within 5 candles")
    return ev


def _direction_words(c: dict | None) -> str:
    if not ok(c):
        return "—"
    m = c["metrics"]
    return f"{(m.get('middle_direction') or '?')}, price {'above' if (m.get('percent_b') or 0) >= 0.5 else 'below'} the middle band"


def monthly_lower(st: dict, cfg: Settings) -> dict | None:
    c = st["bb"].get("1M")
    if not ok(c) or not liquid(st, cfg):
        return None
    m = c["metrics"]
    lower = m.get("lower")
    if not lower or lower <= 0:
        return None
    d = st["bb"].get("1D")
    now = (d["metrics"].get("price") if ok(d) else None) or m.get("price")
    dist = (now / lower - 1) * 100
    touch, ago = m.get("lower_touch"), m.get("lower_touch_last_ago")
    if dist > cfg.monthly_proximity_pct:
        return None                     # touched earlier but bounced away: the current price must still be near the band
    if now < lower or touch == "close_below":
        state = "Monthly lower band penetration"
    elif touch or (ago is not None and ago <= 1):
        state = "Monthly lower band touch"
    else:
        state = "Approaching monthly lower band"
    ev = _reversal_evidence(st)
    reversal = "Reversal developing" if len(ev) >= cfg.reversal_evidence else "No reversal confirmation"
    mdir = m.get("middle_direction")
    wdir = (st["bb"].get("1W") or {}).get("metrics", {}).get("middle_direction") if ok(st["bb"].get("1W")) else None
    if mdir == "Rising":
        structure = "Pullback in a rising long-term trend"
    elif mdir == "Flat":
        structure = "Long-term range"
    elif wdir == "Falling":
        structure = "Structural downtrend (monthly and weekly falling)"
    else:
        structure = "Monthly downtrend, weekly stabilising"
    mr = st["rsi"].get("1M")
    mrsi = m.get("rsi14")
    rsi_up = ok(mr) and mr["metrics"].get("direction") == "Rising"
    w = st["rsi"].get("1W")
    parts = {
        "proximity": 25 if state.endswith("penetration") else 22 if state.endswith("touch") else 20 * clamp(1 - dist / cfg.monthly_proximity_pct),
        "reversal": 25 * clamp(len(ev) / 3),
        "stabilising": (7 if ok(w) and w["metrics"].get("direction") == "Rising" else 0)
                       + (7 if ok(d) and (d["metrics"].get("percent_b") or 0) >= 0.5 else 0)
                       + (6 if ok(d) and d["metrics"].get("middle_direction") != "Falling" else 0),
        "long_term_trend": {"Rising": 15, "Flat": 9}.get(mdir, 0),
        "rsi": (6 if mrsi is not None and mrsi <= 40 else 2) + (4 if rsi_up else 0),
        "volatility": 5 * clamp((m.get("bandwidth_percentile") or 0) / 100),
        "risk": (-15 if structure.startswith("Structural") else 0) + (-5 if (m.get("drawdown_12_pct") or 0) < -50 else 0),
    }
    score = round(sum(parts.values()), 1)
    why = [f"{state.lower()}: current price {_rs(now)} is {_n(dist)}% from the monthly lower band {_rs(lower)}"
           + (f"; the last completed month's {'close was below' if touch == 'close_below' else 'low reached'} it" if touch else
              f"; touched {ago} month{'s' if ago != 1 else ''} before the last" if ago is not None and ago <= 1 else ""),
           f"monthly bands {_rs(lower)} / {_rs(m.get('middle'))} / {_rs(m.get('upper'))}, %B {_n(m.get('percent_b'))}, bandwidth {_n(m.get('bandwidth_pct'))}% (percentile {_n(m.get('bandwidth_percentile'), 0)})",
           f"long-term structure: {structure.lower()} (monthly middle band {(mdir or 'unmeasured').lower()})",
           f"monthly RSI {_n(mrsi, 1)}{' and rising' if rsi_up else ''}; 12-month drawdown {_n(m.get('drawdown_12_pct'), 1)}%",
           f"reversal evidence ({len(ev)} of {cfg.reversal_evidence} needed): {'; '.join(ev) if ev else 'none yet'}",
           "the price is the last daily close, set against the last completed month's bands; the forming month is not a completed candle"]
    pending = [] if reversal == "Reversal developing" else ["more signs of recovery: weekly RSI and MACD histogram both turning up, a daily close above a flattening daily middle band, a MACD bullish cross or a bullish divergence"]
    invalid = [f"a monthly close below the lower band ({_rs(lower)}) with the bands widening", "the weekly middle band falling with price below it"]
    return {**base(st, "1M"), "label": state, "reversal": reversal, "structure": structure, "score": score, "parts": {k: round(v, 1) for k, v in parts.items()},
            "why": why, "pending": pending, "invalidation": invalid,
            "cols": {"lower": lower, "middle": m.get("middle"), "upper": m.get("upper"), "bandwidth": m.get("bandwidth_pct"), "dist_lower_pct": round(dist, 2),
                     "percent_b": m.get("percent_b"), "rsi": mrsi, "weekly_trend": _direction_words(st["bb"].get("1W")),
                     "daily_trend": _direction_words(d), "drawdown": m.get("drawdown_12_pct"), "rvol": m.get("relative_volume"),
                     "evidence": len(ev), "last_completed": m.get("last_completed")}}


# ── 3. RSI bullish divergence + MACD bullish cross below zero ─────────────────────────────────────────────────────
def div_macd(st: dict, cfg: Settings) -> dict | None:
    """Returns entries for the main list (group 'both') and the two sub-filters ('rsi_only', 'macd_only')."""
    tf = cfg.div_tf
    r, mc = st["rsi"].get(tf), st["macd"].get(tf)
    if not liquid(st, cfg) or not (ok(r) or ok(mc)):
        return None
    types = ("REGULAR_BULLISH", "HIDDEN_BULLISH") if cfg.hidden_divergence else ("REGULAR_BULLISH",)
    divs = sorted([x for x in ((r["metrics"].get("divergences") or []) if ok(r) else []) if x["type"] in types and x["age"] <= cfg.div_max_age],
                  key=lambda x: (x["type"] != "REGULAR_BULLISH", x["age"]))
    div = divs[0] if divs else None
    mm = mc["metrics"] if ok(mc) else {}
    cross = mm.get("last_cross") == "BULLISH below zero" and (mm.get("last_cross_ago") is not None and mm["last_cross_ago"] <= cfg.cross_max_age)
    improving = cross and (mm.get("histogram_direction") == "Rising" or (mm.get("histogram_change_since_cross") or 0) > 0)
    if not div and not cross:
        return None
    group = "both" if div and cross and improving else "rsi_only" if div and not cross else "macd_only" if cross and not div else "both_stale"
    if group == "both_stale":
        group = "rsi_only"          # the cross is there but the histogram is no longer improving: not the combined setup
    bb = (st["bb"].get(tf) or {}).get("metrics") or {}
    rvol = bb.get("relative_volume")
    bull, readable, trend_txt = trend_of(st, HIGHER[tf])
    rm = r["metrics"] if ok(r) else {}
    price = bb.get("price") or rm.get("price")
    stabilised = bool(div and price and price >= div["p2"]["price"])
    streak = mm.get("histogram_rising_candles") or 0
    rsi_score, macd_score = (st.get("rsi_conf") or {}).get("score"), (st.get("macd_conf") or {}).get("score")
    parts = {
        "divergence": 25 * clamp((div["strength"] if div else 0) / 10) * (1 if not div or div["type"] == "REGULAR_BULLISH" else 0.7),
        "freshness": (10 * clamp(1 - div["age"] / (cfg.div_max_age + 1)) if div else 0) + (10 * clamp(1 - mm["last_cross_ago"] / (cfg.cross_max_age + 1)) if cross else 0),
        "histogram": 15 * clamp(streak / 5) if streak > 0 else 0,
        "volume": 10 if (rvol or 0) >= 1.5 else 6 if (rvol or 0) >= 1 else 2 if rvol is not None else 0,
        "higher_trend": 10 * (bull / readable if readable else 0),
        "stabilising": (5 if stabilised else 0) + (5 if rm.get("direction") == "Rising" else 0),
        "alignment": ((rsi_score or 0) + (macd_score or 0)) / 20,
    }
    score = round(sum(parts.values()), 1)
    why = []
    if div:
        why.append(f"{tf} {div['type'].replace('_', ' ').lower()} divergence ({div['status'].replace('_', ' ').lower()}): price low {_rs(div['p1']['price'])} → {_rs(div['p2']['price'])} "
                   f"({div['p1']['date'][:16]} → {div['p2']['date'][:16]}), RSI low {_n(div['p1']['rsi'], 1)} → {_n(div['p2']['rsi'], 1)}; strength {_n(div['strength'], 1)}/10, {div['age']} candles ago")
    else:
        why.append(f"no recent bullish RSI divergence on {tf} (within {cfg.div_max_age} candles)")
    if mm.get("last_cross"):
        why.append(f"{tf} MACD last cross: {mm['last_cross'].lower()}, {mm.get('last_cross_ago')} candles ago ({(mm.get('last_cross_date') or '')[:16]}); MACD {_n(mm.get('macd'), 3)} vs signal {_n(mm.get('signal_line'), 3)}, histogram {_n(mm.get('histogram'), 3)} ({(mm.get('histogram_direction') or '').lower()}, {streak:+d} candles)")
    else:
        why.append(f"no MACD signal-line cross on {tf} in the last 20 candles")
    if cross and not improving:
        why.append("the MACD histogram is no longer improving since the cross")
    why += [f"relative volume {_n(rvol)}", f"higher timeframe trend: {trend_txt}",
            f"price {_rs(price)} {'holds above' if stabilised else 'is below'} the latest pivot low" if div else "",
            f"RSI score {_n(rsi_score, 0)}, MACD score {_n(macd_score, 0)} across timeframes"]
    pending = []
    if group != "both":
        pending.append("the MACD bullish cross below zero" if group == "rsi_only" else "a bullish RSI divergence")
    if cross:
        pending.append(f"the {tf} MACD line crossing above zero")
    if bb.get("percent_b") is not None and bb["percent_b"] < 0.5:
        pending.append(f"a {tf} close above the middle band ({_rs(bb.get('middle'))})")
    invalid = [f"a {tf} close below the latest pivot low ({_rs(div['p2']['price'])}): the divergence fails" if div else "",
               f"a {tf} MACD cross back below the signal line"]
    return {**base(st, tf), "label": {"both": "RSI divergence + MACD cross", "rsi_only": "RSI divergence only", "macd_only": "MACD cross below zero only"}[group],
            "group": group, "score": score, "parts": {k: round(v, 1) for k, v in parts.items()}, "why": [w for w in why if w], "pending": pending,
            "invalidation": [x for x in invalid if x],
            "cols": {"rsi": rm.get("rsi"), "div_type": div["type"] if div else None, "div_strength": div["strength"] if div else None, "div_age": div["age"] if div else None,
                     "prev_low": div["p1"]["price"] if div else None, "latest_low": div["p2"]["price"] if div else None,
                     "prev_rsi": div["p1"]["rsi"] if div else None, "latest_rsi": div["p2"]["rsi"] if div else None,
                     "macd": mm.get("macd"), "signal_line": mm.get("signal_line"), "histogram": mm.get("histogram"),
                     "cross_ago": mm.get("last_cross_ago") if cross else None, "cross_date": mm.get("last_cross_date") if cross else None,
                     "rvol": rvol, "last_completed": rm.get("last_completed") or mm.get("last_completed")}}


# ── 4. High multi-timeframe confluence ────────────────────────────────────────────────────────────────────────────
def confluence(st: dict, cfg: Settings) -> dict | None:
    conf = st.get("conf") or {}
    if conf.get("score") is None or conf["score"] < cfg.min_confluence or conf.get("limited") or not liquid(st, cfg):
        return None
    if conf.get("status") in ("WEAK_ALIGNMENT", "BEARISH"):
        return None                     # a high score with one or no bullish higher timeframe is not high alignment
    d = st["bb"].get("1D")
    rsi_d, macd_d = st["rsi"].get("1D"), st["macd"].get("1D")
    chips = {tf: ([st["bb"][tf]["signal"], st["bb"][tf]["direction"], st["bb"][tf]["detail"]] if st["bb"].get(tf) else None) for tf in
             ("1M", "1W", "1D", "4H", "2H", "1H", "30M", "15M", "10M", "5M")}
    dm = d["metrics"] if ok(d) else {}
    ext = extension(dm) if dm else "Low"
    rsi_score, macd_score = (st.get("rsi_conf") or {}).get("score"), (st.get("macd_conf") or {}).get("score")
    # ranked by the Bollinger confluence score; the RSI and MACD scores only break ties
    score = round(conf["score"] + ((rsi_score or 0) + (macd_score or 0)) / 2000, 3)
    why = [f"Bollinger confluence score {conf['score']:.0f} (minimum {cfg.min_confluence:g}): {conf.get('status_label')}",
           *(conf.get("reasons") or [])[:6],
           f"RSI score {_n(rsi_score, 0)}, MACD score {_n(macd_score, 0)}; daily RSI {_n((rsi_d or {}).get('metrics', {}).get('rsi'), 1)}, daily MACD {((macd_d or {}).get('signal') or '—').replace('_', ' ').lower()}",
           f"extension risk {ext.lower()}" + ("" if conf.get("intraday") else "; no intraday candles: scored on 1M/1W/1D only")]
    ref = refine(st["bb"], None, conf.get("status"))   # what the refinement engine says is still to come, and what breaks it
    return {**base(st, "1D"), "label": conf.get("status_label") or "", "score": score, "why": why,
            "pending": [] if ref["confirmed"] else [ref["trigger"]], "invalidation": ref["invalidation"],
            "cols": {"score": conf["score"], "chips": chips, "setup": d["signal"] if ok(d) else None, "setup_detail": d.get("detail") if ok(d) else None,
                     "rsi": (rsi_d or {}).get("metrics", {}).get("rsi") if ok(rsi_d) else None,
                     "macd": macd_d["signal"] if ok(macd_d) else None, "rvol": dm.get("relative_volume"), "readiness": conf.get("status"),
                     "rsi_score": rsi_score, "macd_score": macd_score, "intraday": conf.get("intraday"), "extension": ext}}


# ── 5. Refined entry candidates ───────────────────────────────────────────────────────────────────────────────────
LTF_BB = {"SQUEEZE", "SQUEEZE_BUILDING"}
LTF_RSI = {"APPROACHING", "APPROACHING_AGAIN", "FRESH_BREAKOUT", "BULLISH_DIVERGENCE"}
LTF_MACD = {"BULLISH_CROSS", "ZERO_CROSS_UP", "BEARISH_FADING"}
MACD_WORDS = {"BULLISH_CROSS": "bullish cross", "ZERO_CROSS_UP": "crossed above zero", "BEARISH_FADING": "turning up (histogram rising below zero)"}


def _setup_type(st: dict) -> str:
    d, w = st["bb"].get("1D"), st["bb"].get("1W")
    dk = f"{d['signal']}:{d.get('detail') or ''}" if ok(d) else ""
    dm = d["metrics"] if ok(d) else {}
    r, mc = st["rsi"].get("1D"), st["macd"].get("1D")
    if ok(r) and ok(mc) and any(x["type"] == "REGULAR_BULLISH" for x in r["metrics"].get("divergences") or []) and (mc["metrics"].get("last_cross") or "").startswith("BULLISH") and given(mc["metrics"].get("last_cross_ago"), 99) <= 5:
        return "Bullish RSI divergence with MACD confirmation"
    if dk.startswith("MIDDLE_BAND_PULLBACK"):
        return "Pullback to the middle band in an uptrend"
    if dk.startswith("SQUEEZE_RELEASE:bullish") or (dk.startswith("BULLISH_BREAKOUT") and (dm.get("bandwidth_change_5_pct") or 0) > 10):
        return "Fresh upper band breakout after a squeeze"
    if (dm.get("upper_touch_last_ago") or 0) >= 2 and (dm.get("upper_touch_last_ago") or 99) <= 10 and 0.6 <= (dm.get("percent_b") or 0) < 0.95:
        return "Breakout retest"
    if d and d["signal"] == "UPPER_BAND_RIDE" or (ok(w) and w["signal"] in ("BULLISH_BREAKOUT", "UPPER_BAND_RIDE")):
        if any(ok(st["bb"].get(t)) and st["bb"][t]["signal"] in LTF_BB for t in ("1H", "30M", "15M", "10M", "5M")):
            return "Lower timeframe consolidation after a higher timeframe breakout"
    if dk.startswith("BAND_EXPANSION:bullish"):
        return "Volatility expansion with multi-timeframe alignment"
    if dk.startswith("SQUEEZE"):
        return "Daily squeeze"
    if dk.startswith("BULLISH_BREAKOUT"):
        return "Daily upper band breakout"
    if ok(w) and w["signal"] in CONSTRUCTIVE:
        return f"Weekly {w['signal'].replace('_', ' ').lower()} (daily {(d['signal'] if ok(d) else 'unreadable').replace('_', ' ').lower()})"
    return f"Daily {(d['signal'] if ok(d) else 'unreadable').replace('_', ' ').lower()}"


def reward_risk(st: dict) -> dict:
    """A reference reward:risk read from the bands: reward to the daily upper band (the weekly upper band once price is
    at the daily one), risk to the daily middle band (the lower band when price is under the middle). Not a target or a
    stop-loss: the same band levels the refinement engine names as invalidation and reference levels."""
    d, w = st["bb"].get("1D"), st["bb"].get("1W")
    if not ok(d):
        return {"ratio": None, "text": "no daily bands"}
    m = d["metrics"]
    price, mid, up, lo = m.get("price"), m.get("middle"), m.get("upper"), m.get("lower")
    wup = w["metrics"].get("upper") if ok(w) else None
    if not price or mid is None or up is None:
        return {"ratio": None, "text": "no daily bands"}
    risk_level, risk_name = (mid, "daily middle band") if price > mid else (lo, "daily lower band")
    reward_level, reward_name = (up, "daily upper band") if up > price * 1.005 else ((wup, "weekly upper band") if wup and wup > price * 1.005 else (None, None))
    risk = price - risk_level if risk_level is not None else None
    if not reward_level or not risk or risk <= 0:
        return {"ratio": None, "text": "no measurable reward or risk from the bands"}
    ratio = (reward_level - price) / risk
    return {"ratio": round(ratio, 2), "reward_level": round(reward_level, 2), "risk_level": round(risk_level, 2),
            "text": f"{ratio:.2f}: reward to the {reward_name} {_rs(reward_level)}, risk to the {risk_name} {_rs(risk_level)} (reference levels, not a target or a stop)"}


def refined(st: dict, cfg: Settings) -> dict | None:
    conf = st.get("conf") or {}
    if not conf.get("intraday") or not liquid(st, cfg):
        return None                      # entry timing needs the intraday timeframes
    cells = st["bb"]
    d, w = cells.get("1D"), cells.get("1W")
    ref = refine(cells, None, conf.get("status"))
    setup_ok = any(ok(c) and c["signal"] in CONSTRUCTIVE and c["direction"] != "bearish" for c in (d, w))
    daily_bearish = ok(d) and d["signal"] in BB_BEARISH
    if ref["bias"] != "Bullish" or not setup_ok or daily_bearish:
        return None
    improving = [t for t in ("4H", "2H") if (ok(cells.get(t)) and cells[t]["metrics"].get("middle_direction") == "Rising")
                 or (ok(st["macd"].get(t)) and st["macd"][t]["metrics"].get("histogram_direction") == "Rising")
                 or (ok(st["rsi"].get(t)) and st["rsi"][t]["metrics"].get("direction") == "Rising")]
    structure = [t for t in ("1H", "30M") if ok(cells.get(t)) and (cells[t]["metrics"].get("percent_b") or 0) >= 0.5 and cells[t]["signal"] not in BB_BEARISH]
    triggers = []
    for t in ("15M", "10M", "5M"):
        b, r, mc = cells.get(t), st["rsi"].get(t), st["macd"].get(t)
        if ok(b) and (b["signal"] in LTF_BB or (b["signal"] == "MIDDLE_BAND_PULLBACK" and b.get("detail") == "approaching")
                      or (b["signal"] in ("BULLISH_BREAKOUT", "SQUEEZE_RELEASE") and b["direction"] == "bullish")):
            triggers.append(f"{t} Bollinger {b['signal'].replace('_', ' ').lower()}")
        if ok(r) and r["signal"] in LTF_RSI:
            triggers.append(f"{t} RSI {r['signal'].replace('_', ' ').lower()}")
        if ok(mc) and mc["signal"] in LTF_MACD:
            triggers.append(f"{t} MACD {MACD_WORDS[mc['signal']]}")
    trig_tf = next((x.split()[0] for x in triggers), None)
    tm = (cells.get(trig_tf) or {}).get("metrics", {}) if trig_tf else {}
    rvol = tm.get("relative_volume") if trig_tf else (d["metrics"].get("relative_volume") if ok(d) else None)
    rr = reward_risk(st)
    rr_ok = rr["ratio"] is not None and rr["ratio"] >= cfg.min_reward_risk
    ext = ref["extension"]
    if ext == "High" or conf.get("status") == "EXTENDED":
        timing = "EXTENDED"
    elif ref["confirmed"] and structure:
        timing = "ENTRY_TRIGGER_CONFIRMED"
    elif triggers and improving:
        timing = "ENTRY_TRIGGER_DEVELOPING"
    elif improving and structure:
        timing = "APPROACHING_ENTRY"
    else:
        timing = "SETUP_DEVELOPING"
    bull, readable, trend_txt = trend_of(st, ("1M", "1W", "1D"))
    dk_constructive = ok(d) and d["signal"] in CONSTRUCTIVE and d["direction"] != "bearish"
    quality_parts = {
        "higher_trend": 25 * (bull / readable if readable else 0),
        "setup": 20 if dk_constructive else 12,
        "intermediate": 15 * len(improving) / 2,
        "structure": 10 * len(structure) / 2,
        "volume": 10 * clamp((rvol or 0) / 1.5),
        "reward_risk": 10 * clamp((rr["ratio"] or 0) / 2),
        "confluence": (conf.get("score") or 0) / 10,
    }
    quality = round(sum(quality_parts.values()), 1)
    why = [f"higher timeframe bias {ref['bias'].lower()}: {trend_txt}",
           f"setup: {_setup_type(st).lower()} ({ref['setup']})",
           f"4H/2H momentum improving on {', '.join(improving) or 'neither'} (rising middle band, MACD histogram or RSI)",
           f"1H/30M structure favourable on {', '.join(structure) or 'neither'} (at or above the middle band, no bearish class)",
           f"lower timeframe: {'; '.join(triggers) if triggers else 'no 15M/10M/5M signal approaching a trigger'}",
           f"relative volume {_n(rvol)} ({trig_tf or '1D'})",
           f"reward:risk {rr['text']}" + ("" if rr_ok else f" — below {cfg.min_reward_risk:g}, unfavourable"),
           f"extension risk: {ref['extension_reason']}"]
    return {**base(st, "1D"), "label": TIMING_LABEL[timing], "timing": timing, "timing_rank": TIMING[timing], "quality": quality,
            "score": TIMING[timing] * 1000 + quality, "parts": {k: round(v, 1) for k, v in quality_parts.items()},
            "setup_type": _setup_type(st), "rr_ok": rr_ok, "why": why, "pending": [ref["trigger"]] if ref["trigger"] else [],
            "invalidation": ref["invalidation"], "summary": ref["summary"],
            "cols": {"htf": f"{bull}/{readable}", "setup": _setup_type(st), "ltf": triggers[:3], "rvol": rvol, "rr": rr["ratio"], "rr_text": rr["text"],
                     "readiness": timing, "quality": quality, "extension": ext, "improving": improving, "structure": structure}}


def invalidated(st: dict, before: dict) -> dict | None:
    """A stock in yesterday's refined list that no longer qualifies, with the break that removed it."""
    d = st["bb"].get("1D")
    conf = st.get("conf") or {}
    ref = refine(st["bb"], None, conf.get("status")) if st["bb"] else {"bias": "?"}
    breaks = []
    if ok(d) and d["signal"] in BB_BEARISH:
        breaks.append(f"daily {d['signal'].replace('_', ' ').lower()}")
    if ok(d) and (d["metrics"].get("percent_b") or 0) < 0.5:
        breaks.append(f"daily close {_rs(d['metrics'].get('price'))} below the daily middle band {_rs(d['metrics'].get('middle'))}")
    if ref.get("bias") != "Bullish":
        breaks.append(f"higher timeframe bias now {str(ref.get('bias')).lower()}")
    if not breaks:
        return None
    return {**base(st, "1D"), "label": TIMING_LABEL["INVALIDATED"], "timing": "INVALIDATED", "timing_rank": TIMING["INVALIDATED"], "quality": None,
            "score": -1000, "setup_type": (before.get("data") or {}).get("setup_type"), "rr_ok": False,
            "why": [f"listed on {before['as_of']} as {before['label'].lower()}", *breaks], "pending": [], "invalidation": breaks,
            "cols": {"htf": None, "setup": (before.get("data") or {}).get("setup_type"), "ltf": [], "rvol": None, "rr": None, "readiness": "INVALIDATED",
                     "quality": None, "extension": None}}
