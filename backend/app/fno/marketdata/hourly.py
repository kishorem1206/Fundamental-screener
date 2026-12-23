"""Hourly candles of every share with options, from Kite, for the hourly technical signals.

Kite gives one symbol per request and three requests a second, so the first load takes over a minute and runs in the
background. Nothing is kept on disk.
"""
from __future__ import annotations

import threading
from datetime import date, datetime, timedelta

from ..analysis.pricing import IST
from .models import DataUnavailable

DAYS = 60  # calendar days: 200 hourly candles are about 29 sessions
Bar = tuple[float, float, float, float]


class HourlyCandles:
    def __init__(self) -> None:
        self._bars: dict[str, dict[str, Bar]] = {}
        self._lock = threading.Lock()
        self._running, self._until, self._done, self._total = False, "", 0, 0
        self.error: str | None = None

    def read(self, kite, symbols: list[str], now: datetime) -> tuple[dict[str, list[tuple[str, Bar]]], dict | None]:
        """(symbol -> [(start, candle)], progress while loading). Asks Kite again once another hour is over."""
        now = now.astimezone(IST)
        until = _finished(now)
        with self._lock:
            if not self._running and self._until != until:
                self._running, self._done, self._total, self.error = True, 0, len(symbols), None
                threading.Thread(target=self._load, args=(kite, symbols, now, until), daemon=True).start()
            return {s: sorted(b.items()) for s, b in self._bars.items()}, {"done": self._done, "total": self._total} if self._running else None

    def _load(self, kite, symbols: list[str], now: datetime, until: str) -> None:
        try:
            tokens = {s: q["token"] for s, q in kite.days(symbols).items() if q["token"]}
            self._total = len(tokens)
            for s, token in tokens.items():
                held = self._bars.get(s, {})
                since = date.fromisoformat(max(held)[:10]) if held else now.date() - timedelta(days=DAYS)
                fresh = {t.astimezone(IST).isoformat()[:16]: tuple(bar) for t, *bar in kite.hours(token, since, now.date())}
                merged = {**held, **{t: b for t, b in fresh.items() if t <= until}}
                with self._lock:
                    self._bars[s] = merged
                    self._done += 1
            self._until = until
        except DataUnavailable as e:
            self.error, self._until = str(e), until  # asked again in the next hour, or after a restart
        finally:
            self._running = False


def _finished(now: datetime) -> str:
    """Start of the latest hourly candle that is over. They start at 9:15; the last one of a day, 15:15, lasts 15 minutes."""
    opened = now.replace(hour=9, minute=15, second=0, microsecond=0)
    if now >= opened.replace(hour=15, minute=30):
        return opened.replace(hour=15).isoformat()[:16]
    whole = int((now - opened).total_seconds() // 3600)
    return (opened + timedelta(hours=whole - 1)).isoformat()[:16] if whole >= 1 else (opened - timedelta(days=1)).replace(hour=15).isoformat()[:16]
