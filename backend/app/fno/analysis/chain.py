"""Turn a raw option chain into IV, Greeks, open-interest and max-pain figures."""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from statistics import median

from ..marketdata.models import ChainSnapshot, OptionQuote
from .history import buildup
from .pricing import DEFAULT_RATE, IST, MARKET_CLOSE, Greeks, greeks, implied_vol, prob_above, years_to_expiry

STALE_AFTER = timedelta(minutes=5)
# A quote wider than this fraction of its own mid says little about fair value.
MAX_SPREAD = 0.40


@dataclass(frozen=True)
class OptionView:
    quote: OptionQuote
    price: float | None  # best estimate of fair value now
    price_basis: str  # "mid" | "last" | "close" | "none"
    iv: float | None
    greeks: Greeks | None
    change: float | None
    oi_change: int | None
    buildup: str | None  # what price and OI did together since the previous close
    spread_pct: float | None
    chance: float | None = None  # that someone buying at `price` ends in profit, before charges


@dataclass(frozen=True)
class StrikeRow:
    strike: float
    call: OptionView | None
    put: OptionView | None
    iv: float | None = None  # one volatility for the strike, from its out-of-the-money side
    iv_change: float | None = None  # since the previous close


@dataclass(frozen=True)
class ChainAnalysis:
    snapshot: ChainSnapshot
    forward: float
    forward_basis: str  # "parity" | "future" | "carry"
    years: float
    atm_strike: float
    atm_iv: float | None
    straddle: float | None
    expected_move: float | None  # one standard deviation, in points
    pcr_oi: float | None
    pcr_volume: float | None
    max_pain: float | None
    call_oi: int
    put_oi: int
    call_wall: float | None  # strike with the most call OI
    put_wall: float | None
    rows: tuple[StrikeRow, ...]
    atm_iv_change: float | None = None


def fair_price(q: OptionQuote, chain: ChainSnapshot) -> tuple[float | None, str]:
    """Bid/ask midpoint when the market is two-sided and tight, else a *recent* trade.

    The last traded price alone is a trap: on a quiet strike it can be days old and
    far from where the option is quoted now.
    """
    if chain.closing:
        return (q.ltp, "close") if q.ltp and q.volume else (None, "none")
    if q.bid and q.ask and q.ask >= q.bid:
        mid = 0.5 * (q.bid + q.ask)
        if q.ask - q.bid <= max(MAX_SPREAD * mid, 0.10):
            return mid, "mid"
    if q.ltp and q.last_trade_time and chain.captured_at - q.last_trade_time <= STALE_AFTER:
        return q.ltp, "last"
    return None, "none"


def implied_forward(chain: ChainSnapshot, years: float, rate: float = DEFAULT_RATE) -> tuple[float, str]:
    """Forward implied by put-call parity on the five strikes nearest spot."""
    pairs: dict[float, dict[str, float]] = defaultdict(dict)
    for q in chain.quotes:
        p, basis = fair_price(q, chain)
        if p is not None and basis in ("mid", "close"):
            pairs[q.strike][q.right] = p
    both = sorted((k for k, v in pairs.items() if len(v) == 2), key=lambda k: abs(k - chain.spot))[:5]
    if len(both) >= 3:
        growth = math.exp(rate * years)
        fwd = median(k + growth * (pairs[k]["CE"] - pairs[k]["PE"]) for k in both)
        if abs(fwd / chain.spot - 1) < 0.05:
            return fwd, "parity"
    if chain.future and chain.future.expiry == chain.expiry:
        return chain.future.ltp, "future"
    return chain.spot * math.exp(rate * years), "carry"


def max_pain(quotes: tuple[OptionQuote, ...] | list[OptionQuote]) -> float | None:
    """Expiry level at which option holders in total collect the least."""
    if not any(q.oi for q in quotes):
        return None

    def payout(level: float) -> float:
        return sum(q.oi * max(level - q.strike if q.right == "CE" else q.strike - level, 0.0)
                   for q in quotes)

    return min(sorted({q.strike for q in quotes}), key=payout)


def _ratio(a: float, b: float) -> float | None:
    return a / b if b else None


def _previous(chain: ChainSnapshot, rate: float) -> "ChainAnalysis | None":
    """The same contracts at the close before, to measure changes in volatility from."""
    if not chain.before:
        return None
    day, closes = chain.before
    quotes = tuple(replace(q, ltp=p, bid=None, ask=None, volume=1, prev_close=None) for q in chain.quotes if (p := closes.get((q.strike, q.right))))
    if not quotes:
        return None
    return analyse(replace(chain, captured_at=datetime.combine(day, MARKET_CLOSE, IST), closing=True, quotes=quotes,
                           spot=chain.prev_close or chain.spot, future=None, before=None), rate=rate)


