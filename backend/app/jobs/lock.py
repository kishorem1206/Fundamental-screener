"""One lock across processes for the jobs that rebuild prices and the price-based pages (plan Phase 8).

The nightly chain (launchd, `scripts/scheduled/daily.sh`), the weekly chain and the backend's live catch-up and
recalculation (`app/prices/live.py`) run many of the same steps. Before Phase 8 each only kept itself from
running twice inside its own process, so the 20:30 chain could start while the backend was still catching up on
the evening's NSE file, and two copies of a step wrote the same tables at once.

The lock is an exclusive `fcntl.flock` on a file under `backend/.locks/`: the kernel releases it when the holding
process exits, however it exits, so a crash never leaves it stuck. The file also records who holds it (pid, job,
since) for the log line of whoever has to wait.
"""
from __future__ import annotations

import fcntl
import json
import os
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

LOCK_DIR = Path(__file__).resolve().parents[2] / ".locks"
PRICE_JOBS = "price_jobs"


class JobLock:
    def __init__(self, name: str = PRICE_JOBS, directory: Path | None = None):
        self.path = Path(directory or LOCK_DIR) / f"{name}.lock"
        self._fd: int | None = None

    def holder(self) -> dict | None:
        """Who holds (or last held) the lock, as written by them; None if never written or unreadable."""
        try:
            text = self.path.read_text().strip()
            return json.loads(text) if text else None
        except (OSError, ValueError):
            return None

    def acquire(self, job: str, wait_s: float = 0.0, poll_s: float = 5.0, on_wait=None) -> bool:
        """Take the lock for `job`. Waits up to `wait_s` seconds (0: try once). `on_wait(holder)` is called once,
        when the first try finds it held. Returns whether it was taken."""
        if self._fd is not None:
            raise RuntimeError("lock already held by this object")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o644)
        deadline = time.monotonic() + wait_s
        told = False
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if not told and on_wait is not None:
                    on_wait(self.holder())
                    told = True
                if time.monotonic() >= deadline:
                    os.close(fd)
                    return False
                time.sleep(min(poll_s, max(0.0, deadline - time.monotonic())) or poll_s)
        os.ftruncate(fd, 0)
        os.pwrite(fd, json.dumps({"pid": os.getpid(), "job": job,
                                  "since": datetime.now().isoformat(timespec="seconds")}).encode(), 0)
        self._fd = fd
        return True

    def release(self) -> None:
        if self._fd is None:
            return
        try:
            fcntl.flock(self._fd, fcntl.LOCK_UN)
        finally:
            os.close(self._fd)
            self._fd = None


@contextmanager
def held(job: str, name: str = PRICE_JOBS, wait_s: float = 0.0, directory: Path | None = None, on_wait=None):
    """`with held("catch-up") as got:` runs the body either way; `got` says whether the lock was taken."""
    lock = JobLock(name, directory)
    got = lock.acquire(job, wait_s=wait_s, on_wait=on_wait)
    try:
        yield got
    finally:
        if got:
            lock.release()
