"""Sector and index analysis for the chart workspace (roadmap Phase 9). Computed on request; nothing is stored.

  Index candles   NSE's own daily index file (index_bars_daily): 1D as published, 1W and 1M grouped the same way the
                  stock candles are (bollinger/candles.py::daily). Never an average of stock prices. Today's candle is
                  the live feed's provisional row. There is no intraday index data (no broker feed, decision 6 Dec).
                  Some indices are published with the close only; those candles are flagged partial.
  Compare         stock (or index) against an index: the ratio line, RS-Ratio and RS-Momentum and relative returns,
                  with the Market Structure page's functions and windows (markets/structure/rs.py, settings.py).
  Breadth         the stock's NSE sector (stocks.sector): share above the 20/50/200-day averages, advances and declines,
                  new 52-week highs and lows, with the Market Structure page's breadth rules (markets/structure/breadth).
  Leaders         among like-for-like peers: basic industry, else industry (at least 5 with prices), never the broad
                  sector (user rule, see fundamental/framework/relative_strength.py::peers_of), ranked by return
                  relative to the sector's NSE index (Nifty 500 where NSE publishes none).
Prices are the stored close, adjusted for splits and bonuses only.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from types import SimpleNamespace

import pandas as pd
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.markets.structure import breadth as br
from app.markets.structure import rs
from app.markets.structure import settings as ms
from app.prices import benchmarks
from app.prices import breaks
from app.prices.store import LIVE
from app.technical.bollinger import candles as cd

IDX = "IDX:"
_MIN_PEERS = 5
_BREADTH_DAYS = 560          # calendar entries read for breadth: 252 for new highs plus the 200-day average's warm-up


@dataclass
class ChartSymbol:
    id: str
    symbol: str
    company_name: str
    is_index: bool


def resolve(db: Session, symbol: str) -> ChartSymbol | None:
    """A stock (id or symbol) or an NSE index written IDX:<index name> (any case)."""
    if symbol.upper().startswith(IDX):
        name = db.execute(text("select index_name from index_bars_daily where lower(index_name) = lower(:n) limit 1"),
                          {"n": symbol[len(IDX):].strip()}).scalar()
        return ChartSymbol(IDX + name, name, name, True) if name else None
    from app.glance import resolve as resolve_stock
    s = resolve_stock(db, symbol)
    return ChartSymbol(s.id, s.symbol, s.company_name, False) if s else None


def indices(db: Session) -> list[dict]:
    rows = db.execute(text("select index_name, count(*) n, min(bar_date) a, max(bar_date) b, bool_and(open is not null) ohlc "
                           "from index_bars_daily group by 1 order by 1")).all()
    return [{"name": r.index_name, "symbol": IDX + r.index_name, "bars": r.n, "first": r.a.isoformat(), "last": r.b.isoformat(), "ohlc": bool(r.ohlc)} for r in rows]


def _index_rows(db: Session, name: str):
    out = []
    for r in db.execute(text("select bar_date, open, high, low, close, volume, source_url from index_bars_daily where index_name = :n order by bar_date"), {"n": name}):
        out.append(SimpleNamespace(bar_date=r.bar_date, open=r.open, high=r.high, low=r.low, close=r.close, volume=r.volume,
                                   source="live" if r.source_url in LIVE else "NSE", close_only=r.open is None or r.high is None or r.low is None))
    return out


def index_series(db: Session, name: str, tf: str, now: datetime) -> list[cd.Candle]:
    if tf not in ("1D", "1W", "1M"):
        return []
    rows = _index_rows(db, name)
    if tf == "1D":
        out = []
        for r in rows:
            c, live = float(r.close), r.source == "live"
            out.append(cd.Candle(r.bar_date, float(r.open or c), float(r.high or c), float(r.low or c), c, float(r.volume) if r.volume else None,
                                 complete=not live, source="NSE index (live)" if live else "NSE index", partial=r.close_only))
        return out
    out = cd.daily(db, "", tf, now.date(), rows=rows)
    starts = {}
    for r in rows:
        starts.setdefault(cd._period(r.bar_date, tf), []).append(r)
    for c in out:
        c.source = "NSE index (live)" if c.source.endswith("(live)") else "NSE index"
        c.partial = any(r.close_only for r in starts.get(c.start, []))
        if not any(r.volume for r in starts.get(c.start, [])):
            c.volume = None
    return out


def _closes(db: Session, chart_id: str) -> pd.Series:
    """Daily closes by date: the stored close for a stock (split/bonus-adjusted), the published close for an index."""
    if chart_id.startswith(IDX):
        rows = db.execute(text("select bar_date, close from index_bars_daily where index_name = :n order by bar_date"), {"n": chart_id[len(IDX):]}).all()
    else:
        rows = breaks.clean(db, chart_id, db.execute(text("select bar_date, close from price_bars_daily where stock_id = :s order by bar_date"), {"s": chart_id}).all())
    return pd.Series([float(r.close) for r in rows], index=[r.bar_date for r in rows], dtype=float)


def sector_of(db: Session, stock_id: str) -> dict:
    if stock_id.startswith(IDX):
        return {"sector": None, "industry": None, "basic_industry": None, "sector_index": None, "sector_index_kind": None, "rs_benchmark": None}
    s = db.execute(text("select sector, industry, basic_industry from stocks where id = :s"), {"s": stock_id}).first()
    sector, industry, basic = (s.sector, s.industry, s.basic_industry) if s else (None, None, None)
    shown = benchmarks.NSE_SECTOR_INDEX.get(sector or "")
    return {"sector": sector, "industry": industry, "basic_industry": basic,
            "sector_index": shown[0] if shown else None, "sector_index_kind": shown[1] if shown else None,
            "rs_benchmark": benchmarks.sector_benchmark(sector, industry)}


def compare(db: Session, chart_id: str, against: str, tf: str) -> dict:
    """`against`: an index name, or any chart id (IDX:<index> or a stock id such as NSE:INFY, W1). Ratio line
    (this ÷ that), RS-Ratio and RS-Momentum on the Market Structure page's windows, and relative returns over
    1M/3M/6M/12M. Dates are the chart's candle starts for 1W and 1M."""
    if tf not in ("1D", "1W", "1M"):
        tf = "1D"            # no intraday index data: intraday charts compare on daily closes
    cfg = ms.load(db)
    against_id = against if against.startswith(IDX) or against.startswith("NSE:") or against.startswith("BSE:") else IDX + against
    close, base = _closes(db, chart_id), _closes(db, against_id)
    if close.empty or base.empty:
        return {"against": against, "tf": tf, "points": [], "latest": None}
    win = ms.MONTHLY_WINDOWS if tf == "1M" else (int(cfg["rs_window"]), int(cfg["momentum_window"]))
    i, b = rs.last_of_period(close, tf), rs.last_of_period(base, tf)
    both = pd.concat([i, b], axis=1, keys=["i", "b"]).dropna()
    frame = rs.ratio_and_momentum(i, b, *win)
    rel = {k: rs.relative_return(close, base, n) for k, n in ms.PERIODS.items()}
    from app.technical.chart.candles import epoch
    pts = []
    for day, row in both.iterrows():
        start = cd._period(day, tf)
        f = frame.loc[day] if day in frame.index else None
        pts.append({"t": epoch(start), "date": day.isoformat(), "ratio": round(row["i"] / row["b"], 8), "close": row["i"], "index": row["b"],
                    "rs_ratio": None if f is None or pd.isna(f["rs_ratio"]) else round(float(f["rs_ratio"]), 4),
                    "rs_momentum": None if f is None or pd.isna(f["rs_momentum"]) else round(float(f["rs_momentum"]), 4)})
    last = next((p for p in reversed(pts) if p["rs_ratio"] is not None and p["rs_momentum"] is not None), None)
    day = both.index[-1]
    latest = {"date": day.isoformat(), "rs_ratio": last and last["rs_ratio"], "rs_momentum": last and last["rs_momentum"],
              "quadrant": rs.quadrant(last["rs_ratio"], last["rs_momentum"]) if last else None,
              **{f"rel_{k.lower()}": (None if pd.isna(v.get(day)) else round(float(v.get(day)), 2)) for k, v in rel.items()}}
    return {"against": against, "tf": tf, "windows": list(win), "points": pts, "latest": latest}


