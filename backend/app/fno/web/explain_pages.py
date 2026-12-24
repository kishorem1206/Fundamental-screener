"""Gathers what the F&O pages other than Open interest show and hands it to the summary rules (app/insights). A page sends its
choices; the figures are read again with the page's own functions (`reads`, filled in by app.py). No model is called."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date, datetime
from types import SimpleNamespace
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.insights import build, settings
from app.insights import render as say
from app.insights.contract import Gap, Page, Reading, Source
from app.insights.days import sessions_since
from app.insights.rules import derivatives as dv
from app.insights.rules import flows as fl
from app.insights.rules import oi_held
from app.insights.rules.shared import price_window

from ..analysis.chain import MAX_SPREAD, STALE_AFTER, ChainAnalysis, analyse
from ..marketdata.models import INDICES, DataUnavailable
from .asks import BacktestIn, ChartsIn, LegIn, PayoffIn, StrategyIn

NEAR = 5  # strikes each side of the price whose quotes are looked at
DELIVERY_DAYS = 7
CHECKS = {"squeeze": "Squeeze in the last 5 candles", "band": "Close outside the band", "previous": "Close beyond the previous candle", "rsi": "RSI above 60, or below 40", "macd": "MACD on the right side of its signal", "histogram": "Histogram growing that way"}
UNITS = {"H": "candles", "D": "days", "W": "weeks", "M": "months"}
CANDLES = {"H": "hour", "D": "day", "W": "week", "M": "month"}


class Ask(BaseModel):
    """A page's choices. Nothing else is accepted, so a browser cannot send a figure."""
    model_config = ConfigDict(extra="forbid")


class ChainIn(Ask):
    symbol: str = Field(max_length=40)
    expiry: date


class VolatilityIn(ChainIn):
    years: Literal[1, 3, 5] = 1


class IvChartIn(Ask):
    symbol: str = Field(max_length=40)
    start: date
    end: date


class MarketIn(Ask):
    day: date | None = None


class ScreenIn(Ask):
    month: str | None = Field(default=None, pattern=r"^\d{4}-\d\d$")
    symbols: list[str] | None = Field(default=None, max_length=400)  # those that pass the filters; none means all
    watch: bool = False  # the watchlist filter is on


class SignalIn(Ask):
    symbol: str = Field(max_length=40)
    frame: Literal["H", "D", "W", "M"]
    kind: Literal["ma", "candle"]
    name: str = Field(max_length=60)


class TechnicalIn(Ask):
    frames: list[Literal["H", "D", "W", "M"]] = Field(max_length=4)
    ma: bool
    candles: bool
    up: bool
    down: bool
    more: bool
    symbols: list[str] | None = Field(default=None, max_length=400)
    watch: bool = False
    opened: SignalIn | None = None


class LiveIn(ChartsIn):
    """The charts drawn. The first `autos` of the strategies belong to the moving straddle's own chart."""
    model_config = ConfigDict(extra="forbid")
    autos: int = Field(default=0, ge=0, le=8)
    size: int = Field(ge=1, le=50_000)
    end: str | None = Field(default=None, max_length=40)


class TradeIn(Ask):
    """A leg as the person set it. Its volatility is read from the chain."""
    right: Literal["CE", "PE", "FUT"]
    side: Literal["BUY", "SELL"]
    strike: float = Field(ge=0, lt=1e7)
    expiry: date
    lots: int = Field(ge=1, le=1000)
    lot_size: int = Field(ge=1, le=10_000_000)
    entry: float = Field(ge=0, lt=1e7)
    iv_shift: float = Field(default=0, ge=-5, le=5)


class StrategyPageIn(ChainIn):
    legs: list[TradeIn] = Field(min_length=1, max_length=20)
    days_ahead: int = Field(default=0, ge=0, le=2000)
    iv_shift: float = Field(default=0, ge=-0.5, le=0.5)
    charged: bool = True
    booked: float = Field(default=0, ge=-1e10, le=1e10)


class WizardIn(Ask):
    symbol: str = Field(max_length=40)
    view: Literal["above", "below", "between"]
    low: float = Field(gt=0, lt=1e7)
    high: float | None = Field(default=None, gt=0, lt=1e7)
    day: date
    capital: float | None = None
    loss: float | None = None
    limited: bool = False
    expiry: date | None = None
    kind: str | None = Field(default=None, max_length=40)


class ExpiryIn(Ask):
    symbol: str = Field(max_length=40)
    view: Literal["bullish", "bearish", "neutral"]
    risk: Literal["Defensive", "Moderate", "Aggressive", "YOLO"]


class StudyIn(Ask):
    symbol: str = Field(max_length=40)


class TestIn(BacktestIn):
    model_config = ConfigDict(extra="forbid")


Who = Literal["fii", "pro", "client", "dii"]


class FlowsIn(Ask):
    day: date
    who: list[Who] = Field(min_length=1, max_length=4)
    segments: list[Literal["index_futures", "stock_futures", "index_options", "stocks"]] = Field(min_length=1, max_length=4)


class ContractsIn(Ask):
    day: date
    who: Who


class DaysIn(Ask):
    start: date
    end: date
    monthly: bool = False


class EconomicIn(Ask):
    start: date
    end: date
    countries: list[Literal["IN", "US", "CN"]] = Field(max_length=3)
    impacts: list[Literal["High", "Medium", "Low"]] = Field(max_length=3)


class ResultsIn(Ask):
    start: date
    end: date
    kinds: list[str] = Field(max_length=5)
    sectors: list[str] = Field(default=[], max_length=60)
    liquid: bool = False
    text: str = Field(default="", max_length=60)


class HolidaysIn(Ask):
    us: bool = False


class ListIn(Ask):
    list: int = Field(ge=1, le=20)


class HeldIn(Ask):
    off: list[str] = Field(default=[], max_length=500)  # rows whose tick is off


class DraftsIn(HeldIn):
    portfolio: str | None = Field(default=None, max_length=40)
    net: bool = False  # after charges


class OrdersIn(Ask):
    pass


@dataclass(frozen=True)
class Made:
    """What one page's reader hands over: everything a record needs."""
    page: str
    title: str
    instrument: str
    window: str
    head: list[str]
    reading: Reading
    sources: list[Source]
    live: bool = False
    past: bool = False  # an earlier day was chosen, so its age is not a fault
    limits: tuple[str, ...] = ()


def _iso(v: object) -> str:
    return v if isinstance(v, str) else v.isoformat()


# ── one option chain ──

