"""The stored Elliott count of one stock on one timeframe: what it reads, the count next to it, and how such readings went before."""
from __future__ import annotations

from math import sqrt

from .. import render as say
from ..contract import Finding, Row

SETUPS = {"W2": "wave two forming", "W3": "wave three under way", "W4": "wave four forming", "W5": "wave five under way", "W5_DONE": "five waves complete", "B": "wave B forming", "C": "wave C under way",
          "ABC_DONE": "a three-wave correction complete", "X": "wave X forming", "Y": "wave Y under way", "WXY_DONE": "a double correction complete", "TRI_D": "wave D of a triangle forming",
          "TRI_E": "wave E of a triangle forming", "TRI_DONE": "a triangle complete"}
WAY = {"up": "in an upward count", "down": "in a downward count"}


def _count(setup: str, way: str) -> dict[str, str]:
    return {"setup": SETUPS.get(setup, setup.lower()), "way": WAY.get(way, way)}


def count(row: dict) -> Finding:
    """`row` is one stored line of the scan with status OK."""
    p, zone, broken = row["reading"]["primary"], row["reading"]["primary"].get("zone") or {}, row.get("invalidated")
    has = zone.get("low") is not None
    state = "INVALIDATED" if row["state"] == "INVALIDATED" and broken else (p.get("state") or row["state"]) if has else "NO_ZONE"
    fails = p["invalidation"]
    price = lambda v: say.grouped(v, 2)  # noqa: E731
    rows = [Row("Pattern", p.get("pattern_name") or row["pattern"]), Row("Fails", f"{fails['side']} {price(fails['price'])}", say.pct((row["inval_pct"] or 0) / 100, 1) + " away" if row.get("inval_pct") is not None else ""),
            Row("How well it fits, by the app", f"{p['validity']:.0f} of 100")]
    if has:
        rows.insert(1, Row("Zone", f"{price(zone['low'])} to {price(zone['high'])}", f"{zone.get('n', 0)} independent relations"))
    if state == "INVALIDATED":
        at = broken.get("price") or broken.get("invalidation") or fails["price"]
        return Finding("EW_COUNT_001", state, "count", "high", "C", {"fails": price(at)}, _count(p["setup"], p["direction"]), rows)
    values = {"fails": price(fails["price"])} | ({"low": price(zone["low"]), "high": price(zone["high"])} if has else {})
    return Finding("EW_COUNT_001", state, "count", "high", "C", values, {**_count(p["setup"], p["direction"]), "side": fails["side"]}, rows)


def second(row: dict, close: float) -> Finding:
    """`close` is the app's own limit for a close call, in points of fit."""
    first, others = row["reading"]["primary"], row["reading"].get("alternates") or []
    if not others:
        return Finding("EW_ALTERNATE_001", "ALONE", "second", "medium", "C", {}, {}, [Row("How well the first fits", f"{first['validity']:.0f} of 100")])
    other = max(others, key=lambda a: a["validity"])
    near, same = first["validity"] - other["validity"] <= close, other["direction"] == first["direction"]
    cls = "CLEAR" if not near else "CLOSE_SAME_WAY" if same else "CLOSE_AND_OPPOSITE"
    rows = [Row("First count", f"{first['validity']:.0f} of 100", SETUPS.get(first["setup"], first["setup"])), Row("Second count", f"{other['validity']:.0f} of 100", SETUPS.get(other["setup"], other["setup"]))]
    return Finding("EW_ALTERNATE_001", cls, "conflicts" if cls == "CLOSE_AND_OPPOSITE" else "second", "high" if near else "medium", "C", {}, _count(other["setup"], other["direction"]), rows)


def tested(setup: str, state: str) -> str | None:
    """Which stored test fits this reading; the same choice as the page's (ElliottHistory.tsx)."""
    if setup == "W3" and state in ("FORMING", "APPROACHING"):
        return "W3"
    if setup in ("W2", "W4") and state == "TESTING":
        return setup
    return "C" if setup == "C" and state in ("TESTING", "NEAR_PROJECTION") else None


def baseline(b: dict | None, errors: float) -> Finding | None:
    """`b` is one line of elliott_baseline."""
    n = (b["held"] + b["failed"]) if b else 0
    if not n or b["held_pct"] is None or b["chance_pct"] is None:
        return None
    held, chance = b["held_pct"] / 100, b["chance_pct"] / 100
    error = sqrt(chance * (1 - chance) / n)
    gap = held - chance
    cls = "NO_CLEAR_DIFFERENCE" if abs(gap) <= errors * error else "ABOVE_CHANCE" if gap > 0 else "BELOW_CHANCE"
    rows = [Row("Held", say.pct(held), f"{say.grouped(b['held'])} of {say.grouped(n)}"), Row("By chance", say.pct(chance)), Row("Readings from", f"{say.moment(str(b['first_date']))} to {say.moment(str(b['last_date']))}")]
    return Finding("EW_BASELINE_001", cls, "past", "medium", "C", {"held": say.pct(held), "chance": say.pct(chance)}, {}, rows)
