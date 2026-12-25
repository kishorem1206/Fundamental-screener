"""The Setups page: one stock against a named setup, the list of them, and how past breakouts went. `r` is a reading of
technical/setups/qullamaggie.py or minervini.py (the one with `dips`), `s` the limits it was made with, `past` the tables of technical/setups/history.py.
The later methods bring their own words: `m` is the method's module (MISSING, TREND, LEVEL, STOP, lacking), and what only one of them has to say is in setups_own.py."""
from __future__ import annotations

from .. import render as say
from ..contract import Finding, Row

STATUS = {"READY": "ready", "BREAKOUT": "breaking out", "BUILDING": "building", "RISING": "rising", "EXTENDED": "well past the level", "FAILED": "failed breakouts", "NONE": "without a setup"}
SIGNS = {"higher_lows": "higher lows", "tighter": "smaller daily ranges", "quieter": "quieter volume"}
CHECKS = {"prior_move": "a strong enough rise", "short_averages": "a close above the 10- and 20-day averages", "above_50": "a close above the 50-day average", "rising_200": "a close above a rising 200-day average",
          "base_length": "a long enough rest", "held_gain": "enough of the rise kept", **SIGNS, "near_level": "a close near the level", "stop_distance": "a reference stop close enough", "breakout_volume": "enough volume on the breakout day", "holds_level": "a close still above the level"}
# Minervini's checks, in the order the page shows them
VCP_CHECKS = {"averages_in_order": "a price above the 50-day average, that one above the 150-day and that one above the 200-day", "averages_rising": "all three averages rising", "near_year_high": "a close near enough to the year’s high",
              "above_year_low": "a close far enough above the year’s low", "leader": "a high enough RS Rating", "prior_move": "a strong enough rise", "base_length": "a long enough rest", "pullbacks": "enough pullbacks",
              "smaller_each_time": "each pullback smaller than the one before", "higher_lows": "each low higher than the one before", "first_pullback": "a first pullback that is not too deep", "last_pullback": "a last pullback that is small enough",
              "level_unbroken": "a level that has not been closed above yet", "quieter": "quieter volume", "near_level": "a close near the level", "stop_distance": "a last low close enough", "breakout_volume": "enough volume on the breakout day", "holds_level": "a close still above the level"}
VCP_TREND, VCP_SHAPE = tuple(VCP_CHECKS)[:5], tuple(VCP_CHECKS)[6:13]
MOST_NAMED = 4  # checks named in one sentence; the rest are in the evidence
AVERAGES = ("short_averages", "above_50", "rising_200")


def is_vcp(r: dict) -> bool:
    """A reading of the Minervini method."""
    return "dips" in r


def _of(v: float, d: int = 1) -> str:
    """A figure already in %."""
    return say.pct(v / 100, d)


def _sessions(b: dict) -> str:
    return f"{b['sessions']} session{'' if b['sessions'] == 1 else 's'}" + (" or more" if b["full"] else "")


