"""The named setups on the Opportunity dashboard: two lists read from the stored setups scan (setup_scan, loaded by build.load
as `st["setups"]`), with the standard limits of the Setups tab; nothing is worked out here. The score is the tab's own.

  qm_ready      Qullamaggie: every rule passes and the price is just under the level
  qm_breakout   Qullamaggie: closed above the level in the last few sessions and still close above it

They do not count toward the Top list (no entry in top.FAMILY) or the reward:risk list: the Setups tab says it feeds no
score, and in history a higher score did not do better (docs/specs/setups_methodology.md).
"""
from __future__ import annotations

from app.technical.opportunities.categories import _rs, base
from app.technical.opportunities.rules import Settings

SETUP = "qullamaggie"


def _when(iso: str) -> str:
    from datetime import date
    d = date.fromisoformat(iso)
    return f"{d.day} {d:%b %Y}"


def _item(st: dict, cfg: Settings, status: str) -> dict | None:
    r = (st.get("setups") or {}).get(SETUP)
    # the setup's own traded value, the middle day of 20: a quiet last day is part of the setup, not a lack of trading
    if not r or r["status"] != status or not r["eligible"] or (r.get("value_cr") or 0) < cfg.min_value_cr:
        return None
    b, broke, below = r["base"], r["breakout"], r["to_level_pct"]
    names = {"higher_lows": "higher lows", "tighter": "smaller daily ranges", "quieter": "quieter volume"}
    signs = [v for k, v in names.items() if r["checks"].get(k)]
    why = [f"rose {b['move_pct']:.0f}% within three months, then rested {b['sessions']} sessions and kept {max(b['held'], 0) * 100:.0f}% of the rise",
           f"{abs(below):.1f}% {'below' if below > 0 else 'above'} the level of {_rs(r['level'])}, the highest high of the rest",
           f"the rest got tighter: {', '.join(signs)}" if signs else None,
           f"closed above the level on {_when(broke['date'])}, volume {broke['volume_ratio']:.1f} times its 50-day average" if broke and broke.get("volume_ratio") is not None else None,
           f"{r['passed']} of {r['of']} checks pass at the close of {_when(r['as_of'])}"]
    pending = ["a close above the level has not happened yet"] if status == "READY" else [] if broke and broke["strong_volume"] else ["volume on the breakout day was not clearly higher"]
    inv = [f"a close back under {_rs(r['level'])} would make it a failed breakout" if broke else "a rest that gives back half of the rise, or a close under the averages, ends the setup",
           f"the reference stop is {_rs(r['stop'])}, {r['risk_pct']:.1f}% away"]
    cols = {"score": r["score"], "level": r["level"], "to_level_pct": below, "move_pct": b["move_pct"], "sessions": b["sessions"], "depth_pct": b["depth_pct"], "signs": r["signs"],
            "checks": f"{r['passed']} of {r['of']}", "risk_pct": r["risk_pct"], "broke_on": broke["date"] if broke else None, "break_volume": broke["volume_ratio"] if broke else None}
    row = base(st, "1D")
    if row["price"] != r["close"]:                                   # the Bollinger scan behind the other lists is of another day
        row |= {"price": r["close"], "chg": None}
    return {**row, "label": "Ready" if status == "READY" else "Breaking out", "score": r["score"], "parts": {"setup_checks": r["points"]["checks"], "rest_length": r["points"]["length"]},
            "why": [w for w in why if w], "pending": pending, "invalidation": inv, "cols": cols}


LISTS = {"qm_ready": ("Qullamaggie setup, ready", lambda st, cfg: _item(st, cfg, "READY")),
         "qm_breakout": ("Qullamaggie setup, breaking out", lambda st, cfg: _item(st, cfg, "BREAKOUT"))}