def _chance(right: str, strike: float, price: float | None, fwd: float, years: float, vol: float | None) -> float | None:
    if price is None or not vol or years <= 0:
        return None
    return prob_above(strike + price, fwd, years, vol) if right == "CE" else 1 - prob_above(strike - price, fwd, years, vol)


def analyse(chain: ChainSnapshot, oi_baseline: dict[str, int] | None = None,
            rate: float = DEFAULT_RATE) -> ChainAnalysis:
    """`oi_baseline` (symbol -> OI) is used for OI change when the feed has no previous-day OI."""
    if not chain.quotes:
        raise ValueError("chain has no quotes")
    years = years_to_expiry(chain.captured_at, chain.expiry)
    fwd, basis = implied_forward(chain, years, rate)

    by_strike: dict[float, dict[str, OptionQuote]] = defaultdict(dict)
    for q in chain.quotes:
        by_strike[q.strike][q.right] = q
    strikes = sorted(by_strike)
    atm = min(strikes, key=lambda k: abs(k - fwd))

    was = _previous(chain, rate)
    iv_before = {r.strike: r.iv for r in was.rows} if was else {}
    rows = []
    for k in strikes:
        priced = {}
        for right, q in by_strike[k].items():
            p, how = fair_price(q, chain)
            iv = implied_vol(right, p, fwd, k, years, rate) if p is not None else None
            priced[right] = (q, p, how, iv)
        # Out-of-the-money options carry the cleanest volatility, and parity means the
        # in-the-money side at the same strike must share it, so Greeks use that one.
        otm = "CE" if k >= fwd else "PE"
        ivs = {r: v[3] for r, v in priced.items() if v[3]}
        smile = ivs.get(otm) or next(iter(ivs.values()), None)
        views = {}
        for right, (q, p, how, iv) in priced.items():
            before = q.prev_oi if q.prev_oi is not None else (oi_baseline or {}).get(q.symbol)
            # With no trade today the "previous close" can be weeks old, so there is
            # nothing meaningful to compare with.
            change = p - q.prev_close if p is not None and q.prev_close and q.volume else None
            views[right] = OptionView(
                quote=q, price=p, price_basis=how, iv=iv,
                greeks=greeks(right, fwd, k, years, smile, rate) if smile and years > 0 else None,
                change=change, oi_change=q.oi - before if before is not None else None,
                buildup=buildup(change, q.oi - q.prev_oi) if q.prev_oi is not None else None,
                spread_pct=(q.ask - q.bid) / (0.5 * (q.ask + q.bid)) if q.bid and q.ask else None,
                chance=_chance(right, k, p, fwd, years, smile),
            )
        rows.append(StrikeRow(k, views.get("CE"), views.get("PE"), smile,
                              smile - iv_before[k] if smile and iv_before.get(k) else None))

    at = next(r for r in rows if r.strike == atm)
    legs = [v for v in (at.call, at.put) if v]
    atm_ivs = [v.iv for v in legs if v.iv]
    atm_iv = sum(atm_ivs) / len(atm_ivs) if atm_ivs else None
    prices = [v.price for v in legs if v.price is not None]

    calls = [q for q in chain.quotes if q.right == "CE"]
    puts = [q for q in chain.quotes if q.right == "PE"]
    call_oi, put_oi = sum(q.oi for q in calls), sum(q.oi for q in puts)
    return ChainAnalysis(
        snapshot=chain, forward=fwd, forward_basis=basis, years=years, atm_strike=atm, atm_iv=atm_iv,
        straddle=sum(prices) if len(prices) == 2 else None,
        expected_move=fwd * atm_iv * math.sqrt(years) if atm_iv else None,
        pcr_oi=_ratio(put_oi, call_oi),
        pcr_volume=_ratio(sum(q.volume for q in puts), sum(q.volume for q in calls)),
        max_pain=max_pain(chain.quotes), call_oi=call_oi, put_oi=put_oi,
        call_wall=max(calls, key=lambda q: q.oi).strike if call_oi else None,
        put_wall=max(puts, key=lambda q: q.oi).strike if put_oi else None,
        rows=tuple(rows), atm_iv_change=atm_iv - was.atm_iv if atm_iv and was and was.atm_iv else None,
    )
