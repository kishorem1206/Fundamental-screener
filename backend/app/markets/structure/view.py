"""Reading the stored market tables for the page and the assistant."""
from __future__ import annotations

from datetime import date

import pandas as pd
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app.infrastructure.database.models import MarketBreadth, MarketIndex, MarketReading, MarketRegime, StageScore, Stock
from app.markets.structure import rs, settings, structure
from app.prices import breaks

_KEY_INDICES = ("Nifty 50", "Nifty 500", "Nifty Midcap 150", "Nifty Smallcap 250")
_TRAIL_BARS = {"1D": {"1M": 21, "3M": 63, "6M": 126, "12M": 252}, "1W": {"1M": 5, "3M": 13, "6M": 26, "12M": 52}, "1M": {"1M": 2, "3M": 3, "6M": 6, "12M": 12}}
_MOST_POINTS = 40
_MOST_MEMBERS = 500
_MONTH, _QUARTER = 21, 63
_FAST, _SLOW = 50, 200


def _n(v) -> float | None:
    return float(v) if v is not None else None


def _rounded(v) -> float | None:
    return None if v != v else round(float(v), 2)


def reading(r: MarketReading, u: MarketIndex) -> dict:
    return {"index_name": r.index_name, "label": u.label, "group": u.group_name, "members_id": u.members_id, "rank": r.rank, "rs_ratio": float(r.rs_ratio), "rs_momentum": float(r.rs_momentum), "quadrant": r.quadrant,
            "rel_1m": _n(r.rel_1m), "rel_3m": _n(r.rel_3m), "rel_6m": _n(r.rel_6m), "rel_12m": _n(r.rel_12m), "abs_1m": _n(r.abs_1m), "abs_3m": _n(r.abs_3m), "price_state": r.price_state, "opportunity": r.opportunity,
            "weakening": r.weakening, "reason": r.reason, "close": _n(r.close), "as_of": r.bar_date.isoformat()}


def latest_day(db: Session, benchmark: str, timeframe: str) -> date | None:
    return db.query(func.max(MarketReading.bar_date)).filter(MarketReading.benchmark == benchmark, MarketReading.timeframe == timeframe).scalar()


