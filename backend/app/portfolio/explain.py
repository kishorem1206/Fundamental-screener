"""What each Portfolio page shows, in fixed sentences (docs/ai-insights, phase A6). Every figure comes from the same function the page
itself uses, read again for the person who asks. Nothing here writes, and nothing is sent to a model."""
from __future__ import annotations

from datetime import date, datetime
from itertools import combinations
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.fundamental.framework import price_stats
from app.infrastructure.database.models import PortfolioPosition, PortfolioTrade
from app.insights import build, settings
from app.insights import render as say
from app.insights.contract import Page, Reading, Source
from app.insights.rules import portfolio as rules
from app.portfolio import analysis, connections, global_assets, reconcile
from app.portfolio import trade_analytics as ta
from app.portfolio import trade_engine as te
from app.portfolio import trade_reports as reports

Day = Field(None, pattern=r"^\d{4}-\d\d-\d\d$")
Named = Literal["overview", "holdings", "holding-analytics", "heatmap", "review", "allocation", "global", "positions", "performance", "journal", "pnl", "intraday", "tradebook", "reconciliation", "stocks",
                "alpha", "benchmarks", "daily", "anomalies", "behaviour", "strategy"]
TITLES = {"overview": "Overview", "holdings": "Holdings", "holding-analytics": "Holding Analytics", "heatmap": "Heatmap", "review": "Review", "allocation": "Allocation", "global": "US & Crypto", "positions": "Positions",
          "performance": "Performance", "journal": "Trade Journal", "pnl": "P&L Report", "intraday": "Intraday", "tradebook": "Tradebook", "reconciliation": "Reconciliation", "stocks": "Stock Analytics", "alpha": "Alpha Analysis",
          "benchmarks": "Benchmarks", "projections": "Projections", "daily": "Daily Log", "tax": "Tax Center", "anomalies": "Anomalies", "behaviour": "Behaviour", "strategy": "Strategy Lab"}
WITH_RANGE, WITH_SYMBOL = {"overview", "performance", "journal", "pnl", "daily"}, {"overview", "holdings", "performance", "journal", "pnl", "stocks"}
NO_RECORD = {"holdings", "holding-analytics", "heatmap", "review", "allocation", "global", "positions"}  # not made from the trade record
SINCE_FIRST = "since the first trade"


class _In(BaseModel):
    """What a page sends: its choices. Nothing else is accepted, so a browser cannot send a figure or a person."""
    model_config = ConfigDict(extra="forbid")


class PageIn(_In):
    start: str | None = Day
    end: str | None = Day
    symbol: str | None = Field(None, min_length=1, max_length=60)

    @model_validator(mode="after")
    def _in_order(self):
        if (self.start or self.end) and not (self.start and self.end and date.fromisoformat(self.start) <= date.fromisoformat(self.end)):
            raise ValueError("a period needs a first and a last day in order")
        return self


class TaxIn(_In):
    fy: str | None = Field(None, pattern=r"^FY \d{4}-\d\d$")


class Lump(_In):
    month: int = Field(ge=1, le=12)
    year: int = Field(ge=1, le=60)
    amount: float = Field(ge=0, le=1e12)


class ProjectionIn(_In):
    rate: float | None = Field(None, gt=-100, le=1000)  # None: the person's own yearly return
    years: int = Field(ge=1, le=40)
    monthly: float = Field(ge=0, le=1e10)
    lumps: list[Lump] = Field(default_factory=list, max_length=100)


