"""What the assistant may do. This fixed list is all of it: the language model picks a tool and
fills in its arguments, and only this code touches the database. It has no SQL, no MCP and no
way to place an order, and each action is checked here rather than trusted to the model.
"""
from __future__ import annotations

import difflib
import json
import re
from collections.abc import Callable
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy.orm import Session

import time

from app.agents.assistant import arg_guard, blocks, freshness
from app.infrastructure.database.models import CanslimScore, FundamentalAnalysis, StageScore, Stock, TrendlineScore
from app.routes.screens import framework
from app.routes.analysis import fundamental
from app.routes.analysis.fundamental import StartAnalysisRequest
from app.markets.structure import view as market_view
from app.agents.chat_agent import LLMChatAgent
from app.technical.services.macd_service import macd_service
from app.technical.services.rsi_divergence_service import rsi_divergence_service

MOST_ANALYSES = 2           # a full analysis spends real LLM quota, so one message can start only this many
MOST_CALLS = 8              # tool calls in one message, every round together
MOST_PER_ROUND = 3          # tool calls run from one model reply; the rest are refused and can be asked again
REUSE_HOURS = 24            # a finished analysis younger than this is opened, not run again, unless again=true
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
          "technical": "Technical Screener", "setups": "Setups", "opportunities": "Opportunities", "portfolio": "Portfolio", "macro": "Market & Macro", "assumptions": "Assumptions"}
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
        freshness.stamp(turn, "scores", detail.get("as_of"))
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
    if run is not None and run.status == "COMPLETED":
        freshness.stamp(turn, "full_analysis", run.completed_at or run.created_at)
    out["full_analysis"] = None if run is None else {"status": run.status, "score": float(run.overall_score) if run.overall_score is not None else None, "rating": run.ai_rating,
                                                      "on": (run.completed_at or run.created_at).date().isoformat()}
    out["technicals"] = _technicals(db, found)
    blocks.stock(db, turn, found)
    return out


def _technicals(db: Session, found: Stock) -> dict | None:
    """One stock's daily indicators, as the Technical Screener stored them (with their date), so a question about a
    single stock's technicals is answered from its own readings and never by a market-wide scan."""
    from app import glance
    try:
        t = glance.glance(db, found).get("technical") or {}
    except Exception:
        return None
    if not t:
        return None
    rsi, macd, bb, vol = (t.get(k) or {} for k in ("rsi", "macd", "bollinger", "volume_strength"))
    plain = lambda v: float(v) if isinstance(v, (int, float)) or hasattr(v, "item") else v   # noqa: E731  numpy numbers → plain
    out = {"as_of": t.get("as_of"), "close": t.get("close"),
            "rsi_14": rsi.get("value"), "rsi_signal": rsi.get("signal"),
            "macd": macd.get("macd"), "macd_signal_line": macd.get("signal_line"), "macd_histogram": macd.get("histogram"), "macd_signal": macd.get("signal"),
            "bollinger_upper": bb.get("upper"), "bollinger_middle": bb.get("middle"), "bollinger_lower": bb.get("lower"), "bollinger_percent_b": bb.get("percent_b"), "bollinger_signal": bb.get("signal"),
            "volume_vs_average_pct": vol.get("volume_ratio"), "volume_signal": vol.get("signal")}
    return {k: plain(v) for k, v in out.items()}


