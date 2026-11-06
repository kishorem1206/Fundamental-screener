"""What the assistant may do. This fixed list is all of it: the language model picks a tool and
fills in its arguments, and only this code touches the database. It has no SQL, no MCP and no
way to place an order, and each action is checked here rather than trusted to the model.
"""
from __future__ import annotations

import difflib
import re
from collections.abc import Callable
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.infrastructure.database.models import CanslimScore, FundamentalAnalysis, StageScore, Stock, TrendlineScore
from app.routes import framework, fundamental
from app.routes.fundamental import StartAnalysisRequest
from app.market import view as market_view
from app.technical.agents.chat_agent import LLMChatAgent
from app.technical.services.macd_service import macd_service
from app.technical.services.rsi_divergence_service import rsi_divergence_service

MOST_ANALYSES = 2           # a full analysis spends real LLM quota, so one message can start only this many
_WORKING = ("QUEUED", "RUNNING")
_MOST_LISTED = 15
_MOST_SHOWN = 40
_UNIVERSES = {"all_stocks": "ALL_STOCKS", "nifty_total_market": "NIFTY_TOTAL_MARKET", "nifty_500": "NIFTY_500", "nifty_50": "NIFTY_50"}
_UNIVERSE_NAMES = {"all_stocks": "All Stocks", "nifty_total_market": "Nifty Total Market", "nifty_500": "Nifty 500", "nifty_50": "Nifty 50"}
_CONFIRM_BARS = 3           # candles after a low before the scanner accepts it
_DIVERGENCES = {"REGULAR_BULLISH": "Regular bullish", "HIDDEN_BULLISH": "Hidden bullish", "REGULAR_BEARISH": "Regular bearish", "HIDDEN_BEARISH": "Hidden bearish"}
_CROSSOVERS = {"BULLISH": "MACD crossed above its signal line", "BEARISH": "MACD crossed below its signal line", "BULLISH_BELOW_ZERO": "MACD crossed above its signal line while below zero",
               "BULLISH_ABOVE_ZERO": "MACD crossed above its signal line while above zero", "BEARISH_ABOVE_ZERO": "MACD crossed below its signal line while above zero", "BEARISH_BELOW_ZERO": "MACD crossed below its signal line while below zero"}
_PAGES = {"market": "Market Structure", "combined": "Combined Score", "explore": "Full Analysis", "quick": "Quick Screener", "canslim": "CANSLIM", "stages": "Stage Screener", "trendlines": "Trendline Pressure",
          "technical": "Technical Screener", "portfolio": "Portfolio", "macro": "Market & Macro", "assumptions": "Assumptions"}
_TRENDLINE_SCREENS = {"pre_breakout": "PRE_BREAKOUT", "developing": "DEVELOPING", "breakout_confirmed": "CONFIRMED"}
_SUMMARY = ("quality", "fundamental", "business_quality", "technical", "relative_strength", "valuation", "valuation_view", "trend", "quality_direction", "classification", "action", "size",
            "combined", "research_class", "stage", "cmp", "risk_reward", "sector_rank", "as_of")
_LISTED = ("symbol", "company_name", "combined", "research_class", "stage", "classification")


def _squash(text: str) -> str:
    """A name reduced to what matters, so "Vadilal Inds." and "Vadilal Industries Limited" agree."""
    words = re.sub(r"\binds?\b", "industries", text.lower())
    return re.sub(r"[^a-z0-9]", "", re.sub(r"\b(?:limited|ltd)\b", "", words))


def _view(s: Stock) -> dict:
    return {"stock": s.symbol, "company": s.company_name, "sector": s.sector}


def match(db: Session, name: str) -> list[Stock]:
    """Stocks a spoken or typed name could mean. One result means there is no doubt about which."""
    tight = _squash(name)
    if not tight:
        return []
    stocks = db.query(Stock).filter(Stock.is_active.is_(True)).all()
    exact = [s for s in stocks if tight in (_squash(s.symbol), _squash(s.company_name))]
    if exact:
        return exact
    for test in (lambda s: _squash(s.company_name).startswith(tight), lambda s: _squash(s.symbol).startswith(tight), lambda s: tight in _squash(s.company_name)):
        found = [s for s in stocks if test(s)]
        if found:
            return found
    names = {_squash(s.company_name)[:len(tight)]: s for s in stocks}
    return [names[n] for n in difflib.get_close_matches(tight, list(names), n=5, cutoff=0.8)]