def _quotes(a: ChainAnalysis) -> dv.Quotes:
    c = a.snapshot
    if not c.live:
        return dv.Quotes(False, c.source, _iso(c.captured_at))
    at = next((i for i, r in enumerate(a.rows) if r.strike == a.atm_strike), 0)
    near = [v for r in a.rows[max(0, at - NEAR):at + NEAR + 1] for v in (r.call, r.put) if v]
    timed = any(q.last_trade_time for q in c.quotes)
    old = [timed and (not v.quote.last_trade_time or c.captured_at - v.quote.last_trade_time > STALE_AFTER) for v in near]
    bad = [v.spread_pct is None or v.spread_pct > MAX_SPREAD for v in near]
    spreads = [v.spread_pct for v in near if v.spread_pct is not None]
    return dv.Quotes(True, c.source, _iso(c.captured_at), sum(old), sum(bad), sum(x or y for x, y in zip(old, bad)), len(near), max(spreads, default=None))


def _events(reads: SimpleNamespace, r: Reading, symbol: str, expiry: str, now: datetime) -> list[str]:
    """The Calendar's events from today to the expiry. Returns limits to state."""
    try:
        page = reads.events()
    except DataUnavailable:
        r.gaps.append(Gap("CA_EVENTS_001", "events before the expiry", "the calendar has not been read yet"))
        return []
    today = now.date().isoformat()
    inside = lambda d: today <= d <= expiry  # noqa: E731
    high = [e for e in page["economy"] if e["impact"] == "High" and not e["actual"] and inside(e["at"][:10])]
    name = lambda e: " ".join(p for p in (e["name"], {"IN": "of India", "US": "of the US", "CN": "of China"}[e["country"]]) if p)  # noqa: E731
    dv.before_expiry(r, [dv.Event(e["at"][:10], name(e), "usual date, not confirmed" if e["usual"] else "") for e in high],
                     [dv.Event(e["day"], {"Other": "an event"}.get(e["kind"], e["kind"].lower()), e["detail"]) for e in page["stocks"] if e["symbol"] == symbol and inside(e["day"])],
                     [dv.Event(h["day"], h["name"]) for h in page["holidays"] if h["country"] == "IN" and inside(h["day"]) and date.fromisoformat(h["day"]).weekday() < 5], symbol, expiry)
    return ["A date marked as usual is an estimate."] if any(e["usual"] for e in high) else []


def _interest(r: Reading, a: ChainAnalysis, window: str, cfg: dict) -> None:
    now = {"CE": [r_.call.quote.oi if r_.call else 0.0 for r_ in a.rows], "PE": [r_.put.quote.oi if r_.put else 0.0 for r_ in a.rows]}
    held = oi_held.Held(window, [r_.strike for r_ in a.rows], {}, now, a.snapshot.spot, 1)
    r.asked.append("open interest")
    found = [f for f in (oi_held.largest_total(held, cfg), oi_held.pcr_level(a.call_oi, a.put_oi, None, window, cfg)) if f]
    r.findings += [replace(f, part="interest") for f in found]
    if not found:
        r.gaps.append(Gap("OI_LARGEST_TOTAL_001", "open interest", "none is stored for this expiry"))


def _price(r: Reading, start: float | None, end: float | None, volatility: float | None, sessions: float, window: str, cfg: dict) -> None:
    r.asked.append("the price")
    found = price_window(start, end, volatility, sessions, window, cfg)
    if found:
        r.findings.append(replace(found, part="price"))
    else:
        r.gaps.append(Gap("SH_PRICE_WINDOW_001", "the price", "the close before is not stored"))


def _chain_page(id: str, title: str) -> Callable:
    def read(ask: ChainIn, reads: SimpleNamespace, cfg: dict, now: datetime) -> Made:
        result = reads.chain(ask.symbol, ask.expiry)
        a = analyse(result.chain, result.oi_baseline)
        c, r, expiry, window = a.snapshot, Reading(), ask.expiry.isoformat(), "since the close before"
        _price(r, c.prev_close, c.spot, a.atm_iv, 1, window, cfg)
        dv.expected_move(r, a.expected_move, a.forward, a.atm_iv, expiry)
        try:
            past = reads.history(ask.symbol, ask.expiry, 1)["standing"]
        except DataUnavailable:
            past = None
        dv.standing(r, past)
        dv.gap(r, past)
        _interest(r, a, window, cfg)
        sources, limits = [Source("Option prices", _iso(c.captured_at), provisional=c.live)], []
        if past:
            sources.append(Source("Past closes", past["day"]))
        if id == "fno.stock":
            try:
                page = reads.screen(None)
                dv.one_name(r, next((x for x in page["rows"] if x["symbol"] == ask.symbol), None), _iso(page["at"]) if page["live"] and page["at"] else None)
                limits.append("Volume and futures open interest come from the Screener, for the nearest monthly expiry.")
            except DataUnavailable:
                dv.one_name(r, None)
        limits += _events(reads, r, ask.symbol, expiry, now)
        dv.quality(r, _quotes(a), cfg)
        limits += [n for n in result.notes if n]
        return Made(id, title, ask.symbol, window, [f"{ask.symbol} · expiry {say.short_day(expiry)}", f"{'Prices up to' if c.live else 'Close of'} {say.moment(_iso(c.captured_at)) if c.live else say.day(_iso(c.captured_at)[:10])}"], r, sources, c.live, limits=tuple(limits))
    return read


def volatility(ask: VolatilityIn, reads: SimpleNamespace, cfg: dict, now: datetime) -> Made:
    result = reads.chain(ask.symbol, ask.expiry)
    a = analyse(result.chain, result.oi_baseline)
    h, c, r, expiry = reads.history(ask.symbol, ask.expiry, ask.years), a.snapshot, Reading(), ask.expiry.isoformat()
    s, span = h["standing"], {1: "the past year", 3: "the past 3 years", 5: "the past 5 years"}[ask.years]
    dv.standing(r, s)
    dv.gap(r, s)
    dv.term(r, [(e["expiry"], e["days"], e["iv"]) for e in h["term"]])
    options = [(right, row.strike, v.greeks.delta, v.iv or row.iv) for row in a.rows for right, v in (("CE", row.call), ("PE", row.put)) if v and v.greeks and v.price is not None and (v.iv or row.iv)]
    if a.years * 365 > 2:
        dv.skew(r, options)
    else:
        r.gaps.append(Gap("DV_TERM_SKEW_001", "PE against CE volatility", "the expiry is within two days, when these figures jump about", False))
    dv.expected_move(r, a.expected_move, a.forward, a.atm_iv, expiry, "medium")
    dv.straddle_record(r, h["scorecard"] if len(h["scorecard"]) > 3 else [])
    limits = _events(reads, r, ask.symbol, expiry, now)
    sources = [*([Source("Past closes", s["day"])] if s else []), Source("Option prices", _iso(c.captured_at), provisional=c.live)]
    return Made("fno.volatility", "Volatility", ask.symbol, f"over {span}", [f"{ask.symbol} · expiry {say.short_day(expiry)}", f"Compared with {span}"], r, sources, c.live, limits=tuple(limits))


