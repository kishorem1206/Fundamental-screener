"""Gathers what the Open interest pages show and hands it to the summary rules (app/insights). Reads only; no model is called."""
from __future__ import annotations

from collections.abc import Collection
from datetime import date, datetime, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.insights import build, settings
from app.insights import render as say
from app.insights.contract import Page, Source
from app.insights.rules import oi

from ..analysis import timecharts
from ..analysis.timecharts import Board
from ..marketdata.models import DataUnavailable

SESSION = 375  # minutes
AROUND = 10  # strikes each side of the price in the measured table of usual sizes
SIDES = {"CE": "ce", "PE": "pe"}


class OiChangeIn(BaseModel):
    """The choices on the OI change page. Nothing else is accepted, so a browser cannot send a figure."""
    model_config = ConfigDict(extra="forbid")
    symbol: str = Field(max_length=40)
    every: Literal["1m", "1d"]  # within the day, or a point a day
    mode: Literal["day", "range"] = "day"
    expiries: list[date] = Field(min_length=1, max_length=40)
    start: str | None = Field(default=None, max_length=40)  # none means the close before the end
    end: str | None = Field(default=None, max_length=40)  # none means the latest
    each: int | None = Field(default=None, ge=1, le=200)  # strikes each side of the price; none with no ends means every strike
    low: float | None = Field(default=None, ge=0, lt=1e7)  # or a range set by hand
    high: float | None = Field(default=None, ge=0, lt=1e7)


def in_reach(strikes: list[float], atm: float | None, ask: OiChangeIn) -> list[float]:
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


def _sessions_since(day: str, today: date, closed: Collection[str]) -> int:
    """Trading days after `day` and before today."""
    first = date.fromisoformat(day)
    days = (first + timedelta(days=n) for n in range(1, (today - first).days))
    return sum(d.weekday() < 5 and d.isoformat() not in closed for d in days)


def _usual(b: Board, daily: Board, ask: OiChangeIn, last: int, before: int | None, sessions: float, strikes: list[float], atm: float | None, cfg: dict) -> tuple[oi.Usual | None, str]:
    """The measured table holds whole days of the nearest expiry on 21 strikes, without expiry days and the day after."""
    day, expiries = b.day[last], [e.isoformat() for e in ask.expiries]
    done = not b.intraday or int(b.at[last][11:13]) * 60 + int(b.at[last][14:16]) >= cfg["oi_day_done"]
    if sessions != 1 or (b.intraday and ask.start is not None):
        return None, "usual sizes have been measured for single whole days only"
    if not done:
        return None, "the day is not over"
    if expiries != [b.nearest[last]] or atm is None or len(strikes) != 2 * AROUND + 1 or min(range(len(strikes)), key=lambda j: abs(strikes[j] - atm)) != AROUND:
        return None, f"usual sizes have been measured for the nearest expiry and {AROUND} strikes each side of the price"
    if before is None or daily.day[before] in daily.listed[before] or day in expiries or (b.listed and day in b.listed[last]):
        return None, "expiry days and the day after are not like other days"
    return oi.usual_for(ask.symbol, (ask.expiries[0] - date.fromisoformat(day)).days, cfg)


def oi_change(ask: OiChangeIn, b: Board, daily: Board, vix_closes: dict[str, float], closed: Collection[str], now: datetime) -> dict:
    """The record for the OI change page. `b` is the board the page draws from and `daily` the one with stored closes."""
    cfg, expiries = settings.defaults(), [e.isoformat() for e in ask.expiries]
    r = timecharts.by_strike(b, expiries, ask.start, ask.end)
    last, first = b.at.index(r["end"]), b.at.index(r["start"]) if r["start"] is not None else None
    day = b.day[last]
    before = next((i for i in range(len(daily) - 1, -1, -1) if daily.day[i] < day), None)
    newest = b.money(len(b) - 1, b.nearest[-1])
    atm = r["spot"][1] if ask.mode == "range" else newest.strike if newest else None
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

    if ask.symbol == "NIFTY":
        vix0 = b.vix[first] if first is not None else daily.vix[before] if before is not None else None
        volatility = vix0 / 100 if vix0 else None
    else:
        vix0 = None
        money = b.money(first, b.nearest[first]) if first is not None else daily.money(before, b.nearest[last]) if before is not None else None
        volatility = money.iv if money else None
    usual, no_usual = _usual(b, daily, ask, last, before, sessions, strikes, atm, cfg)
    year = (date.fromisoformat(day) - timedelta(days=365)).isoformat()
    x = oi.OiChange(
        symbol=ask.symbol, window=window, strikes=strikes, was=cut(r["was"]), now=cut(r["now"]), every_strike=len(strikes) == len(r["strikes"]), expiries=expiries, spot=tuple(r["spot"]),
        volatility=volatility, sessions=sessions, vix=(vix0, b.vix[last]), vix_year=tuple(v for d, v in vix_closes.items() if year <= d < day), ends_expiry=day in expiries,
        usual=usual, no_usual=no_usual, other=other, chosen="long" if first is None else "short")

    limits = [f"{say.short_day(e)} had no positions open at the start, so everything there counts as new." for e in r["unlisted"]]
    opened = next(i for i in range(len(b)) if b.day[i] == day)
    if b.intraday and b.at[opened][11:16] > "09:20":
        limits.append(f"Minutes of {say.short_day(day)} are stored from {say.clock(b.at[opened])}.")
    page = Page(
        id="fno.oi.change", title="Open interest change", instrument=ask.symbol, window=window, live=b.intraday, data_timestamp=b.at[last], filters=ask.model_dump(mode="json"),
        head=[f"{ask.symbol} · {'expiry' if len(expiries) == 1 else 'expiries'} {', '.join(map(say.short_day, expiries))} · {say.strike(strikes[0])}–{say.strike(strikes[-1])}",
              f"{window[0].upper()}{window[1:]}" + (f", to {say.moment(b.at[last])}" if first is None else f", {say.short_day(day)}" if b.intraday else "")])
    behind = _sessions_since(day, now.date(), closed) if ask.end is None else 0
    return build.record(page, oi.read_change(x, cfg), [Source("Open interest counts", b.at[last], provisional=b.intraday)], cfg, now, behind, limits)
