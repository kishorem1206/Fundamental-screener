"""How past breakouts of each setup went, failures included. It sets no rule and writes nothing to the database.

Every stock with prices is walked day by day with the screen's own code (broke_out), so a past day is read exactly as the
screen would have read it that evening. For each breakout:

  bought     at the breakout day's close (the daily bar cannot say when in the day the level broke)
  stopped    at the method's own stop; at the open when a later day opens below it
  sold       at the first close under the average the method follows (both are in history_methods.py). No part profits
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
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from app.jobs import progress
from app.technical.setups import around
from app.technical.setups.common import MIN_BARS, Series
from app.technical.setups.history_methods import CHECKS
from app.technical.setups.scan import last_day, load, to_series
from app.technical.setups.settings import COST_PCT, FORWARD

SINCE = "2019-06-01"           # the 200-day average needs a year before the first breakout counted
FIRST = "2020-06-01"
WARM = "2020-05-15"            # the market is also read for the evening before the first breakout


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
                    "back": bool((x.c[t + 1:t + 1 + how.settings.breakout_days] <= getattr(found, "floor", found.level)).any()),      # a method with a floor holds until that
                    "volume": float(x.v[t] / vol) if vol > 0 else None,
                    **{f"f{n}": float((x.c[t + n] / x.c[t] - 1) * 100) if t + n < len(x) else None for n in FORWARD}})
    return out


def _job(item: tuple[str, str, pd.DataFrame, dict | None]) -> tuple[list[dict], dict]:
    """One stock: its breakouts, and per day what the averages over all stocks need."""
    setup, sid, g, beside = item
    how = CHECKS[setup]
    x = to_series(g, beside)
    days = {}
    for t in range(min(MIN_BARS, len(x)), len(x)):
        if x.dates[t] < WARM:
            continue
        fwd = [float((x.c[t + n] / x.c[t] - 1) * 100) if t + n < len(x) and how.rules.eligible(x, t, how.settings) and x.c[t] > 0 else None for n in FORWARD]
        days[x.dates[t]] = (None if not np.isfinite(x.s200[t]) else bool(x.c[t] > x.s200[t]), *fwd)
    return [{**e, "stock_id": sid, "screen": not loose} for loose in (False, True) for e in replay(x, setup, loose)], days


def run(items: list[tuple[str, str, pd.DataFrame, dict | None]], workers: int = 6) -> list[dict]:
    """`items`: (method, stock_id, bars, what the method reads beside them) of every stock."""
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
        beside = around.past(db, SINCE, last_day(db), bars, frozenset().union(*(CHECKS[k].rules.NEEDS for k in chosen)))
    finally:
        db.close()
    end, every = str(max(d["bar_date"].iloc[-1] for d in bars.values())), {}
    for setup in progress.each(chosen, "methods"):
        need = CHECKS[setup].rules.NEEDS
        ev = run([(setup, sid, g, {k: v for k, v in beside(sid).items() if k in need}) for sid, g in bars.items() if len(g) >= MIN_BARS + 2])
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
