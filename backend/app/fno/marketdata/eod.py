"""Up to five years of option closes for every F&O symbol, from the exchanges' free daily files.

Used four ways: the option chain when no broker is connected, the previous day's open
interest (which Kite does not supply), volatility history, and strategy backtests.

    python -m app.fno.marketdata.eod --sessions 1240

Files from before 2024 have another layout, read by legacy.py.

Units were checked against Kite on 23 Dec 2026: open interest is in shares on both
exchanges; volume is in contracts on NSE and in shares on BSE (see data/bhavcopy.py).
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import threading
import urllib.error
import zipfile
import zlib
from collections import defaultdict
from collections.abc import Callable, Iterator
from concurrent.futures import Executor, ProcessPoolExecutor, ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from pathlib import Path

from .. import DATA
from ..analysis.chain import implied_forward
from ..analysis.history import split_between
from ..analysis.pricing import IST, MARKET_CLOSE, implied_vol, years_to_expiry
from ..data.bhavcopy import BSE_URL, NSE_URL, NoDataForDate, _fetch, _rows_from_bytes
from . import legacy
from .models import INDICES, ChainSnapshot, DataUnavailable, Future, OptionQuote, Underlying

EXCHANGES = {"NSE": NSE_URL, "BSE": BSE_URL}
PUBLISHED_BY = time(18, 0)
VIX = "INDIAVIX"  # its candles are kept too, although it has no options
_MAX_ATM_GAP = 0.03  # nearest traded strike further than this from the forward is not "at the money"

SCHEMA = """
create table if not exists sessions(exchange text, day text, found int, primary key(exchange, day)) without rowid;
create table if not exists daily(symbol text, day text, close real, future real, future_expiry text, future_oi int,
  high real, low real, primary key(symbol, day)) without rowid;
create table if not exists by_expiry(symbol text, day text, expiry text, lot int, strike real, iv real, straddle real,
  call_oi int, put_oi int, volume int, primary key(symbol, day, expiry)) without rowid;
