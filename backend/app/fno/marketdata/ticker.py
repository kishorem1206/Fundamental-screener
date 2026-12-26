"""Zerodha's live feed: prices pushed to the app as they change, for the contracts a page is showing.

It only listens. The one thing it sends is which contracts it wants. It connects when a page first asks for something, lets go
of contracts nobody has looked at for a minute, and hangs up when none are left. While it is down, KiteData asks for quotes
the ordinary way, so a page never waits for it.

The address of the feed holds the day's login, so neither the address nor the text of a connection error is ever logged.
"""
from __future__ import annotations

import json
import logging
import struct
import threading
import time
import urllib.parse
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime

from websockets.exceptions import InvalidStatus
from websockets.sync.client import connect as _websocket

from app.logger import logger
from app.portfolio import kite_rules

from ..analysis.pricing import IST
from .models import Login

URL = kite_rules.FEED
MOST = kite_rules.FEED_MOST - 100
UNSEEN = 60.0  # seconds without a look before a contract is let go
FRESH = 3.0  # seconds an ordinary quote stands in until the feed's first price for the contract
SILENT = 10.0  # Zerodha sends a beat every second or two even when nothing trades; without one the line is dead
STARTING = 5.0
MOVING = 30.0  # prices came within this many seconds: the market is open
REFUSED = 60.0  # seconds before a refused login is tried again
INDEX_BYTES, FULL_BYTES = 32, 184

# The library writes the address into its own log when debugging is on.
_quiet = logging.getLogger("app.fno.ticker.silent")
_quiet.propagate, _quiet.disabled = False, True


def _open(url: str):
    return _websocket(url, additional_headers=kite_rules.HEADERS, compression=None, open_timeout=10, close_timeout=2,
                      ping_interval=None, logger=_quiet)


def packets(message: bytes) -> Iterable[bytes]:
    """The packets of one message: how many, then each with its length in front."""
    if len(message) < 4:
        return
    at = 2
    for _ in range(int.from_bytes(message[:2], "big")):
        size = int.from_bytes(message[at:at + 2], "big")
        if not size or at + 2 + size > len(message):
            return
        yield message[at + 2:at + 2 + size]
        at += 2 + size


def _time(seconds: int) -> datetime | None:
    return datetime.fromtimestamp(seconds, IST) if seconds else None


def read_packet(p: bytes) -> dict:
    """A packet as Kite's own /quote gives it, so the rest of the app need not know which of the two it came from.
    Prices are whole paise, which holds for shares, indices and equity derivatives."""
    if len(p) == INDEX_BYTES:
        token, last, high, low, opened, close, _, at = struct.unpack(">8I", p)
        return {"instrument_token": token, "last_price": last / 100, "timestamp": _time(at),
                "ohlc": {"open": opened / 100, "high": high / 100, "low": low / 100, "close": close / 100}}
    n = struct.unpack(">16I", p[:64])  # unsigned: a busy option trades more than two billion shares
    depth = [{"quantity": q, "price": price / 100, "orders": orders} for q, price, orders in struct.iter_unpack(">IIH2x", p[64:FULL_BYTES])]
    return {"instrument_token": n[0], "last_price": n[1] / 100, "volume": n[4], "last_trade_time": _time(n[11]), "oi": n[12], "timestamp": _time(n[15]),
            "ohlc": {"open": n[7] / 100, "high": n[8] / 100, "low": n[9] / 100, "close": n[10] / 100}, "depth": {"buy": depth[:5], "sell": depth[5:]}}


@dataclass
class _Held:
    key: str  # such as NFO:NIFTY26DEC25400CE
    quote: dict | None  # the ordinary quote it began with
    at: float  # when that was read
    seen: float  # when a page last wanted it
    packet: bytes | None = None  # the newest from the feed on this connection