def status(r: dict, s: dict, m=None) -> Finding:
    cls, b, below = r["status"], r["base"], r["to_level_pct"]
    values = {"level": say.grouped(r["level"], 2)}
    rows = [Row("Close", say.grouped(r["close"], 2)), Row("Level", values["level"], m.LEVEL if m else "the high the last pullback began from" if is_vcp(r) and r["dips"] else "the highest high of the rest"), Row("Close from the level", say.signed_pct(-below / 100))]
    words = {}
    if r["breakout"]:
        values |= {"day": say.day(r["breakout"]["date"])} | ({} if cls == "FAILED" else {"distance": _of(below)}) | ({"limit": _of(s["extended_pct"], 0)} if cls == "EXTENDED" else {})
        if hasattr(m, "HOLD") and (cls == "FAILED" or below > 0):          # it holds until a close under one candle's low
            cls, values = {"FAILED": "FAILED_LOW", "BREAKOUT": "BREAKOUT_UNDER"}[cls], values | {"low": say.grouped(r["breakout"]["floor"], 2)}
        if r["breakout"]["volume_ratio"] is not None:
            rows.append(Row("Volume that day", f"{r['breakout']['volume_ratio']:.1f} times", "its 50-day average"))
    elif cls == "READY":
        values |= {"close": say.grouped(r["close"], 2)} | ({"distance": _of(below)} if below else {})
        cls = ("READY" if below else "READY_AT") + ("_RULES" if m else "")
    elif m:
        lacks = [m.MISSING[k] for k in m.lacking(r["checks"])] if cls == "BUILDING" else [m.MISSING[k] for k in m.TREND if r["checks"][k] is False]
        words = {"missing": say.listed(lacks[:MOST_NAMED])} if lacks and cls != "RISING" else {}
        rows += [Row("Also not met", x) for x in lacks[MOST_NAMED:]]
        cls, values = ("RISING_PAST", values) if cls == "RISING" and below < 0 and not hasattr(m, "OWN_REST") else ("RISING_PULL" if cls == "RISING" and hasattr(m, "OWN_REST") else f"{cls}_RULES", {})
    elif cls == "BUILDING":
        lacks = [VCP_CHECKS[k] for k in (*VCP_SHAPE, "near_level") if not r["checks"][k]] if is_vcp(r) else [name for name, ok in (("a long enough rest", r["checks"]["base_length"]), ("enough signs that it is getting tighter", r["signs"] >= s["min_signs"]), ("a close near enough to the level", below <= s["near_pct"])) if not ok]
        values, words = {}, {"missing": say.listed(lacks[:MOST_NAMED])}
        rows += [Row("Also not met", x) for x in lacks[MOST_NAMED:]]
    elif cls == "RISING":
        cls, values = ("RISING_PAST", values) if is_vcp(r) and r["dips"] else ("RISING", {})
    elif not r["checks"]["prior_move"]:
        cls, values = "NO_RISE", {"move": _of(b["move_pct"], 0), "limit": _of(s["min_move_pct"], 0)}
    elif lost := [VCP_CHECKS[k] for k in VCP_TREND if r["checks"][k] is False] if is_vcp(r) else [CHECKS[k] for k in AVERAGES if r["checks"][k] is False]:
        cls, values = "NO_TREND", {"missing": say.listed(lost)}
    else:
        cls, values = "GAVE_BACK", {"held": say.pct(max(b["held"], 0), 0), "limit": say.pct(s["min_held"], 0)}
    return Finding("SU_STATUS_001", cls, "state", "high", "B", values, words, rows)


def failure(r: dict, s: dict, around: dict | None) -> list[Finding]:
    """What the prices show of a breakout that fell back under its level. Who sold, and why, they do not show."""
    b = r["breakout"]
    if r["status"] != "FAILED" or not b or not b["fell_back"]:
        return []
    back, n, floor = b["fell_back"], b["fell_back"]["sessions"], b.get("floor")
    rows = [Row("Breakout close", say.grouped(b["close"], 2), f"{_of(b['above_pct'])} above the level; an average day moves {_of(r['adr_pct'])}"), Row("Close when it fell back", say.grouped(back["close"], 2), f"{_of((1 - back['close'] / (floor or r['level'])) * 100)} below {'the low of the candle' if floor else 'the level'}")]
    if back["volume_ratio"] is not None:
        rows.append(Row("Volume when it fell back", f"{back['volume_ratio']:.1f} times", "its 50-day average"))
    if around and around["nifty_pct"] is not None:
        rows.append(Row("Nifty 50 that day", say.signed_pct(around["nifty_pct"] / 100)))
    rows.append(Row("Reference stop", "reached" if back["lowest"] <= r["stop"] else "not reached", f"lowest since {say.grouped(back['lowest'], 2)}, stop {say.grouped(r['stop'], 2)}"))
    out = [Finding("SU_FAIL_001", "LOW" if floor else "BACK", "failure", "high", "A", {"day": say.day(back["date"]), "sessions": f"{n} session{'' if n == 1 else 's'}", "level": say.grouped(floor or r["level"], 2)}, {}, rows)]
    weak, small = b["volume_ratio"] is not None and not b["strong_volume"], b["above_pct"] < r["adr_pct"] / 2
    values = ({"volume": f"{b['volume_ratio']:.1f}", "wanted": f"{s['volume_ratio']:g}", "average": "50-day"} if weak else {}) | ({"above": _of(b["above_pct"]), "range": _of(r["adr_pct"])} if small else {})
    out.append(Finding("SU_FAIL_002", "BOTH" if weak and small else "VOLUME" if weak else "MARGIN" if small else "SOUND", "failure", "high", "B", values))
    if around and around["past_fell_back_pct"] is not None:
        out.append(Finding("SU_FAIL_003", "COMMON_LOW" if floor else "COMMON", "failure", "medium", "C", {"share": _of(around["past_fell_back_pct"], 0), "days": f"{s['breakout_days']:g}"}))
    return out


