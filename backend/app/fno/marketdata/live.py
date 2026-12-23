"""Boards for the time charts: one point a day from stored closes, or one per candle from Kite.

Kite gives past candles one contract at a time, three a second, and a NIFTY expiry has over 300 contracts.
So the strikes near the price come first, then the contracts that hold nearly all of the open interest. The
rest keep the open interest of the last close. After that each new point comes from ordinary quotes.
"""
from __future__ import annotations

import threading
import time
from bisect import bisect_left
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from itertools import groupby

import numpy as np

from ..analysis.history import split_factors
from ..analysis.pricing import IST, years_to_expiry
from ..analysis.timecharts import SIDES, Board, Money, Slice
from .candles import DAY, day_of, ist_minute, when_of
from .eod import VIX, EodStore
from .models import DataUnavailable
from .service import MarketService

EVERY = {"1m": (1, 1), "5m": (5, 3), "15m": (15, 8), "30m": (30, 15), "1h": (60, 30)}  # minutes, sessions shown
OPEN, CLOSE = 9 * 60 + 15, 15 * 60 + 30
SHARE = 0.97  # of an expiry's open interest whose history is fetched
GAP = 0.35  # seconds between requests for candles, for the time left
KEEP = 4  # symbol and interval pairs held in memory
Key = tuple[str, float, str]  # expiry, strike, CE | PE | FUT


def daily_board(eod: EodStore, symbol: str, since: str = "") -> Board:
    """One point per stored close. Old prices and strikes are on today's share count."""
    daily, by_expiry = eod.daily(symbol).get(symbol, []), eod.by_expiry(symbol).get(symbol, [])
    if not daily:
        raise DataUnavailable(f"There is no price history stored for {symbol}.")
    factors = split_factors(daily, by_expiry)
    contracts, ending, vix = eod.contracts(symbol, since), eod.ending(symbol, since), eod.candles(VIX)
    start = bisect_left([d[0] for d in daily], since)
    days, factor = [d[0] for d in daily[start:]], factors[start:]
    closes = [d[1] * f for d, f in zip(daily, factors)]
    stored = {(d, e): (strike, iv) for d, e, _, strike, iv, *_ in by_expiry if d >= since}
    nearest: dict[str, str] = {}
    for d, e in stored:
        if e > d and (d not in nearest or e < nearest[d]):
            nearest[d] = e
    held: dict[tuple[int, str], Slice | None] = {}

    def cut(t: int, expiry: str) -> Slice | None:
        if (t, expiry) not in held:
            f = factor[t]
            rows = [(round(k * f / 0.05) * 0.05, SIDES.index(s), close, volume, oi)
                    for e, k, s, close, volume, oi, _ in (ending if expiry == days[t] else contracts).get(days[t], ()) if e == expiry]
            held[t, expiry] = _slice(rows, f) if rows else None
        return held[t, expiry]

    def years(t: int, expiry: str) -> float:
        return years_to_expiry(when_of(_minute(days[t]) + CLOSE), date.fromisoformat(expiry))

    def known(t: int, expiry: str) -> Money | None:
        strike, iv = stored.get((days[t], expiry), (None, None))
        if strike is None:
            return None
        s, k = cut(t, expiry), round(strike * factor[t] / 0.05) * 0.05
        i = s.find(k) if s else None
        # Parity at this one strike is enough to tell which side of it is out of the money.
        return Money(k, iv, k + float(s.price[i, 0] - s.price[i, 1])) if i is not None and np.isfinite(s.price[i]).all() else None

    listed: dict[str, list[str]] = defaultdict(list)
    for d, e in stored:
        listed[d].append(e)
    for d in ending:
        listed[d].append(d)
    months, front = eod.futures_by_month(symbol, since), eod.front_futures(symbol, since)
    by_month = [{e: oi / f for e, (_, oi) in months[d].items()} if d in months else None for d, f in zip(days, factor)]

    return Board(at=days, day=days, spot=closes[start:], spot_before=[None, *closes][start:start + len(days)],
                 vix=[vix[d][3] if d in vix else None for d in days], nearest=[nearest.get(d) for d in days], slice=cut,
                 before=lambda t, e: cut(t - 1, e) if t else None, years=years, known=known,
                 futures={"all": [d[2] or None for d in daily[start:]]}, future=[front[d] * f if d in front else None for d, f in zip(days, factor)],
                 listed=[sorted(listed[d]) for d in days], months=by_month)


def _slice(rows: list[tuple], f: float) -> Slice:
    strikes = np.array(sorted({r[0] for r in rows}))
    price, volume, oi = np.full((len(strikes), 2), np.nan), np.zeros((len(strikes), 2)), np.zeros((len(strikes), 2))
    at = np.searchsorted(strikes, [r[0] for r in rows])
    for i, (_, side, close, v, o) in zip(at, rows):
        price[i, side], volume[i, side], oi[i, side] = close * f if close else np.nan, v / f, o / f
    return Slice(strikes, price, volume, oi)


