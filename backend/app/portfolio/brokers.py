"""Holdings from broker APIs other than Kite — read only.

Each broker is called with the person's own access token, kept sealed in their
Broker settings (pf_connections; never sent back to the browser, never logged).
Only the holdings endpoint is called; nothing here can place, modify or cancel an order.

    Dhan                 GET https://api.dhan.co/v2/holdings
                         header access-token; fields exchange, tradingSymbol,
                         securityId, isin, totalQty, dpQty, t1Qty,
                         availableQty, collateralQty, avgCostPrice (no price)
    Upstox               GET https://api.upstox.com/v2/portfolio/long-term-holdings
                         Authorization: Bearer; {"status", "data": [{isin,
                         company_name, trading_symbol | tradingsymbol,
                         quantity, t1_quantity, average_price, last_price,
                         close_price, …}]}
    Groww                GET https://api.groww.in/v1/holdings/user
                         Authorization: Bearer, X-API-VERSION: 1.0;
                         {"status", "payload": {"holdings": [{isin,
                         trading_symbol, quantity, average_price, …}]}}
                         (no price); Groww's trade API is a paid subscription

A holding with no price from the broker is valued at the stock's latest
close in the app's price store, or a fund's AMFI NAV (importers._row).
Every row is returned in one shape: symbol, isin, name, qty, avg, last, raw.

Trade history (the trade analytics' first source; read only):
    Dhan    GET https://api.dhan.co/v2/trades/{from}/{to}/{page}: any date range,
            pages from 0, a bare list (an empty page ends it); exchangeTradeId,
            transactionType, tradingSymbol, isin, tradedQuantity, tradedPrice,
            exchangeTime, exchangeSegment, instrument
    Upstox  GET https://api.upstox.com/v2/charges/historical-trades: the last three
            financial years only, pages from 1, up to 5000 a page; trade_id,
            trade_date, transaction_type, symbol, isin, quantity, price, exchange
    Groww   no history endpoint (its order list covers the day only)
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

import httpx

BROKERS = {
    "DHAN": {"label": "Dhan", "help": "Dhan web → My Profile → Access DhanHQ APIs → generate an access token. Holdings and your whole trade history."},
    "UPSTOX": {"label": "Upstox", "help": "Upstox developer apps → your app's access token (valid for the day). Holdings and three financial years of trades."},
    "GROWW": {"label": "Groww", "help": "Groww → Trading APIs → generate an access token (a paid Groww subscription). Holdings only: Groww's API has no trade history."},
}


class BrokerError(Exception):
    pass


def _num(v):
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def parse_dhan(data) -> list[dict]:
    rows = data if isinstance(data, list) else (data or {}).get("data") or []
    out = []
    for h in rows:
        qty = _num(h.get("totalQty"))
        if qty is None:
            qty = (_num(h.get("dpQty")) or 0) + (_num(h.get("t1Qty")) or 0)
        out.append({"symbol": h.get("tradingSymbol"), "isin": h.get("isin"), "name": h.get("tradingSymbol"), "qty": qty,
                    "avg": _num(h.get("avgCostPrice")), "last": _num(h.get("lastTradedPrice") or h.get("ltp")), "raw": h})
    return out


def parse_upstox(data) -> list[dict]:
    if isinstance(data, dict) and data.get("status") not in (None, "success"):
        raise BrokerError(f"Upstox answered {data.get('status')}: {data.get('errors') or data.get('message')}")
    rows = (data or {}).get("data") or [] if isinstance(data, dict) else data or []
    out = []
    for h in rows:
        qty = (_num(h.get("quantity")) or 0) + (_num(h.get("t1_quantity")) or 0)
        out.append({"symbol": h.get("trading_symbol") or h.get("tradingsymbol"), "isin": h.get("isin"),
                    "name": h.get("company_name") or h.get("trading_symbol") or h.get("tradingsymbol"), "qty": qty,
                    "avg": _num(h.get("average_price")), "last": _num(h.get("last_price")) or _num(h.get("close_price")), "raw": h})
    return out


def parse_groww(data) -> list[dict]:
    if isinstance(data, dict) and data.get("status") not in (None, "SUCCESS"):
        raise BrokerError(f"Groww answered {data.get('status')}: {data.get('error') or data.get('message')}")
    rows = ((data or {}).get("payload") or {}).get("holdings") or [] if isinstance(data, dict) else []
    return [{"symbol": h.get("trading_symbol"), "isin": h.get("isin"), "name": h.get("trading_symbol"),
             "qty": _num(h.get("quantity")), "avg": _num(h.get("average_price")), "last": None, "raw": h} for h in rows]


def _get(url: str, headers: dict) -> object:
    try:
        r = httpx.get(url, headers={"Accept": "application/json", **headers}, timeout=30)
    except httpx.HTTPError as exc:
        raise BrokerError(f"could not reach {url.split('/')[2]}: {exc}") from exc
    if r.status_code in (401, 403):
        raise BrokerError("the access token was refused (expired or wrong); generate a new one and save it in Broker settings")
    if r.status_code >= 400 and "no holding" in r.text.lower():  # Dhan answers an empty account with an error
        return []
    if r.status_code >= 400:
        raise BrokerError(f"{url.split('/')[2]} answered HTTP {r.status_code}: {r.text[:200]}")
    return r.json()


def fetch(broker: str, token: str | None) -> list[dict]:
    broker = broker.upper()
    if broker not in BROKERS:
        raise BrokerError(f"unknown broker '{broker}'; one of {', '.join(BROKERS)}")
    if not token:
        raise BrokerError(f"no {BROKERS[broker]['label']} access token saved in Broker settings")
    if broker == "DHAN":
        return parse_dhan(_get("https://api.dhan.co/v2/holdings", {"access-token": token, "Content-Type": "application/json"}))
    if broker == "UPSTOX":
        return parse_upstox(_get("https://api.upstox.com/v2/portfolio/long-term-holdings", {"Authorization": f"Bearer {token}"}))
    return parse_groww(_get("https://api.groww.in/v1/holdings/user", {"Authorization": f"Bearer {token}", "X-API-VERSION": "1.0"}))


# ── Trade history ─────────────────────────────────────────────────────────────

HISTORY = ("DHAN", "UPSTOX")
_DHAN_WINDOW = 90          # days a request covers
_DHAN_YEARS = 8            # how far back the first import looks when it finds nothing
_DHAN_QUIET = 4            # empty windows in a row, after the first trade found, that end the search


def _num0(v) -> float:
    return _num(v) or 0.0


def parse_dhan_trades(rows: list[dict]) -> list[dict]:
    out = []
    for t in rows or []:
        if t.get("instrument") not in (None, "EQUITY") or str(t.get("exchangeSegment", "")).upper() not in ("NSE_EQ", "BSE_EQ"):
            continue
        when = next((str(t[k]) for k in ("exchangeTime", "updateTime", "createTime") if t.get(k) and str(t[k]).upper() != "NA"), None)
        if not when or t.get("transactionType") not in ("BUY", "SELL"):
            continue
        at = datetime.fromisoformat(when.replace(" ", "T"))
        out.append({"symbol": str(t.get("tradingSymbol") or t.get("customSymbol") or "").upper(), "isin": t.get("isin"),
                    "exchange": str(t["exchangeSegment"]).split("_")[0], "segment": "EQ", "series": None, "trade_date": at.date(),
                    "trade_type": t["transactionType"], "quantity": _num0(t.get("tradedQuantity")), "price": _num0(t.get("tradedPrice")),
                    "trade_id": str(t["exchangeTradeId"]) if t.get("exchangeTradeId") else None,
                    "order_id": str(t.get("exchangeOrderId") or t.get("orderId") or "") or None, "executed_at": None})
    return [t for t in out if t["symbol"] and t["quantity"] and t["price"]]


def parse_upstox_trades(rows: list[dict]) -> list[dict]:
    out = []
    for t in rows or []:
        if t.get("transaction_type") not in ("BUY", "SELL") or not t.get("trade_date"):
            continue
        out.append({"symbol": str(t.get("symbol") or t.get("scrip_name") or "").upper(), "isin": t.get("isin"),
                    "exchange": t.get("exchange"), "segment": "EQ", "series": None, "trade_date": date.fromisoformat(str(t["trade_date"])[:10]),
                    "trade_type": t["transaction_type"], "quantity": _num0(t.get("quantity")), "price": _num0(t.get("price")),
                    "trade_id": str(t["trade_id"]) if t.get("trade_id") else None, "order_id": None, "executed_at": None})
    return [t for t in out if t["symbol"] and t["quantity"] and t["price"]]


def _financial_year_start(d: date) -> date:
    return date(d.year if d.month >= 4 else d.year - 1, 4, 1)


def fetch_trades(broker: str, token: str | None, since: date | None = None, today: date | None = None) -> list[dict]:
    """Executed equity trades from `since` (None: as far back as the broker keeps them) to today."""
    broker = broker.upper()
    if broker not in HISTORY:
        raise BrokerError(f"{BROKERS.get(broker, {}).get('label', broker)} gives no trade history through its API")
    if not token:
        raise BrokerError(f"no {BROKERS[broker]['label']} access token saved in Broker settings")
    today = today or date.today()
    if broker == "UPSTOX":
        floor = date(_financial_year_start(today).year - 3, 4, 1)   # this year and the three before
        start, out = max(since or floor, floor), []
        while start <= today:
            end = min(date(_financial_year_start(start).year + 1, 3, 31), today)
            page = 1
            while True:
                data = _get("https://api.upstox.com/v2/charges/historical-trades?" + str(httpx.QueryParams(
                    {"segment": "EQ", "start_date": start.isoformat(), "end_date": end.isoformat(), "page_number": page, "page_size": 5000})),
                    {"Authorization": f"Bearer {token}"})
                if isinstance(data, dict) and data.get("status") not in (None, "success"):
                    raise BrokerError(f"Upstox answered {data.get('status')}: {data.get('errors')}")
                out += parse_upstox_trades((data or {}).get("data") or [])
                meta = ((data or {}).get("meta_data") or (data or {}).get("metadata") or {}).get("page") or {}
                if page >= int(meta.get("total_pages") or 1):
                    break
                page += 1
            start = end + timedelta(days=1)
        return out
    headers = {"access-token": token, "Content-Type": "application/json"}
    out, end, quiet, found = [], today, 0, False
    oldest = since or today.replace(year=today.year - _DHAN_YEARS)
    while end >= oldest:
        start = max(end - timedelta(days=_DHAN_WINDOW - 1), oldest)
        got = []
        for page in range(0, 200):
            rows = _get(f"https://api.dhan.co/v2/trades/{start.isoformat()}/{end.isoformat()}/{page}", headers)
            if not rows:
                break
            got += rows if isinstance(rows, list) else []
        out += parse_dhan_trades(got)
        found = found or bool(got)
        quiet = 0 if got else quiet + 1
        if found and quiet >= _DHAN_QUIET and since is None:
            break
        end = start - timedelta(days=1)
    return out
