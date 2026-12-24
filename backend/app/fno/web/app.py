"""The F&O pages' API, mounted at /api/fno (app/fno/mount.py). Routes read, calculate, or save drafts; none trades.

The main app's sign-in stands in front of every route, and its Broker settings hold the Kite and Dhan logins."""
from __future__ import annotations

import json
import time
import threading
from dataclasses import asdict
from functools import lru_cache
from datetime import date, datetime, timedelta
from pathlib import Path
from types import ModuleType
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from ..analysis import daybook, daybrief, drafts, expirytrades, flows, history, patterns, screener, timecharts, watch, wizard
from ..analysis import signals as tech
from ..analysis.bigmove import Costs
from ..analysis.bigmove_view import picture
from ..analysis.chain import STALE_AFTER, ChainAnalysis, OptionView, analyse
from ..analysis.payoff import MAX_LEGS, Leg, analyse_payoff
from ..analysis.pricing import IST, implied_vol, years_to_expiry
from ..config import load_config
from ..marketdata import events
from ..marketdata.candles import CandleStore
from ..marketdata.eod import VIX
from ..marketdata.flows import FlowStore
from ..marketdata.hourly import HourlyCandles
from ..marketdata.live import LiveCharts, Need, daily_board
from ..marketdata.minutes import MinuteStore, SavedCharts
from ..marketdata.models import INDICES, DataUnavailable
from ..marketdata.service import MarketService, Result
from .desk import LISTS, Desk, DeskStore
from .drafts import Changed, Drafts, DraftStore
from app.insights.rules.oi_held import Option

from .explain import OiChangeIn, OiFuturesIn, OiOptionsIn, OiStrikesIn, OiTotalIn, oi_change, oi_futures, oi_options, oi_strikes, oi_total

CONFIG = Path(__file__).parents[1] / "config" / "default.toml"
SIGNAL_REFRESH = 20  # seconds between candle requests for one symbol
SIGNAL_DAYS = 30  # history fetched for a symbol seen for the first time


class LegIn(BaseModel):
    right: Literal["CE", "PE", "FUT"]
    side: Literal["BUY", "SELL"]
    strike: float = Field(ge=0, lt=1e7)
    expiry: date
    lots: int = Field(ge=1, le=1000)
    lot_size: int = Field(ge=1, le=10_000_000)  # a draft's net quantity arrives as one lot
    entry: float = Field(ge=0, lt=1e7)
    iv: float | None = Field(default=None, gt=0, le=5)
    iv_shift: float = Field(default=0, ge=-5, le=5)


class PayoffIn(BaseModel):
    symbol: str
    spot: float = Field(gt=0, lt=1e7)
    now: datetime
    atm_iv: float | None = Field(default=None, gt=0, le=5)
    forwards: dict[date, float] = {}
    legs: list[LegIn] = Field(min_length=1, max_length=MAX_LEGS)
    days_ahead: int = Field(default=0, ge=0, le=2000)
    iv_shift: float = Field(default=0, ge=-0.5, le=0.5)
    target: float | None = Field(default=None, gt=0, lt=1e7)
    interval: float | None = Field(default=None, gt=0, lt=1e6)
    charged: bool = True
    booked: float = Field(default=0, ge=-1e10, le=1e10)


class LegsIn(BaseModel):
    symbol: str
    legs: list[LegIn] = Field(min_length=1, max_length=MAX_LEGS)


class ChartLeg(BaseModel):
    right: Literal["CE", "PE"]
    strike: float = Field(gt=0, lt=1e7)
    expiry: date
    lots: int = Field(ge=-100, le=100)  # sold ones are minus


class StrategyIn(BaseModel):
    """Fixed options, or with no legs a straddle that follows the at-the-money strike. No expiry means the nearest one."""
    expiry: date | None = None
    legs: list[ChartLeg] | None = Field(default=None, min_length=1, max_length=8)


class OiIn(BaseModel):
    expiries: list[date] | None = Field(default=None, max_length=40)  # none means the nearest one
    strikes: list[float] | None = Field(default=None, max_length=1000)  # none means every strike


class StrikesIn(OiIn):
    """Open interest of every strike at two moments, each as one of the times in `at`. No start means the close before."""
    start: str | None = Field(default=None, max_length=40)
    end: str | None = Field(default=None, max_length=40)


class IvIn(BaseModel):
    expiry: date | None = None
    strikes: list[float] | None = Field(default=None, max_length=5)  # none means at the money


Roll = Literal["week", "next_week", "month", "next_month"]


class RollingIn(BaseModel):
    """Open interest day by day of whatever was the current or next week or month then."""
    options: list[Roll] = Field(default=[], max_length=4)
    futures: list[Roll] = Field(default=[], max_length=2)


class ChartsIn(BaseModel):
    """The time charts wanted. Any that is left out is not worked out."""
    symbol: str
    every: Literal["1m", "5m", "15m", "30m", "1h", "1d"]
    years: int = Field(default=1, ge=1, le=5)  # for one point a day
    strategies: list[StrategyIn] = Field(default=[], max_length=16)
    oi: OiIn | None = None
    oi_change: OiIn | None = None
    pcr: OiIn | None = None
    by_strike: StrikesIn | None = None
    rolling: RollingIn | None = None  # for one point a day
    future_price: bool = False
    max_pain: IvIn | None = None
    futures: list[date] | None = Field(default=None, max_length=3)
    futures_change: list[date] | None = Field(default=None, max_length=3)
    iv: IvIn | None = None
    ivp: IvIn | None = None
    vix: bool = False


class Timing(BaseModel):
    """When a backtest opens and closes trades. The rest is checked by `backtest.Rules`."""
    min_days: int = Field(default=2, ge=1, le=60)
    max_days: int = Field(default=10, ge=1, le=60)
    exit_days: int = Field(default=0, ge=0, le=59)
    stop: float | None = Field(default=None, gt=0, le=20)
    target: float | None = Field(default=None, gt=0, le=20)
    hold: int | None = Field(default=None, ge=1, le=60)
    spread: float = Field(default=0.01, ge=0, le=0.2)
    signal: str = "any"