def iv_chart(ask: IvChartIn, reads: SimpleNamespace, cfg: dict, now: datetime) -> Made:
    everything = reads.iv_chart(ask.symbol)["days"]
    days = [d for d in everything if ask.start.isoformat() <= d["day"] <= ask.end.isoformat()]
    if not days:
        raise DataUnavailable("No closes are stored for these dates.")
    a, z, r = days[0], days[-1], Reading()
    window = f"from the close of {say.day(a['day'])} to the close of {say.day(z['day'])}" if len(days) > 1 else f"at the close of {say.day(z['day'])}"
    dv.iv_range(r, [(d["day"], d["iv"]) for d in days if d["iv"]])
    if len(days) > 1:
        _price(r, a["close"], z["close"], a["iv"], len(days) - 1, window, cfg)
    return Made("fno.iv", "IV chart", ask.symbol, window, [ask.symbol, f"{window[0].upper()}{window[1:]}"], r, [Source("Closing prices", z["day"])], past=z["day"] < everything[-1]["day"],
                limits=("Each day uses the nearest expiry after it, so the last day or two before an expiry jump about.",))


# ── lists ──

def market(ask: MarketIn, reads: SimpleNamespace, cfg: dict, now: datetime) -> Made:
    m, r = reads.market_day(ask.day), Reading()
    parts = {"chart": "chart", "oi": "oi", "pcr": "oi", "futures": "flows", "stocks": "flows"}
    for s in m["sections"]:
        r.asked.append(s["title"].lower())
        if s["lines"] == ["The figures of this day are not stored."]:
            r.gaps.append(Gap("MD_BRIEF_001", s["title"].lower(), "the figures of this day are not stored"))
            continue
        if s["key"] == "participants":  # that section names a side; the summary says what is held
            day = next((d for d in reads.flows() if d["day"] == m["day"]), None)
            for segment in ("ce", "pe"):
                fl.listed(r, day, ["fii", "pro", "client"], segment)
            continue
        lines: list[str] = []
        for text in s["lines"]:  # the price section holds several sentences for each index
            if s["key"] == "chart" and " closed at " not in text and lines:
                lines[-1] += f" {text}"
            else:
                lines.append(text)
        # the open interest section has already said that an expiry makes the day's changes say little
        for i, text in enumerate(t for t in lines if not t.endswith("read with care, this was an expiry day.")):
            dv.add(r, "MD_BRIEF_001", "LINE", parts[s["key"]], "high" if s["key"] in ("chart", "oi") else "medium", {"line": text}, {}, [dv.Row(s["title"], say.short_day(m["day"]), "section of the page")], f"{s['key']} {i}")
    for f in r.findings:
        if f.rule == "FL_VIEW_001":
            f.part = "flows"
    newest = m["days"][0]["day"]
    return Made("fno.market", "Market analysis", "NIFTY and BANKNIFTY", f"at the close of {say.day(m['day'])}", ["NIFTY and BANKNIFTY", f"Close of {say.day(m['day'])}"], r, [Source("Closing figures", m["day"])], past=m["day"] < newest)


def screener(ask: ScreenIn, reads: SimpleNamespace, cfg: dict, now: datetime) -> Made:
    page, r = reads.screen(ask.month), Reading()
    rows = page["rows"] if ask.symbols is None else [x for x in page["rows"] if x["symbol"] in set(ask.symbols)]
    dv.screen(r, rows)
    limits = ["Futures open interest is a running count for some names, and the last close’s for others."] if len({x["oi_live"] for x in rows}) > 1 else []
    if ask.watch:
        limits.append("The list is narrowed to names on your watchlists.")
    at = _iso(page["at"] or page["day"])
    return Made("fno.screener", "Screener", "F&O names", "since the close before", [f"{len(rows)} of {len(page['rows'])} names", f"Expiry of {say.month(page['month'] + '-01')}"], r, [Source("Futures and option prices", at, provisional=page["live"])], page["live"], limits=tuple(limits))


def technical(ask: TechnicalIn, reads: SimpleNamespace, cfg: dict, now: datetime) -> Made:
    page, r, names = reads.technical(), Reading(), None if ask.symbols is None else set(ask.symbols)
    rows = [*page["rows"], *(reads.hours()["rows"] if "H" in ask.frames and reads.kite() else [])]
    rows = [x for x in rows if x["frame"] in ask.frames and (ask.ma if x["kind"] == "ma" else ask.candles and (ask.up if x["side"] > 0 else ask.down)) and (ask.more or not x["more"]) and (names is None or x["symbol"] in names)]
    dv.signals(r, rows)
    if o := ask.opened:
        try:
            name = f"{o.name}-{CANDLES[o.frame]} average touched" if o.kind == "ma" else o.name
            dv.signal_record(r, o.symbol, name, UNITS[o.frame], reads.record(o.symbol, o.frame, o.kind, o.name), cfg)
        except (DataUnavailable, HTTPException):
            r.gaps.append(Gap("DV_SIGNAL_RECORD_001", "record of the signal that is open", "its candles are not stored"))
    frames = say.listed([{"H": "hourly", "D": "daily", "W": "weekly", "M": "monthly"}[f] for f in "HDWM" if f in ask.frames]) or "no"
    limits = ["Today’s candle is not finished, so its signals can still disappear."] if page["live"] else []
    if ask.watch:
        limits.append("The list is narrowed to names on your watchlists.")
    return Made("fno.technical", "Technical signals", "F&O names", "in the candles shown", [f"{say.grouped(len(rows))} signals", f"{frames[0].upper()}{frames[1:]} candles"], r, [Source("Prices", page["day"], provisional=page["live"])], page["live"], limits=tuple(limits))


# ── charts over time ──

def _set_name(s: StrategyIn) -> str:
    """As the page names it, without its shorthand."""
    if not s.legs:
        return f"The moving straddle of {say.short_day(s.expiry.isoformat())}" if s.expiry else "The moving straddle of the nearest expiry"
    legs, dates = s.legs, {x.expiry for x in s.legs}
    when = say.short_day(legs[0].expiry.isoformat())
    if len(legs) == 2 and len(dates) == 1 and {x.right for x in legs} == {"CE", "PE"} and all(x.lots == 1 for x in legs):
        ce, pe = (next(x.strike for x in legs if x.right == side) for side in ("CE", "PE"))
        return f"The {say.strike(ce)} straddle of {when}" if ce == pe else f"The strangle of {say.strike(pe)} PE and {say.strike(ce)} CE of {when}"
    each = [f"{abs(x.lots)} × {say.strike(x.strike)} {x.right}{'' if len(dates) == 1 else f' of {say.short_day(x.expiry.isoformat())}'} {'bought' if x.lots > 0 else 'sold'}" for x in legs]
    return f"The set {say.listed(each)}{f' of {when}' if len(dates) == 1 else ''}"


