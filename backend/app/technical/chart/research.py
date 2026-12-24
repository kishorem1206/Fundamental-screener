"""The chart's Research panel (R1, docs/analysis/trade-reference/IMPLEMENTATION_ROADMAP.md): a compact research
snapshot beside the chart.

Read-only, and nothing is scored here. Every figure is read from where the app already stores it, and each tile names
its source. The one division done here is P/B, worked out as the last close ÷ Screener's book value, and it is
labelled as such. The across-the-app readings come from `app.glance`; the frontend shows them with the existing
StockGlance component.

Sections:
  tiles        market cap, P/E, P/B, ROE, ROCE (Screener, the app's one ROCE source), D/E, dividend yield, promoter %
  range_52w    high and low of the last 52 weeks (NSE daily highs and lows), and the distance from the high
  vs_nifty     the stock's and the Nifty 50's return over 1M, 3M, 6M, 1Y and 3Y, and the difference in points
  now          next results date, corporate actions around today, filings in the last 7 days, SEBI orders naming it
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.infrastructure.redis.client import cache_get_json, cache_set_json
from app.prices import breaks

CACHE_SECONDS = 600
PERIODS = (("1M", 30), ("3M", 91), ("6M", 182), ("1Y", 365), ("3Y", 1095))
NIFTY = "NIFTY 50"


def _f(x, d: int = 2):
    return None if x is None else round(float(x), d)


def _back(series: list[tuple[date, float]], days: int) -> float | None:
    """The close on the last day at or before (latest date − days); None when the history is shorter."""
    if not series:
        return None
    target = series[-1][0] - timedelta(days=days)
    if series[0][0] > target:
        return None
    for d, c in reversed(series):
        if d <= target:
            return c
    return None


def returns(series: list[tuple[date, float]]) -> dict[str, float | None]:
    last = series[-1][1] if series else None
    out = {}
    for name, days in PERIODS:
        base = _back(series, days)
        out[name] = round((last / base - 1) * 100, 2) if last and base else None
    return out


def _closes(db: Session, stock_id: str) -> list[tuple[date, float]]:
    rows = db.execute(text("select bar_date, close from price_bars_daily where stock_id = :s and close is not null "
                           "and bar_date >= current_date - interval '1200 days' order by bar_date"), {"s": stock_id}).all()
    return [(d, float(c)) for d, c in breaks.clean(db, stock_id, rows)]


def _index_closes(db: Session, name: str) -> list[tuple[date, float]]:
    rows = db.execute(text("select bar_date, close from index_bars_daily where upper(index_name) = :n and close is not null "
                           "and bar_date >= current_date - interval '1200 days' order by bar_date"), {"n": name}).all()
    return [(d, float(c)) for d, c in rows]


def _latest_metrics(db: Session, stock_id: str, keys: list[str]) -> dict[str, tuple[float | None, datetime | None, str | None]]:
    """Each metric's latest value: consolidated first (the app's rule for general reads), then the latest period."""
    rows = db.execute(text("select distinct on (metric_key) metric_key, value, retrieved_at, statement_type from fa_metric_data_points where company_id = :c "
                           "and metric_key = any(:k) order by metric_key, (statement_type = 'CONSOLIDATED') desc, period desc nulls last, retrieved_at desc"),
                      {"c": stock_id, "k": keys}).all()
    return {k: (None if v is None else float(v), at, st) for k, v, at, st in rows}


def tiles(db: Session, stock_id: str, last: float | None) -> list[dict]:
    m = _latest_metrics(db, stock_id, ["sr_market_cap", "sr_book_value", "sr_roe_percent", "sr_roce_percent", "sr_dividend_yield", "bs_debt_to_equity"])
    v = lambda k: m.get(k, (None, None, None))[0]                                 # noqa: E731
    at = lambda k: (m.get(k, (None, None, None))[1] or None)                      # noqa: E731
    basis = lambda k: (m.get(k, (None, None, None))[2] or "").lower()             # noqa: E731
    day = lambda k: at(k).date().isoformat() if at(k) else None                   # noqa: E731
    from app.fundamental.calculations import screener_pe, screener_roce
    pe, roce = screener_pe.for_stock(db, stock_id), screener_roce.latest(db, stock_id)
    bv = v("sr_book_value")
    sh = db.execute(text("select period_end, promoter_pct from shareholding_screener where company_id = :c and frequency = 'quarterly' "
                         "and promoter_pct is not null order by period_end desc limit 1"), {"c": stock_id}).first()
    return [
        {"key": "market_cap", "label": "Market cap", "value": _f(v("sr_market_cap"), 0), "unit": "₹ Cr", "source": "Screener", "as_of": day("sr_market_cap")},
        {"key": "pe", "label": "P/E", "value": _f(pe["pe"]), "unit": "x", "source": "Screener, at the last close" if pe["pe"] else pe["reason"], "as_of": pe["as_of"]},
        {"key": "pb", "label": "P/B", "value": _f(last / bv) if last and bv else None, "unit": "x",
         "source": "last close ÷ Screener book value per share", "as_of": day("sr_book_value")},
        {"key": "roe", "label": "ROE", "value": _f(v("sr_roe_percent"), 1), "unit": "%", "source": "Screener", "as_of": day("sr_roe_percent")},
        {"key": "roce", "label": "ROCE", "value": _f(roce), "unit": "%", "source": "Screener (the app's one ROCE source)", "as_of": day("sr_roce_percent")},
        {"key": "de", "label": "Debt / equity", "value": _f(v("bs_debt_to_equity")), "unit": "x", "source": f"Balance-sheet analysis, {basis('bs_debt_to_equity') or 'basis unknown'}",
         "as_of": day("bs_debt_to_equity")},
        {"key": "dy", "label": "Dividend yield", "value": _f(v("sr_dividend_yield")), "unit": "%", "source": "Screener", "as_of": day("sr_dividend_yield")},
        {"key": "promoter", "label": "Promoter holding", "value": _f(sh[1]) if sh else None, "unit": "%", "source": "Screener",
         "as_of": str(sh[0]) if sh else None},
    ]


def range_52w(series: list[tuple[date, float]], highs_lows: list[tuple[date, float, float]] | None = None) -> dict | None:
    """The last 52 weeks' high and low: from daily highs and lows where held, else from closes."""
    if not series:
        return None
    start = series[-1][0] - timedelta(days=365)
    hl = [(h, l) for d, h, l in (highs_lows or []) if d > start and h is not None and l is not None]
    year = [c for d, c in series if d > start]
    hi, lo = (max(h for h, _ in hl), min(l for _, l in hl)) if hl else (max(year), min(year))
    last = series[-1][1]
    return {"low": _f(lo), "high": _f(hi), "last": _f(last), "from_high_pct": _f((last / hi - 1) * 100), "days": len(year),
            "source": "NSE daily highs and lows" if hl else "NSE daily closes"}


