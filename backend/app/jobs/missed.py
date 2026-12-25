"""Starts the weekly job when its last Sunday was missed (user, 25 Dec 2026): macOS runs a job late after sleep, but not
one that was due while the Mac was off. Asked by the backend (app/prices/live.py) while the market is closed."""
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
GIVE_WAY = timedelta(minutes=15)              # the Mac's own start comes first
TRIES = 3                                     # one cut off by a restart is started again, at most this often


def due(now: datetime) -> datetime:
    """The last Sunday, 9:00."""
    day = now - timedelta(days=(now.weekday() + 1) % 7)
    at = day.replace(hour=9, minute=0, second=0, microsecond=0)
    return at if at + GIVE_WAY <= now else at - timedelta(days=7)


def weekly(now: datetime | None = None) -> bool:
    """Starts it if it is missing; whether it did. It goes on when the backend restarts."""
    now = now or datetime.now(IST)
    if now.weekday() < 5 and (7, 30) <= (now.hour, now.minute) < (15, 45):      # it would still be reading NSE while the market is open
        return False
    since = [r for r in ledger.runs("weekly", 10) if r["started"] >= due(now).timestamp()]
    if any(r["status"] != "cut" for r in since) or len(since) >= TRIES or ledger.running("weekly"):
        return False
    with open(BACKEND / "cache" / "scheduled_weekly.log", "a") as out:
        subprocess.Popen(["/bin/zsh", str(BACKEND / "scripts" / "scheduled" / "weekly.sh")], cwd=BACKEND, stdin=subprocess.DEVNULL, stdout=out, stderr=out,
                         start_new_session=True, env={**os.environ, "JOB_TRIGGER": "missed"})
    logger.info("jobs: the weekly job was missed, started now", due=due(now).isoformat())
    return True