class Asked:
    """One request: what was chosen, and the figures several rules share."""

    def __init__(self, db: Session, user_id: int, body: PageIn, now: datetime):
        self.db, self.user, self.now, self.cfg, self.r = db, user_id, now, settings.defaults(), Reading()
        self.start, self.end = (body.start and date.fromisoformat(body.start)), (body.end and date.fromisoformat(body.end))
        self.symbol = body.symbol and body.symbol.upper()
        self.limits: list[str] = []
        self.prices = self.held_at = None

    @property
    def range(self) -> str:
        return f"between {say.day(self.start.isoformat())} and {say.day(min(self.end, self.now.date()).isoformat() if self.end >= self.start and self.start <= self.now.date() else self.end.isoformat())}" if self.start else SINCE_FIRST

    def person(self) -> dict:
        """The person's own limits."""
        return analysis.settings(self.db, self.user)

    def held(self, by: str | None = None) -> dict:
        got = reports.holdings(self.db, self.user, by=by)
        self.used_prices()
        if got["source"] == "broker" and got["as_of"]:
            self.held_at = datetime.fromisoformat(str(got["as_of"])).astimezone(self.now.tzinfo).date().isoformat()
        if unpriced := sum(not h["priced"] for h in got["holdings"]):
            self.limits.append(f"{rules.count(unpriced, 'holding')} without a price {'is' if unpriced == 1 else 'are'} left out of the weights.")
        return got

    def used_prices(self) -> None:
        at = price_stats.as_of(self.db)
        self.prices = at and at.isoformat()


# ── What is held ──────────────────────────────────────────────────────────────

def _open_now(a: Asked, holdings: list[dict]) -> None:
    rules.open_result(a.r, sum(h["total_pnl"] for h in holdings), sum(h["invested_value"] for h in holdings), a.prices or a.now.date().isoformat(), [rules.Row("Holdings", str(len(holdings)))])


def _sector_shares(got: dict) -> list[tuple[str, float]]:
    return [(s["label"], s["weight_now"]) for s in got["distribution"]["by_sector"]]


def overview(a: Asked) -> None:
    got = a.held()
    mine = [h for h in got["holdings"] if not a.symbol or h["symbol"] == a.symbol]
    _open_now(a, mine)
    rules.concentration(a.r, got["holdings"], a.person(), a.symbol)
    if a.symbol:
        a.limits.append("The findings are for the chosen stock only.")
    else:
        rules.sectors(a.r, _sector_shares(got), a.person(), "the shares held")
        rules.contribution(a.r, [(h["symbol"], h["total_pnl"]) for h in mine if h["priced"]])
    if (days := ta.daily(a.db, a.user)["days"]) and mine:
        _today(a, mine, days[-1])
    if a.start:
        a.limits.append("On this page the chosen period changes only the yearly return.")
    a.limits.append("The page’s sector and market cap charts show shares of cost, and the weights here are at today’s prices.")


def _today(a: Asked, held: list[dict], last: dict) -> None:
    value, change = sum(h["current_value"] for h in held), [h["today_pnl"] for h in held if h["today_pnl"] is not None]
    before = value - sum(change)
    dated = sum(h["current_value"] for h in held if h["stock_id"] and h["today_pnl"] is not None)
    known = sum(h["current_value"] for h in held if h["today_pnl"] is not None)
    rose = sum(h["today_pnl"] > 0 for h in held if h["today_pnl"] is not None)
    rules.day(a.r, sum(change) / before * 100 if change and before > 0 else None, last["nifty_day_pct"], last["date"], a.cfg, (known - dated) / known * 100 if known else 0, [rules.Row("Holdings that rose", f"{rose} of {len(change)}")])


def holdings(a: Asked) -> None:
    got = a.held(by="account")
    mine = [h for h in got["holdings"] if not a.symbol or h["symbol"] == a.symbol]
    _open_now(a, mine)
    rules.breadth(a.r, mine)
    rules.concentration(a.r, got["holdings"], a.person(), a.symbol)
    a.limits.append("Covers all holdings of the page. The filters above its table are not followed.")


def holding_analytics(a: Asked) -> None:
    got = a.held()
    rules.concentration(a.r, got["holdings"], a.person())
    rules.sectors(a.r, _sector_shares(got), a.person(), "the shares held")
    rules.breadth(a.r, got["holdings"])
    rules.contribution(a.r, [(h["symbol"], h["total_pnl"]) for h in got["holdings"] if h["priced"]])
    a.limits.append("The page groups holdings by their share of cost, and the weights here are at today’s prices.")


