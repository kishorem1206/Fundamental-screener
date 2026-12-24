"""What the Markets pages show, in fixed sentences (docs/ai-insights, phase A7a): Daily, Structure with its tabs and one index, and
Macro with the results calendar. Every figure comes from the function the page itself uses. Nothing here writes or calls a model."""
from __future__ import annotations

from datetime import date, datetime
from typing import Literal

import pandas as pd
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.infrastructure.database.models import MacroPoint
from app.insights import build, settings
from app.insights import render as say
from app.insights.contract import Page, Reading, Source
from app.insights.days import closed_days, sessions_since
from app.insights.registry_markets import BREADTH, DAILY, HISTORY, INDEX, MACRO, ROTATION
from app.insights.rules import markets as rules
from app.markets.daily import lists, research, session
from app.markets.macro import overview as macro
from app.markets.macro import results
from app.markets.structure import history, view
from app.markets.structure import settings as method
from app.prices.benchmarks import MARKET

Day = r"^\d{4}-\d\d-\d\d$"
Benchmark = Literal["Nifty 50", "Nifty 500"]
UNIVERSES = {"all": "All NSE shares", "nifty-50": "Nifty 50", "nifty-100": "Nifty 100", "nifty-200": "Nifty 200", "nifty-500": "Nifty 500", "watch": "Watchlist"}
BASKETS = {"all": "All stocks", "nifty-50": "Nifty 50", "nifty-500": "Nifty 500", "nifty-midcap-150": "Midcap 150", "nifty-smallcap-250": "Smallcap 250"}  # the breadth tab's lists
PARTS = {"movers": "Daily movers", "unusual": "Unusual volume", "expansion": "Price & volume expansion", "highs": "Highs & lows", "closing": "Closing strength", "accumulation": "Accumulation", "delivery": "Delivery activity",
         "sectors": "Sector rotation", "research": "Research shortlist"}
GROUPS = {"SECTOR": ("SECTOR", "THEME"), "BROAD": ("BROAD", "SIZE"), "ALL": ("SECTOR", "THEME", "BROAD", "SIZE")}
GROUP_NAMES = {"SECTOR": "sectors and themes", "BROAD": "broad and size indices", "ALL": "indices"}
FRAMES = {"1D": "Daily", "1W": "Weekly", "1M": "Monthly"}
WEEK = 5
COVERED = 0.9  # the page calls a day's averages incomplete under this share of the shares


class _In(BaseModel):
    """What a page sends: its choices. Nothing else is accepted, so a browser cannot send a figure."""
    model_config = ConfigDict(extra="forbid")


class ListIn(_In):
    """The list on screen and the limits a person can change in it."""
    id: str | None = Field(None, max_length=20)
    rvol: float = Field(2, ge=0, le=1000)
    pv: Literal["any", "up-up", "down-up", "up-down", "down-down"] = "any"
    tight: bool = False
    near_high: bool = False
    frame: Literal["1D", "1W", "1M"] = "1D"
    change: float = Field(3, ge=-1000, le=1000)
    clv: float = Field(0.5, ge=-100, le=100)
    rsi: bool = False
    breakout: bool = False
    score: float = Field(60, ge=0, le=100)
    met: int = Field(4, ge=0, le=7)
    need: list[str] = Field(default_factory=list, max_length=7)


class DailyIn(_In):
    on: str | None = Field(None, pattern=Day)
    universe: Literal["all", "nifty-50", "nifty-100", "nifty-200", "nifty-500", "watch"] = "all"
    q: str = Field("", max_length=80)
    sector: str = Field("", max_length=80)
    mcap: str = Field("", max_length=20)
    min_price: float = Field(0, ge=0)
    max_price: float | None = Field(None, ge=0)
    min_turnover: float = Field(1, ge=0)
    etfs: bool = False
    part: Literal["movers", "unusual", "expansion", "highs", "closing", "accumulation", "delivery", "sectors", "research"] = "movers"
    list: ListIn = Field(default_factory=ListIn)