def _calendar(db: Session) -> list[date]:
    rows = db.execute(text("select bar_date from index_bars_daily where index_name = :n order by bar_date desc limit :k"),
                      {"n": ms.BENCHMARKS[0], "k": _BREADTH_DAYS}).all()
    return sorted(r.bar_date for r in rows)


def _member_matrices(db: Session, ids: list[str], calendar: list[date]) -> dict[str, pd.DataFrame]:
    rows = pd.read_sql(text("select stock_id, bar_date, high, low, close from price_bars_daily where stock_id = any(:ids) and bar_date >= :d"),
                       db.bind, params={"ids": ids, "d": calendar[0]})
    rows = breaks.clean_frame(db, rows).copy()
    for col in ("high", "low", "close"):
        rows[col] = rows[col].astype(float)
    return {name: rows.pivot(index="bar_date", columns="stock_id", values=col).reindex(calendar) for name, col in (("raw", "close"), ("high", "high"), ("low", "low"))}


def sector_breadth(db: Session, sector: str, history: int = 60) -> dict:
    ids = [r[0] for r in db.execute(text("select id from stocks where is_active and sector = :s"), {"s": sector})]
    calendar = _calendar(db)
    if not ids or not calendar:
        return {"sector": sector, "members": len(ids), "latest": None, "history": []}
    m = _member_matrices(db, ids, calendar)
    shares = br._shares(m["raw"], m["high"].reindex_like(m["raw"]), m["low"].reindex_like(m["raw"]))
    t = br.table(shares, sector, None)
    keep = ["stocks", "advances", "declines", "unchanged", "new_highs", "new_lows", "above_20", "above_50", "above_200", "bullish", "bearish"]
    hist = [{"date": d.isoformat(), **{k: (None if pd.isna(r[k]) else float(r[k])) for k in keep}} for d, r in t.tail(history).iterrows()]
    return {"sector": sector, "members": len(ids), "latest": hist[-1] if hist else None, "history": hist}


