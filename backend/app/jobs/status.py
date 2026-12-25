"""What the Background jobs page and its pop-ups show: each job, its last and next run, how far a running one is and when
it should be finished."""
from __future__ import annotations

import re
import time
from datetime import date, datetime, timedelta
from datetime import time as clock
from pathlib import Path
from zoneinfo import ZoneInfo

from app.jobs import catalogue, ledger

IST = ZoneInfo("Asia/Kolkata")
_DAILY = Path(__file__).resolve().parents[2] / "scripts" / "scheduled" / "daily.sh"
JUST_ENDED = 60                    # seconds a finished run is still handed to the pop-ups
AT_LEAST = 0.05                    # share of a step's usual time still to come once it has passed that time


def _iso(t: float | None) -> str | None:
    return datetime.fromtimestamp(t, IST).isoformat(timespec="seconds") if t else None


def paused_until(today: date) -> date | None:
    """The nightly job's pause, as written in its script."""
    m = re.search(r"^PAUSED_UNTIL=(\d{4}-\d\d-\d\d)", _DAILY.read_text(), re.M) if _DAILY.exists() else None
    until = date.fromisoformat(m[1]) if m else None
    return until if until and until > today else None


def _usual(times: dict, job: str, step: str) -> float | None:
    """Of this job first, then of any other that has the same step, then the measured one. The daytime scans (--live) read
    only what is new, so the time of a whole scan says nothing about them."""
    if step.endswith("--live"):
        return times.get((job, step))
    known = times.get((job, step)) or next((v for (_, s), v in times.items() if s == step), None)
    return known if known is not None else catalogue.step(step).seconds


def view(run: dict, times: dict, now: float | None = None) -> dict:
    """A run as the page shows it: its steps in order with those still to come, and for a running one the time left."""
    now = now or time.time()
    live = run["status"] == "running"
    latest = {s["step"]: s for s in run["steps"]}
    order = [*run["plan"], *[s for s in latest if s not in run["plan"]]]
    steps, left, spent, unknown = [], 0.0, 0.0, 0
    for name in order:
        c, s = catalogue.step(name), latest.get(name)
        usual = _usual(times, run["job"], name)
        row = {"step": name, "name": c.name, "does": c.does, "usual": usual and round(usual, 1), "status": "waiting", "seconds": None, "left": None,
               "done": None, "total": None, "unit": c.unit, "stocks": None, "work": None, "error": None, "started": None, "ended": None}
        if s:
            end = s["ended"] or (now if live else None)
            row |= {k: s[k] for k in ("status", "done", "total", "stocks", "work", "error")}
            row |= {"unit": s["unit"] or c.unit, "seconds": end and round(end - s["started"], 1), "started": _iso(s["started"]), "ended": _iso(s["ended"])}
        elif not live:
            row["status"] = "not run"
        if live and row["status"] in ("waiting", "running"):
            row["left"] = usual
            if row["status"] == "running":
                row["left"] = _left(row, usual)
                spent += row["seconds"]
            if row["left"] is None:
                unknown += 1
            left += row["left"] or 0
        else:
            spent += row["seconds"] or 0
        steps.append(row)
    done = sum(s["status"] not in ("waiting", "running", "not run") for s in steps)
    part = sum((s["done"] or 0) / s["total"] for s in steps if s["status"] == "running" and s["total"])
    job = catalogue.JOBS.get(run["job"])
    return {"id": run["id"], "job": run["job"], "name": job.name if job else run["job"], "popup": bool(job and job.popup), "trigger": run["trigger"], "session": run["session"],
            "status": run["status"], "started": _iso(run["started"]), "ended": _iso(run["ended"]), "seconds": round((run["ended"] or (now if live else _last(run))) - run["started"], 1),
            "steps": steps, "steps_done": done, "steps_total": len(steps), "failed": sum(s["status"] in ("failed", "stopped") for s in steps),
            "stocks": max((s["stocks"] or s["total"] or 0 for s in steps if s["unit"] == "stocks" or s["stocks"]), default=0) or None,
            "left": round(left) if live and not unknown else None, "expected_end": _iso(now + left) if live and not unknown else None, "not_timed": unknown if live else 0,
            "percent": _percent(done + part, len(steps), spent, left, unknown) if live else 100 if run["status"] in ("ok", "failed") else None}


def _percent(done: float, steps: int, spent: float, left: float, unknown: int) -> int:
    """By time; by steps finished while some step was never timed."""
    share = done / steps if unknown else spent / (spent + left) if spent + left else 0
    return min(99, round(100 * share))


def _left(row: dict, usual: float | None) -> float | None:
    """From how far it is, once that says something; else from its usual time."""
    if row["total"] and row["done"] and row["done"] / row["total"] >= 0.03:
        return row["seconds"] * (row["total"] - row["done"]) / row["done"]
    return max(usual - row["seconds"], usual * AT_LEAST) if usual else None


def _last(run: dict) -> float:
    """A run that was cut off lasted at least until its last step."""
    return max([run["started"], *[s["ended"] or s["started"] for s in run["steps"]]])


def next_due(job: str, now: datetime) -> str | None:
    def at(day: date, h: int, m: int) -> datetime:
        return datetime.combine(day, clock(h, m), IST)
    today = now.date()
    if job == "daily":
        first = at(paused_until(today) or today, 20, 30)
        due = first if first > now else first + timedelta(days=1)
    elif job in ("weekly", "ipo"):
        due = at(today + timedelta(days=(6 - today.weekday()) % 7), 9, 0)
        due = due if due > now else due + timedelta(days=7)
    elif job == "fno-minutes":
        due = at(today, 9, 10)
        while due <= now or due.weekday() > 4:
            due += timedelta(days=1)
    else:
        return None
    return due.isoformat(timespec="seconds")


def running() -> dict:
    """For the pop-ups: what is running now, and what ended in the last minute."""
    times, now = ledger.usual_seconds(), time.time()
    return {"running": [view(r, times, now) for r in ledger.running()], "ended": [view(r, times, now) for r in ledger.ended_since(now - JUST_ENDED)]}


def page() -> dict:
    from app.config import config
    from app.prices.live import feed

    times, t = ledger.usual_seconds(), time.time()
    now = datetime.fromtimestamp(t, IST)
    active = {r["job"]: view(r, times, t) for r in ledger.running()}
    jobs = []
    for key, j in catalogue.JOBS.items():
        last = next((view(r, times, t) for r in ledger.runs(key, 5) if r["status"] != "running"), None)
        plan = catalogue.plan(key)
        known = [_usual(times, key, s) for s in plan]
        note = None
        if key == "prices":
            st = feed.state
            note = {"on": config.live_prices, "open": st["market_open"], "updated_at": st["updated_at"], "stocks": st["stocks"], "source": st["source"], "error": st["error"]}
        until = paused_until(now.date()) if key == "daily" else None
        jobs.append({"key": key, "name": j.name, "when": j.when, "does": j.does, "where": j.where, "popup": j.popup, "paused_until": until and until.isoformat(), "next": next_due(key, now),
                     "steps": [{"step": s, "name": catalogue.step(s).name, "does": catalogue.step(s).does, "usual": u and round(u, 1)} for s, u in zip(plan, known)],
                     "usual": round(sum(u or 0 for u in known)) or None, "not_timed": sum(u is None for u in known), "running": active.get(key), "last": last, "live": note})
    return {"now": now.isoformat(timespec="seconds"), "jobs": jobs}


def history(job: str, limit: int = 15, before: int | None = None) -> dict:
    times = ledger.usual_seconds()
    return {"runs": [view(r, times) for r in ledger.runs(job, limit, before)]}
