"""Gathers what the chart page shows (the candles in view, the indicators drawn, the panel beside it) and its Technicals and Seasonals
screens, and hands it to the summary rules. Reads only; no model is called. In a replay nothing after the replay moment is read."""
from __future__ import annotations

import math
from bisect import bisect_right
from collections.abc import Collection
from datetime import date, datetime, timedelta
from typing import Any, Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.insights import build, settings
from app.insights import render as say
from app.insights.contract import Gap, Page, Reading, Source
from app.insights.days import closed_days, sessions_since
from app.insights.rules import chart as rules
from app.insights.rules import elliott as count_rules
from app.insights.rules import technical as ta
from app.prices import benchmarks

from .bollinger import classify, engine
from .bollinger.candles import Candle
from .bollinger.sessions import IST, bucket
from .chart import candles as ch
from .chart import screens, sector
from .chart.mtf_matrix import matrix
from .chart.patterns.shown import shown
from .chart.studies import STUDIES, Bars, compute
from .elliott.settings import CLOSE_CALL
from .elliott_profile import CURRENT, why_none
from .explain import NotFound
from .mtf import macd, rsi

PANELS = {"mtf": "Timeframes", "sector": "Sector and peers", "patterns": "Patterns", "elliott": "Elliott Wave"}
AVERAGES = {"sma": "simple", "ema": "exponential", "wma": "weighted"}
USUAL = {"rsi": {"length": 14, "source": "close"}, "macd": {"fast": 12, "slow": 26, "signal": 9, "source": "close", "osc_ma": "EMA", "signal_ma": "EMA"}, "bollinger": {"length": 20, "mult": 2}}


class Asked(BaseModel):
    model_config = ConfigDict(extra="forbid")
    symbol: str = Field(min_length=1, max_length=60)


class TimeframeIn(Asked):
    tf: str = Field(max_length=6)

    @field_validator("tf")
    @classmethod
    def known(cls, tf: str) -> str:
        if not ch.valid_tf(tf):
            raise ValueError(f"unknown timeframe {tf}")
        return ch.canonical(tf)


class Drawn(BaseModel):
    """An indicator on the chart: which one, and its settings."""
    model_config = ConfigDict(extra="forbid")
    id: str = Field(max_length=40)
    params: dict[str, Any] = Field(default={}, max_length=40)


class ChartIn(TimeframeIn):
    start: int = Field(ge=0, lt=1 << 40)  # the first and last candle in view, in chart time
    end: int = Field(ge=0, lt=1 << 40)
    adj: bool = False
    replay: int | None = Field(default=None, ge=0, lt=1 << 40)
    drawn: list[Drawn] = Field(default=[], max_length=20)
    panel: Literal["mtf", "sector", "patterns", "elliott"] | None = None
    candle_patterns: bool = True
    chart_patterns: bool = True
    hidden: list[str] = Field(default=[], max_length=80)  # candlestick patterns switched off
    heikin: bool = False


class SeasonsIn(Asked):
    span: Literal[5, 10] = 10  # the years on the screen, the one still running with them


def _bars(candles: list[Candle], tf: str) -> Bars:
    arr = lambda f: np.array([getattr(c, f) for c in candles], dtype=float)  # noqa: E731
    return Bars(np.array([ch.epoch(c.start) for c in candles], float), arr("open"), arr("high"), arr("low"), arr("close"),
                np.array([math.nan if c.volume is None else c.volume for c in candles], float), ch.is_intraday(tf))


