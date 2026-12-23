"""Strategy backtests on every stored year of exchange closing prices.

The rest of this project bans data from before November 2024 (docs/06), because weekly expiries, lot
sizes and taxes were different. The user chose to test on all of it here. Each trade uses the lot size
and charges of its own day, and `since` limits a test to the period after a rule change.

optopsy (https://github.com/goldspanlabs/optopsy, AGPL-3.0, installed separately) chooses
the strikes, opens and closes the trades and applies the stops. This module does what it
leaves to its user: closing prices laid out so that no trade is lost for want of a price,
and Indian lot sizes and charges on the trades that come out.

What optopsy would otherwise do quietly:
  - drop a trade whose contract has no price on its exit day. Here every contract has a price
    on every day: its close if it traded, else an estimate from the strikes around it.
  - charge a flat dollar commission. Here each leg pays brokerage, STT, GST and the rest.
"""
from __future__ import annotations

from bisect import bisect_left
from collections import defaultdict
from dataclasses import dataclass
from datetime import date

import numpy as np
import optopsy as op
import pandas as pd
from optopsy.strategy_specs import StrategySpec, get_strategy_specs
from scipy.special import ndtr

from ..config import CostConfig
from ..costs import CHARGES_KNOWN_FROM, PastFill, fill_costs
from ..instruments import Side
from ..marketdata.eod import EodStore
from ..marketdata.models import DataUnavailable
from .history import series, split_factors
from .pricing import DEFAULT_RATE

MAX_DAYS = 60  # furthest expiry a trade can be opened in
MIN_LOTS = 10  # a close counts as a price only if at least this many lots traded that day
TICK = 0.05
IV_HISTORY = 60  # days of volatility needed before calling it high or low
_SPECS = {s.name: s for s in get_strategy_specs()}


@dataclass(frozen=True)
class Strategy:
    name: str
    view: str
    legs: tuple[tuple[str, str, int, float], ...]  # side, right, quantity, usual delta; in optopsy's leg order


B, S, C, P = "BUY", "SELL", "CE", "PE"
STRATEGIES = {
    "long_calls": Strategy("Long CE", "Rise", ((B, C, 1, .5),)),
    "long_puts": Strategy("Long PE", "Fall", ((B, P, 1, .5),)),
    "long_call_spread": Strategy("Bull CE spread", "Rise", ((B, C, 1, .5), (S, C, 1, .25))),
    "long_put_spread": Strategy("Bear PE spread", "Fall", ((S, P, 1, .25), (B, P, 1, .5))),
    "short_put_spread": Strategy("Bull PE spread", "Rise or flat", ((B, P, 1, .15), (S, P, 1, .3))),
    "short_call_spread": Strategy("Bear CE spread", "Fall or flat", ((S, C, 1, .3), (B, C, 1, .15))),
    "long_straddles": Strategy("Long straddle", "Big move", ((B, P, 1, .5), (B, C, 1, .5))),
    "long_strangles": Strategy("Long strangle", "Big move", ((B, P, 1, .3), (B, C, 1, .3))),
    "reverse_iron_condor": Strategy("Reverse iron condor", "Big move", ((S, P, 1, .15), (B, P, 1, .3), (B, C, 1, .3), (S, C, 1, .15))),
    "iron_condor": Strategy("Iron condor", "Stays in range", ((B, P, 1, .1), (S, P, 1, .2), (S, C, 1, .2), (B, C, 1, .1))),
    "iron_butterfly": Strategy("Iron butterfly", "Stays in range", ((B, P, 1, .15), (S, P, 1, .5), (S, C, 1, .5), (B, C, 1, .15))),
    "short_straddles": Strategy("Short straddle", "Stays in range", ((S, P, 1, .5), (S, C, 1, .5))),
    "short_strangles": Strategy("Short strangle", "Stays in range", ((S, P, 1, .2), (S, C, 1, .2))),
    "short_puts": Strategy("Short PE", "Rise or flat", ((S, P, 1, .3),)),
    "short_calls": Strategy("Short CE", "Fall or flat", ((S, C, 1, .3),)),
    "call_back_spread": Strategy("CE back spread", "Sharp rise", ((S, C, 1, .6), (B, C, 2, .35))),
    "put_back_spread": Strategy("PE back spread", "Sharp fall", ((B, P, 2, .35), (S, P, 1, .6))),
}
SIGNALS = {
    "any": "Every day",
    "squeeze_up": "Squeeze released, price above its 20-day average",
    "squeeze_down": "Squeeze released, price below its 20-day average",
    "above_average": "Price above its 20-day average",
    "below_average": "Price below its 20-day average",
    "rsi_low": "RSI (14 days) below 35",
    "rsi_high": "RSI (14 days) above 65",
    "iv_low": "Volatility in the lower half of its past range",
    "iv_high": "Volatility in the upper half of its past range",
}


