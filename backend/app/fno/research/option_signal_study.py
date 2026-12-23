"""Do Bollinger-squeeze breakouts on NIFTY pay an option *buyer*?

Same entries as an index-point test, but P&L is measured on a modelled at-the-money
weekly option, after decay, slippage and charges, and compared with random entries
matched on time of day, direction and days to expiry.

Rules (fixed before any P&L was looked at):
  squeeze   Bollinger(20,2) width on the previous bar in the lowest 20% of the
            100 bars before it
  entry     close outside the band, RSI(14) > 60 (long) or < 40 (short); fill at the
            next 5-minute open, 09:30-14:25 IST, at most one signal per hour
  option    nearest-50 strike, next weekly expiry (same day on expiry day), IV from
            India VIX (see option_model_check), 1 point slippage per side, all charges
  exit      35% of premium lost, or index moves 2 x ATR(14) in favour, or 60 minutes

Within a 5-minute bar the stop is always assumed to be hit before the target.

One variation was added after the first results were seen: holding until the close
crosses back over the middle band (the original index test's exit). It keeps the stop
but has no target or time limit. Treat it as a lead to check, not a finding.

Run: python -m app.fno.research.option_signal_study data/market data/study
"""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, replace
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np

from ..analysis.pricing import price, years_to_expiry
from ..calendar import next_weekly_expiry
from ..config import AppConfig
from ..costs import Fill, fill_costs
from ..instruments import Side
from .option_model_check import IV_TO_VIX, Bar, TradingClock, load_bars

RATE = 0.065
FIRST_ENTRY, LAST_ENTRY = 9 * 60 + 30, 14 * 60 + 25
FULL_DAY_BARS = 70  # skips the one-hour Muhurat session
SIGNAL_GAP_MINUTES = 60
TIMEFRAMES = (5, 15)
KEEP = ("n", "net_mean", "ci_low", "ci_high", "random_mean", "p_value")


@dataclass(frozen=True)
class SignalRule:
    squeeze_pct: float = 20.0
    rsi_long: float = 60.0  # short uses 100 - this; 50 means "no real RSI filter"


@dataclass(frozen=True)
class ExitRule:
    stop: float = 0.35
    target_atr: float = 2.0
    minutes: int = 60
    clock: str = "blend"
    iv_scale: float = IV_TO_VIX
    slippage: float = 1.0
    middle_band: int = 0  # signal timeframe in minutes; 0 uses the target and time exits


@dataclass(frozen=True)
class Signal:
    entry: int  # index into the 5-minute bars
    direction: int  # +1 buys a call, -1 buys a put
    atr: float
    trend_agrees: bool


@dataclass(frozen=True)
class Trade:
    net: float  # premium points per share after slippage and charges
    gross: float  # premium points before slippage and charges
    premium: float  # paid at entry, including slippage
    reason: str
    minutes: int
    costs: float  # charges only, points per share


# ---------- indicators (each value at i uses bars 0..i only) ----------

def resample(bars: list[Bar], minutes: int) -> list[Bar]:
    """Aggregate 5-minute bars into buckets anchored to the 09:15 open."""
    out: list[Bar] = []
    for b in bars:
        since = b.ts.hour * 60 + b.ts.minute - 555
        start = b.ts - timedelta(minutes=since % minutes)
        if out and out[-1].ts == start:
            p = out[-1]
            out[-1] = Bar(start, p.open, max(p.high, b.high), min(p.low, b.low), b.close)
        else:
            out.append(Bar(start, b.open, b.high, b.low, b.close))
    return out


def bollinger(close: np.ndarray, n: int = 20, k: float = 2.0):
    mid, sd = np.full(len(close), np.nan), np.full(len(close), np.nan)
    windows = np.lib.stride_tricks.sliding_window_view(close, n)
    mid[n - 1:], sd[n - 1:] = windows.mean(axis=1), windows.std(axis=1)
    return mid, mid + k * sd, mid - k * sd


def _wilder(x: np.ndarray, n: int) -> np.ndarray:
    out = np.full(len(x), np.nan)
    out[n] = x[1:n + 1].mean()
    for i in range(n + 1, len(x)):
        out[i] = (out[i - 1] * (n - 1) + x[i]) / n
    return out


