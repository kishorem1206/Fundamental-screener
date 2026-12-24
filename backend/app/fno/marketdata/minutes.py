"""Option prices saved minute by minute from NSE's website, and the charts within the day made from them.

NSE shows the option chain live but keeps no past minutes, so record.py saves them as they come. A file of its own holds
them: each minute is written complete while the market is open, and after the close a day is packed into one block for
every expiry, which holds only what changed from one minute to the next. Bid and ask are left out, because they would
double the size; volatility and Greeks are worked out from the price when needed.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import zlib
from collections import OrderedDict
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np

from ..analysis.pricing import IST, years_to_expiry
from ..analysis.timecharts import SIDES, Board, Slice
from .eod import EodStore
from .live import CLOSE, EVERY, OPEN
from .models import DataUnavailable

SECONDS = 86_400
MARKET = ""  # the block beside the expiries: the index, India VIX and the futures
SPOT, VIX = ("SPOT", ""), ("VIX", "")
CARRY = 180  # seconds. NSE's own time drifts, so now and then a clock minute has no new prices; a longer silence is a gap
KEEP = 365  # days
LARGE = 1_000_000_000  # bytes, above which the pages say so
SCHEMA = """
create table if not exists live(symbol text, name text, at int, body blob, primary key(symbol, name, at));
create table if not exists packed(symbol text, name text, day text, body blob, primary key(symbol, name, day));
"""
Key = tuple[float | str, str]  # (strike, CE or PE), (expiry, FUT), SPOT or VIX


def second_of(when: datetime) -> int:
    """Seconds since 1970 on an Indian clock: `// SECONDS` is the date and `% SECONDS` the time of day."""
    return int((when.astimezone(IST).replace(tzinfo=None) - datetime(1970, 1, 1)).total_seconds())


def when_of(second: int) -> datetime:
    return datetime(1970, 1, 1, tzinfo=IST) + timedelta(seconds=int(second))


def day_text(second: int) -> str:
    return (date(1970, 1, 1) + timedelta(days=int(second) // SECONDS)).isoformat()


def moment(day: str, minute: int) -> str:
    return (datetime.combine(date.fromisoformat(day), datetime.min.time(), IST) + timedelta(minutes=int(minute))).isoformat()


@dataclass(frozen=True)
class Block:
    """One expiry, or the market, at one or more moments."""
    lot: int
    at: np.ndarray  # seconds on an Indian clock, ascending
    keys: tuple[Key, ...]
    values: np.ndarray  # moment x key x (price in paise, volume of the day so far, open interest); the last two in lots

    @classmethod
    def of(cls, at: datetime, lot: int, rows: dict[Key, tuple[float | None, int, int]]) -> "Block":
        keys = tuple(sorted(rows, key=str))
        values = [(round((p or 0) * 100), v // lot, oi // lot) for p, v, oi in (rows[k] for k in keys)]
        return cls(lot, np.array([second_of(at)], np.int64), keys, np.array([values], np.int64).reshape(1, len(keys), 3))

    def same(self, other: "Block") -> bool:
        return (self.lot, self.keys) == (other.lot, other.keys) and np.array_equal(self.at, other.at) and np.array_equal(self.values, other.values)


def encode(b: Block) -> bytes:
    """Changes from one moment to the next, contract by contract, with equal bytes side by side so that they pack well."""
    change = np.diff(b.values, axis=0, prepend=0).transpose(2, 1, 0)
    small = change.astype("<i4")
    if not np.array_equal(small, change):
        raise ValueError("a figure is too large to save")
    head = json.dumps({"lot": b.lot, "at": np.diff(b.at, prepend=0).tolist(), "keys": b.keys}, separators=(",", ":")).encode()
    return zlib.compress(head + b"\n" + np.frombuffer(small.tobytes(), np.uint8).reshape(-1, 4).T.tobytes(), 9)


def decode(body: bytes) -> Block:
    head, _, rest = zlib.decompress(body).partition(b"\n")
    h = json.loads(head)
    at, keys = np.cumsum(np.array(h["at"], np.int64)), tuple((k, s) for k, s in h["keys"])
    small = np.frombuffer(np.frombuffer(rest, np.uint8).reshape(4, -1).T.tobytes(), "<i4").reshape(3, len(keys), len(at))
    return Block(h["lot"], at, keys, np.cumsum(small.transpose(2, 1, 0).astype(np.int64), axis=0))


def join(blocks: list[Block]) -> Block:
    """All moments and contracts together. Where a moment is in two, the later block wins; a contract not listed at a moment has zeros."""
    if len(blocks) == 1:
        return blocks[0]
    keys = tuple(sorted({k for b in blocks for k in b.keys}, key=str))
    place = {k: i for i, k in enumerate(keys)}
    at = np.unique(np.concatenate([b.at for b in blocks]))
    values = np.zeros((len(at), len(keys), 3), np.int64)
    for b in blocks:
        rows = np.searchsorted(at, b.at)
        values[rows] = 0
        values[np.ix_(rows, [place[k] for k in b.keys])] = b.values
    return Block(blocks[-1].lot, at, keys, values)


class MinuteStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    @contextmanager
    def _open(self) -> Iterator[sqlite3.Connection]:
        """One transaction, so a reader never sees a day half way between loose and packed."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path, timeout=20, isolation_level=None)
        try:
            db.execute("pragma journal_mode=wal")
            db.executescript(SCHEMA)
            db.execute("begin")
            yield db
            db.execute("commit")
        except BaseException:
            if db.in_transaction:
                db.execute("rollback")
            raise
        finally:
            db.close()

    # Writing ---------------------------------------------------------------------------

    def add(self, rows: Iterable[tuple[str, str, Block]]) -> int:
        """Saves (symbol, expiry or MARKET, one moment). Returns how many were new: NSE's page can be read twice between
        two updates. At the close the last answer counts, because the figures still settle."""
        new = 0
        with self._open() as db:
            for symbol, name, b in rows:
                at = int(b.at[0])
                how = "replace" if at % SECONDS >= CLOSE * 60 else "ignore"
                before = db.execute("select count(*) from live where symbol=? and name=? and at=?", (symbol, name, at)).fetchone()[0]
                db.execute(f"insert or {how} into live values(?,?,?,?)", (symbol, name, at, encode(b)))
                new += not before
        return new

    def pack(self, until: date) -> int:
        """Packs every loose day up to `until`. A day's loose minutes go only once its block has been read back and is the same."""
        end, done = (second_of(datetime.combine(until, datetime.min.time(), IST)) // SECONDS + 1) * SECONDS, 0
        with self._open() as db:
            sets = db.execute(f"select distinct symbol, name, at / {SECONDS} from live where at < ?", (end,)).fetchall()
        for symbol, name, n in sets:
            low, day = n * SECONDS, day_text(n * SECONDS)
            with self._open() as db:
                held = db.execute("select body from packed where symbol=? and name=? and day=?", (symbol, name, day)).fetchall()
                loose = db.execute("select body from live where symbol=? and name=? and at >= ? and at < ? order by at", (symbol, name, low, low + SECONDS)).fetchall()
                whole = join([decode(x) for (x,) in held + loose])
                db.execute("insert or replace into packed values(?,?,?,?)", (symbol, name, day, encode(whole)))
                back = db.execute("select body from packed where symbol=? and name=? and day=?", (symbol, name, day)).fetchone()[0]
                if not decode(back).same(whole):
                    raise ValueError(f"the packed copy of {symbol} {name} {day} is not the same, so nothing was deleted")
                db.execute("delete from live where symbol=? and name=? and at >= ? and at < ?", (symbol, name, low, low + SECONDS))
            done += 1
        return done

    def forget(self, before: date) -> int:
        """Deletes packed days before this one. The space is used again by later days."""
        with self._open() as db:
            return db.execute("delete from packed where day < ?", (before.isoformat(),)).rowcount

    # Reading ---------------------------------------------------------------------------

    def held(self, symbol: str) -> dict[str, dict[str, tuple]]:
        """day -> expiry or MARKET -> a mark that changes when more is saved."""
        out: dict[str, dict[str, tuple]] = {}
        if not self.path.exists():
            return out
        with self._open() as db:
            for name, day, size in db.execute("select name, day, length(body) from packed where symbol=?", (symbol,)):
                out.setdefault(day, {})[name] = (size, 0, 0)
            for name, n, count, last in db.execute(f"select name, at / {SECONDS}, count(*), max(at) from live where symbol=? group by 1, 2", (symbol,)):
                day = out.setdefault(day_text(n * SECONDS), {})
                day[name] = (day.get(name, (0,))[0], count, last)
        return dict(sorted(out.items()))

    def block(self, symbol: str, name: str, day: str) -> Block | None:
        low = second_of(datetime.combine(date.fromisoformat(day), datetime.min.time(), IST))
        with self._open() as db:
            bodies = db.execute("select body from packed where symbol=? and name=? and day=?", (symbol, name, day)).fetchall()
            bodies += db.execute("select body from live where symbol=? and name=? and at >= ? and at < ? order by at", (symbol, name, low, low + SECONDS)).fetchall()
        return join([decode(x) for (x,) in bodies]) if bodies else None

    def status(self) -> dict:
        """Since when prices are saved, the newest one, and the size on disk."""
        none = {"symbols": [], "since": None, "last": None, "days": 0, "bytes": 0, "large": False}
        if not self.path.exists():
            return none
        with self._open() as db:
            symbols = [s for (s,) in db.execute("select symbol from packed union select symbol from live")]
            days = {d for (d,) in db.execute("select distinct day from packed")} | {day_text(n * SECONDS) for (n,) in db.execute(f"select distinct at / {SECONDS} from live")}
            last = db.execute("select max(at) from live").fetchone()[0]
            if days and last is None:
                bodies = db.execute("select body from packed where name=? and day=?", (MARKET, max(days))).fetchall()
                last = max((int(decode(b).at[-1]) for (b,) in bodies), default=None)
        size = sum(p.stat().st_size for p in (self.path, self.path.with_name(self.path.name + "-wal")) if p.exists())
        return {**none, "bytes": size, "large": size > LARGE} if not days else {
            "symbols": sorted(symbols), "since": min(days), "last": when_of(last).isoformat() if last else None, "days": len(days), "bytes": size, "large": size > LARGE}


@dataclass(frozen=True)
class Sampled:
    """A block at the end of each interval of its day."""
    ok: np.ndarray  # whether anything was saved for that interval
    at: np.ndarray  # when the prices used are from
    keys: tuple[Key, ...]
    price: np.ndarray  # interval x key, NaN where the contract has not traded that day
    volume: np.ndarray  # in the interval, in shares
    oi: np.ndarray


def starts(step: int) -> np.ndarray:
    """Minute of the day at which each interval starts."""
    return np.arange(OPEN, CLOSE, step)


def sample(b: Block, step: int, traded: bool = True) -> Sampled:
    """`traded`: a price counts only once the contract has traded that day. The index and VIX have no volume."""
    begin = starts(step) * 60
    end, clock = np.minimum(begin + step * 60, CLOSE * 60), b.at % SECONDS
    i = np.searchsorted(clock, end, "left") - 1
    i[-1] = np.searchsorted(clock, end[-1], "right") - 1  # the last interval takes the close itself
    ok = (i >= 0) & (clock[np.maximum(i, 0)] >= begin)
    late = ~ok & (i >= 0) & (i + 1 < len(clock))  # nothing new in this interval, but NSE was only late: the prices before still stood
    ok[late] = clock[i[late] + 1] - clock[i[late]] <= CARRY
    now = b.values[np.maximum(i, 0)].astype(float)
    price, day_volume, oi = now[..., 0] / 100, now[..., 1] * b.lot, now[..., 2] * b.lot
    price[(price == 0) | ((day_volume == 0) if traded else False)] = np.nan
    volume, before = np.zeros_like(day_volume), None
    for j in np.nonzero(ok)[0]:
        if before is not None:
            volume[j] = np.maximum(day_volume[j] - before, 0)
        elif j == 0:  # otherwise saving began later in the day, and what was traded before has no time
            volume[j] = day_volume[j]
        before = day_volume[j]
    return Sampled(ok, b.at[np.maximum(i, 0)], b.keys, price, volume, oi)


class SavedCharts:
    """Boards for the time charts from saved minutes."""

    HELD = 240  # sampled days kept in memory

    def __init__(self, store: MinuteStore, eod: EodStore) -> None:
        self.store, self.eod = store, eod
        self._samples: OrderedDict[tuple, Sampled | None] = OrderedDict()
        self._lock = threading.Lock()

    def covers(self, symbol: str) -> bool:
        return any(MARKET in names for names in self.store.held(symbol).values())

    def _sample(self, symbol: str, name: str, day: str, step: int, mark: tuple) -> Sampled | None:
        key = (symbol, name, day, step)
        with self._lock:
            if (held := self._samples.get(key)) and held[0] == mark:
                self._samples.move_to_end(key)
                return held[1]
        b = self.store.block(symbol, name, day)
        made = sample(b, step, traded=name != MARKET) if b else None
        with self._lock:
            self._samples[key] = (mark, made)
            self._samples.move_to_end(key)
            while len(self._samples) > self.HELD:
                self._samples.popitem(last=False)
        return made

    def board(self, symbol: str, every: str, closes: Board) -> Board:
        """`closes` is the daily board, for the figures at earlier closes."""
        step, sessions = EVERY[every]
        held = {d: names for d, names in self.store.held(symbol).items() if MARKET in names}
        days = list(held)[-sessions:]
        market = {d: self._sample(symbol, MARKET, d, step, held[d][MARKET]) for d in days}
        points = [(d, int(j)) for d in days for j in np.nonzero(market[d].ok)[0]]
        if not points:
            raise DataUnavailable(f"No prices within the day are saved for {symbol} yet.")
        place = {d: i for i, d in enumerate(closes.day)}
        was = {d: place.get(p.isoformat()) if (p := self.eod.session_before(symbol, date.fromisoformat(d))) else None for d in days}
        grids: dict[str, tuple] = {}

        def grid(e: str) -> tuple:
            if e not in grids:
                have = {d: s for d in days if e in held[d] and (s := self._sample(symbol, e, d, step, held[d][e]))}
                strikes = np.array(sorted({k for s in have.values() for k, _ in s.keys}), float)
                shape = (len(points), len(strikes), 2)
                ok, price, volume, oi = np.zeros(len(points), bool), np.full(shape, np.nan), np.zeros(shape), np.zeros(shape)
                first = 0
                for d in days:
                    rows = [j for x, j in points[first:] if x == d]
                    if s := have.get(d):
                        t, i, side = slice(first, first + len(rows)), np.searchsorted(strikes, [k for k, _ in s.keys]), [SIDES.index(r) for _, r in s.keys]
                        ok[t] = s.ok[rows]
                        price[t, i, side], volume[t, i, side], oi[t, i, side] = s.price[rows], s.volume[rows], s.oi[rows]
                    first += len(rows)
                grids[e] = strikes, ok, price, volume, oi
            return grids[e]

        def cut(t: int, e: str) -> Slice | None:
            strikes, ok, price, volume, oi = grid(e)
            return Slice(strikes, price[t], volume[t], oi[t]) if ok[t] else None

        def line(key: Key, of: str) -> list[float | None]:
            column = {d: market[d].keys.index(key) if key in market[d].keys else None for d in days}
            values = [float(getattr(market[d], of)[j, column[d]]) if column[d] is not None else 0.0 for d, j in points]
            return [v if v and np.isfinite(v) else None for v in values]

        nearest = {d: min((e for e in held[d] if e and e >= d), default=None) for d in days}
        months = sorted({k for d in days for k, kind in market[d].keys if kind == "FUT"})
        prices = {e: line((e, "FUT"), "price") for e in months}
        front = {d: next((e for e in months if e >= d and (e, "FUT") in market[d].keys), None) for d in days}
        begin = starts(step)
        return Board(at=[moment(d, begin[j]) for d, j in points],
                     day=[d for d, _ in points], spot=line(SPOT, "price"), spot_before=[closes.spot[was[d]] if was[d] is not None else None for d, _ in points],
                     vix=line(VIX, "price"), nearest=[nearest[d] for d, _ in points], slice=cut,
                     before=lambda t, e: closes.slice(was[points[t][0]], e) if was[points[t][0]] is not None else None,
                     years=lambda t, e: years_to_expiry(when_of(market[points[t][0]].at[points[t][1]]), date.fromisoformat(e)),
                     futures={e: line((e, "FUT"), "oi") for e in months}, intraday=True,
                     future=[prices[front[d]][i] if front[d] else None for i, (d, _) in enumerate(points)])

    def closes(self, symbol: str, legs: list[tuple[str, float, str]], since: str, step: int = 15) -> tuple[list[tuple[str, list[float], float | None]], str | None]:
        """Moments when every leg (CE, PE or FUT, strike, expiry) had a price, with the price of a future beside them, and which one."""
        ends = min(e for *_, e in legs)
        out, beside = [], None
        begin = starts(step)
        for d, names in self.store.held(symbol).items():
            wanted = {MARKET, *(e for r, _, e in legs if r != "FUT")}
            if d < since or not wanted <= set(names):
                continue
            made = {n: self._sample(symbol, n, d, step, names[n]) for n in wanted}
            keys = [(e, "FUT") if r == "FUT" else (float(k), r) for r, k, e in legs]
            sets = [made[MARKET if r == "FUT" else e] for r, _, e in legs]
            if any(k not in s.keys for k, s in zip(keys, sets)):
                continue
            columns, m = [s.keys.index(k) for k, s in zip(keys, sets)], made[MARKET]
            beside = min((e for e, kind in m.keys if kind == "FUT" and e >= ends), default=beside)
            f = m.keys.index((beside, "FUT")) if (beside, "FUT") in m.keys else None
            for j in np.nonzero(np.logical_and.reduce([s.ok for s in sets]))[0]:
                prices = [float(s.price[j, i]) for s, i in zip(sets, columns)]
                if np.isfinite(prices).all():
                    future = float(m.price[j, f]) if f is not None else float("nan")
                    out.append((moment(d, begin[j]), prices, future if np.isfinite(future) else None))
        return out, beside
