"""One stock's falling line, from the stored scan. `r` is the page's reading, `cfg` the scanner's settings for that timeframe."""
from __future__ import annotations

from datetime import date

from .. import render as say
from ..contract import Finding, Row

STATUS = {"PRE_BREAKOUT": "pre-breakout", "DEVELOPING": "developing", "EARLY": "early formation", "BREAKING_OUT": "breaking out", "CONFIRMED": "breakout confirmed", "FAILED": "a failed breakout",
          "EXTENDED": "extended", "INVALIDATED": "invalidated"}
PARTS = {"quality": "the line’s quality", "proximity": "closeness to the line", "dry_up": "volume drying up", "accumulation": "accumulation", "contraction": "tightening", "relative_strength": "relative strength"}
FRAMES = {"1W": "weekly", "1D": "daily"}
price = lambda v: say.grouped(v, 2)  # noqa: E731
part = lambda v: say.pct(v / 100, 1)  # noqa: E731


def candles(n: int) -> str:
    return "1 candle" if n == 1 else f"{say.grouped(n)} candles"


def checks(r: dict, cfg: dict) -> list[tuple[str, bool]]:
    """What the scanner asks for before it says pre-breakout (engine._status)."""
    return [("a close near enough to the line", 0 <= r["distance_pct"] <= cfg["near_pct"]), ("a large enough rise before the line began", r["prior_advance_pct"] is not None and r["prior_advance_pct"] >= cfg["min_advance_pct"]),
            ("volume drying up", r["dried_up"]), ("accumulation", r["accumulating"]), ("a tightening range", r["tightening"])]


def status(r: dict, focus: dict | None, since: int | None, cfg: dict) -> Finding:
    """`focus` is the line the status reads, `since` the candles from its break."""
    word, d, values = r["status"], r["distance_pct"], {}
    broke = r["detail"]["line"]["break"]
    day = {"day": say.day(broke)} if broke else {}
    tried = checks(r, cfg)
    if word == "EARLY":
        if d > cfg["developing_pct"]:
            cls, values = "EARLY_FAR", {"distance": part(d), "limit": f"{cfg['developing_pct']:g}%"}
        elif focus and focus["state"] == "CANDIDATE":
            cls = "EARLY_CANDIDATE"
        else:
            cls, values = "EARLY_WEAK", {"quality": f"{r['quality']:.1f}", "need": f"{cfg['min_quality']:g}"}
    elif word == "DEVELOPING":
        cls, values = "DEVELOPING", {"limit": f"{cfg['developing_pct']:g}%"}
    elif word == "PRE_BREAKOUT":
        cls, values = "PRE_BREAKOUT", {"limit": f"{cfg['near_pct']:g}%"}
    elif word == "BREAKING_OUT":
        cls, values = ("BREAKING_OUT", day) if broke else ("ABOVE_UNCONFIRMED", {})
    elif word == "EXTENDED":
        old = since is not None and since > cfg["fresh_break"]
        cls, values = ("EXTENDED_OLD", {**day, "ago": f"{candles(since)} ago"}) if old else ("EXTENDED_FAR", {"distance": part(d)})
    elif word == "INVALIDATED":
        cls = "INVALIDATED_ENDED" if focus and focus["state"] in ("RETIRED", "SUPERSEDED") else "INVALIDATED_BACK" if since is not None and since > 2 * cfg["failed_window"] and d >= 0 else "INVALIDATED_FLOOR"
        values = day if cls == "INVALIDATED_BACK" else {}
    else:
        cls, values = word, day
    words = {"status": STATUS[word]}
    if cls == "DEVELOPING":
        words["missing"] = say.listed([name for name, ok in tried if not ok])
    rows = [Row(name[0].upper() + name[1:], "yes" if ok else "no") for name, ok in tried]
    if r["stage"]:
        rows.append(Row("Stage", r["sub_stage"] or f"Stage {r['stage']}"))
    return Finding("TL_STATUS_001", cls, "state", "high", "B", values, words, rows)


