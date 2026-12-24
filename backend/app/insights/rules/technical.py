"""One stock on one timeframe: what the app's RSI, MACD and Bollinger readings say, on completed candles. Each function takes the reading
as the page has it (mtf/rsi.py, mtf/macd.py, bollinger/engine.py) and works nothing out again."""
from __future__ import annotations

from .. import render as say
from ..contract import Finding, Reading, Row

NAMES = {"1M": "monthly", "1W": "weekly", "1D": "daily", "4H": "4-hour", "2H": "2-hour", "1H": "1-hour", "30M": "30-minute", "15M": "15-minute", "10M": "10-minute", "5M": "5-minute"}
PARTS = {"htf": "the longer timeframes", "setup": "the setup", "intermediate": "the hourly timeframes", "momentum": "momentum", "volume": "volume", "entry": "the short timeframes", "risk": "the room left before it is stretched"}
CUTS = {"bearish": "a longer timeframe points down", "against_trend": "the short timeframes point up while the daily or weekly chart points down", "extension": "price is stretched above its bands"}
STRONG, DEVELOPING, OUTSIDE = 75, 55, 1.5


def named(tf: str) -> str:
    """A timeframe as an adjective. Takes the chart's own notation too: 75m, 2D, 3M."""
    if tf in NAMES:
        return NAMES[tf]
    n, unit = tf[:-1], tf[-1]
    return f"{n}-{ {'m': 'minute', 'H': 'hour', 'D': 'day', 'W': 'week', 'M': 'month'}[unit] }"


def swing(iso: str, tf: str) -> str:
    """When a candle was, from its start. A weekly or monthly candle is named by its week or month."""
    d = say.day(iso)
    return f"the week of {d}" if tf == "1W" else d.split(" ", 1)[1] if tf == "1M" else say.moment(iso)


def _candles(n: int) -> str:
    return f"{n} candle" if n == 1 else f"{n} candles"


def _ago(n: int) -> str:
    return "on the last candle" if n == 0 else f"{_candles(n)} ago"


def rsi_state(m: dict, tf: str) -> Finding:
    rows = [Row("RSI now", f"{m['rsi']:.1f}"), Row("Three candles ago", f"{m['rsi_3_ago']:.1f}"), Row("Range over 20 candles", f"{m['rsi_min_20']:.0f} to {m['rsi_max_20']:.0f}"), Row("The page’s label", m["signal"]["label"])]
    return Finding("TA_RSI_STATE_001", f"{m['zone']}_{m['direction']}".upper(), "state", "high", "A", {"rsi": f"{m['rsi']:.1f}", "before": f"{m['rsi_3_ago']:.1f}", "timeframe": named(tf)}, {}, rows, window=tf)


def divergences(m: dict, tf: str) -> list[Finding]:
    """The newest of each kind, as the reading lists them."""
    out, seen = [], set()
    for d in m.get("divergences") or []:
        kind = d["type"]
        if kind in seen or kind == "HIDDEN_BEARISH":
            continue
        seen.add(kind)
        a, b = d["p1"], d["p2"]
        rows = [Row("Price", f"{say.grouped(a['price'], 2)} to {say.grouped(b['price'], 2)}"), Row("RSI", f"{a['rsi']:.1f} to {b['rsi']:.1f}"), Row("Second swing", _ago(d["age"])),
                Row("Strength, by the app", f"{d['strength']:.0f} of 100")]
        out.append(Finding("TA_DIVERGENCE_001", kind, "divergence", "medium", "B", {"first": swing(str(a["date"]), tf), "second": swing(str(b["date"]), tf)}, {}, rows, window=tf))
    return out


