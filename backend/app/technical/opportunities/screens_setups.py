"""The named setups on the Opportunity dashboard: two lists a method, read from the stored setups scan (setup_scan, loaded by
build.load as `st["setups"]`), with the standard limits of the Setups page; nothing is worked out here. The score is the page's own.

  <method>_ready       every rule of the pattern is met and the price is just under the level
  <method>_breakout    closed above the level in the last few sessions and still close above it

They do not count toward the Top list (no entry in top.FAMILY) or the reward:risk list: the Setups page says it feeds no
score, and in history a higher score did not clearly do better (docs/specs/setups_methodology.md).
"""
from __future__ import annotations

from app.technical.opportunities.categories import _rs, base
from app.technical.opportunities.rules import Settings
from app.technical.setups.scan import SETUPS


def _when(iso: str) -> str:
    from datetime import date
    d = date.fromisoformat(iso)
    return f"{d.day} {d:%b %Y}"


def _rest(r: dict) -> tuple[list[str | None], str, dict, dict]:
    """Qullamaggie: why it is listed, what would end it, its own columns and the parts of its score."""
    b = r["base"]
    names = {"higher_lows": "higher lows", "tighter": "smaller daily ranges", "quieter": "quieter volume"}
    signs = [v for k, v in names.items() if r["checks"].get(k)]
    why = [f"rose {b['move_pct']:.0f}% within three months, then rested {b['sessions']} sessions and kept {max(b['held'], 0) * 100:.0f}% of the rise", f"the rest got tighter: {', '.join(signs)}" if signs else None]
    return why, "a rest that gives back half of the rise, or a close under the averages, ends the setup", {"signs": r["signs"]}, {"setup_checks": r["points"]["checks"], "rest_length": r["points"]["length"]}


def _pullbacks(r: dict) -> tuple[list[str | None], str, dict, dict]:
    """The same for Minervini."""
    b, depths = r["base"], [f"{d['depth_pct']:.0f}%" for d in r["dips"]]
    if any(x == y for x, y in zip(depths, depths[1:])):              # two that would look the same
        depths = [f"{d['depth_pct']:.1f}%" for d in r["dips"]]
    why = [f"rose {b['move_pct']:.0f}% within six months, then rested {b['sessions']} sessions in {len(depths)} pullbacks, each smaller than the one before: {', '.join(depths)}",
           f"{'RS Rating ' + str(r['rs']) + ', above rising 50-, 150- and 200-day averages' if r['rs'] is not None else 'listed for under a year, so without an RS Rating; above its rising averages'}, {abs(r['from_year_high_pct']):.0f}% from its high of a year"]
    return why, "a pullback larger than the last one, or an average lost, ends the setup", {"rs": r["rs"], "pullbacks": ", ".join(depths)}, {"setup_checks": r["points"]["checks"], "rest_length": r["points"]["length"]}


def _told(setup: str):
    """The same for a later method, which brings its own words."""
    def read(r: dict) -> tuple[list[str | None], str, dict, dict]:
        why, ends, own = SETUPS[setup][1].why(r)
        return why, ends, own, {"setup_checks": r["points"]["checks"], "rest_length": r["points"]["length"]}
    return read


READ = {"qullamaggie": _rest, "minervini": _pullbacks, **{k: _told(k) for k, (_, m) in SETUPS.items() if hasattr(m, "why")}}
LEVEL = {"qullamaggie": "the highest high of the rest", "minervini": "the high the last pullback began from", **{k: m.LEVEL.split(", or of the last day")[0] for k, (_, m) in SETUPS.items() if hasattr(m, "why")}}


def _item(st: dict, cfg: Settings, setup: str, status: str) -> dict | None:
    r = (st.get("setups") or {}).get(setup)
    # the setup's own traded value, the middle day of 20: a quiet last day is part of the setup, not a lack of trading
    if not r or r["status"] != status or not r["eligible"] or (r.get("value_cr") or 0) < cfg.min_value_cr:
        return None
    b, broke, below = r["base"], r["breakout"], r["to_level_pct"]
    (first, *more), ends, own, parts = READ[setup](r)
    why = [first, f"{abs(below):.1f}% {'below' if below > 0 else 'above'} the level of {_rs(r['level'])}, {LEVEL[setup]}", *more,
           f"closed above the level on {_when(broke['date'])}, volume {broke['volume_ratio']:.1f} times its 50-day average" if broke and broke.get("volume_ratio") is not None else None,
           f"{r['passed']} of {r['of']} checks pass at the close of {_when(r['as_of'])}"]
    pending = ["a close above the level has not happened yet"] if status == "READY" else [] if broke and broke["strong_volume"] else ["volume on the breakout day was not clearly higher"]
    inv = [f"a close {'' if 'floor' in broke else 'back '}under {_rs(broke.get('floor', r['level']))} would make it a failed breakout" if broke else ends, f"the reference stop is {_rs(r['stop'])}, {r['risk_pct']:.1f}% away"]
    cols = {"score": r["score"], "level": r["level"], "to_level_pct": below, "move_pct": b["move_pct"], "sessions": b["sessions"], "depth_pct": b["depth_pct"], **own,
            "checks": f"{r['passed']} of {r['of']}", "risk_pct": r["risk_pct"], "broke_on": broke["date"] if broke else None, "break_volume": broke["volume_ratio"] if broke else None}
    row = base(st, "1D")
    if row["price"] != r["close"]:                                   # the Bollinger scan behind the other lists is of another day
        row |= {"price": r["close"], "chg": None}
    return {**row, "label": "Ready" if status == "READY" else "Breaking out", "score": r["score"], "parts": parts, "why": [w for w in why if w], "pending": pending, "invalidation": inv, "cols": cols}


NAMES = {"qm": ("qullamaggie", "Qullamaggie setup"), "vcp": ("minervini", "Minervini VCP"), "lv": ("livermore", "Livermore pivot"), "zg": ("zanger", "Zanger momentum"), "kl": ("kell", "Kell price cycle"), "hr": ("harris", "Harris pullback"),
         "bp": ("blueprint", "Blueprint swing")}
LISTS = {f"{short}_{word}": (f"{title}, {label}", lambda st, cfg, setup=setup, status=status: _item(st, cfg, setup, status))
         for short, (setup, title) in NAMES.items() for word, status, label in (("ready", "READY", "ready"), ("breakout", "BREAKOUT", "breaking out"))}
