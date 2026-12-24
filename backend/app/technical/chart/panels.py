"""W9: the chart's right-hand panels: watchlist quotes, hotlists, the results calendar and news. Everything is read
from what the app already stores; NSE first (the daily bhavcopy rows and today's live provisional rows), nothing new
is stored except the user's own watchlists (store.py)."""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.prices import breaks


def quotes(db: Session, symbols: list[str]) -> dict[str, dict]:
    """Last close, change and % change from the latest two daily rows (today's provisional row while NSE is open)."""
    stocks = [s for s in symbols if not s.startswith("IDX:")]
    idx = [s[4:] for s in symbols if s.startswith("IDX:")]
    out: dict[str, dict] = {}
    if stocks:
        ids = [s if s.startswith("NSE:") else f"NSE:{s}" for s in stocks]
        rows = db.execute(text("""
            select stock_id, bar_date, close, volume from (
              select stock_id, bar_date, close, volume, row_number() over (partition by stock_id order by bar_date desc) k
              from price_bars_daily where stock_id = any(:ids) and bar_date >= current_date - 20) t where k <= 2 order by stock_id, bar_date"""), {"ids": ids}).all()
        by: dict[str, list] = {}
        for sid, d, c, v in rows:
            by.setdefault(sid, []).append((d, float(c), v))
        for sid, xs in by.items():
            out[sid.removeprefix("NSE:")] = _q(xs)
    if idx:
        rows = db.execute(text("""
            select index_name, bar_date, close from (
              select index_name, bar_date, close, row_number() over (partition by index_name order by bar_date desc) k
              from index_bars_daily where index_name = any(:n) and bar_date >= current_date - 20) t where k <= 2 order by index_name, bar_date"""), {"n": idx}).all()
        by = {}
        for n, d, c in rows:
            by.setdefault(n, []).append((d, float(c), None))
        for n, xs in by.items():
            out[f"IDX:{n}"] = _q(xs)
    return out


def _q(xs: list) -> dict:
    d, last, v = xs[-1]
    prev = xs[-2][1] if len(xs) > 1 else None
    return {"date": d.isoformat(), "last": round(last, 2), "chg": round(last - prev, 2) if prev else None,
            "chg_pct": round((last / prev - 1) * 100, 2) if prev else None, "volume": float(v) if v is not None else None}


def hotlists(db: Session, limit: int = 20) -> dict:
    """Gainers, losers and most active (by traded value) on the latest NSE day, and new 52-week highs and lows."""
    day = db.execute(text("select max(bar_date) from price_bars_daily where stock_id like 'NSE:%'")).scalar()
    if day is None:
        return {"date": None}
    rows = db.execute(text("""
        with t as (select stock_id, close, volume, high, low from price_bars_daily where bar_date = :d and stock_id like 'NSE:%'),
             p as (select distinct on (stock_id) stock_id, close from price_bars_daily
                   where bar_date < :d and bar_date >= :d - 10 and stock_id like 'NSE:%' order by stock_id, bar_date desc),
             y as (select stock_id, max(high) hi, min(low) lo from price_bars_daily where bar_date >= :d - 365 and bar_date < :d
                   and stock_id like 'NSE:%' group by stock_id)
        select t.stock_id, t.close, p.close, t.volume, t.high, t.low, y.hi, y.lo from t join p using (stock_id) left join y using (stock_id)
        where p.close > 0"""), {"d": day}).all()
    items = []
    broke = breaks.starts(db)
    for sid, c, pc, v, h, l, yh, yl in rows:
        if sid in broke and broke[sid] > day - timedelta(days=365):       # an unexplained price break inside the year
            yh = yl = None
            if broke[sid] == day:
                continue
        c, pc = float(c), float(pc)
        items.append({"symbol": sid.removeprefix("NSE:"), "last": round(c, 2), "chg_pct": round((c / pc - 1) * 100, 2),
                      "value_cr": round(c * float(v or 0) / 1e7, 2), "high52": bool(yh is not None and h is not None and float(h) > float(yh)),
                      "low52": bool(yl is not None and l is not None and float(l) < float(yl))})
    liquid = [x for x in items if x["value_cr"] >= 1]        # ignore the thinnest names for the % lists
    return {"date": day.isoformat(), "note": "From NSE's daily file (today's provisional rows while NSE is open). Stocks with under ₹1 Cr traded are left out of gainers and losers.",
            "gainers": sorted(liquid, key=lambda x: -x["chg_pct"])[:limit], "losers": sorted(liquid, key=lambda x: x["chg_pct"])[:limit],
            "active": sorted(items, key=lambda x: -x["value_cr"])[:limit],
            "highs": sorted([x for x in items if x["high52"]], key=lambda x: -x["value_cr"])[:limit],
            "lows": sorted([x for x in items if x["low52"]], key=lambda x: -x["value_cr"])[:limit]}


