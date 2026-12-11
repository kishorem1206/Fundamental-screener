"""Elliott Wave lists on the Opportunity dashboard (E5): five lists read from the stored Elliott scan (elliott_scan,
loaded by build.load as `st["ew"]`); nothing is counted here. Daily counts, rising structures only (the count's next
expected move is up), liquid stocks, never a count that broke. The score is the tab's own sum of parts (structure 30,
confluence 25, confirmation 20, agreement 15, room 10). One reading of the swings, not a fact: alternates exist, and
zones and projections are reference levels, not targets or stops.

  ew_wave2   wave 2 at (or nearing) its Fibonacci zone
  ew_wave4   wave 4 at (or nearing) its Fibonacci zone
  ew_wave3   wave 3 developing, still before its first projection
  ew_abc     a falling correction completing: C (or a double three's Y) at its zone, a triangle's E at its zone, or
             the correction just complete
  ew_fib     any rising count testing a zone where 3 or more independent relationships meet
"""
from __future__ import annotations

from app.technical.opportunities.categories import _rs, base, liquid
from app.technical.opportunities.rules import Settings

TF = "1D"
SETUP = {"W2": "Wave 2 forming", "W3": "Wave 3 developing", "W4": "Wave 4 forming", "W5": "Wave 5 developing", "W5_DONE": "Impulse complete",
         "B": "Wave B forming", "C": "Wave C developing", "ABC_DONE": "ABC complete", "X": "Wave X forming",
         "Y": "Wave Y developing", "WXY_DONE": "Double three complete", "TRI_D": "Triangle wave D forming",
         "TRI_E": "Triangle wave E forming", "TRI_DONE": "Triangle complete"}
STATE = {"FORMING": "forming", "APPROACHING": "approaching the zone", "TESTING": "testing the zone", "NEAR_PROJECTION": "near its projection",
         "TURNING": "turning from the zone", "PAST_ZONE": "past the zone"}
PART_KEYS = ("structure", "confluence", "confirmation", "agreement", "room")
# the item's part names (the dashboard's part labels are shared by every list, where "structure" and "confluence" mean other things)
PART_NAME = {"structure": "count_fit", "confluence": "fib_confluence", "confirmation": "ew_confirmation", "agreement": "tf_agreement", "room": "room"}


def _cell(st: dict, tf: str = TF) -> dict | None:
    """The stored count on `tf` when it can be listed: counted, rising, not broken."""
    c = (st.get("ew") or {}).get(tf)
    if not c or c.get("status") != "OK" or c.get("state") == "INVALIDATED" or c.get("implication") != "up":
        return None
    return c


def _parts(c: dict) -> dict:
    p = ((c.get("parts") or {}).get("parts")) or {}
    return {PART_NAME[k]: float(p.get(k) or 0.0) for k in PART_KEYS}


def _zone(c: dict) -> str:
    if c.get("zone_low") is None:
        return "—"
    return f"{_rs(c['zone_low'])}–{_rs(c['zone_high'])} ({c.get('zone_n') or 0} independent relationship{'s' if (c.get('zone_n') or 0) != 1 else ''})"


def _higher(st: dict) -> str | None:
    """The weekly count, in words, when it is stored."""
    w = (st.get("ew") or {}).get("1W")
    if not w or w.get("status") != "OK":
        return None
    return f"weekly count: {SETUP.get(w['setup'], w['setup'])} {'↑' if w['direction'] == 'up' else '↓'}"


