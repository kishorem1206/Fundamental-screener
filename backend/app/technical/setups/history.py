"""How past breakouts of each setup went, failures included. It sets no rule and writes nothing to the database.

Every stock with prices is walked day by day with the screen's own code (broke_out), so a past day is read exactly as the
screen would have read it that evening. For each breakout:

  bought     at the breakout day's close (the daily bar cannot say when in the day the level broke)
  stopped    Qullamaggie: at the breakout day's low. Minervini: at the last pullback's low, or 8% down if that is nearer.
             At the open when a later day opens below it
  sold       Qullamaggie: at the first close under the 20-day exponential average (the 10-day one when the stock's average
             daily range is 10% or more), as the article's study does. Minervini: at the first close under the 50-day
             average; the sources give no such rule, so this one is ours. Neither takes part profits
  counted    after COST_PCT for costs. Breakouts still open at the end are valued at the last close and flagged

"Against others" is the plain 20- and 60-session change from the breakout's close, less the average change over the same
sessions of every other stock. It needs no index: ours begins only in September 2023.
Market direction is the share of all stocks above their 200-day average that evening.

A stock is read from its last unexplained price break on (app/prices/breaks.py), so no trade runs across one.

What it cannot see: delisted stocks are missing, so results are somewhat flattering; a stop is assumed to fill at its
price unless the day opens below it; lower-circuit days, when nothing could be sold, are not modelled. Every stock counts,
also ones so thinly traded that a real order would have moved the price: see the split by traded value.

    cd backend && .venv/bin/python -m app.technical.setups.history [method] [--save] [--json out.json]

Without a method, all of them. `--save` keeps the tables for the page's "How it works" (weekly job).
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from types import ModuleType

import numpy as np
import pandas as pd

from app.technical.setups import minervini, qullamaggie, rs
from app.technical.setups.common import Series
from app.technical.setups.scan import last_day, load, to_series
from app.technical.setups.settings import COST_PCT, FAST_ADR_PCT, FORWARD, Minervini, Qullamaggie

SINCE = "2019-06-01"           # the 200-day average needs a year before the first breakout counted
FIRST = "2020-06-01"
WARM = "2020-05-15"            # the market is also read for the evening before the first breakout
STRICT = Qullamaggie()
LOOSE = STRICT.with_(min_signs=0, min_base=STRICT.short_base)
VCP = Minervini()


@dataclass(frozen=True)
class Check:
    """What the walk needs from one method."""
    rules: ModuleType
    settings: Qullamaggie | Minervini
    broke: Callable                      # (x, t, loose) -> what the session broke, or None. Loose: also breakouts that miss the
    leave: Callable                      # (x, t, found) -> (stop, average)       tightness rules, to see whether those help
    facts: Callable                      # (x, t, found) -> what the breakouts are grouped by
    groups: Callable                     # (the screen's, the loose ones, pick, has) -> tables of the method's own


def trade(x: Series, t: int, stop: float, avg: np.ndarray) -> dict:
    """The breakout of session `t`, bought at its close and followed to its exit."""
    buy = float(x.c[t])
    how, sold, end = "open", float(x.c[-1]), len(x) - 1
    for j in range(t + 1, len(x)):
        if x.l[j] <= stop:
            how, sold, end = "stop", min(float(x.o[j]), stop), j
            break
        if x.c[j] < avg[j]:
            how, sold, end = "average", float(x.c[j]), j
            break
    return {"exit": how, "days": end - t, "result": (sold / buy - 1) * 100 - COST_PCT, "risk": (buy - stop) / buy * 100, "last": end}


def replay(x: Series, setup: str = "qullamaggie", loose: bool = False, first: str = FIRST) -> list[dict]:
    """Every breakout of one stock. A second one while the first is still held is not a new trade."""
    how = CHECKS[setup]
    out, held_to = [], -1
    for t in range(how.rules.MIN_BARS, len(x) - 1):             # the last session has nothing after it
        if t <= held_to or x.dates[t] < first or not how.rules.eligible(x, t - 1, how.settings):
            continue
        found = how.broke(x, t, loose)
        if found is None:
            continue
        r = trade(x, t, *how.leave(x, t, found))
        held_to = r.pop("last")
        vol = x.v50[t - 1]
        out.append({"date": x.dates[t], **r, **how.facts(x, t, found), "score": None if loose else (how.rules.read(x, how.settings, t - 1) or {}).get("score"), "adr": float(x.adr[t - 1]), "value": float(x.value_cr[t - 1]),
                    "back": bool((x.c[t + 1:t + 1 + how.settings.breakout_days] <= found.level).any()),
                    "volume": float(x.v[t] / vol) if vol > 0 else None,
                    **{f"f{n}": float((x.c[t + n] / x.c[t] - 1) * 100) if t + n < len(x) else None for n in FORWARD}})
    return out


def _job(item: tuple[str, str, pd.DataFrame, tuple | None]) -> tuple[list[dict], dict]:
    """One stock: its breakouts, and per day what the averages over all stocks need."""
    setup, sid, g, rated = item
    how = CHECKS[setup]
    x = to_series(g, rated)
    days = {}
    for t in range(min(qullamaggie.MIN_BARS, len(x)), len(x)):
        if x.dates[t] < WARM:
            continue
        fwd = [float((x.c[t + n] / x.c[t] - 1) * 100) if t + n < len(x) and how.rules.eligible(x, t, how.settings) and x.c[t] > 0 else None for n in FORWARD]
        days[x.dates[t]] = (None if not np.isfinite(x.s200[t]) else bool(x.c[t] > x.s200[t]), *fwd)
    return [{**e, "stock_id": sid, "screen": not loose} for loose in (False, True) for e in replay(x, setup, loose)], days


def run(items: list[tuple[str, str, pd.DataFrame, tuple | None]], workers: int = 6) -> list[dict]:
    """`items`: (method, stock_id, bars, ratings) of every stock."""
    events: list[dict] = []
    up, counted = defaultdict(int), defaultdict(int)
    total = [defaultdict(float) for _ in FORWARD]
    n = [defaultdict(int) for _ in FORWARD]
    with ProcessPoolExecutor(workers) as pool:
        for ev, days in pool.map(_job, items, chunksize=25):
            events += ev
            for d, (above, *fwd) in days.items():
                if above is not None:
                    counted[d] += 1
                    up[d] += above
                for i, v in enumerate(fwd):
                    if v is not None:
                        total[i][d] += v
                        n[i][d] += 1
    dates = sorted(counted)
    before = dict(zip(dates[1:], dates[:-1]))
    for e in events:
        p = before.get(e["date"])
        e["breadth"] = up[p] / counted[p] * 100 if p and counted[p] else None        # known the evening before
        for i, k in enumerate(FORWARD):
            e[f"x{k}"] = e[f"f{k}"] - total[i][e["date"]] / n[i][e["date"]] if e[f"f{k}"] is not None and n[i][e["date"]] else None
    return events


def summary(ev: list[dict]) -> dict:
    """The figures shown for a group of breakouts."""
    if not ev:
        return {"n": 0}
    r = np.array([e["result"] for e in ev])
    won = r > 0
    out = {"n": len(ev), "won_pct": won.mean() * 100, "average": r.mean(), "middle": float(np.median(r)),
           "average_win": r[won].mean() if won.any() else None, "average_loss": r[~won].mean() if (~won).any() else None,
           "without_best_5pct": r[r <= np.quantile(r, 0.95)].mean(), "days": float(np.median([e["days"] for e in ev])),
           "risk": float(np.median([e["risk"] for e in ev])), "still_open": sum(e["exit"] == "open" for e in ev), "fell_back_pct": np.mean([bool(e.get("back")) for e in ev]) * 100}
    for k in FORWARD:
        x = np.array([e[f"x{k}"] for e in ev if e.get(f"x{k}") is not None])
        out[f"against_{k}"], out[f"against_{k}_middle"] = (x.mean(), float(np.median(x))) if len(x) else (None, None)
    return {k: round(float(v), 2) if isinstance(v, (float, np.floating)) else v for k, v in out.items()}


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


CHECKS = {
    "qullamaggie": Check(qullamaggie, STRICT, lambda x, t, loose: qullamaggie.broke_out(x, t, LOOSE if loose else STRICT),
                         lambda x, t, b: (float(x.l[t]), x.e10 if x.adr[t - 1] >= FAST_ADR_PCT else x.e20), _signs, _qullamaggie_groups),
    "minervini": Check(minervini, VCP, lambda x, t, loose: minervini.broke_out(x, t, VCP, ("smaller_each_time", "higher_lows") if loose else ()),
                       lambda x, t, p: (minervini.stop_of(p.dips[-1].low, float(x.c[t]), VCP), x.s50), _dips, _minervini_groups),
}


def groups(ev: list[dict], setup: str = "qullamaggie") -> dict[str, dict[str, dict]]:
    """The screen's own breakouts, then what each condition did to them. The tightness rules are compared on the loose
    set, which holds breakouts that miss them as well."""
    main, loose = [e for e in ev if e["screen"]], [e for e in ev if not e["screen"]]
    pick = lambda rows, f: summary([e for e in rows if f(e)])
    has = lambda k: [e for e in main if e.get(k) is not None]
    years = sorted({e["date"][:4] for e in main})
    return {
        "all": {"the screen's breakouts": summary(main)},
        **CHECKS[setup].groups(main, loose, pick, has),
        "traded a day": {"under ₹1 crore": pick(main, lambda e: e["value"] < 1), "₹1 to 5 crore": pick(main, lambda e: 1 <= e["value"] < 5), "₹5 crore or more": pick(main, lambda e: e["value"] >= 5)},
        "stocks above their 200-day average": {"60% or more": pick(has("breadth"), lambda e: e["breadth"] >= 60), "40 to 60%": pick(has("breadth"), lambda e: 40 <= e["breadth"] < 60),
                                                "under 40%": pick(has("breadth"), lambda e: e["breadth"] < 40)},
        "year": {y: pick(main, lambda e, y=y: e["date"][:4] == y) for y in years},
    }


def _file(setup: str) -> Path:
    return Path(__file__).resolve().parents[3] / "cache" / "setups" / f"history_{setup}.json"


def save(setup: str, tables: dict, events: list[dict], end: str) -> None:
    f = _file(setup)
    f.parent.mkdir(parents=True, exist_ok=True)
    part = f.with_suffix(".part")
    part.write_text(json.dumps({"setup": setup, "from": FIRST, "to": end, "computed_at": datetime.now(timezone.utc).isoformat(), "cost_pct": COST_PCT,
                                "stocks": len({e["stock_id"] for e in events if e["screen"]}), "groups": tables}))
    part.replace(f)


def saved(setup: str) -> dict | None:
    try:
        return json.loads(_file(setup).read_text())
    except (OSError, ValueError):
        return None


def main() -> None:
    from app.infrastructure.database.client import get_db
    chosen = [a for a in sys.argv[1:] if a in CHECKS] or list(CHECKS)
    db = get_db()
    try:
        bars = load(db, SINCE)
        days, rated = rs.ratings(rs.closes(db, date.fromisoformat(SINCE), last_day(db))) if any(CHECKS[k].rules.NEEDS_RS for k in chosen) else ([], {})
    finally:
        db.close()
    days, end, every = [str(d) for d in days], str(max(d["bar_date"].iloc[-1] for d in bars.values())), {}
    for setup in chosen:
        need = CHECKS[setup].rules.NEEDS_RS
        ev = run([(setup, sid, g, (days, [None if v != v else v for v in rated.get(sid, [])]) if need else None) for sid, g in bars.items() if len(g) >= qullamaggie.MIN_BARS + 2])
        tables = groups(ev, setup)
        every[setup] = {"groups": tables, "events": ev}
        for title, rows in tables.items():
            print(f"\n{setup}: {title}")
            for name, r in rows.items():
                print(f"  {name:26s} " + (" ".join(f"{k}={v}" for k, v in r.items()) if r["n"] else "none"))
        if "--save" in sys.argv and ev:
            save(setup, tables, ev, end)
    if "--json" in sys.argv:
        with open(sys.argv[sys.argv.index("--json") + 1], "w") as fh:
            json.dump(every, fh)


if __name__ == "__main__":
    main()