@dataclass(frozen=True)
class Rules:
    strategy: str
    deltas: tuple[float, ...]
    min_days: int = 2  # calendar days to expiry when opening
    max_days: int = 10
    exit_days: int = 0  # close this many days before expiry
    stop: float | None = None  # 0.5 = close once half of the premium is lost
    target: float | None = None
    hold: int | None = None  # calendar days
    spread: float = 0.01  # lost on each fill, as a share of the premium
    signal: str = "any"

    def __post_init__(self) -> None:
        s = STRATEGIES.get(self.strategy)
        if not s or self.signal not in SIGNALS:
            raise ValueError("unknown strategy or signal")
        if len(self.deltas) != len(s.legs) or not all(0.02 <= d <= 0.95 for d in self.deltas):
            raise ValueError(f"{s.name} needs {len(s.legs)} deltas between 0.02 and 0.95")
        if not 0 <= self.exit_days < self.min_days <= self.max_days <= MAX_DAYS:
            raise ValueError(f"Open the trade before the day it closes, and within {MAX_DAYS} days of expiry.")
        if any(v is not None and v <= 0 for v in (self.stop, self.target, self.hold)) or not 0 <= self.spread <= 0.2:
            raise ValueError("Stop, target and holding time must be above zero, and the spread between 0% and 20%.")


@dataclass(frozen=True)
class Prices:
    symbol: str
    frame: pd.DataFrame  # one row per contract per day, on today's share count
    bars: pd.DataFrame
    iv: list[float | None]  # 30-day volatility for each stored day, including those before the first bar
    skipped: int  # how many of those there are
    restarted: bool  # history begins after a demerger or similar


def _black(forward, strike, t, vol, call):
    """Undiscounted Black-76 (price, delta). With one volatility per strike, a call and a put
    are equally far from 50 delta, so a straddle always finds both sides at one strike."""
    sd = vol * np.sqrt(t)
    with np.errstate(divide="ignore", invalid="ignore"):
        d1 = np.log(forward / strike) / sd + sd / 2
    sign = np.where(call, 1, -1)
    return sign * (forward * ndtr(sign * d1) - strike * ndtr(sign * (d1 - sd))), sign * ndtr(sign * d1)


def _implied(price, forward, strike, t, call):
    lo, hi = np.full(price.shape, 1e-3), np.full(price.shape, 4.0)
    ok = (price > _black(forward, strike, t, lo, call)[0] + 1e-6) & (price < _black(forward, strike, t, hi, call)[0])
    for _ in range(40):
        mid = (lo + hi) / 2
        low = _black(forward, strike, t, mid, call)[0] < price
        lo, hi = np.where(low, mid, lo), np.where(low, hi, mid)
    return np.where(ok, (lo + hi) / 2, np.nan)


