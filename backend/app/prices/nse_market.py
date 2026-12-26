"""A stock's market figures as NSE publishes them (the user's rule, 15 Nov 2026: NSE is the source for every
value it publishes).

NSE's quote (`GetQuoteApi … getSymbolData`, the same feed the deep report reads) gives, for the last session:
last price, previous close, change, 52-week high and low with dates, issued shares, total and free-float
market cap, the stock's P/E and its sector index P/E, delivery % and volatility.

The app's P/E is Screener's, not NSE's (user, 23 Dec 2026; fundamental/calculations/screener_pe.py): NSE divides by
the whole group's profit. NSE's stays in the quote for a company Screener has no page for.

  * `quote(symbol)` — one stock, normalised; used when a full analysis starts.
  * `refresh_shares(db)` — every active stock's issued shares and market cap (weekly; ~0.3 s a stock).
  * `refresh_market_caps(db)` — nightly: NSE's last close × stored issued shares, read again for a stock that has just
    split or given a bonus.
  * `apply_to_market(market, q)` — puts NSE's figures into an analysis's `financial_data["market"]`;
    ratios built on Yahoo's market cap are restated on NSE's (Yahoo still supplies the balance-sheet
    and earnings bases NSE doesn't publish).
"""
from __future__ import annotations

import json
from datetime import date, datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.infrastructure.database.models import Stock
from app.jobs import progress
from app.logger import logger


def _num(v) -> float | None:
    try:
        f = float(str(v).replace(",", "").strip())
    except (TypeError, ValueError):
        return None
    return f if f == f else None


def _day(v) -> str | None:
    try:
        return datetime.strptime(str(v)[:11], "%d-%b-%Y").date().isoformat()
    except (TypeError, ValueError):
        return None


def quote(symbol: str, series: str = "EQ", client=None) -> dict | None:
    """NSE's quote for one stock, or None when NSE has none (tries the SME series too)."""
    from app.ingestion.nse_filings import NseFilings

    n = client or NseFilings(pace=0.3)
    for s in (series, "BE", "SM", "ST"):
        try:
            raw = n.fetch(n.symbol_data_url(symbol, s), timeout=45)
            entry = (json.loads(raw).get("equityResponse") or [None])[0] or {}
        except Exception as exc:  # noqa: BLE001
            logger.warning("nse market: quote failed", symbol=symbol, series=s, error=str(exc))
            continue
        meta, trade, price, sec = (entry.get(k) or {} for k in ("metaData", "tradeInfo", "priceInfo", "secInfo"))
        last = _num(trade.get("lastPrice")) or _num(meta.get("closePrice"))
        if not last:
            continue
        prev = _num(meta.get("previousClose"))
        return {
            "symbol": symbol, "series": s, "as_of": entry.get("lastUpdateTime"),
            "last_price": last, "close_price": _num(meta.get("closePrice")), "previous_close": prev, "change_pct": _num(meta.get("pChange")),
            "open": _num(meta.get("open")), "high": _num(meta.get("dayHigh")), "low": _num(meta.get("dayLow")),
            "week52_high": _num(price.get("yearHigh")), "week52_high_date": _day(price.get("yearHightDt")),
            "week52_low": _num(price.get("yearLow")), "week52_low_date": _day(price.get("yearLowDt")),
            "issued_shares": _num(trade.get("issuedSize")), "market_cap": _num(trade.get("totalMarketCap")),
            "free_float_market_cap": _num(trade.get("ffmc")), "pe": _num(sec.get("pdSymbolPe")),
            "sector_index": (sec.get("pdSectorInd") or "").strip() or None, "sector_pe": _num(sec.get("pdSectorPe")),
            "delivery_pct": _num(trade.get("deliveryToTradedQuantity")), "annual_volatility": _num(price.get("cmAnnualVolatility")),
            "face_value": _num(trade.get("faceValue")), "basic_industry": sec.get("basicIndustry"), "macro_sector": sec.get("macro"), "sector": sec.get("sector"),
            "industry": sec.get("industryInfo"), "source": "NSE",
        }
    return None