def _span_of(at: list[str], size: int, end: str | None) -> tuple[int, int]:
    last = len(at) - 1 if end is None else max((i for i, t in enumerate(at) if t <= end), default=0)
    return max(last - size + 1, 0), last


def _known(values: list | None, first: int, last: int) -> list[tuple[int, float]]:
    return [(i, values[i]) for i in range(first, last + 1) if values[i] is not None] if values else []


def _sets(r: Reading, strategies: list[StrategyIn], lines: list, first: int, last: int) -> None:
    left = []
    for i, (s, line) in enumerate(zip(strategies, lines)):
        name, found = _set_name(s), _known(line and line["price"], first, last)
        r.asked.append(name)
        if not found:
            r.gaps.append(Gap("DV_STRADDLE_PRICE_001", name, "it has no price in this period"))
            left.append(name)
            continue
        (a, _), (z, now) = found[0], found[-1]
        strikes = (line["strike"][a], line["strike"][z]) if not s.legs and line["strike"][a] and line["strike"][z] else None
        dv.straddle_price(r, dv.Watched(name[0].upper() + name[1:], now, line["before"][z], line["vwap"][z], max(v for _, v in found), min(v for _, v in found), strikes), "high" if i == 0 else "medium")


def _when(at: list[str], first: int, last: int) -> str:
    a, z = at[first], at[last]
    if first == last:
        return f"at {say.moment(z)}"
    if len(z) == 10:
        return f"from the close of {say.day(a)} to the close of {say.day(z)}"
    return f"between {say.clock(a)} and {say.clock(z)}" if a[:10] == z[:10] else f"from {say.moment(a)} to {say.moment(z)}"


def _more(v: float) -> str:
    return ("+" if v > 0 else say.MINUS if v < 0 else "") + say.shares(v)


def _charts(id: str, title: str) -> Callable:
    def read(ask: LiveIn, reads: SimpleNamespace, cfg: dict, now: datetime) -> Made:
        d = reads.charts(ChartsIn(**ask.model_dump(exclude={"autos", "size", "end"})))
        if d["loading"] or not d["at"]:
            raise DataUnavailable(d["error"] or "The prices are still being read. Try again in a moment.")
        at, r = d["at"], Reading()
        first, last = _span_of(at, ask.size, ask.end)
        window = _when(at, first, last)
        _sets(r, ask.strategies, d.get("strategies", []), first, last)
        two = lambda v: say.grouped(v, 2)  # noqa: E731
        lines, both = [], lambda q, text, only=False: [(f"{side} {text}", q[side.lower()], _more if only else say.shares, only) for side in ("CE", "PE")] if q else []  # noqa: E731
        lines += both(d.get("oi"), "open interest")
        lines += both(d.get("oi_change"), "open interest change since the point before", True)
        lines += [("The put-call ratio", d["pcr"]["pcr"], two, False)] if d.get("pcr") else []
        lines += [("Max pain", d.get("max_pain"), say.strike, False)] if ask.max_pain else []
        lines += [("Futures open interest", d.get("futures"), say.shares, False)] if ask.futures is not None else []
        lines += [("Futures open interest change since the point before", d.get("futures_change"), _more, True)] if ask.futures_change is not None else []
        strikes = ask.iv.strikes if ask.iv else None
        lines += [(f"Volatility of {say.strike(strikes[i])}" if strikes else "At-the-money volatility", values, dv.iv, False) for i, values in enumerate(d.get("iv") or [])]
        lines += [("India VIX", d["vix"], two, False)] if ask.vix and ask.symbol == "NIFTY" else []
        lines += [("The IV percentile", d.get("ivp"), lambda v: f"{v * 100:.0f}", False)] if ask.ivp else []
        out = []
        for name, values, text, only in lines:
            r.asked.append(name)
            found = _known(values, first, last)
            if not found:
                r.gaps.append(Gap("DV_LIVE_CHARTS_001", name[0].lower() + name[1:] if name.startswith("The ") else name, "it has no figures in this period"))
                continue
            (a, one), (z, end) = found[-1] if only else found[0], found[-1]
            out.append((name, text(one), text(end), at[a], at[z]))
        dv.charts(r, out)
        if first != last:
            _price(r, d["spot"][first], d["spot"][last], None, 0, window, cfg)
        limits = [f"The page has a point every {ask.every.replace('m', ' minutes').replace('1h', 'hour')}." if ask.every not in ("1d", "1m") else ""]
        return Made(id, title, ask.symbol, window, [ask.symbol, f"{window[0].upper()}{window[1:]}"], r, [Source("Option prices", at[last], provisional=d["live"])], d["live"], past=ask.end is not None, limits=tuple(t for t in limits if t))
    return read


# ── trades and tests ──

def strategy(ask: StrategyPageIn, reads: SimpleNamespace, cfg: dict, now: datetime) -> Made:
    chains = {}
    for e in dict.fromkeys([ask.expiry, *(x.expiry for x in ask.legs if x.right != "FUT")]):
        result = reads.chain(ask.symbol, e)
        chains[e] = analyse(result.chain, result.oi_baseline)
    a, legs = chains[ask.expiry], []
    c = a.snapshot
    for x in ask.legs:
        own = chains.get(x.expiry)
        row = own and next((q for q in own.rows if q.strike == x.strike), None)
        iv = None if x.right == "FUT" else (row and row.iv) or (own and own.atm_iv)
        legs.append(LegIn(**x.model_dump(), iv=iv))
    forwards = {e: v.forward for e, v in chains.items()}
    for f in reads.futures(ask.symbol) if any(x.right == "FUT" for x in ask.legs) else []:
        forwards.setdefault(f.expiry, f.ltp)
    p = reads.payoff(PayoffIn(symbol=ask.symbol, spot=c.spot, now=c.captured_at, atm_iv=a.atm_iv, forwards=forwards, legs=legs, days_ahead=ask.days_ahead, iv_shift=ask.iv_shift, charged=ask.charged, booked=ask.booked))
    r = Reading(asked=["the payoff"])
    dv.payoff(r, p, c.spot)
    dv.chance(r, p, c.spot)
    n = sum(x.lots for x in ask.legs)
    limits = [*p.warnings, "After charges." if ask.charged else "Before charges."]
    if len({x.expiry for x in ask.legs}) > 1:
        limits.append("Legs that run past the first expiry are valued by a model at that moment.")
    return Made("fno.strategy", "Strategy", ask.symbol, f"up to {say.short_day(p.horizon.isoformat())}", [f"{ask.symbol} · {len(ask.legs)} leg{'' if len(ask.legs) == 1 else 's'}, {n} lot{'' if n == 1 else 's'}", f"First expiry {say.short_day(p.horizon.isoformat())}"], r,
                [Source("Option prices", _iso(c.captured_at), provisional=c.live)], c.live, limits=tuple(limits))