class StructureIn(_In):
    benchmark: Benchmark = "Nifty 50"
    timeframe: Literal["1D", "1W", "1M"] = "1D"
    group: Literal["SECTOR", "BROAD", "ALL"] = "SECTOR"


class BreadthIn(_In):
    universe: Literal["all", "nifty-50", "nifty-500", "nifty-midcap-150", "nifty-smallcap-250"] = "all"


class HistoryIn(_In):
    benchmark: Benchmark = "Nifty 50"


class IndexIn(_In):
    name: str = Field(min_length=1, max_length=80)
    benchmark: Benchmark = "Nifty 50"


class MacroIn(_In):
    on: str | None = Field(None, pattern=Day)  # the day picked in the results calendar


# ── Figures several pages share ──

class _Closes:
    """The two broad indices, one row a day, up to the day asked for."""

    def __init__(self, db: Session, day: str):
        rows = pd.read_sql(text("select bar_date, index_name, close from index_bars_daily where index_name = any(:n) and bar_date <= :d order by bar_date"), db.bind, params={"n": [rules.LARGE, rules.BROAD], "d": day})
        self.at = rows.pivot(index="bar_date", columns="index_name", values="close").astype(float).reindex(columns=[rules.LARGE, rules.BROAD]).dropna()
        self.changes = self.at.pct_change().dropna() * 100
        self.today = bool(len(self.at)) and self.at.index[-1].isoformat() == day

    def change(self, name: str) -> float | None:
        return float(self.changes[name].iloc[-1]) if self.today and len(self.changes) else None

    def past_gaps(self) -> list[float]:
        gap = self.changes[rules.LARGE] - self.changes[rules.BROAD]
        return [float(v) for v in (gap.iloc[:-1] if self.today else gap)]

    def over(self, name: str, days: int) -> float | None:
        return float((self.at[name].iloc[-1] / self.at[name].iloc[-1 - days] - 1) * 100) if self.today and len(self.at) > days else None


class _Taking:
    """How many shares of one list took part, day by day, up to the day asked for (market_breadth_daily)."""

    def __init__(self, db: Session, universe: str, day: str):
        rows = pd.read_sql(text("select bar_date, stocks, advances, declines, unchanged, above_20, above_50, above_200, new_highs, new_lows from market_breadth_daily where universe = :u and bar_date <= :d order by bar_date"),
                           db.bind, params={"u": universe, "d": day}).set_index("bar_date").astype(float)
        self.on = rows.index[-1].isoformat() if len(rows) else None
        self.rows, self.today = rows, self.on == day

    def row(self, back: int = 0) -> dict | None:
        """The day itself, or the one `back` sessions before it; None where the day is not stored."""
        if not self.today or len(self.rows) <= back:
            return None
        return {k: None if v != v else v for k, v in self.rows.iloc[-1 - back].items()}

    def past_shares(self) -> list[float]:
        before = self.rows.iloc[:-1] if self.today else self.rows
        return [float(v) for v in (before.advances / (before.advances + before.declines) * 100).dropna()]

    def past_moves(self) -> list[float]:
        moves = self.rows.above_200.diff(WEEK).abs()
        return [float(v) for v in (moves.iloc[:-1] if self.today else moves).dropna()]


def _record(id: str, title: str, name: str, head: list[str], filters: dict, day: str, r: Reading, sources: list[Source], now: datetime, limits: list[str] | None = None, asked_old: bool = False, live: bool = False) -> dict:
    behind = 0 if asked_old or live else sessions_since(day[:10], now.date(), closed_days())
    return build.record(Page(id, title, name, "on the day", head, filters, day, live), r, sources, settings.defaults(), now, behind, limits or [])


# ── Daily ──

def _filtered(body: DailyIn, rows: list[dict], sector: bool = True) -> list[dict]:
    """As the page filters them, in DailyPage.tsx."""
    q = body.q.strip().lower()
    inside = lambda r: (body.etfs or not r["etf"]) and (not q or q in r["symbol"].lower() or q in r["name"].lower()) and (not body.mcap or r["mcap_class"] == body.mcap)  # noqa: E731
    most = body.max_price or float("inf")
    return [r for r in rows if inside(r) and body.min_price <= (r["close"] or 0) <= most and (not body.min_turnover or (r["avg_turnover20_cr"] or 0) >= body.min_turnover) and (not sector or not body.sector or r["sector"] == body.sector)]


