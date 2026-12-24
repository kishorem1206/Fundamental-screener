"""Gathers what a Full analysis tab, or a fundamental screen of the chart page, shows and hands it to the summary rules (app/insights).
Reads only; no model is called and nothing is built. The figures come from the same functions as the tab."""
from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.fundamental.calculations import finance_arm, screener_roce
from app.fundamental.calculations.financial_companies import FINANCIAL, LENDERS
from app.fundamental.pipeline import analysis_in_hand
from app.fundamental.sectors.registry import get_framework
from app.infrastructure.database import metric_store
from app.infrastructure.database.models import FundamentalAnalysis, Stock
from app.insights import build, settings
from app.insights import render as say
from app.insights.contract import Page, Reading, Source
from app.insights.registry_fa import PAGES
from app.insights.rules import fundamental as rules
from app.insights.rules import industry
from app.insights.rules import scores as score_rules

Tab = Literal["overview", "editorial", "financials", "quarterly", "kpis", "lender", "pl", "balance", "cash", "scores", "sector", "peers", "risks", "news", "calendar", "concall", "deep"]
Screen = Literal["financials", "business", "quality", "forecast"]
Basis = Literal["CONSOLIDATED", "STANDALONE"]
TITLES = {"overview": "Overview", "editorial": "Editorial Report", "financials": "Financials", "quarterly": "Quarterly", "kpis": "Company KPIs", "lender": "ROE & Valuation", "pl": "P&L Intelligence", "balance": "Balance Sheet", "cash": "Cash Flow",
          "scores": "Scores", "sector": "Sector", "peers": "Peers", "risks": "Risks & Catalysts", "news": "News", "calendar": "Calendar", "concall": "Concall", "deep": "Deep Report", "business": "Business", "quality": "Quality", "forecast": "Forecast"}


class TabIn(BaseModel):
    """What a tab sends: which analysis, and the basis chosen on it. Nothing else is accepted, so a browser cannot send a figure."""
    model_config = ConfigDict(extra="forbid")
    analysis_id: str = Field(min_length=1, max_length=40)
    basis: Basis | None = None


class ScreenIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    symbol: str = Field(min_length=1, max_length=60)


class Company:
    """One company's figures, each read once and only when a rule needs it. `routes` holds the tabs' own functions."""

    def __init__(self, db: Session, stock: Stock, analysis: FundamentalAnalysis | None, basis: Basis | None, routes: dict[str, Callable]) -> None:
        self.db, self.stock, self.analysis, self.basis, self.routes, self.cache = db, stock, analysis, basis, routes, {}
        self.metrics = (analysis.metrics if analysis else None) or {}
        self.sector = (analysis.sector_analysis if analysis else None) or {}
        self.framework = get_framework(stock.sector or "", industry=stock.industry or "", basic_industry=stock.basic_industry or "")
        kind = self.framework.sector_name
        self.lender, self.financial = kind in LENDERS, kind in FINANCIAL
        self.sources: dict[str, Source] = {}
        for x in (stock, analysis):  # kept readable after the connection is handed back
            if x is not None:
                db.expunge(x)

    def get(self, name: str) -> dict:
        """A tab's own figures. A tab that has nothing answers 404, which reads as empty here."""
        if name not in self.cache:
            from fastapi import HTTPException
            self.db.rollback()  # hands the connection back: most of these functions open their own, and the app has ten in all
            try:
                self.cache[name] = self.routes[name](self) or {}
            except HTTPException as e:
                if e.status_code not in (404, 409):
                    raise
                self.cache[name] = {}
        return self.cache[name]

    def source(self, name: str, as_of: object) -> None:
        if as_of:
            self.sources.setdefault(name, Source(name, str(as_of)[:10], dated=True))

    def statements(self, name: str, title: str) -> dict:
        d = self.get(name)
        self.source(title, d.get("period"))
        return d

    def arm(self) -> str | None:
        if self.financial:
            return None
        found = finance_arm.find(self.db, self.stock.id)
        return finance_arm.sentence(found) if found else None

    def debt_limits(self) -> list[float]:
        return industry.debt_limits(self.framework.red_flag_rules_for(self.stock.basic_industry))


def _yearly(c: Company, name: str) -> dict[str, float | None]:
    """A line of Screener's yearly statements in crore, the source of its growth rates too, so a sentence never mixes two sources."""
    return {k: v.get(name) for k, v in (c.statements("pl", "the yearly statements").get("cascade") or {}).items()}


def _screener_rate(c: Company, name: str) -> float | None:
    """The three-year rate Screener prints: the one stored with the analysis, or for a page without one the last one read."""
    if c.analysis:
        return c.metrics.get(f"{name}_cagr_3y") if (c.metrics.get("_metric_sources") or {}).get(f"{name}_cagr_3y") == "SCREENER_WIDGET" else None
    row = metric_store.get_latest_period_value(c.db, c.stock.id, f"screener_{name}_cagr_3y", statement_type="CONSOLIDATED")
    return float(row.value) if row is not None and row.value is not None else None