def _item(st: dict, c: dict, label: str, extra_why: list[str] | None = None, pending: list[str] | None = None) -> dict:
    parts = _parts(c)
    why = [f"daily count: {SETUP.get(c['setup'], c['setup'])} ({(c.get('pattern') or '').replace('_', ' ')}), {STATE.get(c.get('state'), c.get('state'))}",
           f"Fibonacci zone {_zone(c)}" + (f", {abs(c['zone_pct']):.1f}% {'away' if c['zone_pct'] > 0 else 'past'}" if c.get("zone_pct") is not None else ""),
           *(extra_why or []), _higher(st),
           "close call: an alternate count scores within 10 points" if c.get("close_call") else None]
    inv = [f"the count fails {c.get('invalidation_side') or 'beyond'} {_rs(c.get('invalidation'))}"
           + (f" ({c['inval_pct']:.1f}%, {c['inval_atr']:.1f} ATR from the close)" if c.get("inval_pct") is not None and c.get("inval_atr") is not None else "")]
    cols = {"setup": SETUP.get(c["setup"], c["setup"]), "state": STATE.get(c.get("state"), c.get("state")), "zone_low": c.get("zone_low"), "zone_high": c.get("zone_high"),
            "zone_n": c.get("zone_n"), "zone_pct": c.get("zone_pct"), "invalidation": c.get("invalidation"), "inval_pct": c.get("inval_pct"),
            "inval_atr": c.get("inval_atr"), "alt": SETUP.get(c.get("alt_setup") or "", None), "close_call": bool(c.get("close_call"))}
    return {**base(st, TF), "label": label, "score": round(sum(parts.values()), 1), "parts": {k: round(v, 1) for k, v in parts.items()},
            "why": [w for w in why if w], "pending": [p for p in (pending or []) if p], "invalidation": inv, "cols": cols}


def _in_zone_label(c: dict) -> str | None:
    return {"TESTING": "In the zone", "TURNING": "Turning from the zone", "APPROACHING": "Approaching the zone"}.get(c.get("state"))


def _forming(st: dict, cfg: Settings, setup: str, wave: str) -> dict | None:
    c = _cell(st)
    if not c or c["setup"] != setup or not liquid(st, cfg):
        return None
    label = _in_zone_label(c)
    if label is None:
        return None
    pending = [f"a turn {'up' if c['direction'] == 'up' else 'down'} from the zone would start wave {wave}" if label != "Turning from the zone" else None,
               "the zone is a reference area, not a price the move must reach"]
    return _item(st, c, label, pending=pending)


def wave2(st: dict, cfg: Settings) -> dict | None:
    return _forming(st, cfg, "W2", "3")


def wave4(st: dict, cfg: Settings) -> dict | None:
    return _forming(st, cfg, "W4", "5")


def wave3(st: dict, cfg: Settings) -> dict | None:
    c = _cell(st)
    if not c or c["setup"] != "W3" or not liquid(st, cfg) or c.get("state") not in ("FORMING", "APPROACHING"):
        return None
    if c.get("zone_pct") is not None and c["zone_pct"] <= 0:          # already at or past its zone: no longer early
        return None
    return _item(st, c, "Early wave 3", pending=["wave 3 is still before its first projection; it is the count, not the price, that says so"])


def abc(st: dict, cfg: Settings) -> dict | None:
    c = _cell(st)
    if not c or not liquid(st, cfg):
        return None
    wave = {"C": "C", "Y": "Y", "TRI_E": "E"}.get(c["setup"])
    if wave and c.get("state") in ("TESTING", "NEAR_PROJECTION", "TURNING"):
        label = f"{wave} turning from its zone" if c["state"] == "TURNING" else f"{wave} at its zone"
    elif c["setup"] in ("ABC_DONE", "WXY_DONE", "TRI_DONE") and c.get("state") != "PAST_ZONE":
        label = {"ABC_DONE": "ABC complete", "WXY_DONE": "Double three complete", "TRI_DONE": "Triangle complete"}[c["setup"]]
    else:
        return None
    return _item(st, c, label, pending=[f"a correction ends only once price confirms it; until then {wave or 'it'} can extend"])


def fib(st: dict, cfg: Settings) -> dict | None:
    c = _cell(st)
    if not c or not liquid(st, cfg) or (c.get("zone_n") or 0) < 3 or c.get("state") not in ("TESTING", "NEAR_PROJECTION", "TURNING"):
        return None
    return _item(st, c, f"{c['zone_n']} relationships meet", extra_why=[f"{c['zone_n']} independent Fibonacci relationships cluster in the zone"])


LISTS = {"ew_wave2": ("Elliott wave 2 in its Fibonacci zone", wave2), "ew_wave4": ("Elliott wave 4 in its Fibonacci zone", wave4),
         "ew_wave3": ("Elliott wave 3 developing, early", wave3), "ew_abc": ("Elliott correction completing", abc),
         "ew_fib": ("Fibonacci confluence test (3+ relationships)", fib)}