def _shown_list(db: Session, r: Reading, body: DailyIn, rows: list[dict], open_now: bool, limits: list[str]) -> str | None:
    """The findings for the table under the lists' tabs, and the name of that table."""
    if body.part == "research":
        readings = research.readings(db)["stocks"]
        mine = {x["stock_id"]: x for x in rows if x["stock_id"] and not x["etf"]}
        names, ids = [c[0] for c in lists.CHECKS.values()], [*lists.CHECKS]
        rules.shortlist(r, [*lists.checked([*mine.values()], readings).values()], names, body.list.met, [ids.index(n) for n in body.list.need if n in ids])
        if days := sorted(d for s in mine if s in readings for _, _, key in lists.CHECKS.values() if key and (d := readings[s].get(key))):
            limits.append(f"The checks read other pages’ figures of {say.day(days[0])} to {say.day(days[-1])}." if days[0] != days[-1] else f"The checks read other pages’ figures of {say.day(days[0])}.")
        return PARTS["research"]
    if body.part == "delivery" and open_now:
        r.asked.append("the list on screen")
        r.gaps.append(rules.Gap("MK_PARTICIPATION_001", "delivery", "NSE publishes it only after the session"))
        return None
    found = lists.find(body.part, body.list.id, lists.Chosen(**body.list.model_dump(exclude={"id", "met", "need"})))
    if not found:
        return None
    rules.passing(r, found.title, found.limits, [x["change_pct"] for x in lists.rows_of(found, rows)], len(rows))
    if open_now:
        limits.append("The session is still running, so volume is only part of a day.")
    return found.title


def daily(db: Session, body: DailyIn, now: datetime) -> dict:
    got = session.get(db, body.on and date.fromisoformat(body.on))
    if not got["session"]:
        raise LookupError(got.get("reason") or "No session is stored")
    cfg, r, day, limits = settings.defaults(), Reading(), got["session"], []
    running = bool(got.get("provisional"))
    universe = [x for x in got["rows"] if body.universe == "all" or (x["watch"] if body.universe == "watch" else body.universe in x["universes"])]
    counted = [x for x in universe if body.etfs or not x["etf"]]  # the strip at the top follows the list and the ETF switch only
    closes = _Closes(db, day)
    taking = _Taking(db, body.universe, day) if body.universe != "watch" else None
    up, down = sum((x["change_pct"] or 0) > 0 for x in counted), sum((x["change_pct"] or 0) < 0 for x in counted)
    own = rules.LARGE if body.universe == "nifty-50" else rules.BROAD
    change = {n: m.get("change_pct") for n, m in got["indices"].items() if m.get("available")}
    rules.advance(r, up, down, sum(x["change_pct"] == 0 for x in counted), taking.past_shares() if taking else [], rules.Move(own, change[own]) if change.get(own) is not None else None, cfg)
    rules.size_gap(r, change.get(rules.LARGE), change.get(rules.BROAD), closes.past_gaps(), cfg)
    known = got["breadth"].get(body.universe)
    if taking:
        in_app = sum(bool(x["stock_id"]) for x in counted)
        partial = "it covers only part of the shares of that day" if known and known["stocks"] < COVERED * in_app else ""
        rules.averages(r, known and taking.row(), taking.row(WEEK), taking.past_moves(), closes.over(rules.BROAD, WEEK), cfg, "market", partial)
    else:
        limits.append("A watchlist has no stored past, so nothing about it is called usual.")
    if counted:
        rules.highs_lows(r, sum(x.get("new_high52") is True for x in counted), sum(x.get("new_low52") is True for x in counted))
    present = sorted({x["sector"] for x in _filtered(body, universe, sector=False) if x["sector"] and x["change_pct"] is not None})
    indices = got.get("sector_indices", {})
    priced = [(s, indices[s]["index"], indices[s]["change_pct"], indices[s]["kind"] == "closest") for s in present if s in indices and indices[s]["change_pct"] is not None]
    rules.sectors(r, priced, len(present) - len(priced))
    title = _shown_list(db, r, body, _filtered(body, universe), running and bool(got.get("market_open")), limits)
    if body.part == "sectors":
        limits.append(f"The rotation classes on this tab come from Market Structure and compare with the {MARKET}.")
    if body.part == "movers" and not title:
        limits.append("The list on screen only ranks shares, so it has no reading of its own.")
    at = got.get("live_as_of") if running and got.get("live_as_of") else day
    head = [say.moment(at), UNIVERSES[body.universe] + (" with ETFs" if body.etfs else ""), title or PARTS[body.part]]
    return _record(DAILY, "Daily", UNIVERSES[body.universe], head, body.model_dump(), at, r, [Source("NSE’s daily figures", at, running)], now, limits, body.on is not None and day != session.sessions(db)[-1].isoformat(), running)