def _growth(c: Company, r: Reading, cfg: dict) -> None:
    stored = {k: v / 1e7 for k, v in (c.metrics.get("revenue_series") or {}).items() if v is not None}  # kept in rupees
    revenue, theirs = _yearly(c, "revenue"), _screener_rate(c, "revenue")
    if len(rules.known(revenue)) < 2 and stored:
        c.source("the stored analysis", c.analysis.completed_at)
        revenue = stored
    rules.revenue_growth(r, revenue, theirs, c.financial, cfg, stored, c.metrics.get("revenue_cagr_3y"))


def _profit(c: Company, r: Reading, cfg: dict) -> None:
    rules.profit_vs_revenue(r, _yearly(c, "revenue"), _yearly(c, "pat"), (_screener_rate(c, "revenue"), _screener_rate(c, "pat")), c.financial, cfg)


def _returns(c: Company, r: Reading, cfg: dict) -> None:
    now, by_year = c.metrics.get("roce"), c.metrics.get("roce_series") or {}
    if by_year:
        c.source("the stored analysis", c.analysis.completed_at)
    else:
        now, by_year = screener_roce.latest(c.db, c.stock.id), screener_roce.series(c.db, c.stock.id)["values"]
        c.source("the yearly statements", max(by_year, default=None))
    rules.returns(r, now, by_year, c.financial, cfg)


def _sector(c: Company, r: Reading, cfg: dict) -> None:
    c.source("the stored analysis", c.analysis.completed_at)
    industry.industry_rules(r, c.framework.red_flag_rules_for(c.stock.basic_industry), c.sector, c.metrics, c.financial)


def _risks(c: Company, r: Reading, page: str) -> None:
    if page == "fa.deep":
        listed = [{"title": x["kind"], "text": x["text"], "severity": x["severity"]} for x in c.get("deep").get("risks") or []]
        if listed or c.get("deep"):
            rules.risks(r, listed, [], c.financial)
        return
    c.source("the stored analysis", c.analysis.completed_at)
    rules.risks(r, c.analysis.risks or [], c.analysis.catalysts or [], c.financial)


def _bands(c: Company, r: Reading) -> None:
    bands = c.get("bands")
    c.source("prices", ((bands.get("pe") or {}).get("summary") or {}).get("week"))
    industry.pe_history(r, bands)


def _peers(c: Company, r: Reading, cfg: dict) -> None:
    c.source("the stored analysis", c.analysis and c.analysis.completed_at)
    industry.valuation_peers(r, c.metrics, (c.analysis.peers if c.analysis else None) or {}, c.financial, cfg)


def _news(c: Company, r: Reading, now: datetime) -> None:
    dates = [n["published_at"] for n in c.get("news").get("news") or [] if n.get("published_at")]
    c.source("stories", max(dates, default=None))
    rules.news_count(r, dates, now.date().isoformat())


def _call(c: Company, r: Reading) -> None:
    d = c.get("concall")
    last = d.get("latest_transcript") or {}
    c.source("the call", last.get("call_date") or last.get("filing_date"))
    rules.guidance(r, d)


def _deep(c: Company, r: Reading) -> None:
    d = c.get("deep")
    c.source("the deep report", d.get("generated"))
    rules.deep_values(r, d.get("valuation"), bool(d))


def _days(c: Company, r: Reading) -> None:
    d, cal = c.get("moves"), c.get("calendar").get("calendar") or {}
    c.source("the results day", ((d.get("events") or [{}])[0]).get("on"))
    rules.results_days(r, d, cal.get("next_earnings_date") if str(cal.get("next_earnings_date") or "") >= datetime.now().date().isoformat() else None)


def _kpis(c: Company, r: Reading) -> None:
    d = c.get("kpis")
    c.source("the company’s filing", next((f["filed_on"] for f in d.get("filings") or [] if f["status"] == "READ"), None))
    rules.company_kpis(r, d)


def _owners(c: Company, r: Reading, cfg: dict) -> None:
    quarters = c.get("owners").get("quarterly") or []
    c.source("the holdings", max((q["period_end"] for q in quarters), default=None))
    rules.ownership(r, quarters, cfg)


def _lender(c: Company, r: Reading) -> None:
    if c.lender:
        c.source("the stored analysis", c.analysis.completed_at)
        industry.lender_quality(r, c.get("roe"), c.sector, c.metrics, True)


