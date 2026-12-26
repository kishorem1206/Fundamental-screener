"""W13: fundamentals beside the chart, last as the user asked: statements and statistics as chart indicators, the
Financials and Forecast pages, the details panel, and a price-target indicator.

Values come from the app's metric ledger (Screener statements, consolidated unless there are no current group
accounts, as everywhere in the app: app/fundamental/consolidated.py), estimates (forward_estimates, estimate_snapshots, results_calendar) and
analyst consensus (third-party, always shown with its source). On the chart a period's value starts after it could
have been known: the day after its results were published (NSE results filing or board-meeting date) where the app
has that date, otherwise the day after the legal deadline (45 days after a quarter, 60 after the March quarter and the
year), so a past candle never shows a figure published later. Nothing is stored."""
from __future__ import annotations

import math
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

import numpy as np
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.fundamental.consolidated import basis_of

GROUPS: dict[str, list[tuple[str, str, str]]] = {        # group → [(metric_key, label, unit)]
    "Income statement": [("pnl_sales", "Revenue", "₹ Cr"), ("pnl_expenses", "Expenses", "₹ Cr"), ("pnl_operating_profit", "Operating profit", "₹ Cr"),
                         ("pnl_opm", "Operating margin", "%"), ("pnl_other_income", "Other income", "₹ Cr"), ("pnl_interest", "Interest", "₹ Cr"),
                         ("pnl_depreciation", "Depreciation", "₹ Cr"), ("pnl_pbt", "Profit before tax", "₹ Cr"), ("pnl_tax_pct", "Tax rate", "%"),
                         ("pnl_net_profit", "Net profit", "₹ Cr"), ("pnl_eps", "EPS", "₹"), ("pnl_dividend_payout", "Dividend payout", "%")],
    "Income statement (quarterly)": [("qtr_sales", "Revenue (quarter)", "₹ Cr"), ("qtr_expenses", "Expenses (quarter)", "₹ Cr"),
                                     ("qtr_operating_profit", "Operating profit (quarter)", "₹ Cr"), ("qtr_opm", "Operating margin (quarter)", "%"),
                                     ("qtr_other_income", "Other income (quarter)", "₹ Cr"), ("qtr_interest", "Interest (quarter)", "₹ Cr"),
                                     ("qtr_depreciation", "Depreciation (quarter)", "₹ Cr"), ("qtr_pbt", "Profit before tax (quarter)", "₹ Cr"),
                                     ("qtr_tax_pct", "Tax rate (quarter)", "%"), ("qtr_net_profit", "Net profit (quarter)", "₹ Cr"), ("qtr_eps", "EPS (quarter)", "₹")],
    "Balance sheet": [("equity_capital", "Equity capital", "₹ Cr"), ("reserves", "Reserves", "₹ Cr"), ("borrowings", "Borrowings", "₹ Cr"),
                      ("other_liabilities", "Other liabilities", "₹ Cr"), ("total_liabilities", "Total liabilities", "₹ Cr"), ("fixed_assets", "Fixed assets", "₹ Cr"),
                      ("capital_work_in_progress", "Capital work in progress", "₹ Cr"), ("investments", "Investments", "₹ Cr"), ("other_assets", "Other assets", "₹ Cr"),
                      ("total_assets", "Total assets", "₹ Cr")],
    "Cash flow": [("cf_operating_cash_flow", "Cash from operations", "₹ Cr"), ("cf_investing_cash_flow", "Cash from investing", "₹ Cr"),
                  ("cf_financing_cash_flow", "Cash from financing", "₹ Cr"), ("cf_net_cash_flow", "Net cash flow", "₹ Cr"), ("cf_free_cash_flow", "Free cash flow", "₹ Cr")],
    "Statistics": [("bs_ratio_roce_percent", "ROCE", "%"), ("bs_ratio_debtor_days", "Debtor days", "days"), ("bs_ratio_inventory_days", "Inventory days", "days"),
                   ("bs_ratio_days_payable", "Days payable", "days"), ("bs_ratio_cash_conversion_cycle", "Cash conversion cycle", "days"),
                   ("bs_ratio_working_capital_days", "Working capital days", "days")],
}
LABEL = {k: (lbl, unit, g) for g, rows in GROUPS.items() for k, lbl, unit in rows}
NOT_AVAILABLE = ["Quarterly balance sheet (Screener gives yearly and half-yearly only)", "Quarterly cash flow", "Segment revenue",
                 "Historical P/E, P/B and EV/EBITDA (only today's values are stored)"]