def _kind(t: dict) -> str:
    """The page's name for a trade: a spread by its name, one side alone with what is done."""
    return f"{'Buy' if t['tag'] == 'BUY' else 'Sell'} {t['name']}" if t["tag"] in ("BUY", "SELL") else t["name"]


def wizard(ask: WizardIn, reads: SimpleNamespace, cfg: dict, now: datetime) -> Made:
    w, r = reads.wizard(ask.symbol, ask.view, ask.low, ask.day, ask.high), Reading()
    kept = [t for t in w["trades"] if (not ask.capital or t["capital"] <= ask.capital) and (not ask.loss or (t["loss"] is not None and t["loss"] <= ask.loss)) and (not ask.limited or any(x["side"] == "BUY" for x in t["legs"]))
            and (not ask.expiry or t["expiry"] == ask.expiry) and (not ask.kind or _kind(t) == ask.kind)]
    dv.found(r, kept, len(w["trades"]))
    expiry = _iso(w["expiries"][0])
    result = reads.chain(ask.symbol, w["expiries"][0])
    a = analyse(result.chain, result.oi_baseline)
    dv.expected_move(r, a.expected_move, a.forward, a.atm_iv, expiry, "medium")
    limits = _events(reads, r, ask.symbol, expiry, now)
    said = f"above {dv.level(ask.low)}" if ask.view == "above" else f"below {dv.level(ask.low)}" if ask.view == "below" else f"between {dv.level(ask.low)} and {dv.level(ask.high)}"
    return Made("fno.wizard", "Strategy wizard", ask.symbol, f"by {say.short_day(ask.day.isoformat())}", [f"{ask.symbol} {said}", f"On {say.day(ask.day.isoformat())}"], r, [Source("Option prices", _iso(w["at"]), provisional=w["live"])], w["live"], limits=("Amounts are for one lot, before charges.", *limits))


def expiry_trades(ask: ExpiryIn, reads: SimpleNamespace, cfg: dict, now: datetime) -> Made:
    d, r = reads.ideas(ask.symbol), Reading(asked=["the level picked"])
    idea = next((i for i in d["ideas"][ask.view] if i["risk"] == ask.risk), None) or next(iter(d["ideas"][ask.view][::-1]), None)
    expiry = _iso(d["expiry"])
    if idea and idea["legs"]:
        legs = [LegIn(right=x["right"], side=x["side"], strike=x["strike"], expiry=d["expiry"], lots=1, lot_size=x["lot_size"], entry=x["price"], iv=x["iv"]) for x in idea["legs"]]
        p = reads.payoff(PayoffIn(symbol=ask.symbol, spot=d["price"], now=d["at"], atm_iv=d["iv"], forwards={d["expiry"]: d["forward"]}, legs=legs, charged=False))
        dv.payoff(r, p, d["price"])
    else:
        r.gaps.append(Gap("DV_STRATEGY_001", "payoff of this level", "one of its options has no usable price"))
    result = reads.chain(ask.symbol, d["expiry"])
    a = analyse(result.chain, result.oi_baseline)
    dv.expected_move(r, a.expected_move, a.forward, a.atm_iv, expiry, "medium")
    return Made("fno.expirytrades", "Expiry trades", ask.symbol, f"by {say.short_day(expiry)}", [f"{ask.symbol} · {idea['name'] if idea else 'no level'}", f"Expiry {say.day(expiry)}"], r, [Source("Option prices", _iso(d["at"]), provisional=d["live"])], d["live"],
                limits=("For one lot, before charges.",))


def study(ask: StudyIn, reads: SimpleNamespace, cfg: dict, now: datetime) -> Made:
    s, r, index = reads.signals(ask.symbol), Reading(), ask.symbol in INDICES
    dv.big_move(r, s, CHECKS)
    try:
        held = reads.study(ask.symbol)
    except HTTPException:
        held = None
    dv.big_move_test(r, held, "NIFTY" if index else "stocks")
    limits = [] if s["in_hours"] else ["Signals only count between 9:30 am and 2:45 pm."]
    if held and (ask.symbol != "NIFTY" if index else ask.symbol not in held["held"]["by_stock"]):
        limits.append(f"{ask.symbol} itself was not in the test.")
    return Made("fno.study", "Big moves", ask.symbol, "on the last closed candle", [ask.symbol, f"5-minute candle closed {say.moment(s['closed'])}"], r, [Source("Candles", s["until"], provisional=s["live"])], s["live"], limits=tuple(limits))


def backtest(ask: TestIn, reads: SimpleNamespace, cfg: dict, now: datetime) -> Made:
    d, r = reads.backtest(BacktestIn(**ask.model_dump())), Reading()
    s = d["summary"]
    dv.backtest(r, s, d["verdict"], cfg)
    name = reads.strategy_names().get(ask.strategy, ask.strategy)
    limits = [f"{s['estimated']} of {s['trades']} exits used an estimated price."] if s and s["estimated"] else []
    return Made("fno.backtest", "Backtest", ask.symbol, f"from {say.day(_iso(d['first']))} to {say.day(_iso(d['last']))}", [f"{name} on {ask.symbol}", f"{say.day(_iso(d['first']))} to {say.day(_iso(d['last']))}, {d['sessions']} trading days"], r, [Source("Closing prices", _iso(d["last"]))], limits=tuple(limits))


# ── FII and DII ──

def _flow_day(reads: SimpleNamespace, day: date) -> tuple[dict, str]:
    days = [d for d in reads.flows() if d["who"]]
    d = next((d for d in days if d["day"] == day.isoformat()), None)
    if not d:
        raise DataUnavailable("No figures are stored for that day.")
    return d, days[-1]["day"]


def _split(segments: list[str]) -> list[str]:
    return [x for s in segments if s != "stocks" for x in (("ce", "pe") if s == "index_options" else (s,))]


