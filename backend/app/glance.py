"""One stock across every page: what each screen already stored for it, side by side, so a stock
opened on one page shows the others' readings without going there.

Display only. Each section is read from its own page's stored table as that page computed it;
nothing is combined, re-weighted or scored here, and no screen is fed by another. The technical
readings (RSI, MACD, Bollinger Bands, volume) are computed on the stored daily closes with the
Technical Screener's own indicator plugins and default settings.
"""
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.infrastructure.database.models import (CanslimScore, ConvergenceScore, FundamentalAnalysis, QuickScore, StageScore, Stock,
                                                TrendlineScore)
from app.logger import logger


def _f(v, digits: int = 1):
    return None if v is None else round(float(v), digits)


def resolve(db: Session, key: str) -> Stock | None:
    """A stock by its id (NSE:ITC) or its symbol (ITC)."""
    key = key.strip().upper()
    stock = db.get(Stock, key) if ":" in key else None
    return stock or db.query(Stock).filter(Stock.symbol == key.split(":")[-1]).order_by(Stock.id).first()


def _framework(db: Session, stock: Stock) -> dict | None:
    from app.fundamental.framework import store

    s = store.latest(db, stock.id)
    if s is None:
        return None
    conv = db.get(ConvergenceScore, stock.id)
    if conv is not None and conv.computed_at and s.computed_at and s.computed_at > conv.computed_at:   # scored again since: never an older total beside newer parts
        from app.convergence.runner import read_now

        now = read_now(db, stock.id)
        conv = ConvergenceScore(**now) if now else conv
    parts, dims = ((s.detail or {}).get("relative_strength") or {}).get("components") or {}, ((conv.detail if conv else None) or {}).get("scores") or {}
    return {"quality": _f(s.quality), "fundamental": _f(s.fundamental), "technical": _f(s.technical), "relative_strength": _f(s.relative_strength),
            "valuation": _f(s.valuation), "valuation_view": s.valuation_view, "classification": s.classification, "action": s.action,
            "quality_direction": s.quality_direction, "as_of": s.as_of.isoformat() if s.as_of else None,
            "combined": _f(conv.combined) if conv else None, "research_class": conv.classification if conv else None,
            "confidence": conv.confidence_label if conv else None, "risk_reward": _f(conv.risk_reward, 2) if conv else None,
            "relative_strength_missing": [k for k, p in parts.items() if (p or {}).get("score") is None], "combined_missing": [k for k, v in dims.items() if v is None]}


def _quick(db: Session, stock: Stock) -> dict | None:
    q = db.query(QuickScore).filter(QuickScore.stock_id == stock.id).order_by(QuickScore.scored_at.desc()).first()
    if q is None:
        return None
    return {"overall": _f(q.overall), "rating": q.overall_rating, "growth": _f(q.growth), "profitability": _f(q.profitability), "cash_flow": _f(q.cash_flow),
            "balance_sheet": _f(q.balance_sheet), "valuation": _f(q.valuation), "valuation_view": q.valuation_view,
            "red_flags": len(q.red_flags or []) if isinstance(q.red_flags, list) else None, "latest_fy": q.latest_fy,
            "as_of": q.scored_at.date().isoformat() if q.scored_at else None}


def _canslim(db: Session, stock: Stock) -> dict | None:
    c = db.get(CanslimScore, stock.id)
    if c is None or c.canslim is None:
        return None
    return {"canslim": _f(c.canslim), "combined": _f(c.combined), "peer_quality": _f(c.peer_quality, 0), "letters": {k: _f(getattr(c, k), 0) for k in "canslim"},
            "as_of": c.as_of.isoformat() if c.as_of else None}


def _stage(db: Session, stock: Stock) -> dict | None:
    s = db.get(StageScore, stock.id)
    if s is None:
        return None
    return {"stage": s.stage, "sub_stage": s.sub_stage, "weeks_in_stage": s.weeks_in_stage, "confidence": _f(s.confidence, 0), "reason": s.reason,
            "next_stage": s.next_stage, "rs": _f(s.rs), "near_breakout": s.near_breakout, "high_distance_pct": _f(s.high_distance_pct),
            "last_breakout": (s.detail or {}).get("last_breakout"), "as_of": s.as_of.isoformat() if s.as_of else None, "provisional": s.provisional}


def _trendline(db: Session, stock: Stock) -> list[dict]:
    rows = db.query(TrendlineScore).filter(TrendlineScore.stock_id == stock.id).all()
    return [{"timeframe": r.timeframe, "status": r.status, "pressure": _f(r.pressure), "quality": _f(r.quality), "touches": r.touches,
             "resistance": _f(r.resistance, 2), "distance_pct": _f(r.distance_pct, 2), "vcp": bool(r.vcp) if r.vcp is not None else None,
             "as_of": r.as_of.isoformat() if r.as_of else None} for r in sorted(rows, key=lambda r: r.timeframe != "1D")]


def _market(db: Session, stock: Stock) -> dict | None:
    from app.markets.structure import brief

    return brief.for_stock(db, stock)


