"""How past Qullamaggie breakouts went, failures included. It sets no rule and writes nothing to the database.

Every stock with prices is walked day by day with the screen's own code (qullamaggie.broke_out), so a past day is read
exactly as the screen would have read it that evening. For each breakout:

  bought     at the breakout day's close (the daily bar cannot say when in the day the level broke)
  stopped    at the breakout day's low, or at the open when a later day opens below it
  sold       at the first close under the 20-day exponential average (the 10-day one when the stock's average daily range
             is 10% or more), as the article's study does; it takes no part profits
  counted    after COST_PCT for costs. Breakouts still open at the end are valued at the last close and flagged

"Against others" is the plain 20- and 60-session change from the breakout's close, less the average change over the same
sessions of every stock liquid enough for the screen that day. It needs no index: ours begins only in September 2023.
Market direction is the share of all stocks above their 200-day average that evening.

A stock is read from its last unexplained price break on (app/prices/breaks.py), so no trade runs across one.

What it cannot see: delisted stocks are missing, so results are somewhat flattering; a stop is assumed to fill at its
price unless the day opens below it; lower-circuit days, when nothing could be sold, are not modelled.

    cd backend && .venv/bin/python -m app.technical.setups.history [--save] [--json out.json]

`--save` keeps the tables for the page's "How it works" (weekly job).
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

from app.technical.setups.common import MIN_BARS, Series
from app.technical.setups.qullamaggie import broke_out, eligible, read, signs
from app.technical.setups.scan import load, to_series
from app.technical.setups.settings import COST_PCT, FAST_ADR_PCT, FORWARD, Qullamaggie

SINCE = "2019-06-01"           # the 200-day average needs a year before the first breakout counted
FIRST = "2020-06-01"
WARM = "2020-05-15"            # the market is also read for the evening before the first breakout
STRICT = Qullamaggie()
LOOSE = STRICT.with_(min_signs=0, min_base=STRICT.short_base)   # with the breakouts that miss the tightness checks, to see whether they help


def trade(x: Series, t: int) -> dict:
    """The breakout of session `t`, bought at its close and followed to its exit."""
    buy, stop = float(x.c[t]), float(x.l[t])
    avg = x.e10 if x.adr[t - 1] >= FAST_ADR_PCT else x.e20
    how, sold, end = "open", float(x.c[-1]), len(x) - 1
    for j in range(t + 1, len(x)):
        if x.l[j] <= stop:
            how, sold, end = "stop", min(float(x.o[j]), stop), j
            break
        if x.c[j] < avg[j]:
            how, sold, end = "average", float(x.c[j]), j
            break
    return {"exit": how, "days": end - t, "result": (sold / buy - 1) * 100 - COST_PCT, "risk": (buy - stop) / buy * 100, "last": end}


def replay(x: Series, s: Qullamaggie = STRICT, first: str = FIRST) -> list[dict]:
    """Every breakout of one stock. A second one while the first is still held is not a new trade."""
    out, held_to = [], -1
    for t in range(MIN_BARS, len(x) - 1):                       # the last session has nothing after it
        if t <= held_to or x.dates[t] < first or not eligible(x, t - 1, s):
            continue
        b = broke_out(x, t, s)
        if b is None:
            continue
        r = trade(x, t)
        held_to = r.pop("last")
        g = signs(b, STRICT)
        vol = x.v50[t - 1]
        out.append({"date": x.dates[t], **r, "signs": sum(g.values()), **g, "move": b.move_pct, "sessions": b.sessions, "score": (read(x, s, t - 1) or {}).get("score") if s is STRICT else None, "adr": float(x.adr[t - 1]),
                    "near": (b.level / x.c[t - 1] - 1) * 100, "volume": float(x.v[t] / vol) if vol > 0 else None,
                    **{f"f{n}": float((x.c[t + n] / x.c[t] - 1) * 100) if t + n < len(x) else None for n in FORWARD}})
    return out


def _job(item: tuple[str, pd.DataFrame]) -> tuple[list[dict], dict]:
    """One stock: its breakouts, and per day what the averages over all stocks need."""
    sid, g = item
    if len(g) < MIN_BARS + 2:
        return [], {}
    x = to_series(g)
    days = {}
    for t in range(MIN_BARS, len(x)):
        if x.dates[t] < WARM:
            continue
        fwd = [float((x.c[t + n] / x.c[t] - 1) * 100) if t + n < len(x) and eligible(x, t, STRICT) and x.c[t] > 0 else None for n in FORWARD]
        days[x.dates[t]] = (None if not np.isfinite(x.s200[t]) else bool(x.c[t] > x.s200[t]), *fwd)
    return [{**e, "stock_id": sid, "screen": name == "screen"} for name, s in (("screen", STRICT), ("loose", LOOSE)) for e in replay(x, s)], days


def run(items: list[tuple[str, pd.DataFrame]], workers: int = 6) -> list[dict]:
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
           "risk": float(np.median([e["risk"] for e in ev])), "still_open": sum(e["exit"] == "open" for e in ev)}
    for k in FORWARD:
        x = np.array([e[f"x{k}"] for e in ev if e.get(f"x{k}") is not None])
        out[f"against_{k}"], out[f"against_{k}_middle"] = (x.mean(), float(np.median(x))) if len(x) else (None, None)
    return {k: round(float(v), 2) if isinstance(v, (float, np.floating)) else v for k, v in out.items()}


def groups(ev: list[dict]) -> dict[str, dict[str, dict]]:
    """The screen's own breakouts, then what each condition did to them. The tightness signs are compared on the loose
    set, which holds breakouts with too few of them as well."""
    main, loose = [e for e in ev if e["screen"]], [e for e in ev if not e["screen"]]
    pick = lambda rows, f: summary([e for e in rows if f(e)])
    has = lambda k: [e for e in main if e.get(k) is not None]
    years = sorted({e["date"][:4] for e in main})
    return {
        "all": {"the screen's breakouts": summary(main)},
        "tightness signs": {f"{k} of 3": pick(loose, lambda e, k=k: e["signs"] == k) for k in range(4)},
        "volume on the day": {"1.5 times or more": pick(has("volume"), lambda e: e["volume"] >= 1.5), "less": pick(has("volume"), lambda e: e["volume"] < 1.5)},
        "stocks above their 200-day average": {"60% or more": pick(has("breadth"), lambda e: e["breadth"] >= 60), "40 to 60%": pick(has("breadth"), lambda e: 40 <= e["breadth"] < 60),
                                                "under 40%": pick(has("breadth"), lambda e: e["breadth"] < 40)},
        "average daily range": {"3 to 4%": pick(main, lambda e: e["adr"] < 4), "4 to 5%": pick(main, lambda e: 4 <= e["adr"] < 5), "5% or more": pick(main, lambda e: e["adr"] >= 5)},
        "score the evening before": {"80 or more": pick(has("score"), lambda e: e["score"] >= 80), "70 to 80": pick(has("score"), lambda e: 70 <= e["score"] < 80), "under 70": pick(has("score"), lambda e: e["score"] < 70)},
        "length of the rest": {"5 to 9 sessions, very tight": pick(main, lambda e: e["sessions"] < 10), "10 to 20": pick(main, lambda e: 10 <= e["sessions"] <= 20), "over 20": pick(main, lambda e: e["sessions"] > 20)},
        "stop": {"within one daily range": pick(main, lambda e: e["risk"] <= e["adr"]), "wider": pick(main, lambda e: e["risk"] > e["adr"])},
        "the evening before": {"within 4% of the level": pick(main, lambda e: e["near"] <= 4), "further away": pick(main, lambda e: e["near"] > 4)},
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
    db = get_db()
    try:
        items = list(load(db, SINCE).items())
    finally:
        db.close()
    ev = run(items)
    g = groups(ev)
    for title, rows in g.items():
        print(f"\n{title}")
        for name, r in rows.items():
            print(f"  {name:26s} " + (" ".join(f"{k}={v}" for k, v in r.items()) if r["n"] else "none"))
    if "--save" in sys.argv and ev:
        save("qullamaggie", g, ev, str(max(d["bar_date"].iloc[-1] for _, d in items)))
    if "--json" in sys.argv:
        with open(sys.argv[sys.argv.index("--json") + 1], "w") as fh:
            json.dump({"groups": g, "events": ev}, fh)


if __name__ == "__main__":
    main()