def flow_summary(ask: FlowsIn, reads: SimpleNamespace, cfg: dict, now: datetime) -> Made:
    (d, newest), r = _flow_day(reads, ask.day), Reading()
    segments = _split(ask.segments)
    for s in segments:
        if len(ask.who) > 1:
            fl.listed(r, d, ask.who, s)
        for w in ask.who if len(ask.who) == 1 else (["fii"] if "fii" in ask.who else []):
            fl.one(r, d, w, s)
    fl.opposite(r, d, ask.who, [s for s in ask.segments if s != "stocks"])
    if "stocks" in ask.segments and {"fii", "dii"} & set(ask.who):
        fl.cash(r, [d], "on the day", runs=False)
    return Made("fno.flows.summary", "FII and DII", "FII, Pro, Client and DII", "on the day", [say.listed([fl.PEOPLE[w] for w in fl.PEOPLE if w in ask.who]), f"Close of {say.day(d['day'])}"], r, [Source("NSE’s evening figures", d["day"])], past=d["day"] < newest)


def flow_contracts(ask: ContractsIn, reads: SimpleNamespace, cfg: dict, now: datetime) -> Made:
    (d, newest), r = _flow_day(reads, ask.day), Reading()
    for s in ("index_futures", "ce", "pe"):
        fl.one(r, d, ask.who, s)
    fl.opposite(r, d, list(fl.PEOPLE), ["index_futures", "index_options"])
    return Made("fno.flows.contracts", "Futures and options", fl.PEOPLE[ask.who], "on the day", [fl.PEOPLE[ask.who], f"Close of {say.day(d['day'])}"], r, [Source("NSE’s evening figures", d["day"])], past=d["day"] < newest)


def _between(reads: SimpleNamespace, ask: DaysIn) -> tuple[list[dict], str]:
    every = reads.flows()
    days = [d for d in every if ask.start.isoformat() <= d["day"] <= ask.end.isoformat()]
    if not days:
        raise DataUnavailable("No figures are stored for these dates.")
    return days, every[-1]["day"]


def _over(days: list[dict]) -> str:
    a, z = days[0]["day"], days[-1]["day"]
    return f"from {(say.short_day if a[:4] == z[:4] else say.day)(a)} to {say.short_day(z)}" if a != z else f"on {say.short_day(z)}"


def flow_cash(ask: DaysIn, reads: SimpleNamespace, cfg: dict, now: datetime) -> Made:
    (days, newest), r = _between(reads, ask), Reading()
    days = [d for i, d in enumerate(days) if d["cash"] or any(x["cash"] for x in days[:i])]  # the store starts later than the contracts do
    if not days:
        raise DataUnavailable("No cash figures are stored for these dates.")
    fl.cash(r, days, _over(days))
    return Made("fno.flows.cash", "Cash market", "FII and DII", _over(days), ["FII and DII, shares", f"{_over(days)[0].upper()}{_over(days)[1:]}"], r, [Source("NSE’s evening figures", days[-1]["day"])], past=days[-1]["day"] < newest,
                limits=("Months are totals of their stored days; the first and the running month are not complete.",) if ask.monthly else ())


def flow_history(ask: DaysIn, reads: SimpleNamespace, cfg: dict, now: datetime) -> Made:
    (days, newest), r = _between(reads, ask), Reading()
    held = [d for d in days if d["who"]]
    if not held:
        raise DataUnavailable("No figures are stored for these dates.")
    for s in ("index_futures", "ce", "pe"):
        fl.one(r, held[-1], "fii", s)
    fl.cash(r, days, _over(days))
    return Made("fno.flows.history", "FII history", "FII", _over(days), ["FII, day by day", f"{_over(days)[0].upper()}{_over(days)[1:]}"], r, [Source("NSE’s evening figures", held[-1]["day"])], past=held[-1]["day"] < newest,
                limits=(f"What is held is that of {say.short_day(held[-1]['day'])}, the last day in the table.",))


# ── calendar ──

def _calendar(id: str, title: str, head: list[str], r: Reading, page: dict, key: tuple[str, ...], limits: tuple[str, ...] = ()) -> Made:
    at = max((v for k, v in page["updated"].items() if k in key), default=None)
    return Made(id, title, "The calendar", "ahead", head, r, [Source("the app’s calendar", at, dated=True)], limits=limits)


def economic(ask: EconomicIn, reads: SimpleNamespace, cfg: dict, now: datetime) -> Made:
    page, r = reads.events(), Reading()
    rows = [e for e in page["economy"] if e["country"] in ask.countries and e["impact"] in ask.impacts and ask.start.isoformat() <= e["at"][:10] <= ask.end.isoformat()]
    if not rows:
        dv.add(r, "CA_EVENTS_001", "EMPTY", "events", "high")
    else:
        high = [e for e in rows if e["impact"] == "High"]
        dv.add(r, "CA_EVENTS_001", "RELEASES", "events", "high", {"count": str(len(rows)), "high": str(len(high))}, {}, [dv.Row(e["name"], say.short_day(e["at"][:10]), " · ".join(t for t in (e["country"], "usual date, not confirmed" if e["usual"] else "") if t)) for e in high if e["at"] > now.isoformat()][:8] or [dv.Row("High-impact", str(len(high)))])
        if ahead := next((e for e in rows if not e["all_day"] and datetime.fromisoformat(e["at"]) > now), None):
            dv.add(r, "CA_EVENTS_001", "NEXT", "events", "high", {"event": f"{ahead['name']} {({'IN': 'of India', 'US': 'of the US', 'CN': 'of China'})[ahead['country']]}", "date": say.moment(ahead["at"])}, {}, [dv.Row(k, v) for k, v in (("Period", ahead["period"]), ("Expected", ahead["expected"]), ("Previous", ahead["previous"])) if v] or [dv.Row("Impact", ahead["impact"])], "next")
    return _calendar("fno.calendar.economic", "Economic calendar", ["Economic releases", f"{say.day(ask.start.isoformat())} to {say.day(ask.end.isoformat())}"], r, page, ("figures", "forecasts"), ("Dates marked as usual are estimates.",) if any(e["usual"] for e in rows) else ())