def list_stocks(db: Session, turn: dict, screen: str, limit: int = 10, nifty_500_only: bool = False) -> dict:
    n = max(1, min(int(limit or 10), _MOST_LISTED))
    if screen in _TRENDLINE_SCREENS:
        q = db.query(TrendlineScore, Stock).join(Stock, Stock.id == TrendlineScore.stock_id).filter(TrendlineScore.timeframe == "1W", TrendlineScore.status == _TRENDLINE_SCREENS[screen])
        q = q.filter(TrendlineScore.nifty_500.is_(True)) if nifty_500_only else q
        rows = q.order_by(TrendlineScore.pressure.desc().nullslast()).limit(n).all()
        for t, _ in rows:
            freshness.stamp(turn, "scores", t.as_of)
        blocks.table(turn, f"{screen.replace('_', ' ').capitalize()} · weekly trendlines", ["Pressure", "To line"],
                     [{"symbol": s.symbol, "company": s.company_name, "cells": [f"{float(t.pressure):.0f}" if t.pressure is not None else "—", f"{float(t.distance_pct):.1f}%"]} for t, s in rows],
                     len(rows), {"section": "trendlines"})
        return {"screen": screen, "timeframe": "weekly", "stocks": [{**_view(s), "pressure": float(t.pressure) if t.pressure is not None else None, "distance_pct": float(t.distance_pct)} for t, s in rows]}
    if screen == "canslim_top":
        rows = db.query(CanslimScore, Stock).join(Stock, Stock.id == CanslimScore.stock_id).filter(CanslimScore.canslim.isnot(None)).order_by(CanslimScore.canslim.desc()).limit(n).all()
        for c, _ in rows:
            freshness.stamp(turn, "scores", c.as_of)
        blocks.table(turn, "Top CANSLIM scores", ["CANSLIM"], [{"symbol": s.symbol, "company": s.company_name, "cells": [f"{float(c.canslim):.1f}"]} for c, s in rows], len(rows), {"section": "canslim"})
        return {"screen": screen, "stocks": [{**_view(s), "canslim": float(c.canslim)} for c, s in rows]}
    if screen == "combined_top":
        rows = framework._rows(db, None, None, None, None, None, None, None, None, "combined", "desc")[0][:n]
        for r in rows:
            freshness.stamp(turn, "scores", r.get("as_of"))
        blocks.table(turn, "Top Combined scores", ["Combined", "Class"],
                     [{"symbol": r.get("symbol"), "company": r.get("company_name"), "cells": [f"{r['combined']:.1f}" if r.get("combined") is not None else "—", r.get("research_class") or "—"]} for r in rows],
                     len(rows), {"section": "combined"})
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
    fresh = datetime.now(timezone.utc) - timedelta(hours=REUSE_HOURS)
    if run and run.status == "COMPLETED" and run.completed_at and run.completed_at.replace(tzinfo=timezone.utc) > fresh and not again:
        turn["actions"].append({"type": "view", "analysis_id": run.id, "label": f"Open {found.company_name}"})
        freshness.stamp(turn, "full_analysis", run.completed_at)
        return {"already_done": True, "stock": found.symbol, "finished": run.completed_at.isoformat(),
                "note": f"Finished within the last {REUSE_HOURS} hours, so not started again. Say so, and run it only if the user asks to run it again."}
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
        freshness.stamp(turn, "full_analysis", run.completed_at or run.created_at)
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


def _stamp_prices(db: Session, turn: dict, universe: str) -> None:
    """All Stocks scans read the price store, whose newest bar is the date; index scans read Yahoo live."""
    if universe == "all_stocks":
        freshness.stamp(turn, "prices", freshness.latest_price_day(db))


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
    _stamp_prices(db, turn, universe)
    turn["blocks"].append(_macd_text(found, crossover, within, universe, timeframe))
    ordered = sorted(found["results"], key=lambda r: (r["last_crossover_bars_ago"], -abs(r["histogram"])))
    blocks.table(turn, f"{_CROSSOVERS[crossover]} · {_UNIVERSE_NAMES[universe]}", ["Crossed", "MACD", "Signal"],
                 [{"symbol": r["symbol"], "company": r["company_name"], "cells": [_when(r["last_crossover_bars_ago"]), f"{r['macd']:.2f}", f"{r['signal_line']:.2f}"]} for r in ordered],
                 found["total_matched"], {"section": "technical", "tab": "macd"})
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
    blocks.table(turn, f"{title} · {_UNIVERSE_NAMES[universe]}", ["Divergence", "Low", "RSI"],
                 [{"symbol": d["symbol"], "company": d["company_name"], "cells": [f"{d['divergence_age']} bars ago", f"{d['pivot1_price']:,.2f} → {d['pivot2_price']:,.2f}", f"{d['pivot1_rsi']:.1f} → {d['pivot2_rsi']:.1f}"]} for d in rows],
                 len(rows), {"section": "technical", "tab": "rsi"})
    _stamp_prices(db, turn, universe)
    return {"matched": len(rows), "screened": found["stocks_screened"], "note": "The user sees the full result. Add nothing."}


