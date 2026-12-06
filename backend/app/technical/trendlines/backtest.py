"""What past setups went on to do. Every stock is replayed bar by bar: each reading sees only
that bar and earlier, and a setup is recorded the first time a line reaches a status. Only
then does the code look forward, to score it.

    cd backend && .venv/bin/python -m app.technical.trendlines.backtest

Runs over every stock, not only today's Nifty 500, so stocks that fell out of the index
still count. Delisted stocks are missing. Nothing here was used to choose a threshold.
"""
from __future__ import annotations

import os
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, timezone

import numpy as np
from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert

from app.infrastructure.database.client import get_db
from app.infrastructure.database.models import TrendlineBaseline, TrendlineSignal
from app.prices.benchmarks import BROAD_MARKET
from app.technical.stages.runner import _daily
from app.technical.data.stored_bars import to_bars
from app.technical.trendlines import engine, settings

HORIZON = {"1W": 13, "1D": 60}      # bars judged after a setup: about three months
_STEP = {"1W": 1, "1D": 3}
_TRACKED = ("PRE_BREAKOUT", "DEVELOPING", "CONFIRMED")
_CHUNK = 1000


def _index_series(db) -> tuple[list[date], np.ndarray, np.ndarray]:
    rows = db.execute(text("select bar_date, close from index_bars_daily where index_name = :n order by bar_date"), {"n": BROAD_MARKET}).all()
    days, closes = [r[0] for r in rows], np.array([float(r[1]) for r in rows])
    return days, closes, np.array([closes[max(0, i - 199):i + 1].mean() if i >= 199 else np.nan for i in range(len(closes))])


def _on(days: list[date], when: date) -> int:
    """Position of the last index day on or before `when`."""
    lo, hi = 0, len(days) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if days[mid] <= when:
            lo = mid
        else:
            hi = mid - 1
    return lo


def outcome(b: engine.Bars, r: dict, e: int, tf: str, cfg: dict) -> dict:
    """What happened in the bars after `e`, measured against the line as it stood at `e`."""
    line, last = r["line"], min(e + HORIZON[tf], len(b) - 1)
    after = np.arange(e + 1, last + 1)
    value = lambda t: line["pa"] + line["slope"] * (t - line["a"])
    first, _ = engine.first_break(b, value, e + 1, last)
    failed = False
    if first is not None:
        check = np.arange(first + 1, min(first + cfg["failed_window"] + 1, last + 1))
        failed = bool(len(check) and (b.close[check] < value(check)).any())
    close = float(b.close[e])
    return {"broke_out": first is not None, "bars_to_break": first - e if first is not None else None, "failed": failed, "reached": e + HORIZON[tf] < len(b),
            "best_pct": round(float((b.high[after].max() / close - 1) * 100), 2) if len(after) else None, "worst_pct": round(float((b.low[after].min() / close - 1) * 100), 2) if len(after) else None,
            "return_pct": round(float((b.close[last] / close - 1) * 100), 2) if len(after) else None}


def replay(b: engine.Bars, tf: str, cfg: dict) -> list[dict]:
    """Every first arrival of a line at a tracked status."""
    out, seen, known = [], set(), engine.structure(b, cfg)
    for e in range(cfg["min_bars"], len(b), _STEP[tf]):
        r = engine.read(b, cfg, e, known)
        if r is None or r["status"] not in _TRACKED:
            continue
        key = (r["number"], r["status"])
        if key in seen:
            continue
        seen.add(key)
        score, _ = engine.pressure(r, None, settings.configs({k: float(v[0]) for k, v in settings.EDITABLE.items()})[1])
        out.append({"timeframe": tf, "status": r["status"], "detected_on": date.fromisoformat(r["as_of"]), "close": round(r["close"], 2), "resistance": round(r["resistance"], 2), "distance_pct": round(r["distance"], 2),
                    "quality": r["line"]["quality"]["score"], "pressure": score, "touches": len(r["line"]["touches"]), "dried_up": r["volume"]["dried"], "accumulating": r["accumulation"]["positive"],
                    "tightening": r["contraction"]["tightening"], "vcp": r["vcp"]["found"], **outcome(b, r, e, tf, cfg)})
    return out