def heatmap(a: Asked) -> None:
    got = a.held()
    rules.breadth(a.r, got["holdings"])
    rules.concentration(a.r, got["holdings"], a.person())
    a.limits.append("The map does not draw holdings of ₹500 or less. They are counted here.")


def review(a: Asked) -> None:
    got = analysis.analyse(a.db, a.user)
    if got["empty"]:
        return
    a.prices, cfg = got["prices_as_of"], got["settings"]
    rules.reviewed(a.r, got["holdings"], cfg)
    stocks = {h["stock_id"]: h["symbol"] for h in got["holdings"] if h["stock_id"] and h["asset_class"] == "EQUITY"}
    value = {s: 0.0 for s in stocks.values()}
    for h in got["holdings"]:
        if h["stock_id"] in stocks and h["asset_class"] == "EQUITY":
            value[stocks[h["stock_id"]]] += h["value"]
    changes = analysis._daily_returns(a.db, list(stocks), date.fromisoformat(got["prices_as_of"])) if stocks else {}
    pairs = [(stocks[x], stocks[y], analysis._corr(changes.get(x, {}), changes.get(y, {}))) for x, y in combinations(stocks, 2)]
    rules.moves_together(a.r, pairs, value, got["equity_book"], cfg)


def allocation(a: Asked) -> None:
    got = analysis.analyse(a.db, a.user)
    if got["empty"]:
        return
    a.prices, cfg, risk = got["prices_as_of"], got["settings"], got["risk"]
    rules.sectors(a.r, [(s["sector"], s["pct_of_equity"] or 0) for s in got["sectors"]], cfg, "equity")
    fall = risk.get("max_fall_1y_pct")
    rows = [rules.Row("Volatility", rules.of(risk["volatility_pct"]), "a year")] if risk.get("volatility_pct") is not None else []
    rules.fall(a.r, None if fall is None else -fall, risk.get("peak"), risk.get("trough"), cfg["drawdown_tolerance_pct"], risk.get("reason", ""), mix=True, rows=rows)


def foreign(a: Asked) -> None:
    got = global_assets.stored(a.db, a.user)
    rules.foreign(a.r, got)
    rules.contribution(a.r, [(h["symbol"], h["pnl"]) for h in got["holdings"] if h["pnl"] is not None], "lines")
    a.prices = max((h["price_date"][:10] for h in got["holdings"] if h["price_date"]), default=None)


def positions(a: Asked) -> None:
    rows = a.db.query(PortfolioPosition.quantity, PortfolioPosition.as_of).filter(PortfolioPosition.user_id == a.user).all()
    at = max((at for _, at in rows if at), default=None)
    rules.positions(a.r, [float(q or 0) for q, _ in rows], at and at.astimezone(a.now.tzinfo).isoformat(timespec="minutes"), a.now.date())


# ── The trades ────────────────────────────────────────────────────────────────

def _fall_days(days: list[dict]) -> tuple[str | None, str | None]:
    """The days of the largest fall, on the path trade_engine.max_drawdown measures."""
    level = top = 1.0
    peak, worst, out = days[0]["date"] if days else None, 0.0, (None, None)
    for d in days[1:]:
        level *= 1 + d["day_return_pct"] / 100
        if level > top:
            top, peak = level, d["date"]
        if (dd := (top - level) / top) > worst:
            worst, out = dd, (peak, d["date"])
    return out


def _payoff(a: Asked) -> dict:
    p = reports.performance(a.db, a.user, a.start, a.end, a.symbol)
    if not p.get("empty"):
        rules.payoff(a.r, p["closed_trades"], p["win_rate"], p["avg_winner"], p["avg_loser"], a.cfg)
    return p