def _readings(c: Company, r: Reading, page: str, cfg: dict, now: datetime) -> dict[str, Callable[[], None]]:
    return {
        "REVENUE_GROWTH": lambda: _growth(c, r, cfg), "PROFIT_VS_REVENUE": lambda: _profit(c, r, cfg), "RETURNS": lambda: _returns(c, r, cfg),
        "MARGIN_DIRECTION": lambda: rules.margins(r, c.statements("pl", "the yearly statements").get("margins") or {}),
        "EARNINGS_MIX": lambda: rules.earnings_mix(r, c.statements("pl", "the yearly statements"), c.financial),
        "CASH_CONVERSION": lambda: rules.cash_conversion(r, c.statements("cash", "the cash-flow statement"), c.financial), "FCF_PATTERN": lambda: rules.free_cash(r, c.statements("cash", "the cash-flow statement"), c.financial),
        "CASH_PATTERNS": lambda: rules.cash_patterns(r, c.statements("cash", "the cash-flow statement"), c.financial),
        "LEVERAGE": lambda: rules.leverage(r, c.statements("balance", "the balance sheet"), c.debt_limits(), c.arm(), c.financial),
        "WORKING_CAPITAL": lambda: rules.working_capital(r, c.statements("balance", "the balance sheet"), c.financial, cfg), "BALANCE_FLAGS": lambda: rules.balance_flags(r, c.statements("balance", "the balance sheet"), c.financial),
        "INTEREST_COVER": lambda: rules.interest_cover(r, c.metrics.get("interest_coverage"), (c.get("balance").get("liabilities") or {}).get("borrowings"), c.financial),
        "QUARTER": lambda: rules.quarter(r, c.statements("quarterly", "the quarterly results"), cfg), "QUARTER_FLAGS": lambda: rules.quarter_flags(r, c.statements("quarterly", "the quarterly results")),
        "SCORE_PARTS": lambda: (c.source("the stored analysis", c.analysis.completed_at), rules.score_parts(r, c.analysis.scores or {})), "PIOTROSKI": lambda: rules.piotroski(r, c.metrics.get("piotroski"), c.financial),
        "MOAT": lambda: rules.moat(r, c.get("quality"), c.financial), "RISKS": lambda: _risks(c, r, page), "OWNERSHIP": lambda: _owners(c, r, cfg), "CHANGE_LOG": lambda: rules.change_log(r, c.get("changes") or None),
        "GUIDANCE": lambda: _call(c, r), "RESULTS_HISTORY": lambda: _days(c, r), "COMPANY_KPI": lambda: _kpis(c, r), "DEEP_VALUES": lambda: _deep(c, r), "NEWS_COUNT": lambda: _news(c, r, now),
        "VALUATION_PEERS": lambda: _peers(c, r, cfg), "PE_HISTORY": lambda: _bands(c, r), "INDUSTRY_RULES": lambda: _sector(c, r, cfg), "PEER_POSITION": lambda: industry.peer_position(r, c.get("context"), c.financial), "LENDER_QUALITY": lambda: _lender(c, r),
    }


def _made(c: Company, page: str, ask: dict, limits: list[str], now: datetime) -> dict:
    cfg, r = settings.defaults(), Reading()
    if page == "chart.quality" and (fw := c.get("framework")):  # the scores the screen draws first
        c.source("the stored scores", fw.get("as_of"))
        score_rules.quality_parts(r, fw)
        score_rules.quality_change(r, fw)
    made = _readings(c, r, page, cfg, now)
    for rule in PAGES[page].split():
        made[rule]()
    sources = sorted(c.sources.values(), key=lambda s: s.as_of or "", reverse=True)
    as_of = sources[0].as_of if sources else str(c.analysis.completed_at if c.analysis else now)[:10]
    name, title = c.stock.company_name or c.stock.symbol, TITLES[page.split(".")[1]]
    basis = next((d["statement_type"] for d in c.cache.values() if d.get("statement_type")), None)
    head = [name] + ([f"{basis.capitalize()} figures"] if basis and ask.get("basis", basis) else [])
    return build.record(Page(page, title, name, "", head, ask, as_of), r, sources, cfg, now, 0, limits)


def tab(db: Session, which: Tab, ask: TabIn, routes: dict[str, Callable], now: datetime) -> dict:
    a = db.get(FundamentalAnalysis, ask.analysis_id)
    if a is None or a.status != "COMPLETED":
        raise LookupError("This analysis is not stored or has not finished")
    stock = db.get(Stock, a.stock_id)
    if stock is None:
        raise LookupError("The company is not in the app’s list")
    latest = analysis_in_hand.latest(db, a.stock_id)
    limits = [f"There is a newer analysis of this company, of {say.day(latest.completed_at.isoformat())}."] if latest is not None and latest.id != a.id else []
    c = Company(db, stock, a, ask.basis, routes)
    if which in ("overview", "editorial", "financials", "scores", "sector", "peers", "risks"):
        limits.append(f"Results published after {say.day(a.completed_at.isoformat())} are not in the stored analysis.")
    return _made(c, f"fa.{which}", ask.model_dump(), limits, now)


def screen(db: Session, which: Screen, ask: ScreenIn, stock: Stock | None, routes: dict[str, Callable], now: datetime) -> dict:
    """The chart page's screens, for any stock. They use the statements, and never need an analysis."""
    if stock is None or not stock.id.startswith("NSE:"):
        raise LookupError("These figures are kept for stocks, not for indices")
    c = Company(db, stock, None, None, routes)
    limits = {"forecast": ["Analysts’ estimates and price targets come from outside the app. They are not summarised."], "quality": ["The page’s own classification is not repeated here."], "business": []}.get(which, [])
    return _made(c, f"chart.{which}", ask.model_dump(), limits, now)