def _expiry_grid(days: np.ndarray, spot: np.ndarray, expiry: int, rows: np.ndarray) -> dict[str, np.ndarray] | None:
    """Every strike of one expiry on every day of its last stretch, from first trade to settlement.
    `rows` holds day number, strike, side (0 call, 1 put), close, lots, lot size."""
    pick = (days >= rows[:, 0].min()) & (days <= expiry)
    days, spot = days[pick], spot[pick]
    strikes = np.unique(rows[:, 1])
    shape = (len(days), len(strikes), 2)
    close, lot = np.full(shape, np.nan), np.full(len(days), np.nan)
    at = np.searchsorted(days, rows[:, 0]), np.searchsorted(strikes, rows[:, 1]), rows[:, 2].astype(int)
    lot[at[0]] = rows[:, 5]
    good = (rows[:, 4] >= MIN_LOTS) & (rows[:, 3] > 0)
    close[tuple(a[good] for a in at)] = rows[good, 3]
    lot = pd.Series(lot).ffill().bfill().to_numpy()

    t = (expiry - days) / 365
    growth = np.exp(DEFAULT_RATE * t)
    call = np.array([True, False])
    forward = spot * growth
    for i in range(len(days)):  # put-call parity where both sides are closest in price
        gap = close[i, :, 0] - close[i, :, 1]
        near = np.argsort(np.abs(gap))[:3]
        near = near[np.isfinite(gap[near]) & (np.abs(strikes[near] / forward[i] - 1) < 0.05)]
        if len(near) and t[i] > 0:
            forward[i] = np.median(strikes[near] + gap[near] * growth[i])
    f, k, years, g = forward[:, None, None], strikes[None, :, None], t[:, None, None], growth[:, None, None]
    with np.errstate(invalid="ignore", divide="ignore"):
        iv = np.where(years > 0, _implied(close * g, f, k, np.maximum(years, 1e-9), call), np.nan)
    # One volatility per strike: from the out-of-the-money side, which is the one that trades.
    otm = np.where(k[..., 0] >= f[..., 0], iv[..., 0], iv[..., 1])
    vol = np.where(np.isfinite(otm), otm, np.where(np.isfinite(iv[..., 0]), iv[..., 0], iv[..., 1]))
    known = np.full(len(strikes), np.nan)
    for i in range(len(days)):
        have = np.isfinite(vol[i])
        if have.any():
            known = np.interp(strikes, strikes[have], vol[i, have])
        vol[i] = known
    with np.errstate(invalid="ignore"):
        model, delta = _black(f, k, np.maximum(years, 1e-9), vol[..., None], call)
    traded = np.isfinite(close)
    price = np.where(traded, close, np.maximum(model / g, TICK))
    settled = np.maximum(np.where(call, 1, -1) * (spot[:, None, None] - k), 0)
    price = np.where(years > 0, price, settled)
    i, j, side = np.nonzero(np.isfinite(price))
    return {"quote_date": days[i], "strike": strikes[j], "side": side, "price": price[i, j, side], "lot": lot[i],
            "delta": np.where(traded, delta, np.nan)[i, j, side], "estimated": (~traded & (years > 0))[i, j, side],
            "expiration": np.full(len(i), expiry)}


