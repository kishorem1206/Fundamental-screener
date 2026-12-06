"""Market watch: a quick look at markets the macro tiles leave out (the earlier Zerodha dashboard's
Market Watch page). World indices, GIFT Nifty, the rupee against the main currencies, commodities,
and the US-listed shares (ADRs) of Indian companies with their rupee value. Context only.

  GIFT Nifty    NSE's market status (the NSE IX Nifty future, with its time)
  everything else  Yahoo Finance: the last two daily closes (the latest may be today's, still trading)
Kept a minute in Redis, so many viewers make one call.
"""
from __future__ import annotations

from datetime import datetime, timezone

from app.infrastructure.redis.client import cache_get_json, cache_set_json
from app.logger import logger

GROUPS: list[tuple[str, list[tuple[str, str]]]] = [
    ("India", [("^NSEI", "Nifty 50"), ("^BSESN", "Sensex"), ("^NSEBANK", "Nifty Bank"), ("^INDIAVIX", "India VIX")]),
    ("World", [("^GSPC", "S&P 500"), ("^IXIC", "Nasdaq"), ("^DJI", "Dow Jones"), ("^FTSE", "FTSE 100"), ("^GDAXI", "DAX"), ("^N225", "Nikkei 225"),
               ("^HSI", "Hang Seng"), ("000001.SS", "Shanghai")]),
    ("Currencies", [("USDINR=X", "USD / INR"), ("EURINR=X", "EUR / INR"), ("GBPINR=X", "GBP / INR"), ("JPYINR=X", "JPY / INR")]),
    ("Commodities", [("GC=F", "Gold ($/oz)"), ("SI=F", "Silver ($/oz)"), ("BZ=F", "Brent ($/bbl)"), ("CL=F", "WTI crude ($/bbl)")]),
    ("Indian ADRs", [("INFY", "Infosys"), ("WIT", "Wipro"), ("HDB", "HDFC Bank"), ("IBN", "ICICI Bank"), ("RDY", "Dr Reddy's"), ("MMYT", "MakeMyTrip"), ("SIFY", "Sify")]),
]
_KEY = "macro:watch:v1"


def daily_quotes(tickers: list[str]) -> dict[str, dict]:
    """Last two daily closes per Yahoo ticker (the latest may be today's, still trading). Missing tickers are left out."""
    import yfinance as yf

    frame = yf.download(tickers, period="7d", interval="1d", auto_adjust=False, group_by="ticker", progress=False, threads=False)
    out = {}
    for t in tickers:
        try:
            col = frame[t]["Close"] if t in frame.columns.get_level_values(0) else frame["Close"] if len(tickers) == 1 else None
        except (KeyError, TypeError):
            col = None
        if col is None:
            continue
        closes = (col.iloc[:, 0] if hasattr(col, "columns") else col).dropna()
        if len(closes) >= 1:
            last = float(closes.iloc[-1])
            prev = float(closes.iloc[-2]) if len(closes) > 1 else None
            out[t] = {"value": last, "previous": prev, "change_pct": (last / prev - 1) * 100 if prev else None, "as_of": closes.index[-1].date().isoformat()}
    return out


def _gift_nifty() -> dict | None:
    from app.ingestion.nse_filings import NseFilings

    g = (NseFilings(pace=0.3)._json("marketStatus") or {}).get("giftnifty") or {}
    if not g.get("LASTPRICE"):
        return None
    return {"symbol": "GIFT", "label": "GIFT Nifty", "value": float(g["LASTPRICE"]), "change_pct": float(g.get("PERCHANGE") or 0),
            "as_of": g.get("TIMESTMP"), "note": f"NSE IX Nifty future, expiry {g.get('EXPIRYDATE')}"}


def watch() -> dict:
    hit = cache_get_json(_KEY)
    if hit:
        return hit
    tickers = [t for _, rows in GROUPS for t, _ in rows]
    try:
        quotes = daily_quotes(tickers)
    except Exception as exc:  # noqa: BLE001 — an empty watch is better than a failed page
        logger.warning("market watch: yahoo failed", error=str(exc))
        quotes = {}
    try:
        gift = _gift_nifty()
    except Exception as exc:  # noqa: BLE001
        logger.warning("market watch: NSE gift nifty failed", error=str(exc))
        gift = None
    usd_inr = (quotes.get("USDINR=X") or {}).get("value")
    groups = []
    for name, rows in GROUPS:
        items = []
        for t, label in rows:
            q = quotes.get(t)
            if not q:
                continue
            item = {"symbol": t, "label": label, **q}
            if name == "Indian ADRs" and usd_inr:
                item["inr_value"] = q["value"] * usd_inr
            items.append(item)
        if name == "India" and gift:
            items.insert(1, gift)
        groups.append({"group": name, "items": items})
    out = {"groups": groups, "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "source": "Yahoo Finance (latest daily close, today's while trading); GIFT Nifty from NSE"}
    cache_set_json(_KEY, out, 60)
    return out