def rsi(close: np.ndarray, n: int = 14) -> np.ndarray:
    d = np.diff(close, prepend=close[0])
    up, dn = _wilder(np.maximum(d, 0), n), _wilder(np.maximum(-d, 0), n)
    total = up + dn
    return np.where(total > 0, 100 * up / np.where(total > 0, total, 1), 50.0)


def atr(bars: list[Bar], n: int = 14) -> np.ndarray:
    prev = [bars[0].close] + [b.close for b in bars[:-1]]
    tr = np.array([max(b.high, p) - min(b.low, p) for b, p in zip(bars, prev)])
    return _wilder(tr, n)


# ---------- the study ----------

class Study:
    def __init__(self, bars: list[Bar], vix: dict[datetime, float]) -> None:
        self.bars = bars
        self.at = {b.ts: i for i, b in enumerate(bars)}
        self.vix = [vix[b.ts] / 100 for b in bars]
        by_day: dict[date, list[int]] = defaultdict(list)
        for i, b in enumerate(bars):
            by_day[b.ts.date()].append(i)
        self.day_end = {d: ix[-1] for d, ix in by_day.items()}
        self.full_days = {d for d, ix in by_day.items() if len(ix) >= FULL_DAY_BARS}
        days = sorted(by_day)
        first, last = days[0], days[-1]
        self.holidays = frozenset(
            first + timedelta(k) for k in range((last - first).days + 1)
            if (first + timedelta(k)).weekday() < 5 and first + timedelta(k) not in by_day)
        self.expiry = {d: next_weekly_expiry("NIFTY", d, self.holidays) for d in days}
        self.clock = TradingClock(days, max(self.expiry.values()))
        self.config = AppConfig()
        self._trend = {m: self._trend_series(m) for m in (30, 60)}
        self._band_side = {m: self._band_sides(m) for m in (5, 15)}

    def _band_sides(self, minutes: int) -> np.ndarray:
        """For each 5-minute bar that completes a `minutes` bar: side of the middle band."""
        tf = resample(self.bars, minutes)
        close = np.array([b.close for b in tf])
        side = np.sign(close - bollinger(close)[0])
        out = np.full(len(self.bars), np.nan)
        for b, v in zip(tf, side):
            end = self.at.get(b.ts + timedelta(minutes=minutes - 5))
            if end is not None:
                out[end] = v
        return out

    def _trend_series(self, minutes: int):
        hb = resample(self.bars, minutes)
        close = np.array([b.close for b in hb])
        mid, _, _ = bollinger(close)
        ends = [min(b.ts + timedelta(minutes=minutes), b.ts.replace(hour=15, minute=30)) for b in hb]
        return ends, np.sign(close - mid)

    def trend(self, minutes: int, when: datetime) -> float:
        """Side of the 20-bar mean on the last `minutes` bar already finished at `when`."""
        from bisect import bisect_right

        ends, side = self._trend[minutes]
        k = bisect_right(ends, when) - 1
        return float(side[k]) if k >= 0 and not np.isnan(side[k]) else 0.0

    def tradable(self, i: int) -> bool:
        ts = self.bars[i].ts
        return FIRST_ENTRY <= ts.hour * 60 + ts.minute <= LAST_ENTRY and ts.date() in self.full_days

    def signals(self, minutes: int, rule: SignalRule = SignalRule()) -> list[Signal]:
        tf = self.bars if minutes == 5 else resample(self.bars, minutes)
        close = np.array([b.close for b in tf])
        mid, up, lo = bollinger(close)
        width, strength, ranges = (up - lo) / mid, rsi(close), atr(tf)
        out: list[Signal] = []
        last: datetime | None = None
        for i in range(125, len(tf)):
            past = width[i - 101:i - 1]
            if np.isnan(past).any() or width[i - 1] > np.percentile(past, rule.squeeze_pct):
                continue
            if close[i] > up[i] and strength[i] > rule.rsi_long:
                side = 1
            elif close[i] < lo[i] and strength[i] < 100 - rule.rsi_long:
                side = -1
            else:
                continue
            when = tf[i].ts + timedelta(minutes=minutes)
            entry = self.at.get(when)
            if entry is None or not self.tradable(entry):
                continue
            if last and when - last < timedelta(minutes=SIGNAL_GAP_MINUTES):
                continue
            last = when
            agrees = self.trend(30, when) == side and self.trend(60, when) == side
            out.append(Signal(entry, side, float(ranges[i]), agrees))
        return out

    def _premium(self, right: str, spot: float, strike: float, when: datetime, iv: float,
                 expiry: date, clock: str) -> float:
        fwd = spot * math.exp(RATE * years_to_expiry(when, expiry))
        return price(right, fwd, strike, self.clock.years(when, expiry, clock), iv, RATE)

    def trade(self, entry: int, direction: int, atr_points: float, rule: ExitRule) -> Trade:
        first = self.bars[entry]
        day = first.ts.date()
        right = "CE" if direction > 0 else "PE"
        strike = round(first.open / 50) * 50
        expiry = self.expiry[day]
        iv = rule.iv_scale * self.vix[entry - 1]
        mark = self._premium(right, first.open, strike, first.ts, iv, expiry, rule.clock)
        paid = mark + rule.slippage
        stop = paid * (1 - rule.stop)
        target = first.open + direction * rule.target_atr * atr_points
        last = self.day_end[day] if rule.middle_band else min(entry + rule.minutes // 5 - 1, self.day_end[day])

        exit_mark, reason = mark, "time"
        for j in range(entry, last + 1):
            b = self.bars[j]
            end = b.ts + timedelta(minutes=5)
            iv = rule.iv_scale * self.vix[j]
            worst, best = (b.low, b.high) if direction > 0 else (b.high, b.low)
            if self._premium(right, worst, strike, end, iv, expiry, rule.clock) <= stop:
                at_open = self._premium(right, b.open, strike, b.ts, iv, expiry, rule.clock)
                exit_mark, reason = min(stop, at_open), "stop"
                break
            if not rule.middle_band and direction * (best - target) >= 0:
                fill = b.open if direction * (b.open - target) > 0 else target
                exit_mark = self._premium(right, fill, strike, end, iv, expiry, rule.clock)
                reason = "target"
                break
            exit_mark = self._premium(right, b.close, strike, end, iv, expiry, rule.clock)
            if rule.middle_band and direction * self._band_side[rule.middle_band][j] < 0:
                reason = "middle band"
                break
        got = max(exit_mark - rule.slippage, 0.05)
        shares = self.config.market.lot_size("NIFTY", day)
        charges = (fill_costs(Fill(day, Side.BUY, paid, shares), self.config.costs).total
                   + fill_costs(Fill(day, Side.SELL, got, shares), self.config.costs).total) / shares
        return Trade(net=got - paid - charges, gross=exit_mark - mark, premium=paid,
                     reason=reason, minutes=(j - entry + 1) * 5, costs=charges)

    def index_points_middle_band(self, sig: Signal, minutes: int) -> float:
        """The original index test: hold until the close crosses the middle band."""
        tf = self.bars if minutes == 5 else resample(self.bars, minutes)
        if not hasattr(self, "_mid"):
            self._mid: dict[int, tuple] = {}
        if minutes not in self._mid:
            close = np.array([b.close for b in tf])
            self._mid[minutes] = (tf, close, bollinger(close)[0], {b.ts: i for i, b in enumerate(tf)})
        tf, close, mid, at = self._mid[minutes]
        start = self.bars[sig.entry]
        k = at[start.ts]
        while (k + 1 < len(tf) and tf[k + 1].ts.date() == start.ts.date()
               and sig.direction * (close[k] - mid[k]) > 0):
            k += 1
        return sig.direction * (close[k] - start.open)


def _mean_ci(values: np.ndarray, days: list[date], rng, draws: int = 4000) -> tuple[float, float]:
    """95% interval for the mean, resampling whole days: same-day trades are not independent."""
    groups: dict[date, list[float]] = defaultdict(list)
    for v, d in zip(values, days):
        groups[d].append(v)
    sums = np.array([sum(g) for g in groups.values()])
    counts = np.array([len(g) for g in groups.values()])
    pick = rng.integers(0, len(sums), (draws, len(sums)))
    means = sums[pick].sum(axis=1) / counts[pick].sum(axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def summarise(study: Study, sigs: list[Signal], trades: list[Trade], pool: dict, rng,
              draws: int = 4000) -> dict:
    """Signal results beside random entries with the same time, direction and days to expiry."""
    if not sigs:
        return {"n": 0}
    net = np.array([t.net for t in trades])
    days = [study.bars[s.entry].ts.date() for s in sigs]
    rand = np.empty((draws, len(sigs)))
    hit_target = np.empty(len(sigs))
    for k, s in enumerate(sigs):
        choices, targets = pool[_key(study, s.entry, s.direction)]
        rand[:, k] = choices[rng.integers(0, len(choices), draws)]
        hit_target[k] = targets
    rand_means = rand.mean(axis=1)
    lo, hi = _mean_ci(net, days, rng)
    wins, losses = net[net > 0], net[net <= 0]
    return {
        "n": len(sigs),
        "net_mean": float(net.mean()), "net_total": float(net.sum()), "ci_low": lo, "ci_high": hi,
        "gross_mean": float(np.mean([t.gross for t in trades])),
        "cost_mean": float(np.mean([t.gross - t.net for t in trades])),
        "return_on_premium": float(net.sum() / sum(t.premium for t in trades)),
        "premium_mean": float(np.mean([t.premium for t in trades])),
        "win_rate": float((net > 0).mean()),
        "avg_win": float(wins.mean()) if len(wins) else 0.0,
        "avg_loss": float(losses.mean()) if len(losses) else 0.0,
        "target_rate": float(np.mean([t.reason == "target" for t in trades])),
        "stop_rate": float(np.mean([t.reason == "stop" for t in trades])),
        "random_mean": float(rand_means.mean()),
        "random_low": float(np.percentile(rand_means, 2.5)),
        "random_high": float(np.percentile(rand_means, 97.5)),
        "random_target_rate": float(hit_target.mean()),
        "p_value": float((np.sum(rand_means >= net.mean()) + 1) / (draws + 1)),
    }


def _key(study: Study, entry: int, direction: int) -> tuple:
    b = study.bars[entry]
    dte = (study.expiry[b.ts.date()] - b.ts.date()).days
    bucket = 0 if dte == 0 else 1 if dte <= 2 else 2
    return b.ts.hour, b.ts.minute // 15, direction, bucket


def random_pool(study: Study, minutes: int, rule: ExitRule) -> dict:
    """Every possible entry, traded both ways, grouped by what signals are matched on."""
    tf = study.bars if minutes == 5 else resample(study.bars, minutes)
    ranges = atr(tf)
    groups: dict[tuple, list[Trade]] = defaultdict(list)
    for k in range(20, len(tf)):
        entry = study.at.get(tf[k].ts + timedelta(minutes=minutes))
        if entry is None or not study.tradable(entry):
            continue
        for direction in (1, -1):
            # A middle-band exit only makes sense for entries already on that side of the band.
            if rule.middle_band and direction * study._band_side[rule.middle_band][entry - 1] <= 0:
                continue
            groups[_key(study, entry, direction)].append(
                study.trade(entry, direction, float(ranges[k]), rule))
    return {k: (np.array([t.net for t in v]), float(np.mean([t.reason == "target" for t in v])))
            for k, v in groups.items()}


def load_study(data_dir: Path) -> Study:
    return Study(load_bars(data_dir / "NIFTY_5minute.csv"),
                 {b.ts: b.close for b in load_bars(data_dir / "INDIAVIX_5minute.csv")})


def run(data_dir: Path) -> dict:
    study = load_study(data_dir)
    with ProcessPoolExecutor(len(TIMEFRAMES)) as workers:
        results = list(workers.map(run_timeframe, [data_dir] * len(TIMEFRAMES), TIMEFRAMES))
    return {
        "period": [str(study.bars[0].ts.date()), str(study.bars[-1].ts.date())],
        "trading_days": len(study.full_days), "signal_rule": asdict(SignalRule()),
        "exit_rule": asdict(ExitRule()),
        "timeframes": {f"{m}m": r for m, r in zip(TIMEFRAMES, results)},
    }


def run_timeframe(data_dir: Path, minutes: int) -> dict:
    study, base = load_study(data_dir), ExitRule()
    six_months_ago = study.bars[-1].ts.date() - timedelta(days=183)
    rng = np.random.default_rng(20261223)
    pool = random_pool(study, minutes, base)
    sigs = study.signals(minutes)
    trades = [study.trade(s.entry, s.direction, s.atr, base) for s in sigs]

    def subset(test):
        keep = [k for k, s in enumerate(sigs) if test(s)]
        return summarise(study, [sigs[k] for k in keep], [trades[k] for k in keep], pool, rng)

    day = lambda s: study.bars[s.entry].ts.date()  # noqa: E731
    is_expiry = lambda s: study.expiry[day(s)] == day(s)  # noqa: E731
    idx = [study.index_points_middle_band(s, minutes) for s in sigs]
    recent = [k for k, s in enumerate(sigs) if day(s) >= six_months_ago]
    result = {
        "groups": {
            "All signals": subset(lambda s: True),
            "Expiry day": subset(is_expiry),
            "Other days": subset(lambda s: not is_expiry(s)),
            "30m and 1h agree": subset(lambda s: s.trend_agrees),
            "30m and 1h do not agree": subset(lambda s: not s.trend_agrees),
            "Last 6 months": subset(lambda s: day(s) >= six_months_ago),
        },
        "index_test": {
            "year": {"n": len(idx), "points": float(sum(idx)),
                     "ci": _mean_ci(np.array(idx), [day(s) for s in sigs], rng)},
            "six_months": {"n": len(recent), "points": float(sum(idx[k] for k in recent))},
        },
        "trades": [
            {"ts": study.bars[s.entry].ts.isoformat(), "direction": "CE" if s.direction > 0 else "PE",
             "spot": study.bars[s.entry].open, "trend_agrees": s.trend_agrees,
             "expiry_day": is_expiry(s), **{k: round(v, 2) if isinstance(v, float) else v
                                             for k, v in asdict(t).items()}}
            for s, t in zip(sigs, trades)],
    }
    variants = []
    for name, rule in [
        ("Stop 30%", replace(base, stop=0.30)), ("Stop 40%", replace(base, stop=0.40)),
        ("Exit after 30 min", replace(base, minutes=30)), ("Exit after 45 min", replace(base, minutes=45)),
        ("Kindest decay (calendar clock)", replace(base, clock="calendar")),
        ("Harshest decay (trading clock)", replace(base, clock="trading")),
        ("IV 10% lower", replace(base, iv_scale=IV_TO_VIX * 0.9)),
        ("IV 10% higher", replace(base, iv_scale=IV_TO_VIX * 1.1)),
        ("Half the slippage", replace(base, slippage=0.5)),
        ("Hold to the middle band", replace(base, middle_band=minutes)),
    ]:
        t = [study.trade(s.entry, s.direction, s.atr, rule) for s in sigs]
        s = summarise(study, sigs, t, random_pool(study, minutes, rule), rng)
        variants.append({"name": name, **{k: s[k] for k in KEEP}})
    for name, rule in [
        ("Looser squeeze (30%)", SignalRule(30, 60)), ("Tighter squeeze (10%)", SignalRule(10, 60)),
        ("No RSI filter", SignalRule(20, 50)), ("Stricter RSI (70/30)", SignalRule(20, 70)),
    ]:
        alt = study.signals(minutes, rule)
        t = [study.trade(s.entry, s.direction, s.atr, base) for s in alt]
        s = summarise(study, alt, t, pool, rng)
        variants.append({"name": name, **{k: s[k] for k in KEEP}})
    result["variants"] = variants
    return result


if __name__ == "__main__":
    source = Path(sys.argv[1] if len(sys.argv) > 1 else "data/market")
    target = Path(sys.argv[2] if len(sys.argv) > 2 else "data/study")
    results = run(source)
    target.mkdir(parents=True, exist_ok=True)
    (target / "option_signal_study.json").write_text(json.dumps(results, indent=1))
    for tf, r in results["timeframes"].items():
        print(f"\n== {tf}  index test {r['index_test']}")
        for name, g in r["groups"].items():
            if g["n"]:
                print(f"{name:26s} n={g['n']:4d} net {g['net_mean']:+6.2f} [{g['ci_low']:+.2f},{g['ci_high']:+.2f}]"
                      f" gross {g['gross_mean']:+5.2f} random {g['random_mean']:+6.2f}"
                      f" p={g['p_value']:.3f} win {g['win_rate']:.0%} target {g['target_rate']:.0%}"
                      f" vs {g['random_target_rate']:.0%} stop {g['stop_rate']:.0%}")
        for v in r["variants"]:
            print(f"   {v['name']:32s} n={v['n']:4d} net {v['net_mean']:+6.2f} [{v['ci_low']:+.2f},{v['ci_high']:+.2f}] random {v['random_mean']:+6.2f} p={v['p_value']:.3f}")