create table if not exists chains(symbol text, day text, contracts blob, primary key(symbol, day));
create table if not exists candles(symbol text, day text, open real, high real, low real, close real, primary key(symbol, day)) without rowid;
create table if not exists candle_files(source text, day text, found int, primary key(source, day)) without rowid;
create table if not exists futures(symbol text, day text, expiry text, price real, oi int, primary key(symbol, day, expiry)) without rowid;
create table if not exists ending(symbol text, day text, contracts blob, primary key(symbol, day)) without rowid;
create table if not exists volumes(symbol text, day text, shares int, primary key(symbol, day)) without rowid;
create table if not exists details(exchange text, day text, primary key(exchange, day)) without rowid;
"""
# `futures` has every month and `ending` the options on their last day. `details` lists the files read for both: days
# stored before 23 Dec 2026 lack them until `refill` has read the file again.
Contract = tuple[str, float, str, float | None, int, int, int]  # expiry, strike, side, close, volume, OI, lot


@dataclass
class Session:
    exchange: str
    day: date
    daily: list[tuple] = field(default_factory=list)
    by_expiry: list[tuple] = field(default_factory=list)
    contracts: list[tuple] = field(default_factory=list)
    futures: list[tuple] = field(default_factory=list)
    ending: list[tuple] = field(default_factory=list)


def exchange_of(symbol: str) -> str:
    return "BSE" if symbol == "SENSEX" else "NSE"


def _closing_chain(symbol: str, day: date, expiry: date, spot: float, quotes: list[OptionQuote],
                   **extra: object) -> ChainSnapshot:
    return ChainSnapshot(underlying=symbol, source="Exchange closing prices", live=False, closing=True,
                         captured_at=datetime.combine(day, MARKET_CLOSE, IST), expiry=expiry, spot=spot,
                         quotes=tuple(quotes), **{"expiries": (expiry,), "prev_close": None, **extra})


def _at_the_money(chain: ChainSnapshot) -> tuple[float, float, float] | tuple[None, None, None]:
    """(strike, volatility, straddle price) at the strike nearest the forward where both sides traded."""
    years = years_to_expiry(chain.captured_at, chain.expiry)
    fwd, _ = implied_forward(chain, years)
    traded: dict[float, dict[str, float]] = defaultdict(dict)
    for q in chain.quotes:
        if q.volume and q.ltp:
            traded[q.strike][q.right] = q.ltp
    both = [k for k, v in traded.items() if len(v) == 2]
    strike = min(both, key=lambda k: abs(k - fwd), default=None)
    if strike is None or abs(strike / fwd - 1) > _MAX_ATM_GAP:
        return None, None, None
    ivs = [v for r, p in traded[strike].items() if (v := implied_vol(r, p, fwd, strike, years))]
    return (strike, sum(ivs) / len(ivs), sum(traded[strike].values())) if ivs else (None, None, None)


def read_session(rows: list[dict], exchange: str, day: date) -> Session:
    options: dict[str, dict[date, list[OptionQuote]]] = defaultdict(lambda: defaultdict(list))
    futures: dict[str, list[tuple[date, float, int, float, float]]] = defaultdict(list)
    spot: dict[str, float] = {}
    out, d = Session(exchange, day), day.isoformat()
    for r in rows:
        symbol, kind = r["TckrSymb"], r["FinInstrmTp"]
        wanted = symbol in INDICES if kind in ("IDO", "IDF") else kind in ("STO", "STF")
        if not wanted or exchange_of(symbol) != exchange:
            continue
        expiry, oi = date.fromisoformat(r["XpryDt"]), int(float(r["OpnIntrst"] or 0))
        spot[symbol] = float(r["UndrlygPric"] or 0)
        # Contracts expiring today are finished, and their settlement field holds the index level. BSE puts the
        # index level in the close too, so what is kept of them, apart from the rest, has the last trade as its price.
        if expiry <= day:
            last, volume = float(r.get("LastPric") or 0) or None, int(float(r["TtlTradgVol"] or 0))
            if kind in ("IDF", "STF"):
                out.futures.append((symbol, d, expiry.isoformat(), last or spot[symbol], oi))
            elif volume or oi:
                lot = int(float(r["NewBrdLotQty"]))
                out.ending.append((symbol, d, expiry.isoformat(), float(r["StrkPric"]), r["OptnTp"].strip(), last if volume else None,
                                   volume * (lot if exchange == "NSE" else 1), oi, lot))
            continue
        if kind in ("IDF", "STF"):
            out.futures.append((symbol, d, expiry.isoformat(), float(r["SttlmPric"] or 0), oi))
            close, high, low = (float(r[k] or 0) for k in ("ClsPric", "HghPric", "LwPric"))
            # The files give no high and low for the cash price, so the future's are scaled to it.
            scale = spot[symbol] / close if close else 0
            futures[symbol].append((expiry, float(r["SttlmPric"] or 0), oi, high * scale, low * scale))
            continue
        lot, volume = int(float(r["NewBrdLotQty"])), int(float(r["TtlTradgVol"] or 0))
        volume *= lot if exchange == "NSE" else 1
        if volume or oi:
            right = r["OptnTp"].strip()
            options[symbol][expiry].append(OptionQuote(
                symbol=f"{symbol} {expiry:%d%b%y} {float(r['StrkPric']):g} {right}".upper(), strike=float(r["StrkPric"]),
                right=right, lot_size=lot, ltp=float(r["ClsPric"] or 0) if volume else None, bid=None, ask=None,
                volume=volume, oi=oi))

    for symbol, close in spot.items():
        if close <= 0:
            continue
        front = min(futures[symbol], default=None)
        out.daily.append((symbol, d, close, front and front[1], front and front[0].isoformat(),
                          sum(f[2] for f in futures[symbol]), front and front[3] or None, front and front[4] or None))
        for expiry, quotes in options[symbol].items():
            e = expiry.isoformat()
            strike, iv, straddle = _at_the_money(_closing_chain(symbol, day, expiry, close, quotes))
            calls, puts = (sum(q.oi for q in quotes if q.right == s) for s in ("CE", "PE"))
            out.by_expiry.append((symbol, d, e, quotes[0].lot_size, strike, iv, straddle, calls, puts,
                                  sum(q.volume for q in quotes)))
            out.contracts += [(symbol, d, e, q.strike, q.right, q.ltp, q.volume, q.oi, q.lot_size) for q in quotes]
    return out


def _rows(exchange: str, day: date) -> list[dict]:
    if day >= legacy.NEW_LAYOUT[exchange]:
        url = EXCHANGES[exchange].format(ymd=day.strftime("%Y%m%d"))
        try:
            return _rows_from_bytes(_fetch(url, timeout=40), url)
        except NoDataForDate:
            if day > legacy.OLD_LAYOUT_ENDS:
                raise
    return legacy.rows(exchange, day)


def download(job: tuple[str, date]) -> tuple[bool, Session | None]:
    """(answered, session). An answer without a session means the exchange did not trade."""
    exchange, day = job
    for _ in range(2):
        try:
            return True, read_session(_rows(exchange, day), exchange, day)
        except NoDataForDate:
            return True, None
        except (urllib.error.URLError, TimeoutError, ConnectionError, zipfile.BadZipFile):
            continue
    return False, None


def _pack(rows: list[tuple]) -> bytes:
    return zlib.compress(json.dumps(rows, separators=(",", ":")).encode(), 9)


def _unpack(packed: bytes) -> list[Contract]:
    return [tuple(c) for c in json.loads(zlib.decompress(packed))]


# One connection at a time in this process. SQLite 3.51.0 and 3.51.1, which ship with some Python 3.13
# builds, lock up for good when connections to one file open and close at the same moment.
_ONE_AT_A_TIME = threading.RLock()


class EodStore:
    """Also a `MarketData` provider, so a chain can be read from it like from a broker."""

    name = "Exchange closing prices"
    connected = True

    def __init__(self, path: Path) -> None:
        self.path = path

    @contextmanager
    def _open(self) -> Iterator[sqlite3.Connection]:
        if not self.path.exists():
            self.path.parent.mkdir(parents=True, exist_ok=True)
        with _ONE_AT_A_TIME:
            db = sqlite3.connect(self.path, timeout=20)
            try:
                db.execute("pragma journal_mode=wal")
                db.executescript(SCHEMA)
                with db:
                    yield db
            finally:
                db.close()

    # Filling ---------------------------------------------------------------------------

    def missing(self, now: datetime, sessions: int) -> list[tuple[str, date]]:
        """Days not stored yet, newest first. Weekdays found empty are asked for again for a week, in case the
        exchange was late rather than closed. A weekend day is asked for once: now and then there is a session."""
        now = now.astimezone(IST)
        last = now.date() if now.time() >= PUBLISHED_BY else now.date() - timedelta(days=1)
        with self._open() as db:
            held = {(x, d): found for x, d, found in db.execute("select exchange, day, found from sessions")}
        out = []
        for back in range(round(sessions * 365 / 247)):  # about 247 sessions a year
            day = last - timedelta(days=back)
            for x in EXCHANGES:
                found = held.get((x, day.isoformat()))
                if found is None or (not found and back < 7 and day.weekday() < 5):
                    out.append((x, day))
        return out

    def add(self, exchange: str, day: date, s: Session | None) -> None:
        with self._open() as db:
            db.execute("insert or replace into sessions values(?,?,?)", (exchange, day.isoformat(), int(bool(s))))
            if not s:
                return
            db.executemany("insert or replace into daily values(?,?,?,?,?,?,?,?)", s.daily)
            db.executemany("insert or replace into by_expiry values(?,?,?,?,?,?,?,?,?,?)", s.by_expiry)
            chains: dict[str, list[tuple]] = defaultdict(list)
            for symbol, _, *contract in s.contracts:
                chains[symbol].append(contract)
            db.executemany("insert or replace into chains values(?,?,?)",
                           [(symbol, day.isoformat(), _pack(rows)) for symbol, rows in chains.items()])
            self._add_details(db, exchange, day, s)

    @staticmethod
    def _add_details(db: sqlite3.Connection, exchange: str, day: date, s: Session) -> None:
        db.executemany("insert or replace into futures values(?,?,?,?,?)", s.futures)
        ending: dict[str, list[tuple]] = defaultdict(list)
        for symbol, _, *contract in s.ending:
            ending[symbol].append(contract)
        db.executemany("insert or replace into ending values(?,?,?)", [(symbol, day.isoformat(), _pack(rows)) for symbol, rows in ending.items()])
        db.execute("insert or replace into details values(?,?)", (exchange, day.isoformat()))

    def add_details(self, exchange: str, day: date, s: Session) -> None:
        """Only the futures by month and the options on their last day, for a day whose closes are already stored."""
        with self._open() as db:
            self._add_details(db, exchange, day, s)

    def without_details(self, since: date) -> list[tuple[str, date]]:
        """Stored days whose file has to be read again, newest first."""
        with self._open() as db:
            return [(x, date.fromisoformat(d)) for x, d in db.execute(
                "select exchange, day from sessions s where found=1 and day>=? and not exists "
                "(select 1 from details d where d.exchange=s.exchange and d.day=s.day) order by day desc", (since.isoformat(),))]

    def fill(self, now: datetime, sessions: int, pool_type: type[Executor] = ThreadPoolExecutor,
             log: Callable[[str], None] = lambda _: None) -> int:
        """Download what is missing. Returns how many files held data. A file that fails is
        left for next time, and several failures stop the run rather than press the exchange."""
        return self._run(self.missing(now, sessions), now, self.add, pool_type, log)

    def refill(self, now: datetime, days: int = 366, pool_type: type[Executor] = ThreadPoolExecutor,
               log: Callable[[str], None] = lambda _: None) -> int:
        """Read the files of the last `days` days again where they were stored without all details, and ask for the
        weekend days in between, which were once left out."""
        since = now.astimezone(IST).date() - timedelta(days=days)
        weekend = [j for j in self.missing(now, round(days * 247 / 365)) if j[1].weekday() >= 5]
        return self._run(weekend, now, self.add, pool_type, log) + \
            self._run(self.without_details(since), now, lambda x, day, s: s and self.add_details(x, day, s), pool_type, log)

    def _run(self, jobs: list[tuple[str, date]], now: datetime, keep: Callable[[str, date, Session | None], object],
             pool_type: type[Executor], log: Callable[[str], None]) -> int:
        if not jobs:
            return 0
        got = failed = 0
        with pool_type(min(4, len(jobs))) as pool:
            for i, (job, (answered, s)) in enumerate(zip(jobs, pool.map(download, jobs)), 1):
                # An empty answer for today only means the file is not out yet.
                if s or (answered and job[1] < now.astimezone(IST).date()):
                    keep(*job, s)
                got += bool(s)
                failed += not answered
                if failed >= 6:
                    log("The exchange stopped answering. Run this again later to fetch the rest.")
                    pool.shutdown(cancel_futures=True)
                    break
                if i % 50 == 0 or i == len(jobs):
                    log(f"{i} of {len(jobs)} files, back to {job[1]:%d %b %Y}")
        return got

    def add_candles(self, source: str, day: date, candles: list[tuple[str, float, float, float, float]]) -> None:
        """Cash candles of one day from one file (see ohlc.py), kept for the symbols that had options that day."""
        d = day.isoformat()
        with self._open() as db:
            db.execute("insert or replace into candle_files values(?,?,?)", (source, d, int(bool(candles))))
            listed = {VIX} | {s for s, in db.execute("select symbol from daily where day=?", (d,))}
            db.executemany("insert or replace into candles values(?,?,?,?,?,?)",
                           [(symbol, d, *prices) for symbol, *prices in candles if symbol in listed])

    def add_volumes(self, source: str, day: date, volumes: list[tuple[str, int]]) -> None:
        """Shares traded in the cash market in one day, kept for the symbols that had options that day."""
        d = day.isoformat()
        with self._open() as db:
            db.execute("insert or replace into candle_files values(?,?,?)", (source, d, int(bool(volumes))))
            listed = {s for s, in db.execute("select symbol from daily where day=?", (d,))}
            db.executemany("insert or replace into volumes values(?,?,?)", [(s, d, n) for s, n in volumes if s in listed])

    def rename(self, changes: list[tuple[str, str, str]]) -> int:
        """Move the history of a renamed share to its new symbol. `changes` holds (old, new, first day of the new one)."""
        moved = 0
        with self._open() as db:
            held = {s for name in ("daily", "futures") for s, in db.execute(f"select distinct symbol from {name}")}
            for old, new, day in sorted(changes, key=lambda c: c[2]):
                if old in held and old != new:
                    for name in ("by_expiry", "chains", "candles", "volumes", "futures", "ending", "daily"):
                        moved += db.execute(f"update or ignore {name} set symbol=? where symbol=? and day<?", (new, old, day)).rowcount
                    held.add(new)
        return moved

    # Reading ---------------------------------------------------------------------------

    def candle_files(self) -> dict[tuple[str, str], int]:
        with self._open() as db:
            return {(source, d): found for source, d, found in db.execute("select source, day, found from candle_files")}

    def traded(self, exchange: str) -> list[str]:
        """Every stored trading day, newest first."""
        with self._open() as db:
            return self._sessions(db, exchange, -1)

    def candles(self, symbol: str) -> dict[str, tuple[float, float, float, float]]:
        """day -> (open, high, low, close) of the cash price, as traded that day."""
        with self._open() as db:
            return {d: tuple(prices) for d, *prices in
                    db.execute("select day, open, high, low, close from candles where symbol=? order by day", (symbol,))}

    def all_candles(self, since: str = "") -> dict[str, dict[str, tuple[float, float, float, float]]]:
        """symbol -> what `candles` gives."""
        out: dict[str, dict[str, tuple]] = defaultdict(dict)
        with self._open() as db:
            for s, d, *prices in db.execute("select symbol, day, open, high, low, close from candles where day>=? order by symbol, day", (since,)):
                out[s][d] = tuple(prices)
        return dict(out)

    def volumes(self, since: str = "") -> dict[str, dict[str, int]]:
        """symbol -> day -> shares traded in the cash market, oldest day first."""
        out: dict[str, dict[str, int]] = defaultdict(dict)
        with self._open() as db:
            for s, d, shares in db.execute("select symbol, day, shares from volumes where day>=? order by symbol, day", (since,)):
                out[s][d] = shares
        return dict(out)

    def lots(self) -> dict[str, list[tuple[str, str, int]]]:
        """symbol -> [(day, expiry, lot)] of every option expiry, oldest first. Splits show in it."""
        out: dict[str, list[tuple]] = defaultdict(list)
        with self._open() as db:
            for s, *row in db.execute("select symbol, day, expiry, lot from by_expiry order by symbol, day, expiry"):
                out[s].append(tuple(row))
        return dict(out)

    def newest(self, sessions: int = 2) -> dict[str, dict[str, dict[str, tuple[float, int]]]]:
        """symbol -> day -> expiry -> (price, open interest) of every future on each symbol's last few stored days."""
        out: dict[str, dict[str, dict]] = defaultdict(lambda: defaultdict(dict))
        with self._open() as db:
            for x in EXCHANGES:
                days = self._sessions(db, x, sessions)
                for s, d, e, price, oi in db.execute(f"select symbol, day, expiry, price, oi from futures where day in ({','.join('?' * len(days))}) order by day, expiry", days):
                    if exchange_of(s) == x:
                        out[s][d][e] = (price, oi)
        return {s: {d: dict(m) for d, m in by.items()} for s, by in out.items()}

    def last_contracts(self) -> dict[str, list[Contract]]:
        """symbol -> every option contract at its latest close."""
        with self._open() as db:
            rows = db.execute("select symbol, contracts from chains c where day=(select max(day) from chains where symbol=c.symbol) "
                              "and symbol in (select distinct symbol from daily where day>=(select date(max(day),'-7 days') from sessions where found=1))").fetchall()
        return {s: _unpack(packed) for s, packed in rows}

    @staticmethod
    def _sessions(db: sqlite3.Connection, exchange: str, limit: int) -> list[str]:
        return [d for d, in db.execute("select day from sessions where exchange=? and found=1 order by day desc limit ?",
                                       (exchange, limit))]

    def lots_of(self, symbol: str) -> list[tuple[str, str, int]]:
        """[(day, expiry, lot)] of one symbol at its last close, nearest expiry first."""
        with self._open() as db:
            return db.execute("select day, expiry, lot from by_expiry where symbol=? and day=(select max(day) from by_expiry where symbol=?) order by expiry", (symbol, symbol)).fetchall()

    def last_close(self, symbol: str, before: date) -> float | None:
        """The cash close of the last stored day before `before`, on the share count of that time."""
        with self._open() as db:
            row = db.execute("select close from daily where symbol=? and day<? order by day desc limit 1", (symbol, before.isoformat())).fetchone()
        return row[0] if row else None

    def coverage(self) -> dict:
        with self._open() as db:
            first, last, n = db.execute("select min(day), max(day), count(*) from sessions where exchange='NSE' and found=1").fetchone()
            files = db.execute("select count(*) from sessions where found=1").fetchone()[0]
        return {"first": first, "last": last, "sessions": n, "files": files}

    def stamp(self) -> tuple[int, int]:
        """Changes whenever another file of closes, candles or volumes is stored."""
        with self._open() as db:
            return tuple(db.execute(f"select count(*) from {t} where found=1").fetchone()[0] for t in ("sessions", "candle_files"))

    def _latest(self, db: sqlite3.Connection, symbol: str) -> str:
        day = db.execute("select max(day) from chains where symbol=?", (symbol,)).fetchone()[0]
        if not day:
            raise DataUnavailable(f"There are no closing prices stored for {symbol}.")
        return day

    @staticmethod
    def _contracts(db: sqlite3.Connection, symbol: str, day: str) -> list[Contract]:
        row = db.execute("select contracts from chains where symbol=? and day=?", (symbol, day)).fetchone()
        return _unpack(row[0]) if row else []

    def _session_before(self, db: sqlite3.Connection, symbol: str, day: date) -> str | None:
        """The trading day before `day`, or None if a day in between was never checked."""
        held = dict(db.execute("select day, found from sessions where exchange=? and day<? order by day desc limit 15",
                               (exchange_of(symbol), day.isoformat())))
        for back in range(1, 12):
            d = day - timedelta(days=back)
            found = held.get(d.isoformat())
            if found or (found is None and d.weekday() < 5):
                return d.isoformat() if found else None
        return None

    def underlyings(self) -> list[Underlying]:
        with self._open() as db:
            day = (self._sessions(db, "NSE", 1) or [""])[0]
            found = {s for s, in db.execute("select distinct symbol from by_expiry where day=? or symbol='SENSEX'", (day,))}
        if not found:
            raise DataUnavailable("No prices are stored yet. Connect a broker, or download closing prices with: "
                                  "python -m app.fno.marketdata.eod")
        return [Underlying(s, "index") for s in INDICES if s in found] + \
               [Underlying(s, "stock") for s in sorted(found - set(INDICES))]

    def expiries(self, symbol: str) -> list[date]:
        with self._open() as db:
            return [date.fromisoformat(e) for e in sorted({c[0] for c in self._contracts(db, symbol, self._latest(db, symbol))})]

    def session_before(self, symbol: str, day: date) -> date | None:
        with self._open() as db:
            found = self._session_before(db, symbol, day)
        return date.fromisoformat(found) if found else None

    @staticmethod
    def _split(db: sqlite3.Connection, symbol: str, before: str, day: str) -> float:
        """How many shares one share became between two stored days, 1 almost always."""
        close = dict(db.execute("select day, close from daily where symbol=? and day in (?,?)", (symbol, before, day)))
        lots: dict[str, dict[str, int]] = {before: {}, day: {}}
        for d, e, lot in db.execute("select day, expiry, lot from by_expiry where symbol=? and day in (?,?)", (symbol, before, day)):
            lots[d][e] = lot
        return split_between(lots[before], close.get(before) or 0, lots[day], close.get(day) or 0)

    def contracts_before(self, symbol: str, expiry: date, day: date) -> dict[tuple[float, str], tuple[float | None, int]] | None:
        """(strike, right) -> (close, OI) at the close before `day`, on that day's share count. None when that close is not stored."""
        with self._open() as db:
            before = self._session_before(db, symbol, day)
            rows = before and self._contracts(db, symbol, before)
            n = self._split(db, symbol, before, day.isoformat()) if rows else 1.0
        held = [(k, s, close, oi) for e, k, s, close, _, oi, _ in rows or () if e == expiry.isoformat()]
        if n != 1:
            held = [(round(round(k / n / 0.05) * 0.05, 2), s, close and close / n, round(oi * n)) for k, s, close, oi in held]
        return {(k, s): (close, oi) for k, s, close, oi in held} or None

    def chain(self, symbol: str, expiry: date) -> ChainSnapshot:
        with self._open() as db:
            d = self._latest(db, symbol)
            rows = sorted(c[1:] for c in self._contracts(db, symbol, d) if c[0] == expiry.isoformat())
            spot, future, future_expiry = db.execute("select close, future, future_expiry from daily where symbol=? and day=?",
                                                     (symbol, d)).fetchone()
            before_day = self._session_before(db, symbol, date.fromisoformat(d))
            prev = db.execute("select close from daily where symbol=? and day=?", (symbol, before_day)).fetchone()
            if prev and before_day:
                prev = (prev[0] / self._split(db, symbol, before_day, d),)
            today = db.execute("select open, high, low from candles where symbol=? and day=?", (symbol, d)).fetchone()
            vix = dict(db.execute("select day, close from candles where symbol=? and day in (?,?)", (VIX, d, before_day)))
        if not rows:
            raise DataUnavailable(f"There are no closing prices stored for {symbol} expiring {expiry:%d %b %Y}.")
        day = date.fromisoformat(d)
        before = self.contracts_before(symbol, expiry, day)
        quotes = []
        for k, side, close, volume, oi, lot in rows:
            prev_close, prev_oi = (before or {}).get((k, side), (None, 0 if before else None))
            quotes.append(OptionQuote(
                symbol=f"{symbol} {expiry:%d%b%y} {k:g} {side}".upper(), strike=k, right=side, lot_size=lot, ltp=close,
                bid=None, ask=None, volume=volume, oi=oi, prev_close=prev_close, prev_oi=prev_oi))
        return _closing_chain(
            symbol, day, expiry, spot, quotes, expiries=tuple(self.expiries(symbol)), prev_close=prev[0] if prev else None,
            today=today, vix=vix.get(d), vix_prev=vix.get(before_day),
            before=(date.fromisoformat(before_day), {k: c for k, (c, _) in before.items() if c}) if before else None,
            future=Future(f"{symbol} FUT", future, date.fromisoformat(future_expiry)) if future else None)

    def contract_closes(self, symbol: str, wanted: list[tuple[str, float, str]], since: str) -> list[tuple]:
        """[(day, front future, its expiry, [close per (expiry, strike, right)])], oldest first. A contract that did not trade that day is None."""
        with self._open() as db:
            futures = {d: rest for d, *rest in db.execute("select day, future, future_expiry from daily where symbol=? and day>=?", (symbol, since))}
        out = []
        for d, rows in self.contracts(symbol, since).items():
            held = {(e, k, s): close for e, k, s, close, *_ in rows}
            out.append((d, *futures.get(d, (None, None)), [held.get(w) for w in wanted]))
        return out

    def futures(self, symbol: str) -> list[Future]:
        """The nearest future only: the files' later months are not stored."""
        with self._open() as db:
            rows = db.execute("select day, future, future_expiry, future_oi from daily where symbol=? order by day desc limit 2",
                              (symbol,)).fetchall()
            lot = rows and db.execute("select lot from by_expiry where symbol=? and day=? order by expiry limit 1",
                                      (symbol, rows[0][0])).fetchone()
            n = self._split(db, symbol, rows[1][0], rows[0][0]) if len(rows) > 1 else 1.0
        if not rows or not rows[0][1] or not lot:
            raise DataUnavailable(f"There is no futures price stored for {symbol}.")
        (_, price, expiry, oi), before = rows[0], rows[1] if len(rows) > 1 else None
        return [Future(f"{symbol} FUT", price, date.fromisoformat(expiry), lot[0],
                       before[1] / n if before and before[1] and before[2] == expiry else None, oi)]

    def close_on(self, symbol: str, day: date) -> float | None:
        """The cash price at the close of `day`, which is what contracts expiring that day settle at."""
        with self._open() as db:
            row = db.execute("select close from daily where symbol=? and day=?", (symbol, day.isoformat())).fetchone()
        return row[0] if row else None

    def daily(self, symbol: str | None = None, since: str = "") -> dict[str, list[tuple]]:
        """symbol -> [(day, close, future OI)], oldest first."""
        out: dict[str, list[tuple]] = defaultdict(list)
        with self._open() as db:
            for s, *row in db.execute("select symbol, day, close, future_oi from daily where (? is null or symbol=?) and day>=? "
                                      "order by symbol, day", (symbol, symbol, since)):
                out[s].append(tuple(row))
        return out

    def contracts_on(self, symbol: str, day: str) -> list[Contract]:
        """Every contract at the close of one stored day."""
        with self._open() as db:
            return self._contracts(db, symbol, day)

    def contracts(self, symbol: str, since: str = "") -> dict[str, list[Contract]]:
        """day -> every contract at that close, oldest day first."""
        with self._open() as db:
            days = db.execute("select day, contracts from chains where symbol=? and day>=? order by day", (symbol, since)).fetchall()
        return {d: _unpack(packed) for d, packed in days}

    def ending(self, symbol: str, since: str = "") -> dict[str, list[Contract]]:
        """day -> the options that expired on it, with the last trade as their price."""
        with self._open() as db:
            days = db.execute("select day, contracts from ending where symbol=? and day>=? order by day", (symbol, since)).fetchall()
        return {d: _unpack(packed) for d, packed in days}

    def futures_by_month(self, symbol: str, since: str = "") -> dict[str, dict[str, tuple[float, int]]]:
        """day -> expiry -> (price, open interest) of every future, oldest day first. One on its last day is in it too."""
        out: dict[str, dict[str, tuple[float, int]]] = defaultdict(dict)
        with self._open() as db:
            for d, e, price, oi in db.execute("select day, expiry, price, oi from futures where symbol=? and day>=? order by day, expiry", (symbol, since)):
                out[d][e] = (price, oi)
        return dict(out)

    def front_futures(self, symbol: str, since: str = "") -> dict[str, float]:
        """day -> the price of the nearest future."""
        with self._open() as db:
            return {d: p for d, p in db.execute("select day, future from daily where symbol=? and day>=? and future>0", (symbol, since))}

    def bars(self, symbol: str) -> list[tuple]:
        """[(day, high, low, close)] of the cash price, oldest first; high and low come from the future."""
        with self._open() as db:
            return db.execute("select day, high, low, close from daily where symbol=? order by day", (symbol,)).fetchall()

    def by_expiry(self, symbol: str | None = None, since: str = "") -> dict[str, list[tuple]]:
        """symbol -> [(day, expiry, lot, strike, iv, straddle, call OI, put OI, volume)], oldest first."""
        out: dict[str, list[tuple]] = defaultdict(list)
        with self._open() as db:
            for s, *row in db.execute("select symbol, day, expiry, lot, strike, iv, straddle, call_oi, put_oi, volume from by_expiry "
                                      "where (? is null or symbol=?) and day>=? order by symbol, day, expiry", (symbol, symbol, since)):
                out[s].append(tuple(row))
        return out


def main() -> None:
    p = argparse.ArgumentParser(prog="python -m app.fno.marketdata.eod", description="Download F&O closing prices from NSE and BSE.")
    p.add_argument("--sessions", type=int, default=250, help="how many trading days back to go (about 1.5 MB each)")
    p.add_argument("--data", type=Path, default=DATA, help="folder with the F&O data files")
    args = p.parse_args()
    store = EodStore(args.data / "eod.sqlite")
    store.fill(datetime.now(IST), args.sessions, ProcessPoolExecutor, print)
    store.refill(datetime.now(IST), pool_type=ProcessPoolExecutor, log=print)
    c = store.coverage()
    print(f"{c['sessions']} NSE sessions stored, {c['first']} to {c['last']}")


if __name__ == "__main__":
    main()