def prepare(store: EodStore, symbol: str) -> Prices:
    """Read a symbol's closes and lay them out for `run`. Raises if none are stored."""
    contracts, bars = store.contracts(symbol, CHARGES_KNOWN_FROM.isoformat()), store.bars(symbol)
    daily, by_expiry = store.daily(symbol).get(symbol, []), store.by_expiry(symbol).get(symbol, [])
    if not contracts:
        raise DataUnavailable(f"There are no closing prices stored for {symbol}.")
    iv = [d["iv"] for d in series(daily, by_expiry)]
    number = lambda d: date.fromisoformat(d).toordinal()  # noqa: E731
    factors = split_factors(daily, by_expiry)
    trading = [d[0] for d in daily]
    # Older days are used only to know whether volatility was high or low when trading starts.
    start = floor = bisect_left(trading, CHARGES_KNOWN_FROM.isoformat())
    for i in range(floor + 1, len(trading)):
        # Even after a crash the same contracts trade on. When none do, the company itself changed.
        a, b = ({(c[0], round(c[1] * factors[j])) for c in contracts.get(trading[j], ())} for j in (i - 1, i))
        if a and b and len(a & b) < 0.2 * min(len(a), len(b)):
            start = i
    days = np.array([number(d) for d in trading[start:]])
    spot = np.array([d[1] * f for d, f in zip(daily, factors)][start:])
    held = set(days.tolist())

    grouped: dict[int, list[tuple]] = defaultdict(list)
    for d, f, n in zip(trading[start:], factors[start:], days.tolist()):
        for expiry, strike, side, close, volume, _, lot in contracts.get(d, ()):
            e = number(expiry)
            while e <= days[-1] and e not in held:  # moved forward for a holiday
                e -= 1
            if 0 < e - n <= MAX_DAYS:
                grouped[e].append((n, round(strike * f / TICK) * TICK, side == P, (close or 0) * f, volume / lot, lot / f))
    grids = [_expiry_grid(days, spot, e, np.array(rows, float)) for e, rows in sorted(grouped.items())]
    frame = pd.DataFrame({k: np.concatenate([g[k] for g in grids]) for k in grids[0]}) if grids else pd.DataFrame()
    if len(frame):
        for column in ("quote_date", "expiration"):
            frame[column] = pd.to_datetime(frame[column] - date(1970, 1, 1).toordinal(), unit="D").astype("datetime64[ns]")
        frame["days"] = (frame.expiration - frame.quote_date).dt.days
        frame["option_type"] = np.where(frame.pop("side") == 0, "c", "p")
        frame["underlying_symbol"] = symbol
    table = pd.DataFrame(bars[start:], columns=["quote_date", "high", "low", "close"])
    table[["high", "low", "close"]] = table[["high", "low", "close"]].astype(float).mul(factors[start:], axis=0)
    table["quote_date"] = pd.to_datetime(table["quote_date"]).astype("datetime64[ns]")
    table["underlying_symbol"] = symbol
    since = start if start > floor else 0  # another company's volatility is no guide
    return Prices(symbol, frame, table, iv[since:], start - since, start > floor)


def signal_days(prices: Prices, name: str) -> pd.DataFrame:
    """Days a trade may be opened, judged on that day's close."""
    bars, s = prices.bars, op.signals
    if name == "any":
        wanted = pd.Series(True, index=bars.index)
    elif name.startswith("squeeze"):
        on = s.squeeze_on()(bars)
        side = s.sma_above(20) if name == "squeeze_up" else s.sma_below(20)
        wanted = on.shift(1, fill_value=False) & ~on & side(bars)
    elif name in ("iv_low", "iv_high"):
        iv = pd.Series(prices.iv, dtype=float)
        place = iv.rolling(252, min_periods=IV_HISTORY).rank(pct=True)[prices.skipped:].set_axis(bars.index)
        wanted = place <= 0.5 if name == "iv_low" else place > 0.5
    else:
        wanted = {"above_average": s.sma_above(20), "below_average": s.sma_below(20),
                  "rsi_low": s.rsi_below(14, 35), "rsi_high": s.rsi_above(14, 65)}[name](bars)
    return bars.loc[wanted, ["underlying_symbol", "quote_date"]]


def _opened_in_nearest_expiry(rules: Rules, seen: list[pd.DataFrame]) -> StrategySpec:
    """The optopsy strategy, keeping one candidate a day and a copy of its legs, which the
    simulator's own trade log leaves out."""
    spec = _SPECS[rules.strategy]

    def run(data: pd.DataFrame, **kwargs: object) -> pd.DataFrame:
        raw = spec.function(data, **kwargs)
        opened = raw.expiration - pd.to_timedelta(raw.dte_entry, unit="D")
        seen.append(raw.assign(entry_date=opened).sort_values(["entry_date", "expiration"]).drop_duplicates("entry_date"))
        return raw.loc[seen[-1].index]

    return StrategySpec(spec.name, run, unsigned_short=spec.unsigned_short, trade_layout=spec.trade_layout)


