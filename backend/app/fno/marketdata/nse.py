"""Live prices from NSE's own website: the option chain, futures, the index and India VIX. Free, and needs no login.

NSE's official MCP servers cover shares and indices only (checked 23 Dec 2026), so this reads the pages behind
nseindia.com/option-chain, through the same reader as the chart's option chain (app/ingestion/nse_live_pages.py).
SENSEX options trade on BSE and are not here. NSE counts open interest and volume in contracts; everything else in this
package counts shares, so they are multiplied by the lot.
"""
from __future__ import annotations

import time as clock_time
from collections.abc import Callable
from datetime import date, datetime

from app.ingestion import nse_live_pages

from ..analysis.pricing import IST, MARKET_CLOSE, MARKET_OPEN
from .eod import EodStore
from .models import INDICES, ChainSnapshot, DataUnavailable, Future, OptionQuote, Underlying

KEEP = 20.0  # seconds one answer of NSE serves every page and tab
GIVE_UP, TRY_AGAIN = 180.0, 60.0  # after three minutes without an answer closing prices stand in, and NSE is tried each minute
NOTHING_YET = 600.0  # a holiday, or before NSE's first prices of the day
SPOTS = {"NIFTY": "NIFTY 50", "BANKNIFTY": "NIFTY BANK"}


def _day(text: str) -> date:
    return datetime.strptime(text, "%d-%b-%Y").date()