def distance(r: dict, close: float, cfg: dict) -> Finding:
    d, values = r["distance_pct"], {"close": price(close), "line": price(r["resistance"])}
    rows = [Row("Close", price(close), say.day(r["as_of"])), Row("Line", price(r["resistance"]))]
    if d == 0:
        return Finding("TL_DISTANCE_001", "ON_LINE", "state", "medium", "A", {"close": values["close"]}, {}, rows)
    values["distance"] = part(d)
    cls = "ABOVE" if d < 0 else "VERY_CLOSE" if d <= cfg["very_close_pct"] else "NEAR" if d <= cfg["near_pct"] else "DEVELOPING" if d <= cfg["developing_pct"] else "FAR"
    if cls == "DEVELOPING":
        values["limit"] = f"{cfg['developing_pct']:g}%"
    return Finding("TL_DISTANCE_001", cls, "state", "medium", "A", values, {}, rows)


def touches(r: dict, focus: dict | None, cfg: dict) -> Finding:
    n, pokes, line = r["touches"], focus["pokes"] if focus else 0, r["detail"]["line"]
    values = {"price": price(line["start_price"]), "start": say.day(line["start"]), "touches": f"{n} highs", "quality": f"{r['quality']:.0f}", "need": f"{cfg['min_quality']:g}", "most": "100"}
    good = r["quality"] >= cfg["min_quality"]
    if not good:
        values["quality"] = f"{r['quality']:.1f}"
    if pokes:
        values["pokes"] = "1 high" if pokes == 1 else f"{pokes} highs"
    rows = [Row("Touch", price(t["price"]), say.day(t["date"])) for t in r["detail"]["touches"]]
    return Finding("TL_TOUCH_QUALITY_001", ("GOOD" if good else "LOW") + ("_POKED" if pokes else ""), "line", "medium", "A", values, {}, rows)


def slope(r: dict, close: float, tf: str) -> Finding | None:
    per_week = -r["detail"]["line"]["slope"] * (1 if tf == "1W" else 5) / close
    if per_week <= 0:
        return None
    rows = [Row("Start", price(r["detail"]["line"]["start_price"]), say.day(r["detail"]["line"]["start"])), Row("Now", price(r["resistance"]), say.day(r["as_of"]))]
    return Finding("TL_SLOPE_001", "VALUE", "line", "low", "A", {"slope": say.pct(per_week, 2)}, {}, rows)


def volume(r: dict) -> Finding | None:
    v, a = r["detail"]["volume"], r["detail"]["accumulation"]
    if v.get("recent_share") is None:
        return None
    rows = [Row("Last candle", f"{v['ratio']:.2f} times", "its 20-candle average"), Row("Falling candles quieter", "yes" if v["selling_fell"] else "no")]
    if a.get("score") is not None:
        rows.append(Row("Accumulation, by the app", f"{a['score']:.0f} of 100", "counts as positive" if a["positive"] else "not clear"))
    return Finding("TL_VOLUME_001", "DRIED_UP" if v["dried"] else "NOT_DRIED", "volume", "medium", "B", {"share": f"{v['recent_share']:.2f}", "count": "50"}, {}, rows)


def time_near(closes: list[tuple[str, float]], line: dict, cfg: dict) -> Finding | None:
    """`closes` are (day, close) of every candle; the line is counted from its start."""
    start = next((i for i, (d, _) in enumerate(closes) if d >= line["start"]), None)
    if start is None:
        return None
    run = 0
    for i in range(len(closes) - 1, start, -1):
        gap = (line["start_price"] + line["slope"] * (i - start)) / closes[i][1] - 1
        if not 0 <= gap * 100 <= cfg["near_pct"]:
            break
        run += 1
    return Finding("TL_TIME_NEAR_001", "STAYED", "state", "low", "A", {"near": f"{cfg['near_pct']:g}%", "run": candles(run)}, {}, [Row("First of them", say.day(closes[-run][0]))]) if run else None