def results(ask: ResultsIn, reads: SimpleNamespace, cfg: dict, now: datetime) -> Made:
    page, r, words = reads.events(), Reading(), ask.text.strip().lower()
    rows = [s for s in page["stocks"] if ask.start.isoformat() <= s["day"] <= ask.end.isoformat() and s["kind"] in ask.kinds and (not ask.sectors or s["sector"] in ask.sectors) and (not ask.liquid or s["liquid"]) and (not words or words in f"{s['symbol']} {s['name']}".lower())]
    if not rows:
        dv.add(r, "CA_EVENTS_001", "EMPTY", "events", "high")
    else:
        kinds, days = {}, {}
        for s in rows:
            kinds[s["kind"]], days[s["day"]] = kinds.get(s["kind"], 0) + 1, days.get(s["day"], 0) + 1
        dv.add(r, "CA_EVENTS_001", "COMPANIES", "events", "high", {"count": str(len(rows)), "names": str(len({s["symbol"] for s in rows})), "results": str(kinds.get("Results", 0))}, {}, [dv.Row(k, str(n)) for k, n in sorted(kinds.items(), key=lambda x: -x[1])])
        busy = max(days, key=lambda d: (days[d], d))
        if len(days) > 1 and list(days.values()).count(days[busy]) == 1:
            dv.add(r, "CA_EVENTS_001", "BUSIEST", "events", "medium", {"date": say.short_day(busy), "count": str(days[busy])}, {}, [dv.Row(say.short_day(d), str(n)) for d, n in sorted(days.items(), key=lambda x: -x[1])[:5]], "busiest")
    return _calendar("fno.calendar.results", "Stock results calendar", ["Results, dividends, splits and bonuses", f"{say.day(ask.start.isoformat())} to {say.day(ask.end.isoformat())}"], r, page, ("stocks", "results", "actions"))


def holidays(ask: HolidaysIn, reads: SimpleNamespace, cfg: dict, now: datetime) -> Made:
    page, r, today = reads.events(), Reading(), now.date()
    ahead = [h for h in page["holidays"] if h["country"] == "IN" and h["day"] >= today.isoformat() and date.fromisoformat(h["day"]).weekday() < 5]
    if ahead:
        n = (date.fromisoformat(ahead[0]["day"]) - today).days
        dv.add(r, "CA_EVENTS_001", "HOLIDAY", "events", "high", {"name": ahead[0]["name"], "date": say.day(ahead[0]["day"]), "days": f"{n} day{'' if n == 1 else 's'}"}, {}, [dv.Row(h["name"], say.day(h["day"])) for h in ahead[:5]])
        rest = [h for h in ahead[1:] if h["day"][:4] == ahead[0]["day"][:4] == str(today.year)]
        if rest:
            dv.add(r, "CA_EVENTS_001", "HOLIDAYS", "events", "medium", {"count": str(len(rest))}, {}, [dv.Row(h["name"], say.day(h["day"])) for h in rest[:8]], "rest")
    else:
        dv.add(r, "CA_EVENTS_001", "EMPTY", "events", "high")
    return _calendar("fno.calendar.holidays", "Market holidays", ["Days NSE and BSE are closed", f"From {say.day(today.isoformat())}"], r, page, ("holidays",), ("An expiry that falls on a holiday moves to the trading day before.", *(() if not ask.us else ("US holidays are listed on the page but not read here.",))))


# ── the person's own pages ──

def watchlist(ask: ListIn, reads: SimpleNamespace, cfg: dict, now: datetime) -> Made:
    w, r = reads.watch(ask.list), Reading()
    # change is per day for a name; a set of contracts has its own price and the one before
    changes = [None if not x or x.get("price") is None or not x.get("before") else x["price"] / x["before"] - 1 if x["before"] > 0 else x["price"] - x["before"] for x in w["items"].values()]
    r.asked.append("the prices")
    if changes:
        dv.moves(r, changes)
    else:
        r.gaps.append(Gap("DV_LIST_COUNTS_001", "reading of the list", "the list is empty", False))
    days = [x["day"] for x in w["items"].values() if x and x.get("day")]
    at = now.isoformat() if w["live"] else max(days, default=None) or reads.newest()
    return Made("fno.my.watchlist", "Watchlist", "Your list", "since the close before", [reads.list_name(ask.list), f"{len(changes)} item{'' if len(changes) == 1 else 's'}"], r, [Source("Prices", at, provisional=w["live"])], w["live"], limits=tuple(w["errors"]))


def _near_iv(u: dict) -> float | None:
    return next((v for _, v in sorted(u["atm_iv"].items()) if v), None)


def _own(r: Reading, label: str, rows: list[dict], u: dict | None, reads: SimpleNamespace, charged: bool, booked: float, now: datetime) -> tuple[str, ...]:
    """The payoff of one name's open rows, asked exactly as the page asks it."""
    symbol, p = rows[0]["symbol"], None
    if u and all(x["avg"] is not None and x["price"] is not None for x in rows) and len(rows) <= 20:
        legs = [LegIn(right=x["right"], side="BUY" if x["qty"] > 0 else "SELL", strike=x["strike"], expiry=x["expiry"], lots=1, lot_size=abs(x["qty"]), entry=round(x["avg"], 2), iv=x["iv"]) for x in rows]
        p = reads.payoff(PayoffIn(symbol=symbol, spot=u["spot"], now=u["captured_at"], atm_iv=_near_iv(u), forwards=u["forwards"], legs=legs, charged=charged, booked=round(booked, 2)))
    first = min(x["expiry"] for x in rows if x["right"] != "FUT") if any(x["right"] != "FUT" for x in rows) else None
    share = first if symbol not in INDICES and first and (first - now.date()).days <= DELIVERY_DAYS else None
    dv.held(r, dv.Held(label, u and u["spot"], p, share.isoformat() if share else None), now.date())
    return p.warnings if p else ()


def _sum(rows: list[dict], key: str) -> float | None:
    """As `sum` in frontend/src/pages/fno/portfolios.ts, but nothing when any open row lacks it."""
    return None if any(x[key] is None for x in rows if x["qty"]) else sum(x[key] or 0 for x in rows)


def positions(ask: HeldIn, reads: SimpleNamespace, cfg: dict, now: datetime) -> Made:
    b, r, off = reads.held(), Reading(asked=["the open contracts"]), set(ask.off)
    rows = [x for x in b["rows"] if x["key"] not in off]
    open_ = [x for x in rows if x["qty"] and not x["expired"]]
    dv.book(r, len(open_), len({x["symbol"] for x in open_}), _sum(rows, "unbooked"), sum(x["booked"] for x in rows), _sum(open_, "theta"))
    limits: list[str] = list(b["errors"])
    for symbol in dict.fromkeys(x["symbol"] for x in open_):
        r.asked.append(f"payoff of {symbol}")
        limits += _own(r, symbol, [x for x in open_ if x["symbol"] == symbol], b["underlyings"].get(symbol), reads, False, sum(x["booked"] for x in rows if x["symbol"] == symbol), now)
    if off:
        limits.append("Rows whose tick is off are left out.")
    if b["others"]:
        limits.append(f"{b['others']} open positions in other instruments are not read.")
    stamps = [_iso(u["captured_at"]) for u in b["underlyings"].values()]
    live = any(u["live"] for u in b["underlyings"].values())
    return Made("fno.my.positions", "Positions", "Your account", "now", ["Your Kite account, read only", f"{len(open_)} open contract{'' if len(open_) == 1 else 's'}"], r, [Source("Option prices", max(stamps, default=now.isoformat()), provisional=live)], live,
                limits=("Before charges. Profit typed in by hand is not counted.", *dict.fromkeys(limits)))