def apply_to_market(market: dict, q: dict) -> dict:
    """`financial_data["market"]` with NSE's price, market cap and 52-week range. NSE's P/E goes in too, until Screener's
    replaces it (screener_pe.apply_to_metrics). Ratios whose numerator is Yahoo's market cap (EV, P/B, P/S) are restated on
    NSE's; Screener's balance sheet then replaces them (screener_statements.market_ratios)."""
    out = dict(market or {})
    old_mc = _num(out.get("market_cap"))
    new_mc = q.get("market_cap") or (q["last_price"] * q["issued_shares"] if q.get("issued_shares") else None)
    if new_mc:
        if old_mc and old_mc > 0:
            ratio = new_mc / old_mc
            for k in ("price_to_book", "price_to_sales"):
                if _num(out.get(k)) is not None:
                    out[k] = _num(out[k]) * ratio
            ev = _num(out.get("enterprise_value"))
            if ev is not None:
                new_ev = ev - old_mc + new_mc
                for k in ("ev_to_ebitda", "ev_to_revenue"):
                    if _num(out.get(k)) is not None and ev:
                        out[k] = _num(out[k]) * new_ev / ev
                out["enterprise_value"] = new_ev
        out["market_cap"] = new_mc
    out["current_price"] = q["last_price"]
    out.pop("beta", None)   # Yahoo's; the report's beta is computed from NSE prices (research_context._beta)
    if q.get("pe"):
        out["trailing_pe"] = q["pe"]
    if q.get("week52_high"):
        out["week52_high"], out["week52_low"] = q["week52_high"], q["week52_low"]
    if q.get("issued_shares"):
        out["shares_outstanding"] = q["issued_shares"]
    out["nse"] = {k: q.get(k) for k in ("as_of", "previous_close", "change_pct", "week52_high_date", "week52_low_date", "free_float_market_cap",
                                         "sector_index", "sector_pe", "delivery_pct", "annual_volatility")}
    out["sources"] = {**(out.get("sources") or {}), **{k: "NSE" for k in ("current_price", "market_cap", "trailing_pe", "week52_high",
                                                                            "week52_low", "shares_outstanding")}}
    return out


def refresh_shares(db: Session, stocks: list[Stock] | None = None) -> dict:
    """Issued shares and market cap for every active stock, from NSE's quote."""
    from app.ingestion.nse_filings import NseFilings

    stocks = stocks or db.query(Stock).filter(Stock.is_active.is_(True)).all()
    n, done, missing = NseFilings(pace=0.3), 0, []
    for s in progress.each(stocks):
        q = quote(s.symbol, client=n)
        if not q or not q.get("issued_shares"):
            missing.append(s.symbol)
            continue
        db.execute(text("update stocks set shares_outstanding = :sh, shares_as_of = :d, market_cap = coalesce(:mc, market_cap), updated_at = now() "
                        "where id = :id"), {"sh": q["issued_shares"], "d": date.today(), "mc": q.get("market_cap"), "id": s.id})
        done += 1
        if done % 100 == 0:
            db.commit()
    db.commit()
    return {"updated": done, "no_quote": len(missing), "no_quote_symbols": missing[:40]}


def _split_since_shares_were_read(db: Session) -> list[Stock]:
    """Stocks with a split or bonus that took effect after their issued-share count was read, up to the last price day."""
    ids = [r[0] for r in db.execute(text(
        "select distinct s.id from stocks s join nse_corporate_actions a on a.stock_id = s.id "
        "where s.is_active and s.shares_as_of is not null and a.action_type in ('SPLIT', 'BONUS') and a.ex_date > s.shares_as_of "
        "and a.ex_date <= (select max(bar_date) from nse_bhavcopy_daily)"))]
    return db.query(Stock).filter(Stock.id.in_(ids)).all() if ids else []


def refresh_market_caps(db: Session) -> int:
    """Market cap = NSE's last close (raw, from its daily file) × issued shares. Nightly, after the prices.

    A split or bonus divides the price from its first day, while the share count on file is weeks old: Bosch's 20-for-1
    (split and bonus, 23 Dec 2026) would have cut its market cap, and with it its P/E, to a twentieth. NSE's quote has the
    new count from the ex-date, so those few stocks are read again first."""
    split = _split_since_shares_were_read(db)
    if split:
        done = refresh_shares(db, split)
        logger.info("nse market: issued shares read again after a split or bonus", stocks=[s.symbol for s in split], **{k: done[k] for k in ("updated", "no_quote")})
    res = db.execute(text(
        "update stocks s set market_cap = b.close * s.shares_outstanding, updated_at = now() from ("
        "  select distinct on (stock_id) stock_id, close from nse_bhavcopy_daily where stock_id is not null"
        "  order by stock_id, bar_date desc, case series when 'EQ' then 0 when 'BE' then 1 else 2 end) b "
        "where b.stock_id = s.id and s.shares_outstanding is not null"))
    db.commit()
    return res.rowcount or 0
