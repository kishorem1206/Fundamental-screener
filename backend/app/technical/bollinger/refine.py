"""Entry refinement for one stock (brief §10C, §10D, §11 view 10): what the timeframes say together, written from the
measured values only. No entry, target or stop-loss price is produced: the levels shown are the bands and recent swing
points read from the chart, labelled as technical reference levels, not recommendations.

  bias            higher timeframe bias from 1M/1W/1D: bullish (2+ in a bullish structure), bearish (2+ with a falling
                  middle band and price below it), else mixed.
  setup           the daily (else weekly) class and detail.
  location        where price sits in the bands on 1D, 4H and 1H (%B, distance from the middle band).
  trigger         the event on a named timeframe that would turn the setup into a confirmed trigger, with its level:
                    lower timeframe squeeze      a close above that timeframe's upper band, with relative volume ≥ 1.5
                    pullback (daily or lower)    a close back above the 1H middle band while the daily middle holds
                    daily squeeze / release      a daily close above the daily upper band with bandwidth expanding
                    developing breakout          a second daily close above the upper band, or one on strong volume
                  (already confirmed: says so; bearish or extended: no trigger is described)
  extension       distance from the daily middle band in units of half a band (upper − middle): Low below 1,
                  Moderate 1–1.5, High above 1.5 or a %B over 1.2.
  invalidation    the closes that would break the setup, at the band levels they refer to.
  levels          daily upper/middle/lower, weekly middle, 4H and 1H middle, the 20-day swing high and low.
  summary         the sentences above, joined.
"""
from __future__ import annotations

from app.technical.bollinger.candles import Candle
from app.technical.bollinger.confluence import _key, _ok, _trigger, bullish_tf

LOWER = ("30M", "15M", "10M", "5M")


def _rs(v) -> str:
    return "—" if v is None else f"₹{v:,.2f}"


def _bearish_tf(c: dict | None) -> bool:
    return _ok(c) and c["metrics"].get("middle_direction") == "Falling" and (c["metrics"].get("percent_b") or 0) < 0.5


