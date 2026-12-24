"""The Explain panel outside the F&O pages: what a page's figures show, by fixed rules. A page sends its choices only."""
from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException

from app.auth import CurrentUser, current_user
from app.convergence import settings as gates
from app.fundamental import explain as fundamental
from app.fundamental import explain_scores as scores
from app.infrastructure.database.client import get_db
from app.infrastructure.database.models import CanslimScore, QuickScore, StageScore, Stock, TrendlineScore
from app.insights.days import closed_days
from app.markets import explain as markets
from app.markets.structure import brief as market_brief
from app.portfolio import explain as portfolio
from app.reporting.change_log import build_change_log
from app.routes.analysis import (
    balance_sheet_intelligence, bank_roe, bie, cash_flow_intelligence, company_kpis, concall, governance, history_charts, pl_intelligence, quarterly_intelligence, yfinance_extended,
)
from app.routes.screens import canslim, framework, ratio_context, screening
from app.routes.screens.company_scores import list_scores
from app.routes.technical import setups, stages, trendlines
from app.glance import glance, resolve
from app.technical import explain as technical
from app.technical import explain_chart as chart
from app.technical import explain_screens as screens
from app.technical import explain_setups as named
from app.technical.bollinger.sessions import IST
from app.technical.chart import research
from app.technical.setups import history as setup_history

router = APIRouter(prefix="/api/insights", tags=["insights"])


def _made(make) -> dict:
    db = get_db()
    try:
        return make(db)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    finally:
        db.close()


@router.post("/ta-rsi")
def ta_rsi(body: technical.StockIn) -> dict:
    return _made(lambda db: technical.indicator(db, "rsi", body))


@router.post("/ta-macd")
def ta_macd(body: technical.StockIn) -> dict:
    return _made(lambda db: technical.indicator(db, "macd", body))


@router.post("/ta-bollinger")
def ta_bollinger(body: technical.StockIn) -> dict:
    return _made(lambda db: technical.indicator(db, "bollinger", body))


@router.post("/ta-elliott")
def ta_elliott(body: technical.ElliottIn) -> dict:
    return _made(lambda db: technical.elliott(db, body))


@router.post("/ta-chart")
def ta_chart(body: chart.ChartIn) -> dict:
    return _made(lambda db: chart.chart(db, body))


@router.post("/ta-technicals")
def ta_technicals(body: chart.TimeframeIn) -> dict:
    return _made(lambda db: chart.technicals(db, body))


@router.post("/ta-seasonals")
def ta_seasonals(body: chart.SeasonsIn) -> dict:
    return _made(lambda db: chart.seasonals(db, body))


@router.post("/tl-stock")
def tl_stock(body: screens.LineIn) -> dict:
    def made(db):
        other = db.get(TrendlineScore, (body.stock_id, "1D" if body.timeframe == "1W" else "1W"))
        row = db.get(TrendlineScore, (body.stock_id, body.timeframe))
        return screens.trendline(body, trendlines.stock(body.stock_id, body.timeframe), float(row.close) if row else None, (other.status, float(other.distance_pct)) if other else None,
                                 trendlines.settings.configs(trendlines.settings.load(db)), closed_days(), datetime.now(IST))
    return _made(made)


@router.post("/tl-list")
def tl_list(body: screens.LinesIn) -> dict:
    def made(db):
        query = trendlines._filtered(db, body.timeframe, body.status, body.q, body.sector, body.nifty_500, body.min_quality, body.min_touches, None, body.dried_up, body.accumulating, body.tightening, body.vcp, body.stages)
        if body.rotation:
            query = query.filter(Stock.id.in_(market_brief.in_quadrant(market_brief.for_all(db), body.rotation)))
        every = db.query(Stock.sector, TrendlineScore.as_of, TrendlineScore.nifty_500).join(TrendlineScore, TrendlineScore.stock_id == Stock.id).filter(TrendlineScore.timeframe == body.timeframe).all()
        if not every:
            raise LookupError("The lines have not been worked out yet")
        return screens.trendline_list(body, [(t.status, s.sector) for t, s in query], [r[0] for r in every], [r[0] for r in every if r[2]], max(r[1] for r in every).isoformat(), closed_days(), datetime.now(IST))
    return _made(made)


@router.post("/st-stock")
def st_stock(body: screens.StageIn) -> dict:
    return _made(lambda db: screens.stage(body, stages.stock(body.stock_id), stages.settings.load(db), closed_days(), datetime.now(IST)))


@router.post("/st-list")
def st_list(body: screens.StagesIn) -> dict:
    def made(db):
        query = stages._filtered(db, body.q, body.sector, body.stage, body.sub_stage, body.min_confidence, body.min_rs, body.preset, body.watchlist)
        if body.rotation:
            query = query.filter(Stock.id.in_(market_brief.in_quadrant(market_brief.for_all(db), body.rotation)))
        every = db.query(Stock.sector, StageScore.as_of, StageScore.provisional).join(StageScore, StageScore.stock_id == Stock.id).all()
        if not every:
            raise LookupError("The stages have not been worked out yet")
        return screens.stage_list(body, [(c.stage, s.sector) for c, s in query], [r[0] for r in every], max(r[1] for r in every).isoformat(), any(r[2] for r in every), closed_days(), datetime.now(IST))
    return _made(made)


