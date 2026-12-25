"""What only one of the later setups has to say about a stock (see setups.py for what all of them share). `r` is a reading of
technical/setups, `s` the limits it was made with. One function a method, named in OWN."""
from __future__ import annotations

from .. import render as say
from ..contract import Finding, Row
from app.technical.setups.kell import PHASES

from .setups import _of


def _sessions(n: int) -> str:
    return f"{n} session{'' if n == 1 else 's'}"


def livermore(r: dict, s: dict) -> list[Finding | None]:
    a, b, ag, w = r["area"], r["base"], r["against"], r["warning"]
    out = []
    if ag["market_3m"] is not None and ag["own_3m"] is not None:
        ahead = [t for t, k in (("the last three months", "3m"), ("the last month", "1m")) if ag[f"own_{k}"] is not None and ag[f"own_{k}"] > ag[f"market_{k}"]]
        rows = [Row(f"Over {t}", say.signed_pct(ag[f"own_{k}"] / 100), f"the Nifty 500 {say.signed_pct(ag[f'market_{k}'] / 100)}") for t, k in (("3 months", "3m"), ("1 month", "1m")) if ag[f"own_{k}"] is not None]
        if r["group_pct"] is not None:
            rows.append(Row("Its industry", f"{r['group_pct']:.0f}%", "of its stocks are above their 50-day average"))
        out.append(Finding("SU_AHEAD_001", ("BOTH" if len(ahead) == 2 else "ONE") if ahead else "BEHIND", "state", "medium", "A", {"index": "Nifty 500"}, {"when": ahead[0]} if len(ahead) == 1 else {}, rows))
    if a:
        inside = a["top"] < b["level"] * 0.995
        out.append(Finding("SU_AREA_001", "INSIDE" if inside else "TOP", "rest", "high", "A", {"top": say.grouped(a["top"], 2), "sessions": _sessions(a["sessions"]), "width": _of(a["width_pct"])}, {},
                           [Row("Narrow area", f"{say.grouped(a['low'], 2)} to {say.grouped(a['top'], 2)}", f"{say.day(a['start'])} to {say.day(a['end'])}"), Row("The whole rest", f"{say.grouped(b['low'], 2)} to {say.grouped(b['level'], 2)}")]))
    elif b["sessions"] >= s["min_base"]:
        out.append(Finding("SU_AREA_001", "NONE", "rest", "medium", "A", {"times": f"{s['tight_ranges']:g}"}))
    if w:
        out.append(Finding("SU_WARN_001", {"reversal": "REVERSAL", "drop": "DROP", "gap": "GAP"}[w["kind"]], "rest", "high", "B", {"day": say.day(w["date"])}))
    return out


def zanger(r: dict, s: dict) -> list[Finding | None]:
    q, h = r["growth"], r["handle"]
    wanted = f"{s['min_growth_pct']:g}%"
    if q is None:
        grew = Finding("SU_GROWTH_001", "UNKNOWN", "state", "high", "A")
    else:
        rows = [Row("Profit per share", "a profit after a loss" if q["turned"] else say.signed_pct(q["profit_growth"] / 100) if q["profit_growth"] is not None else "not known", "against the same quarter a year before"),
                Row("Sales", say.signed_pct(q["sales_growth"] / 100) if q["sales_growth"] is not None else "not known", "against the same quarter a year before")]
        values = {"quarter": say.month(q["quarter"]), "wanted": wanted}
        cls = ("TURNED" if q["turned"] else "FAST") if r["checks"]["growth"] else "LOSS" if not q["profit"] else "SLOWER"
        grew = Finding("SU_GROWTH_001", cls, "state", "high", "A", values, {}, rows)
    rated = None if r["rs"] is None else Finding("SU_LEAD_001", "LEADER" if r["checks"]["leader"] else "BEHIND", "state", "medium", "A", {"rs": str(r["rs"]), "limit": f"{s['min_rs']:g}"}, {},
                                               [Row(f"{n}-day average", say.grouped(r["averages"][f"sma{n}"], 2)) for n in (50, 150, 200) if r["averages"][f"sma{n}"] is not None])
    handle = h and Finding("SU_HANDLE_001", "TIGHT" if h["depth_pct"] <= s["max_tight_pct"] else "WIDE", "rest", "medium", "A", {"high": say.grouped(h["high"], 2), "depth": _of(h["depth_pct"])} | ({} if h["depth_pct"] <= s["max_tight_pct"] else {"limit": _of(s["max_tight_pct"], 0)}), {},
                           [Row("It began", say.day(h["start"]), f"at {say.grouped(h['high'], 2)}"), Row("Its low", say.grouped(h["low"], 2)), Row("The whole rest", _of(r["base"]["depth_pct"]), "from its high to its low")])
    return [grew, rated, handle]