class BacktestIn(Timing):
    symbol: str
    since: date | None = None  # leave out trades opened before this day
    strategy: str
    deltas: list[float] = Field(min_length=1, max_length=4)


class CompareIn(Timing):
    symbol: str
    since: date | None = None


def _backtest() -> ModuleType:
    """Loaded when first used: optopsy is optional and takes a second or two to import."""
    try:
        from ..analysis import backtest
    except ImportError as e:
        raise DataUnavailable("Backtests need the optopsy library. Install it with: pip install -e '.[backtest]'") from e
    return backtest


def _view(v: OptionView | None, live: bool, now: datetime, timed: bool = True) -> dict | None:
    """`timed`: the source says when each option last traded. Dhan and NSE do not, so nothing is called old there."""
    if v is None:
        return None
    q = v.quote
    return {
        "symbol": q.symbol, "lot_size": q.lot_size, "ltp": q.ltp, "bid": q.bid, "ask": q.ask,
        "volume": q.volume, "oi": q.oi, "price": v.price, "price_basis": v.price_basis, "iv": v.iv,
        "change": v.change, "oi_change": v.oi_change, "buildup": v.buildup, "spread_pct": v.spread_pct,
        "ltp_change": q.ltp - q.prev_close if q.ltp and q.prev_close and q.volume else None, "chance": v.chance,
        # A last trade this old may be far from where the option is quoted now.
        "stale": bool(q.ltp and live and timed and (not q.last_trade_time or now - q.last_trade_time > STALE_AFTER)),
        **({k: getattr(v.greeks, k) for k in ("delta", "gamma", "theta", "vega")} if v.greeks
           else dict.fromkeys(("delta", "gamma", "theta", "vega"))),
    }


def options_of(result: Result) -> list[Option]:
    """The chain as the Explain rules read it."""
    a, c = analyse(result.chain, result.oi_baseline), result.chain
    timed = any(q.last_trade_time for q in c.quotes)
    return [Option(right, r.strike, v.price, v.price - v.change if v.price is not None and v.change is not None else None, v.quote.oi, v.quote.oi - v.oi_change if v.oi_change is not None else None,
                   _view(v, c.live, c.captured_at, timed)["stale"]) for r in a.rows for right, v in (("CE", r.call), ("PE", r.put)) if v]


def chain_json(result: Result, a: ChainAnalysis) -> dict:
    c = a.snapshot
    timed = any(q.last_trade_time for q in c.quotes)
    return {
        "symbol": c.underlying, "kind": "index" if c.underlying in INDICES else "stock",
        "source": c.source, "live": c.live, "captured_at": c.captured_at, "notes": result.notes,
        "expiry": c.expiry, "expiries": c.expiries, "spot": c.spot, "prev_close": c.prev_close, "today": c.today, "vix_prev": c.vix_prev, "atm_iv_change": a.atm_iv_change,
        "future": asdict(c.future) if c.future else None, "vix": c.vix,
        "forward": a.forward, "forward_basis": a.forward_basis, "days": a.years * 365,
        "atm_strike": a.atm_strike, "atm_iv": a.atm_iv, "straddle": a.straddle,
        "expected_move": a.expected_move, "pcr_oi": a.pcr_oi, "pcr_volume": a.pcr_volume,
        "max_pain": a.max_pain, "call_oi": a.call_oi, "put_oi": a.put_oi,
        "call_wall": a.call_wall, "put_wall": a.put_wall,
        "oi_change_basis": result.oi_basis,
        "rows": [{"strike": r.strike, "iv": r.iv, "iv_change": r.iv_change,
                  **{side: _view(v, c.live, c.captured_at, timed) for side, v in (("call", r.call), ("put", r.put))}} for r in a.rows],
    }


def _usual_day(days) -> str | None:
    """The day most names are at: one exchange can publish hours before the other."""
    held = list(days)
    return max(set(held), key=held.count) if held else None


def _live_row(row: dict, day: dict | None, month: dict | None) -> dict:
    ivs = []
    if month and month["strike"]:
        years = years_to_expiry(month["at"], date.fromisoformat(month["expiry"]))
        ivs = [v for side in ("CE", "PE") if month[side] and (v := implied_vol(side, month[side], month["price"], month["strike"], years))]
    return screener.refreshed(row, day, month, sum(ivs) / len(ivs) if ivs else None)