class NseData:
    name = "NSE"
    has_futures = True

    def __init__(self, eod: EodStore, get: Callable[..., object] = nse_live_pages._get, now: Callable[[], datetime] | None = None,
                 monotonic: Callable[[], float] = clock_time.monotonic) -> None:
        self._eod, self._get, self._now, self._mono = eod, get, now or (lambda: datetime.now(IST)), monotonic
        self._failing: float | None = None  # since when NSE has not answered
        self._rest = 0.0  # not asked again before this moment

    def covers(self, symbol: str) -> bool:
        return symbol != "SENSEX"

    @property
    def problem(self) -> str | None:
        return "NSE's website is not answering." if self._failing is not None and self._mono() - self._failing >= GIVE_UP else None

    @property
    def silent(self) -> bool:
        """Whether NSE left the last question without an answer."""
        return self._failing is not None

    @property
    def gives_prices(self) -> bool:
        """From the open until the day's official closing file is stored, which then takes over."""
        now = self._now()
        if now.weekday() > 4 or now.time() < MARKET_OPEN or self._mono() < self._rest:
            return False
        return (self._eod.coverage()["last"] or "") < now.date().isoformat()

    def _ask(self, path: str, params: dict | None = None, ttl: float = KEEP) -> dict:
        try:
            got = self._get(path, params, ttl=ttl)
        except nse_live_pages.NseUnavailable as e:
            at = self._mono()
            self._failing = self._failing if self._failing is not None else at
            if at - self._failing >= GIVE_UP:
                self._rest = at + TRY_AGAIN
            raise DataUnavailable("NSE's website did not answer.") from e
        self._failing = None
        return got if isinstance(got, dict) else {}

    def _stamp(self, text: str | None) -> datetime:
        """NSE's own time of the prices. It goes on after the close, when nothing trades any more."""
        try:
            at = datetime.strptime(text or "", "%d-%b-%Y %H:%M:%S").replace(tzinfo=IST)
        except ValueError:
            raise DataUnavailable("NSE's prices came without a time.") from None
        if at.date() != self._now().date():
            self._rest = self._mono() + NOTHING_YET
            raise DataUnavailable("NSE has no prices of today yet.")
        return min(at, datetime.combine(at.date(), MARKET_CLOSE, IST))

    def _lot(self, symbol: str, expiry: date) -> int:
        """From the last closing file: the expiry's own lot, or the furthest one's for an expiry listed today."""
        held = [(e, lot) for d, e, lot in self._eod.lots_of(symbol)]
        lot = dict(held).get(expiry.isoformat()) or (held[-1][1] if held else None)
        if not lot:
            raise DataUnavailable(f"The lot size of {symbol} is not known yet.")
        return lot

    def underlyings(self) -> list[Underlying]:
        return self._eod.underlyings()

    def expiries(self, symbol: str) -> list[date]:
        today = self._now().date()
        found = sorted(d for x in self._ask("option-chain-contract-info", {"symbol": symbol}, ttl=600).get("expiryDates") or [] if (d := _day(x)) >= today)
        if not found:
            raise DataUnavailable(f"NSE lists no options for {symbol}.")
        return found

    def _indices(self) -> dict[str, dict]:
        """The index's own day and India VIX. The chain is still useful without them."""
        try:
            return {r["index"]: r for r in self._ask("allIndices").get("data") or []}
        except DataUnavailable:
            return {}

    def chain(self, symbol: str, expiry: date) -> ChainSnapshot:
        expiries, lot = self.expiries(symbol), self._lot(symbol, expiry)
        data = self._ask("option-chain-v3", {"type": "Indices" if symbol in INDICES else "Equity", "symbol": symbol, "expiry": f"{expiry:%d-%b-%Y}"}).get("records") or {}
        at, spot, quotes = self._stamp(data.get("timestamp")), data.get("underlyingValue"), []
        for row in data.get("data") or []:
            for right in ("CE", "PE"):
                q = row.get(right)
                if not q or not any(q.get(k) for k in ("lastPrice", "openInterest", "totalTradedVolume", "buyPrice1", "sellPrice1")):
                    continue
                last, oi, moved = q.get("lastPrice") or None, int(q.get("openInterest") or 0), q.get("changeinOpenInterest")
                quotes.append(OptionQuote(
                    symbol=f"{symbol} {expiry:%d%b%y} {row['strikePrice']:g} {right}".upper(), strike=float(row["strikePrice"]), right=right, lot_size=lot,
                    ltp=last, bid=q.get("buyPrice1") or None, ask=q.get("sellPrice1") or None, volume=int(q.get("totalTradedVolume") or 0) * lot, oi=oi * lot,
                    prev_close=round(last - q["change"], 2) if last and q.get("change") is not None and q.get("totalTradedVolume") else None,
                    prev_oi=max(0, oi - int(moved)) * lot if moved is not None else None))
        if not spot or not quotes:
            raise DataUnavailable(f"NSE has no option chain for {symbol} expiring {expiry}.")
        held = self._indices()
        own, vix = held.get(SPOTS.get(symbol, "")) or {}, held.get("INDIA VIX") or {}
        day = tuple(own.get(k) for k in ("open", "high", "low"))
        before = self._eod.last_close(symbol, before=at.date())
        if before and not 0.65 < float(spot) / before < 1.5:
            before = None  # a split or bonus took effect today, so the stored close is on the old share count
        try:
            futures = self.futures(symbol)
        except DataUnavailable:
            futures = []
        return ChainSnapshot(
            underlying=symbol, source=self.name, live=True, captured_at=at, expiry=expiry, expiries=tuple(expiries), spot=float(spot),
            prev_close=own.get("previousClose") or before, quotes=tuple(quotes),
            future=next((f for f in futures if f.expiry >= expiry), futures[0] if futures else None),
            vix=vix.get("last"), vix_prev=vix.get("previousClose"), today=day if all(day) else None)

    def futures(self, symbol: str) -> list[Future]:
        got = self._ask("NextApi/apiClient/GetQuoteApi", {"functionName": "getSymbolDerivativesData", "symbol": symbol})
        self._stamp(got.get("timestamp"))
        out = []
        for x in got.get("data") or []:
            if str(x.get("instrumentType", "")).startswith("FUT") and x.get("lastPrice"):
                e = _day(x["expiryDate"]); lot = self._lot(symbol, e)
                out.append(Future(f"{symbol} FUT", float(x["lastPrice"]), e, lot, x.get("prevClose") or None, int(x.get("openInterest") or 0) * lot))
        if not out:
            raise DataUnavailable(f"NSE has no futures prices for {symbol}.")
        return sorted(out, key=lambda f: f.expiry)