# ── Structure ──

_READINGS = "Market Structure readings"


def structure(db: Session, body: StructureIn, now: datetime) -> dict:
    cfg, live, r = settings.defaults(), method.load(db), Reading()
    got, turned = view.overview(db, body.benchmark), view.rotation(db, body.benchmark, body.timeframe, "1M")
    if not got["as_of"]:
        raise LookupError("Market Structure has not been worked out yet")
    day = got["as_of"]
    rules.condition(r, got["condition"], got["condition_since"], got["decided_by"], got["reasons"])
    closes, taking = _Closes(db, day), _Taking(db, "all", day)
    rules.size_gap(r, closes.change(rules.LARGE), closes.change(rules.BROAD), closes.past_gaps(), cfg, "breadth")
    rules.averages(r, taking.row(), taking.row(WEEK), taking.past_moves(), closes.over(rules.BROAD, WEEK), cfg)
    if got["breadth"]:
        rules.highs_lows(r, got["breadth"]["new_highs"], got["breadth"]["new_lows"], "breadth")
    rules.rotation(r, [x for x in turned["indices"] if x["group"] in GROUPS[body.group]], GROUP_NAMES[body.group], body.benchmark, body.timeframe, int(live["new_weakening_bars"]))
    limits = []
    if body.timeframe != "1D" and turned["as_of"] and _unfinished(turned["as_of"], body.timeframe):
        limits.append(f"The last {rules.BARS[body.timeframe]} is not over, so its readings can still change.")
    return _record(ROTATION, "Market Structure", body.benchmark, [say.day(day), f"against the {body.benchmark}", FRAMES[body.timeframe]], body.model_dump(), day, r, [Source(_READINGS, day)], now, limits)


def _unfinished(day: str, timeframe: str) -> bool:
    """Whether trading days of the same week or month follow the day."""
    d, closed = date.fromisoformat(day), closed_days()
    same = (lambda x: x.isocalendar()[:2] == d.isocalendar()[:2]) if timeframe == "1W" else (lambda x: (x.year, x.month) == (d.year, d.month))
    later = [x.date() for x in pd.date_range(d, periods=32)[1:]]
    return any(same(x) and x.weekday() < 5 and x.isoformat() not in closed for x in later)


def breadth(db: Session, body: BreadthIn, now: datetime) -> dict:
    cfg, r = settings.defaults(), Reading()
    every = {u: rows[-1] for u, rows in view.breadth(db, [*BASKETS], 1).items() if rows}
    if body.universe not in every:
        raise LookupError("Breadth has not been worked out yet")
    b, name = every[body.universe], BASKETS[body.universe]
    day = b["date"]
    closes, taking = _Closes(db, day), _Taking(db, body.universe, day)
    own = rules.LARGE if body.universe == "nifty-50" else rules.BROAD
    moved = closes.change(own)
    rules.advance(r, b["advances"], b["declines"], b["unchanged"], taking.past_shares(), rules.Move(own, moved) if moved is not None else None, cfg, "breadth")
    rules.averages(r, taking.row(), taking.row(WEEK), taking.past_moves(), closes.over(rules.BROAD, WEEK), cfg)
    rules.highs_lows(r, b["new_highs"], b["new_lows"], "breadth")
    rules.lists(r, {BASKETS[u]: x for u, x in every.items()})
    return _record(BREADTH, "Breadth", name, [say.day(day), name], body.model_dump(), day, r, [Source(_READINGS, day)], now)