def refine(cells: dict[str, dict], daily: list[Candle] | None = None, status: str | None = None) -> dict:
    d, w = cells.get("1D"), cells.get("1W")
    dm = d["metrics"] if _ok(d) else {}
    wm = w["metrics"] if _ok(w) else {}
    readable = [t for t in ("1M", "1W", "1D") if _ok(cells.get(t))]
    bull = [t for t in readable if bullish_tf(cells.get(t))]
    bear = [t for t in readable if _bearish_tf(cells.get(t))]
    bias = "Bullish" if len(bull) >= 2 else "Bearish" if len(bear) >= 2 else "Mixed"
    bias_txt = (f"{bias}: {', '.join(bull) or 'none'} in a bullish structure (rising middle band, price at or above it)"
                + (f"; {', '.join(bear)} falling" if bear else "") + (f"; {', '.join(t for t in ('1M', '1W', '1D') if t not in readable)} too little history" if len(readable) < 3 else ""))

    main = d if _ok(d) and d["signal"] not in ("NEUTRAL",) else w if _ok(w) else d
    main_tf = "1D" if main is d else "1W"
    setup = (f"{main_tf} {main['signal'].replace('_', ' ').lower()}" + (f" ({main['detail']})" if main.get("detail") else "")) if _ok(main) else "no readable setup"

    location = []
    for tf in ("1D", "4H", "1H"):
        c = cells.get(tf)
        if _ok(c):
            m = c["metrics"]
            location.append(f"{tf}: %B {m.get('percent_b')}, {m.get('dist_middle_pct')}% from the middle band ({(m.get('position') or '').lower()})")

    # extension risk
    ext_units = None
    if dm.get("upper") and dm.get("middle") and dm.get("price"):
        half = dm["upper"] - dm["middle"]
        ext_units = (dm["price"] - dm["middle"]) / half if half else None
    if dm.get("extended") or (dm.get("percent_b") or 0) > 1.2 or (ext_units is not None and ext_units > 1.5):
        extension = "High"
    elif ext_units is not None and ext_units > 1:
        extension = "Moderate"
    else:
        extension = "Low"
    ext_txt = f"{extension}: price {ext_units:.2f} half-bands from the daily middle band" if ext_units is not None else f"{extension}"

    # trigger condition
    trig = _trigger(cells)
    dk = _key(d) if _ok(d) else None
    trigger, confirmed = None, False
    if status in ("BEARISH",):
        trigger = "None described: the daily and weekly structure is bearish."
    elif extension == "High":
        trigger = "None described: price is already extended from the daily middle band; a pullback toward it would be the reference."
    elif trig:
        tm, (name, _, detail) = cells[trig[0]]["metrics"], trig[1].partition(":")
        confirmed, name = detail != "developing", name.replace("_", " ").lower()   # a developing breakout has neither high volume nor a second close
        trigger = (f"Confirmed on {trig[0]}: {name}" + (f" ({detail})" if detail and detail != "confirmed" else "") if confirmed else f"Started on {trig[0]}, not confirmed yet: {name}") + f", close {_rs(tm.get('price'))} vs upper band {_rs(tm.get('upper'))}."
    elif dk == "BULLISH_BREAKOUT:confirmed":
        confirmed = True
        trigger = f"Confirmed on 1D: close {_rs(dm.get('price'))} above the upper band {_rs(dm.get('upper'))}."
    else:
        lower_sq = next((t for t in LOWER if _ok(cells.get(t)) and cells[t]["signal"] in ("SQUEEZE", "SQUEEZE_BUILDING")), None)
        lower_pb = next((t for t in LOWER if _key(cells.get(t)) == "MIDDLE_BAND_PULLBACK:approaching"), None)
        h1 = cells.get("1H")
        if dk and dk.startswith("MIDDLE_BAND_PULLBACK") or lower_pb:
            trigger = (f"A close back above the 1H middle band ({_rs(h1['metrics'].get('middle')) if _ok(h1) else '—'}) while the daily close holds "
                       f"above the daily middle band ({_rs(dm.get('middle'))}).")
        elif lower_sq:
            lm = cells[lower_sq]["metrics"]
            trigger = f"A {lower_sq} close above its upper band ({_rs(lm.get('upper'))}) with relative volume of 1.5 or more, while the daily setup holds."
        elif dk in ("SQUEEZE", "SQUEEZE_BUILDING", "SQUEEZE_RELEASE:bullish", "SQUEEZE_RELEASE:neutral"):
            trigger = f"A daily close above the upper band ({_rs(dm.get('upper'))}) with bandwidth expanding."
        elif dk == "BULLISH_BREAKOUT:developing":
            trigger = f"A second daily close above the upper band ({_rs(dm.get('upper'))}), or one on relative volume of 1.5 or more."
        elif dk == "UPPER_BAND_RIDE":
            trigger = f"No fresh trigger: an established ride. A pullback toward the daily middle band ({_rs(dm.get('middle'))}) is the usual reference."
        else:
            trigger = "No trigger condition: the timeframes do not form a setup yet."

    # invalidation
    invalid = []
    if _ok(d):
        if dk and (dk.startswith("MIDDLE_BAND_PULLBACK") or dk == "UPPER_BAND_RIDE" or dk.startswith("BULLISH_BREAKOUT")):
            invalid.append(f"a daily close below the daily middle band ({_rs(dm.get('middle'))})")
        if dk and dk.startswith("BULLISH_BREAKOUT"):
            invalid.append(f"a daily close back inside the bands below the upper band ({_rs(dm.get('upper'))}) on the next candles (a failed breakout)")
        if dk in ("SQUEEZE", "SQUEEZE_BUILDING") or (dk or "").startswith("SQUEEZE_RELEASE"):
            invalid.append(f"a daily close below the lower band ({_rs(dm.get('lower'))}): the squeeze resolving down")
    if _ok(w):
        invalid.append(f"the weekly middle band ({_rs(wm.get('middle'))}) turning down with the weekly close below it")
    if not invalid:
        invalid.append("no setup to invalidate")

    # reference levels from the chart
    levels = []
    for tf, key, name in (("1D", "upper", "Daily upper band"), ("1D", "middle", "Daily middle band"), ("1D", "lower", "Daily lower band"),
                          ("1W", "middle", "Weekly middle band"), ("4H", "middle", "4H middle band"), ("1H", "middle", "1H middle band")):
        c = cells.get(tf)
        if _ok(c) and c["metrics"].get(key) is not None:
            levels.append({"name": name, "value": c["metrics"][key], "timeframe": tf})
    done = [c for c in (daily or []) if c.complete][-20:]
    if len(done) >= 10:
        levels.append({"name": f"{len(done)}-day swing high", "value": round(max(c.high for c in done), 2), "timeframe": "1D"})
        levels.append({"name": f"{len(done)}-day swing low", "value": round(min(c.low for c in done), 2), "timeframe": "1D"})

    # the written summary, from the values above
    s = []
    if _ok(w):
        wsig = w["signal"].replace("_", " ").lower()
        s.append(f"Weekly: {wsig}, middle band {(wm.get('middle_direction') or 'unknown').lower()}, bandwidth at {_pct(wm.get('bandwidth_percentile'))}.")
    if _ok(d):
        s.append(f"Daily: {d['signal'].replace('_', ' ').lower()}{' (' + d['detail'] + ')' if d.get('detail') else ''}; price {(dm.get('position') or '').lower()}, "
                 f"%B {dm.get('percent_b')}, middle band {(dm.get('middle_direction') or 'unknown').lower()}.")
    mid = [t for t in ("4H", "2H", "1H") if _ok(cells.get(t))]
    if mid:
        rising = [t for t in mid if cells[t]["metrics"].get("middle_direction") == "Rising"]
        expanding = [t for t in mid if cells[t]["metrics"].get("bandwidth_status") == "Expanding"]
        s.append(f"Intermediate: middle band rising on {len(rising)} of {len(mid)} ({', '.join(rising) or 'none'})"
                 + (f"; bandwidth expanding on {', '.join(expanding)}" if expanding else "") + ".")
    low = [t for t in LOWER if _ok(cells.get(t))]
    if low:
        s.append("Lower timeframes: " + "; ".join(f"{t} {cells[t]['signal'].replace('_', ' ').lower()}" for t in low) + ".")
    else:
        s.append("No intraday candles for this stock yet.")
    s.append(f"Bias {bias.lower()}; {'trigger confirmed' if confirmed else 'no trigger confirmed yet'}; extension risk {extension.lower()}.")

    return {"bias": bias, "bias_reason": bias_txt, "setup": setup, "location": location, "trigger": trigger, "confirmed": confirmed,
            "extension": extension, "extension_reason": ext_txt, "invalidation": invalid, "levels": levels, "summary": " ".join(s),
            "note": "Reference levels are the bands and recent swing points read from the chart, not entry, target or stop-loss recommendations."}


def _pct(p) -> str:
    """Bandwidth percentile in words (100 = the widest of the lookback)."""
    if p is None:
        return "an unmeasured part of its range"
    if p <= 5:
        return "the narrowest of its range"
    if p >= 95:
        return "the widest of its range"
    return f"the {p:.0f}th percentile of its range"
