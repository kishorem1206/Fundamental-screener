"""The chart page: what is in view, the averages drawn, the panels beside it, and its Technicals and Seasonals screens. Figures come
from the same functions as the page (technical/chart)."""
from __future__ import annotations

from calendar import month_name

from .. import render as say
from ..contract import Finding, Row
from . import technical as ta

CONFIRM_AFTER = "3"


def range_move(candles: list, tf: str, before: list) -> Finding | None:
    """`candles` are the completed ones in view, `before` the 50 ahead of them."""
    if len(candles) < 2:
        return None
    first, last, top, low = candles[0], candles[-1], max(candles, key=lambda c: c.high), min(candles, key=lambda c: c.low)
    moved = last.close / first.close - 1
    on = lambda c: ta.swing(c.start.isoformat(), tf)  # noqa: E731
    steps = sorted(((b.close / a.close - 1, b) for a, b in zip(candles, candles[1:])), key=lambda x: x[0])
    rows = [Row(name, ", ".join(say.signed_pct(m) for m, _ in some), "; ".join(on(c) for _, c in some)) for name, some in (
        ("Largest rises", [x for x in steps[::-1][:3] if x[0] > 0]), ("Largest falls", [x for x in steps[:3] if x[0] < 0])) if some]
    was, now = [c.volume for c in before if c.volume], [c.volume for c in candles if c.volume]
    if len(was) >= 10 and now:
        rows.append(Row("Average volume", f"{sum(now) / len(now) / (sum(was) / len(was)):.2f} times", "that of the 50 candles before"))
    cls = "ROSE" if moved > 0 else "FELL" if moved < 0 else "FLAT"
    values = {"count": say.grouped(len(candles)), "end": say.grouped(last.close, 2), "high": say.grouped(top.high, 2), "high_on": on(top), "low": say.grouped(low.low, 2), "low_on": on(low)}
    if moved:
        values |= {"pct": say.pct(moved, 2), "start": say.grouped(first.close, 2)}
    return Finding("CH_RANGE_MOVE_001", cls, "overview", "high", "A", values, {}, rows, window=tf)


def averages(close: float, drawn: list[tuple[str, float]], cfg: dict[str, float]) -> Finding | None:
    """`drawn` holds the name and last value of each average on the chart."""
    if not drawn:
        return None
    near = [n for n, v in drawn if abs(close / v - 1) * 100 < cfg["ma_near_pct"]]
    above, below = [n for n, v in drawn if close > v and n not in near], [n for n, v in drawn if close < v and n not in near]
    cls = ("BETWEEN" if above and below else "ABOVE" if above else "BELOW" if below else "ONLY") + ("_NEAR" if near else "")
    values = {k: say.listed(v) for k, v in (("above", above), ("below", below), ("at", near)) if v}
    if near:
        values["near"] = f"{cfg['ma_near_pct']:g}%"
    return Finding("TA_MA_POSITION_001", cls, "averages", "medium", "A", values, {}, [Row(n[0].upper() + n[1:], say.grouped(v, 2), f"close {say.signed_pct(close / v - 1)} from it") for n, v in drawn])


def frames(matrix: dict, cfg: dict[str, float]) -> Finding | None:
    """`matrix` is what the Timeframes panel shows, longest first."""
    ok = [r for r in matrix["rows"] if r.get("status") == "ok"]
    if len(ok) < cfg["ta_agree_read"]:
        return None
    n, up, down = len(ok), sum(r["trend"] == "up" for r in ok), sum(r["trend"] == "down" for r in ok)
    side = lambda rows: next((w for w in ("up", "down") if rows and all(r["trend"] == w for r in rows)), None)  # noqa: E731
    long, short = side([r for r in ok if r["tf"] in ("1M", "1W", "1D")]), side([r for r in ok if r["tf"] not in ("1M", "1W", "1D")])
    rows = [Row(ta.named(r["tf"]).capitalize(), f"trend {r['trend']}", f"momentum {r['momentum']}, RSI {r['rsi']:.1f}" if r.get("rsi") is not None else f"momentum {r['momentum']}") for r in ok]
    values, words = {"read": str(n), "up": str(up), "down": str(down), "mixed": str(n - up - down)}, {}
    if up >= n - cfg["ta_agree_differ"]:
        cls, keep = "AGREE_UP", ("up", "read")
    elif down >= n - cfg["ta_agree_differ"]:
        cls, keep = "AGREE_DOWN", ("down", "read")
    elif long and short and long != short:
        cls, keep, words = "LONG_AGAINST_SHORT", (), {"long": long, "short": short}
    elif up and down:
        cls, keep = "SPLIT", ("up", "down", "mixed")
    else:
        cls, keep = ("PART_UP", ("up", "read")) if up else ("PART_DOWN", ("down", "read")) if down else ("NO_TREND", ("read",))
    return Finding("TA_MTF_AGREEMENT_001", cls, "frames", "medium", "B", {k: values[k] for k in keep}, words, rows)