@router.post("/list-{kind}")
def scan_list(kind: Literal["rsi", "macd", "bollinger", "elliott"], body: screens.ShownIn) -> dict:
    return _made(lambda db: screens.scan_list(db, kind, body))


@router.post("/opp-lists")
def opp_lists(body: screens.OppIn) -> dict:
    return _made(lambda db: screens.opportunities(db, body))


@router.post("/opp-stock")
def opp_stock(body: screens.OppStockIn) -> dict:
    return _made(lambda db: screens.opportunity(db, body))


@router.post("/su-stock")
def su_stock(body: named.SetupStockIn) -> dict:
    return _made(lambda db: named.stock(body, setups.stock(db, body.setup, body.symbol, body.limits), setup_history.saved(body.setup), closed_days(), datetime.now(IST)))


@router.post("/su-list")
def su_list(body: named.SetupListIn) -> dict:
    def made(db):
        index = screens._index(db, body.universe)
        everyone = [r[0] for r in db.query(Stock.sector).filter(Stock.is_active, Stock.id.like("NSE:%"))]
        return named.listing(body, setups.listed(db, body.setup, body.limits), everyone, index[1] if index else None, setup_history.saved(body.setup), closed_days(), datetime.now(IST))
    return _made(made)


@router.post("/tv-rows")
def tv_rows(body: screens.RowsIn) -> dict:
    return screens.tradingview(body)


# What each Full analysis tab shows, from the tab's own function.
_TABS = {
    "pl": lambda c: pl_intelligence.get_pl_intelligence(c.stock.id, c.basis), "balance": lambda c: balance_sheet_intelligence.get_balance_sheet_intelligence(c.stock.id, c.basis),
    "cash": lambda c: cash_flow_intelligence.get_cash_flow_intelligence(c.stock.id, c.basis), "quarterly": lambda c: quarterly_intelligence.get_quarterly_intelligence(c.stock.id, c.basis),
    "roe": lambda c: bank_roe.get_bank_roe(c.stock.id), "history": lambda c: history_charts.get_history_charts(c.stock.id), "owners": lambda c: governance.get_shareholding_screener_history(c.stock.id),
    "concall": lambda c: concall.get_concall_intelligence(c.stock.id), "kpis": lambda c: company_kpis.company_kpis(c.stock.symbol), "news": lambda c: yfinance_extended.get_company_news(c.stock.id),
    "calendar": lambda c: yfinance_extended.get_earnings_calendar(c.stock.id), "deep": lambda c: bie.seen(c.stock.symbol), "context": lambda c: ratio_context.company_context(c.stock.id),
    "quality": lambda c: research.quality(c.db, c.stock), "bands": lambda c: research.bands(c.db, c.stock), "moves": lambda c: research.results_moves(c.db, c.stock),
    "framework": lambda c: framework.stock_scores(c.stock.symbol),
    "changes": lambda c: build_change_log(c.db, c.analysis),
}


# Before /fa-{tab}, which would take it for one of its tabs.
@router.post("/fa-quality")
def fa_quality(body: scores.SymbolIn) -> dict:
    return _made(lambda db: scores.quality("fa.quality", body, framework.stock_scores(_stock(db, body.symbol).symbol), datetime.now(IST)))


@router.post("/fa-{tab}")
def fa_tab(tab: fundamental.Tab, body: fundamental.TabIn) -> dict:
    return _made(lambda db: fundamental.tab(db, tab, body, _TABS, datetime.now(IST)))


@router.post("/chart-{screen}")
def chart_screen(screen: fundamental.Screen, body: fundamental.ScreenIn) -> dict:
    return _made(lambda db: fundamental.screen(db, screen, body, resolve(db, body.symbol), _TABS, datetime.now(IST)))


# The app's own scores and the lists of them.
def _stock(db, symbol: str) -> Stock:
    stock = resolve(db, symbol)
    if stock is None:
        raise LookupError("The company is not in the app’s list")
    return stock


@router.post("/cs-list")
def cs_list(body: scores.ScoresIn) -> dict:
    def made(db):
        everyone = framework.every_row(db)[0]
        rows = framework.picked(everyone, body.q, body.sector, body.trend, body.direction, body.classification, None, body.research_class, body.stage, "combined", "desc", body.trendline, body.rotation)
        return scores.combined_list(body, rows, everyone, datetime.now(IST))
    return _made(made)


@router.post("/cs-stock")
def cs_stock(body: scores.SymbolIn) -> dict:
    def made(db):
        live = gates.load(db)
        return scores.combined_stock(body, framework.stock_scores(_stock(db, body.symbol).symbol), live, gates.version(live), datetime.now(IST))
    return _made(made)