def _one(db: Session, name: str) -> tuple[Stock | None, dict | None]:
    """(the stock, None), or (None, what to tell the model) when the name is not certain."""
    found = match(db, str(name))
    if len(found) == 1:
        return found[0], None
    if not found:
        return None, {"error": f"No stock matches '{name}'. Ask the user to say it again."}
    return None, {"need_choice": [_view(s) for s in found[:6]], "note": "More than one stock fits. Ask which one, and do nothing else yet."}


def find_stock(db: Session, turn: dict, name: str) -> dict:
    return {"matches": [_view(s) for s in match(db, str(name))[:6]]}


def _latest(db: Session, stock_id: str) -> FundamentalAnalysis | None:
    return db.query(FundamentalAnalysis).filter(FundamentalAnalysis.stock_id == stock_id).order_by(FundamentalAnalysis.created_at.desc()).first()


def stock_summary(db: Session, turn: dict, stock: str) -> dict:
    found, problem = _one(db, stock)
    if problem:
        return problem
    out = {**_view(found)}
    try:
        detail = framework.stock_scores(found.symbol)
        out["scores"] = {k: detail[k] for k in _SUMMARY if detail.get(k) is not None}
        if detail.get("trendline"):
            out["trendline"] = detail["trendline"]
    except HTTPException:
        out["scores"] = None
    canslim = db.get(CanslimScore, found.id)
    if canslim and canslim.canslim is not None:
        out["canslim"] = float(canslim.canslim)
    stage = db.get(StageScore, found.id)
    if stage:
        out["stage"] = {"stage": stage.stage, "name": stage.sub_stage}
    run = _latest(db, found.id)
    out["full_analysis"] = None if run is None else {"status": run.status, "score": float(run.overall_score) if run.overall_score is not None else None, "rating": run.ai_rating,
                                                      "on": (run.completed_at or run.created_at).date().isoformat()}
    return out


def list_stocks(db: Session, turn: dict, screen: str, limit: int = 10, nifty_500_only: bool = False) -> dict:
    n = max(1, min(int(limit or 10), _MOST_LISTED))
    if screen in _TRENDLINE_SCREENS:
        q = db.query(TrendlineScore, Stock).join(Stock, Stock.id == TrendlineScore.stock_id).filter(TrendlineScore.timeframe == "1W", TrendlineScore.status == _TRENDLINE_SCREENS[screen])
        q = q.filter(TrendlineScore.nifty_500.is_(True)) if nifty_500_only else q
        rows = q.order_by(TrendlineScore.pressure.desc().nullslast()).limit(n).all()
        return {"screen": screen, "timeframe": "weekly", "stocks": [{**_view(s), "pressure": float(t.pressure) if t.pressure is not None else None, "distance_pct": float(t.distance_pct)} for t, s in rows]}
    if screen == "canslim_top":
        rows = db.query(CanslimScore, Stock).join(Stock, Stock.id == CanslimScore.stock_id).filter(CanslimScore.canslim.isnot(None)).order_by(CanslimScore.canslim.desc()).limit(n).all()
        return {"screen": screen, "stocks": [{**_view(s), "canslim": float(c.canslim)} for c, s in rows]}
    if screen == "combined_top":
        rows = framework._rows(db, None, None, None, None, None, None, None, None, "combined", "desc")[0][:n]
        return {"screen": screen, "stocks": [{k: r.get(k) for k in _LISTED} for r in rows]}
    return {"error": f"Unknown screen '{screen}'"}


def run_full_analysis(db: Session, turn: dict, stock: str, again: bool = False) -> dict:
    found, problem = _one(db, stock)
    if problem:
        return problem
    run = _latest(db, found.id)
    if run and run.status in _WORKING:
        turn["actions"].append({"type": "watch", "analysis_id": run.id, "label": f"Watch {found.company_name}"})
        return {"already_running": True, "stock": found.symbol, "progress": run.overall_progress}
    fresh = datetime.now(timezone.utc) - timedelta(hours=20)
    if run and run.status == "COMPLETED" and run.completed_at and run.completed_at.replace(tzinfo=timezone.utc) > fresh and not again:
        turn["actions"].append({"type": "view", "analysis_id": run.id, "label": f"Open {found.company_name}"})
        return {"already_done_today": True, "stock": found.symbol, "note": "Not started again. Say so, and run it only if the user asks to run it again."}
    if turn["analyses"] >= MOST_ANALYSES:
        return {"error": f"One message can start at most {MOST_ANALYSES} full analyses, because each uses real LLM quota. Tell the user to ask again for the rest."}
    started = fundamental.start_analysis(StartAnalysisRequest(stock_id=found.id))
    turn["analyses"] += 1
    turn["actions"].append({"type": "watch", "analysis_id": started["analysis_id"], "label": f"Watch {found.company_name}"})
    return {"started": True, "stock": found.symbol, "company": found.company_name, "takes": "about 3 to 5 minutes"}