def leaders(db: Session, stock_id: str, against: str | None) -> dict:
    """Peers ranked by return relative to `against` over 1M and 3M (21 and 63 sessions)."""
    s = db.execute(text("select basic_industry, industry from stocks where id = :s"), {"s": stock_id}).first()
    if not s:
        return {"group": None, "level": None, "rows": []}
    against = against or benchmarks.BROAD_MARKET
    base = _closes(db, IDX + against)
    for column, level in (("basic_industry", "basic industry"), ("industry", "industry")):
        name = getattr(s, column)
        if not name:
            continue
        ids = [r[0] for r in db.execute(text(f"select id from stocks where is_active and {column} = :n"), {"n": name})]
        since = date.today() - timedelta(days=150)
        rows = pd.read_sql(text("select stock_id, bar_date, close from price_bars_daily where stock_id = any(:ids) and bar_date >= :d"),
                           db.bind, params={"ids": ids, "d": since})
        if rows.empty:
            continue
        rows = breaks.clean_frame(db, rows).copy()
        rows["close"] = rows["close"].astype(float)
        px = rows.pivot(index="bar_date", columns="stock_id", values="close").sort_index()
        b = base.reindex(px.index)
        out = []
        for sid in px.columns:
            c = px[sid].dropna()
            if len(c) < 64:
                continue
            r1 = rs.relative_return(c, b.reindex(c.index), 21).iloc[-1]
            r3 = rs.relative_return(c, b.reindex(c.index), 63).iloc[-1]
            if pd.isna(r3):
                continue
            out.append({"stock_id": sid, "symbol": sid.split(":")[-1], "rel_1m": None if pd.isna(r1) else round(float(r1), 2), "rel_3m": round(float(r3), 2),
                        "ret_3m": round(float((c.iloc[-1] / c.iloc[-64] - 1) * 100), 2)})
        if len(out) >= _MIN_PEERS:
            out.sort(key=lambda x: -x["rel_3m"])
            for n, r in enumerate(out, 1):
                r["rank"] = n
            return {"group": name, "level": level, "against": against, "rows": out}
    return {"group": None, "level": None, "against": against, "rows": []}


def context(db: Session, stock_id: str) -> dict:
    sec = sector_of(db, stock_id)
    against = sec["sector_index"] or benchmarks.BROAD_MARKET
    out = {**sec, "compare_default": against,
           "vs_sector": compare(db, stock_id, against, "1D")["latest"] if not stock_id.startswith(IDX) else None,
           "vs_market": compare(db, stock_id, benchmarks.MARKET, "1D")["latest"],
           "vs_broad": compare(db, stock_id, benchmarks.BROAD_MARKET, "1D")["latest"]}
    if sec["sector"]:
        out["breadth"] = sector_breadth(db, sec["sector"])
        out["peers"] = leaders(db, stock_id, sec["sector_index"])
    return out