def _quick_rows(body: scores.QuickIn) -> list[dict]:
    """Every row the page's own query gives, not only the ones it draws."""
    chosen = {"q": body.q, "sector": body.sector, "ipo_only": "true" if body.ipo_only else None, "ipo_since": body.ipo_since}
    chosen |= {f"{bound}_{k}": str(v[i]) for k, v in body.ranges.items() for i, (bound, end) in enumerate((("min", 0), ("max", 100))) if v[i] != end}
    ask, rows = {k: v for k, v in chosen.items() if v}, []
    while True:
        got = list_scores(SimpleNamespace(query_params=ask | {"limit": "500", "offset": str(len(rows))}), QuickScore, extra_numeric_fields=frozenset({"growth_annual", "growth_quarterly"}))
        rows += got["results"]
        if len(rows) >= got["total"] or not got["results"]:
            return rows


@router.post("/qs-list")
def qs_list(body: scores.QuickIn) -> dict:
    def made(db):
        everyone = [s for s, in db.query(Stock.sector).join(QuickScore, QuickScore.stock_id == Stock.id).filter(Stock.is_active.is_(True))]
        db.rollback()  # the page's query opens its own connection
        return scores.quick_list(body, _quick_rows(body), everyone, datetime.now(IST))
    return _made(made)


@router.post("/cn-list")
def cn_list(body: scores.LettersIn) -> dict:
    def made(db):
        everyone = db.query(CanslimScore).join(Stock, Stock.id == CanslimScore.stock_id).filter(Stock.is_active.is_(True)).count()
        return scores.letters_list(body, canslim.scores(q=body.q, sector=body.sector, strong=body.strong, limit=10_000, offset=0), everyone, datetime.now(IST))
    return _made(made)


@router.post("/cn-stock")
def cn_stock(body: scores.SymbolIn) -> dict:
    def made(db):
        stock = _stock(db, body.symbol)
        c = db.get(CanslimScore, stock.id)
        if c is None:
            raise LookupError("CANSLIM has not been worked out for this company")
        row = {"symbol": stock.symbol, "company_name": stock.company_name, "as_of": c.as_of and c.as_of.isoformat(), "detail": c.detail} | {k: canslim._num(getattr(c, k)) for k in "canslim"}
        return scores.letters_stock(body, row, datetime.now(IST))
    return _made(made)


@router.post("/gl-stock")
def gl_stock(body: scores.SymbolIn) -> dict:
    return _made(lambda db: scores.drawer(body, glance(db, _stock(db, body.symbol)), datetime.now(IST)))


@router.post("/ex-universe")
def ex_universe(body: scores.UniverseIn) -> dict:
    most = 1000  # as many as the page asks for
    got = screening.screen_stocks(macro_sector=body.macro_sector, sector=body.sector, industry=body.industry, basic_industry=body.basic_industry, limit=most)
    return scores.universe(body, got["stocks"], most, datetime.now(IST))


@router.post("/as-estimates")
def as_estimates(body: scores.EstimatesIn) -> dict:
    def fetch() -> dict | None:
        try:
            return bie.assumptions(body.symbol, body.scenario)
        except HTTPException as e:
            if e.status_code != 409:
                raise
            return None
    return scores.estimates(body, fetch, datetime.now(IST))


# The Markets pages.
@router.post("/mk-daily")
def mk_daily(body: markets.DailyIn) -> dict:
    return _made(lambda db: markets.daily(db, body, datetime.now(IST)))


@router.post("/ms-structure")
def ms_structure(body: markets.StructureIn) -> dict:
    return _made(lambda db: markets.structure(db, body, datetime.now(IST)))


@router.post("/ms-breadth")
def ms_breadth(body: markets.BreadthIn) -> dict:
    return _made(lambda db: markets.breadth(db, body, datetime.now(IST)))


@router.post("/ms-history")
def ms_history(body: markets.HistoryIn) -> dict:
    return _made(lambda db: markets.past(db, body, datetime.now(IST)))


@router.post("/ms-index")
def ms_index(body: markets.IndexIn) -> dict:
    return _made(lambda db: markets.index(db, body, datetime.now(IST)))


@router.post("/mc-macro")
def mc_macro(body: markets.MacroIn) -> dict:
    return _made(lambda db: markets.macro_page(db, body, datetime.now(IST)))


# The Portfolio pages: always the figures of the person who is signed in. None of it is sent to a model.
@router.post("/pf-tax")
def pf_tax(body: portfolio.TaxIn, user: CurrentUser = Depends(current_user)) -> dict:
    return _made(lambda db: portfolio.tax(db, user.id, body, datetime.now(IST)))


@router.post("/pf-projections")
def pf_projections(body: portfolio.ProjectionIn, user: CurrentUser = Depends(current_user)) -> dict:
    return _made(lambda db: portfolio.projections(db, user.id, body, datetime.now(IST)))


@router.post("/pf-{page}")
def pf_page(page: portfolio.Named, body: portfolio.PageIn, user: CurrentUser = Depends(current_user)) -> dict:
    return _made(lambda db: portfolio.explain(db, user.id, page, body, datetime.now(IST)))