def _around(delta: float) -> dict[str, float]:
    return {"target": delta, "min": delta / 2, "max": min(1.5 * delta, (1 + delta) / 2)}


def run(prices: Prices, rules: Rules, cfg: CostConfig = CostConfig(), since: date | None = None) -> dict:
    """`since` leaves out trades opened earlier. Averages and volatility ranks still use the days before it."""
    strategy = STRATEGIES[rules.strategy]
    first = pd.Timestamp(since) if since else prices.bars.quote_date.iloc[0]
    data = prices.frame
    if len(data):
        data = data[data.quote_date >= first]
    if data.empty:
        return _report(prices, first, rules, [], 0, 0)
    last = data.quote_date.max()
    finished = data.expiration - pd.Timedelta(days=rules.exit_days) <= last
    # Without the days after the planned exit, optopsy's nearest day is never later than planned.
    opening = finished & data.days.between(rules.min_days, rules.max_days) & (data.days > rules.exit_days)
    data = data[data.days >= rules.exit_days]
    # Only contracts that could be opened matter, then all of their days.
    keys = ["expiration", "strike", "option_type"]
    data = data.merge(data.loc[opening[data.index] & data.delta.notna(), keys].drop_duplicates(), on=keys)
    if data.empty:
        return _report(prices, first, rules, [], 0, 0)
    opening = data.days.between(rules.min_days, rules.max_days)
    half = np.where(data.days > 0, np.maximum(data.price * rules.spread, TICK * (rules.spread > 0)), 0)  # settlement has no spread
    data = data.assign(bid=np.maximum(data.price - half, 0), ask=data.price + half, delta=data.delta.where(opening))

    seen: list[pd.DataFrame] = []
    wanted = signal_days(prices, rules.signal)
    wanted = wanted[wanted.quote_date >= first]
    with np.errstate(divide="ignore", invalid="ignore"):  # ratios it reports that are not used here
        result = op.simulate(
            data[["underlying_symbol", "option_type", "expiration", "quote_date", "strike", "bid", "ask", "delta"]],
            _opened_in_nearest_expiry(rules, seen), capital=1e15, multiplier=1, selector="first",
            max_entry_dte=rules.max_days, exit_dte=rules.exit_days, exit_dte_tolerance=6 if rules.exit_days else 0,
            entry_dates=wanted, slippage="spread", max_hold_days=rules.hold,
            stop_loss=-rules.stop if rules.stop else None, take_profit=rules.target or None,
            **{f"leg{i}_delta": _around(d) for i, d in enumerate(rules.deltas, 1)})

    log = result.trade_log
    if len(log):
        log = log.merge(seen[0][["entry_date", *(c for c in seen[0] if c.startswith("strike"))]], on="entry_date")
    marks = data.set_index(["quote_date", "expiration", "strike", "option_type"])[["bid", "ask", "lot", "estimated"]].sort_index()
    trades = [_trade(row, strategy, marks, cfg, prices.symbol) for row in log.to_dict("records")]
    # Days when the rules allowed a trade, and how many of them had no suitable strikes.
    allowed = data.loc[opening & data.quote_date.isin(wanted.quote_date), "quote_date"].nunique()
    return _report(prices, first, rules, trades, allowed, allowed - len(seen[0]) if seen else allowed)


