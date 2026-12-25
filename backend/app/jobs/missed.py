"""Starts the jobs of the week that have not run since Sunday 9:00 (user, 25 Dec 2026). Asked by the backend
(app/prices/live.py) while the market is closed.

weekly: macOS starts it; one that was due while the Mac was off is not made up by macOS, so it is started here.
ipo: new listings; only ever started here."""
from __future__ import annotations

import os
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from app.jobs import ledger
from app.logger import logger

IST = ZoneInfo("Asia/Kolkata")
BACKEND = Path(__file__).resolve().parents[2]
# why it is started, and how long the Mac's own start is waited for
JOBS = {"weekly": ("missed", timedelta(minutes=15)), "ipo": ("weekly turn", timedelta(0))}
TRIES = 3                                     # one cut off by a restart is started again, at most this often


def due(now: datetime, wait: timedelta) -> datetime:
    """The last Sunday, 9:00, that is at least `wait` ago."""
    day = now - timedelta(days=(now.weekday() + 1) % 7)
    at = day.replace(hour=9, minute=0, second=0, microsecond=0)
    return at if at + wait <= now else at - timedelta(days=7)


def start(job: str, now: datetime | None = None) -> bool:
    """Starts it if it is missing; whether it did. It goes on when the backend restarts."""
    now = now or datetime.now(IST)
    why, wait = JOBS[job]
    if now.weekday() < 5 and (7, 30) <= (now.hour, now.minute) < (15, 45):      # it would still be reading NSE while the market is open
        return False
    since = [r for r in ledger.runs(job, 10) if r["started"] >= due(now, wait).timestamp()]
    if any(r["status"] != "cut" for r in since) or len(since) >= TRIES or ledger.running(job):
        return False
    with open(BACKEND / "cache" / f"scheduled_{job}.log", "a") as out:
        subprocess.Popen(["/bin/zsh", str(BACKEND / "scripts" / "scheduled" / f"{job}.sh")], cwd=BACKEND, stdin=subprocess.DEVNULL, stdout=out, stderr=out,
                         start_new_session=True, env={**os.environ, "JOB_TRIGGER": why})
    logger.info("jobs: not run since it was due, started now", job=job, due=due(now, wait).isoformat())
    return True