def technical_scan(db: Session, turn: dict, request: str, universe: str = "all_stocks") -> dict:
    """The screen engine on any other technical condition. The results and the filters it really
    applied go straight to the user, so nothing can be claimed that was not checked."""
    if universe not in _UNIVERSES:
        return {"error": f"Unknown universe '{universe}'"}
    result = LLMChatAgent().screen(str(request)[:500], _UNIVERSES[universe])
    # a "screen" that keeps nearly every stock filtered nothing: usually one stock's technicals asked as a scan
    m = re.search(r"([\d,]+) stocks matched out of ([\d,]+) screened", result or "")
    if m:
        hit, of = (int(x.replace(",", "")) for x in m.groups())
        if of >= 50 and hit >= 0.95 * of:
            return {"error": f"That screen kept {hit} of {of} stocks, so it filtered nothing. If the user asked about one stock, use stock_summary for its technicals; "
                             "otherwise ask which condition to scan for."}
    turn["blocks"].append(result)
    _stamp_prices(db, turn, universe)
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
    _tool("find_stock", "Use when it is unclear which listed company the user means. Not needed before other tools: they take a name themselves. Returns up to 6 matches (symbol, company, sector). No side effects.", {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]}),
    _tool("stock_summary", "Use for everything about one named stock in this app: scores, classification, stage, CANSLIM, last full analysis, and its technicals (RSI, MACD, Bollinger Bands, volume, trendline). Not for live price (live_quote) or for starting an analysis. Returns stored readings with their dates. No side effects.", _NAME),
    _tool("list_stocks", "Use to list stocks from one of the app's stored screens (trendline setups, CANSLIM top, combined score top), best first. Not for indicator conditions (the scan tools). Returns at most 15 stocks. No side effects.", {"type": "object", "properties": {
        "screen": {"type": "string", "enum": [*_TRENDLINE_SCREENS, "canslim_top", "combined_top"]}, "limit": {"type": "integer"}, "nifty_500_only": {"type": "boolean"}}, "required": ["screen"]}),
    _tool("run_full_analysis", "Use only when the user clearly asks to run or analyse a stock. Not for reading results (stock_summary, open_analysis). Returns started, already running, or already done within 24 hours (then not started again). Side effects: starts a job of minutes that uses paid model quota; at most 2 per message.", {"type": "object", "properties": {
        "stock": _NAME["properties"]["stock"], "again": {"type": "boolean", "description": "True only if the user asked to run it again after being told it was done today"}}, "required": ["stock"]}),
    _tool("macd_scan", "Use for any MACD crossover request on its own. Not when an RSI divergence is also asked for (rsi_divergence_scan). Returns counts; the full list goes to the user directly. No side effects.", {"type": "object", "properties": {
        "crossover": {"type": "string", "enum": list(_CROSSOVERS), "description": "BULLISH_BELOW_ZERO means a bullish crossover below the zero line"}, "within_bars": {"type": "integer", "description": "Within the last N days or weeks. Default 3"},
        "universe": _UNIVERSE, "timeframe": {"type": "string", "enum": ["1D", "1W"]}}, "required": ["crossover"]}),
    _tool("rsi_divergence_scan", "Use for any RSI divergence request, alone or with a MACD crossover. Not for plain RSI levels such as oversold (technical_scan). Returns counts; the full list goes to the user directly. No side effects.", {"type": "object", "properties": {
        "divergence": {"type": "string", "enum": list(_DIVERGENCES), "description": "REGULAR_BULLISH unless the user says otherwise"}, "within_bars": {"type": "integer", "description": "How recent the divergence must be. Default 10, least 3"},
        "macd_crossover": {"type": "string", "enum": list(_CROSSOVERS), "description": "Also require this crossover. BULLISH_BELOW_ZERO means a bullish crossover below the zero line"}, "macd_within_bars": {"type": "integer"}, "universe": _UNIVERSE, "timeframe": {"type": "string", "enum": ["1D", "1W"]}}}),
    _tool("technical_scan", "Use to find stocks across the market that meet technical conditions in words: RSI levels, oversold, EMA, Bollinger Bands, breakouts, volume. Never for one named stock's technicals (stock_summary). Not for MACD crossovers or RSI divergences (their own scans). Returns nothing to restate; the result goes to the user directly. No side effects.",
          {"type": "object", "properties": {"request": {"type": "string", "description": "The conditions, in the user's words"}, "universe": _UNIVERSE}, "required": ["request"]}),
    _tool("live_quote", "Use for a stock's current price and day change. Not for scores (stock_summary). Returns the latest quote. No side effects.", _NAME),
    _tool("market_condition", "Use for the market as a whole: condition, breadth, and which sectors lead, improve, weaken or lag. Not for one stock. Returns nothing to restate; the reading goes to the user directly. No side effects.", {"type": "object", "properties": {}}),
    _tool("portfolio_insights", "Use for any question about the user's own trading: win rate, holding periods, top symbols, costly habits. Not for market or stock questions. Returns nothing to restate; the reading goes to the user directly. Reads only the signed-in user's closed trades. No side effects.", {"type": "object", "properties": {}}),
    _tool("analysis_status", "Use to check whether a stock's full analysis is running or finished. Not to start one. Returns status, progress, score and rating. Side effects: adds a watch or open button.", _NAME),
    _tool("open_page", "Use when the user asks to go to a page of the app. Not for a stock's analysis (open_analysis). Returns the page opened. Side effects: opens the page.", {"type": "object", "properties": {"page": {"type": "string", "enum": list(_PAGES)}}, "required": ["page"]}),
    _tool("open_analysis", "Use to open a stock's finished full analysis. Not to start one (run_full_analysis). Returns the company opened, or that none is finished. Side effects: opens the analysis.", _NAME),
]