def calendar(db: Session, days: int = 14, symbol: str | None = None) -> dict:
    today = date.today()
    q = ("select r.stock_id, r.board_date, r.purpose, r.eps_estimate, r.status from results_calendar r "
         "where r.board_date between :a and :b order by r.board_date, r.stock_id")
    rows = db.execute(text(q), {"a": today - timedelta(days=2), "b": today + timedelta(days=days)}).all()
    mine = None
    if symbol and not symbol.startswith("IDX:"):
        sid = symbol if symbol.startswith("NSE:") else f"NSE:{symbol}"
        r = db.execute(text("select board_date, purpose from results_calendar where stock_id = :s and board_date >= :t order by board_date limit 1"),
                       {"s": sid, "t": today}).first()
        mine = {"date": r[0].isoformat(), "purpose": r[1]} if r else None
    return {"today": today.isoformat(), "next_for_symbol": mine,
            "results": [{"symbol": s.removeprefix("NSE:"), "date": d.isoformat(), "purpose": p, "eps_estimate": float(e) if e is not None else None,
                         "status": st} for s, d, p, e, st in rows][:400],
            "economic": None, "economic_note": "No official free source for an Indian economic calendar was found, so none is shown."}


def news(db: Session, symbol: str | None, limit: int = 40) -> dict:
    out = {"company": [], "market": []}
    if symbol and not symbol.startswith("IDX:"):
        sid = symbol if symbol.startswith("NSE:") else f"NSE:{symbol}"
        out["company"] = [{"headline": h, "summary": s, "url": u, "published_at": p.isoformat() if p else None, "source": pr}
                          for h, s, u, p, pr in db.execute(text("select headline, summary, url, published_at, provider from company_news where company_id = :s "
                                                                "order by published_at desc nulls last limit :n"), {"s": sid, "n": limit})]
    out["market"] = [{"headline": h, "summary": s, "url": u, "published_at": p.isoformat() if p else None, "source": pub, "symbols": sy}
                     for h, s, u, p, pub, sy in db.execute(text("select headline, summary, url, published_at, publisher, symbols from market_news "
                                                                "order by published_at desc nulls last limit :n"), {"n": limit})]
    return out


# ── R8: ready-made watchlist groups (read-only) ──────────────────────────────────────────────────────────────────────
def watch_groups(db: Session, user_id: int | None) -> dict:
    """What can be shown as a read-only list besides the user's own: their portfolio's listed shares, every NSE
    index, and each index's current members."""
    from app.technical.chart.sector import indices
    portfolio = db.execute(text("select count(distinct stock_id) from pf_holdings where user_id = :u and stock_id is not null and asset_class = 'EQUITY'"),
                           {"u": user_id}).scalar() if user_id is not None else 0
    lists = db.execute(text("""select n.index_code, n.index_name, count(*) from index_constituents c join nifty_indices n on n.index_code = c.index_id
                               where c.effective_to is null group by 1, 2 order by 3 desc, 2""")).all()
    return {"portfolio": portfolio or 0, "indices": len(indices(db)),
            "index_lists": [{"code": c, "name": n, "members": m} for c, n, m in lists]}


def watch_group(db: Session, user_id: int | None, kind: str, code: str | None = None) -> dict:
    """The symbols of one read-only group. Portfolio: the user's listed equity holdings across accounts (read from the
    app's stored portfolio; nothing is fetched from a broker). Indices: every NSE index the app keeps. Index: that
    index's current members, largest weight first."""
    from app.technical.chart.sector import indices
    if kind == "portfolio":
        rows = db.execute(text("select distinct s.symbol from pf_holdings h join stocks s on s.id = h.stock_id where h.user_id = :u "
                               "and h.stock_id is not null and h.asset_class = 'EQUITY' order by 1"), {"u": user_id}).all() if user_id is not None else []
        return {"name": "My portfolio (read-only)", "items": [r[0] for r in rows], "note": "Listed shares from your stored holdings, all accounts. Read-only."}
    if kind == "indices":
        return {"name": "All NSE indices", "items": [x["symbol"] for x in indices(db)], "note": "Every index the app keeps NSE's daily figures for."}
    if kind == "index" and code:
        name = db.execute(text("select index_name from nifty_indices where index_code = :c"), {"c": code}).scalar()
        rows = db.execute(text("""select s.symbol from index_constituents c join stocks s on s.id = c.stock_id where c.index_id = :c and c.effective_to is null
                                  order by c.weight desc nulls last, s.symbol"""), {"c": code}).all()
        return {"name": name or code, "items": [r[0] for r in rows], "note": "Current members from NSE's index files, largest weight first."}
    return {"name": None, "items": [], "note": "Unknown group."}