def _highs_lows(db: Session, stock_id: str) -> list[tuple[date, float, float]]:
    rows = db.execute(text("select bar_date, high, low from price_bars_daily where stock_id = :s and bar_date >= current_date - interval '400 days' "
                           "order by bar_date"), {"s": stock_id}).all()
    return [(d, None if h is None else float(h), None if l is None else float(l)) for d, h, l in breaks.clean(db, stock_id, rows)]


def vs_nifty(stock: list[tuple[date, float]], index: list[tuple[date, float]]) -> list[dict]:
    s, i = returns(stock), returns(index)
    return [{"period": p, "stock": s[p], "index": i[p], "relative_pts": round(s[p] - i[p], 2) if s[p] is not None and i[p] is not None else None}
            for p, _ in PERIODS]


def now_box(db: Session, stock_id: str, today: date | None = None) -> dict:
    from app.ingestion.nse_filings import ist_date
    today = today or date.today()
    nxt = db.execute(text("select board_date, purpose from results_calendar where stock_id = :c and board_date >= :t order by board_date limit 1"),
                     {"c": stock_id, "t": today}).first()
    acts = db.execute(text("select ex_date, purpose, action_type from nse_corporate_actions where stock_id = :c and ex_date between :a and :b "
                           "order by ex_date"), {"c": stock_id, "a": today - timedelta(days=7), "b": today + timedelta(days=30)}).all()
    files = db.execute(text("select title, document_type, published_at, coalesce(human_url, url) from documents where company_id = :c "
                            "and published_at >= :a order by published_at desc limit 8"), {"c": stock_id, "a": today - timedelta(days=7)}).all()
    sebi = db.execute(text("select o.order_date, o.title, o.url, m.role from sebi_order_matches m join sebi_orders o on o.url = m.order_url "
                           "where m.stock_id = :c and o.order_date >= :a order by o.order_date desc limit 3"),
                      {"c": stock_id, "a": today - timedelta(days=365)}).all()
    return {
        "next_results": {"date": nxt[0].isoformat(), "purpose": nxt[1], "days": (nxt[0] - today).days} if nxt else None,
        "corporate_actions": [{"ex_date": d.isoformat(), "purpose": p, "type": t, "upcoming": d >= today} for d, p, t in acts],
        "filings_7d": [{"title": t or dt.replace("_", " ").title(), "type": dt, "date": ist_date(pub).isoformat() if pub else None, "url": u} for t, dt, pub, u in files],
        "sebi_orders_1y": [{"date": d.isoformat(), "title": t, "url": u, "role": r} for d, t, u, r in sebi],
        "sources": "Results calendar, NSE corporate actions, filings the app has read, SEBI orders",
    }