def rsi_frames(cells: dict[str, dict], up, cfg: dict[str, float]) -> Finding | None:
    """`up` is the app's own test (rsi.bullish_tf)."""
    read = [tf for tf in NAMES if (cells.get(tf) or {}).get("status") == "OK"]
    if len(read) < cfg["ta_agree_read"]:
        return None
    ups = [tf for tf in read if up(cells[tf])]
    differ = int(cfg["ta_agree_differ"])
    cls = "AGREE_UP" if len(ups) >= len(read) - differ else "NONE_UP" if not ups else "AGREE_DOWN" if len(ups) <= differ else "SPLIT_MOSTLY_UP" if len(ups) > len(read) / 2 else "SPLIT"
    rows = [Row(NAMES[tf].capitalize(), f"RSI {cells[tf]['rsi']:.1f}, {cells[tf]['direction'].lower()}", "up" if tf in ups else "not up") for tf in read]
    values = {"read": str(len(read))} | ({"up": str(len(ups))} if ups else {})
    if cls.startswith("SPLIT"):
        values["names"] = say.listed([NAMES[tf] for tf in read if (tf in ups) == (cls == "SPLIT")])
    return Finding("TA_RSI_TF_AGREEMENT_001", cls, "frames", "medium", "B", values, {}, rows)


def macd_cross(m: dict, tf: str, fresh: int) -> Finding:
    kind = m["signal"]["class"]
    rows = [Row("MACD", f"{m['macd']:.2f}"), Row("Signal line", f"{m['signal_line']:.2f}")]
    if m.get("last_cross"):
        rows.append(Row("Last cross of the signal line", _ago(m["last_cross_ago"]), f"{swing(m['last_cross_date'], tf)}, {'up' if m['last_cross'].startswith('BULLISH') else 'down'}"))
    make = lambda cls, values, words=None: Finding("TA_MACD_CROSS_001", cls, "state", "high", "A", values, words or {}, rows, window=tf)  # noqa: E731
    if m.get("last_cross") and m["last_cross_ago"] < fresh:
        way, side = m["last_cross"].split(" ", 1)
        return make(f"{'UP' if way == 'BULLISH' else 'DOWN'}_{side.replace(' ', '_').upper()}", {"ago": _ago(m["last_cross_ago"])})
    if kind in ("ZERO_CROSS_UP", "ZERO_CROSS_DOWN"):
        return make(kind, {"ago": _ago(m["zero_cross_ago"])})
    return make("NO_CROSS", {"fresh": str(fresh)}, {"side": "above" if m["above_signal"] else "below", "zero": "above" if m["above_zero"] else "below"})


def macd_histogram(m: dict, tf: str) -> Finding | None:
    hist, run = m["histogram"], m["histogram_rising_candles"]
    if not hist or m["histogram_direction"] == "Flat":
        return None
    cls = f"{'UP' if hist > 0 else 'DOWN'}_{'GROWING' if (run > 0) == (hist > 0) else 'SHRINKING'}"
    rows = [Row("Histogram", f"{say.signed(hist, 2)}", f"{say.signed(m['histogram_prev'], 2)} one candle ago")]
    if m.get("macd_pct_of_price") is not None:
        rows.append(Row("MACD as a share of price", say.signed_pct(m["macd_pct_of_price"] / 100, 2)))
    return Finding("TA_MACD_HISTOGRAM_001", cls, "state", "high", "A", {"run": _candles(abs(run))}, {}, rows, window=tf)


def bands_position(m: dict, tf: str, label: str = "") -> Finding:
    b = m["percent_b"]
    cls = "BELOW_LOWER" if b < 0 else "LOWER_HALF" if b < 0.5 else "UPPER_HALF" if b < 0.8 else "NEAR_UPPER" if b <= 1 else "ABOVE_UPPER" if b < 1.2 else "EXTENDED"
    rows = [Row("Close", say.grouped(m["price"], 2)), Row("Upper band", say.grouped(m["upper"], 2)), Row("Middle band", say.grouped(m["middle"], 2)), Row("Lower band", say.grouped(m["lower"], 2))] + ([Row("The page’s label", label)] if label else [])
    middle = {"Rising": "rising", "Falling": "falling", "Flat": "flat"}.get(m.get("middle_direction"), "too new to have a direction")
    return Finding("TA_BB_POSITION_001", cls, "state", "high", "A", {"b": say.grouped(b, 2), "timeframe": named(tf)}, {"middle": middle}, rows, window=tf)


