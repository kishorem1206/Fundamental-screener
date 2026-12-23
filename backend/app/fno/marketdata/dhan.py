"""Dhan market data, used when Kite is unavailable. Reads option chains; cannot trade."""
from __future__ import annotations

import csv
import io
import json
import threading
from collections.abc import Callable
from datetime import date, datetime, time, timedelta
from pathlib import Path

from ..analysis.pricing import IST, MARKET_CLOSE, MARKET_OPEN
from .http import Response, Throttle, fetch
from .models import INDICES, ChainSnapshot, DataUnavailable, Future, Login, OptionQuote, Underlying

API = "https://api.dhan.co/v2"
INSTRUMENTS = "https://images.dhan.co/api-data/api-scrip-master-detailed.csv"
ALLOWED_PATHS = ("/optionchain", "/optionchain/expirylist")
# Index ids for the option-chain endpoint, from Dhan's instrument file (INSTRUMENT = INDEX).
INDEX_IDS = {"NIFTY": 13, "BANKNIFTY": 25, "SENSEX": 51}
LOGIN_CODES = {"807", "808", "809", "810", "DH-901"}
SUBSCRIPTION_CODES = {"806", "DH-902"}
BUSY_CODES = {"805", "DH-904"}


def session_time(now: datetime) -> datetime:
    """`now` during market hours, otherwise the last weekday close.

    Dhan's chain has no timestamp of its own, so after-hours prices would otherwise be
    valued as if hours of decay had already happened.
    """
    if now.weekday() < 5 and MARKET_OPEN <= now.time():
        return min(now, datetime.combine(now.date(), MARKET_CLOSE, IST))
    day = now.date() - timedelta(days=1)
    while day.weekday() >= 5:
        day -= timedelta(days=1)
    return datetime.combine(day, time(15, 30), IST)