def snapshot(db: Session, stock) -> dict:
    """The Snapshot tab. Cached 10 minutes; indices get price sections only."""
    key = f"chart:research:snapshot:{stock.id}"
    hit = cache_get_json(key)
    if hit:
        return hit
    is_stock = stock.id.startswith("NSE:")
    closes = _closes(db, stock.id) if is_stock else _index_closes(db, stock.id.split(":", 1)[1].upper())
    last = closes[-1][1] if closes else None
    out = {
        "symbol": stock.id, "name": getattr(stock, "company_name", None), "is_stock": is_stock,
        "last": _f(last), "last_date": closes[-1][0].isoformat() if closes else None,
        "tiles": tiles(db, stock.id, last) if is_stock else [],
        "range_52w": range_52w(closes, _highs_lows(db, stock.id) if is_stock else None),
        "vs_nifty": vs_nifty(closes, _index_closes(db, NIFTY)),
        "now": now_box(db, stock.id) if is_stock else None,
    }
    cache_set_json(key, out, CACHE_SECONDS)
    return out


def valuation(db: Session, stock) -> dict:
    """R4: the reverse DCF on the deep report's own model, and the normalized-profit bridge. Cached 6 hours."""
    key = f"chart:research:valuation:{stock.id}"
    hit = cache_get_json(key)
    if hit:
        return hit
    from app.fundamental.calculations import normalized_profit, reverse_dcf
    closes = _closes(db, stock.id)
    price = closes[-1][1] if closes else None
    out = {"symbol": stock.id, "price": _f(price), "price_date": closes[-1][0].isoformat() if closes else None,
           "reverse_dcf": reverse_dcf.for_stock(db, stock.id, price) if price else None,
           "normalized": normalized_profit.for_stock(db, stock.id),
           "delivered": _delivered(db, stock.id)}
    if not (out["reverse_dcf"] or {}).get("status"):          # not cached while the reverse DCF is being prepared
        cache_set_json(key, out, 6 * 3600)
    return out


