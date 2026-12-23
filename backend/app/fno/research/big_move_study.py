"""Test the big-move signal (analysis/bigmove.py) and six changes to it on NIFTY and ten stocks.

    python -m app.fno.research.big_move_study dev     # first nine months only
    python -m app.fno.research.big_move_study final   # freezes the rules, then opens the last three months

`dev` deletes the held-back months from memory before anything is calculated. `final` runs only
on the exact code `dev` last ran, and refuses to open the held-back months a second time with
different code.

What counts as an edge, decided before the first run: after costs, the 95% range of the average
trade is above zero in the first nine months, and the average is above zero again in the three
months held back.

The stocks are the ten with the most option trading by value on 19 and 22 December 2025, the
last two sessions before the test year, so nothing later influenced the choice.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime
from pathlib import Path

import numpy as np

from ..analysis import bigmove
from ..analysis.bigmove import FLAT, Costs, Market, Trade
from ..analysis.pricing import IST
from ..config import AppConfig
from ..marketdata import candles
from ..marketdata.candles import DAY, CandleStore, ist_minute, when_of

STOCKS = ("SHRIRAMFIN", "MCX", "INFY", "DIXON", "RELIANCE", "TATAELXSI", "BHARTIARTL", "CHOLAFIN", "INDIGO", "BSE")
HELD_FROM, HELD_TO = date(2026, 9, 23), date(2026, 12, 22)
CHECK_DAY = date(2026, 12, 23)
WARM_UP = 5  # sessions at the start used only to fill the indicators
DRAWS = 5000

# id, name, what it does. "stocks" and "shorts" mark where a test applies.
TESTS = [
    ("base", "Base rules", "5-minute squeeze breakout, long and short"),
    ("three", "1. 3m trigger", "Base rules on 3m candles, with the last closed 5m MACD agreeing"),
    ("top_down", "2. Top-down, full", "1h and 30m bias, 15m and 10m confirm, 5m or 3m trigger, 2m and 1m entry"),
    ("bias", "2a. Bias only", "Base plus 1h and 30m closes beyond their middle bands"),
    ("confirm", "2b. Bias and confirm", "2a plus 15m and 10m MACD agreeing"),
    ("trigger", "2c. Bias, confirm, 5m or 3m", "2b with either trigger, entered at the signal close"),
    ("div_filter", "3a. Divergence filter", "Skip a signal when the last two swings diverge against it"),
    ("div_only", "3b. Divergence only", "Divergence, then a close beyond the previous swing. No other entry rule"),
    ("target", "4. 2x ATR target", "Base, but take profit at 2x ATR if it comes before the usual exits"),
    ("target_only", "4a. Target, no middle band", "Exit only at 2x ATR, the stop or 15:15"),
    ("free_shorts", "5. Shorts without RSI", "Base, but shorts don't need RSI below 40"),
    ("longs", "Base, longs only", ""),
    ("shorts", "Base, shorts only", ""),
    ("free_shorts_only", "5a. Shorts only, without RSI", ""),
    ("volume", "6. Volume filter", "Signal candle volume at least 1.5x the average of the 20 before it"),
]


def day_number(d: date) -> int:
    return (d - date(1970, 1, 1)).days


def costs() -> Costs:
    market = AppConfig().market
    return Costs(lot=lambda d: market.lot_size("NIFTY", d))


def every_test(m: Market, cost: Costs) -> dict[str, list[Trade]]:
    base = m.base()
    out = {
        "base": m.trades(base, cost),
        "three": m.trades(m.three_minute(), cost),
        "top_down": m.trades(m.top_down(), cost),
        "bias": m.trades(m.top_down(confirm=False, three=False, timed=False), cost),
        "confirm": m.trades(m.top_down(three=False, timed=False), cost),
        "trigger": m.trades(m.top_down(timed=False), cost),
        "div_filter": m.trades(m.without_opposing_divergence(), cost),
        "div_only": m.trades(m.divergence_only(), cost),
        "target": m.trades(base, cost, target=2.0),
        "target_only": m.trades(base, cost, target=2.0, band_exit=False),
        "free_shorts": m.trades(m.base(without={-1: ("rsi",)}), cost),
        "longs": m.trades(m.base(sides=(1,)), cost),
        "shorts": m.trades(m.base(sides=(-1,)), cost),
        "free_shorts_only": m.trades(m.base(sides=(-1,), without={-1: ("rsi",)}), cost),
    }
    if m.symbol != "NIFTY":
        out["volume"] = m.trades(m.busy(), cost)
    return out


def one_symbol(folder: Path, symbol: str, held: bool) -> dict:
    """Every test on one symbol. Each trade comes with how often ordinary candles make the same move."""
    one = CandleStore(folder).load(symbol)
    if one is None:
        raise SystemExit(f"There are no candles for {symbol} in {folder}.")
    one = one.where(one.start // DAY < day_number(HELD_FROM if not held else CHECK_DAY))
    days = np.unique(one.start // DAY)
    first = day_number(HELD_FROM) if held else int(days[WARM_UP])
    m = Market(symbol, one)
    steps = {"three": (3,), "top_down": (3, 5), "trigger": (3, 5)}
    usual = {step: m.usual_reach(step) for step in (3, 5)}
    out = {}
    for name, trades in every_test(m, costs()).items():
        out[name] = []
        for t in trades:
            if t.entry_minute // DAY >= first:
                # A top-down trade may come from either candle size; ordinary candles are averaged over both.
                rates = [usual[s](t) for s in steps.get(name, (5,))]
                out[name].append((t, float(np.mean(rates))))
    return {"symbol": symbol, "days": [str(candles.day_of(int(d) * DAY)) for d in days if d >= first], "tests": out}


def _by_day(values: np.ndarray, days: np.ndarray, every: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    at = np.searchsorted(every, days)
    return np.bincount(at, values, len(every)), np.bincount(at, minlength=len(every))


def _range(sums: np.ndarray, counts: np.ndarray, pick: np.ndarray, less: tuple | None = None) -> list[float]:
    """95% range of an average, or of its gap to another average, resampling whole days."""
    with np.errstate(invalid="ignore", divide="ignore"):
        mean = sums[pick].sum(1) / counts[pick].sum(1)
        if less:
            mean = mean - less[0][pick].sum(1) / less[1][pick].sum(1)
    return [float(x) for x in np.nanpercentile(mean, [2.5, 97.5])]


def summarise(rows: list[tuple[Trade, float]], base: list[tuple[Trade, float]], days: list[str], index: bool) -> dict:
    """NIFTY is measured in points, stocks in percent of the money in the trade, so they can be added up."""
    if not rows:
        return {"n": 0}
    unit = (lambda t, x: x) if index else (lambda t, x: 100 * x / t.entry)
    every = np.array([day_number(date.fromisoformat(d)) for d in days])
    pick = np.random.default_rng(20261223).integers(0, len(every), (DRAWS, len(every)))
    rows = sorted(rows, key=lambda r: (r[0].exit_minute, r[0].symbol))
    trades = [t for t, _ in rows]
    net = np.array([unit(t, t.net) for t in trades])
    gross = np.array([unit(t, t.gross) for t in trades])
    on = np.array([t.entry_minute // DAY for t in trades])
    curve = np.concatenate([[0.0], np.cumsum(net)])
    hit, usual = np.array([t.big_move for t in trades], dtype=float), np.array([u for _, u in rows])
    sums, counts = _by_day(net, on, every)
    base_net = np.array([unit(t, t.net) for t, _ in base])
    against = _by_day(base_net, np.array([t.entry_minute // DAY for t, _ in base]), every)
    lost = -net[net < 0].sum()
    return {
        "n": len(rows), "win_rate": float((net > 0).mean()), "net": float(net.sum()), "mean": float(net.mean()),
        "range": _range(sums, counts, pick), "before_costs": float(gross.mean()), "before_costs_range": _range(*_by_day(gross, on, every), pick),
        "cost": float(np.mean([unit(t, t.cost) for t in trades])),
        "profit_factor": float(net[net > 0].sum() / lost) if lost else None,
        "drawdown": float((np.maximum.accumulate(curve) - curve).max()),
        "false": float(np.mean([t.best < 1 for t in trades])),
        "reach": float(hit.mean()), "wrong_way": float(np.mean([t.wrong_way for t in trades])), "usual": float(usual.mean()),
        "reach_gap": _range(*_by_day(hit - usual, on, every), pick),
        "against_base": float(net.mean() - base_net.mean()), "against_base_range": _range(sums, counts, pick, against),
        "reasons": {r: float(np.mean([t.reason == r for t in trades])) for r in sorted({t.reason for t in trades})},
        "minutes": float(np.mean([t.exit_minute - t.entry_minute for t in trades])),
    }


def period(folder: Path, held: bool) -> dict:
    symbols = ("NIFTY", *STOCKS)
    with ProcessPoolExecutor(min(len(symbols), max(1, (os.cpu_count() or 2) - 2))) as pool:
        done = list(pool.map(one_symbol, [folder] * len(symbols), symbols, [held] * len(symbols)))
    nifty, stocks = done[0], done[1:]
    days = sorted({d for s in stocks for d in s["days"]})
    pooled: dict[str, list] = defaultdict(list)
    for s in stocks:
        for name, rows in s["tests"].items():
            pooled[name] += rows
    return {
        "nifty_days": nifty["days"], "stock_days": days,
        "NIFTY": {k: summarise(v, nifty["tests"]["base"], nifty["days"], True) for k, v in nifty["tests"].items()},
        "stocks": {k: summarise(v, pooled["base"], days, False) for k, v in pooled.items()},
        "by_stock": {s["symbol"]: summarise(s["tests"]["base"], s["tests"]["base"], s["days"], False) for s in stocks},
        "trades": {s["symbol"]: [trade_json(t) for t, _ in s["tests"]["base"]] for s in done},
    }


def trade_json(t: Trade) -> dict:
    return {"symbol": t.symbol, "side": t.side, "in": when_of(t.entry_minute).isoformat(), "out": when_of(t.exit_minute).isoformat(),
            "entry": round(t.entry, 2), "exit": round(t.exit, 2), "stop": round(t.stop, 2), "atr": round(t.atr, 2), "reason": t.reason,
            "best": round(t.best, 2), "big_move": t.big_move, "net": round(t.net, 2), "net_pct": round(100 * t.net_pct, 3)}


def check_cases(folder: Path) -> dict:
    """23 December, which is in neither period: every candle from 11:20 to 12:40 that broke a band."""
    m = Market("NIFTY", CandleStore(folder).load("NIFTY"))
    f, start = m.frame(5), ist_minute(datetime(2026, 12, 23, tzinfo=IST))
    conditions = {side: f.conditions(side) for side in (1, -1)}
    near = [i for i in range(len(f)) if start + 11 * 60 + 20 <= f.end[i] <= start + 12 * 60 + 40]
    rows = [{"closed": when_of(f.end[i]).strftime("%H:%M"), "close": float(f.close[i]), "side": side, "rsi": round(float(f.rsi[i]), 1),
             "met": [k for k, v in conditions[side].items() if v[i]], "missed": [k for k, v in conditions[side].items() if not v[i]]}
            for i in near for side in (1, -1) if conditions[side]["band"][i]]
    today = [trade_json(t) for t in m.trades(m.base(), costs()) if t.entry_minute // DAY == day_number(CHECK_DAY)]
    three = [trade_json(t) for t in m.trades(m.three_minute(), costs()) if t.entry_minute // DAY == day_number(CHECK_DAY)]
    return {"until": when_of(int(m.one.start[-1]) + 1).isoformat(), "breaks": rows, "trades": today, "three_minute_trades": three}


def earlier_test(folder: Path) -> dict:
    """The user's own test: 60 days, no entry window. Theirs: 58 trades, 29% winners, -494 points."""
    one = CandleStore(folder).load("NIFTY")
    m = Market("NIFTY", one.where(one.start // DAY < day_number(CHECK_DAY)))
    trades = [t for t in m.trades([s for s in m.base(any_time=True) if s.minute % DAY < FLAT], costs())
              if t.entry_minute // DAY >= day_number(date(2026, 10, 24))]
    return {"n": len(trades), "points_before_costs": sum(t.gross for t in trades), "points": sum(t.net for t in trades),
            "win_rate": float(np.mean([t.gross > 0 for t in trades]))}


def code_print() -> str:
    """Changes whenever the rules, the costs or this test change."""
    return hashlib.sha256(b"".join(Path(f).read_bytes() for f in (bigmove.__file__, candles.__file__, __file__))).hexdigest()[:16]


def main() -> None:
    stage = sys.argv[1] if len(sys.argv) > 1 else "dev"
    if stage not in ("dev", "final"):
        raise SystemExit("Say dev or final.")
    root = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("data")
    folder, out = root / "intraday", root / "study"
    dev_file, final_file = out / "big_move_dev.json", out / "big_move.json"
    out.mkdir(parents=True, exist_ok=True)
    now = datetime.now(IST).isoformat(timespec="seconds")
    if stage == "dev":
        result = {"code": code_print(), "run_at": now, "dev": period(folder, held=False), "check": check_cases(folder)}
        dev_file.write_text(json.dumps(result))
    else:
        dev = json.loads(dev_file.read_text())
        if dev["code"] != code_print():
            raise SystemExit("The code changed since the last dev run. Run dev again before opening the held-back months.")
        if final_file.exists() and json.loads(final_file.read_text())["code"] != code_print():
            raise SystemExit("The held-back months were already opened with other rules, so they can't test these.")
        result = {**dev, "frozen_at": dev["run_at"], "run_at": now, "held": period(folder, held=True), "earlier": earlier_test(folder),
                  "names": [{"id": i, "name": n, "note": d} for i, n, d in TESTS], "stocks": STOCKS}
        final_file.write_text(json.dumps(result))
    show(result, "held" if stage == "final" else "dev")


def show(result: dict, part: str) -> None:
    p = result[part]
    for group, unit in (("NIFTY", "pts"), ("stocks", "%")):
        d = p["nifty_days" if group == "NIFTY" else "stock_days"]
        print(f"\n{group}: {len(d)} days, {d[0]} to {d[-1]}, {unit} per trade")
        print(f"{'':30s}{'n':>5s} {'win':>4s} {'net':>8s} {'mean':>7s} {'95% range':>17s} {'gross':>7s} {'PF':>5s} {'maxDD':>7s} {'false':>5s} {'2ATR':>5s} {'usual':>5s} {'gap range':>13s}  vs base")
        for i, name, _ in TESTS:
            s = p[group].get(i)
            if s and s["n"]:
                print(f"{name:30s}{s['n']:5d} {s['win_rate']:4.0%} {s['net']:8.1f} {s['mean']:7.3f} [{s['range'][0]:7.3f},{s['range'][1]:7.3f}] {s['before_costs']:7.3f} "
                      f"{s['profit_factor'] or 0:5.2f} {s['drawdown']:7.1f} {s['false']:5.0%} {s['reach']:5.0%} {s['usual']:5.0%} [{s['reach_gap'][0]:+.0%},{s['reach_gap'][1]:+.0%}]"
                      f"  {s['against_base']:+.3f} [{s['against_base_range'][0]:+.3f},{s['against_base_range'][1]:+.3f}]")


if __name__ == "__main__":
    main()