def sector(benchmark: str, closest: bool, latest: dict | None, broad: dict | None, peers: dict, stock_id: str) -> Finding | None:
    """`latest` is measured against the sector's index, `broad` against the Nifty 500."""
    if not latest or not latest.get("quadrant"):
        return None
    mine = next((r for r in peers.get("rows", []) if r["stock_id"] == stock_id), None)
    rows = [Row("RS-Ratio", f"{latest['rs_ratio']:.2f}", "over 100 is ahead"), Row("RS-Momentum", f"{latest['rs_momentum']:.2f}", "over 100 is gaining")]
    if closest:
        rows.append(Row("Index used", benchmark, "the closest one; the sector has none of its own"))
    if broad and broad.get("quadrant") and broad is not latest:
        rows.append(Row("Against the Nifty 500", broad["quadrant"].lower(), f"{broad['rs_ratio']:.2f} and {broad['rs_momentum']:.2f}"))
    values = {"benchmark": benchmark}
    if mine:
        values |= {"rank": str(mine["rank"]), "peers": str(len(peers["rows"])), "group": peers["group"]}
        rows.append(Row("Three months against " + peers["against"], say.signed_pct(mine["rel_3m"] / 100)))
    return Finding("CH_SECTOR_RS_001", latest["quadrant"] + ("_RANKED" if mine else ""), "sector", "medium", "B", values, {}, rows)


_CANDLE = {"confirmed": "CONFIRMED", "failed": "FAILED", "pending": "PENDING", "unconfirmed": "UNCONFIRMED", "confirmed bullish": "LEFT_UP", "confirmed bearish": "LEFT_DOWN", None: "NO_TEST"}
_POINTS = {"bullish": "points up", "bearish": "points down"}


def _a(name: str) -> str:
    name = name[0].lower() + name[1:]
    return name if name.endswith("s") else f"an {name}" if name[0] in "aeiou" else f"a {name}"


def patterns(found: dict, tf: str, start_of) -> list[Finding]:
    """`found` is what the Patterns panel shows; `start_of` turns chart time into a candle's start."""
    out = []
    if found["candlestick"]:
        p = max(found["candlestick"], key=lambda x: x["t"])
        cls = "CANDLE_" + _CANDLE[p["confirmation"]]
        rows = [Row("The pattern by itself", _POINTS.get(p["direction"], "points neither way")), Row("Trend before it", p["prior_trend"] or "none"), Row("Volume over 1.2 times its average", {True: "yes", False: "no", None: "not known"}[p["volume_confirms"]])]
        rows += [Row("Note", r) for r in p.get("reasons", [])]
        out.append(Finding("CH_PATTERN_STATUS_001", cls, "patterns", "medium", "C", {"pattern": _a(p["name"]), "when": ta.swing(start_of(p["t"]), tf)} | ({"after": CONFIRM_AFTER} if cls.endswith("UNCONFIRMED") else {}), {}, rows, about="candle"))
    if found["chart"]:
        reach = lambda p: max([p.get("status_at") or 0] + [q[0] for q in p["points"]] + [q[0] for ln in p["lines"] for q in ln])  # noqa: E731
        p = max(found["chart"], key=reach)
        cls = "CHART_" + (p["status"].upper() if p["status"] in ("forming", "confirmed", "failed") else "OTHER")
        rows = [Row("The pattern by itself", _POINTS.get(p["direction"], "points neither way")), Row("How clear it is, by the app", p["confidence"])] + [Row("Note", n) for n in p["notes"][:2]]
        out.append(Finding("CH_PATTERN_STATUS_001", cls, "patterns", "medium", "C", {"pattern": _a(p["name"])} | ({"status": p["status"]} if cls.endswith("OTHER") else {}), {}, rows, about="chart"))
    return out