def earlier(lines: list[dict], number: int) -> Finding | None:
    """What became of the line before this one."""
    before = [x for x in lines if x["lead"] and x["number"] < number and x["ended_on"]]
    if not before:
        return None
    x = before[-1]
    values = {"start": say.day(x["start_date"]), "end": say.day(x["ended_on"])}
    rows = [Row("Started at", price(x["start_price"]), values["start"]), Row("Touches", str(len(x["touches"])))]
    if x["state"] == "BROKEN":
        return Finding("TL_BREAK_001", x["kind"], "other", "low", "B", values, {}, rows)
    cls = "SUPERSEDED" if x["state"] == "SUPERSEDED" else "FAR" if "far" in (x["reason"] or "") else "STALE"
    return Finding("TL_INVALIDATED_001", cls, "other", "low", "A", values, {}, rows)


def next_line(lines: list[dict], number: int) -> Finding | None:
    above = [x for x in lines if x["state"] == "CANDIDATE" and x["number"] != number and (x["distance_pct"] or 0) > 0]
    if not above:
        return None
    x = min(above, key=lambda v: v["distance_pct"])
    rows = [Row("Started at", price(x["start_price"]), say.day(x["start_date"])), Row("Touches", str(len(x["touches"])))]
    return Finding("TL_NEXT_LINE_001", "CONFIRMED" if x["confirmed"] else "CANDIDATE", "other", "low", "B", {"line": price(x["resistance"]), "distance": part(x["distance_pct"])}, {}, rows)


def frames(tf: str, mine: str, other: tuple[str, float] | None) -> Finding:
    """`other` is the status and distance on the other timeframe."""
    apart = "1D" if tf == "1W" else "1W"
    if other is None:
        return Finding("TL_MTF_001", "ONE_ONLY", "frames", "low", "B", {}, {"other": FRAMES[apart]})
    read = {tf: STATUS[mine], apart: STATUS[other[0]]}
    rows = [Row(f"To the {FRAMES[apart]} line", say.signed_pct(other[1] / 100, 1))]
    if mine == other[0]:
        return Finding("TL_MTF_001", "SAME", "frames", "medium", "B", {}, {"weekly": read["1W"]}, rows)
    return Finding("TL_MTF_001", "DIFFERENT", "frames", "medium", "B", {}, {"weekly": read["1W"], "daily": read["1D"]}, rows)


def pressure(r: dict, weights: dict[str, float]) -> Finding | None:
    parts = {k: v for k, v in r["detail"]["pressure_parts"].items() if v is not None and weights.get(k)}
    if r["pressure"] is None or len(parts) < 2:
        return None
    adds = {k: round(v * weights[k], 1) for k, v in parts.items()}
    most, least = max(adds.values()), min(adds.values())
    if most == least:
        return None
    pick = lambda at: say.listed([PARTS[k] for k in PARTS if adds.get(k) == at])  # noqa: E731
    best = pick(most)
    rows = [Row(PARTS[k][0].upper() + PARTS[k][1:], f"{parts[k]:.0f} of 100", f"weight {weights[k]:g}") for k in sorted(adds, key=lambda x: -adds[x])]
    return Finding("TL_PRESSURE_PARTS_001", "PARTS", "score", "medium", "B", {"score": f"{r['pressure']:.0f}", "most": "100"}, {"best": best[0].upper() + best[1:], "weak": pick(least)}, rows)


def since_break(days: list[str], broke: str | None) -> int | None:
    """Finished candles after the one that broke the line."""
    if not broke:
        return None
    at = next((i for i, d in enumerate(days) if d >= broke[:10]), None)
    return None if at is None else len(days) - 1 - at


def is_open_week(day: str) -> bool:
    return date.fromisoformat(day).weekday() < 4