def rotation(db: Session, benchmark: str, timeframe: str, period: str) -> dict:
    day = latest_day(db, benchmark, timeframe)
    if day is None:
        return {"as_of": None, "indices": []}
    universe = {u.index_name: u for u in db.query(MarketIndex).filter(MarketIndex.enabled.is_(True))}
    now = [r for r in db.query(MarketReading).filter(MarketReading.benchmark == benchmark, MarketReading.timeframe == timeframe, MarketReading.bar_date == day) if r.index_name in universe]
    bars = _TRAIL_BARS[timeframe][period]
    days = [d for (d,) in db.query(MarketReading.bar_date).filter(MarketReading.benchmark == benchmark, MarketReading.timeframe == timeframe).distinct().order_by(MarketReading.bar_date.desc()).limit(bars + 1)]
    trail: dict[str, list] = {}
    for name, when, x, y in (db.query(MarketReading.index_name, MarketReading.bar_date, MarketReading.rs_ratio, MarketReading.rs_momentum)
                             .filter(MarketReading.benchmark == benchmark, MarketReading.timeframe == timeframe, MarketReading.bar_date.in_(days)).order_by(MarketReading.bar_date)):
        trail.setdefault(name, []).append({"date": when.isoformat(), "x": float(x), "y": float(y)})
    step = max(1, len(days) // _MOST_POINTS)
    rows = []
    for r in sorted(now, key=lambda r: (r.rank is None, r.rank or 0)):
        path = trail.get(r.index_name, [])
        rows.append({**reading(r, universe[r.index_name]), "trail": path[::-1][::step][::-1]})
    return {"as_of": day.isoformat(), "benchmark": benchmark, "timeframe": timeframe, "period": period, "indices": rows}


def _breadth_row(b: MarketBreadth) -> dict:
    return {"date": b.bar_date.isoformat(), "stocks": b.stocks, "advances": b.advances, "declines": b.declines, "unchanged": b.unchanged, "ad_ratio": round(b.advances / b.declines, 2) if b.declines else None,
            "above_20": _n(b.above_20), "above_50": _n(b.above_50), "above_150": _n(b.above_150), "above_200": _n(b.above_200), "new_highs": b.new_highs, "new_lows": b.new_lows, "bullish": _n(b.bullish), "bearish": _n(b.bearish)}


def breadth(db: Session, universes: list[str], days: int) -> dict:
    out = {}
    for name in universes:
        rows = db.query(MarketBreadth).filter(MarketBreadth.universe == name).order_by(MarketBreadth.bar_date.desc()).limit(days).all()
        out[name] = [_breadth_row(b) for b in rows[::-1]]
    return out


def _decided_by(db: Session, regime: MarketRegime) -> str:
    """Which rule gave the stored condition, from the breadth of the same days (runner.regimes)."""
    cfg = settings.load(db)
    last = db.query(MarketBreadth).filter(MarketBreadth.universe == "all", MarketBreadth.bar_date <= regime.bar_date).order_by(MarketBreadth.bar_date.desc()).limit(int(cfg["highs_lows_bars"])).all()
    if not last or last[0].bar_date != regime.bar_date or last[0].above_50 is None:
        return ""
    return structure.decided_by(regime.condition, {"above_fast": float(last[0].above_50), "highs": sum(b.new_highs for b in last), "lows": sum(b.new_lows for b in last)}, cfg)


def overview(db: Session, benchmark: str) -> dict:
    regime = db.query(MarketRegime).order_by(MarketRegime.bar_date.desc()).first()
    since = None
    if regime:
        changed = db.query(func.max(MarketRegime.bar_date)).filter(MarketRegime.condition != regime.condition).scalar()
        since = db.query(func.min(MarketRegime.bar_date)).filter(MarketRegime.bar_date > changed).scalar() if changed else None
    day = latest_day(db, benchmark, "1D")
    universe = {u.index_name: u for u in db.query(MarketIndex)}
    now = {r.index_name: r for r in db.query(MarketReading).filter(MarketReading.benchmark == benchmark, MarketReading.timeframe == "1D", MarketReading.bar_date == day)} if day else {}
    counts: dict[str, int] = {}
    for r in now.values():
        if universe[r.index_name].group_name in ("SECTOR", "THEME"):
            counts[r.quadrant] = counts.get(r.quadrant, 0) + 1
    both = breadth(db, ["all"], 6)["all"]
    return {"as_of": day.isoformat() if day else None, "condition": regime.condition if regime else None, "condition_since": since.isoformat() if since else None, "reasons": regime.reasons if regime else [], "decided_by": _decided_by(db, regime) if regime else "",
            "indices": [reading(now[n], universe[n]) for n in _KEY_INDICES if n in now], "breadth": both[-1] if both else None, "breadth_week_ago": both[0] if both else None, "sector_counts": counts}


def index_detail(db: Session, name: str, benchmark: str, days: int = 260) -> dict | None:
    u = db.get(MarketIndex, name)
    if u is None:
        return None
    rows = db.query(MarketReading).filter(MarketReading.index_name == name, MarketReading.benchmark == benchmark, MarketReading.timeframe == "1D").order_by(MarketReading.bar_date).all()
    if not rows:
        return None
    closes = pd.read_sql(text("select bar_date, close from index_bars_daily where index_name = :n order by bar_date"), db.bind, params={"n": name}).set_index("bar_date")["close"].astype(float)
    fast, slow = closes.rolling(_FAST).mean(), closes.rolling(_SLOW).mean()
    prices = [{"date": d.isoformat(), "close": float(c), "fast": _rounded(fast[d]), "slow": _rounded(slow[d])} for d, c in closes.items()][-days:]
    moves = [{"date": b.bar_date.isoformat(), "from": a.quadrant, "to": b.quadrant} for a, b in zip(rows, rows[1:]) if a.quadrant != b.quadrant]
    return {"reading": reading(rows[-1], u), "benchmark": benchmark, "prices": prices, "rs": [{"date": r.bar_date.isoformat(), "rs_ratio": float(r.rs_ratio), "rs_momentum": float(r.rs_momentum)} for r in rows[-days:]],
            "moves": moves[-40:][::-1], "breadth": breadth(db, [u.members_id], days)[u.members_id] if u.members_id else [], "members": members(db, u.members_id, name) if u.members_id else []}


def members(db: Session, members_id: str, index_name: str) -> list[dict]:
    """Each current member's returns against the index, and where it stands."""
    rows = db.execute(text("""
        with d as (select distinct bar_date from index_bars_daily where index_name = :n order by bar_date desc limit :far),
             m as (select stock_id from index_constituents where index_id = :id and effective_to is null)
        select p.stock_id, p.bar_date, p.adj_close from price_bars_daily p join m on m.stock_id = p.stock_id join d on d.bar_date = p.bar_date order by p.bar_date"""), {"n": index_name, "id": members_id, "far": _QUARTER + 1}).all()
    series: dict[str, list[float]] = {}
    first = breaks.starts(db)
    for sid, day, close in rows:
        if sid in first and day < first[sid]:
            continue
        series.setdefault(sid, []).append(float(close))
    base = [float(c) for (c,) in db.execute(text("select close from (select bar_date, close from index_bars_daily where index_name = :n order by bar_date desc limit :far) t order by bar_date"), {"n": index_name, "far": _QUARTER + 1})]
    move = lambda s, n: (s[-1] / s[-n - 1] - 1) * 100 if len(s) > n else None
    bm, bq = move(base, _MONTH), move(base, _QUARTER)
    stocks = {s.id: s for s in db.query(Stock).filter(Stock.id.in_(list(series)))}
    stages = {c.stock_id: c for c in db.query(StageScore).filter(StageScore.stock_id.in_(list(series)))}
    out = []
    for sid, closes in series.items():
        s, c, m, q = stocks.get(sid), stages.get(sid), move(closes, _MONTH), move(closes, _QUARTER)
        if s is None:
            continue
        out.append({"stock_id": sid, "symbol": s.symbol, "company_name": s.company_name, "close": round(closes[-1], 2), "ret_1m": round(m, 2) if m is not None else None, "ret_3m": round(q, 2) if q is not None else None,
                    "vs_index_1m": round(m - bm, 2) if m is not None and bm is not None else None, "vs_index_3m": round(q - bq, 2) if q is not None and bq is not None else None, "stage": c.stage if c else None, "sub_stage": c.sub_stage if c else None})
    return sorted(out, key=lambda r: -(r["vs_index_1m"] if r["vs_index_1m"] is not None else -1e9))[:_MOST_MEMBERS]


def summary_text(db: Session) -> str:
    o = overview(db, settings.BENCHMARKS[0])
    if not o["condition"]:
        return "The market tables are empty. Run app.markets.structure.runner first."
    rows = rotation(db, settings.BENCHMARKS[0], "1D", "1M")["indices"]
    sectors = [r for r in rows if r["group"] in ("SECTOR", "THEME")]
    named = lambda q: ", ".join(r["label"] for r in sectors if r["quadrant"] == q) or "none"
    b = o["breadth"]
    return "\n".join([f"**Market condition: {o['condition']}** (prices to {o['as_of']})", *[f"- {r}" for r in o["reasons"]], f"- Advancing {b['advances']}, declining {b['declines']}.", "",
                      f"**Leading:** {named(rs.LEADING)}", f"**Improving:** {named(rs.IMPROVING)}", f"**Weakening:** {named(rs.WEAKENING)}", f"**Lagging:** {named(rs.LAGGING)}"])
