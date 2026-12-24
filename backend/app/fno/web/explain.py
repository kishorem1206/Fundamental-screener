"""Gathers what the Open interest pages show and hands it to the summary rules (app/insights). Reads only; no model is called."""
from __future__ import annotations

from bisect import bisect_right
from collections.abc import Collection
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.insights import build, settings
from app.insights import render as say
from app.insights.contract import Finding, Gap, Page, Past, Reading, Source
from app.insights.days import sessions_since
from app.insights.rules import oi, oi_held, oi_time
from app.insights.rules.shared import price_window

from ..analysis import timecharts, usual
from ..analysis.timecharts import Board
from ..marketdata.models import DataUnavailable

SESSION = 375  # minutes
AROUND = usual.AROUND  # strikes each side of the price in the measured table of usual sizes
ROLLOVER = 5  # sessions before a monthly expiry in which positions move to the next month: measured on 8 symbols over 2026, 45% of changes 5 days before pass 3%, 29% on day 6
SIDES = {"CE": "ce", "PE": "pe"}


class Reach(BaseModel):
    """What every Open interest page sends: its choices. Nothing else is accepted, so a browser cannot send a figure."""
    model_config = ConfigDict(extra="forbid")
    symbol: str = Field(max_length=40)
    expiries: list[date] = Field(min_length=1, max_length=40)
    each: int | None = Field(default=None, ge=1, le=200)  # strikes each side of the price; none with no ends means every strike
    low: float | None = Field(default=None, ge=0, lt=1e7)  # or a range set by hand
    high: float | None = Field(default=None, ge=0, lt=1e7)


class OiChangeIn(Reach):
    every: Literal["1m", "1d"]  # within the day, or a point a day
    mode: Literal["day", "range"] = "day"
    start: str | None = Field(default=None, max_length=40)  # none means the close before the end
    end: str | None = Field(default=None, max_length=40)  # none means the latest
    show_oi: bool = False  # all open interest is drawn behind the bars


class OiTotalIn(Reach):
    every: Literal["1m", "1d"]
    on: str | None = Field(default=None, max_length=10)  # an earlier day; none means the latest
    show_change: bool = True
    chain: date | None = None  # the expiry of the "What traders did" card, when it is on the page


class SpanIn(BaseModel):
    """A chart over time: how many points it shows, and the last one when that is not the latest."""
    model_config = ConfigDict(extra="forbid")
    symbol: str = Field(max_length=40)
    every: Literal["1m", "5m", "15m", "30m", "1h", "1d"]
    years: int = Field(default=1, ge=1, le=5)
    size: int = Field(ge=1, le=50_000)
    end: str | None = Field(default=None, max_length=40)


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")
    right: Literal["CE", "PE"]
    strike: float = Field(gt=0, lt=1e7)
    expiry: date


class LineIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(default=None, max_length=40)  # a group's own name; one option is named by the server
    legs: list[Contract] = Field(min_length=1, max_length=8)


class OiStrikesIn(SpanIn):
    lines: list[LineIn] = Field(min_length=1, max_length=8)


class OiOptionsIn(SpanIn):
    rolls: list[Literal["week", "next_week", "month", "next_month"]] | None = Field(default=None, min_length=1, max_length=4)  # none means by date
    expiries: list[date] = Field(default=[], max_length=40)
    strikes: list[float] | None = Field(default=None, max_length=1000)  # none means every strike


class OiFuturesIn(SpanIn):
    rolls: list[Literal["month", "next_month"]] = Field(default=[], max_length=2)  # for a point a day
    months: list[date] = Field(default=[], max_length=3)  # within the day