def drafts(ask: DraftsIn, reads: SimpleNamespace, cfg: dict, now: datetime) -> Made:
    doc, r, off = reads.drafts(), Reading(asked=["the drafts"]), set(ask.off)
    chosen = [p for p in doc.portfolios if ask.portfolio in (None, "", p.id)]
    if not chosen:
        raise DataUnavailable("There is nothing in your drafts yet.")
    values = reads.draft_values(ask.portfolio or None)
    one = chosen[0] if ask.portfolio else None
    rows, open_, limits = [], [], list(values["errors"])
    for p in chosen:
        for s in p.strategies:
            mine = [x for x in values["positions"].get(s.id, []) if p.id not in off and f"{s.id}|{x['key']}" not in off]
            live = [x for x in mine if x["qty"] and not x["expired"]]
            rows, open_ = rows + mine, open_ + live
            if one:
                for symbol in dict.fromkeys(x["symbol"] for x in live):
                    r.asked.append(f"payoff of {s.name}")
                    limits += _own(r, s.name if len({x["symbol"] for x in live}) == 1 else f"{s.name}, {symbol}", [x for x in live if x["symbol"] == symbol], values["underlyings"].get(symbol), reads, True, 0, now)
    booked = sum(x["booked"] - (x["charges"] if ask.net else 0) for x in rows)
    dv.book(r, len(open_), len({x["symbol"] for x in open_}), _sum(rows, "unbooked"), booked, _sum(open_, "theta"))
    if off:
        limits.append("Rows whose tick is off are left out.")
    if not one:
        limits.append("Open a portfolio for the payoff of each of its strategies.")
    stamps, live_ = [_iso(u["captured_at"]) for u in values["underlyings"].values()], any(u["live"] for u in values["underlyings"].values())
    return Made("fno.my.drafts", "Drafts", "Your drafts", "now", [one.name if one else f"{len(chosen)} portfolios", "Drafts, never sent to a broker"], r, [Source("Option prices", max(stamps, default=now.isoformat()), provisional=live_)], live_,
                limits=("Booked amounts are after charges." if ask.net else "Booked amounts are before charges.", *dict.fromkeys(limits)))


def orders(ask: OrdersIn, reads: SimpleNamespace, cfg: dict, now: datetime) -> Made:
    book, r = reads.day_book(), Reading(asked=["orders", "stop orders", "alerts"])
    dv.orders(r, book["rows"])
    try:
        active = [x for x in reads.stops() if x["status"] == "active"]
        if active:
            dv.add(r, "DK_ORDERS_001", "STOPS", "waiting", "medium", {"count": str(len(active))}, {}, [dv.Row(x["symbol"], say.listed([say.grouped(t, 2) for t in x["triggers"]]), "triggers at") for x in active[:8]], "stops")
    except DataUnavailable as e:
        r.gaps.append(Gap("DK_ORDERS_001", "stop orders", str(e).rstrip(".")))
    try:
        alerts = reads.alerts()
        if alerts:
            on = [x for x in alerts if x["enabled"]]
            dv.add(r, "DK_ORDERS_001", "ALERTS", "waiting", "medium", {"on": str(len(on)), "off": str(len(alerts) - len(on))}, {}, [dv.Row(x["name"], "on" if x["enabled"] else "off", x["why"] or "") for x in alerts[:8]], "alerts")
    except DataUnavailable as e:
        r.gaps.append(Gap("DK_ORDERS_001", "alerts", str(e).rstrip(".")))
    return Made("fno.my.orders", "Orders", "Your account", "today", ["Your Kite account, read only", say.day(now.date().isoformat())], r, [Source("Kite’s order book", _iso(book["at"]), provisional=True)], True)


PAGES: dict[str, tuple[type[BaseModel], Callable]] = {
    "overview": (ChainIn, _chain_page("fno.overview", "Overview")), "chain": (ChainIn, _chain_page("fno.chain", "Option chain")), "stock": (ChainIn, _chain_page("fno.stock", "Stock data")),
    "volatility": (VolatilityIn, volatility), "iv": (IvChartIn, iv_chart), "market": (MarketIn, market), "screener": (ScreenIn, screener), "technical": (TechnicalIn, technical),
    "live": (LiveIn, _charts("fno.live", "Live charts")), "straddles": (LiveIn, _charts("fno.straddles", "Straddles")),
    "strategy": (StrategyPageIn, strategy), "wizard": (WizardIn, wizard), "expiry": (ExpiryIn, expiry_trades), "study": (StudyIn, study), "backtest": (TestIn, backtest),
    "flows-summary": (FlowsIn, flow_summary), "flows-contracts": (ContractsIn, flow_contracts), "flows-cash": (DaysIn, flow_cash), "flows-history": (DaysIn, flow_history),
    "calendar-economic": (EconomicIn, economic), "calendar-results": (ResultsIn, results), "calendar-holidays": (HolidaysIn, holidays),
    "my-watchlist": (ListIn, watchlist), "my-held": (HeldIn, positions), "my-drafts": (DraftsIn, drafts), "my-day": (OrdersIn, orders),
}


def explain(name: str, ask: BaseModel, reads: SimpleNamespace) -> dict:
    cfg, now = settings.defaults(), reads.now()
    made = PAGES[name][1](ask, reads, cfg, now)
    known = [s.as_of for s in made.sources if s.as_of]
    stamp = known[0] if known else now.isoformat()
    behind = 0 if made.past or name.startswith("calendar") or not known else sessions_since(stamp[:10], now.date(), reads.closed())
    page = Page(id=made.page, title=made.title, instrument=made.instrument, window=made.window, head=made.head, filters=ask.model_dump(mode="json"), data_timestamp=stamp, live=made.live)
    return build.record(page, made.reading, made.sources, cfg, now, behind, list(made.limits))


def add_routes(app: FastAPI, reads: SimpleNamespace) -> None:
    def route(name: str, model: type[BaseModel]) -> None:
        def answer(body) -> dict:
            return explain(name, body, reads)
        answer.__annotations__["body"] = model  # each page takes its own choices
        app.post(f"/insights/{name}", name=f"explain {name}")(answer)
    for name, (model, _) in PAGES.items():
        route(name, model)
