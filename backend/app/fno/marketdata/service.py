"""Chooses where data comes from: Kite first, Dhan if Kite fails, closing prices if neither gives prices.

Closing prices never stand in for a live feed that broke: a connected broker that fails
raises an error instead, so an old price cannot be mistaken for a current one.
"""
from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date

from .dhan import DhanData
from .eod import EodStore
from .kite import KiteData
from .models import ChainSnapshot, DataUnavailable, Future, MarketData, Underlying


@dataclass(frozen=True)
class Result:
    chain: ChainSnapshot
    notes: tuple[str, ...]  # why a preferred source was skipped
    oi_baseline: dict[str, int]
    oi_basis: str | None  # what OI change is measured from


class MarketService:
    def __init__(self, kite: KiteData | None, dhan: DhanData | None, eod: EodStore,
                 ttl: float = 3.0, monotonic: Callable[[], float] = time.monotonic) -> None:
        self.kite, self.dhan, self.eod = kite, dhan, eod
        self._ttl, self._mono = ttl, monotonic
        self._cache: dict[tuple[str, date], tuple[float, Result]] = {}
        self._futures: dict[str, tuple[float, list[Future]]] = {}
        self._baseline: dict[tuple, tuple[str, dict[str, int]]] = {}
        self._lock = threading.Lock()

    def _first(self, ask: Callable[[MarketData], object]) -> tuple[object, list[str]]:
        live = [p for p in (self.kite, self.dhan) if p and p.gives_prices]
        if not live:
            return ask(self.eod), []
        failures = []
        for provider in live:
            try:
                return ask(provider), failures
            except DataUnavailable as e:
                if provider.gives_prices:      # otherwise it has just said that its login or plan does not cover prices
                    failures.append(str(e))
        if not failures:
            return ask(self.eod), []
        raise DataUnavailable(" ".join(failures))

    def underlyings(self) -> list[Underlying]:
        return self._first(lambda p: p.underlyings())[0]  # type: ignore[return-value]

    def expiries(self, symbol: str) -> list[date]:
        return self._first(lambda p: p.expiries(symbol))[0]  # type: ignore[return-value]

    def chain(self, symbol: str, expiry: date) -> Result:
        # One lock for all chains: brokers limit requests per account, not per symbol.
        with self._lock:
            held = self._cache.get((symbol, expiry))
            if held and self._mono() - held[0] < self._ttl:
                return held[1]
            chain, notes = self._first(lambda p: p.chain(symbol, expiry))
            assert isinstance(chain, ChainSnapshot)
            chain, basis, baseline = self._with_previous_oi(chain)
            result = Result(chain, tuple(notes), baseline, basis)
            self._cache[symbol, expiry] = (self._mono(), result)
            return result

    def futures(self, symbol: str) -> list[Future]:
        with self._lock:
            held = self._futures.get(symbol)
            if not held or self._mono() - held[0] >= self._ttl:
                if not (self.kite and self.kite.gives_prices) and self.dhan and self.dhan.gives_prices:
                    # Dhan's feed has no futures, so these are the last closes, and say so beside its live options.
                    found = [replace(f, note="Last close: Dhan gives no live futures prices.") for f in self.eod.futures(symbol)]
                else:
                    found = self._first(lambda p: p.futures(symbol))[0]
                held = self._futures[symbol] = (self._mono(), found)  # type: ignore[assignment]
            return held[1]

    def _with_previous_oi(self, chain: ChainSnapshot) -> tuple[ChainSnapshot, str | None, dict[str, int]]:
        """Yesterday's OI from the feed, else from the exchange files, else count from our first look."""
        if any(q.prev_oi is not None for q in chain.quotes):
            return chain, "the previous close", {}
        if not chain.live:
            return chain, None, {}
        day = chain.captured_at.date()
        if held := self.eod.contracts_before(chain.underlying, chain.expiry, day):
            quotes = tuple(replace(q, prev_oi=held.get((q.strike, q.right), (None, 0))[1]) for q in chain.quotes)
            last = self.eod.session_before(chain.underlying, day)
            before = (last, {k: close for k, (close, _) in held.items() if close}) if last else None
            return replace(chain, quotes=quotes, before=before), "the previous close", {}
        since, baseline = self._baseline.setdefault(
            (chain.source, chain.underlying, chain.expiry, day),
            (f"{chain.captured_at:%H:%M} today", {q.symbol: q.oi for q in chain.quotes}))
        return chain, since, baseline

    def forget(self) -> None:
        with self._lock:
            self._cache.clear()
            self._futures.clear()
