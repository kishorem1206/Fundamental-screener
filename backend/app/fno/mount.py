"""Puts the F&O API at /api/fno and keeps its exchange files up to date while the backend runs."""
from __future__ import annotations

import threading
from datetime import datetime

from app.jobs import ledger
from app.logger import logger

from . import DATA, accounts
from .analysis.pricing import IST
from .marketdata import ohlc
from .marketdata.dhan import DhanData
from .marketdata.eod import EodStore
from .marketdata.events import CalendarStore
from .marketdata.flows import FlowStore
from .marketdata.kite import KiteData
from .marketdata.nse import NseData
from .marketdata.service import MarketService
from .marketdata.ticker import Ticker
from .web.app import create_app

CATCH_UP_SESSIONS = 15
FLOW_DAYS = 366  # each day is asked for once, so only the first run is long
EVERY = 1800


def _refusal(status: int, message: str):
    from starlette.responses import JSONResponse
    return JSONResponse({"error": "FORBIDDEN", "message": message, "detail": message}, status_code=status)


class OwnerOnly:
    """The pages show one person's positions and drafts. The main app has already checked who is signed in."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            from starlette.concurrency import run_in_threadpool

            user = (scope.get("state") or {}).get("user")
            if user is None or user.id != await run_in_threadpool(accounts.owner):
                return await _refusal(403, "The F&O pages belong to the app's owner")(scope, receive, send)
        return await self.app(scope, receive, send)


def fno_app() -> OwnerOnly:
    DATA.mkdir(parents=True, exist_ok=True)
    cache = DATA / "cache"
    store = EodStore(DATA / "eod.sqlite")
    login = accounts.saved("KITE")
    service = MarketService(KiteData(login, cache, ticker=Ticker(login)), DhanData(accounts.saved("DHAN"), cache), store, nse=NseData(store))
    return OwnerOnly(create_app(DATA, service))


class Updates:
    """Fetches the exchanges' new files at start and every half hour, once they are published."""

    def __init__(self) -> None:
        self._stop = threading.Event()

    def start(self) -> None:
        threading.Thread(target=self._run, name="fno-updates", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()

    def _run(self) -> None:
        store, flows, calendar = EodStore(DATA / "eod.sqlite"), FlowStore(DATA / "flows.sqlite"), CalendarStore(DATA / "calendar.json")
        steps = (("fno.calendars", lambda: calendar.fill(datetime.now(IST))),
                 ("fno.closing", lambda: store.fill(datetime.now(IST), CATCH_UP_SESSIONS)),
                 ("fno.candles", lambda: ohlc.update(store)),
                 ("fno.flows", lambda: flows.fill(datetime.now(IST), FLOW_DAYS)),
                 ("fno.details", lambda: store.refill(datetime.now(IST))))  # last: the first run reads about 500 files again
        while not self._stop.is_set():
            run = ledger.begin("fno-files", [name for name, _ in steps])
            for name, step in steps:
                if self._stop.is_set():
                    return
                kept = ledger.step_begin(run, name)
                try:
                    new = step()
                    ledger.step_end(kept, work=(f"{new} new files" if new else "Nothing new") if isinstance(new, int) else "Up to date")
                except Exception as exc:  # noqa: BLE001 — the pages keep working on what is stored
                    logger.warning("fno: could not update", what=name, error=str(exc)[:200])
                    ledger.step_end(kept, "failed", error=str(exc)[:200])
            ledger.end(run)
            self._stop.wait(EVERY)


updates = Updates()