def performance(a: Asked) -> None:
    p = _payoff(a)
    if p.get("empty"):
        return
    a.used_prices()
    rules.booked(a.r, p["realised_pnl"], p["closed_trades"], a.range)
    if p["unrealised_cost"] and p["unrealised_as_of"]:
        rules.open_result(a.r, p["unrealised_pnl"], p["unrealised_cost"], str(p["unrealised_as_of"]))
    trades = ta.load(a.db, a.user, a.symbol)
    days = [d for d in ta.daily(a.db, a.user, trades)["days"] if ta.in_range(date.fromisoformat(d["date"]), a.start, a.end)]
    if len(days) > 1:
        rules.fall(a.r, p["max_drawdown"], *_fall_days(days), None if a.symbol else a.person()["drawdown_tolerance_pct"])


def journal(a: Asked) -> None:
    _payoff(a)
    a.limits.append("Covers all closed trades of the chosen period and stock. The filters of the table are not followed.")


def pnl(a: Asked) -> None:
    trades = [t for t in reports._own(ta.load(a.db, a.user, a.symbol), a.symbol) if t.kind == "TRADE"]
    if not trades:
        return
    got = reports.journal(a.db, a.user, a.start, a.end, a.symbol, limit=1)
    rules.booked(a.r, got["gross_profit"], got["total"], a.range)
    traded = sum(t.qty * t.price for t in trades if ta.in_range(t.day, a.start, a.end))
    rules.charges(a.r, got["gross_profit"], got["charges"], traded, a.range)


def intraday(a: Asked) -> None:
    some = reports.intraday(a.db, a.user)["sessions"]
    won, lost = [s["pnl"] for s in some if s["won"]], [-s["pnl"] for s in some if not s["won"]]
    rules.payoff(a.r, len(some), len(won) / len(some) * 100 if some else 0, sum(won) / len(won) if won else 0, sum(lost) / len(lost) if lost else 0, a.cfg, "intraday session")


def nothing(a: Asked) -> None:
    """The page is about the trade record alone."""


def stocks(a: Asked) -> None:
    rows = [s for s in reports.stocks(a.db, a.user) if not a.symbol or s["symbol"] == a.symbol]
    if not rows:
        return
    held = [h for h in a.held()["holdings"] if not a.symbol or h["symbol"] == a.symbol]
    a.limits.clear()  # this page has no weights
    rules.booked(a.r, sum(s["realised_pnl"] for s in rows), sum(s["closed"] for s in rows), SINCE_FIRST)
    traded = {s["symbol"] for s in rows}
    _open_now(a, [h for h in held if h["priced"] and h["symbol"] in traded])
    if not a.symbol:
        rules.contribution(a.r, [(s["symbol"], s["total_pnl"]) for s in rows], "stocks")
        a.limits.append("The gains and losses compared here are booked and open together, over the whole trade record.")


def _periods(a: Asked, rows: list[dict]) -> None:
    largest: dict[str, float] = {}
    for m in ta.realised(a.db, a.user).matches:
        name = te.period_bucket(m.holding_days)
        largest[name] = max(largest.get(name, 0.0), m.profit)
    rules.bucket(a.r, "PERIOD", rows, a.cfg, largest)


def alpha(a: Asked) -> None:
    got = reports.alpha(a.db, a.user)
    rules.bucket(a.r, "SECTOR", [b for b in got["by_sector"] if b["label"] not in (*rules.FUNDS, *rules.NO_SECTOR)], a.cfg)
    _periods(a, got["by_holding_period"])


def behaviour(a: Asked) -> None:
    got = reports.behaviour(a.db, a.user)
    if not got["empty"]:
        _periods(a, got["by_holding_period"])


def strategy(a: Asked) -> None:
    if not _payoff(a).get("empty"):
        _periods(a, reports.alpha(a.db, a.user)["by_holding_period"])