def _trade(row: dict, strategy: Strategy, marks: pd.DataFrame, cfg: CostConfig, symbol: str) -> dict:
    opened, closed, expiry = row["entry_date"], row["exit_date"], row["expiration"]
    legs, charges, estimated = [], 0.0, False
    for i, (side, right, quantity, _) in enumerate(strategy.legs, 1):
        contract = (expiry, row.get(f"strike_leg{i}", row.get("strike")), "c" if right == C else "p")
        first, final = marks.loc[(opened, *contract)], marks.loc[(closed, *contract)]
        entry, exit_ = (first.ask, final.bid) if side == B else (first.bid, final.ask)
        shares = round(first.lot * quantity)
        charges += fill_costs(PastFill(opened.date(), Side(side), entry, shares, symbol), cfg).total
        if exit_ >= TICK:
            charges += fill_costs(PastFill(closed.date(), Side(S if side == B else B), exit_, shares, symbol), cfg).total
        estimated |= bool(final.estimated)
        legs.append({"side": side, "right": right, "quantity": quantity, "strike": contract[1], "entry": float(entry), "exit": float(exit_)})
    lot = round(first.lot)
    premium, value = (sum((1 if x["side"] == B else -1) * x["quantity"] * x[k] for x in legs) for k in ("entry", "exit"))
    if abs(premium - row["entry_cost"]) > 0.01 or abs(value - row["exit_proceeds"]) > 0.01:
        raise RuntimeError(f"The {strategy.name} legs do not add up to optopsy's figures. Check the installed version.")
    points = value - premium
    reason = {"stop_loss": "Stop", "take_profit": "Target", "max_hold": "Time limit"}.get(
        row["exit_type"], "Expiry" if closed == expiry else "Planned exit")
    return {"opened": opened.date().isoformat(), "closed": closed.date().isoformat(), "expiry": expiry.date().isoformat(),
            "legs": legs, "lot": lot, "reason": reason, "estimated": estimated,
            "premium": premium, "points": points, "charges": float(charges), "gross": points * lot, "net": float(points * lot - charges)}


def compare(prices: Prices, timing: dict, cfg: CostConfig = CostConfig(), since: date | None = None) -> list[dict]:
    """Every strategy at its usual deltas under one set of timing rules."""
    return [{"strategy": k, "summary": run(prices, Rules(k, tuple(leg[3] for leg in s.legs), **timing), cfg, since)["summary"]}
            for k, s in STRATEGIES.items()]


def _likely_average(net: np.ndarray) -> tuple[float, float] | None:
    """Range the true average is likely to lie in (95%), from resampling the trades."""
    if len(net) < 10:
        return None
    picks = np.random.default_rng(7).integers(0, len(net), (4000, len(net)))
    return tuple(float(v) for v in np.percentile(net[picks].mean(axis=1), [2.5, 97.5]))


def _report(prices: Prices, first: pd.Timestamp, rules: Rules, trades: list[dict], allowed: int, unmatched: int) -> dict:
    net = np.array([t["net"] for t in trades])
    summary = None
    if len(net):
        equity = np.concatenate([[0.0], net.cumsum()])
        wins, losses = net[net > 0], net[net <= 0]
        summary = {
            "trades": len(net), "win_rate": float(op.win_rate(net)), "average": float(net.mean()), "total": float(net.sum()),
            "gross": sum(t["gross"] for t in trades), "charges": sum(t["charges"] for t in trades),
            "best": float(net.max()), "worst": float(net.min()), "average_win": float(wins.mean()) if len(wins) else None,
            "average_loss": float(losses.mean()) if len(losses) else None,
            "drawdown": float((np.maximum.accumulate(equity) - equity).max()), "range": _likely_average(net),
            "profit_factor": float(wins.sum() / -losses.sum()) if len(losses) and losses.sum() else None,
            "estimated": sum(t["estimated"] for t in trades),
        }
    days = prices.bars.quote_date
    days = days[days >= first] if (days >= first).any() else days.tail(1)
    return {"symbol": prices.symbol, "strategy": rules.strategy, "first": days.iloc[0].date().isoformat(),
            "last": days.iloc[-1].date().isoformat(), "sessions": len(days), "restarted": prices.restarted,
            "allowed_days": int(allowed), "unmatched_days": int(unmatched), "summary": summary, "trades": trades}
