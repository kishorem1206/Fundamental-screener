"""Historical P/E and P/B ingestion — Architecture v2 Stage 4.

  - EPS and book value per share for each fiscal year: Screener's statements in
    the ledger, on today's share basis (Screener restates EPS for splits and
    bonuses). Book value per share = equity capital + reserves ÷ the shares
    implied by the owners' profit ÷ EPS (screener_statements.per_share).
    Yahoo's only for a company Screener has no statements for.
  - Price at each fiscal year-end: NSE's stored closes, adjusted for splits and
    bonuses, nearest on or before the period end; Yahoo's monthly closes when
    nothing is stored.

This is a genuinely different, more expensive computation than engine.py's
implied_pe_series() (CURRENT price / historical EPS, a cheap proxy) — here
the price is the REAL historical price at the time.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

import yfinance as yf
from sqlalchemy.orm import Session

from app.fundamental.calculations.engine import MetricsCalculator
from app.ingestion.yfinance_client import fetch_financial_data
from app.infrastructure.database.models import ValuationHistory
from app.logger import logger

def _fy_period_end(fy_label: str) -> str | None:
    """"FY2026" -> "2026-03-31" (Indian fiscal year, March year-end —
    matches the convention every other ingestion path in this codebase
    already uses, e.g. annual_report_ingestion.py)."""
    try:
        year = int(fy_label.replace("FY", "").strip())
    except ValueError:
        return None
    return date(year, 3, 31).isoformat()


def _screener_annual(db: Session, company_id: str, symbol: str) -> dict[str, dict]:
    """{period_end: {"eps": ..., "bvps": ...}} from Screener's statements in the ledger, on the basis the rest of the app
    uses (screener_statements.py). A company never read before is read once. Never raises."""
    from app.fundamental.calculations import screener_statements
    from app.infrastructure.database.models import Stock

    try:
        stmts = screener_statements.load(db, company_id)
        if stmts is None:
            from app.ingestion.pnl_history_client import ingest_pnl_history
            from app.ingestion.screener_client import ingest_balance_sheet
            ingest_pnl_history(db, company_id=company_id, symbol=symbol)
            ingest_balance_sheet(db, company_id=company_id, symbol=symbol)
            db.flush()
            stmts = screener_statements.load(db, company_id)
        if stmts is None:
            return {}
        stock = db.get(Stock, company_id)
        issued = float(stock.shares_outstanding) / 1e7 if stock is not None and stock.shares_outstanding else None
        out: dict[str, dict] = {}
        for period_end, eps, bvps in screener_statements.per_share(stmts, issued):
            out[period_end] = {k: v for k, v in (("eps", eps), ("bvps", round(bvps, 4) if bvps is not None else None)) if v is not None}
        return out
    except Exception as e:  # noqa: BLE001
        logger.warning("valuation_history_client: Screener figures unavailable", symbol=symbol, error=str(e))
        return {}


def _yfinance_annual(exchange: str, symbol: str) -> dict[str, dict]:
    """{period_end: {"eps": ..., "bvps": ...}} from yfinance's annual
    statements — shallower than Screener (~4-5 years for Indian stocks,
    confirmed by direct probe), used only to fill gaps Screener left."""
    try:
        financial_data = fetch_financial_data(exchange, symbol)
        if (financial_data.get("company_info") or {}).get("financial_currency") not in (None, "", "INR"):
            return {}      # Infosys and HCLTech: per-share figures in US dollars
        calc = MetricsCalculator(financial_data)
    except Exception as e:
        logger.warning("valuation_history_client: yfinance fetch failed", symbol=symbol, error=str(e))
        return {}

    shares = calc._mkt("shares_outstanding")
    eps_series = calc._income_series("diluted_eps")
    equity_series = calc._bal_series("total_equity")

    result: dict[str, dict] = {}
    for fy_label, eps in eps_series.items():
        period_end = _fy_period_end(fy_label)
        if not period_end:
            continue
        result.setdefault(period_end, {})
        if eps is not None:
            result[period_end]["eps"] = float(eps)
        equity = equity_series.get(fy_label)
        if equity is not None and shares:
            result[period_end]["bvps"] = round(equity / shares, 4)
    return result


def _monthly_prices(exchange: str, symbol: str) -> list[tuple[str, float]]:
    """[(date_iso, close), ...] ascending, monthly. NSE's stored prices first (15 Nov 2026, NSE-first rule;
    they reach back as far as the NSE backfill); yfinance only when nothing is stored.
    Never raises — returns [] on failure."""
    from app.prices.store import nse_daily_closes

    nse = nse_daily_closes(symbol, exchange, 365 * 10)
    if nse:
        month_end: dict[str, tuple[str, float]] = {}
        for d, c in nse:
            month_end[d[:7]] = (d, c)
        return [month_end[k] for k in sorted(month_end)]
    suffix = ".BO" if exchange.upper() == "BSE" else ".NS"
    try:
        ticker = yf.Ticker(f"{symbol}{suffix}")
        hist = ticker.history(period="max", interval="1mo")
    except Exception as e:
        logger.warning("valuation_history_client: price history fetch failed", symbol=symbol, error=str(e))
        return []
    if hist is None or hist.empty:
        return []
    return [(idx.date().isoformat(), float(row["Close"])) for idx, row in hist.iterrows() if row["Close"]]


def _nearest_price(prices: list[tuple[str, float]], target: str) -> tuple[str, float] | None:
    """Closest available monthly price on or before `target`; falls back to
    the closest one after if nothing on/before exists (early listing years)."""
    on_or_before = [p for p in prices if p[0] <= target]
    if on_or_before:
        return max(on_or_before, key=lambda p: p[0])
    after = [p for p in prices if p[0] > target]
    return min(after, key=lambda p: p[0]) if after else None


def ingest_valuation_history(db: Session, company_id: str, symbol: str, exchange: str = "NSE") -> dict:
    """Fetch, merge (per-field, best-available-source), and store historical
    P/E and P/B for every fiscal year either Screener or yfinance can supply
    EPS for. Never raises — logs and returns zero counts on total failure."""
    from app.prices.basis import on_old_share_count

    if on_old_share_count(db, company_id):
        logger.info("valuation_history_client: skipped on the first day of a split or bonus", symbol=symbol)
        return {"periods_stored": 0, "screener_years": 0, "yfinance_years": 0}
    screener_data = _screener_annual(db, company_id, symbol)
    yfinance_data = {} if screener_data else _yfinance_annual(exchange, symbol)      # one source for the whole history
    prices = _monthly_prices(exchange, symbol)

    periods = set(screener_data) | set(yfinance_data)
    now = datetime.now(timezone.utc)
    stored = 0

    for period_end in periods:
        s, y = screener_data.get(period_end, {}), yfinance_data.get(period_end, {})

        eps, eps_source = (s.get("eps"), "SCREENER") if s.get("eps") is not None else (y.get("eps"), "YFINANCE")
        bvps, bvps_source = (s.get("bvps"), "SCREENER") if s.get("bvps") is not None else (y.get("bvps"), "YFINANCE")
        if eps is None and bvps is None:
            continue

        price_match = _nearest_price(prices, period_end)
        price_date, price = price_match if price_match else (None, None)

        pe = round(price / eps, 2) if price and eps and eps > 0 else None
        pb = round(price / bvps, 2) if price and bvps and bvps > 0 else None

        existing = db.query(ValuationHistory).filter_by(company_id=company_id, period_end=period_end).first()
        fields = dict(
            eps=eps, eps_source=eps_source if eps is not None else None,
            price=price, price_date=price_date, pe=pe,
            book_value_per_share=bvps, bvps_source=bvps_source if bvps is not None else None,
            pb=pb, retrieved_at=now,
        )
        if existing:
            for k, v in fields.items():
                setattr(existing, k, v)
        else:
            db.add(ValuationHistory(id=str(uuid.uuid4()), company_id=company_id, period_end=period_end, **fields))
        stored += 1

    logger.info("valuation_history_client: ingested", symbol=symbol, periods_stored=stored,
                screener_years=len(screener_data), yfinance_years=len(yfinance_data), price_points=len(prices))
    return {"periods_stored": stored, "screener_years": len(screener_data), "yfinance_years": len(yfinance_data)}