def rest(r: dict, s: dict, m=None) -> Finding | None:
    b = r["base"]
    if b["sessions"] < 3 if m else not r["dips"] if is_vcp(r) else b["sessions"] < min(s["short_base"], s["min_base"]):
        return None
    rows = [Row("Low before the rise", say.day(b["move_from"])), Row("The rest began", say.day(b["start"])), Row("How deep it went", _of(b["depth_pct"]), "from its high to its low")]
    return Finding("SU_REST_001", "BEFORE" if r["breakout"] else "NOW", "rest", "medium", "A", {"move": _of(b["move_pct"], 0), "sessions": _sessions(b), "held": say.pct(max(b["held"], 0), 0)}, {}, rows)


def tightness(r: dict, s: dict) -> Finding | None:
    b = r["base"]
    if b["sessions"] < min(s["short_base"], s["min_base"]):
        return None
    met = [v for k, v in SIGNS.items() if r["checks"][k]]
    rows = [Row("Higher lows", "yes" if r["checks"]["higher_lows"] else "no", "the later half of the rest against the earlier half"), Row("Later daily ranges", say.pct(b["range_ratio"], 0), f"of the earlier ones; {say.pct(s['tight_ratio'], 0)} or less counts"),
            Row("Later volume", say.pct(b["volume_ratio"], 0), f"of the 50-day average at the start; {say.pct(s['dry_ratio'], 0)} or less counts")]
    values = {"all": str(len(SIGNS))} | ({"met": str(len(met))} if 0 < len(met) < len(SIGNS) else {})
    return Finding("SU_TIGHT_001", "ALL" if len(met) == len(SIGNS) else "SOME" if met else "NONE", "rest", "medium", "B", values, {"names": say.listed(met)} if met else {}, rows)


def pullbacks(r: dict, s: dict) -> Finding | None:
    """Minervini: the pullbacks of the rest, largest first when the pattern holds."""
    dips = r["dips"]
    if not dips:
        return None
    rows = [Row(f"{say.day(d['high_day'])} to {say.day(d['low_day'])}", f"{_of(d['depth_pct'])} down", f"from {say.grouped(d['high'], 2)} to {say.grouped(d['low'], 2)}") for d in dips]
    rows.append(Row("Volume since the last one began", say.pct(r["base"]["volume_ratio"], 0), f"of the 50-day average when the rest began; {say.pct(s['dry_ratio'], 0)} or less counts as quiet"))
    if len(dips) == 1:
        return Finding("SU_VCP_001", "ONE", "rest", "high", "A", {"depth": _of(dips[0]["depth_pct"])}, {}, rows)
    values = {"count": str(len(dips)), "depths": say.listed([_of(d["depth_pct"]) for d in dips])}
    return Finding("SU_VCP_001", "SMALLER" if r["checks"]["smaller_each_time"] else "UNEVEN", "rest", "high", "A", values, {}, rows)


def leader(r: dict, s: dict) -> Finding | None:
    """Minervini: the RS Rating against the one asked for."""
    if r["rs"] is None:
        return None
    rows = [Row("Close from the year’s high", say.signed_pct(r["from_year_high_pct"] / 100)), Row("Close from the year’s low", say.signed_pct(r["from_year_low_pct"] / 100))]
    rows += [Row(f"{n}-day average", say.grouped(r["averages"][f"sma{n}"], 2)) for n in (50, 150, 200) if r["averages"][f"sma{n}"] is not None]
    return Finding("SU_LEAD_001", "LEADER" if r["checks"]["leader"] else "BEHIND", "state", "medium", "A", {"rs": str(r["rs"]), "limit": f"{s['min_rs']:g}"}, {}, rows)


