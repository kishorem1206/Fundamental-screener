"""Provider-neutral market data records. Prices are rupees per share; OI is in shares."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol

INDICES = ("NIFTY", "BANKNIFTY", "SENSEX")


class DataUnavailable(Exception):
    """A provider could not answer. The message is shown to the user, so keep it plain."""


@dataclass(frozen=True)
class OptionQuote:
    symbol: str
    strike: float
    right: str  # "CE" | "PE"
    lot_size: int
    ltp: float | None
    bid: float | None
    ask: float | None
    volume: int
    oi: int
    prev_close: float | None = None
    prev_oi: int | None = None  # OI at the previous close; None when not known
    last_trade_time: datetime | None = None


@dataclass(frozen=True)
class Future:
    symbol: str
    ltp: float
    expiry: date
    lot_size: int | None = None
    prev_close: float | None = None
    oi: int | None = None
    note: str | None = None  # what to know about the price


@dataclass(frozen=True)
class Login:
    """How a broker is reached right now. Read afresh for every request, because a login can begin or end at any time."""
    configured: bool = False  # keys or a token are saved
    key: str = ""  # Kite's API key, or Dhan's client id
    token: str | None = None  # None: not logged in, or the session is over
    problem: str | None = None


@dataclass(frozen=True)
class ChainSnapshot:
    underlying: str
    source: str
    live: bool
    captured_at: datetime
    expiry: date
    expiries: tuple[date, ...]
    spot: float
    prev_close: float | None
    quotes: tuple[OptionQuote, ...]
    future: Future | None = None
    vix: float | None = None
    closing: bool = False  # the quotes are official closes, so there is no bid or ask
    vix_prev: float | None = None
    today: tuple[float, float, float] | None = None  # open, high and low of the underlying
    # The trading day before, and (strike, right) -> its close where the option traded that day.
    before: tuple[date, dict[tuple[float, str], float]] | None = None
    streaming: bool = False  # pushed by the broker as prices change, so it can be read every second


@dataclass(frozen=True)
class Underlying:
    symbol: str
    kind: str  # "index" | "stock"


class MarketData(Protocol):
    """What the dashboard may ask of a broker. Deliberately has no order methods."""

    name: str

    def underlyings(self) -> list[Underlying]: ...

    def expiries(self, symbol: str) -> list[date]: ...

    def chain(self, symbol: str, expiry: date) -> ChainSnapshot: ...

    def futures(self, symbol: str) -> list[Future]: ...
