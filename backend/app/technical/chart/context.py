"""What the rest of the app already knows about the stock on the chart (W1), read from stored tables; nothing is
computed or stored here.

  events   results board meetings (results_calendar), dividends, splits and bonuses (nse_corporate_actions)
  signals  the screeners' current readings: Stage (stage_scores), Trendline Pressure lines (trendline_lines, drawn on
           1D and 1W at the same bar positions the engine used), Bollinger (bb_scan, bb_confluence) and the MTF
           RSI/MACD scans (mtf_scan, mtf_confluence)
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.technical.bollinger.sessions import IST
from app.technical.chart import candles as ch


def _iso(v):
    return v.isoformat() if hasattr(v, "isoformat") else v


def _num(v, d=4):
    return None if v is None else round(float(v), d)


def events(db: Session, stock_id: str) -> dict:
    if stock_id.startswith("IDX:"):
        return {"earnings": [], "dividends": [], "splits": []}
    earn = db.execute(text("select board_date, purpose, status, quarter from results_calendar where stock_id = :s order by board_date"),
                      {"s": stock_id}).all()
    acts = db.execute(text("select ex_date, action_type, adjustment_factor, dividend_per_share, purpose from nse_corporate_actions "
                           "where stock_id = :s and action_type in ('DIVIDEND', 'SPLIT', 'BONUS') order by ex_date"), {"s": stock_id}).all()
    today = datetime.now(IST).date()
    return {
        "earnings": [{"date": r.board_date.isoformat(), "purpose": r.purpose, "status": r.status, "quarter": r.quarter,
                      "upcoming": r.board_date >= today} for r in earn],
        "dividends": [{"date": r.ex_date.isoformat(), "amount": _num(r.dividend_per_share), "purpose": r.purpose}
                      for r in acts if r.action_type == "DIVIDEND"],
        "splits": [{"date": r.ex_date.isoformat(), "type": r.action_type, "factor": _num(r.adjustment_factor, 6), "purpose": r.purpose}
                   for r in acts if r.action_type in ("SPLIT", "BONUS")],
        "source": "results_calendar (NSE board meetings); nse_corporate_actions (NSE)",
    }


def _trendlines(db: Session, stock_id: str) -> list[dict]:
    rows = db.execute(text("select timeframe, number, lead, state, kind, start_date, start_price, second_date, second_price, slope, "
                           "ended_on, resistance, distance_pct, quality from trendline_lines where stock_id = :s "
                           "and (lead or state in ('ACTIVE', 'CANDIDATE')) order by timeframe, seq"), {"s": stock_id}).all()
    # only the most recent line on each timeframe (user, 2026-12-07); older, broken lines stay on the Trendline page
    latest: dict[str, object] = {}
    for r in rows:
        latest[r.timeframe] = r
    rows = list(latest.values())
    out = []
    now = datetime.now(IST)
    cache: dict[str, list] = {}
    for r in rows:
        if r.timeframe not in ("1D", "1W"):
            continue
        cands = cache.setdefault(r.timeframe, ch.series(db, stock_id, r.timeframe, now))
        if not cands:
            continue
        days = [c.start for c in cands]

        def index_of(d):
            # the bar holding date d (weekly bars start on Monday)
            k = None
            for i, s in enumerate(days):
                if s <= d:
                    k = i
                else:
                    break
            return k
        a = index_of(r.start_date)
        if a is None:
            continue
        end_i = index_of(r.ended_on) if r.ended_on else len(days) - 1
        end_i = len(days) - 1 if end_i is None else end_i
        p0 = float(r.start_price)
        out.append({"tf": r.timeframe, "number": r.number, "lead": r.lead, "state": r.state, "kind": r.kind,
                    "start": {"t": ch.epoch(days[a]), "p": p0},
                    "end": {"t": ch.epoch(days[end_i]), "p": round(p0 + float(r.slope) * (end_i - a), 4)},
                    "resistance": _num(r.resistance, 2), "distance_pct": _num(r.distance_pct, 2), "quality": _num(r.quality, 1)})
    return out


def signals(db: Session, stock_id: str) -> dict:
    if stock_id.startswith("IDX:"):
        return {"stage": None, "trendlines": [], "bollinger": [], "mtf": [], "confluence": []}
    st = db.execute(text("select stage, sub_stage, confidence, reason, stage_since, weeks_in_stage, as_of, provisional "
                         "from stage_scores where stock_id = :s"), {"s": stock_id}).first()
    bb = db.execute(text("select timeframe, signal, direction, last_completed from bb_scan where stock_id = :s"), {"s": stock_id}).all()
    mtf = db.execute(text("select indicator, timeframe, signal, direction, last_completed from mtf_scan where stock_id = :s"), {"s": stock_id}).all()
    conf = [{"indicator": "BOLLINGER", "score": _num(r.score, 1), "status": r.status} for r in
            db.execute(text("select score, status from bb_confluence where stock_id = :s"), {"s": stock_id}).all()]
    conf += [{"indicator": r.indicator, "score": _num(r.score, 1), "status": r.status} for r in
             db.execute(text("select indicator, score, status from mtf_confluence where stock_id = :s"), {"s": stock_id}).all()]
    return {
        "stage": None if st is None else {"stage": st.stage, "sub_stage": st.sub_stage, "confidence": _num(st.confidence, 1), "reason": st.reason,
                                          "since": _iso(st.stage_since), "weeks": st.weeks_in_stage, "as_of": _iso(st.as_of), "provisional": st.provisional},
        "trendlines": _trendlines(db, stock_id),
        "bollinger": [{"tf": r.timeframe, "signal": r.signal, "direction": r.direction, "as_of": _iso(r.last_completed)} for r in bb],
        "mtf": [{"indicator": r.indicator, "tf": r.timeframe, "signal": r.signal, "direction": r.direction, "as_of": _iso(r.last_completed)} for r in mtf],
        "confluence": conf,
        "source": "the screeners' stored readings (Stage, Trendline Pressure, Bollinger, RSI and MACD pages)",
    }