def checks(r: dict, m=None) -> Finding:
    known = m.MISSING if m else VCP_CHECKS if is_vcp(r) else CHECKS
    lacks = [v for k, v in known.items() if r["checks"].get(k) is False]
    rows = [Row(v[0].upper() + v[1:], "not counted" if r["checks"].get(k) is None else "yes" if r["checks"][k] else "no") for k, v in known.items()]
    many = len(lacks) > MOST_NAMED
    values = {"of": str(r["of"])} | ({"passed": str(r["passed"])} if lacks else {}) | ({"names": say.listed(lacks)} if lacks and not many else {})
    return Finding("SU_CHECKS_001", "MANY" if many else "SOME" if lacks else "ALL", "checks", "medium", "A", values, {}, rows)


def score(r: dict, points: tuple[float, float]) -> Finding:
    """`points`: the most that the checks and the length of the rest can give."""
    p, whole = r["points"], sum(points)
    values = {"score": f"{r['score']:.0f}", "most": f"{whole:.0f}", "checks": f"{p['checks']:.0f}", "length": f"{p['length']:.0f}"}
    return Finding("SU_SCORE_001", "PARTS", "checks", "low", "B", values, {}, [Row("Checks", f"{p['checks']:.1f} of {points[0]:.0f}"), Row("Length of the rest", f"{p['length']:.1f} of {points[1]:.0f}")])


def stop(r: dict, s: dict, m=None) -> Finding | None:
    if m:
        if r["status"] in ("NONE", "RISING", "FAILED"):
            return None
        held = r["low"] >= r["stop"] - 0.01
        values = {"stop": say.grouped(r["stop"], 2), "risk": _of(r["risk_pct"])} | ({} if held else {"low": say.grouped(r["low"], 2)})
        return Finding("SU_STOP_001", "AT_LOW" if held else "HELD", "stop", "medium", "B", values, {"where": m.STOP}, [Row("Average daily range", _of(r["adr_pct"]), "over 20 sessions")])
    if is_vcp(r):
        if r["status"] in ("NONE", "RISING", "FAILED"):
            return None
        values, held = {"stop": say.grouped(r["stop"], 2), "risk": _of(r["risk_pct"])}, r["checks"]["stop_distance"]
        return Finding("SU_STOP_001", "LAST_LOW" if held else "CAPPED", "stop", "medium", "B", values | ({} if held else {"low": say.grouped(r["last_low"], 2)}), {}, [Row("Average daily range", _of(r["adr_pct"]), "over 20 sessions")])
    if r["risk_adr"] is None or r["status"] in ("NONE", "RISING", "FAILED"):
        return None
    wide = r["checks"]["stop_distance"] is False
    values = {"stop": say.grouped(r["stop"], 2), "risk": _of(r["risk_pct"]), "times": f"{r['risk_adr']:.1f}"} | ({"limit": f"{s['max_risk_adr']:g}"} if wide else {})
    rows = [Row("Average daily range", _of(r["adr_pct"]), "over 20 sessions"), Row("Where it is", "the low of the breakout day" if r["breakout"] else "the low of the last three sessions")]
    return Finding("SU_STOP_001", "WIDE" if wide else "WITHIN", "stop", "medium", "B", values, {}, rows)


def _groups(past: dict | None) -> dict:
    return (past or {}).get("groups") or {}


def whole(past: dict | None) -> dict | None:
    """The line for every breakout of the method."""
    got = next(iter((_groups(past).get("all") or {}).values()), None)
    return got if got and got.get("n") else None


def _line(name: str, g: dict) -> Row:
    return Row(name, f"{say.grouped(g['n'])} breakouts", f"{_of(g['won_pct'], 0)} made money, average {say.signed_pct(g['average'] / 100)}")