def benchmarks(a: Asked) -> None:
    got = reports.market_comparison(a.db, a.user)
    if not got["empty"]:
        a.used_prices()
        rules.index(a.r, got, ta.load(a.db, a.user)[0].day.isoformat(), a.cfg)


def daily(a: Asked) -> None:
    got = reports.daily_log(a.db, a.user, a.start, a.end)
    if got["days"]:
        a.used_prices()
        last = got["days"][-1]
        rules.day(a.r, last["day_return_pct"], last["nifty_day_pct"], last["date"], a.cfg)
        rules.days(a.r, got["summary"], sum(d["beat_nifty"] is not None for d in got["days"]))
        a.limits.append("The returns here take out the effect of when money was put in, so they differ from the yearly return on Benchmarks.")


def anomalies(a: Asked) -> None:
    rules.jumps(a.r, reports.anomalies(a.db, a.user))


READ = {"overview": overview, "holdings": holdings, "holding-analytics": holding_analytics, "heatmap": heatmap, "review": review, "allocation": allocation, "global": foreign, "positions": positions, "performance": performance,
        "journal": journal, "pnl": pnl, "intraday": intraday, "tradebook": nothing, "reconciliation": nothing, "stocks": stocks, "alpha": alpha, "benchmarks": benchmarks, "daily": daily, "anomalies": anomalies,
        "behaviour": behaviour, "strategy": strategy}


def _made(a: Asked, page: str, filters: BaseModel, head: list[str]) -> dict:
    last = None
    if page not in NO_RECORD and page != "projections":
        last = a.db.query(func.max(PortfolioTrade.trade_date)).filter(PortfolioTrade.user_id == a.user).scalar()
        if last:
            open_items = reconcile.overview(a.db, a.user)
            rules.record(a.r, connections.missing_trade_days(a.db, a.user), open_items["exceptions"], open_items["summary"]["to_review"])
    sources = [Source(name, at, dated=True) for name, at in (("the broker’s holdings", a.held_at), ("prices", a.prices), ("the last stored trade", last and last.isoformat())) if at]
    as_of = max((s.as_of for s in sources), default=a.now.date().isoformat())
    return build.record(Page(f"pf.{page}", f"Portfolio · {TITLES[page]}", "", "", head, filters.model_dump(exclude_none=True), as_of), a.r, sources, a.cfg, a.now, limits=a.limits)


def explain(db: Session, user_id: int, page: str, body: PageIn, now: datetime) -> dict:
    if (body.start and page not in WITH_RANGE) or (body.symbol and page not in WITH_SYMBOL):
        raise ValueError("This page does not use that choice")
    a = Asked(db, user_id, body, now)
    READ[page](a)
    head = [a.symbol] if a.symbol else []
    if page in WITH_RANGE:
        head.append(a.range[:1].upper() + a.range[1:])
    return _made(a, page, body, head)


def tax(db: Session, user_id: int, body: TaxIn, now: datetime) -> dict:
    a = Asked(db, user_id, PageIn(), now)
    got = reports.tax(db, user_id, body.fy)
    if not got.get("financial_year"):
        return _made(a, "tax", body, [])
    rules.exemption(a.r, got)
    return _made(a, "tax", body, [got["financial_year"]])


def projections(db: Session, user_id: int, body: ProjectionIn, now: datetime) -> dict:
    a = Asked(db, user_id, PageIn(), now)
    start = sum(h["current_value"] for h in a.held()["holdings"])
    a.limits.clear()  # every holding is in the starting figure
    own = reports.overview(db, user_id).get("xirr") if body.rate is None else None
    assumed = body.rate is None and own is None
    rules.projection(a.r, start, body.rate if body.rate is not None else own if own is not None else 12.0, body.years, body.monthly, [((x.year - 1) * 12 + x.month, x.amount) for x in body.lumps], assumed)
    return _made(a, "projections", body, [rules.count(body.years, "year")])