def analysis_status(db: Session, turn: dict, stock: str) -> dict:
    found, problem = _one(db, stock)
    if problem:
        return problem
    run = _latest(db, found.id)
    if run is None:
        return {"stock": found.symbol, "status": "never run"}
    if run.status in _WORKING:
        turn["actions"].append({"type": "watch", "analysis_id": run.id, "label": f"Watch {found.company_name}"})
    elif run.status == "COMPLETED":
        turn["actions"].append({"type": "view", "analysis_id": run.id, "label": f"Open {found.company_name}"})
    return {"stock": found.symbol, "status": run.status, "progress": run.overall_progress, "stage": run.current_stage, "score": float(run.overall_score) if run.overall_score is not None else None, "rating": run.ai_rating}


def open_page(db: Session, turn: dict, page: str) -> dict:
    if page not in _PAGES:
        return {"error": f"Unknown page '{page}'"}
    turn["actions"].append({"type": "page", "page": page, "label": _PAGES[page]})
    return {"opened": _PAGES[page]}


def open_analysis(db: Session, turn: dict, stock: str) -> dict:
    found, problem = _one(db, stock)
    if problem:
        return problem
    run = db.query(FundamentalAnalysis).filter(FundamentalAnalysis.stock_id == found.id, FundamentalAnalysis.status == "COMPLETED").order_by(FundamentalAnalysis.created_at.desc()).first()
    if run is None:
        return {"error": f"{found.company_name} has no finished full analysis yet."}
    turn["actions"].append({"type": "view", "analysis_id": run.id, "label": f"Open {found.company_name}", "go": True})
    return {"opened": found.company_name}


def _when(n: int) -> str:
    return "on the latest close" if n == 0 else f"{n} {'bar' if n == 1 else 'bars'} ago"


def _macd_text(found: dict, crossover: str, within_bars: int, universe: str, timeframe: str) -> str:
    rows = sorted(found["results"], key=lambda r: (r["last_crossover_bars_ago"], -abs(r["histogram"])))
    unit = "weekly" if timeframe == "1W" else "daily"
    lines = [f"**{found['total_matched']} of {found['stocks_screened']:,} stocks: {_CROSSOVERS[crossover]}, within the last {within_bars} {unit} bars**", f"Universe: {_UNIVERSE_NAMES[universe]}.", ""]
    lines += [f"- **{r['symbol']}** ({r['company_name']}): crossed {_when(r['last_crossover_bars_ago'])}, MACD {r['macd']:.2f}, signal {r['signal_line']:.2f}" for r in rows[:_MOST_SHOWN]]
    if len(rows) > _MOST_SHOWN:
        lines.append(f"\n…and {len(rows) - _MOST_SHOWN} more. The MACD tab in the Technical Screener shows them all.")
    return "\n".join(lines)


def macd_scan(db: Session, turn: dict, crossover: str, within_bars: int = 3, universe: str = "all_stocks", timeframe: str = "1D") -> dict:
    """The Technical Screener's own MACD scanner. Its filters are exact, so `within_bars` and where
    the crossover happened are enforced, not left to a language model. Bar 0 is the latest, so
    "the last 3 bars" is bars 0, 1 and 2."""
    if crossover not in _CROSSOVERS or universe not in _UNIVERSES or timeframe not in ("1D", "1W"):
        return {"error": "Unknown crossover, universe or timeframe"}
    within = max(1, min(int(within_bars or 3), 50))
    found = macd_service.scan(universe=_UNIVERSES[universe], timeframe=timeframe, cross_filters=[crossover], cross_bars=within - 1, limit=5000)
    turn["blocks"].append(_macd_text(found, crossover, within, universe, timeframe))
    return {"matched": found["total_matched"], "screened": found["stocks_screened"], "note": "The user sees the full result. Add nothing."}


def _divergence_line(d: dict, cross: dict | None) -> str:
    text = f"- **{d['symbol']}** ({d['company_name']}): divergence {d['divergence_age']} bars ago, low {d['pivot1_price']:,.2f} to {d['pivot2_price']:,.2f}, RSI {d['pivot1_rsi']:.1f} to {d['pivot2_rsi']:.1f}"
    return text + (f"; MACD crossed {_when(cross['last_crossover_bars_ago'])}, now {cross['macd']:.2f}" if cross else "")