def ended(candles: list[Candle], i: int, tf: str, days: list[date]) -> str:
    """When candle `i` was over: its closing time, or the last session before the next candle starts."""
    c, (kind, n) = candles[i], ch.parse_tf(tf)
    if kind == "min":
        return bucket(c.start, n)[1].replace(tzinfo=None).isoformat(timespec="minutes")
    if (kind, n) == ("day", 1):
        return c.start.isoformat()[:10]
    if i + 1 < len(candles):
        after = ch._day(candles[i + 1].start)
    else:
        first = ch._day(c.start)
        after = first + timedelta(days=n * (7 if kind == "week" else 1)) if kind != "month" else date(first.year + (first.month - 1 + n) // 12, (first.month - 1 + n) % 12 + 1, 1)
    at = bisect_right(days, after - timedelta(days=1))
    return (days[at - 1] if at else ch._day(c.start)).isoformat()


def _usual(d: Drawn) -> bool:
    """Drawn with the settings the app's screeners read it with."""
    return all(k not in d.params or d.params[k] == v or str(d.params[k]) == str(v) for k, v in USUAL[d.id].items())


def _indicators(ask: ChartIn, candles: list[Candle], reading: Reading, cfg: dict) -> list[str]:
    """Reads each indicator drawn, at the last completed candle in view. Returns the names of those without a reading."""
    tf, unread, averages, too_new = ask.tf, [], [], []
    bars = _bars(candles, tf)
    for d in ask.drawn:
        if d.id not in STUDIES:
            continue
        name = STUDIES[d.id].label
        if d.id in USUAL:
            reading.asked.append(name)
            if not _usual(d):
                reading.gaps.append(Gap("", f"{name} reading", "it is drawn with other settings than the app’s screeners use", missing=False))
                continue
            m = {"rsi": rsi.analyse, "macd": macd.analyse, "bollinger": lambda c: engine.metrics(c, ch.is_intraday(tf))}[d.id](candles)
            if m["status"] != "OK":
                reading.gaps.append(Gap("", name, "too few candles are stored"))
            elif d.id == "rsi":
                reading.findings.append(ta.rsi_state(m, tf))
            elif d.id == "macd":
                reading.findings += [ta.macd_cross(m, tf, macd.RECENT), ta.macd_histogram(m, tf)]
            else:
                s = classify.classify(m)
                reading.findings += [ta.bands_position(m, tf, s["label"]), ta.bands_width(m, tf), ta.bands_breakout(m, s, tf)]
        elif d.id in AVERAGES and not isinstance(d.params.get("source", "close"), dict) and d.params.get("source", "close") == "close":
            got = compute(d.id, bars, d.params)
            length, last = int(got["params"]["length"]), float(got["lines"][d.id][-1])
            title = f"{length}-candle {AVERAGES[d.id]} average"
            (too_new if math.isnan(last) else averages).append(title if math.isnan(last) else (title, last))
        elif d.id in ("vol_sma", "rvol") and int(d.params.get("length", 20)) == 20:
            reading.findings.append(ta.volume_ratio(engine.metrics(candles, ch.is_intraday(tf)), tf))
        elif STUDIES[d.id].tab == "strategies":
            got = compute(d.id, bars, d.params)
            if got.get("strategy"):
                reading.findings.append(rules.strategy(name, got["strategy"], [c.close for c in candles], cfg))
        else:
            unread.append(name)
    reading.asked += too_new
    reading.gaps += [Gap("TA_MA_POSITION_001", n, "too few candles are stored") for n in too_new]
    reading.findings.append(rules.averages(candles[-1].close, averages, cfg))
    reading.findings = [f for f in reading.findings if f]
    return list(dict.fromkeys(unread))


def _panel(db: Session, stock, ask: ChartIn, now: datetime, reading: Reading, cfg: dict) -> None:
    if ask.panel == "mtf":
        got = matrix(db, stock.id, now, ("1M", "1W", "1D") if stock.is_index else ("1M", "1W", "1D", "4H", "1H", "15M", "5M"))
        found = [rules.frames(got, cfg)]
        for r in got["rows"]:
            reading.asked.append(name := f"the {ta.named(r['tf'])} trend")
            if r.get("status") != "ok":
                reading.gaps.append(Gap("TA_MTF_AGREEMENT_001", name, "too few candles are stored"))
        if found[0] is None and not any(g.rule == "TA_MTF_AGREEMENT_001" for g in reading.gaps):
            reading.gaps.append(Gap("TA_MTF_AGREEMENT_001", "comparison of timeframes", "too few of them have a reading", missing=False))
    elif ask.panel == "sector":
        sec = sector.sector_of(db, stock.id)
        against = sec["sector_index"] or benchmarks.BROAD_MARKET
        latest = sector.compare(db, stock.id, against, "1D")["latest"]
        broad = latest if against == benchmarks.BROAD_MARKET else sector.compare(db, stock.id, benchmarks.BROAD_MARKET, "1D")["latest"]
        peers = {} if stock.is_index else sector.leaders(db, stock.id, sec["sector_index"])
        found = [rules.sector(against, sec["sector_index_kind"] == "closest", latest, broad, peers, stock.id)]
    elif ask.panel == "patterns":
        want = {k for k, on in (("candles", ask.candle_patterns), ("charts", ask.chart_patterns)) if on}
        got = shown(db, stock, ask.tf, 5000, None, ask.start, want, ask.adj) if want else {"candlestick": [], "chart": []}
        got["candlestick"] = [p for p in got["candlestick"] if p["id"] not in ask.hidden and p["t"] <= ask.end]
        got["chart"] = [p for p in got["chart"] if min([q[0] for q in p["points"]] + [q[0] for ln in p["lines"] for q in ln] or [0]) <= ask.end]
        iso = lambda t: (datetime.fromtimestamp(t, tz=IST) - timedelta(hours=5, minutes=30)).replace(tzinfo=None).isoformat() if ch.is_intraday(ask.tf) else date.fromordinal(719163 + t // 86400).isoformat()  # noqa: E731
        found = rules.patterns(got, ask.tf, iso)
        if not found:
            reading.gaps.append(Gap("CH_PATTERN_STATUS_001", "pattern reading", "none of the kinds switched on is in view", missing=False))
    else:
        r = db.execute(text(f"select * from elliott_scan where stock_id = :s and timeframe = :tf and {CURRENT}"), {"s": stock.id, "tf": ask.tf}).first()
        row = dict(r._mapping) if r else None
        if not row or row["status"] != "OK":
            reading.gaps.append(Gap("EW_COUNT_001", "Elliott count", why_none(row["status"]) if row else "the app’s scan does not cover this timeframe of this stock", missing=False))
            return
        first, past = row["reading"]["primary"], None
        if key := count_rules.tested(first["setup"], first["state"]):
            got = db.execute(text("select * from elliott_baseline where timeframe = :tf and setup = :k and direction = :d and grp = 'all'"), {"tf": ask.tf, "k": key, "d": first["direction"]}).first()
            past = dict(got._mapping) if got else None
        found = [count_rules.count(row), count_rules.second(row, CLOSE_CALL), count_rules.baseline(past, cfg["ew_errors"])]
    reading.findings += [f for f in found if f]


def _keep(reading: Reading, most: int) -> list[str]:
    """No more findings than a reader takes in. What is in view and the indicators drawn come first."""
    extra = reading.findings[most:]
    reading.findings = reading.findings[:most]
    return [f"{len(extra)} more {'reading is' if len(extra) == 1 else 'readings are'} left out to keep this short."] if extra else []


def chart(db: Session, ask: ChartIn, now: datetime | None = None, closed: Collection[str] | None = None) -> dict:
    now, cfg = now or datetime.now(IST), settings.defaults()
    stock = sector.resolve(db, ask.symbol)
    if stock is None or not (stock.id.startswith("NSE:") or stock.is_index):
        raise NotFound(f"{ask.symbol} is not an NSE stock or index in the app")
    full = ch.series(db, stock.id, ask.tf, now, adj=ask.adj)
    if ask.replay is not None:
        full = ch.as_of(db, stock.id, ask.tf, full, ask.replay, ask.adj)
    upto = [c for c in full if ch.epoch(c.start) <= ask.end]
    done = [c for c in upto if c.complete]
    view = [c for c in done if ch.epoch(c.start) >= ask.start]
    if not view:
        raise NotFound("No completed candles are in view, so there is nothing to describe")
    reading = Reading()
    before = done[:-len(view)][-50:]
    if moved := rules.range_move(view, ask.tf, before):
        reading.findings.append(moved)
    unread = _indicators(ask, done, reading, cfg)
    limits = _limits(ask, stock, full, upto, done, unread)
    if ask.panel and ask.replay is not None:
        limits.append(f"The {PANELS[ask.panel]} panel reads today’s figures, so it is not described during a replay.")
    elif ask.panel:
        _panel(db, stock, ask, now, reading, cfg)
    limits += _keep(reading, int(cfg["chart_most"]))
    days = sorted({ch._day(c.start) for c in ch.series(db, stock.id, "1D", now)})
    end = ended(done, len(done) - 1, ask.tf, days)
    at_the_end = ask.replay is None and not any(c.complete for c in full if c.start > done[-1].start)
    newest = end if ch.is_intraday(ask.tf) or not days else days[-1].isoformat()
    behind = sessions_since(newest[:10], now.date(), closed_days() if closed is None else closed) if at_the_end else 0
    source = Source("Prices", newest if behind > cfg["stale_sessions"] else end)
    head = [f"{stock.symbol}, {ta.named(ask.tf)} chart", f"Completed candles, {ta.swing(view[0].start.isoformat(), ask.tf)} to {say.moment(end)}"]
    choices = ask.model_dump(exclude={"drawn"}) | {"drawn": [d.id for d in ask.drawn]}
    return build.record(Page("ta.chart", "The chart", stock.symbol, "in view", head, choices, end), reading, [source], cfg, now, behind, limits)


def _limits(ask: ChartIn, stock, full: list[Candle], upto: list[Candle], done: list[Candle], unread: list[str]) -> list[str]:
    out = []
    if ask.replay is not None:
        out.append("This is a replay: nothing after the replay moment is read.")
    elif later := sum(c.complete and c.start > done[-1].start for c in full):
        out.append(f"{later} later completed {'candle is' if later == 1 else 'candles are'} out of view, and the indicators are read at the last one in view.")
    waiting = [c for c in upto if not c.complete and c.start > done[-1].start]
    if waiting:
        out.append("The candle at the right edge is not final, and is left out." if len(waiting) == 1 else f"{len(waiting)} candles at the right edge are not final, and are left out.")
    if ask.adj:
        out.append("Earlier prices are lowered for dividends, as the chart is set.")
    if ask.heikin:
        out.append("The chart draws averaged (Heikin Ashi) candles. The figures here are those of the ordinary ones.")
    if stock.is_index and any(d.id in ("vol_sma", "rvol") for d in ask.drawn):
        out.append("An index has no volume of its own to compare.")
    if unread:
        out.append(f"Drawn on the chart but without a reading here: {say.listed(unread)}.")
    return out


def technicals(db: Session, ask: TimeframeIn, now: datetime | None = None) -> dict:
    now, cfg, stock = now or datetime.now(IST), settings.defaults(), sector.resolve(db, ask.symbol)
    if stock is None:
        raise NotFound(f"{ask.symbol} is not in the app")
    full = ch.series(db, stock.id, ask.tf, now)
    if len(full) < 30:
        raise NotFound(f"Too few {ta.named(ask.tf)} candles are stored for {stock.symbol}, so there is nothing to describe")
    counts = screens.rating_rows(_bars(full[-600:], ask.tf))["counts"]
    days = sorted({ch._day(c.start) for c in ch.series(db, stock.id, "1D", now)})
    last, end = full[-1], ended(full, len(full) - 1, ask.tf, days)
    behind = sessions_since((end if ch.is_intraday(ask.tf) else days[-1].isoformat())[:10], now.date(), closed_days())
    limits = [] if last.complete else ["The last candle is not final yet, and this screen counts it."]
    head = [f"{stock.symbol}, {ta.named(ask.tf)} chart", f"Candles to {say.moment(end)}"]
    return build.record(Page("ta.technicals", "Technicals", stock.symbol, "", head, ask.model_dump(), end), Reading(rules.dials(counts, ask.tf)), [Source("Prices", end, provisional=not last.complete)], cfg, now, behind, limits)


def seasonals(db: Session, ask: SeasonsIn, now: datetime | None = None) -> dict:
    now, cfg, stock = now or datetime.now(IST), settings.defaults(), sector.resolve(db, ask.symbol)
    if stock is None:
        raise NotFound(f"{ask.symbol} is not in the app")
    years = screens.seasonals(db, stock)["years"][-ask.span:]
    if not years:
        raise NotFound(f"No daily prices are stored for {stock.symbol}, so there is nothing to describe")
    found, today = rules.seasons(years, now.year, now.month, cfg), now.date()
    few = [] if found else ["Fewer than five finished years are on the screen, so no month is described."]
    last = ch.series(db, stock.id, "1D", now)[-1]
    end = ch._day(last.start).isoformat()
    head = [stock.symbol, f"{years[0]['year']} to {years[-1]['year']}, month by month"]
    return build.record(Page("ta.seasonals", "Seasonals", stock.symbol, "", head, ask.model_dump(), end), Reading(found), [Source("Prices", end, provisional=not last.complete)], cfg, now, sessions_since(end, today, closed_days()), few)