def _delivered(db: Session, stock_id: str) -> dict:
    """What the company delivered, for comparison with the implied growth: Screener's 5- and 10-year revenue and
    profit CAGR (consolidated first)."""
    rows = _latest_metrics(db, stock_id, ["screener_revenue_cagr_5y", "screener_revenue_cagr_10y", "screener_pat_cagr_5y", "screener_pat_cagr_10y"])
    return {k.replace("screener_", ""): (rows[k][0] if k in rows else None) for k in
            ("screener_revenue_cagr_5y", "screener_revenue_cagr_10y", "screener_pat_cagr_5y", "screener_pat_cagr_10y")}


def quality(db: Session, stock) -> dict:
    """R5: moat evidence, return on incremental capital, capex ÷ depreciation, the earnings-quality gap and the
    margin's position (app/fundamental/calculations/capital_quality.py). Cached 12 hours."""
    key = f"chart:research:quality:{stock.id}"
    hit = cache_get_json(key)
    if hit:
        return hit
    from app.fundamental.calculations import capital_quality
    from app.glance import resolve as resolve_stock
    out = capital_quality.for_stock(db, resolve_stock(db, stock.id))
    cache_set_json(key, out, 12 * 3600)
    return out


def bands(db: Session, stock) -> dict:
    """R6: weekly P/E and P/B against their own prior three years (app/fundamental/calculations/valuation_bands.py).
    Cached 24 hours."""
    key = f"chart:research:bands:{stock.id}"
    hit = cache_get_json(key)
    if hit:
        return hit
    from app.fundamental.calculations import valuation_bands
    out = valuation_bands.for_stock(db, stock.id)
    cache_set_json(key, out, 24 * 3600)
    return out


def results_moves(db: Session, stock) -> dict:
    """R7: the stock's moves on its past results days (app/fundamental/results/reaction.py). Cached 12 hours; NSE's
    results list is cached for 7 days underneath."""
    key = f"chart:research:results:{stock.id}"
    hit = cache_get_json(key)
    if hit:
        return hit
    from app.fundamental.results import reaction
    from app.glance import resolve as resolve_stock
    out = reaction.for_stock(db, resolve_stock(db, stock.id))
    cache_set_json(key, out, 12 * 3600)
    return out


def plan_facts(db: Session, stock) -> dict:
    """R9: what the Plan panel needs beside the user's own numbers: the last close, the 14-day average true range
    (Wilder), the last 20 sessions' low and high (for a stop at the swing), the Stage reading and the next results date.
    Read from stored data; nothing here is advice."""
    rows = db.execute(text("select bar_date, high, low, close from price_bars_daily where stock_id = :s and close is not null "
                           "order by bar_date desc limit 60"), {"s": stock.id}).all()[::-1]
    rows = breaks.clean(db, stock.id, rows)
    atr = None
    if len(rows) >= 15:
        trs = [max(float(h) - float(l), abs(float(h) - float(pc)), abs(float(l) - float(pc))) for (_, h, l, _c), (_, _h, _l, pc) in zip(rows[1:], rows[:-1])]
        atr = sum(trs[:14]) / 14
        for tr in trs[14:]:
            atr = (atr * 13 + tr) / 14
    last20 = rows[-20:]
    stage = db.execute(text("select stage, sub_stage, reason, as_of from stage_scores where stock_id = :s"), {"s": stock.id}).first()
    nxt = db.execute(text("select board_date, purpose from results_calendar where stock_id = :c and board_date >= current_date order by board_date limit 1"),
                     {"c": stock.id}).first()
    return {"symbol": stock.id, "last": _f(rows[-1][3]) if rows else None, "last_date": rows[-1][0].isoformat() if rows else None,
            "atr14": _f(atr), "low20": _f(min(float(r[2]) for r in last20)) if last20 else None, "high20": _f(max(float(r[1]) for r in last20)) if last20 else None,
            "stage": {"stage": stage[0], "sub_stage": stage[1], "reason": stage[2], "as_of": stage[3].isoformat() if stage[3] else None} if stage else None,
            "next_results": {"date": nxt[0].isoformat(), "purpose": nxt[1], "days": (nxt[0] - date.today()).days} if nxt else None}
