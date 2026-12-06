"""Rebuild the market structure tables from stored prices (nothing fetched). The whole history
is rebuilt each time, so a changed setting or a restated price leaves no stale row.

    cd backend && .venv/bin/python -m app.markets.structure.runner
"""
from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
import pandas as pd
from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert

from app.infrastructure.database.client import get_db
from app.infrastructure.database.models import MarketBreadth, MarketIndex, MarketReading, MarketRegime
from app.markets.structure import breadth, rs, settings, structure
from app.prices.benchmarks import BROAD_MARKET

_CHUNK = 2000
_TIMEFRAMES = ("1D", "1W", "1M")
_RISING_BARS = 5


def _num(v, places: int = 2):
    return None if v is None or v != v else round(float(v), places)


def bars(db, names: list[str]) -> dict[str, pd.DataFrame]:
    rows = pd.read_sql(text("select index_name, bar_date, high, low, close from index_bars_daily where index_name = any(:n) order by bar_date"), db.bind, params={"n": names})
    for c in ("high", "low", "close"):
        rows[c] = rows[c].astype(float)
    return {name: f.set_index("bar_date")[["high", "low", "close"]] for name, f in rows.groupby("index_name")}


def eligible(frames: dict[str, pd.DataFrame]) -> list[str]:
    return [n for n, f in frames.items() if len(f) >= settings.MIN_BARS]


def readings(name: str, frames: dict, benchmark: str, timeframe: str, states: dict, cfg: dict) -> list[dict]:
    """One index against one benchmark, on one timeframe, for every date with a reading."""
    close, base = frames[name]["close"], frames[benchmark]["close"]
    week = settings.MONTHLY_WINDOWS if timeframe == "1M" else (int(cfg["rs_window"]), int(cfg["momentum_window"]))
    rel = {k: rs.relative_return(close, base, n) for k, n in settings.PERIODS.items()}
    gone = {k: (close / close.shift(n) - 1) * 100 for k, n in settings.PERIODS.items()}
    i, b = rs.last_of_period(close, timeframe), rs.last_of_period(base, timeframe)
    frame = rs.ratio_and_momentum(i, b, *week).dropna() if name != benchmark else pd.DataFrame({"rs_ratio": 100.0, "rs_momentum": 100.0}, index=i.index)
    quadrants = pd.Series([rs.BENCHMARK if name == benchmark else rs.quadrant(a, m) for a, m in zip(frame["rs_ratio"], frame["rs_momentum"])], index=frame.index)
    kinds = structure.weakening_kinds(quadrants, int(cfg["new_weakening_bars"]))
    rising = (frame["rs_ratio"].diff(_RISING_BARS) > 0).to_numpy()
    state = states[name]
    rows = []
    for k, (day, row) in enumerate(frame.iterrows()):
        q = quadrants.iloc[k]
        price_state = state["price_state"].get(day)
        label, why = ("Benchmark", "The reference every other index is measured against.") if q == rs.BENCHMARK else structure.opportunity(q, price_state, row["rs_ratio"], bool(rising[k]), cfg)
        rows.append({"index_name": name, "benchmark": benchmark, "timeframe": timeframe, "bar_date": day, "close": _num(close.get(day)), "rs_ratio": _num(row["rs_ratio"]), "rs_momentum": _num(row["rs_momentum"]), "quadrant": q, "rank": None,
                     "rel_1m": _num(rel["1M"].get(day)), "rel_3m": _num(rel["3M"].get(day)), "rel_6m": _num(rel["6M"].get(day)), "rel_12m": _num(rel["12M"].get(day)), "abs_1m": _num(gone["1M"].get(day)), "abs_3m": _num(gone["3M"].get(day)),
                     "price_state": price_state, "opportunity": label, "weakening": kinds[k], "reason": f"{why} {state['state_reason'].get(day) or ''}".strip()})
    return rows


