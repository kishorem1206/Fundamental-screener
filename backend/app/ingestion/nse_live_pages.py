"""W12: NSE pages read live when the user opens them, never stored: the option chain (option-chain-v3), the ETF list
and the bonds traded on the cash market. Kept in memory for a short time so reopening a page does not re-ask NSE.
If NSE cannot be read, callers get an error to show; nothing falls back to another source."""
from __future__ import annotations

import threading
import time

import requests

API = "https://www.nseindia.com/api"
_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.3",
    "Accept": "application/json, text/plain, */*", "Accept-Language": "en-US,en;q=0.9",
}
_lock = threading.Lock()
_session: requests.Session | None = None
_session_at = 0.0
_cache: dict[str, tuple[float, object]] = {}
INDEX_CODES = {"Nifty 50": "NIFTY", "Nifty Bank": "BANKNIFTY", "Nifty Financial Services": "FINNIFTY", "Nifty Midcap Select": "MIDCPNIFTY",
               "Nifty Next 50": "NIFTYNXT50"}


class NseUnavailable(Exception):
    pass


def _get(path: str, params: dict | None = None, ttl: float = 60.0, page: str = "https://www.nseindia.com/option-chain"):
    global _session, _session_at
    key = path + repr(sorted((params or {}).items()))
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < ttl:
        return hit[1]
    with _lock:
        if _session is None or time.monotonic() - _session_at > 600:
            s = requests.Session()
            s.headers.update(_HEADERS)
            try:
                s.get(page, timeout=15)
            except requests.RequestException as exc:
                raise NseUnavailable(f"NSE's website could not be reached: {exc}") from None
            _session, _session_at = s, time.monotonic()
        s = _session
    try:
        r = s.get(f"{API}/{path}", params=params, timeout=20)
        r.raise_for_status()
        data = r.json()
    except (requests.RequestException, ValueError) as exc:
        _session = None
        raise NseUnavailable(f"NSE's {path} could not be read: {str(exc)[:120]}") from None
    _cache[key] = (time.monotonic(), data)
    return data


def underlying(stock) -> tuple[str, str] | None:
    """(type, NSE symbol) for the option chain: Equity for stocks, Indices for the index derivatives."""
    if stock.id.startswith("NSE:"):
        return "Equity", stock.id[4:]
    code = INDEX_CODES.get(stock.id.removeprefix("IDX:"))
    return ("Indices", code) if code else None


def _leg(x: dict | None) -> dict | None:
    if not x or not (x.get("openInterest") or x.get("lastPrice") or x.get("totalTradedVolume")):
        return None
    return {"oi": x.get("openInterest") or 0, "chg_oi": x.get("changeinOpenInterest") or 0, "volume": x.get("totalTradedVolume") or 0,
            "iv": x.get("impliedVolatility") or None, "ltp": x.get("lastPrice") or None, "chg": x.get("change") or 0,
            "bid": x.get("buyPrice1") or None, "ask": x.get("sellPrice1") or None}


def option_chain(stock, expiry: str | None = None) -> dict:
    u = underlying(stock)
    if u is None:
        raise ValueError("no options on NSE for this symbol")
    kind, sym = u
    info = _get("option-chain-contract-info", {"symbol": sym}, ttl=600)
    expiries = info.get("expiryDates") or []
    if not expiries:
        raise ValueError(f"{sym} has no listed options (not in NSE's F&O list)")
    exp = expiry if expiry in expiries else expiries[0]
    d = _get("option-chain-v3", {"type": kind, "symbol": sym, "expiry": exp})
    rec = d.get("records") or {}
    rows = []
    for r in rec.get("data") or []:
        ce, pe = _leg(r.get("CE")), _leg(r.get("PE"))
        if ce or pe:
            rows.append({"strike": float(r.get("strikePrice")), "ce": ce, "pe": pe})
    rows.sort(key=lambda x: x["strike"])
    spot = rec.get("underlyingValue")
    toi_c = sum((x["ce"] or {}).get("oi", 0) for x in rows)
    toi_p = sum((x["pe"] or {}).get("oi", 0) for x in rows)
    pain = None
    if rows:                          # the strike where option writers would pay out least at expiry
        def payout(k):
            return sum(((x["ce"] or {}).get("oi", 0)) * max(0, k - x["strike"]) + ((x["pe"] or {}).get("oi", 0)) * max(0, x["strike"] - k) for x in rows)
        pain = min((x["strike"] for x in rows), key=payout)
    atm = min(rows, key=lambda x: abs(x["strike"] - spot))["strike"] if rows and spot else None
    return {"symbol": sym, "type": kind, "expiry": exp, "expiries": expiries, "timestamp": rec.get("timestamp"), "spot": spot, "atm": atm,
            "rows": rows, "pcr": round(toi_p / toi_c, 3) if toi_c else None, "max_pain": pain, "call_oi": toi_c, "put_oi": toi_p,
            "source": "NSE option chain (read now, not stored)", "lot_note": "OI and volume in contracts as NSE reports them."}


def etfs() -> list[dict]:
    d = _get("etf", None, ttl=900, page="https://www.nseindia.com/market-data/exchange-traded-funds-etf")
    return d.get("data") or []


def bonds() -> list[dict]:
    d = _get("liveBonds-traded-on-cm", {"type": "bonds"}, ttl=900, page="https://www.nseindia.com/market-data/bonds-traded-in-capital-market")
    return d.get("data") or []
