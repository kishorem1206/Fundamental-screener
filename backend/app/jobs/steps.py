"""Runs one step of a background job as a process of its own, at low priority, and keeps what it did (ledger.py).

    python -m app.jobs.steps begin weekly <pid of the job>     prints the run's number; code 3 when that job is already running
    python -m app.jobs.steps step <run> <module> [arguments]   code of the step
    python -m app.jobs.steps end <run>

The three commands are for the shell scripts (scripts/scheduled/_common.sh); the backend and app/jobs/nightly.py call `run`.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import threading
from collections import deque
from pathlib import Path

from app.jobs import catalogue, free_models, ledger, progress

BACKEND = Path(__file__).resolve().parents[2]
NICE = 15                         # the app, the database and everything else on the Mac go first
ALREADY_RUNNING = 3
_COUNTED = re.compile(r"^\s*(?:\.\.\.|stocks rebuilt )?(\d+)(?:/| of )(\d+)\b")      # "...600/2624", "stocks rebuilt 40 of 2624", "3/12 TCS"


def run(run_id: int | None, step: str, timeout: float | None = None, pass_fds: tuple[int, ...] = (), echo: bool = False) -> tuple[str, str]:
    """("ok" | "failed" | "stopped", the end of what it printed). `echo`: also print its lines here, for the job's log."""
    sid = ledger.step_begin(run_id, step)
    env = {**free_models.env(), progress.ENV: "1", "PYTHONUNBUFFERED": "1"}
    tail: deque[str] = deque(maxlen=400)
    late = threading.Event()
    p = subprocess.Popen(["nice", "-n", str(NICE), sys.executable, "-m", *step.split()], cwd=BACKEND, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, errors="replace", pass_fds=pass_fds)
    clock = threading.Timer(timeout, lambda: (late.set(), p.kill())) if timeout else None
    if clock:
        clock.daemon = True
        clock.start()
    try:
        for line in p.stdout:
            if line.startswith(progress.MARK):
                _, done, total, *unit = line.split()
                ledger.step_progress(sid, int(done), int(total), " ".join(unit) or "stocks")
                continue
            if counted := _COUNTED.match(line):
                ledger.step_progress(sid, int(counted[1]), int(counted[2]), "letters" if "letters" in line else catalogue.unit(step))
            tail.append(line)
            if echo:
                print(line, end="", flush=True)
        code = p.wait()
    finally:
        if clock:
            clock.cancel()
        if p.poll() is None:                                    # we are being stopped: do not leave it without a reader
            p.kill()
    text = "".join(tail)
    outcome = "stopped" if late.is_set() else "failed" if code else "ok"
    stocks, work = catalogue.result(step, text)
    ledger.step_end(sid, outcome, stocks, work, None if outcome == "ok" else "Stopped at its time limit." if outcome == "stopped" else _last_words(text))
    return outcome, text


def _last_words(text: str) -> str:
    """The line that says what went wrong: the last one of the error."""
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    return lines[-1][:300] if lines else "It ended without saying why."


def main() -> None:
    what, *rest = sys.argv[1:]
    if what == "begin":
        job, pid = rest[0], int(rest[1])
        if ledger.running(job):
            sys.exit(ALREADY_RUNNING)
        print(ledger.begin(job, catalogue.plan(job), os.environ.get("JOB_TRIGGER", "schedule"), pid=pid) or "none")
    elif what == "step":
        outcome, _ = run(int(rest[0]) if rest[0].isdigit() else None, " ".join(rest[1:]), echo=True)
        sys.exit(outcome != "ok")
    elif what == "end" and rest[0].isdigit():
        ledger.end(int(rest[0]))


if __name__ == "__main__":
    main()