def kell(r: dict, s: dict) -> list[Finding | None]:
    a, far = r["averages"], r["from_average_pct"]
    names = {"reversal": "REVERSAL", "pop": "POP", "crossback": "CROSSBACK", "base": "BASE", "up": "UP", "exhaustion": "EXHAUSTION", "drop": "DROP", "crossback_down": "CROSSBACK_DOWN", "base_down": "BASE_DOWN", "down": "DOWN"}
    rows = [Row("In this phase since", say.day(r["phase_since"]), _sessions(r["phase_sessions"])), Row("10-day average", say.grouped(a["ema10"], 2), f"the close is {_of(abs(far))} {'above' if far >= 0 else 'below'} it"), Row("20-day average", say.grouped(a["ema20"], 2)),
            *(Row(PHASES[e["phase"]], say.day(e["date"])) for e in r["events"][-4:])]
    phase = Finding("SU_PHASE_001", names[r["phase"]], "state", "high", "B", {} if r["phase"] in ("up", "down") else {"day": say.day(r["phase_since"])}, {}, rows)
    rated = None if r["rs"] is None else Finding("SU_LEAD_001", "LEADER" if r["checks"]["leader"] else "BEHIND", "state", "medium", "A", {"rs": str(r["rs"]), "limit": f"{s['min_rs']:g}"}, {},
                                               [Row(f"{n}-day average", say.grouped(a[f"sma{n}"], 2)) for n in (50, 200) if a[f"sma{n}"] is not None])
    b = r["base"]
    turn = Finding("SU_TURN_001", "BROKE" if r["breakout"] else "NEXT", "rest", "medium", "A", {"low": say.grouped(b["low"], 2), "day": say.day(b["start"]), "level": say.grouped(r["level"], 2)}) if r["kind"] == "pop" else None
    return [phase, turn, rated]



def harris(r: dict, s: dict) -> list[Finding | None]:
    b, c, h, a = r["base"], r["candle"], r["held"], r["averages"]
    depth, limits = b["depth_pct"], {"from": f"{s['deep_from']:g}%", "to": f"{s['deep_to']:g}%"}
    cls = "NONE" if depth < s["min_pullback_pct"] else "SHALLOW" if depth < s["deep_from"] else "DEEP" if depth > s["deep_to"] else "LIKED"
    values = {"high": say.grouped(b["level"], 2)} | ({} if cls == "NONE" else {"depth": _of(depth), "day": say.day(b["start"])}) | {"LIKED": limits, "SHALLOW": {"from": limits["from"]}, "DEEP": {"to": limits["to"]}}.get(cls, {})
    rows = [Row("Lowest since", say.grouped(b["low"], 2)), Row("Sessions since the high", str(b["sessions"])), Row("Rise before it", _of(b["move_pct"], 0), f"from the low of {say.day(b['move_from'])}"), Row("Volume of the falling days", say.pct(b["volume_ratio"], 0), "of the 50-day average at the high")]
    pull = Finding("SU_PULL_001", cls, "rest", "high", "A", values, {}, rows)
    where = h and f"{'an' if h['name'] == 'earlier high' else 'its'} {h['name']}"
    if h is None:
        candle = Finding("SU_CANDLE_001", "AWAY", "rest", "medium", "B")
    else:
        rows = [Row(h["name"][0].upper() + h["name"][1:], say.grouped(h["price"], 2), f"the low was {_of(abs(h['gap_pct']))} {'under' if h['gap_pct'] < 0 else 'above'} it")]
        rows += [Row("High and low of the candle", f"{say.grouped(c['high'], 2)} and {say.grouped(c['low'], 2)}", f"{_of(c['width_pct'])} apart; an average day moves {_of(r['adr_pct'])}")] if c else []
        rows += [Row("Volume that day", f"{c['volume_ratio']:.1f} times", "its 50-day average")] if c and c["volume_ratio"] is not None else []
        candle = Finding("SU_CANDLE_001", r["kind"].upper() if c else "NONE", "rest", "high", "B", {"day": say.day(c["date"])} if c else {}, {"where": where}, rows)
    room = None if r["reward"] is None or r["status"] in ("NONE", "RISING", "FAILED") else Finding("SU_ROOM_001", "ENOUGH" if r["checks"]["reward"] else "LITTLE", "stop", "medium", "A", {"times": f"{r['reward']:.1f}", "wanted": f"{s['min_reward']:g}"}, {},
                                                                                              [Row("Old high", say.grouped(r["old_high"], 2), f"the highest of {s['max_base']} sessions"), Row("Level", say.grouped(r["level"], 2)), Row("Reference stop", say.grouped(r["stop"], 2))])
    rated = None if r["rs"] is None else Finding("SU_LEAD_001", "LEADER" if r["checks"]["leader"] else "BEHIND", "state", "medium", "A", {"rs": str(r["rs"]), "limit": f"{s['min_rs']:g}"}, {}, [Row("50-day average", say.grouped(a["sma50"], 2))])
    return [pull, candle, room, rated]