def _p(period: str) -> date | None:
    try:
        return date.fromisoformat(period)
    except (TypeError, ValueError):
        return None


def history(db: Session, stock_id: str, key: str) -> list[tuple[date, float, str]]:
    """Each period's authoritative value, oldest first: (period end, value, statement type). One basis throughout (app/fundamental/consolidated.py)."""
    rows = db.execute(text("select period, value, statement_type, source_tier, confidence, retrieved_at from fa_metric_data_points "
                           "where company_id = :c and metric_key = :k and value is not null"), {"c": stock_id, "k": key}).all()
    rank = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
    best: dict[str, dict[str, tuple]] = defaultdict(dict)
    for period, value, st, tier, conf, at in rows:
        d = _p(period)
        if d is None:
            continue
        cur = best[period].get(st)
        k = (tier or 9, rank.get(conf, 9), -(at.timestamp() if at else 0))
        if cur is None or k < cur[0]:
            best[period][st] = (k, float(value))
    basis = basis_of(db, stock_id, key)
    return sorted((_p(period), by[basis][1], basis) for period, by in best.items() if basis in by)


def deadline(period_end: date) -> date:
    """SEBI LODR Regulation 33: results within 45 days of a quarter's end, but the March quarter (filed with the year's
    audited results) within 60 days. Annual statements are dated 31 March, so they also get 60."""
    return period_end + timedelta(days=60 if period_end.month == 3 else 45)


def published_dates(db: Session, stock_id: str) -> dict[date, date]:
    """Period end → the first day its figures were public: the earliest of the NSE results filing (XBRL) and the
    results-calendar board meeting. Only some periods have either; the rest use the legal deadline."""
    got: dict[date, date] = {}
    for pe, pub in db.execute(text("select period_end, min(published_at) from documents where company_id = :c and document_type = 'RESULTS_XBRL' "
                                   "and published_at is not null and period_end is not null group by 1"), {"c": stock_id}):
        got[pe] = pub.astimezone(timezone(timedelta(hours=5, minutes=30))).date()
    for q, bd in db.execute(text("select quarter, min(board_date) from results_calendar where stock_id = :c and quarter is not null group by 1"), {"c": stock_id}):
        pe = q if isinstance(q, date) else _p(str(q))
        if pe and bd and (pe not in got or bd < got[pe]):
            got[pe] = bd
    return got


def known_from(period_end: date, published: dict[date, date] | None = None) -> date:
    """The first trading day a candle may show this period's figure: the day after it was published (results often
    come after the close), or, when the app has no publication date, the day after the legal deadline."""
    actual = (published or {}).get(period_end)
    return (actual if actual is not None else deadline(period_end)) + timedelta(days=1)


def step_series(db: Session, stock_id: str, key: str, times: np.ndarray) -> np.ndarray:
    """A value per candle: the latest period whose figure was public by that candle's date."""
    h = history(db, stock_id, key)
    pubd = published_dates(db, stock_id)
    pub = sorted((known_from(d, pubd), v) for d, v, _ in h)
    out = np.full(len(times), math.nan)
    j, last = 0, math.nan
    for i, t in enumerate(times):
        day = datetime.fromtimestamp(float(t), tz=timezone.utc).date()
        while j < len(pub) and pub[j][0] <= day:
            last = pub[j][1]
            j += 1
        out[i] = last
    return out


# ── chart indicators ────────────────────────────────────────────────────────────────────────────────────────────────
def _fund_fn(key: str):
    def fn(b, p):
        ctx = b.ctx or {}
        stock = ctx.get("stock")
        if stock is None or not stock.id.startswith("NSE:"):
            raise ValueError("fundamentals are for stocks")
        v = step_series(ctx["db"], stock.id, key, b.t)
        if np.isnan(v).all():
            raise ValueError(f"no {LABEL[key][0].lower()} stored for this stock")
        return {"lines": {key: v}}
    return fn


def _price_target(b, p):
    ctx = b.ctx or {}
    stock = ctx.get("stock")
    if stock is None:
        raise ValueError("needs the chart's symbol")
    r = ctx["db"].execute(text("select target_price_mean, target_price_low, target_price_high, num_analysts, source, retrieved_at from analyst_consensus "
                               "where company_id = :c order by retrieved_at desc limit 1"), {"c": stock.id}).first()
    if r is None or r[0] is None:
        raise ValueError("no analyst price target stored for this stock")
    n = len(b.t)
    i0 = max(0, n - int(p["candles"]))
    seg = lambda v, lbl, dash=False: {"t0": int(b.t[i0]), "p0": float(v), "t1": int(b.t[-1]), "p1": float(v), "text": lbl, "dash": dash}
    segs = [seg(r[0], f"target mean {float(r[0]):,.0f}")] + ([seg(r[1], f"low {float(r[1]):,.0f}", True)] if r[1] else []) + ([seg(r[2], f"high {float(r[2]):,.0f}", True)] if r[2] else [])
    return {"segments": segs, "table": [["Analysts", str(r[3] or "—")], ["Source", f"{r[4]} ({r[5].date() if r[5] else '?'})"],
                                        ["Note", "third-party consensus, not a forecast by the app"]]}


