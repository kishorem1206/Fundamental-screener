"""How a job's step tells how far it is (app/jobs/steps.py reads it and keeps it for the Background jobs page).

A step prints a line that only its runner sees; started by hand it prints nothing extra. Steps that already print
"...600/2624" need nothing from here.
"""
from __future__ import annotations

import os
import time
from collections.abc import Collection, Iterator
from typing import TypeVar

T = TypeVar("T")
ENV = "JOB_STEP"                  # set by steps.py for the process it starts
MARK = "@progress"
EVERY = 1.0                       # seconds between two lines


def tell(done: int, total: int, unit: str = "stocks") -> None:
    if os.environ.get(ENV):
        print(f"{MARK} {done} {total} {unit}", flush=True)


def each(items: Collection[T], unit: str = "stocks", total: int | None = None) -> Iterator[T]:
    """The same items, telling about once a second how many are finished."""
    total, last = len(items) if total is None else total, 0.0
    for n, x in enumerate(items):
        now = time.monotonic()
        if now - last >= EVERY:
            tell(n, total, unit)
            last = now
        yield x
    tell(total, total, unit)