def history(past: dict | None, r: dict | None = None, m=None) -> Finding | None:
    """With `r`, the evidence also holds the past breakouts most like this stock: as long a rest, and as high a score."""
    g = whole(past)
    if g is None:
        return None
    rows = [Row("Average win", say.signed_pct(g["average_win"] / 100)), Row("Average loss", say.signed_pct(g["average_loss"] / 100))] if g.get("average_win") is not None and g.get("average_loss") is not None else []
    if g.get("without_best_5pct") is not None:
        rows.append(Row("Average without the best 5%", say.signed_pct(g["without_best_5pct"] / 100)))
    if r:
        n, points, tables = r["base"]["sessions"], r["score"], _groups(past)
        if m or is_vcp(r):
            alike = [("Rests about this long", "length of the rest", "10 to 19 sessions" if n < 20 else "20 to 30" if n <= 30 else "31 to 45" if n <= 45 else "over 45"), ("Scores about this high", "score the evening before", "80 or more" if points >= 80 else "70 to 80" if points >= 70 else "under 70")]
        else:
            alike = [("Rests about this long", "length of the rest", "5 to 9 sessions, very tight" if n < 10 else "10 to 20" if n <= 20 else "over 20"), ("Scores about this high", "score the evening before", "80 or more" if points >= 80 else "70 to 80" if points >= 70 else "under 70")]
        rows += [_line(name, x) for name, table, line in alike if (x := (tables.get(table) or {}).get(line)) and x.get("n")]
    values = {"since": say.month(past["from"]), "count": say.grouped(g["n"]), "won": _of(g["won_pct"], 0), "average": say.signed_pct(g["average"] / 100), "middle": say.signed_pct(g["middle"] / 100)}
    return Finding("SU_PAST_001", "RESULT", "past", "medium", "C", values, {}, rows)


def in_view(statuses: list[str]) -> Finding | None:
    """How many of the shown stocks are at their level."""
    if not statuses:
        return None
    count = {k: sum(x == k for x in statuses) for k in STATUS}
    rows = [Row(v[0].upper() + v[1:], say.grouped(count[k])) for k, v in STATUS.items() if count[k]]
    ready, broke = count["READY"], count["BREAKOUT"]
    if not ready and not broke:
        return Finding("SU_LIST_001", "NONE", "list", "high", "A", {}, {}, rows)
    told = [f"{say.grouped(n)} {'is' if n == 1 else 'are'} {STATUS[k]}" for k, n in (("READY", ready), ("BREAKOUT", broke)) if n]
    return Finding("SU_LIST_001", "SOME", "list", "high", "A", {"told": say.listed(told)}, {}, rows)


def market(above: float | None, past: dict | None) -> Finding | None:
    """The share of all stocks above their 200-day average, beside past breakouts in a market like it."""
    if above is None:
        return None
    name, average = "60% or more" if above >= 60 else "40 to 60%" if above >= 40 else "under 40%", "200-day"
    tables, g = _groups(past).get("stocks above their 200-day average") or {}, whole(past)
    like = tables.get(name)
    values = {"share": _of(above + 1e-9, 0), "average": average}          # 32.5 reads 33, as on the page
    if not g or not like or not like.get("n"):
        return Finding("SU_MARKET_001", "SHARE", "market", "medium", "A", values)
    return Finding("SU_MARKET_001", "WITH_PAST", "market", "medium", "C", values | {"group": name, "like": say.signed_pct(like["average"] / 100), "all": say.signed_pct(g["average"] / 100)}, {}, [_line(k[0].upper() + k[1:], v) for k, v in tables.items() if v.get("n")])


def index(m: dict | None) -> Finding | None:
    """The Nifty 500 against the average the method wants the market to be above."""
    if not m:
        return None
    cls = "RISING" if m["above"] and m["rising"] else "ABOVE" if m["above"] else "BELOW"
    return Finding("SU_INDEX_001", cls, "market", "medium", "A", {"index": m["index"], "average": m["name"]}, {}, [Row(m["index"], say.grouped(m["close"], 2), say.day(m["as_of"])), Row("Its average", say.grouped(m["average"], 2), "higher than 20 sessions ago" if m["rising"] else "not higher than 20 sessions ago")])