def bands_width(m: dict, tf: str) -> Finding | None:
    """None when there is too little history to place the width."""
    pct, five, ten = m.get("bandwidth_percentile"), m.get("bandwidth_change_5_pct"), m.get("bandwidth_change_10_pct")
    if pct is None:
        return None
    share = {"share": say.pct(1 - pct / 100, 0), "count": str(m["percentile_window"])}
    if five is not None and five > 10:
        cls, values = "WIDENING", {"change": say.pct(five / 100, 0)}
    elif pct <= 20:
        cls, values = "SQUEEZE", share
    elif ten is not None and ten <= -15 and (five or 0) <= 0 and pct <= 40:
        cls, values = "BUILDING", {**share, "change": say.pct(ten / 100, 0)}
    else:
        cls, values = "ORDINARY", share
    rows = [Row("Narrower than", share["share"], f"of the last {m['percentile_window']} candles")]
    rows += [Row(f"Change over {n} candles", say.signed_pct(v / 100)) for n, v in ((5, five), (10, ten)) if v is not None]
    return Finding("TA_BB_WIDTH_001", cls, "state", "medium", "A", values, {}, rows, window=tf)


def bands_breakout(m: dict, signal: dict, tf: str) -> Finding | None:
    kind, detail, ratio = signal["class"], (signal.get("detail") or "").split(";")[0], m.get("relative_volume")
    if kind == "BEARISH_BREAKDOWN":
        cls = "BREAKDOWN"
    elif kind == "BULLISH_BREAKOUT":
        cls = detail.upper()
    else:
        return None
    gap = m["dist_lower_pct"] if cls == "BREAKDOWN" else m["dist_upper_pct"]
    rows = [Row("Distance from the band", say.pct(gap / 100, 2)), Row("Volume against its average", f"{ratio:.2f} times" if ratio is not None else "not known")]
    test = "volume was high" if ratio is not None and ratio >= OUTSIDE else "the close before was above it too"
    words = {"CONFIRMED": {"test": test}, "DEVELOPING": {"volume": "volume was not high" if ratio is not None else "its volume is not known"}}.get(cls, {})
    return Finding("TA_BB_BREAKOUT_001", cls, "state", "high", "B", {}, words, rows, window=tf)


def volume_ratio(m: dict, tf: str) -> Finding | None:
    ratio = m.get("relative_volume")
    if ratio is None:
        return None
    cls = "HIGH" if ratio >= OUTSIDE else "LOW" if ratio < 1 else "NORMAL"
    rows = [Row("Volume", say.grouped(m["volume"])), *([Row("Average of the 20 candles before", say.grouped(m["volume_sma20"]))] if m.get("volume_sma20") and "20 candles" in (m.get("volume_basis") or "") else [Row("Compared with", m.get("volume_basis") or "its average")])]
    return Finding("TA_VOLUME_RATIO_001", cls, "volume", "medium", "A", {"ratio": f"{ratio:.2f}"}, {}, rows, window=tf)


def score_parts(c: dict) -> Finding | None:
    parts = {k: v for k, v in c["parts"].items() if v["max"]}
    if len(parts) < 2:
        return None
    order = sorted(parts, key=lambda k: -parts[k]["points"] / parts[k]["max"])
    total, cuts = c["score"], c.get("penalties") or []
    cls = ("STRONG" if total >= STRONG else "DEVELOPING" if total >= DEVELOPING else "LOW") + ("_CUT" if cuts else "")
    values, words = {"score": f"{total:.1f}" if any(total < x <= round(total) for x in (STRONG, DEVELOPING)) else f"{total:.0f}", "most": "100"}, {"best": PARTS.get(order[0], order[0]), "weak": PARTS.get(order[-1], order[-1])}
    if cuts:
        values["cut"], words["why"] = f"{sum(p['points'] for p in cuts):g}", say.listed([CUTS[p["kind"]] for p in cuts])
    rows = [Row(PARTS.get(k, k).capitalize(), f"{parts[k]['points']:g} of {parts[k]['max']:g}") for k in order] + [Row("Taken off", f"{p['points']:g}", p["why"]) for p in cuts]
    return Finding("TA_CONFLUENCE_PARTS_001", cls, "score", "medium", "B", values, words, rows)


def unread(cells: dict[str, dict], reading: Reading, rule: str) -> None:
    """Timeframes with too few candles, by name."""
    from ..contract import Gap
    for tf in NAMES:
        name = f"the {NAMES[tf]} reading"
        reading.asked.append(name)
        if (cells.get(tf) or {}).get("status") != "OK":
            reading.gaps.append(Gap(rule, name, "too few candles are stored"))