def blueprint(r: dict, s: dict) -> list[Finding | None]:
    b, c, h, a, k = r["base"], r["candle"], r["held"], r["averages"], r["checks"]
    phase = Finding("SU_CYCLE_001", "NEW" if r["cycle"] is None else f"P{r['cycle']}", "state", "high", "B", {}, {}, [Row(f"{n}-day average", say.grouped(a[f"sma{n}"], 2), f"the close is {_of(abs(r['close'] / a[f'sma{n}'] - 1) * 100)} {'above' if r['close'] >= a[f'sma{n}'] else 'below'} it") for n in (50, 200) if a[f"sma{n}"] is not None])
    cls = "SHORT" if not k["base_length"] else "DEEP" if not k["base_depth"] else "FITS"
    values = {"high": say.grouped(b["level"], 2), "day": say.day(b["start"]), "sessions": _sessions(b["sessions"])} | ({} if cls == "SHORT" else {"depth": _of(b["depth_pct"])}) | {"SHORT": {"wanted": _sessions(int(s["min_base"]))}, "DEEP": {"limit": f"{s['max_depth_pct']:g}%"}}.get(cls, {})
    rested = Finding("SU_BASE_001", cls, "rest", "high", "A", values, {}, [Row("Lowest since", say.grouped(b["low"], 2)), Row("Rise before it", _of(b["move_pct"], 0), f"from the low of {say.day(b['move_from'])}")])
    if h is None:
        entry = Finding("SU_ENTRY_001", "AWAY", "rest", "medium", "B")
    else:
        rows = [Row(h["name"][0].upper() + h["name"][1:], say.grouped(h["price"], 2), f"the low was {_of(abs(h['gap_pct']))} {'under' if h['gap_pct'] < 0 else 'above'} it")]
        rows += [Row("High and low of the candle", f"{say.grouped(c['high'], 2)} and {say.grouped(c['low'], 2)}", f"{_of(c['width_pct'])} apart; the method takes {_of(r['widest_pct'])} at most here")] if c else []
        rows += [Row("Volume that day", f"{c['volume_ratio']:.1f} times", "its 30-day average")] if c and c["volume_ratio"] is not None else []
        rows += [Row("Close near the high of the day", "yes" if k["strong_close"] else "no")] if c else []
        entry = Finding("SU_ENTRY_001", r["kind"].upper() if c else "NONE", "rest", "high", "B", {"day": say.day(c["date"])} if c else {}, {"where": f"its {h['name']}"}, rows)
    g = r["gap_day"]
    line = None if k["rs_line"] is None else Finding("SU_LINE_001", "HIGH" if k["rs_line"] else "NOT", "state", "medium", "A", {"index": "Nifty 500"}, {}, [Row("Last big gap up that held", say.day(g["date"]), f"opened {_of(g['open_pct'])} higher on {g['volume_ratio']:.1f} times its usual volume")] if g else [])
    rated = None if r["rs"] is None else Finding("SU_LEAD_001", "LEADER" if k["leader"] else "BEHIND", "state", "medium", "A", {"rs": str(r["rs"]), "limit": f"{s['min_rs']:g}"}, {}, [Row("50-day average", say.grouped(a["sma50"], 2))])
    return [phase, rested, entry, rated, line]


OWN = {"livermore": livermore, "zanger": zanger, "kell": kell, "harris": harris, "blueprint": blueprint}