def studies() -> list:
    from app.technical.chart.studies import Study
    out = [Study(f"fund_{k}", f"{lbl} ({unit})", g, "own", {}, _fund_fn(k),
                 "Screener statements (consolidated, else standalone). Each value starts the day after its results were published, or after the legal deadline when that date is unknown.", daily_only=True, tab="fundamentals")
           for g, rows in GROUPS.items() for k, lbl, unit in rows]
    out.append(Study("price_target", "Price target (analyst consensus)", "Forecasts", "price", {"candles": 120}, _price_target,
                     "Third-party analyst consensus with its source and date; not a forecast by the app.", tab="fundamentals"))
    return out


# ── pages ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def financials(db: Session, stock) -> dict:
    """Annual (and quarterly for the P&L) statements as tables, columns = periods, newest first."""
    if not stock.id.startswith("NSE:"):
        return {"error": "Financial statements are kept for stocks, not indices."}
    out = {}
    for g, rows in GROUPS.items():
        table, periods, kinds = [], set(), set()
        for k, lbl, unit in rows:
            h = history(db, stock.id, k)
            vals = {d.isoformat(): v for d, v, _ in h}
            kinds |= {st for _, _, st in h}
            periods |= set(vals)
            table.append({"key": k, "label": lbl, "unit": unit, "values": vals})
        cols = sorted(periods, reverse=True)[:12]
        out[g] = {"periods": cols, "rows": [{**r, "values": [r["values"].get(c) for c in cols]} for r in table], "statement": sorted(kinds)}
    return {"statements": out, "not_available": NOT_AVAILABLE, "source": "Screener statements in the app's ledger (₹ Cr unless marked)."}


def forecast(db: Session, stock) -> dict:
    sid = stock.id
    cons = db.execute(text("select num_analysts, sentiment, buy_pct, hold_pct, sell_pct, target_price_mean, target_price_low, target_price_high, "
                           "price_at_capture, source, retrieved_at from analyst_consensus where company_id = :c order by retrieved_at desc limit 1"), {"c": sid}).first()
    est = db.execute(text("select metric_type, period_label, avg, low, high, num_analysts, growth_pct, source, retrieved_at from forward_estimates "
                          "where company_id = :c order by retrieved_at desc"), {"c": sid}).all()
    seen, estimates = set(), []
    for m, pl, a, lo, hi, n, g, src, at in est:
        if (m, pl) in seen:
            continue
        seen.add((m, pl))
        estimates.append({"metric": m, "period": pl, "avg": _f(a), "low": _f(lo), "high": _f(hi), "analysts": n, "growth_pct": _f(g), "source": src, "as_of": at.date().isoformat() if at else None})
    snaps = [{"date": d.isoformat(), "period": p, "eps_now": _f(e), "eps_30d_ago": _f(e30), "eps_90d_ago": _f(e90), "revision_30d_pct": _f(r30), "revision_90d_pct": _f(r90),
              "up_30d": u, "down_30d": dn, "analysts": n}
             for d, p, e, e30, e90, r30, r90, u, dn, n in db.execute(text("select on_date, period, eps_now, eps_30d_ago, eps_90d_ago, revision_30d_pct, revision_90d_pct, up_30d, down_30d, analysts "
                                                                          "from estimate_snapshots where stock_id = :c order by on_date"), {"c": sid})]
    surprises = eps_surprises(db, sid)
    return {"consensus": None if cons is None else {"analysts": cons[0], "buy_pct": _f(cons[2]), "hold_pct": _f(cons[3]), "sell_pct": _f(cons[4]),
                                                     "target_mean": _f(cons[5]), "target_low": _f(cons[6]), "target_high": _f(cons[7]), "price_at_capture": _f(cons[8]),
                                                     "source": cons[9], "as_of": cons[10].date().isoformat() if cons[10] else None},
            "estimates": estimates, "revisions": snaps, "surprises": surprises,
            "note": "Analyst figures are third-party data, shown with their source and date. The app does not forecast or recommend."}