class DhanData:
    name = "Dhan"
    has_futures = False  # its feed is the option chain only

    def __init__(self, login: Callable[[], Login], cache_dir: Path,
                 http: Callable[..., Response] = fetch, clock: Callable[[], datetime] | None = None,
                 throttle: Throttle | None = None) -> None:
        self._login, self.cache_dir = login, cache_dir
        self._refused: tuple[str, str] | None = None  # the token Dhan turned down, and why
        self._http, self._now = http, clock or (lambda: datetime.now(IST))
        self._throttle = throttle or Throttle(3.0)  # one unique chain request per 3 seconds
        self._index: tuple[date, dict] | None = None
        self._expiries: dict[str, tuple[date, list[date]]] = {}
        self._lock = threading.Lock()

    @property
    def configured(self) -> bool:
        return self._login().configured

    @property
    def problem(self) -> str | None:
        """Why the saved token gives no prices, or None while it does."""
        login = self._login()
        return login.problem or (self._refused[1] if self._refused and self._refused[0] == login.token else None)

    @property
    def gives_prices(self) -> bool:
        """A saved token that Dhan has not turned down. Its session or data plan ending shows on the first call."""
        return self._login().token is not None and self.problem is None

    def _post(self, path: str, payload: dict) -> dict:
        if path not in ALLOWED_PATHS:
            raise ValueError(f"{path} is not a market-data endpoint")
        login = self._login()
        if not login.token:
            raise DataUnavailable("No Dhan token is saved.")
        headers = {"access-token": login.token, "client-id": login.key,
                   "Content-Type": "application/json", "Accept": "application/json"}
        self._throttle.wait()
        try:
            r = self._http("POST", API + path, headers, json.dumps(payload).encode())
        except OSError as e:
            raise DataUnavailable(f"Dhan could not be reached ({e}).") from e
        body = r.json()
        if r.status == 200 and body.get("status") == "success":
            return body
        code = str(body.get("errorCode") or next(iter(body.get("data") or {}), "") or r.status)
        if code in LOGIN_CODES or r.status == 401:
            self._refused = login.token, "The Dhan access token is invalid or has expired."
            raise DataUnavailable(self._refused[1])
        if code in SUBSCRIPTION_CODES:
            self._refused = login.token, "This Dhan account does not have the Data API subscription."
            raise DataUnavailable(self._refused[1])
        if code in BUSY_CODES or r.status == 429:
            raise DataUnavailable("Dhan is limiting requests. It will retry shortly.")
        raise DataUnavailable(f"Dhan returned an error: {body.get('errorMessage') or code}")

    def _book(self) -> dict:
        """{underlying: {"id": int, "segment": str, "lots": {expiry: lot size}}} for today."""
        today = self._now().date()
        with self._lock:
            if self._index and self._index[0] == today:
                return self._index[1]
            path = self.cache_dir / f"dhan_options_{today}.json"
            if path.exists():
                book = json.loads(path.read_text())
            else:
                try:
                    r = self._http("GET", INSTRUMENTS, {}, None, 120)
                except OSError as e:
                    raise DataUnavailable(f"Dhan's instrument list could not be downloaded ({e}).") from e
                if r.status != 200:
                    raise DataUnavailable("Dhan's instrument list could not be downloaded.")
                book = {}
                for row in csv.DictReader(io.StringIO(r.body.decode("utf-8", "replace"))):
                    symbol = row["UNDERLYING_SYMBOL"]
                    if row["INSTRUMENT"] == "OPTIDX" and symbol in INDEX_IDS:
                        entry = book.setdefault(symbol, {"id": INDEX_IDS[symbol], "segment": "IDX_I", "lots": {}})
                    elif row["INSTRUMENT"] == "OPTSTK" and row["EXCH_ID"] == "NSE":
                        entry = book.setdefault(
                            symbol, {"id": int(row["UNDERLYING_SECURITY_ID"]), "segment": "NSE_EQ", "lots": {}})
                    else:
                        continue
                    entry["lots"][row["SM_EXPIRY_DATE"][:10]] = int(float(row["LOT_SIZE"]))
                if not book:
                    raise DataUnavailable("Dhan's instrument list was not in the expected format.")
                self.cache_dir.mkdir(parents=True, exist_ok=True)
                for old in self.cache_dir.glob("dhan_options_*.json"):
                    old.unlink()
                path.write_text(json.dumps(book))
            self._index = (today, book)
            return book

    def _entry(self, symbol: str) -> dict:
        entry = self._book().get(symbol)
        if not entry:
            raise DataUnavailable(f"Dhan lists no options for {symbol}.")
        return entry

    def underlyings(self) -> list[Underlying]:
        stocks = sorted(s for s in self._book() if s not in INDICES)
        return [Underlying(s, "index") for s in INDICES] + [Underlying(s, "stock") for s in stocks]

    def expiries(self, symbol: str) -> list[date]:
        today = self._now().date()
        held = self._expiries.get(symbol)
        if held and held[0] == today:
            return held[1]
        e = self._entry(symbol)
        body = self._post("/optionchain/expirylist", {"UnderlyingScrip": e["id"], "UnderlyingSeg": e["segment"]})
        found = sorted(date.fromisoformat(d) for d in body.get("data") or [])
        found = [d for d in found if d >= today]
        if not found:
            raise DataUnavailable(f"Dhan lists no expiries for {symbol}.")
        self._expiries[symbol] = (today, found)
        return found

    def futures(self, symbol: str) -> list[Future]:
        raise DataUnavailable("Dhan's option-chain feed does not include futures prices.")

    def chain(self, symbol: str, expiry: date) -> ChainSnapshot:
        e = self._entry(symbol)
        lot = e["lots"].get(str(expiry))
        if not lot:
            raise DataUnavailable(f"Dhan has no lot size for {symbol} expiring {expiry}.")
        data = self._post("/optionchain", {"UnderlyingScrip": e["id"], "UnderlyingSeg": e["segment"],
                                           "Expiry": str(expiry)}).get("data") or {}
        spot = data.get("last_price")
        quotes = []
        for strike, sides in (data.get("oc") or {}).items():
            for key, right in (("ce", "CE"), ("pe", "PE")):
                q = sides.get(key)
                if not q:
                    continue
                k = float(strike)
                quotes.append(OptionQuote(
                    symbol=f"{symbol} {expiry:%d%b%y} {k:g} {right}".upper(), strike=k, right=right, lot_size=lot,
                    ltp=q.get("last_price") or None, bid=q.get("top_bid_price") or None,
                    ask=q.get("top_ask_price") or None, volume=int(q.get("volume") or 0), oi=int(q.get("oi") or 0),
                    prev_close=q.get("previous_close_price") or None,
                    prev_oi=int(q["previous_oi"]) if q.get("previous_oi") is not None else None))
        if not spot or not quotes:
            raise DataUnavailable(f"Dhan has no option chain for {symbol} expiring {expiry}.")
        return ChainSnapshot(
            underlying=symbol, source=self.name, live=True, captured_at=session_time(self._now()),
            expiry=expiry, expiries=tuple(self.expiries(symbol)), spot=spot, prev_close=None,
            quotes=tuple(quotes))