def create_app(data: Path, service: MarketService) -> FastAPI:
    """`data` is the folder with the exchange files, candles, drafts and watchlists."""
    config = load_config(CONFIG)
    app = FastAPI(title="Options analysis", docs_url=None, redoc_url=None, openapi_url=None)

    @app.exception_handler(DataUnavailable)
    def unavailable(_: Request, e: DataUnavailable) -> JSONResponse:
        return JSONResponse({"detail": str(e)}, status_code=503)

    @app.get("/status")
    def status() -> dict:
        return {
            # `account`: logged in, for positions, orders, funds and margin. `connected`: it also gives prices (a paid plan of Zerodha's).
            "kite": {"configured": bool(service.kite and service.kite.configured), "account": bool(service.kite and service.kite.connected), "connected": bool(kite())},
            "dhan": {"configured": bool(service.dhan and service.dhan.configured), "connected": bool(service.dhan and service.dhan.gives_prices),
                     "problem": service.dhan.problem if service.dhan else None},
            "nse": {"connected": bool(service.nse and service.nse.gives_prices), "problem": service.nse.problem if service.nse else None},
            "study": study_file.exists(), "closes": service.eod.coverage(),
            "minutes": saved.store.status(),  # NSE's prices saved every minute by a job of its own (marketdata/record.py)
        }

    @app.get("/underlyings")
    def underlyings() -> list[dict]:
        return [asdict(u) for u in service.underlyings()]

    @app.get("/expiries")
    def expiries(symbol: str) -> list[date]:
        return service.expiries(symbol)

    @app.get("/chain")
    def chain(symbol: str, expiry: date) -> dict:
        result = service.chain(symbol, expiry)
        return chain_json(result, analyse(result.chain, result.oi_baseline))

    def back(days: int) -> str:
        """The first day wanted when only the last `days` calendar days are, counted from the newest stored day."""
        last = service.eod.coverage()["last"]
        return (date.fromisoformat(last) - timedelta(days=days)).isoformat() if last else ""

    @app.get("/history")
    def symbol_history(symbol: str, expiry: date, years: Annotated[int, Query(ge=1, le=5)] = 1) -> dict:
        since = back(366 * years + 60)  # a little longer, so 20-day volatility is known from the first day shown
        daily, by_expiry = (f(symbol, since).get(symbol, []) for f in (service.eod.daily, service.eod.by_expiry))
        if not daily:
            raise DataUnavailable(f"There is no price history stored for {symbol}.")
        days = history.series(daily, by_expiry)
        first = back(366 * years)
        return {"days": [d for d in days if d["day"] >= first], "standing": history.standing(days, years),
                "term": history.term_structure(by_expiry), "expiry_oi": history.expiry_oi(daily, by_expiry, expiry.isoformat()),
                "scorecard": [x for x in history.scorecard(daily, by_expiry) if x["start"] >= first]}

    @app.get("/iv-chart")
    def iv_chart(symbol: str) -> dict:
        daily, by_expiry = (f(symbol).get(symbol, []) for f in (service.eod.daily, service.eod.by_expiry))
        if not daily:
            raise DataUnavailable(f"There is no price history stored for {symbol}.")
        return {"symbol": symbol, "lot": by_expiry[-1][2] if by_expiry else None,
                "days": history.iv_chart(daily, by_expiry, service.eod.candles(symbol))}

    @lru_cache(maxsize=1)
    def past_year(files: int) -> tuple[dict, dict]:  # for every symbol, which takes about a second to read
        since = back(400)
        return service.eod.daily(since=since), service.eod.by_expiry(since=since)

    def kite():
        """Kite as a source of prices: logged in, with a key that is allowed quotes and candles."""
        return service.kite if service.kite and service.kite.gives_prices else None

    def account(what: str):
        """Kite as the person's account, which needs only the login."""
        if not (service.kite and service.kite.connected):
            raise DataUnavailable(f"Log in to Kite to see {what}.")
        return service.kite

    asked: dict[object, tuple[float, object]] = {}
    asking = threading.Lock()

    def at_most_every(seconds: float, key: object, ask):
        """One answer shared by every tab, so a page left open cannot use up the broker's request limit."""
        with asking:
            held = asked.get(key)
            if not held or time.monotonic() - held[0] >= seconds:
                held = asked[key] = time.monotonic(), ask()
            return held[1]

    @lru_cache(maxsize=1)
    def screen_basis(stamp: tuple[int, int]) -> tuple:
        since = back(400)
        daily, by_expiry = service.eod.daily(since=since), service.eod.by_expiry(since=since)
        return history.screen(daily, by_expiry), daily, by_expiry, service.eod.newest(), service.eod.last_contracts(), service.eod.volumes(since)

    @lru_cache(maxsize=6)
    def screened(month: str, stamp: tuple[int, int]) -> list[dict]:
        return screener.rows(month, *screen_basis(stamp))

    def coming() -> tuple[dict, dict, dict]:
        """symbol -> (name, sector), next results day and next company event of the next 30 days. Empty until the calendars are in."""
        try:
            stocks = event_page()["stocks"]
        except DataUnavailable:
            return {}, {}, {}
        today, results, events_soon = datetime.now(IST).date(), {}, {}
        for r in stocks:
            if r["day"] >= today.isoformat():
                if r["kind"] == "Results":
                    results.setdefault(r["symbol"], r["day"])
                if r["day"] <= (today + timedelta(days=30)).isoformat():
                    events_soon.setdefault(r["symbol"], {"day": r["day"], "kind": r["kind"], "detail": r["detail"]})
        return (calendar_store.read() or {}).get("sectors", {}).get("data", {}), results, events_soon

    @app.get("/screener")
    def screen_page(month: Annotated[str | None, Query(pattern=r"^\d{4}-\d\d$")] = None) -> dict:
        """Every F&O name for one monthly expiry: the last close, or live prices for what Kite can give in a few requests."""
        stamp = service.eod.stamp()
        listed = screener.months(screen_basis(stamp)[3])
        if not listed:
            raise DataUnavailable("No closing prices of futures are stored yet. They are downloaded while the dashboard runs; try again in a few minutes.")
        month = month if month in listed else listed[0]
        rows, note, at = screened(month, stamp), None, None
        liquid = len([r for r in rows if r["turnover"] and r["liquid"]])
        if source := kite():
            names = [r["symbol"] for r in rows]
            try:
                days, futures = at_most_every(20, ("screener", month), lambda: (source.days(names), source.month(names, month)))
                rows, at = [_live_row(r, days.get(r["symbol"]), futures.get(r["symbol"])) for r in rows], max((q["at"] for q in futures.values()), default=None)
                liquid = screener.mark_liquid(rows)
            except DataUnavailable as e:
                note = f"{e} These are the closing prices."
        names, results, soon = coming()
        return {"month": month, "months": listed, "live": at is not None, "at": at, "note": note, "day": _usual_day(r["day"] for r in rows), "liquid": liquid,
                "rows": [{**{k: v for k, v in r.items() if k not in screener.INTERNAL}, "name": names.get(r["symbol"], ["", ""])[0], "sector": "Index" if r["symbol"] in INDICES else names.get(r["symbol"], ["", "Not listed"])[1],
                          "result": results.get(r["symbol"]), "event": soon.get(r["symbol"])} for r in rows]}

    @lru_cache(maxsize=1)
    def adjusted(stamp: tuple[int, int]) -> dict[str, list[tech.Dated]]:
        """symbol -> daily candles on today's share count, for the names still in the F&O list."""
        daily, lots, candles, out = service.eod.daily(), service.eod.lots(), service.eod.all_candles(), {}
        for symbol, days in daily.items():
            if (date.fromisoformat(max(service.eod.coverage()["last"], days[-1][0])) - date.fromisoformat(days[-1][0])).days > 7:
                continue
            factors = dict(zip((d[0] for d in days), history.split_factors(days, lots.get(symbol, []))))
            out[symbol] = [(d, tuple(p * factors.get(d, 1.0) for p in bar)) for d, bar in candles.get(symbol, {}).items()]
        return out

    def with_today() -> tuple[dict[str, list[tech.Dated]], dict[str, dict], str | None]:
        bars, days = adjusted(service.eod.stamp()), {}
        if source := kite():
            try:
                days = at_most_every(60, "days", lambda: source.days(sorted(bars)))
            except DataUnavailable as e:
                return bars, {}, f"{e} These are signals of the last stored close."
        return {s: [*b, (days[s]["day"], days[s]["bar"])] if s in days and b and days[s]["day"] > b[-1][0] else b for s, b in bars.items()}, days, None

    technicals: dict = {}

    @app.get("/technical")
    def technical() -> dict:
        """Prices that met a moving average and candle patterns of every name: by day, week and month."""
        stamp, bars, days, note = service.eod.stamp(), *with_today()
        key = stamp, max((d["day"] for d in days.values()), default=""), round(asked.get("days", (0,))[0]) if days else 0
        if technicals.get("key") != key:
            technicals.update(key=key, rows=[{"symbol": s, **x} for s, b in bars.items() if b for f in ("D", "W", "M") for x in tech.recent(b, f, s in INDICES)])
        sectors, _, _ = coming()
        fifty = set((calendar_store.read() or {}).get("nifty50", {}).get("data", []))
        return {"day": _usual_day(b[-1][0] for b in bars.values() if b), "live": bool(days), "note": note, "rows": technicals["rows"],
                "symbols": {s: {"price": b[-1][1][3], "change": b[-1][1][3] / b[-2][1][3] - 1 if len(b) > 1 else None,
                                "sector": "Index" if s in INDICES else sectors.get(s, ["", "Not listed"])[1], "nifty50": s in fifty} for s, b in bars.items() if b}}

    hourly = HourlyCandles()

    def hours() -> tuple[dict[str, list[tech.Dated]], dict | None]:
        if not (source := kite()):
            raise DataUnavailable("Hourly signals need prices within the day. Log in to Kite to see them.")
        return hourly.read(source, sorted(adjusted(service.eod.stamp())), datetime.now(IST))

    @app.get("/technical/hours")
    def technical_hours() -> dict:
        bars, loading = hours()
        return {"rows": [{"symbol": s, **x} for s, b in bars.items() if b for x in tech.recent(b, "H", s in INDICES)], "loading": loading, "error": hourly.error}

    @app.get("/technical/record")
    def technical_record(symbol: str, frame: Literal["H", "D", "W", "M"], kind: Literal["ma", "candle"], name: str) -> dict:
        """The chart behind one signal, and what the price did after each earlier one."""
        if name not in ({str(n) for n in tech.AVERAGES} if kind == "ma" else {*tech.MAIN, *tech.MORE}):
            raise HTTPException(422, "There is no such signal.")
        bars = (hours()[0] if frame == "H" else with_today()[0]).get(symbol)
        if not bars:
            raise DataUnavailable(f"There are no candles stored for {symbol}.")
        return tech.record(bars, frame, kind, name)

    flow_store, flowing = FlowStore(data / "flows.sqlite"), {}

    @app.get("/flows")
    def fii_dii() -> list[dict]:
        stamp = (flow_store.stamp(), service.eod.coverage()["files"])
        if flowing.get("stamp") != stamp:
            days = flows.days(flow_store.read(), past_year(stamp[1])[0])
            if not days:
                raise DataUnavailable("The FII and DII figures are still being downloaded from NSE. Try again in a few minutes.")
            flowing.update(stamp=stamp, days=days)
        return flowing["days"]

    @app.get("/market-day")
    def market_day(day: date | None = None) -> dict:
        """What a stored close says about NIFTY and BANKNIFTY, in words. The latest one when no day is given."""
        try:
            held = {d["day"]: d for d in fii_dii()}
        except DataUnavailable:
            held = {}
        bars = {s: adjusted(service.eod.stamp()).get(s, []) for s in ("NIFTY", "BANKNIFTY")}
        nifty = bars["NIFTY"][-501:]
        if len(nifty) < 2:
            raise DataUnavailable("There is no price history stored for NIFTY.")
        closed = {date.fromisoformat(d) for d in (calendar_store.read() or {}).get("holidays", {}).get("data", {})}
        latest = date.fromisoformat(nifty[-1][0])
        ahead = next(d for n in range(1, 15) if (d := latest + timedelta(days=n)).weekday() < 5 and d not in closed)
        following = [*(d for d, _ in nifty[2:]), ahead.isoformat()]
        days = [{"day": d, "for": then, "change": b[3] / a[3] - 1} for (_, a), (d, b), then in zip(nifty, nifty[1:], following)][::-1]
        chosen = day.isoformat() if day else days[0]["day"]
        at = next((i for i, d in enumerate(days) if d["day"] == chosen), None)
        if at is None:
            raise HTTPException(422, "No close is stored for that day.")
        before = days[at + 1]["day"] if at + 1 < len(days) else nifty[0][0]
        indices = {s: {"bars": [b for b in some if b[0] <= chosen], "contracts": service.eod.contracts_on(s, chosen), "before": service.eod.contracts_on(s, before)}
                   for s, some in bars.items() if any(b[0] == chosen for b in some)}
        return {"days": days, "day": chosen, "sections": daybrief.brief(chosen, indices, held.get(chosen))}

    calendar_store, dated = events.CalendarStore(data / "calendar.json"), {}

    def event_page() -> dict:
        now = datetime.now(IST)
        # A figure counts as out once its minute has passed, so the page is rebuilt every minute.
        stamp = (calendar_store.stamp(), service.eod.coverage()["files"], f"{now:%Y%m%d%H%M}")
        if dated.get("stamp") != stamp:
            doc = calendar_store.read()
            if not doc:
                raise DataUnavailable("The calendars are still being downloaded. Try again in a minute.")
            dated.update(stamp=stamp, page=events.page(doc, *past_year(stamp[1]), now))
        return dated["page"]

    @app.get("/calendar")
    def calendars() -> dict:
        return event_page()

    @app.get("/calendar/prices")
    def event_quotes() -> dict[str, dict]:
        """Live prices of the shares in the results calendar, when Kite gives prices."""
        if not kite():
            return {}
        today, factors = datetime.now(IST).date().isoformat(), {}
        for r in event_page()["stocks"]:
            factors[r["symbol"]] = factors.get(r["symbol"], 1) * (r["factor"] if r["day"] == today else 1)
        return {s: {"price": price, "change": events.moved(price, before, factors[s]) if before else None}
                for s, (price, before) in service.kite.spots(sorted(factors)).items()}

    @app.post("/payoff")
    def payoff(body: PayoffIn) -> dict:
        if body.now.tzinfo is None:
            raise HTTPException(422, "now must include a timezone")
        try:
            r = analyse_payoff(
                [Leg(**leg.model_dump()) for leg in body.legs], body.spot, body.now,
                forwards=body.forwards, atm_iv=body.atm_iv, is_stock=body.symbol not in INDICES,
                cfg=config.costs, days_ahead=body.days_ahead, iv_shift=body.iv_shift,
                target=body.target, interval=body.interval, charged=body.charged, booked=body.booked,
                symbol=body.symbol)
        except ValueError as e:
            raise HTTPException(422, str(e)) from e
        return asdict(r)

    @app.post("/margin")
    def margin(body: LegsIn) -> dict:
        """The broker's own margin calculator. Bought options need only their premium, so they are not sent."""
        if not any(leg.side == "SELL" or leg.right == "FUT" for leg in body.legs):
            paid = sum(leg.entry * leg.lots * leg.lot_size for leg in body.legs)
            return {"final": 0.0, "initial": paid, "source": None}
        source = account("the margin")
        legs = [(leg.right, leg.strike, leg.expiry, leg.side, leg.lots * leg.lot_size) for leg in body.legs]
        return {**source.margin(body.symbol, legs), "source": source.name}

    @app.get("/funds")
    def funds() -> dict:
        return account("the margin available").funds()

    @app.get("/open-legs")
    def open_legs() -> dict:
        """Open option and futures positions of the logged-in Kite account, to look at in the strategy builder."""
        return account("your open positions").positions()

    @app.get("/open-legs/worth")
    def open_legs_worth() -> dict:
        """The same with those closed today, booked and unbooked P&L, and Greeks, for the Positions page."""
        source = account("your positions")
        return at_most_every(4, "held", lambda: drafts.held(source.positions(closed=True), service, datetime.now(IST), config.costs))

    # Read only, for the Orders page. Nothing of it is kept on disk.
    @app.get("/day-book")
    def day_book() -> dict:
        """The account's orders of today, with what each filled option or futures order cost."""
        source, now = account("your orders"), datetime.now(IST)
        return at_most_every(4, "day book", lambda: {"at": now, "rows": daybook.priced(source.day_orders(), now.date(), config.costs)})

    @app.get("/stops")
    def stops() -> list[dict]:
        """Orders Kite holds until a price is reached (GTT)."""
        source = account("your orders")
        return at_most_every(8, "stops", source.stops)

    @app.get("/alerts")
    def alerts() -> list[dict]:
        """The account's price alerts, and those that place orders in Kite."""
        source = account("your orders")
        return at_most_every(8, "alerts", source.price_alerts)

    @app.post("/strategy-prices")
    def strategy_prices(body: LegsIn) -> dict:
        """What one share of these trades cost in the past, with the future beside it: every 15 minutes with Kite,
        otherwise each day's close until the first day with saved minutes, and every 15 minutes from there.
        Moments when a leg had no price are left out."""
        weights = [leg.lots * (1 if leg.side == "BUY" else -1) for leg in body.legs]
        now = datetime.now(IST)
        if kite():
            since, expiry = now.date() - timedelta(days=30), min(leg.expiry for leg in body.legs)
            future = next((f for f in service.futures(body.symbol) if f.expiry >= expiry), None)
            series = [service.kite.contract_closes(body.symbol, leg.right, leg.strike, leg.expiry, since, now.date()) for leg in body.legs]
            beside = dict(service.kite.contract_closes(body.symbol, "FUT", 0, future.expiry, since, now.date())) if future else {}
            by_time = [dict(s) for s in series]
            shared = sorted(set(by_time[0]).intersection(*by_time[1:]))
            points = [{"at": t.isoformat(), "price": sum(w * s[t] for w, s in zip(weights, by_time)), "future": beside.get(t)} for t in shared]
            return {"every": "15 minutes", "future": future and future.expiry, "points": points}
        options = [leg for leg in body.legs if leg.right != "FUT"]
        rows = service.eod.contract_closes(body.symbol, [(leg.expiry.isoformat(), leg.strike, leg.right) for leg in options], back(120))
        within, beside = saved.closes(body.symbol, [(leg.right, leg.strike, leg.expiry.isoformat()) for leg in body.legs], (now.date() - timedelta(days=30)).isoformat())
        first, points = within[0][0][:10] if within else "9999", []
        for day, future, expiry, closes in rows:
            if day >= first:
                break
            held = iter(closes)
            legs = [(future if expiry == leg.expiry.isoformat() else None) if leg.right == "FUT" else next(held) for leg in body.legs]
            if all(p is not None for p in legs):
                points.append({"at": day, "price": sum(w * p for w, p in zip(weights, legs)), "future": future})
        points += [{"at": at, "price": sum(w * p for w, p in zip(weights, legs)), "future": future} for at, legs, future in within]
        return {"every": "saved" if within else "day", "future": beside or (rows[-1][2] if rows else None), "points": points}

    charts, saved = LiveCharts(service), SavedCharts(MinuteStore(data / "minutes.sqlite"), service.eod)

    @lru_cache(maxsize=8)
    def closes(symbol: str, since: str, files: int) -> timecharts.Board:
        return daily_board(service.eod, symbol, since)

    @app.post("/live-charts")
    def live_charts(body: ChartsIn) -> dict:
        """Figures over time for one symbol: a point a day from stored closes, or within the day from Kite, else from saved minutes."""
        symbol, files, iso = body.symbol, service.eod.coverage()["files"], lambda e: e.isoformat() if e else None
        daily = closes(symbol, back(366 * body.years if body.every == "1d" else 60), files)
        listed = [e.isoformat() for e in service.expiries(symbol)]
        front, progress = listed[0], None
        legs = [[(x.right, x.strike, x.expiry.isoformat(), x.lots) for x in s.legs if x.lots] if s.legs else None for s in body.strategies]
        some = lambda q: [front] if q.expiries is None else [e.isoformat() for e in q.expiries]  # noqa: E731
        month = [e.isoformat() for part in (body.futures, body.futures_change) for e in part or []]
        if body.every == "1d":
            b = daily
        elif not kite() and saved.covers(symbol):
            b = saved.board(symbol, body.every, daily)
        else:
            price_of = service.futures(symbol)[0].expiry.isoformat() if body.future_price else None
            need = Need(
                near=frozenset([*(iso(s.expiry) or front for s, x in zip(body.strategies, legs) if x is None), *(iso(q.expiry) or front for q in (body.iv, body.ivp) if q)]),
                full=frozenset([*(e for q in (body.oi, body.oi_change, body.pcr, body.by_strike) if q for e in some(q)), *([iso(body.max_pain.expiry) or front] if body.max_pain else [])]),
                legs=frozenset([*((e, k, r) for x in legs if x for r, k, e, _ in x),
                                *((iso(body.iv.expiry) or front, k, r) for k in (body.iv.strikes or [] if body.iv else []) for r in ("CE", "PE"))]),
                futures=frozenset([*month, *([price_of] if price_of else [])]), price_of=price_of)
            b, progress = charts.board(symbol, body.every, need, daily)
        near = lambda e: not progress or (iso(e) or front) in progress.near or (iso(e) or front) not in listed  # noqa: E731
        full = lambda es: not progress or all(e in progress.full or e not in listed for e in es)  # noqa: E731

        def pair(q: OiIn, of=timecharts.open_interest) -> tuple:
            return of(b, None if q.expiries is None else [e.isoformat() for e in q.expiries], None if q.strikes is None else set(q.strikes))

        def future_oi(expiries: list[date]) -> list:
            lines = [b.futures["all"]] if not b.intraday else [b.futures[e.isoformat()] for e in expiries if e.isoformat() in b.futures]
            return [sum(v for v in at if v) or None for at in zip(*lines)] if lines else [None] * len(b)

        out: dict = {}
        for s, x in zip(body.strategies, legs):  # None where the contracts are still on their way
            ready = near(s.expiry) if x is None else not progress or all((e, k, r) in progress.legs for r, k, e, _ in x)
            out.setdefault("strategies", []).append(timecharts.strategy(b, x, iso(s.expiry)) if ready else None)
        for name, q in (("oi", body.oi), ("oi_change", body.oi_change), ("pcr", body.pcr)):
            if q and full(some(q)):
                ce, pe = pair(q, timecharts.open_interest_change) if name == "oi_change" else pair(q)
                out[name] = {"pcr": timecharts.ratio(ce, pe)} if name == "pcr" else {"ce": ce, "pe": pe}
        if (q := body.by_strike) and full(some(q)):
            out["by_strike"] = timecharts.by_strike(b, None if q.expiries is None else some(q), q.start, q.end)
        if body.rolling and not b.intraday:
            ce, pe = timecharts.rolling_oi(b, body.rolling.options)
            oi, moved, kinds = timecharts.rolling_futures(b, body.rolling.futures)
            out["rolling"] = {"ce": ce, "pe": pe, "pcr": timecharts.ratio(ce, pe), "futures": oi, "futures_change": moved, "kinds": kinds,
                              "since": next((d for d, m in zip(b.day, b.months) if m is not None), None),
                              "weekly": timecharts.rolling(b, len(b) - 1, ("week", "next_week")) != timecharts.rolling(b, len(b) - 1, ("month", "next_month"))}
        if body.future_price:
            out["future_price"] = b.future
        if body.max_pain and full([iso(body.max_pain.expiry) or front]):
            out["max_pain"] = timecharts.max_pain(b, iso(body.max_pain.expiry))
        if body.futures is not None:
            out["futures"] = future_oi(body.futures)
        if body.futures_change is not None:
            out["futures_change"] = timecharts.change(future_oi(body.futures_change))
        if body.iv and near(body.iv.expiry):
            out["iv"] = [timecharts.option_iv(b, iso(body.iv.expiry), k) for k in body.iv.strikes or [None]]
        if body.ivp and near(body.ivp.expiry):
            nearest: dict[str, tuple] = {}
            for d, e, _, _, iv, *_ in service.eod.by_expiry(symbol).get(symbol, []):
                if e > d and iv and (d not in nearest or e < nearest[d][0]):
                    nearest[d] = (e, iv)
            out["ivp"] = timecharts.iv_percentile(b, timecharts.option_iv(b, iso(body.ivp.expiry)), [(d, iv) for d, (_, iv) in sorted(nearest.items())])
        money = [b.money(t, b.nearest[t]) for t in (len(b) - 1,)] if near(None) else [None]
        return {
            "symbol": symbol, "every": body.every, "live": b.intraday, "at": b.at, "spot": b.spot, "spot_before": b.spot_before, "nearest": b.nearest,
            "atm": money[0].strike if money[0] else None, "expiries": listed,
            "futures_listed": sorted(b.futures) if b.intraday and progress is None else [f.expiry for f in service.futures(symbol)] if b.intraday else [],
            "vix": b.vix if body.vix else None, **out,
            "loading": {"done": progress.done, "total": progress.total, "seconds": progress.seconds} if progress and progress.done < progress.total else None,
            "error": progress.error if progress else None}

    def explained(symbol: str, every: str, years: int, need: Need) -> tuple[timecharts.Board, timecharts.Board]:
        """The board a page draws from, and two years of closes to compare it with."""
        files = service.eod.coverage()["files"]
        past = closes(symbol, back(366 * 2), files)
        if every == "1d":
            b = closes(symbol, back(366 * years), files)
            return b, b if years > 2 else past
        if not kite() and saved.covers(symbol):
            return saved.board(symbol, every, past), past
        b, progress = charts.board(symbol, every, need, past)
        if need.full - progress.full or need.legs - progress.legs:
            raise DataUnavailable(progress.error or "The open interest is still being read. Try again in a moment.")
        return b, past

    vix_closes = lambda symbol: {day: prices[3] for day, prices in service.eod.candles(VIX).items()} if symbol == "NIFTY" else {}  # noqa: E731
    today = lambda: ((calendar_store.read() or {}).get("holidays", {}).get("data", {}), datetime.now(IST))  # noqa: E731
    whole = lambda expiries: Need(full=frozenset(e.isoformat() for e in expiries))  # noqa: E731

    # The Explain panel: what a page's figures show, by fixed rules. A page sends its choices only; the figures are read again here.
    @app.post("/insights/oi-change")
    def explain_oi_change(body: OiChangeIn) -> dict:
        return oi_change(body, *explained(body.symbol, body.every, 5, whole(body.expiries)), vix_closes(body.symbol), *today())

    @app.post("/insights/oi-total")
    def explain_oi_total(body: OiTotalIn) -> dict:
        options, why = None, ""
        if body.chain and body.chain in body.expiries and body.on is None:
            try:
                result = service.chain(body.symbol, body.chain)
                options = options_of(result) if result.oi_basis == "the previous close" else None
            except DataUnavailable:
                why = "the option chain could not be read"
        return oi_total(body, *explained(body.symbol, body.every, 5, whole(body.expiries)), vix_closes(body.symbol), *today(), options, why)

    @app.post("/insights/oi-strikes")
    def explain_oi_strikes(body: OiStrikesIn) -> dict:
        legs = frozenset((x.expiry.isoformat(), x.strike, x.right) for line in body.lines for x in line.legs)
        return oi_strikes(body, *explained(body.symbol, body.every, body.years, Need(legs=legs)), *today())

    @app.post("/insights/oi-options")
    def explain_oi_options(body: OiOptionsIn) -> dict:
        return oi_options(body, *explained(body.symbol, body.every, body.years, whole(body.expiries)), *today())

    @app.post("/insights/oi-futures")
    def explain_oi_futures(body: OiFuturesIn) -> dict:
        return oi_futures(body, *explained(body.symbol, body.every, body.years, Need(futures=frozenset(e.isoformat() for e in body.months))), *today())

    @app.get("/expiry-ideas")
    def expiry_ideas(symbol: str) -> dict:
        """Trades for a view on where an index closes at its nearest expiry, priced from the option chain."""
        if symbol not in INDICES:
            raise DataUnavailable("Expiry trades are only worked out for NIFTY, SENSEX and BANKNIFTY.")
        dates = service.expiries(symbol)
        c = service.chain(symbol, dates[0]).chain
        if c.closing and c.captured_at.date() >= dates[0] and len(dates) > 1:  # that expiry is over
            c = service.chain(symbol, dates[1]).chain
        a, held = analyse(c, None), calendar_store.read() or {}
        closed = [date.fromisoformat(d) for d in held.get("holidays", {}).get("data", {})]
        return {"symbol": symbol, "expiry": c.expiry, "opens": expirytrades.opens(c.expiry, closed), "price": c.spot, "prev_close": c.prev_close,
                "live": c.live, "at": c.captured_at, "days": expirytrades.trading_days(c.captured_at.date(), c.expiry, closed),
                "iv": a.atm_iv, "forward": a.forward, "ideas": expirytrades.ideas(a)}

    @app.get("/wizard")
    def wizard_trades(symbol: str, view: Literal["above", "below", "between"], low: Annotated[float, Query(gt=0)], day: date, high: float | None = None) -> dict:
        """Trades that gain if the price is where you expect it on a day, best first."""
        dates = service.expiries(symbol)
        c = service.chain(symbol, dates[0]).chain
        now = c.captured_at.date()
        if day < now or (c.closing and day == now):
            raise HTTPException(422, "Choose a target date after the prices shown.")
        if (view == "between") != (high is not None) or (high is not None and high <= low):
            raise HTTPException(422, "The second price must be higher than the first.")
        chosen = wizard.expiries(dates, day)
        if not chosen:
            raise HTTPException(422, "No option of this name runs that long.")
        chains = [analyse(service.chain(symbol, e).chain, None) for e in chosen]
        first = chains[0]
        return {"symbol": symbol, "view": view, "low": low, "high": high, "day": day, "price": first.snapshot.spot, "at": first.snapshot.captured_at, "live": first.snapshot.live,
                "iv": first.atm_iv, "expiries": chosen, "forwards": {a.snapshot.expiry: a.forward for a in chains},
                "trades": wizard.search(chains, view, low, high, day, "index" if symbol in INDICES else "stock")}

    @app.get("/symbol-info")
    def symbol_info(symbol: str) -> dict:
        """What the Info window needs beyond the chain: candle patterns and how unusual today's futures OI change is."""
        daily, by_expiry = (f(symbol).get(symbol, []) for f in (service.eod.daily, service.eod.by_expiry))
        if not daily:
            raise DataUnavailable(f"There is no price history stored for {symbol}.")
        candles = service.eod.candles(symbol)
        bars = [(d[0], tuple(p * f for p in candles[d[0]])) for d, f in zip(daily, history.split_factors(daily, by_expiry)) if d[0] in candles]
        year = daily[-history.YEAR - 1:]
        return {"day": daily[-1][0], "lot": by_expiry[-1][2] if by_expiry else None,
                "future_oi": daily[-1][2], "future_oi_before": daily[-2][2] if len(daily) > 1 else None,
                "future_oi_moves": sorted(abs(b[2] / a[2] - 1) for a, b in zip(year, year[1:]) if a[2] and b[2]),
                "patterns": patterns.report([d for d, _ in bars], [b for _, b in bars])}

    @lru_cache(maxsize=3)  # five years of an index is about 200 MB
    def prices(symbol: str, files: int):  # `files` makes a new day's data a new entry
        return _backtest().prepare(service.eod, symbol)

    @app.get("/strategies")
    def strategies() -> dict:
        b = _backtest()
        return {"signals": b.SIGNALS, "strategies": [
            {"id": k, "name": s.name, "view": s.view,
             "legs": [{"side": side, "right": right, "quantity": n, "delta": d} for side, right, n, d in s.legs]}
            for k, s in b.STRATEGIES.items()]}

    @app.get("/backtest")
    def backtest(q: Annotated[BacktestIn, Query()]) -> dict:
        try:
            rules = _backtest().Rules(**q.model_dump(exclude={"symbol", "deltas", "since"}), deltas=tuple(q.deltas))
        except ValueError as e:
            raise HTTPException(422, str(e)) from e
        return _backtest().run(prices(q.symbol, service.eod.coverage()["files"]), rules, config.costs, q.since)

    @app.get("/backtest/compare")
    def compare(q: Annotated[CompareIn, Query()]) -> list[dict]:
        try:
            return _backtest().compare(prices(q.symbol, service.eod.coverage()["files"]), q.model_dump(exclude={"symbol", "since"}), config.costs, q.since)
        except ValueError as e:
            raise HTTPException(422, str(e)) from e

    @app.get("/futures")
    def futures(symbol: str) -> list[dict]:
        return [asdict(f) for f in service.futures(symbol)]

    draft_store = DraftStore(data / "drafts.json")

    @app.get("/drafts")
    def read_drafts() -> Drafts:
        return draft_store.load()

    @app.put("/drafts")
    def save_drafts(body: Drafts) -> dict:
        try:
            return {"revision": draft_store.save(body).revision}
        except Changed as e:
            raise HTTPException(409, "These drafts were changed in another tab.") from e

    @app.get("/drafts/values")
    def draft_values(portfolio: str | None = None) -> dict:
        return drafts.value(draft_store.load().orders(portfolio), service, datetime.now(IST), config.costs)

    desk_store = DeskStore(data / "desk.json")

    @app.get("/desk")
    def read_desk() -> Desk:
        return desk_store.load()

    @app.put("/desk")
    def save_desk(body: Desk) -> dict:
        try:
            return {"revision": desk_store.save(body).revision}
        except Changed as e:
            raise HTTPException(409, "This was changed in another tab.") from e

    @app.get("/watch")
    def watched(number: Annotated[int, Query(alias="list", ge=1, le=LISTS)] = 1) -> dict:
        """Prices of everything in one watchlist, by the item's id."""
        items, bars, days, prices, note = desk_store.load().lists[number - 1].items, adjusted(service.eod.stamp()), {}, drafts.Prices(service, datetime.now(IST)), None
        names = tuple(sorted({i.symbol for i in items if not i.legs}))
        if names and (source := kite()):
            try:
                days = at_most_every(4, ("watch", names), lambda: source.days(list(names)))
            except DataUnavailable as e:
                note = f"{e} Names show their last stored close."
        out = {i.id: watch.combined([((x.symbol, x.expiry, x.right, x.strike), x.lots, x.lot_size) for x in i.legs], prices) if i.legs
               else watch.name(bars.get(i.symbol, []), days.get(i.symbol)) for i in items}
        return {"items": out, "live": bool(kite()), "errors": [*([note] if note else []), *prices.errors]}

    @app.get("/watch/about")
    def watched_name(symbol: str) -> dict:
        """What an opened row shows about a name, for its nearest expiry."""
        expiry = service.expiries(symbol)[0]
        result = service.chain(symbol, expiry)
        a, past = analyse(result.chain, result.oi_baseline), past_year(service.eod.coverage()["files"])[1].get(symbol, [])
        return {"expiry": expiry, "atm_iv": a.atm_iv, "ivp": screener.percentile(a.atm_iv, [v for _, v in screener.nearest_ivs(past)][-history.YEAR:]), "pcr": a.pcr_oi, "max_pain": a.max_pain,
                "oi": [{"strike": r.strike, "ce": r.call.quote.oi if r.call else 0, "pe": r.put.quote.oi if r.put else 0} for r in a.rows]}

    @app.get("/candles")
    def candles_of(symbol: str, frame: Literal["D", "W", "M"] = "D") -> list[tuple]:
        """(last day, open, high, low, close) by day, week or month, on today's share count, with today's so far when Kite is there."""
        bars = with_today()[0].get(symbol)
        if not bars:
            raise DataUnavailable(f"There are no candles stored for {symbol}.")
        return [(d, *b) for d, b in tech.group(bars, frame)]

    study_file = data / "study" / "big_move.json"
    candles = CandleStore(data / "intraday")
    fetched: dict[str, float] = {}
    fetching = threading.Lock()

    @app.get("/study")
    def study(symbol: str) -> dict:
        if not study_file.exists():
            raise HTTPException(404, "The signal study has not been run yet.")
        result = json.loads(study_file.read_text())
        for part in ("dev", "held"):  # every trade of every symbol is a lot to send
            result[part]["trades"] = result[part]["trades"].get(symbol, [])
        return result

    @app.get("/signals")
    def signals(symbol: str) -> dict:
        """Big-move signals from stored candles, brought up to date first when Kite is logged in."""
        live, note = False, None
        if kite():
            with fetching:
                try:
                    if time.monotonic() - fetched.get(symbol, -1e9) > SIGNAL_REFRESH:
                        candles.top_up(symbol, service.kite, datetime.now(IST), SIGNAL_DAYS)
                        fetched[symbol] = time.monotonic()
                    live = True
                except DataUnavailable as e:
                    note = str(e)
        held = candles.load(symbol)
        if held is None:
            raise DataUnavailable(note or f"There are no intraday candles for {symbol} yet. Log in to Kite and they load by themselves.")
        costs = Costs(lot=lambda d: config.market.lot_size("NIFTY", d))
        return {**picture(symbol, held, costs), "live": live, "note": note, "stored": candles.symbols()}

    return app