def _f(x):
    return None if x is None else round(float(x), 2)


def eps_surprises(db: Session, sid: str, n: int = 8) -> list[dict]:
    rows = db.execute(text("select board_date, quarter, eps_estimate, eps_actual_yahoo from results_calendar where stock_id = :c and eps_estimate is not null "
                           "order by board_date desc limit :n"), {"c": sid, "n": n}).all()
    return [{"date": d.isoformat(), "quarter": q, "estimate": _f(e), "actual": _f(a), "surprise_pct": round((float(a) / float(e) - 1) * 100, 2) if a is not None and e else None}
            for d, q, e, a in reversed(rows)]


def details(db: Session, stock) -> dict:
    """The right-hand details panel: price, status, volume against the 30-day average, the latest news, key stats,
    EPS actual against estimate, performance, a seasonal strip and an income mini chart."""
    from app.technical.bollinger.sessions import IST
    from app.technical.chart import candles as ch
    from app.technical.chart.panels import news
    from app.technical.chart.screens import seasonals
    rows = ch.series(db, stock.id, "1D", datetime.now(IST))
    last = rows[-1] if rows else None
    prev = rows[-2] if len(rows) > 1 else None
    vols = [c.volume for c in rows[-31:-1] if c.volume]
    perf = {}
    if last:
        for name, days in (("1W", 7), ("1M", 30), ("3M", 91), ("6M", 182), ("1Y", 365)):
            target = (last.start - timedelta(days=days)) if isinstance(last.start, date) else None
            base = next((c for c in reversed(rows) if c.start <= target), None) if target else None
            if base:
                perf[name] = round((last.close / base.close - 1) * 100, 2)
        ytd = next((c for c in reversed(rows) if c.start.year < last.start.year), None)
        if ytd:
            perf["YTD"] = round((last.close / ytd.close - 1) * 100, 2)
    stats = {}
    if stock.id.startswith("NSE:"):
        sr = {k: v for k, v in db.execute(text("select distinct on (metric_key) metric_key, value from fa_metric_data_points where company_id = :c "
                                                  "and metric_key in ('sr_market_cap', 'sr_dividend_yield', 'sr_book_value', 'sr_roe_percent') "
                                                  "order by metric_key, retrieved_at desc"), {"c": stock.id})}
        from app.fundamental.calculations import screener_pe, screener_roce
        pe, roce = screener_pe.for_stock(db, stock.id)["pe"], screener_roce.latest(db, stock.id)
        nxt = db.execute(text("select board_date, purpose from results_calendar where stock_id = :c and board_date >= current_date order by board_date limit 1"), {"c": stock.id}).first()
        stats = {"next_earnings": nxt[0].isoformat() if nxt else None, "market_cap_cr": _f(sr.get("sr_market_cap")), "pe": _f(pe),
                 "dividend_yield_pct": _f(sr.get("sr_dividend_yield")), "book_value": _f(sr.get("sr_book_value")), "roe_pct": _f(sr.get("sr_roe_percent")),
                 "roce_pct": _f(roce), "source": "Screener (P/E at the last close; market cap ₹ Cr and yield as of its last read); results calendar"}
    inc = {}
    if stock.id.startswith("NSE:"):
        for k in ("pnl_sales", "pnl_net_profit", "qtr_sales", "qtr_net_profit"):
            inc[k] = [[d.isoformat(), v] for d, v, _ in history(db, stock.id, k)][-8 if k.startswith("qtr") else -6:]
    n = news(db, stock.id, 1)["company"] if stock.id.startswith("NSE:") else []
    seas = seasonals(db, stock, 5).get("average", [])
    from app.routes.technical.chart import _live_state
    live = _live_state()
    return {"symbol": stock.id, "name": getattr(stock, "company_name", None), "last": last.close if last else None, "date": ch.to_json(last)["t"] if last else None,
            "chg": round(last.close - prev.close, 2) if last and prev else None, "chg_pct": round((last.close / prev.close - 1) * 100, 2) if last and prev else None,
            "market": "open" if live.get("market_open") else "closed", "live_feed": live.get("running"),
            "volume": last.volume if last else None, "volume_vs_30d": round(last.volume / (sum(vols) / len(vols)), 2) if last and last.volume and vols else None,
            "news": n[0] if n else None, "stats": stats, "surprises": eps_surprises(db, stock.id, 4) if stock.id.startswith("NSE:") else [],
            "performance": perf, "seasonal": seas, "income": inc}
