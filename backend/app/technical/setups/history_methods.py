"""What the past-results test (history.py) needs from each method: which session broke out, where the stop was, which average
ends the trade, and what the breakouts are grouped by.

  Qullamaggie   stop: the breakout day's low. Out: under the 20-day exponential average (the 10-day one when the average daily
                range is 10% or more), as the article's study does
  Minervini     stop: the last pullback's low, or 8% down if nearer. Out: under the 50-day average; ours, the sources give none
  Livermore     stop: the low of the narrow area, 10% down at most. Out: under the 21-day exponential average (LPDF: "trail with
                the 10- or 21-day average"; the slower of the two, for a method that is about sitting)
  Zanger        stop: the low of the rest or of its handle, 8% down at most. Out: at the first close back under the level, as the
                method says, or under the 50-day average (ZPDF). Quarterly growth is stored from the June 2024 quarter on, so
                the screen's own breakouts start in August 2024; the chart part alone is tested from 2020
  Kell          stop: the low of the last week, or of the pullback, 8% down at most. Out: at the first close under both the 10- and
                the 20-day exponential average, the wedge drop's first half (KREF: "the method's early warning")
  Harris        stop: the candle's low, 8% down at most. Out: at the first close under the 21-day exponential average (HPDF), or under the
                50-day one for a breakout that closed under the 21-day already
  Blueprint     stop: the candle's low, 6% down at most. Out: as Harris. The method sells a third at twice the risk first; no part
                profits are taken here, so that the methods can be compared
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from types import ModuleType

import numpy as np

from app.technical.setups import blueprint, harris, kell, livermore, minervini, qullamaggie, zanger
from app.technical.setups.common import Series, times_usual
from app.technical.setups.settings import FAST_ADR_PCT, Blueprint, Harris, Kell, Limits, Livermore, Minervini, Qullamaggie, Zanger

STRICT = Qullamaggie()
LOOSE = STRICT.with_(min_signs=0, min_base=STRICT.short_base)
VCP = Minervini()
PIVOT = Livermore()
FAST = Zanger()
CYCLE = Kell()
DIP = Harris()
SWING = Blueprint()


@dataclass(frozen=True)
class Check:
    """What the walk needs from one method."""
    rules: ModuleType
    settings: Limits
    broke: Callable                      # (x, t, loose) -> what the session broke, or None. Loose: also breakouts that miss the
    leave: Callable                      # (x, t, found) -> (stop, average)       rules in question, to see whether those help
    facts: Callable                      # (x, t, found) -> what the breakouts are grouped by
    groups: Callable                     # (the screen's, the loose ones, pick, has) -> tables of the method's own


def _by_score(has, pick) -> dict:
    return {"80 or more": pick(has("score"), lambda e: e["score"] >= 80), "70 to 80": pick(has("score"), lambda e: 70 <= e["score"] < 80), "under 70": pick(has("score"), lambda e: e["score"] < 70)}


def _by_length(main, pick) -> dict:
    return {"10 to 19 sessions": pick(main, lambda e: e["sessions"] < 20), "20 to 30": pick(main, lambda e: 20 <= e["sessions"] <= 30), "31 to 45": pick(main, lambda e: 30 < e["sessions"] <= 45), "over 45": pick(main, lambda e: e["sessions"] > 45)}


def _by_volume(has, pick, times: float) -> dict:
    return {f"{times:g} times or more": pick(has("volume"), lambda e: e["volume"] >= times), "less": pick(has("volume"), lambda e: e["volume"] < times)}


def _rs(x: Series, t: int) -> float | None:
    return float(x.rs[t]) if np.isfinite(x.rs[t]) else None


def _qullamaggie_groups(main: list[dict], loose: list[dict], pick, has) -> dict:
    return {
        "tightness signs": {f"{k} of 3": pick(loose, lambda e, k=k: e["signs"] == k) for k in range(4)},
        "volume on the day": {"1.5 times or more": pick(has("volume"), lambda e: e["volume"] >= 1.5), "less": pick(has("volume"), lambda e: e["volume"] < 1.5)},
        "average daily range": {"under 3%": pick(main, lambda e: e["adr"] < 3), "3 to 4%": pick(main, lambda e: 3 <= e["adr"] < 4), "4 to 5%": pick(main, lambda e: 4 <= e["adr"] < 5), "5% or more": pick(main, lambda e: e["adr"] >= 5)},
        "score the evening before": {"80 or more": pick(has("score"), lambda e: e["score"] >= 80), "70 to 80": pick(has("score"), lambda e: 70 <= e["score"] < 80), "under 70": pick(has("score"), lambda e: e["score"] < 70)},
        "length of the rest": {"5 to 9 sessions, very tight": pick(main, lambda e: e["sessions"] < 10), "10 to 20": pick(main, lambda e: 10 <= e["sessions"] <= 20), "over 20": pick(main, lambda e: e["sessions"] > 20)},
        "stop": {"within one daily range": pick(main, lambda e: e["risk"] <= e["adr"]), "wider": pick(main, lambda e: e["risk"] > e["adr"])},
        "the evening before": {"within 4% of the level": pick(main, lambda e: e["near"] <= 4), "further away": pick(main, lambda e: e["near"] > 4)},
    }


def _minervini_groups(main: list[dict], loose: list[dict], pick, has) -> dict:
    return {
        "each pullback smaller": {"yes, as the screen asks": pick(loose, lambda e: e["smaller"]), "no": pick(loose, lambda e: not e["smaller"])},
        "number of pullbacks": {"2": pick(main, lambda e: e["dips"] == 2), "3": pick(main, lambda e: e["dips"] == 3), "4 or more": pick(main, lambda e: e["dips"] >= 4)},
        "size of the last pullback": {"under 6%": pick(main, lambda e: e["last_dip"] < 6), "6 to 8%": pick(main, lambda e: 6 <= e["last_dip"] < 8), "8 to 10%": pick(main, lambda e: e["last_dip"] >= 8)},
        "RS Rating the evening before": {"90 or more": pick(has("rs"), lambda e: e["rs"] >= 90), "80 to 89": pick(has("rs"), lambda e: 80 <= e["rs"] < 90), "70 to 79": pick(has("rs"), lambda e: e["rs"] < 80), "none yet, listed under a year": pick(main, lambda e: e["rs"] is None)},
        "volume before the breakout": {"quiet, as the method likes": pick(main, lambda e: e["quiet"]), "not quiet": pick(main, lambda e: not e["quiet"])},
        "volume on the day": {"1.4 times or more": pick(has("volume"), lambda e: e["volume"] >= 1.4), "less": pick(has("volume"), lambda e: e["volume"] < 1.4)},
        "score the evening before": {"80 or more": pick(has("score"), lambda e: e["score"] >= 80), "70 to 80": pick(has("score"), lambda e: 70 <= e["score"] < 80), "under 70": pick(has("score"), lambda e: e["score"] < 70)},
        "length of the rest": {"10 to 19 sessions": pick(main, lambda e: e["sessions"] < 20), "20 to 30": pick(main, lambda e: 20 <= e["sessions"] <= 30), "31 to 45": pick(main, lambda e: 30 < e["sessions"] <= 45), "over 45": pick(main, lambda e: e["sessions"] > 45)},
    }


def _signs(x: Series, t: int, b) -> dict:
    g = qullamaggie.signs(b, STRICT)
    return {"signs": sum(g.values()), **g, "move": b.move_pct, "sessions": b.sessions, "near": (b.level / x.c[t - 1] - 1) * 100}


def _dips(x: Series, t: int, p) -> dict:
    ok = minervini.shape(p, VCP)
    return {"dips": len(p.dips), "smaller": ok["smaller_each_time"] and ok["higher_lows"], "last_dip": p.dips[-1].depth_pct, "quiet": p.volume_ratio <= VCP.dry_ratio, "rs": float(x.rs[t - 1]) if np.isfinite(x.rs[t - 1]) else None,
            "move": p.base.move_pct, "sessions": p.base.sessions}


def _livermore_groups(main: list[dict], loose: list[dict], pick, has) -> dict:
    return {
        "warning candle in the last five sessions": {"none, as the screen asks": pick(loose, lambda e: e["clean"]), "one or more": pick(loose, lambda e: not e["clean"])},
        "resting shape": {name: pick(loose, lambda e, k=k: e["shape"] == k) for k, name in {**livermore.SHAPES, None: "no shape the method knows"}.items()},
        "where the level lies": {"inside the rest": pick(main, lambda e: e["inside"]), "at the top of the rest": pick(main, lambda e: not e["inside"])},
        "quiet signs": {"both": pick(main, lambda e: e["quiet"] == 2), "one": pick(main, lambda e: e["quiet"] == 1), "none": pick(loose, lambda e: e["quiet"] == 0)},
        "its industry": {"half or more above the 50-day average": pick(has("group"), lambda e: e["group"] >= PIVOT.min_group_pct), "fewer": pick(has("group"), lambda e: e["group"] < PIVOT.min_group_pct)},
        "RS Rating the evening before": {"90 or more": pick(has("rs"), lambda e: e["rs"] >= 90), "70 to 89": pick(has("rs"), lambda e: 70 <= e["rs"] < 90), "under 70": pick(has("rs"), lambda e: e["rs"] < 70), "none yet, listed under a year": pick(main, lambda e: e["rs"] is None)},
        "volume on the day": _by_volume(has, pick, PIVOT.volume_ratio), "stop": {"5% away or less": pick(main, lambda e: e["risk"] <= 5), "further": pick(main, lambda e: e["risk"] > 5)},
        "score the evening before": _by_score(has, pick), "length of the rest": _by_length(main, pick),
    }


def _pivot(x: Series, t: int, p) -> dict:
    f = livermore.form(x, t - 1, p, PIVOT)
    return {"shape": livermore.shape_of(x, p.base, p.dips, PIVOT), "clean": f["no_warning"], "quiet": f["higher_lows"] + f["quieter"], "inside": p.level < p.base.level * 0.995, "group": float(x.group[t - 1]) if np.isfinite(x.group[t - 1]) else None,
            "rs": _rs(x, t - 1), "move": p.base.move_pct, "sessions": p.base.sessions}


def _zanger_groups(main: list[dict], loose: list[dict], pick, has) -> dict:
    known = [e for e in loose if e["grew"] is not None]
    return {
        "profit and sales growth": {"half or more in both, as the screen asks": pick(loose, lambda e: e["grew"] is True), "less": pick(loose, lambda e: e["grew"] is False), "not known, mostly before August 2024": pick(loose, lambda e: e["grew"] is None)},
        "volume on the day": {"2 times or more": pick(loose, lambda e: e["volume"] is not None and e["volume"] >= FAST.volume_ratio), "less": pick(loose, lambda e: e["volume"] is not None and e["volume"] < FAST.volume_ratio)},
        "volume and growth together": {"both": pick(known, lambda e: e["grew"] and (e["volume"] or 0) >= FAST.volume_ratio), "growth without the volume": pick(known, lambda e: e["grew"] and (e["volume"] or 0) < FAST.volume_ratio), "neither or no growth": pick(known, lambda e: not e["grew"])},
        "where the level lies": {"the high of a handle": pick(loose, lambda e: e["handle"]), "the top of the rest": pick(loose, lambda e: not e["handle"])},
        "volume before the breakout": {"quieter, as the method likes": pick(loose, lambda e: e["dry"]), "not quieter": pick(loose, lambda e: not e["dry"])},
        "score the evening before": _by_score(has, pick), "length of the rest": {"5 to 9 sessions, a flag": pick(main, lambda e: e["sessions"] < 10), **_by_length([e for e in main if e["sessions"] >= 10], pick)},
    }


def _momentum(x: Series, t: int, p) -> dict:
    return {"grew": zanger.grew(zanger.growth(x, t - 1, FAST), FAST), "handle": p.handle is not None, "dry": p.base.volume_ratio <= FAST.dry_ratio, "rs": _rs(x, t - 1), "move": p.base.move_pct, "sessions": p.base.sessions}


def _kell_groups(main: list[dict], loose: list[dict], pick, has) -> dict:
    kinds = {"pop": "wedge pop", "crossback": "EMA crossback", "base": "base n' break"}
    return {
        "entry point": {name: pick(main, lambda e, k=k: e["kind"] == k) for k, name in kinds.items()},
        "leading the market": {"RS Rating 90 or more": pick(loose, lambda e: e["rs"] is not None and e["rs"] >= 90), "70 to 89": pick(loose, lambda e: e["rs"] is not None and 70 <= e["rs"] < 90), "under 70, left out by the screen": pick(loose, lambda e: e["rs"] is not None and e["rs"] < 70), "none yet, listed under a year": pick(loose, lambda e: e["rs"] is None)},
        "a tight week before": {"yes, as the screen asks": pick(loose, lambda e: e["tight"] is True), "no": pick(loose, lambda e: e["tight"] is False)},
        "longer trend": {"above its 50- and 200-day averages": pick(has("longer"), lambda e: e["longer"]), "under one of them": pick(has("longer"), lambda e: not e["longer"])},
        "volume on the day": _by_volume(has, pick, CYCLE.volume_ratio), "score the evening before": _by_score(has, pick),
        "length of the rest": {"under 10 sessions": pick(main, lambda e: e["sessions"] < 10), **_by_length([e for e in main if e["sessions"] >= 10], pick)},
    }


def _cycle(x: Series, t: int, p) -> dict:
    longer = [bool(x.c[t - 1] > a[t - 1]) for a in (x.s50, x.s200) if np.isfinite(a[t - 1])]
    return {"kind": p.kind, "tight": kell.form(x, t - 1, p, CYCLE)["tight"], "longer": all(longer) if longer else None, "rs": _rs(x, t - 1), "move": p.base.move_pct, "sessions": p.base.sessions}


def _harris_groups(main: list[dict], loose: list[dict], pick, has) -> dict:
    levels = [name for _, name in harris.AVERAGES.values()]
    return {
        "candle at the low": {name: pick(main, lambda e, k=k: e["kind"] == k) for k, name in harris.CANDLES.items()},
        "level it came back to": {**{name: pick(main, lambda e, k=name: e["held"] == k) for name in levels}, "an earlier high": pick(main, lambda e: e["held"] not in levels)},
        "depth of the pullback": {"under 6%": pick(main, lambda e: e["depth"] < 6), "6 to 12%": pick(main, lambda e: 6 <= e["depth"] < 12), "12 to 20%, as the method likes": pick(main, lambda e: 12 <= e["depth"] <= 20), "over 20%": pick(main, lambda e: e["depth"] > 20)},
        "room back to the high": {"twice the stop or more": pick(main, lambda e: e["reward"] is not None and e["reward"] >= DIP.min_reward), "less": pick(main, lambda e: e["reward"] is not None and e["reward"] < DIP.min_reward)},
        "volume of the candle": {"as the method likes": pick(has("fits"), lambda e: e["fits"]), "not": pick(has("fits"), lambda e: not e["fits"])},
        "leading the market": {"RS Rating 90 or more": pick(loose, lambda e: e["rs"] is not None and e["rs"] >= 90), "70 to 89": pick(loose, lambda e: e["rs"] is not None and 70 <= e["rs"] < 90), "under 70, left out by the screen": pick(loose, lambda e: e["rs"] is not None and e["rs"] < 70), "none yet, listed under a year": pick(loose, lambda e: e["rs"] is None)},
        "volume on the day": _by_volume(has, pick, DIP.volume_ratio), "score the evening before": _by_score(has, pick),
        "sessions since the high": {"under 5": pick(main, lambda e: e["sessions"] < 5), "5 to 9": pick(main, lambda e: 5 <= e["sessions"] < 10), "10 to 19": pick(main, lambda e: 10 <= e["sessions"] < 20), "20 or more": pick(main, lambda e: e["sessions"] >= 20)},
    }


def _dip(x: Series, t: int, p) -> dict:
    vol = times_usual(x, p.day)
    return {"kind": p.kind, "held": p.held.name, "depth": p.base.depth_pct, "reward": harris.reward(p.top, float(x.c[t]), harris.stop_of(p.low, float(x.c[t]), DIP)), "fits": None if vol is None else vol <= 1 if p.kind in harris.QUIET else vol > 1,
            "rs": _rs(x, t - 1), "move": p.base.move_pct, "sessions": p.base.sessions}


def _blueprint_groups(main: list[dict], loose: list[dict], pick, has) -> dict:
    led = lambda e: e["rs"] is None or e["rs"] >= SWING.min_rs  # noqa: E731
    right = lambda e: e["cycle"] is None or e["cycle"] in blueprint.RIGHT  # noqa: E731
    calm = [e for e in loose if not e["gapped"]]
    stop = lambda lo, hi: pick(main, lambda e: lo <= e["risk"] / e["adr"] < hi)  # noqa: E731
    return {
        "entry candle": {name: pick(main, lambda e, k=k: e["kind"] == k) for k, name in blueprint.CANDLES.items()},
        "part of the cycle": {**{name: pick(calm, lambda e, k=k: led(e) and e["cycle"] == k) for k, name in blueprint.CYCLE.items()}, "too new for a 200-day average": pick(main, lambda e: e["cycle"] is None)},
        "leading the market": {"RS Rating 90 or more": pick(calm, lambda e: right(e) and e["rs"] is not None and e["rs"] >= 90), "70 to 89": pick(calm, lambda e: right(e) and e["rs"] is not None and 70 <= e["rs"] < 90),
                               "under 70, left out by the screen": pick(calm, lambda e: right(e) and e["rs"] is not None and e["rs"] < 70), "none yet, listed under a year": pick(main, lambda e: e["rs"] is None)},
        "opening of the breakout day": {"at most 0.5% past the level, as the screen asks": summary_of(pick, main), "further past it, left out": pick(loose, lambda e: e["gapped"] and led(e) and right(e))},
        "average it came back to": {name: pick(main, lambda e, k=name: e["held"] == k) for _, name in list(blueprint.AVERAGES.values())[:3]},
        "line against the market": {"at its high of the year during the rest": pick(has("line"), lambda e: e["line"]), "not": pick(has("line"), lambda e: not e["line"])},
        "a big gap up that held": {"yes": pick(main, lambda e: e["gap"]), "no": pick(main, lambda e: not e["gap"])},
        "volume of the candle": {"less than usual, as the method likes": pick(has("quiet"), lambda e: e["quiet"]), "more": pick(has("quiet"), lambda e: not e["quiet"])},
        "depth of the rest": {"under 10%": pick(main, lambda e: e["depth"] < 10), "10 to 20%": pick(main, lambda e: 10 <= e["depth"] < 20), "20 to 35%": pick(main, lambda e: e["depth"] >= 20)},
        "stop": {"half an average day or less": stop(0, 0.5), "half to one": stop(0.5, 1), "more than one": stop(1, 99)},
        "volume on the day": _by_volume(has, pick, SWING.volume_ratio), "score the evening before": _by_score(has, pick), "length of the rest": _by_length(main, pick),
    }


def summary_of(pick, rows: list[dict]) -> dict:
    return pick(rows, lambda e: True)


def _swing(x: Series, t: int, p) -> dict:
    usual = float(x.v30[p.day])
    return {"kind": p.kind, "cycle": blueprint.cycle(x, t - 1, SWING), "held": p.held.name, "depth": p.base.depth_pct, "gapped": bool(x.o[t] > p.level * (1 + SWING.max_gap_pct / 100)), "line": blueprint.rs_line_high(x, p.base.start, t - 1),
            "gap": blueprint.big_gap(x, t - 1, SWING) is not None, "quiet": bool(x.v[p.day] < usual) if usual > 0 else None, "rs": _rs(x, t - 1), "move": p.base.move_pct, "sessions": p.base.sessions}


CHECKS = {
    "qullamaggie": Check(qullamaggie, STRICT, lambda x, t, loose: qullamaggie.broke_out(x, t, LOOSE if loose else STRICT),
                         lambda x, t, b: (float(x.l[t]), x.e10 if x.adr[t - 1] >= FAST_ADR_PCT else x.e20), _signs, _qullamaggie_groups),
    "minervini": Check(minervini, VCP, lambda x, t, loose: minervini.broke_out(x, t, VCP, ("smaller_each_time", "higher_lows") if loose else ()),
                       lambda x, t, p: (minervini.stop_of(p.dips[-1].low, float(x.c[t]), VCP), x.s50), _dips, _minervini_groups),
    "livermore": Check(livermore, PIVOT, lambda x, t, loose: livermore.broke_out(x, t, PIVOT, ("shape", "no_warning", "upper_half", *livermore.QUIET) if loose else ()),
                       lambda x, t, p: (max(p.area.low, float(x.c[t]) * (1 - PIVOT.max_risk_pct / 100)), x.e21), _pivot, _livermore_groups),
    "zanger": Check(zanger, FAST, lambda x, t, loose: zanger.broke_out(x, t, FAST, ("growth",) if loose else ()),
                    lambda x, t, p: (zanger.stop_of(p.low, float(x.c[t]), FAST), np.maximum(x.s50, p.level)), _momentum, _zanger_groups),
    "kell": Check(kell, CYCLE, lambda x, t, loose: kell.broke_out(x, t, CYCLE, ("leader", "tight") if loose else ()),
                  lambda x, t, p: (kell.stop_of(p.low, float(x.c[t]), CYCLE), np.minimum(x.e10, x.e20)), _cycle, _kell_groups),
    "harris": Check(harris, DIP, lambda x, t, loose: harris.broke_out(x, t, DIP, ("leader",) if loose else ()),
                    lambda x, t, p: (harris.stop_of(p.low, float(x.c[t]), DIP), x.e21 if x.c[t] >= x.e21[t] else x.s50), _dip, _harris_groups),
    "blueprint": Check(blueprint, SWING, lambda x, t, loose: blueprint.broke_out(x, t, SWING, ("leader", "right_phase", "gapped") if loose else ()),
                       lambda x, t, p: (blueprint.stop_of(p.low, float(x.c[t]), SWING), x.e21 if x.c[t] >= x.e21[t] else x.s50), _swing, _blueprint_groups),
}