def past(db: Session, body: HistoryIn, now: datetime) -> dict:
    got, r = history.summary(db, body.benchmark), Reading()
    if not got["from"]:
        raise LookupError("No history is stored yet")
    rules.spells(r, got["lasted"])
    rules.condition_days(r, got["regimes"]["by_condition"])
    head = [f"{say.month(got['from'])} to {say.month(got['to'])}", f"against the {body.benchmark}"]
    return _record(HISTORY, "Market history", body.benchmark, head, body.model_dump(), got["to"], r, [Source(_READINGS, got["to"])], now,
                   ["The page’s returns after each move are of overlapping cases from one market period, so they are not summed up here."])


def index(db: Session, body: IndexIn, now: datetime) -> dict:
    got = view.index_detail(db, body.name, body.benchmark)
    if got is None:
        raise LookupError(f"No readings for {body.name}")
    x, r = got["reading"], Reading()
    ranked = sum(y["rank"] is not None for y in view.rotation(db, body.benchmark, "1D", "1M")["indices"])
    rules.one_index(r, x, got["moves"][0]["date"] if got["moves"] else None, ranked, body.benchmark)
    rules.members(r, x["label"], [m["vs_index_1m"] for m in got["members"]])
    return _record(INDEX, x["label"], x["label"], [say.day(x["as_of"]), f"against the {body.benchmark}"], body.model_dump(), x["as_of"], r, [Source(_READINGS, x["as_of"])], now)


# ── Macro ──

def macro_page(db: Session, body: MacroIn, now: datetime) -> dict:
    cfg, r, got = settings.defaults(), Reading(), macro.overview(db)
    series = {s["id"]: rules.Series(s["label"], s["value"], s["date"], s["stale"]) for g in got["groups"] for s in g["series"]}
    if not series:
        raise LookupError("No reading is stored yet")
    rules.rates(r, series)
    points = lambda sid: [(d.isoformat(), float(v)) for d, v in db.query(MacroPoint.on_date, MacroPoint.value).filter(MacroPoint.series == sid).order_by(MacroPoint.on_date)]  # noqa: E731
    old = lambda sid: sid in series and series[sid].old  # noqa: E731
    biggest = sorted(((s["sector"], s["net_cr"]) for s in got["sector_flows"]), key=lambda x: -abs(x[1]))[:3]
    equity = points("fpi_equity_daily")
    rules.flows(r, "shares", equity, old("fpi_equity_daily"), biggest, cfg)
    rules.flows(r, "bonds", points("fpi_debt_daily"), old("fpi_debt_daily"), [], cfg)
    rules.rupee(r, points("usd_inr"), equity[-int(cfg["mc_flow_days"]):][0][0] if equity and not old("fpi_equity_daily") else None, old("usd_inr"))
    rules.old_readings(r, [*series.values()])
    if body.on:
        rules.results(r, body.on, results.day(db, date.fromisoformat(body.on)), now.date().isoformat())
    used = [("policy and bond rates", "gsec_10y"), ("inflation", "cpi_inflation"), ("the US yield", "us_10y"), ("foreign money", "fpi_equity_daily")]
    sources = [Source(name, series[sid].date, dated=True) for name, sid in used if sid in series]
    newest = max(s.date for s in series.values())
    return _record(MACRO, "Market & Macro", "India", [f"newest reading {say.day(newest)}"] + ([f"results of {say.day(body.on)}"] if body.on else []), body.model_dump(), newest, r, sources, now)
