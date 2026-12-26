"""Small HTTP helper shared by the broker clients (standard library only)."""
from __future__ import annotations

import gzip
import json
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass


@dataclass(frozen=True)
class Response:
    status: int
    body: bytes

    def json(self) -> dict:
        try:
            out = json.loads(self.body)
        except ValueError:
            return {}
        return out if isinstance(out, dict) else {}


def fetch(method: str, url: str, headers: dict[str, str], body: bytes | None = None,
          timeout: float = 20) -> Response:
    """Return the response whatever its status; raise OSError only if there was none."""
    req = urllib.request.Request(url, data=body, method=method,
                                 headers={"Accept-Encoding": "gzip", "User-Agent": "optionsbot", **headers})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            status, raw = r.status, r.read()
    except urllib.error.HTTPError as e:
        status, raw = e.code, e.read()
    return Response(status, gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)


class Throttle:
    """Keeps calls at least `gap` seconds apart across threads."""

    def __init__(self, gap: float) -> None:
        self.gap, self._next, self._lock = gap, 0.0, threading.Lock()

    def wait(self) -> None:
        with self._lock:
            pause = self._next - time.monotonic()
            if pause > 0:
                time.sleep(pause)
            self._next = time.monotonic() + self.gap

    def hold(self, seconds: float) -> None:
        """Nothing more for this long: the other side said it was too much."""
        with self._lock:
            self._next = max(self._next, time.monotonic() + seconds)
