"""Zerodha's rules for Kite Connect version 3, in one place. Every part of the app that talks to Kite goes by these:
app/portfolio/kite_connect.py, app/fno/marketdata/kite.py and app/fno/marketdata/ticker.py, and no other module may
(tests/platform/test_kite_rules.py).

Collected on 26 Dec 2026 from Zerodha's own client and sample answers (github.com/zerodha/pykiteconnect, kiteconnect-mocks) and
from search extracts of the documentation (kite.trade/docs/connect/v3/) and Zerodha's developer forum. The documentation pages
themselves refuse automated reading, so check a limit there before loosening it:
- requests a second for one key, whoever sends them: quotes 1, past candles 3, everything else 10;
- 500 instruments in one full quote; past candles up to so many days a request, by the length of the candle;
- the list of contracts is made once a day and is to be fetched at about 08:30;
- a session ends at 06:00 the next morning. TokenException means it is over; PermissionException (also HTTP 403) means the
  key may not have that data, and the session is still good;
- the live feed carries 3,000 contracts on a connection, and a key has 3 connections.

Read only. The paths below are all this app ever asks for; those that place, change or cancel are absent on purpose.
"""
from __future__ import annotations

import re
import threading
from collections.abc import Iterator
from datetime import date, datetime, time, timedelta

from app.fno.marketdata.http import Throttle

API = "https://api.kite.trade"
LOGIN = "https://kite.zerodha.com/connect/login"
FEED = "wss://ws.kite.trade"
HEADERS = {"X-Kite-Version": "3"}

QUOTE_MOST = 500
FEED_MOST = 3000
LIST_READY = time(8, 30)
HISTORY_DAYS = {1: 60, 5: 100, 15: 200, 30: 200, 60: 400}  # minutes of a candle -> days in one request
HISTORY_PATH = re.compile(r"/instruments/historical/\d+/(5|15|30|60)?minute")

# A little slower than allowed, as two requests can reach Zerodha closer together than they left.
SPACING = {"quote": 1.05, "history": 0.35, "other": 0.11}  # seconds between two requests
BUSY = 2.0  # seconds nothing more of that kind is sent after Zerodha said there were too many

_lanes: dict[tuple[str, str], Throttle] = {}
_lock = threading.Lock()


def _lane(key: str, path: str) -> Throttle:
    kind = "quote" if path.startswith("/quote") else "history" if HISTORY_PATH.fullmatch(path) else "other"
    with _lock:
        return _lanes.setdefault((key, kind), Throttle(SPACING[kind]))


def wait(key: str, path: str) -> None:
    """Until Zerodha allows this key another request of this kind. The whole backend shares one queue for a key."""
    _lane(key, path).wait()


def busy(key: str, path: str) -> None:
    """Zerodha answered 429, too many requests."""
    _lane(key, path).hold(BUSY)


def ended(error_type: str | None) -> bool:
    """Whether an answer means the session is over. HTTP 403 alone does not: a key without permission for one thing gets it too,
    and so does a page of the firewall in front of Zerodha."""
    return error_type == "TokenException"


def spans(minutes: int, since: date, until: date) -> Iterator[tuple[date, date]]:
    """The dates cut into pieces that one request for candles of this length may cover, oldest first."""
    while since <= until:
        end = min(since + timedelta(days=HISTORY_DAYS[minutes] - 1), until)
        yield since, end
        since = end + timedelta(days=1)


def list_day(now: datetime) -> date:
    """Which day's list of contracts is the newest at `now` (Indian time): before 08:30 it is still the day before's."""
    return now.date() if now.time() >= LIST_READY else now.date() - timedelta(days=1)