def _anthropic(schema: dict) -> dict:
    """The same tool for Claude: strict, so the arguments always match the schema (Opus 5.5 can't be forced
    to call a tool, and strict keeps the argument guarantee). Strict needs additionalProperties: false."""
    fn = schema["function"]
    return {"name": fn["name"], "description": fn["description"], "strict": True,
            "input_schema": {**fn["parameters"], "additionalProperties": False}}


ANTHROPIC_TOOLS = [_anthropic(s) for s in SCHEMAS]   # one source: SCHEMAS (Groq form) is the definition


_PARAMETERS = {s["function"]["name"]: s["function"]["parameters"] for s in SCHEMAS}


def call(db: Session, turn: dict, name: str, arguments: dict) -> dict:
    """Run one tool the model asked for. Anything off the list, badly formed, or past this message's
    MOST_CALLS is refused before it runs."""
    run = _RUN.get(name)
    if run is None:
        return {"error": f"There is no tool called {name}"}
    if turn.get("calls", 0) >= MOST_CALLS:
        return {"error": f"This message has used its {MOST_CALLS} tool calls. Answer with what you have."}
    turn["calls"] = turn.get("calls", 0) + 1
    arguments, problem = arg_guard.check(name, _PARAMETERS[name], arguments)
    if problem:
        return {"error": problem}
    emit = turn.get("emit")
    if emit:
        emit({"type": "step_start", "tool": name, "label": blocks.STEP_LABEL.get(name, name)})
    started = time.monotonic()
    try:
        result = run(db, turn, **arguments)
    except TypeError:
        done = blocks.step(turn, name, started, False)
        if emit:
            emit({"type": "step_done", **done})
        return {"error": f"Wrong arguments for {name}"}
    done = blocks.step(turn, name, started, not (isinstance(result, dict) and "error" in result))
    if emit:
        emit({"type": "step_done", **done})
    turn.setdefault("seen", []).append(json.dumps(result, default=str, ensure_ascii=False))   # what the reply's figures are checked against
    return result


def over_round(name: str) -> dict:
    """The result for a tool call past MOST_PER_ROUND in one reply: not run."""
    return {"error": f"At most {MOST_PER_ROUND} tools run at once, so {name} did not run. Ask for it again if it is still needed."}
