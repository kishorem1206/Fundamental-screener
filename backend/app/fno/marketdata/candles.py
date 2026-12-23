"""One-minute candles, stored per symbol. Every longer timeframe is built from these.

Fill a symbol from Kite (needs a login in the dashboard first):
    python -m app.fno.marketdata.candles RELIANCE INFY --days 365
"""
from __future__ import annotations

import argparse
import os
import re
from dataclasses import dataclass, fields
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np

from .. import DATA
from ..analysis.pricing import IST
from .models import DataUnavailable

DAY = 1440  # minutes
_SYMBOL = re.compile(r"[A-Z0-9&_-]{1,30}")


def ist_minute(when: datetime) -> int:
    """Minutes since 1970 on an Indian clock: `// DAY` is the date and `% DAY` the time of day."""
    local = when.astimezone(IST).replace(tzinfo=None)
    return int((local - datetime(1970, 1, 1)).total_seconds() // 60)


def day_of(minute: int) -> date:
    return date(1970, 1, 1) + timedelta(days=int(minute) // DAY)


def when_of(minute: int) -> datetime:
    return datetime(1970, 1, 1, tzinfo=IST) + timedelta(minutes=int(minute))


@dataclass(frozen=True)
class Candles:
    start: np.ndarray  # IST minute at which the candle opens, ascending
    open: np.ndarray
    high: np.ndarray
    low: np.ndarray
    close: np.ndarray
    volume: np.ndarray

    def __len__(self) -> int:
        return len(self.start)

    def where(self, keep: np.ndarray) -> "Candles":
        return Candles(*(getattr(self, f.name)[keep] for f in fields(self)))

    @classmethod
    def of(cls, rows: list[tuple]) -> "Candles":
        """rows: (time, open, high, low, close, volume), in any order."""
        a = np.array([(ist_minute(t), o, h, lo, c, v or 0) for t, o, h, lo, c, v in rows], dtype=float).reshape(-1, 6)
        a = a[np.argsort(a[:, 0], kind="stable")]
        return cls(a[:, 0].astype(np.int64), *a[:, 1:].T)


def merge(old: Candles, new: Candles) -> Candles:
    """Both sets together; where a minute is in both, the newer copy wins."""
    joined = Candles(*(np.concatenate([getattr(new, f.name), getattr(old, f.name)]) for f in fields(Candles)))
    _, first = np.unique(joined.start, return_index=True)
    return joined.where(first)


class CandleStore:
    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def _file(self, symbol: str) -> Path:
        if not _SYMBOL.fullmatch(symbol):
            raise DataUnavailable("That is not a valid symbol.")
        return self.folder / f"{symbol}.npz"

    def symbols(self) -> list[str]:
        return sorted(p.stem for p in self.folder.glob("*.npz"))

    def load(self, symbol: str) -> Candles | None:
        try:
            with np.load(self._file(symbol)) as z:
                return Candles(*(z[f.name] for f in fields(Candles)))
        except FileNotFoundError:
            return None

    def add(self, symbol: str, new: Candles) -> Candles:
        old = self.load(symbol)
        both = merge(old, new) if old else merge(new, new)
        self.folder.mkdir(parents=True, exist_ok=True)
        part = self._file(symbol).with_suffix(f".{os.getpid()}.part")
        with part.open("wb") as f:
            np.savez_compressed(f, **{x.name: getattr(both, x.name) for x in fields(Candles)})
        os.replace(part, self._file(symbol))
        return both

    def top_up(self, symbol: str, source, now: datetime, days: int) -> Candles:
        """Fetch what is missing up to `now`; a symbol not held yet gets its last `days` days.
        The minute still being traded is left out, because its close is not final."""
        held = self.load(symbol)
        since = now.date() - timedelta(days=days)
        if held is not None and len(held) and day_of(held.start[0]) <= since + timedelta(days=5):
            since = day_of(held.start[-1])
        new = Candles.of(source.candles(symbol, since, now.date()))
        new = new.where(new.start + 1 <= ist_minute(now))
        if not len(new) and held is None:
            raise DataUnavailable(f"Kite has no intraday candles for {symbol}.")
        return self.add(symbol, new) if len(new) else held


def main() -> None:
    from .. import accounts
    from .kite import KiteData

    p = argparse.ArgumentParser(prog="python -m app.fno.marketdata.candles", description="Download one-minute candles from Kite.")
    p.add_argument("symbols", nargs="+")
    p.add_argument("--days", type=int, default=365)
    p.add_argument("--data", type=Path, default=DATA, help="folder with the F&O data files")
    args = p.parse_args()
    kite = KiteData(accounts.saved("KITE"), DATA / "cache")
    if not kite.gives_prices:
        raise SystemExit("Log in to Kite first, with a key that has Zerodha's market-data plan.")
    store = CandleStore(args.data / "intraday")
    for symbol in args.symbols:
        c = store.top_up(symbol, kite, datetime.now(IST), args.days)
        print(f"{symbol}: {len(c):,} candles, {day_of(c.start[0])} to {day_of(c.start[-1])}")


if __name__ == "__main__":
    main()