def ranked(rows: list[dict]) -> None:
    """Rank within each date by RS-Ratio, best first. The benchmark itself has no rank."""
    days: dict = {}
    for r in rows:
        if r["quadrant"] != rs.BENCHMARK:
            days.setdefault((r["benchmark"], r["timeframe"], r["bar_date"]), []).append(r)
    for group in days.values():
        for n, r in enumerate(sorted(group, key=lambda x: -x["rs_ratio"]), 1):
            r["rank"] = n


def regimes(frame: pd.DataFrame, table: pd.DataFrame, cfg: dict) -> list[dict]:
    """The market's condition for every day with both a trend and breadth, from the Nifty 500."""
    c = frame["close"]
    fast, slow = c.rolling(int(cfg["fast_ma"])).mean(), c.rolling(int(cfg["slow_ma"])).mean()
    n, days = int(cfg["slope_bars"]), int(cfg["highs_lows_bars"])
    every = table[table["universe"] == "all"].set_index("bar_date").sort_index()
    highs, lows = every["new_highs"].rolling(days).sum(), every["new_lows"].rolling(days).sum()
    rows = []
    for day, b in every.iterrows():
        if day not in c.index or np.isnan(slow.get(day, np.nan)) or b["above_200"] != b["above_200"] or highs[day] != highs[day]:
            continue
        at = c.index.get_loc(day)
        if at < n or np.isnan(slow.iloc[at - n]):
            continue
        price = {"close": float(c.iloc[at]), "fast": float(fast.iloc[at]), "slow": float(slow.iloc[at]), "fast_up": bool(fast.iloc[at] > fast.iloc[at - n]), "slow_up": bool(slow.iloc[at] > slow.iloc[at - n])}
        label, why = structure.condition(price, {"above_fast": float(b["above_50"]), "above_slow": float(b["above_200"]), "highs": int(highs[day]), "lows": int(lows[day])}, cfg)
        rows.append({"bar_date": day, "condition": label, "reasons": why})
    return rows


def _write(db, table, rows: list[dict]) -> None:
    for start in range(0, len(rows), _CHUNK):
        db.execute(insert(table).values(rows[start:start + _CHUNK]))


def run(db, log=print) -> dict:
    cfg = settings.load(db)
    wanted = [m for m in db.query(MarketIndex).filter(MarketIndex.enabled.is_(True))]
    names = sorted({m.index_name for m in wanted} | set(settings.BENCHMARKS))
    frames = bars(db, names)
    usable = eligible(frames)
    states = {n: structure.states(frames[n], cfg) for n in usable}
    rows: list[dict] = []
    for benchmark in settings.BENCHMARKS:
        for timeframe in _TIMEFRAMES:
            for name in usable:
                rows += readings(name, frames, benchmark, timeframe, states, cfg)
    ranked(rows)
    members: dict[str, list[str]] = {}
    for index_id, stock_id in db.execute(text("select index_id, stock_id from index_constituents where effective_to is null")):
        members.setdefault(index_id, []).append(stock_id)
    calendar = sorted(frames[settings.BENCHMARKS[0]].index)
    table = breadth.build(db, calendar, {"all": None, **members})
    now = datetime.now(timezone.utc)
    breadth_rows = [{**r, "computed_at": now} for r in table.astype(object).where(table.notna(), None).to_dict("records")]
    regime_rows = regimes(frames[BROAD_MARKET], table, cfg)
    for name in ("market_index_daily", "market_breadth_daily", "market_regime_daily"):
        db.execute(text(f"delete from {name}"))
    _write(db, MarketReading, [{**r, "computed_at": now} for r in rows])
    _write(db, MarketBreadth, breadth_rows)
    _write(db, MarketRegime, regime_rows)
    db.commit()
    last = regime_rows[-1] if regime_rows else {}
    return {"indices": len(usable), "left_out": sorted(set(names) - set(usable)), "readings": len(rows), "breadth_rows": len(breadth_rows), "as_of": calendar[-1].isoformat(), "condition": last.get("condition")}


def main() -> None:
    db = get_db()
    try:
        print("MARKET:", run(db, log=lambda m: print(m, flush=True)), flush=True)
    finally:
        db.close()


if __name__ == "__main__":
    main()