def in_reach(strikes: list[float], atm: float | None, ask: Reach) -> list[float]:
    """The strikes the page shows. The same steps as inReach in frontend/src/pages/fno/OiControls.tsx."""
    if ask.low is not None or ask.high is not None:
        return [k for k in strikes if (ask.low is None or k >= ask.low) and (ask.high is None or k <= ask.high)]
    if ask.each is None or atm is None or not strikes:
        return strikes
    i = min(range(len(strikes)), key=lambda j: abs(strikes[j] - atm))
    return strikes[max(0, i - ask.each):i + ask.each + 1]


def _minutes(a: str, b: str) -> float:
    return (datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds() / 60


def _between(b: Board, first: int, last: int) -> str:
    """How a window within the day reads in a sentence."""
    minutes = _minutes(b.at[first], b.at[last])
    if last == len(b) - 1:
        return "in the last hour" if minutes == 60 else f"in the last {minutes / 60:.0f} hours" if minutes % 60 == 0 else f"in the last {minutes:.0f} minutes"
    return f"between {say.clock(b.at[first])} and {say.clock(b.at[last])}"


def _over(b: Board, last: int, cfg: dict) -> bool:
    """Whether the day of this point is complete."""
    return not b.intraday or int(b.at[last][11:13]) * 60 + int(b.at[last][14:16]) >= cfg["oi_day_done"]


@dataclass(frozen=True)
class _Window:
    """Which figures a by-strike page shows."""
    ask: Reach
    start: str | None
    end: str | None
    by_price: bool  # strikes are centred on the price at the end, not on today's strike at the money


def _unlike(b: Board, daily: Board, w: _Window, last: int, before: int | None, sessions: float, strikes: list[float], atm: float | None, cfg: dict) -> str:
    """Why a change cannot be compared with the usual one, or nothing. Usual changes are those of whole days of the nearest expiry on 21 strikes, without expiry days and the day after."""
    day, expiries = b.day[last], [e.isoformat() for e in w.ask.expiries]
    if sessions != 1 or (b.intraday and w.start is not None):
        return "usual sizes have been measured for single whole days only"
    if not _over(b, last, cfg):
        return "the day is not over"
    if expiries != [b.nearest[last]] or atm is None or len(strikes) != 2 * AROUND + 1 or min(range(len(strikes)), key=lambda j: abs(strikes[j] - atm)) != AROUND:
        return f"usual sizes have been measured for the nearest expiry and {AROUND} strikes each side of the price"
    if before is None or daily.day[before] in daily.listed[before] or day in expiries or (b.listed and day in b.listed[last]):
        return "expiry days and the day after are not like other days"
    return ""


def _said(days: int) -> str:
    low, high = usual.alike(days)
    return "on expiry days" if not high else f"{low} to {high} days before expiry"


def _past(daily: Board, day: str, expiry: str, cfg: dict, wanted: tuple[str, ...] = ("week",)):
    """Figures of earlier days equally far from expiry, as a function that makes a `Past` from one of the readers in analysis/usual.py."""
    days = usual.days_to(expiry, day)
    read = usual.reader(daily, day, days, int(cfg["oi_history_days"]), wanted)

    def made(of, *more, use=lambda v: v) -> Past:
        values = tuple(x for v in read(of, *more) if (x := use(v)) is not None)
        return Past(values, f"{len(values)} past days, {_said(days)}")
    return made


def _few(past: Past, cfg: dict) -> str:
    n = len(past.values)
    return "" if n >= cfg["oi_past_days"] else f"only {n} past days equally far from expiry are stored, and {cfg['oi_past_days']:.0f} are needed"


_pcr = lambda v: v[1] / v[0] if v[0] else None  # noqa: E731


def _held(b: Board, daily: Board, w: _Window, r: dict, last: int, window: str, share: bool, cfg: dict) -> oi_held.Held:
    """Every strike of the chosen expiries, with what is usual this far from expiry."""
    expiries, day, past, no_past = [e.isoformat() for e in w.ask.expiries], b.day[last], {}, ""
    if expiries != [usual.first_expiry(b, last)]:
        no_past = "past closes are compared for the nearest expiry alone"
    elif not _over(b, last, cfg):
        no_past = "the day is not over"
    else:
        made = _past(daily, day, expiries[0], cfg)
        past["pcr"] = made(usual.totals, use=_pcr)
        if share:
            past |= {side: made(usual.top_shares, i, int(cfg["oi_total_strikes"])) for i, side in enumerate(SIDES)}
        no_past = _few(past["pcr"], cfg)
    return oi_held.Held(window, r["strikes"], *({side: r[when][name] for side, name in SIDES.items()} for when in ("was", "now")), r["spot"][1], len(expiries), past, no_past)


def _volatility(symbol: str, b: Board, daily: Board, first: int | None, last: int, before: int | None) -> tuple[float | None, float | None]:
    """Yearly volatility at the start of a window, and India VIX there for NIFTY."""
    if symbol == "NIFTY":
        vix = b.vix[first] if first is not None else daily.vix[before] if before is not None else None
        return vix / 100 if vix else None, vix
    money = b.money(first, b.nearest[first]) if first is not None else daily.money(before, b.nearest[last]) if before is not None else None
    return money.iv if money else None, None


def _before(daily: Board, day: str) -> int | None:
    return next((i for i in range(len(daily) - 1, -1, -1) if daily.day[i] < day), None)


def _changes(w: _Window, b: Board, daily: Board, vix_closes: dict[str, float], show_held: bool, share: bool, cfg: dict) -> tuple[oi.OiChange, int, int | None, list[str]]:
    """What a by-strike page shows, the points it starts and ends at, and limits to state."""
    ask, expiries = w.ask, [e.isoformat() for e in w.ask.expiries]
    r = timecharts.by_strike(b, expiries, w.start, w.end)
    last, first = b.at.index(r["end"]), b.at.index(r["start"]) if r["start"] is not None else None
    day, before = b.day[last], _before(daily, b.day[last])
    newest, then = b.money(len(b) - 1, b.nearest[-1]), b.money(last, expiries[0])
    atm = r["spot"][1] if w.by_price else newest.strike if newest else None
    strikes = in_reach(r["strikes"], atm, ask)
    if not strikes:
        raise DataUnavailable("There is no open interest for these choices.")
    at = {k: i for i, k in enumerate(r["strikes"])}
    cut = lambda held: {side: [held[name][at[k]] for k in strikes] for side, name in SIDES.items()}  # noqa: E731

    def counts(start: str | None) -> dict[str, list[float]]:
        """The same strikes at another start, to the same end."""
        x = timecharts.by_strike(b, expiries, start, r["end"])
        place = {k: i for i, k in enumerate(x["strikes"])}
        return {side: [x["was"][name][place[k]] if k in place else 0.0 for k in strikes] for side, name in SIDES.items()}

    other = None
    if not b.intraday:
        sessions = float(1 if first is None else last - first)
        window = "since the previous close" if first is None else f"from the close of {say.short_day(b.at[first])} to the close of {say.short_day(b.at[last])}"
    elif first is None:
        sessions, window = 1.0, "since the previous close"
        back = datetime.fromisoformat(b.at[last]) - timedelta(minutes=cfg["oi_short_minutes"])
        i = next((i for i in range(last, -1, -1) if b.day[i] == day and datetime.fromisoformat(b.at[i]) <= back), None)
        if i is not None:
            other = _between(b, i, last), counts(b.at[i])
    else:
        sessions, window = _minutes(b.at[first], b.at[last]) / SESSION, _between(b, first, last)
        if before is not None:
            other = window, counts(None)

    volatility, vix0 = _volatility(ask.symbol, b, daily, first, last, before)
    no_usual, size, near = _unlike(b, daily, w, last, before, sessions, strikes, atm, cfg), None, {}
    if not no_usual:
        size, no_usual = oi.usual_for(ask.symbol, usual.days_to(expiries[0], day), cfg)
        made = _past(daily, day, expiries[0], cfg)
        near = {side: made(usual.near_shares, i) for i, side in enumerate(SIDES)}
    year = (date.fromisoformat(day) - timedelta(days=365)).isoformat()
    x = oi.OiChange(
        symbol=ask.symbol, window=window, strikes=strikes, was=cut(r["was"]), now=cut(r["now"]), every_strike=len(strikes) == len(r["strikes"]), expiries=expiries, spot=tuple(r["spot"]),
        volatility=volatility, sessions=sessions, vix=(vix0, b.vix[last]), vix_year=tuple(v for d, v in vix_closes.items() if year <= d < day), ends_expiry=day in expiries,
        usual=size, no_usual=no_usual, other=other, chosen="long" if first is None else "short", atm=then.strike if then else None, near_past=near,
        held=_held(b, daily, w, r, last, window, share, cfg), show_held=show_held)
    limits = [f"{say.short_day(e)} had no positions open at the start, so everything there counts as new." for e in r["unlisted"]]
    opened = next(i for i in range(len(b)) if b.day[i] == day)
    if b.intraday and b.at[opened][11:16] > "09:20":
        limits.append(f"Minutes of {say.short_day(day)} are stored from {say.clock(b.at[opened])}.")
    return x, last, first, limits


def _names(expiries: list[str]) -> str:
    return f"{'expiry' if len(expiries) == 1 else 'expiries'} {', '.join(map(say.short_day, expiries))}"


def _sources(b: Board, last: int) -> list[Source]:
    return [Source("Open interest counts", b.at[last], provisional=b.intraday)]


def oi_change(ask: OiChangeIn, b: Board, daily: Board, vix_closes: dict[str, float], closed: Collection[str], now: datetime) -> dict:
    """The record for the OI change page. `b` is the board the page draws from and `daily` the one with stored closes."""
    cfg = settings.defaults()
    x, last, first, limits = _changes(_Window(ask, ask.start, ask.end, ask.mode == "range"), b, daily, vix_closes, ask.show_oi, False, cfg)
    window, day = x.window, b.day[last]
    page = Page(
        id="fno.oi.change", title="Open interest change", instrument=ask.symbol, window=window, live=b.intraday, data_timestamp=b.at[last], filters=ask.model_dump(mode="json"),
        head=[f"{ask.symbol} · {_names(x.expiries)} · {say.strike(x.strikes[0])}–{say.strike(x.strikes[-1])}",
              f"{window[0].upper()}{window[1:]}" + (f", to {say.moment(b.at[last])}" if first is None else f", {say.short_day(day)}" if b.intraday else "")])
    behind = sessions_since(day, now.date(), closed) if ask.end is None else 0
    return build.record(page, oi.read_change(x, cfg), _sources(b, last), cfg, now, behind, limits)


def oi_total(ask: OiTotalIn, b: Board, daily: Board, vix_closes: dict[str, float], closed: Collection[str], now: datetime, options: list[oi_held.Option] | None = None, no_options: str = "") -> dict:
    """The record for the Open interest tab: what is held at every strike, then what changed in the day."""
    cfg = settings.defaults()
    x, last, _, limits = _changes(_Window(ask, None, ask.on, ask.on is not None), b, daily, vix_closes, True, True, cfg)
    page = Page(
        id="fno.oi.total", title="Open interest", instrument=ask.symbol, window=x.window, live=b.intraday, data_timestamp=b.at[last], filters=ask.model_dump(mode="json"),
        head=[f"{ask.symbol} · {_names(x.expiries)}", f"{'Up to' if b.intraday else 'At the close of'} {say.moment(b.at[last])}"])
    behind = sessions_since(b.day[last], now.date(), closed) if ask.on is None else 0
    reading = oi.read_held(x, options, no_options, ask.show_change, cfg)
    if any(f.rule == "OI_STRIKE_PATTERN_001" for f in reading.findings):  # NSE goes on revising the chain after the last saved minute
        limits.append("The figures for one option come from the latest option chain, so they can be newer than the rest of this panel.")
    return build.record(page, reading, _sources(b, last), cfg, now, behind, limits)


# ── charts over time ──

@dataclass(frozen=True)
class _Span:
    first: int
    last: int
    window: str
    price: Finding | None


def _span(ask: SpanIn, b: Board, daily: Board, cfg: dict) -> _Span:
    last = len(b) - 1 if ask.end is None else max(bisect_right(b.at, ask.end) - 1, 0)
    first = max(last - ask.size + 1, 0)
    a, z = b.at[first], b.at[last]
    if first == last:
        return _Span(first, last, f"at {say.moment(z)}", None)
    if not b.intraday:
        day = say.short_day if a[:4] == z[:4] else say.day
        window, sessions = f"from the close of {day(a)} to the close of {day(z)}", float(last - first)
    elif b.day[first] == b.day[last]:
        window, sessions = _between(b, first, last), _minutes(a, z) / SESSION
    else:
        days = len(dict.fromkeys(b.day[first:last + 1])) - 1
        window, sessions = f"from {say.moment(a)} to {say.moment(z)}", days + _minutes(z[:11] + a[11:], z) / SESSION
    volatility, _ = _volatility(ask.symbol, b, daily, first, last, None)
    return _Span(first, last, window, price_window(b.spot[first], b.spot[last], volatility, sessions, window, cfg))


def _told(ask: SpanIn, page: str, title: str, about: str, s: _Span, b: Board, reading: Reading, limits: list[str], closed: Collection[str], now: datetime, cfg: dict) -> dict:
    """The record of a chart over time. Every one also says how the price moved."""
    reading.asked.append("the price")
    if s.price:
        reading.findings.append(s.price)
    elif s.first != s.last:
        reading.gaps.append(Gap("", "the price", "no figures are stored for it"))
    out = Page(id=page, title=title, instrument=ask.symbol, window=s.window, live=b.intraday, data_timestamp=b.at[s.last], filters=ask.model_dump(mode="json"),
               head=[f"{ask.symbol} · {about}", f"{s.window[0].upper()}{s.window[1:]}"])
    behind = sessions_since(b.day[s.last], now.date(), closed) if ask.end is None else 0
    return build.record(out, reading, _sources(b, s.last), cfg, now, behind, limits)


def _known(values: list[float | None], first: int, last: int) -> tuple[int, int] | None:
    """The first and last point inside the period that has a figure."""
    found = [i for i in range(first, last + 1) if values[i] is not None]
    return (found[0], found[-1]) if found else None


def oi_strikes(ask: OiStrikesIn, b: Board, daily: Board, closed: Collection[str], now: datetime) -> dict:
    """The record for Multi-strike OI: only the lines that are ticked."""
    cfg = settings.defaults()
    s, out, lines, limits = _span(ask, b, daily, cfg), Reading(asked=["the lines ticked"]), [], []
    for q in ask.lines:
        legs = [(x.right, x.strike, x.expiry.isoformat(), 1) for x in q.legs]
        name = f"“{q.name}”" if q.name else " + ".join(f"{say.strike(k)} {r} of {say.short_day(e)}" for r, k, e, _ in legs)
        made = timecharts.strategy(b, legs, None)
        held = [None if ce is None and pe is None else (ce or 0) + (pe or 0) for ce, pe in zip(made["ce_oi"], made["pe_oi"])]
        at = _known(held, s.first, s.last)
        if at is None or not held[at[0]]:
            limits.append(f"{name} is left out: " + ("it has no open interest in this period." if at is None or not held[at[1]] else "nothing was open at its start."))
        elif at[0] == at[1]:
            limits.append(f"{name} is left out: it has only one point in this period.")
        else:
            lines.append(oi_time.Strand(name, held[at[0]], held[at[1]], b.at[at[0]], b.at[at[1]]))
    if found := oi_time.strike_lines(lines, s.window, cfg):
        out.findings.append(found)
    n = len(ask.lines)
    return _told(ask, "fno.oi.strikes", "Open interest of the chosen strikes", f"{n} line{'' if n == 1 else 's'} ticked", s, b, out, ["Only the lines ticked are read, in shares.", *limits], closed, now, cfg)


ROLLS = {"week": "current week", "next_week": "next week", "month": "current month", "next_month": "next month"}


def oi_options(ask: OiOptionsIn, b: Board, daily: Board, closed: Collection[str], now: datetime) -> dict:
    """The record for Option OI over time. `daily` holds the closes that the last one is compared with."""
    cfg, rolling = settings.defaults(), ask.rolls is not None and not b.intraday
    s, out, limits = _span(ask, b, daily, cfg), Reading(), []
    expiries = [e.isoformat() for e in ask.expiries]
    if not rolling and not expiries:
        raise DataUnavailable("Choose at least one expiry.")
    ce, pe = timecharts.rolling_oi(b, ask.rolls) if rolling else timecharts.open_interest(b, expiries, None if ask.strikes is None else set(ask.strikes))
    at = _known(ce, s.first, s.last)
    if at is None:
        raise DataUnavailable("There is no open interest for this period.")
    first, last = at
    counted = lambda t: timecharts.rolling(b, t, ask.rolls) if rolling else expiries  # noqa: E731
    whole, day, why, past, days = ask.strikes is None, b.day[last], "", None, None
    if not rolling and expiries != [usual.first_expiry(b, last)]:
        why = "past closes are compared for the nearest expiry alone, or for weeks and months"
    elif not whole:
        why = "past closes are compared for all strikes only"
    elif not _over(b, last, cfg):
        why = "the day is not over"
    else:
        days = usual.days_to(counted(last)[0], day)
        past = _past(daily, day, counted(last)[0], cfg, tuple(ask.rolls) if rolling else ("week",))
    for i, (side, line) in enumerate((("CE", ce), ("PE", pe))):
        usually = past(usual.totals, use=lambda v, i=i: v[i]) if past else None
        why = why or (_few(usually, cfg) if usually else "")
        out.asked.append(f"{side} open interest")
        if found := oi_time.over_time(side, line[last], usually, days, s.window, cfg):
            out.findings.append(found)
    over = "over all strikes" if whole else "over the strikes chosen"
    out.asked.append("the put-call ratio")
    if found := oi_held.pcr_level(ce[last], pe[last], past(usual.totals, use=_pcr) if past else None, s.window, cfg, over):
        out.findings.append(found)
    if first != last:
        if counted(first) != counted(last) or not all(b.slice(t, e) for t in (first, last) for e in counted(last)):
            out.gaps.append(Gap("OI_PCR_CHANGE_001", "change of the put-call ratio", "the expiries counted at the start and at the end are not the same", missing=False))
        elif found := oi_held.pcr_change((ce[first], pe[first]), (ce[last], pe[last]), s.window, cfg):
            out.findings.append(found)
    if why:
        out.gaps.append(Gap("OI_OVER_TIME_001", "past levels", why, missing=False))
    if rolling:
        about = say.listed([ROLLS[r] for r in ROLLS if r in ask.rolls])
        limits.append("Each day counts the weeks or months that were current then, and an expiry through its last day.")
    else:
        about = _names(expiries)
    limits.insert(0, "Totals cover all strikes, in shares." if whole else f"Totals cover {len(ask.strikes)} chosen strike{'' if len(ask.strikes) == 1 else 's'}, in shares.")
    return _told(ask, "fno.oi.options", "Option open interest over time", about, s, b, out, limits, closed, now, cfg)


def _futures_days(b: Board, rolls: list[str], first: int, last: int) -> tuple[list[oi_time.FuturesDay], str]:
    """Each day of the period that can be read, and why the last one cannot when it cannot. An expiry day is left out, because its
    contract empties; so are the days before it when one month alone is ticked, because positions only move between months."""
    oi_, moved, _ = timecharts.rolling_futures(b, rolls)
    out, why = [], ""
    for t in range(first, last + 1):
        why, now = "", b.months[t] if b.months else None
        if not t or now is None or b.months[t - 1] is None:
            why = "open interest by month is not stored for that day"
            continue
        ends = min(now)
        near = _weekdays(b.day[t], ends) <= ROLLOVER
        if ends == b.day[t]:
            why = "a monthly contract ended that day"
        elif near and len(rolls) == 1:
            why = "a monthly expiry was near, when positions move from one month to the next"
        elif moved[t] is not None and b.spot[t] and b.spot_before[t] and oi_[t] - moved[t]:
            out.append(oi_time.FuturesDay(b.day[t], b.spot[t] / b.spot_before[t] - 1, moved[t] / (oi_[t] - moved[t]), near))
        else:
            why = "no figures are stored for that day"
    return out, why


def _weekdays(day: str, until: str) -> int:
    a, n = date.fromisoformat(day), usual.days_to(until, day)
    return sum((a + timedelta(days=i)).weekday() < 5 for i in range(1, n + 1))


def oi_futures(ask: OiFuturesIn, b: Board, daily: Board, closed: Collection[str], now: datetime) -> dict:
    """The record for Futures OI over time."""
    cfg, out, limits = settings.defaults(), Reading(asked=["the last day"]), []
    s = _span(ask, b, daily, cfg)
    if b.intraday:
        months, t, before = sorted(e.isoformat() for e in ask.months), s.last, _before(daily, b.day[s.last])
        if not months:
            raise DataUnavailable("Choose at least one month.")
        lines, held = [b.futures.get(e) for e in months], daily.months[before] if before is not None else None
        end, start = [x[t] if x else None for x in lines], [(held or {}).get(e) for e in months]
        near = _weekdays(b.day[t], months[0]) <= ROLLOVER
        why = "a monthly contract ends today" if months[0] == b.day[t] else "a monthly expiry is near, when positions move from one month to the next" if near and len(months) == 1 else ""
        last = None
        if not why and all(end) and all(start) and b.spot[t] and b.spot_before[t]:
            last = oi_time.FuturesDay(b.day[t], b.spot[t] / b.spot_before[t] - 1, sum(end) / sum(start) - 1, near)
        about = say.listed([say.short_day(e) for e in months])
    else:
        if not ask.rolls:
            raise DataUnavailable("Choose at least one month.")
        days, why = _futures_days(b, ask.rolls, s.first, s.last)
        last = days[-1] if days and days[-1].day == b.day[s.last] else None
        months = sorted(b.months[s.last] or {}) if last else []
        months = [e for r, e in zip(("month", "next_month"), months) if r in ask.rolls]
        out.asked.append("the readings over the period")
        found = oi_time.futures_over_time(days, s.window, cfg)
        if isinstance(found, Gap):
            out.gaps.append(found)
        elif found:
            out.findings.append(found)
        if (left := s.last - s.first + 1 - len(days)) and found:
            limits.append(f"{left} days are not counted: those near a monthly expiry that only move positions, and those without open interest by month.")
        about = say.listed([ROLLS[r] for r in ROLLS if r in ask.rolls])
    if found := oi_time.futures_action(last, months, s.window, cfg):
        out.findings.append(found)
    else:
        out.gaps.append(Gap("OI_FUTURES_ACTION_001", "reading of the last day", why or "no figures are stored for it", missing=not why))
    return _told(ask, "fno.oi.futures", "Futures open interest over time", about, s, b, out, [f"Totals cover {about}, in shares.", *limits], closed, now, cfg)