def _minute(day: str) -> int:
    return (date.fromisoformat(day) - date(1970, 1, 1)).days * DAY


@dataclass
class _Track:
    """One contract, index or share: candles from Kite, then what later quotes said."""
    start: np.ndarray
    close: np.ndarray
    volume: np.ndarray
    oi: np.ndarray
    upto: int  # the interval in which it was last brought up to date
    tail: dict[int, tuple[float | None, float | None, float]] = field(default_factory=dict)  # start -> price, day's volume, OI

    def on(self, axis: np.ndarray, sessions: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Price, volume and OI at each point. A price lasts until the next trade that day; OI lasts until it changes."""
        price, volume, oi = np.full(len(axis), np.nan), np.zeros(len(axis)), np.full(len(axis), np.nan)
        i = np.searchsorted(axis, self.start)
        ok = i < len(axis)
        ok[ok] &= axis[i[ok]] == self.start[ok]
        price[i[ok]], volume[i[ok]], oi[i[ok]] = self.close[ok], self.volume[ok], self.oi[ok]
        for m in sorted(self.tail):
            j = int(np.searchsorted(axis, m))
            if j < len(axis) and axis[j] == m:
                p, day_volume, o = self.tail[m]
                price[j], oi[j] = np.nan if p is None else p, o
                if day_volume is not None:
                    volume[j] = max(day_volume - volume[(sessions == sessions[j]) & (axis < m)].sum(), 0)
        for values, by_day in ((price, True), (oi, False)):
            last = np.where(np.isfinite(values), np.arange(len(axis)), -1)
            np.maximum.accumulate(last, out=last)
            fill = last >= 0
            if by_day:
                fill &= sessions[np.maximum(last, 0)] == sessions
            values[fill] = values[last[fill]]
        return price, volume, np.nan_to_num(oi)


@dataclass
class _Book:
    symbol: str
    minutes: int
    sessions: int
    tracks: dict[Key, _Track] = field(default_factory=dict)
    spot: _Track | None = None
    vix: _Track | None = None
    error: str | None = None
    full: dict[str, list[Key]] = field(default_factory=dict)  # expiry -> contracts whose history is fetched


@dataclass(frozen=True)
class Need:
    near: frozenset[str] = frozenset()  # expiries needing the strikes around the price
    full: frozenset[str] = frozenset()  # expiries needing all open interest
    legs: frozenset[Key] = frozenset()
    futures: frozenset[str] = frozenset()
    price_of: str | None = None  # the future whose price is wanted


@dataclass(frozen=True)
class Progress:
    done: int
    total: int
    seconds: int
    error: str | None
    near: frozenset[str]  # expiries that are ready
    full: frozenset[str]
    legs: frozenset[Key]


class LiveCharts:
    def __init__(self, service: MarketService, clock: Callable[[], datetime] | None = None) -> None:
        self.service, self._now = service, clock or (lambda: datetime.now(IST))
        self._books: dict[tuple[str, str], _Book] = {}
        self._lock = threading.RLock()
        self._jobs: tuple[_Book, list[tuple[Key, int]]] | None = None
        self._worker: threading.Thread | None = None

    # Time ------------------------------------------------------------------------------

    @staticmethod
    def _bucket(minute: int, step: int) -> int:
        """Start of the candle that `minute` falls in. Before the market opens, the last one of the weekday before."""
        day, tod = divmod(minute, DAY)
        if tod < OPEN:
            back = {0: 3, 6: 2}.get(day_of(minute).weekday(), 1)
            day, tod = day - back, CLOSE
        last = OPEN + (CLOSE - OPEN - 1) // step * step
        return day * DAY + min(OPEN + max(tod - OPEN, 0) // step * step, last)

    @staticmethod
    def _follows(a: int, b: int, step: int) -> bool:
        """Whether nothing is missing between intervals `a` and `b`."""
        return b - a <= step if a // DAY == b // DAY else False

    # Loading ---------------------------------------------------------------------------

    def _fetch(self, book: _Book, token: int, upto: int) -> _Track:
        today = day_of(upto)
        since = today - timedelta(days=book.sessions * 7 // 5 + 5)  # enough for weekends and a holiday or two
        rows = self.service.kite.past(token, book.minutes, since, today)
        a = np.array([(ist_minute(t), c, v, o) for t, c, v, o in rows], float).reshape(-1, 4)
        inside = (a[:, 0] % DAY >= OPEN) & (a[:, 0] % DAY < CLOSE)
        a = a[inside]
        return _Track(a[:, 0].astype(np.int64), a[:, 1], a[:, 2], a[:, 3], upto)

    def _run(self) -> None:
        while True:
            with self._lock:
                if not self._jobs or not self._jobs[1]:
                    self._worker = None
                    return
                book, queue = self._jobs
                key, token = queue.pop(0)
                upto = book.spot.upto
            try:
                track = self._fetch(book, token, upto)
            except DataUnavailable as e:  # such as a login that ended half way
                with self._lock:
                    book.error, self._jobs, self._worker = str(e), None, None
                return
            with self._lock:
                book.tracks[key] = track

    def _book(self, symbol: str, every: str) -> _Book:
        with self._lock:
            book = self._books.pop((symbol, every), None) or _Book(symbol, *EVERY[every])
            self._books[symbol, every] = book  # the newest comes last
            while len(self._books) > KEEP:
                self._books.pop(next(iter(self._books)))
        return book

    # Asking ----------------------------------------------------------------------------

    def board(self, symbol: str, every: str, need: Need, closes: Board) -> tuple[Board, Progress]:
        """`closes` is the daily board, for the figures at earlier closes."""
        kite = self.service.kite
        if not (kite and kite.gives_prices):
            raise DataUnavailable("Log in to Kite with a key that has Zerodha's market-data plan to see charts within the day.")
        book, step = self._book(symbol, every), EVERY[every][0]
        listed = [e.isoformat() for e in self.service.expiries(symbol)]
        using = {e: self.service.chain(symbol, date.fromisoformat(e)).chain
                 for e in sorted({*need.near, *need.full, *(k[0] for k in need.legs if k[2] != "FUT")} | set(listed[:1])) if e in listed}
        first = next(iter(using.values()))
        now = self._bucket(ist_minute(first.captured_at), step)
        trading = ist_minute(first.captured_at) % DAY >= OPEN

        if book.spot is None or not self._follows(book.spot.upto, now, step):
            tokens = kite.tokens(symbol)
            spot = self._fetch(book, tokens["spot"], now)
            if not len(spot.start):
                raise DataUnavailable(f"Kite has no candles for {symbol} yet.")
            book.vix = self._fetch(book, tokens["vix"], now) if "vix" in tokens else None
            book.spot = spot
        with self._lock:
            if trading:  # quotes from before the open belong to no candle
                self._note(book.spot, now, step, first.spot, None, 0)
                if book.vix and first.vix:
                    self._note(book.vix, now, step, first.vix, None, 0)
            for e, chain in using.items() if trading else ():
                for q in chain.quotes:
                    if track := book.tracks.get((e, q.strike, q.right)):
                        self._note(track, now, step, q.ltp, q.volume, q.oi)
            if trading and need.futures:
                for f in self.service.futures(symbol):
                    if track := book.tracks.get((f.expiry.isoformat(), 0.0, "FUT")):
                        self._note(track, now, step, f.ltp, None, f.oi or 0)

        axis = np.union1d(book.spot.start, np.array(sorted(book.spot.tail), np.int64))
        days = axis // DAY
        axis = axis[days >= np.unique(days)[-book.sessions:][0]]
        sessions = axis // DAY
        prices = book.spot.on(axis, sessions)[0]
        low, high = float(np.nanmin(prices)), float(np.nanmax(prices))

        near = {e: self._around(using[e], low, high) for e in {*need.near, *need.full} if e in using}
        for e in need.full:
            if e in using and e not in book.full:
                ranked = sorted(using[e].quotes, key=lambda q: -q.oi)
                running = np.cumsum([q.oi for q in ranked])
                count = int(np.searchsorted(running, SHARE * running[-1])) + 1 if len(running) and running[-1] else 0
                book.full[e] = [(e, q.strike, q.right) for q in ranked[:count]]
        groups = [*(near[e] for e in sorted(near)), sorted(need.legs), [(e, 0.0, "FUT") for e in sorted(need.futures)],
                  *(book.full.get(e, []) for e in sorted(need.full))]
        wanted = list(dict.fromkeys(k for g in groups for k in g))
        with self._lock:
            ready = {k for k in wanted if k in book.tracks and self._follows(book.tracks[k].upto, now, step)}
            tokens = kite.contract_tokens(symbol) if len(ready) < len(wanted) else {}
            unlisted = {k for k in wanted if k not in ready and k not in tokens}
            queue = [(k, tokens[k]) for k in wanted if k not in ready and k not in unlisted]
            error, book.error = book.error, None
            self._jobs = (book, queue)
            if queue and not self._worker and not error:
                self._worker = threading.Thread(target=self._run, daemon=True)
                self._worker.start()
            tracks = {k: t for k, t in book.tracks.items() if k in ready}
        ok = ready | unlisted
        progress = Progress(len(ok), len(wanted), round(len(queue) * GAP), error,
                            frozenset(e for e in near if ok.issuperset(near[e])),
                            frozenset(e for e in need.full if e in near and ok.issuperset(book.full[e]) and ok.issuperset(near[e])),
                            frozenset(k for k in need.legs if k in ok))
        return self._lay_out(book, axis, sessions, prices, tracks, using, listed, closes, need, first.captured_at), progress

    def _note(self, track: _Track, now: int, step: int, price: float | None, volume: int | None, oi: int) -> None:
        if self._follows(track.upto, now, step):
            track.tail[now], track.upto = (price, volume, oi), now

    @staticmethod
    def _around(chain, low: float, high: float) -> list[Key]:
        """Strikes that could have been at the money while the price moved between `low` and `high`, and two more each side."""
        growth = float(np.exp(0.065 * years_to_expiry(chain.captured_at, chain.expiry)))
        strikes = sorted({q.strike for q in chain.quotes})
        a, b = bisect_left(strikes, low * 0.998), bisect_left(strikes, high * growth * 1.002)
        return [(chain.expiry.isoformat(), k, r) for k in strikes[max(a - 2, 0):b + 2] for r in SIDES]

    def _lay_out(self, book: _Book, axis: np.ndarray, sessions: np.ndarray, prices: np.ndarray, tracks: dict[Key, _Track], using: dict,
                 listed: list[str], closes: Board, need: Need, captured: datetime) -> Board:
        step, days = book.minutes, [day_of(m).isoformat() for m in axis]
        # Which stored close came before each session. Unknown if a day in between was never stored.
        place = {d: i for i, d in enumerate(closes.day)}
        was = {d: place.get(p.isoformat()) if (p := self.service.eod.session_before(book.symbol, date.fromisoformat(d))) else None for d in dict.fromkeys(days)}
        grids: dict[str, tuple] = {}

        def grid(e: str):
            if e not in grids:
                strikes = np.array(sorted({q.strike for q in using[e].quotes}))
                shape = (len(axis), len(strikes), 2)
                price, volume, oi = np.full(shape, np.nan), np.zeros(shape), np.zeros(shape)
                for d, some in groupby(range(len(axis)), key=lambda i: days[i]):  # small contracts: the close before
                    some = list(some)
                    old = closes.slice(was[d], e) if was[d] is not None else None
                    if old is not None:
                        i = np.searchsorted(old.strikes, strikes)
                        hit = (i < len(old.strikes)) & (np.abs(old.strikes[np.minimum(i, len(old.strikes) - 1)] - strikes) < 1e-6)
                        oi[some[0]:some[-1] + 1, hit] = old.oi[i[hit]]
                at = {k: i for i, k in enumerate(strikes.tolist())}
                for q in using[e].quotes:
                    i, side = at[q.strike], SIDES.index(q.right)
                    if track := tracks.get((e, q.strike, q.right)):
                        price[:, i, side], volume[:, i, side], oi[:, i, side] = track.on(axis, sessions)
                    else:
                        oi[-1, i, side] = q.oi
                grids[e] = strikes, price, volume, oi
            return grids[e]

        def cut(t: int, e: str) -> Slice | None:
            if e not in using:
                return None
            strikes, price, volume, oi = grid(e)
            return Slice(strikes, price[t], volume[t], oi[t])

        def years(t: int, e: str) -> float:
            end = min(int(axis[t]) + step, int(axis[t]) // DAY * DAY + CLOSE)
            return years_to_expiry(captured if t == len(axis) - 1 else when_of(end), date.fromisoformat(e))

        def before(t: int, e: str) -> Slice | None:
            return closes.slice(was[days[t]], e) if was[days[t]] is not None else None

        clean = lambda v: [float(x) if np.isfinite(x) else None for x in v]  # noqa: E731
        futures: dict[str, list] = defaultdict(list)
        for e in need.futures:
            if track := tracks.get((e, 0.0, "FUT")):
                futures[e] = [float(x) or None for x in track.on(axis, sessions)[2]]
        return Board(at=[when_of(m).isoformat() for m in axis], day=days, spot=clean(prices),
                     spot_before=[closes.spot[was[d]] if was[d] is not None else None for d in days],
                     vix=clean(book.vix.on(axis, sessions)[0]) if book.vix else [None] * len(axis),
                     nearest=[next((e for e in listed if e >= d), None) for d in days], slice=cut, before=before, years=years,
                     futures=dict(futures), intraday=True,
                     future=clean(track.on(axis, sessions)[0]) if (track := tracks.get((need.price_of, 0.0, "FUT"))) else None)


def wait(charts: LiveCharts, seconds: float = 5) -> None:
    """For tests: until nothing more is being fetched."""
    until = time.monotonic() + seconds
    while charts._worker and time.monotonic() < until:
        time.sleep(0.005)
