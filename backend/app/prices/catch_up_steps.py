"""Which steps of the evening update (live.py, CATCH_UP) are finished for the newest NSE session, so that one which
failed or was cut off is run again at the next check (user, 25 Dec 2026).

Kept in cache/catch_up_steps.json so it survives a restart: {"session": day, "done": [steps], "failed": {step: times}}.
A new session starts an empty list. A step that fails is tried `MAX_FAILURES` times for a session, then left until the
next one. One cut off by a restart is in neither list, so it runs again and does not use up a try.

Every step reads what the ones before it wrote, and which of them it needs has not been checked one by one (as in
app/jobs/nightly.py). So when a step is run again, every step after it is run again too.
"""
from __future__ import annotations

import fcntl
import json
import os
from contextlib import contextmanager
from datetime import date
from pathlib import Path

from app.jobs import lock

PATH = Path(__file__).resolve().parents[2] / "cache" / "catch_up_steps.json"
MAX_FAILURES = 3


class Steps:
    def __init__(self, session: date, order: tuple[str, ...], path: Path | None = None):
        self.path, self.order, self.session = path or PATH, order, session.isoformat()
        try:
            kept = json.loads(self.path.read_text())
            kept = kept if kept["session"] == self.session else {}
            self.done, self.failed = set(kept.get("done", [])), dict(kept.get("failed", {}))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):   # none yet, or unreadable: every step is run
            self.done, self.failed = set(), {}

    def _given_up(self, step: str) -> bool:
        return self.failed.get(step, 0) >= MAX_FAILURES

    def missing(self) -> list[str]:
        """The first unfinished step and every step after it, in order, without those given up on."""
        first = next((i for i, s in enumerate(self.order) if s not in self.done and not self._given_up(s)), None)
        return [] if first is None else [s for s in self.order[first:] if not self._given_up(s)]

    def start(self, steps: list[str]) -> None:
        """These are about to run: none of them counts as finished until it has."""
        self.done -= set(steps)
        self._save()

    def record(self, step: str, ok: bool) -> None:
        if ok:
            self.done.add(step)
        else:
            self.failed[step] = self.failed.get(step, 0) + 1
        self._save()

    def _save(self) -> None:
        self.path.parent.mkdir(exist_ok=True)
        new = self.path.with_suffix(".tmp")
        new.write_text(json.dumps({"session": self.session, "done": [s for s in self.order if s in self.done], "failed": self.failed}))
        os.replace(new, self.path)


@contextmanager
def alone(directory: Path | None = None):
    """Yields a file handle to pass on to each step's process, or None when a step is still running. The steps hold the
    lock too: a step left running when the backend restarts keeps it until it ends, so it never gets a second copy."""
    folder = Path(directory or lock.LOCK_DIR)
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / "catch_up_steps.lock", "w") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield None
            return
        yield fh