def strategy(name: str, result: dict, closes: list[float], cfg: dict[str, float]) -> Finding | None:
    told = dict(result["summary"])
    trades = int(told["Closed trades"])
    if not closes or not closes[0] or not result["equity"]:
        return None
    made, held = result["equity"][-1]["v"] / closes[0], closes[-1] / closes[0] - 1
    rows = [Row(k, told[k]) for k in ("Profitable", "Profit factor", "Max drawdown (1 share)", "Average trade") if k in told]
    if trades < cfg["test_trades"]:
        return Finding("CH_STRATEGY_TEST_001", "TOO_FEW", "test", "medium", "C", {"strategy": name, "trades": str(trades)}, {}, rows)
    values = {"strategy": name, "trades": say.grouped(trades), "result": say.signed_pct(made), "hold": say.signed_pct(held)}
    return Finding("CH_STRATEGY_TEST_001", "AHEAD_OF_HOLDING" if made > held else "BEHIND_HOLDING", "test", "medium", "C", values, {}, rows)


def band(lean: float) -> str:
    """The page's word for a lean (band in frontend/src/pages/technical/chart/screens/derive.ts)."""
    return "strongly bullish" if lean > 0.5 else "leaning bullish" if lean > 0.1 else "neutral" if lean >= -0.1 else "leaning bearish" if lean >= -0.5 else "strongly bearish"


def dials(counts: dict, tf: str) -> list[Finding]:
    lean = lambda c: (c["bullish"] - c["bearish"]) / (sum(c.values()) or 1)  # noqa: E731
    every, ma, osc = counts["summary"], counts["ma"], counts["oscillators"]
    rows = [Row(name, f"{c['bullish']} up, {c['bearish']} down", f"{c['neutral']} neither") for name, c in (("Averages", ma), ("Oscillators", osc))]
    out = [Finding("CH_DIAL_001", "LEAN", "dials", "high", "C", {"timeframe": ta.named(tf), "up": str(every["bullish"]), "down": str(every["bearish"]), "flat": str(every["neutral"]), "total": str(sum(every.values())), "label": band(lean(every))}, {}, rows)]
    if min(abs(lean(ma)), abs(lean(osc))) > 0.1 and lean(ma) * lean(osc) < 0:
        out.append(Finding("CH_DIAL_001", "PARTS_DISAGREE", "conflicts", "medium", "C", {}, {"averages": "up" if lean(ma) > 0 else "down", "oscillators": "up" if lean(osc) > 0 else "down"}, rows))
    return out


def seasons(years: list[dict], year: int, month: int, cfg: dict[str, float]) -> list[Finding]:
    """`years` as the Seasonals screen has them. The month still running is left out."""
    past = [(y["year"], y["months"][month - 1]) for y in years if y["year"] != year and y["months"][month - 1] is not None]
    out = []
    if len(past) >= cfg["season_years"]:
        up, n = sum(v > 0 for _, v in past), len(past)
        share = up / n * 100
        cls = "MOSTLY_UP" if share >= cfg["season_mostly_pct"] else "MOSTLY_DOWN" if share <= 100 - cfg["season_mostly_pct"] else "MIXED"
        best, worst = max(past, key=lambda x: x[1]), min(past, key=lambda x: x[1])
        rows = [Row("Average", say.signed_pct(sum(v for _, v in past) / n / 100)), Row("Best", say.signed_pct(best[1] / 100), str(best[0])), Row("Worst", say.signed_pct(worst[1] / 100), str(worst[0]))]
        out.append(Finding("CH_SEASONAL_001", cls, "months", "high", "C", {"up": str(up), "years": str(n)}, {"month": month_name[month]}, rows))
    full = [y for y in years if not y["partial"]]
    if len(full) >= cfg["season_years"]:
        rows = [Row("Best", say.signed_pct(max(y["return"] for y in full) / 100)), Row("Worst", say.signed_pct(min(y["return"] for y in full) / 100))]
        out.append(Finding("CH_SEASONAL_001", "FULL_YEARS", "years", "medium", "C", {"up": str(sum(y["return"] > 0 for y in full)), "years": str(len(full))}, {}, rows))
    return out