def _stock(job: tuple) -> list[dict]:
    sid, bars, cfgs = job
    out = []
    for tf, cfg in cfgs.items():
        b = engine.from_ohlcv(to_bars(bars, tf))
        if len(b) >= cfg["min_bars"]:
            out += [{**row, "stock_id": sid} for row in replay(b, tf, cfg)]
    return out


def baseline(jobs: list[tuple], days: list[date], index: np.ndarray, average: np.ndarray, in_500: set[str]) -> list[dict]:
    """Every stock's return over the same 65 trading days, against the index, read every four weeks."""
    groups: dict[tuple[str, bool], list[float]] = {}
    closes = {sid: {b[0]: b[5] for b in bars} for sid, bars, _ in jobs}
    for i in range(199, len(days) - 65, 20):
        market = "RISING" if index[i] >= average[i] else "FALLING"
        move = index[i + 65] / index[i]
        for sid, by_day in closes.items():
            start, end = by_day.get(days[i]), by_day.get(days[i + 65])
            if start and end:
                excess = (end / start / move - 1) * 100
                groups.setdefault((market, False), []).append(excess)
                if sid in in_500:
                    groups.setdefault((market, True), []).append(excess)
    return [{"market": m, "nifty_500": n, "readings": len(v), "mean_excess": round(float(np.mean(v)), 2), "median_excess": round(float(np.median(v)), 2), "beat_share": round(float(np.mean(np.array(v) > 0) * 100), 1)}
            for (m, n), v in groups.items()]


def run(db, log=print) -> dict:
    cfgs, _ = settings.configs(settings.load(db))
    daily = _daily(db, [r[0] for r in db.execute(text("select id from stocks where is_active"))])
    days, index, average = _index_series(db)
    in_500 = {r[0] for r in db.execute(text("select stock_id from index_constituents where index_id = 'nifty-500' and effective_to is null"))}
    jobs = [(sid, [(d, float(o or c), float(h or c), float(l or c), float(c), float(a), float(v or 0)) for d, o, h, l, c, a, v in bars], cfgs) for sid, bars in daily.items() if len(bars) > 120]
    rows: list[dict] = []
    with ProcessPoolExecutor(max_workers=max(2, (os.cpu_count() or 4) - 2)) as pool:
        for i, found in enumerate(pool.map(_stock, jobs, chunksize=25), 1):
            rows += found
            if i % 500 == 0:
                log(f"  ...{i}/{len(jobs)} stocks, {len(rows)} setups")
    for row in rows:
        i = _on(days, row["detected_on"])
        row["market"] = "RISING" if not np.isnan(average[i]) and index[i] >= average[i] else "FALLING"
        row["nifty_500"] = row["stock_id"] in in_500
        bars_ahead = int(HORIZON[row["timeframe"]] * (5 if row["timeframe"] == "1W" else 1))
        later = min(i + bars_ahead, len(index) - 1)
        row["excess_pct"] = None if row["return_pct"] is None else round(((1 + row["return_pct"] / 100) / (index[later] / index[i]) - 1) * 100, 2)
    rows = [{k: v.item() if isinstance(v, np.generic) else v for k, v in row.items()} for row in rows]
    db.execute(text("delete from trendline_baseline"))
    db.execute(insert(TrendlineBaseline).values(baseline(jobs, days, index, average, in_500)))
    db.execute(text("delete from trendline_signals"))
    for start in range(0, len(rows), _CHUNK):
        db.execute(insert(TrendlineSignal).values(rows[start:start + _CHUNK]))
    db.commit()
    return {"stocks": len(jobs), "setups": len(rows), "run_at": datetime.now(timezone.utc).isoformat()}


def main() -> None:
    db = get_db()
    try:
        print("TRENDLINE BACKTEST:", run(db, log=lambda m: print(m, flush=True)), flush=True)
    finally:
        db.close()


if __name__ == "__main__":
    main()