def rsi_divergence_scan(db: Session, turn: dict, divergence: str = "REGULAR_BULLISH", within_bars: int = 10, macd_crossover: str | None = None, macd_within_bars: int = 3, universe: str = "all_stocks", timeframe: str = "1D") -> dict:
    """The Technical Screener's own divergence scanner, optionally with its MACD scanner on top.
    Both filters are exact. A low is only confirmed by the candles after it, so the newest
    divergence the scanner can see is `pivot_right` bars old."""
    if divergence not in _DIVERGENCES or universe not in _UNIVERSES or timeframe not in ("1D", "1W") or (macd_crossover and macd_crossover not in _CROSSOVERS):
        return {"error": "Unknown divergence, crossover, universe or timeframe"}
    within = max(_CONFIRM_BARS, min(int(within_bars or 10), 30))
    found = rsi_divergence_service.scan(universe=_UNIVERSES[universe], timeframe=timeframe, max_recency_bars=within, div_types=[divergence], limit=5000)
    newest: dict[str, dict] = {}
    for d in found["divergences"]:              # a stock can show two: keep its most recent
        newest.setdefault(d["symbol"], d)
    title, crossed = f"{_DIVERGENCES[divergence]} RSI divergence within {within} bars", {}
    if macd_crossover:
        macd_within = max(1, min(int(macd_within_bars or 3), 50))
        crossed = {r["symbol"]: r for r in macd_service.scan(universe=_UNIVERSES[universe], timeframe=timeframe, cross_filters=[macd_crossover], cross_bars=macd_within - 1, limit=5000)["results"]}
        newest = {k: v for k, v in newest.items() if k in crossed}
        title += f", and {_CROSSOVERS[macd_crossover]} within the last {macd_within} bars"
    rows = sorted(newest.values(), key=lambda d: (crossed[d["symbol"]]["last_crossover_bars_ago"] if crossed else 0, d["divergence_age"], -d["strength_score"]))
    lines = [f"**{len(rows)} of {found['stocks_screened']:,} stocks: {title}**", f"Universe: {_UNIVERSE_NAMES[universe]}. A low needs {_CONFIRM_BARS} candles after it to be confirmed, so the newest divergence is {_CONFIRM_BARS} bars old.", ""]
    lines += [_divergence_line(d, crossed.get(d["symbol"])) for d in rows[:_MOST_SHOWN]]
    if len(rows) > _MOST_SHOWN:
        lines.append(f"\n…and {len(rows) - _MOST_SHOWN} more.")
    turn["blocks"].append("\n".join(lines))
    return {"matched": len(rows), "screened": found["stocks_screened"], "note": "The user sees the full result. Add nothing."}


def technical_scan(db: Session, turn: dict, request: str, universe: str = "all_stocks") -> dict:
    """The screen engine on any other technical condition. The results and the filters it really
    applied go straight to the user, so nothing can be claimed that was not checked."""
    if universe not in _UNIVERSES:
        return {"error": f"Unknown universe '{universe}'"}
    turn["blocks"].append(LLMChatAgent().screen(str(request)[:500], _UNIVERSES[universe]))
    return {"shown_to_user": True, "note": "The user sees the full result. Add nothing."}


def market_condition(db: Session, turn: dict) -> dict:
    """The market screen's reading. Computed, so it goes straight to the user unchanged."""
    turn["blocks"].append(market_view.summary_text(db))
    return {"shown_to_user": True, "note": "The user sees the full result. Add nothing."}


def live_quote(db: Session, turn: dict, stock: str) -> dict:
    found, problem = _one(db, stock)
    if problem:
        return problem
    return {"quote": LLMChatAgent().quote(found.symbol) or "No quote is available."}


_INSIGHT_HEADS = (("insights", "What your trades show"), ("warnings", "Watch"), ("opportunities", "Worked for you"), ("recommendations", "Pattern"))


def insights_text(found: dict) -> str:
    """The portfolio's rule-based reading of the person's own closed trades, as plain lines."""
    lines = []
    for kind, head in _INSIGHT_HEADS:
        for i in found.get(kind) or []:
            lines.append(f"{head}: {i['title']}. {i['description']}")
    return "\n".join(lines) if lines else "There are no closed trades to read yet."


def portfolio_insights(db: Session, turn: dict) -> dict:
    """The signed-in person's own trade insights. Computed, so it goes to the user unchanged.
    Only that person's trades are read: the user comes from the session, never from the model."""
    from app.portfolio import trade_reports

    user_id = turn.get("user_id")
    if not user_id:
        return {"error": "Sign in to see your own portfolio."}
    turn["blocks"].append(insights_text(trade_reports.insights(db, user_id)) + "\nRead from your closed trades by fixed rules; not advice.")
    return {"shown_to_user": True, "note": "The user sees the full result. Add nothing."}


