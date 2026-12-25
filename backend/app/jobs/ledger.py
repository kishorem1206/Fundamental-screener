"""What every background job did: each run and each of its steps, with times, stocks and work done (user, 25 Dec 2026).

One SQLite file (cache/jobs.sqlite), because jobs run in several processes and some of them without the database. Writing
to it must never stop a job: every writing function here gives up quietly if the file cannot be used.

A run whose process has ended without finishing it (a restart, a shutdown) is shown as "cut". A process number can be
given to another program later, so the time that the process began is kept beside it.
"""
from __future__ import annotations

import functools
import json
import os
import sqlite3
import subprocess
import time
from contextlib import closing, contextmanager
from pathlib import Path

from app.logger import logger

PATH = Path(__file__).resolve().parents[2] / "cache" / "jobs.sqlite"
KEEP_DAYS = {"live": 3, "fno-files": 7}      # these run many times a day
KEEP = 200                                   # days, for the others

_TABLES = """
create table if not exists runs (id integer primary key, job text not null, trigger text not null, session text, plan text not null,
  started real not null, ended real, status text not null, pid integer, born text);
create index if not exists runs_job on runs (job, started);
create table if not exists steps (id integer primary key, run_id integer not null references runs (id) on delete cascade, step text not null,
  started real not null, ended real, status text not null, done integer, total integer, unit text, stocks integer, work text, error text);
create index if not exists steps_run on steps (run_id);
create index if not exists steps_step on steps (step, ended);
"""


@contextmanager
def _db():
    PATH.parent.mkdir(exist_ok=True)
    with closing(sqlite3.connect(PATH, timeout=5, isolation_level=None)) as db:
        db.row_factory = sqlite3.Row
        db.execute("pragma foreign_keys = on")
        if not db.execute("select 1 from sqlite_master where name = 'steps'").fetchone():
            db.execute("pragma journal_mode = wal")
            db.executescript(_TABLES)
        yield db


def _quiet(fn):
    @functools.wraps(fn)
    def safe(*a, **k):
        try:
            return fn(*a, **k)
        except (sqlite3.Error, OSError) as exc:
            logger.warning("jobs: could not write the record", what=fn.__name__, error=str(exc))
            return None
    return safe


def born(pid: int) -> str | None:
    """When the process began; None when there is none."""
    out = subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)], capture_output=True, text=True, env={**os.environ, "LC_ALL": "C"})
    return out.stdout.strip() or None


_seen: dict[tuple[int, str], float] = {}      # (process, when it began) -> when it was last found running
_TRUST = 60                                  # seconds; asking macOS each time would slow the pop-ups


def _alive(run: sqlite3.Row) -> bool:
    key = (run["pid"], run["born"])
    try:
        os.kill(run["pid"], 0)
    except (OSError, TypeError):
        return False
    if time.monotonic() - _seen.get(key, float("-inf")) > _TRUST:
        if born(run["pid"]) != run["born"]:
            return False
        _seen[key] = time.monotonic()
    return True


@_quiet
def begin(job: str, plan: list[str], trigger: str = "schedule", session: str | None = None, pid: int | None = None) -> int:
    pid = pid or os.getpid()
    with _db() as db:
        for old, days in [*KEEP_DAYS.items(), (None, KEEP)]:
            db.execute("delete from runs where started < ? and (job = ? or ? is null)", (time.time() - days * 86400, old, old))
        return db.execute("insert into runs (job, trigger, session, plan, started, status, pid, born) values (?, ?, ?, ?, ?, 'running', ?, ?)",
                          (job, trigger, session, json.dumps(plan), time.time(), pid, born(pid))).lastrowid


@_quiet
def end(run: int | None) -> None:
    """Finished: "ok", or "failed" when one of its steps failed."""
    with _db() as db:
        bad = db.execute("select count(*) from steps where run_id = ? and status not in ('ok', 'running')", (run,)).fetchone()[0]
        db.execute("update runs set ended = ?, status = ? where id = ? and status = 'running'", (time.time(), "failed" if bad else "ok", run))


@_quiet
def step_begin(run: int | None, step: str, started: float | None = None) -> int | None:
    if run is None:
        return None
    with _db() as db:
        return db.execute("insert into steps (run_id, step, started, status) values (?, ?, ?, 'running')", (run, step, started or time.time())).lastrowid


@_quiet
def step_progress(sid: int | None, done: int, total: int, unit: str = "stocks") -> None:
    if sid is not None:
        with _db() as db:
            db.execute("update steps set done = ?, total = ?, unit = ? where id = ?", (done, total, unit, sid))


@_quiet
def step_end(sid: int | None, status: str = "ok", stocks: int | None = None, work: str | None = None, error: str | None = None) -> None:
    if sid is not None:
        with _db() as db:
            db.execute("update steps set ended = ?, status = ?, stocks = ?, work = ?, error = ? where id = ?", (time.time(), status, stocks, work, error, sid))


def _run(db: sqlite3.Connection, r: sqlite3.Row) -> dict:
    steps = [dict(s) for s in db.execute("select * from steps where run_id = ? order by id", (r["id"],))]
    status = r["status"]
    if status == "running" and not _alive(r):
        status = "cut"
    if status == "cut":
        for s in steps:
            s["status"] = "cut" if s["status"] == "running" else s["status"]
    return {**{k: r[k] for k in ("id", "job", "trigger", "session", "started", "ended")}, "plan": json.loads(r["plan"]), "status": status, "steps": steps}


def runs(job: str | None = None, limit: int = 20, before: int | None = None) -> list[dict]:
    """Newest first."""
    with _db() as db:
        return [_run(db, r) for r in db.execute("select * from runs where (? is null or job = ?) and (? is null or id < ?) order by id desc limit ?",
                                                (job, job, before, before, limit)).fetchall()]


def running(job: str | None = None) -> list[dict]:
    with _db() as db:
        found = [_run(db, r) for r in db.execute("select * from runs where status = 'running' and (? is null or job = ?) order by id", (job, job)).fetchall()]
    return [r for r in found if r["status"] == "running"]


def ended_since(when: float) -> list[dict]:
    with _db() as db:
        return [_run(db, r) for r in db.execute("select * from runs where ended >= ? order by id", (when,)).fetchall()]


NOTHING_NEW = "Already up to date"          # what a step says that found nothing to do


def usual_seconds(last: int = 5) -> dict[tuple[str, str], float]:
    """(job, step) -> the middle time of its last few finished runs. Those with nothing to do count only for the screens
    during the day, where that is usual."""
    with _db() as db:
        rows = db.execute("select job, step, seconds from (select r.job, s.step, s.ended - s.started as seconds, "
                          "row_number() over (partition by r.job, s.step order by s.id desc) as n from steps s join runs r on r.id = s.run_id "
                          "where s.status = 'ok' and (r.job = 'live' or s.work is not ?)) where n <= ?", (NOTHING_NEW, last)).fetchall()
    times: dict[tuple[str, str], list[float]] = {}
    for r in rows:
        times.setdefault((r["job"], r["step"]), []).append(r["seconds"])
    return {k: sorted(v)[len(v) // 2] for k, v in times.items()}