def technical(stock: Stock) -> dict | None:
    """RSI, MACD, Bollinger Bands and volume on the stored daily closes, with the Technical Screener's plugins."""
    from app.technical.data.stored_bars import get_stored_ohlcv
    from app.technical.indicators.engine import indicator_engine
    from app.technical.shared.errors import DataUnavailableError

    exchange, symbol = stock.id.split(":", 1)
    try:
        bars = get_stored_ohlcv(exchange, symbol, "1D")
    except DataUnavailableError:
        return None
    if len(bars) < 40:
        return None
    snap = indicator_engine.calculate(bars[-400:], ["rsi", "macd", "bollinger", "volume_strength"], symbol, exchange, "1D", "stored", "last 400 days")
    out = {"as_of": snap.data_date, "close": snap.last_price}
    # A morning's volume is not a day's: during market hours the volume reading is the last finished day's ("3% of average" was
    # printed at half past nine).
    now = datetime.now(ZoneInfo("Asia/Kolkata"))
    if str(snap.data_date)[:10] == now.date().isoformat() and (now.hour, now.minute) < (15, 45):
        done = indicator_engine.calculate(bars[-401:-1], ["volume_strength"], symbol, exchange, "1D", "stored", "last 400 days")
        snap.indicators["volume_strength"] = done.indicators["volume_strength"]
        out["volume_as_of"] = done.data_date
    for name, values in snap.indicators.items():
        out[name] = {k: (round(v, 2) if isinstance(v, float) else v) for k, v in values.items() if k != "params" and not isinstance(v, list | dict)}
    return out


def _analysis(db: Session, stock: Stock) -> dict | None:
    run = (db.query(FundamentalAnalysis).filter(FundamentalAnalysis.stock_id == stock.id)
           .order_by(FundamentalAnalysis.created_at.desc()).first())
    if run is None:
        return None
    return {"id": run.id, "status": run.status, "score": _f(run.overall_score), "rating": run.ai_rating,
            "on": (run.completed_at or run.created_at).date().isoformat()}


def _elliott(db: Session, stock: Stock) -> dict | None:
    from app.technical.elliott_profile import CURRENT
    if not db.execute(text("select to_regclass('elliott_summary') is not null")).scalar():
        return None
    s = db.execute(text("select best_tf, setup, direction, state, total, timeframes, computed_at from elliott_summary where stock_id = :s"), {"s": stock.id}).first()
    if s is None:
        return None
    rows = db.execute(text("select timeframe, setup, direction, state, zone_low, zone_high, zone_n, invalidation, invalidation_side, inval_pct, total "
                           f"from elliott_scan where stock_id = :s and status = 'OK' and {CURRENT}"), {"s": stock.id}).mappings().all()
    if not any(r["timeframe"] == s.best_tf for r in rows):
        return None
    order = {"1M": 0, "1W": 1, "1D": 2, "4H": 3, "1H": 4}
    return {"best_tf": s.best_tf, "setup": s.setup, "direction": s.direction, "state": s.state, "total": _f(s.total),
            "as_of": s.computed_at.isoformat() if s.computed_at else None,
            "timeframes": [{k: (_f(v, 2) if isinstance(v, float) else v) for k, v in dict(r).items()} for r in sorted(rows, key=lambda r: order.get(r["timeframe"], 9))]}


def _setups(db: Session, stock: Stock) -> list[dict] | None:
    """The Setups page's stored reading of each method, with its standard limits; display only."""
    if not db.execute(text("select to_regclass('setup_scan') is not null")).scalar():
        return None
    rows = db.execute(text("select setup, status, eligible, as_of, metrics from setup_scan where stock_id = :s order by setup"), {"s": stock.id}).all()
    return [{"setup": r.setup, "status": r.status, "eligible": r.eligible, "as_of": r.as_of.isoformat(), "reason": r.metrics.get("reason"), "score": _f(r.metrics.get("score")),
             "level": r.metrics.get("level"), "to_level_pct": r.metrics.get("to_level_pct"), "move_pct": (r.metrics.get("base") or {}).get("move_pct"),
             "sessions": (r.metrics.get("base") or {}).get("sessions"), "passed": r.metrics.get("passed"), "of": r.metrics.get("of")} for r in rows]


SECTIONS = {"combined": _framework, "quick": _quick, "canslim": _canslim, "stages": _stage, "trendlines": _trendline, "market": _market,
            "analysis": _analysis, "elliott": _elliott, "setups": _setups}


def glance(db: Session, stock: Stock) -> dict:
    out = {"stock_id": stock.id, "symbol": stock.symbol, "company_name": stock.company_name, "sector": stock.sector,
           "basic_industry": getattr(stock, "basic_industry", None)}
    for name, read in SECTIONS.items():
        try:
            out[name] = read(db, stock)
        except Exception as exc:  # noqa: BLE001 — one page's missing table must not hide the others
            if isinstance(exc, SQLAlchemyError):
                db.rollback()   # only a failed query leaves the transaction unusable
            logger.warning("glance: section failed", section=name, stock=stock.id, error=str(exc))
            out[name] = None
    try:
        out["technical"] = technical(stock)
    except Exception as exc:  # noqa: BLE001
        logger.warning("glance: technical failed", stock=stock.id, error=str(exc))
        out["technical"] = None
    return out
