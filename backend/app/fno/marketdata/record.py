"""Saves NSE's option prices of NIFTY and BANKNIFTY every minute while the market is open (user decision, 24 Dec 2026).

A scheduled job of its own starts it on weekdays (scripts/scheduled/fno_minutes.sh), so it also works with the app closed:
    python -m app.fno.marketdata.record

NSE updates its option chain about once a minute (measured on 24 Dec 2026) and keeps no past minutes, so a minute that
was not saved is lost. It is never filled with a guess. minutes.py holds the file.
"""
from __future__ import annotations

import argparse
import fcntl
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from datetime import time as clock
from pathlib import Path

from app.jobs import ledger

from .. import DATA
from ..analysis.pricing import IST, MARKET_CLOSE, MARKET_OPEN
from .eod import EodStore
from .events import CalendarStore
from .minutes import KEEP, MARKET, SPOT, VIX, Block, MinuteStore
from .models import ChainSnapshot, DataUnavailable
from .nse import NseData

WANTED = {"NIFTY": (6, 2), "BANKNIFTY": (3, 0)}  # how many of the nearest expiries, and of the monthly ones after them
EVERY, LONGEST = 60, 300  # seconds between rounds, and at most when NSE does not answer
SETTLED = clock(15, 36)  # NSE's last figures come a few minutes after the close
EARLIEST = clock(8, 45)  # a login before this does not keep the Mac awake for hours; the job's own time comes at 9:10
NO_SESSION = clock(9, 45)  # nothing of today by now: a holiday the calendar does not know


def chosen(expiries: list[date], nearest: int, monthly: int) -> list[date]:
    """The nearest ones, then the last expiry of each month after them."""
    ends = [e for e, after in zip(expiries, [*expiries[1:], None]) if after is None or (after.year, after.month) != (e.year, e.month)]
    return [*expiries[:nearest], *[e for e in ends if e not in expiries[:nearest]][:monthly]]


def option_block(c: ChainSnapshot) -> Block:
    return Block.of(c.captured_at, c.quotes[0].lot_size, {(q.strike, q.right): (q.ltp, q.volume, q.oi) for q in c.quotes})


def read(nse: NseData, symbol: str) -> list[tuple[str, str, Block]]:
    """One minute of one index: every expiry wanted, and the market beside them."""
    rows, front = [], None
    for expiry in chosen(nse.expiries(symbol), *WANTED[symbol]):
        try:
            c = nse.chain(symbol, expiry)
        except DataUnavailable:
            if nse.silent or front is None:
                raise
            continue  # listed, but nobody has traded or quoted it yet
        front = front or c
        rows.append((symbol, expiry.isoformat(), option_block(c)))
    beside = {SPOT: (front.spot, 0, 0), VIX: (front.vix, 0, 0)}
    try:
        beside |= {(f.expiry.isoformat(), "FUT"): (f.ltp, 0, f.oi or 0) for f in nse.futures(symbol)}
    except DataUnavailable:
        pass  # the options are still worth saving
    return [*rows, (symbol, MARKET, Block.of(front.captured_at, 1, beside))]


@contextmanager
def alone(path: Path) -> Iterator[bool]:
    """Whether this is the only copy running. The system lets go of the lock when a program ends, however it ends."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            yield False
            return
        yield True


def tidy(store: MinuteStore, until: date, today: date, log: Callable[[str], None]) -> None:
    packed, gone = store.pack(until), store.forget(today - timedelta(days=KEEP))
    if packed or gone:
        log(f"packed {packed} blocks, deleted {gone} older than a year, {store.status()['bytes'] / 1e6:.1f} MB on disk")


def record(store: MinuteStore, nse: NseData, holidays: dict[str, str], now: Callable[[], datetime] | None = None,
           sleep: Callable[[float], None] = time.sleep, log: Callable[[str], None] = print, until: datetime | None = None,
           tell: Callable[[int, int], None] = lambda done, total: None) -> int:
    """Saves until the close, then packs the day. Returns the number of minutes saved. `tell`: the minutes saved, and those the day can have."""
    now = now or (lambda: datetime.now(IST))
    today = now().date()
    tidy(store, today - timedelta(days=1), today, log)  # a day that was cut short
    why = "a weekend" if today.weekday() > 4 else holidays.get(today.isoformat())
    if why:
        log(f"{today}: no session, {why}")
        return 0
    if now().time() < EARLIEST:
        log(f"{today}: too early, it starts again at 9:10")
        return 0
    opens = datetime.combine(today, MARKET_OPEN, IST)
    if (early := (opens - now()).total_seconds()) > 0:
        sleep(early)
    minutes = failed = 0
    end = until or datetime.combine(today, SETTLED, IST)
    while (began := now()) < end:
        new, problem = 0, None
        for symbol in WANTED:
            try:
                new += store.add(read(nse, symbol))
            except DataUnavailable as e:
                problem = str(e)
                if nse.silent:
                    break  # the next question would fail the same way
        minutes += new > 0
        tell(minutes, minutes + max(0, int((end - now()).total_seconds() // EVERY)))
        if problem:
            log(f"{began:%H:%M:%S} {problem}")
        failed = failed + 1 if problem and not new and nse.silent else 0  # early prices that are not there yet are asked for every minute
        if not minutes and now().time() >= NO_SESSION and not nse.silent and problem:
            log(f"{today}: no prices of today, so there is no session")
            return 0
        wait = min(EVERY * 2 ** max(failed - 1, 0), LONGEST)
        sleep(max(1.0, wait - (now() - began).total_seconds()))
    if now().time() >= MARKET_CLOSE:
        tidy(store, today, today, log)
    log(f"{today}: saved {minutes} times")
    return minutes


def main() -> None:
    p = argparse.ArgumentParser(prog="python -m app.fno.marketdata.record", description="Save NSE's option prices every minute until the close.")
    p.add_argument("--data", type=Path, default=DATA, help="folder with the F&O data files")
    p.add_argument("--into", type=Path, help="another file to save to, for a test")
    p.add_argument("--minutes", type=float, help="stop after this many minutes, for a test")
    args = p.parse_args()
    path = args.into or args.data / "minutes.sqlite"

    def log(text: str) -> None:
        print(f"{datetime.now(IST):%Y-%m-%d %H:%M:%S} {text}", flush=True)

    with alone(path.with_suffix(".lock")) as only:
        if not only:
            log("another copy is already saving, so this one stops")
            return
        holidays = CalendarStore(args.data / "calendar.json").read().get("holidays", {}).get("data", {})
        said: list[str] = []
        kept = ledger.step_begin(run := None if args.into else ledger.begin("fno-minutes", ["fno.minutes"]), "fno.minutes")  # for the Background jobs page
        try:
            record(MinuteStore(path), NseData(EodStore(args.data / "eod.sqlite")), holidays, log=lambda text: (log(text), said.append(text)),
                   until=datetime.now(IST) + timedelta(minutes=args.minutes) if args.minutes else None,
                   tell=lambda done, total: ledger.step_progress(kept, done, total, "minutes"))
        except Exception as e:
            ledger.step_end(kept, "failed", error=str(e)[:200])
            raise
        else:
            ledger.step_end(kept, work=(w := said[-1].split(": ", 1)[-1])[:1].upper() + w[1:] if said else None)
        finally:
            ledger.end(run)


if __name__ == "__main__":
    main()