class Ticker:
    def __init__(self, login: Callable[[], Login], connect: Callable = _open, mono: Callable[[], float] = time.monotonic) -> None:
        self._login, self._connect, self._mono = login, connect, mono
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._by_key: dict[str, int] = {}
        self._held: dict[int, _Held] = {}
        self._thread: threading.Thread | None = None
        self._stopped = self._up = self._changed = False
        self._began = self._heard = self._moved = float("-inf")
        self.problem: str | None = None

    # ---------- what the rest of the app uses ----------

    @property
    def on(self) -> bool:
        """The line is open and was heard a moment ago, so a price that has not changed is still the price."""
        return self._up and self._mono() - self._heard < SILENT / 2

    @property
    def streaming(self) -> bool:
        """Prices are arriving, or are about to: worth asking for them every second."""
        now = self._mono()
        return (self.on and now - self._moved < MOVING) or (self._thread is not None and not self.problem and now - self._began < STARTING)

    def read(self, keys: Iterable[str]) -> dict[str, dict | None]:
        """The quote of each key it can answer for now. None: a contract nobody has traded. The others have to be asked for."""
        out, now, on = {}, self._mono(), self.on
        with self._lock:
            for key in keys:
                held = self._held.get(self._by_key.get(key, 0))
                if not held:
                    continue
                held.seen = now
                if on and held.packet:
                    out[key] = held.packet
                elif now - held.at < FRESH:
                    out[key] = held.quote
        return {k: read_packet(v) if isinstance(v, bytes) else v for k, v in out.items()}

    def follow(self, found: dict[str, tuple[int, dict | None]]) -> None:
        """Keep these up to date from now on: key -> (Kite's number, the ordinary quote just read)."""
        now = self._mono()
        with self._lock:
            for key, (token, quote) in found.items():
                if held := self._held.get(token):
                    held.quote, held.at, held.seen = quote, now, now
                elif len(self._held) < MOST:
                    self._held[token] = _Held(key, quote, now, now)
                    self._by_key[key] = token
                    self._changed = True
            if self._held and self._thread is None and not self._stopped:
                self._began, self.problem = now, None
                self._thread = threading.Thread(target=self._run, name="fno-ticker", daemon=True)
                self._thread.start()

    def stop(self) -> None:
        self._stopped = True
        self._wake.set()

    # ---------- the line itself, on a thread of its own ----------

    def _wanted(self) -> set[int]:
        """Lets go of what nobody looked at for a while, and gives the rest. Call with the lock."""
        self._changed, old = False, self._mono() - UNSEEN
        for token in [t for t, h in self._held.items() if h.seen < old]:
            self._by_key.pop(self._held.pop(token).key, None)
        return set(self._held)

    def _run(self) -> None:
        pause = 1.0
        while True:
            login = self._login()
            with self._lock:
                if not self._wanted() or not login.token or self._stopped:
                    self._thread = None
                    return
            opened = self._mono()
            try:
                self._listen(login)
            except InvalidStatus as e:
                code = e.response.status_code
                self.problem = "Zerodha refused the live feed for this login." if code in (400, 401, 403) else "Zerodha’s live feed is not answering."
                pause = REFUSED if code in (400, 401, 403) else pause
            except Exception as e:  # noqa: BLE001 - quotes are asked for the ordinary way meanwhile
                self.problem = "Zerodha’s live feed cannot be reached."
                logger.warning("fno: the live feed stopped", kind=type(e).__name__)  # its text can hold the address with the login
            finally:
                self._up = False
                with self._lock:
                    for held in self._held.values():
                        held.packet = None  # old the moment the line is down
            pause = 1.0 if self._heard >= opened else pause  # it had worked, so try again at once
            self._wake.wait(pause)
            pause = min(pause * 2, 30.0) if pause < REFUSED else 1.0

    def _listen(self, login: Login) -> None:
        """One connection, until nothing is wanted, the login changes or the line goes quiet."""
        address = f"{URL}?{urllib.parse.urlencode({'api_key': login.key, 'access_token': login.token})}"
        with self._connect(address) as line:
            asked: set[int] = set()
            started, look = self._mono(), 0.0
            while not self._stopped:
                now = self._mono()
                if now >= look or self._changed:
                    look = now + 1
                    with self._lock:
                        wanted = self._wanted()
                    if not wanted or self._login().token != login.token:
                        return
                    if gone := sorted(asked - wanted):
                        line.send(json.dumps({"a": "unsubscribe", "v": gone}))
                    if new := sorted(wanted - asked):
                        line.send(json.dumps({"a": "subscribe", "v": new}))
                        line.send(json.dumps({"a": "mode", "v": ["full", new]}))
                    asked = wanted
                try:
                    message = line.recv(timeout=0.25)
                except TimeoutError:
                    if self._mono() - max(started, self._heard) > SILENT:
                        raise OSError("quiet") from None
                    continue
                if isinstance(message, bytes):
                    self._take(message)
                else:
                    self._told(message)

    @staticmethod
    def _told(message: str) -> None:
        """Text is an error about what was asked for, a notice, or news of the account's orders. Only that there was an error is
        kept: the contracts it was about get no price here, so they are asked for the ordinary way."""
        try:
            told = json.loads(message)
        except ValueError:
            return
        if isinstance(told, dict) and told.get("type") == "error":
            logger.warning("fno: the live feed refused a request", reason=str(told.get("data"))[:200])

    def _take(self, message: bytes) -> None:
        self._heard, self._up, self.problem = self._mono(), True, None
        with self._lock:
            for p in packets(message):
                held = self._held.get(int.from_bytes(p[:4], "big")) if len(p) in (INDEX_BYTES, FULL_BYTES) else None
                if held:
                    held.packet, self._moved = p, self._heard