_RUN: dict[str, Callable] = {f.__name__: f for f in (find_stock, stock_summary, list_stocks, run_full_analysis, analysis_status, open_page, open_analysis, macd_scan, rsi_divergence_scan, technical_scan, live_quote, market_condition,
                                                     portfolio_insights)}
_NAME = {"type": "object", "properties": {"stock": {"type": "string", "description": "Company name or symbol as the user said it"}}, "required": ["stock"]}


def _tool(name: str, description: str, parameters: dict) -> dict:
    return {"type": "function", "function": {"name": name, "description": description, "parameters": parameters}}


_UNIVERSE = {"type": "string", "enum": list(_UNIVERSES), "description": "all_stocks unless the user names an index"}
SCHEMAS = [
    _tool("find_stock", "Look up which stocks a name could mean.", {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]}),
    _tool("stock_summary", "A stock's scores and readings from this app.", _NAME),
    _tool("list_stocks", "List stocks from one of the app's screens, best first.", {"type": "object", "properties": {
        "screen": {"type": "string", "enum": [*_TRENDLINE_SCREENS, "canslim_top", "combined_top"]}, "limit": {"type": "integer"}, "nifty_500_only": {"type": "boolean"}}, "required": ["screen"]}),
    _tool("run_full_analysis", "Start a full analysis of a stock. Only when the user clearly asks for one. It takes minutes and uses LLM quota.", {"type": "object", "properties": {
        "stock": _NAME["properties"]["stock"], "again": {"type": "boolean", "description": "True only if the user asked to run it again after being told it was done today"}}, "required": ["stock"]}),
    _tool("macd_scan", "Find stocks with a recent MACD crossover. Use for any MACD crossover request.", {"type": "object", "properties": {
        "crossover": {"type": "string", "enum": list(_CROSSOVERS), "description": "BULLISH_BELOW_ZERO means a bullish crossover below the zero line"}, "within_bars": {"type": "integer", "description": "Within the last N days or weeks. Default 3"},
        "universe": _UNIVERSE, "timeframe": {"type": "string", "enum": ["1D", "1W"]}}, "required": ["crossover"]}),
    _tool("rsi_divergence_scan", "Find stocks with an RSI divergence, optionally also with a recent MACD crossover. Use for any RSI divergence request, alone or combined with MACD.", {"type": "object", "properties": {
        "divergence": {"type": "string", "enum": list(_DIVERGENCES), "description": "REGULAR_BULLISH unless the user says otherwise"}, "within_bars": {"type": "integer", "description": "How recent the divergence must be. Default 10, least 3"},
        "macd_crossover": {"type": "string", "enum": list(_CROSSOVERS), "description": "Also require this crossover. BULLISH_BELOW_ZERO means a bullish crossover below the zero line"}, "macd_within_bars": {"type": "integer"}, "universe": _UNIVERSE, "timeframe": {"type": "string", "enum": ["1D", "1W"]}}}),
    _tool("technical_scan", "Scan stocks on other technical conditions in words: RSI, oversold, EMA, Bollinger Bands, breakouts, volume.",
          {"type": "object", "properties": {"request": {"type": "string", "description": "The conditions, in the user's words"}, "universe": _UNIVERSE}, "required": ["request"]}),
    _tool("live_quote", "A stock's current price.", _NAME),
    _tool("market_condition", "The overall market condition, breadth, and which sectors are leading, improving, weakening or lagging.", {"type": "object", "properties": {}}),
    _tool("portfolio_insights", "What the user's own closed trades show: win rate, best holding period, top symbols, costly habits. For any question about their own trading or portfolio patterns.", {"type": "object", "properties": {}}),
    _tool("analysis_status", "Whether a stock's full analysis is running or finished.", _NAME),
    _tool("open_page", "Open a page of the app.", {"type": "object", "properties": {"page": {"type": "string", "enum": list(_PAGES)}}, "required": ["page"]}),
    _tool("open_analysis", "Open a stock's finished full analysis.", _NAME),
]


def call(db: Session, turn: dict, name: str, arguments: dict) -> dict:
    """Run one tool the model asked for. Anything off the list, or badly formed, is refused."""
    run = _RUN.get(name)
    if run is None:
        return {"error": f"There is no tool called {name}"}
    try:
        return run(db, turn, **arguments)
    except TypeError:
        return {"error": f"Wrong arguments for {name}"}
