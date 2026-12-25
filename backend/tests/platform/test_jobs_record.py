"""The Background jobs page: what is kept of each run, the time left, and the weekly job that was missed (user, 25 Dec 2026)."""
from __future__ import annotations

import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import pytest

from app.jobs import catalogue, ledger, missed, progress, status, steps

BACKEND = Path(__file__).resolve().parents[2]
SUN = datetime(2026, 12, 27, 9, 30, tzinfo=missed.IST)


@pytest.fixture()
def script(tmp_path, monkeypatch):
    """A step made of the given code, run as a real process."""
    def make(code: str) -> str:
        (tmp_path / "a_step.py").write_text(code)
        monkeypatch.setenv("PYTHONPATH", f"{tmp_path}:{BACKEND}")
        return "a_step"
    return make


def test_a_step_is_kept_with_its_progress_stocks_and_work(script, monkeypatch):
    monkeypatch.setitem(catalogue.STEPS, "a_step", catalogue.Step("A step", "", read=catalogue._scan))
    run = ledger.begin("evening", ["a_step"])
    outcome, said = steps.run(run, script("from app.jobs import progress\nfor _ in progress.each(list(range(7))): pass\n"
                                          "print('scan:', {'stocks': 7, 'rows': 123456, 'failed': 1})"))
    ledger.end(run)
    r = ledger.runs("evening")[0]
    s = r["steps"][0]
    assert outcome == "ok" and progress.MARK not in said and r["status"] == "ok"
    assert (s["done"], s["total"], s["stocks"], s["work"]) == (7, 7, 7, "1,23,456 readings stored, 1 could not be read")


def test_a_step_that_already_prints_its_count_needs_no_change(script):
    run = ledger.begin("evening", ["a_step"])
    steps.run(run, script("print('  ...600/2624 (3 changed)')"))
    assert (ledger.runs()[0]["steps"][0]["done"], ledger.runs()[0]["steps"][0]["total"]) == (600, 2624)


def test_a_failed_and_a_stuck_step_say_so(script):
    run = ledger.begin("evening", ["a_step"])
    assert steps.run(run, script("raise ValueError('no prices')"))[0] == "failed"
    assert steps.run(run, script("import time; time.sleep(30)"), timeout=0.5)[0] == "stopped"
    ledger.end(run)
    r = ledger.runs()[0]
    assert r["status"] == "failed" and [s["error"] for s in r["steps"]] == ["ValueError: no prices", "Stopped at its time limit."]


def test_a_step_runs_at_low_priority_and_on_the_free_models(script):
    _, said = steps.run(None, script("import os; print(os.getpriority(os.PRIO_PROCESS, 0), os.environ['LLM_PRIMARY'])"))
    assert re.fullmatch(r"\d+ groq\n", said) and int(said.split()[0]) >= steps.NICE, said


def test_started_by_hand_a_step_prints_nothing_extra(capsys, monkeypatch):
    monkeypatch.delenv(progress.ENV, raising=False)
    assert list(progress.each([1, 2])) == [1, 2] and capsys.readouterr().out == ""


def test_a_run_whose_process_is_gone_is_cut_off():
    p = subprocess.Popen([sys.executable, "-c", "input()"], stdin=subprocess.PIPE)
    run = ledger.begin("weekly", ["x"], pid=p.pid)
    ledger.step_begin(run, "x")
    assert ledger.running("weekly")
    p.communicate(b"\n")
    r = ledger.runs("weekly")[0]
    assert not ledger.running("weekly") and r["status"] == "cut" and r["steps"][0]["status"] == "cut"


def test_a_record_that_cannot_be_written_never_stops_a_job(script, monkeypatch, tmp_path):
    monkeypatch.setattr(ledger, "PATH", tmp_path)                   # a folder
    run = ledger.begin("evening", ["a_step"])
    assert run is None and steps.run(run, script("print(1)"))[0] == "ok"
    ledger.end(run)


def _run(now: float, *kept, plan=("a", "b", "c")) -> dict:
    names = ("step", "status", "started", "ended", "done", "total")
    rows = [{"unit": None, "stocks": None, "work": None, "error": None, **dict(zip(names, k))} for k in kept]
    return {"id": 1, "job": "evening", "trigger": "", "session": None, "started": now - 100, "ended": None, "plan": list(plan), "status": "running", "steps": rows}


def test_the_time_left_comes_from_how_far_a_step_is_and_from_the_usual_times():
    now = time.time()
    times = {("evening", "a"): 60.0, ("evening", "b"): 100.0, ("weekly", "c"): 30.0}
    v = status.view(_run(now, ("a", "ok", now - 100, now - 40, None, None), ("b", "running", now - 40, None, 500, 1000)), times, now)
    assert [s["left"] for s in v["steps"]] == [None, 40, 30] and v["left"] == 70                # b is half way after 40 s; c as in another job
    assert v["steps_done"] == 1 and v["steps_total"] == 3 and v["percent"] == round(100 * 100 / 170)
    slow = status.view(_run(now, ("a", "running", now - 90, None, None, None)), times, now)      # longer than usual: never "0 left"
    assert slow["steps"][0]["left"] == 3


def test_no_finish_time_is_made_up_for_a_step_never_timed():
    now = time.time()
    v = status.view(_run(now, ("a", "ok", now - 100, now - 40, None, None)), {("evening", "a"): 60.0}, now)
    assert v["expected_end"] is None and v["left"] is None and v["not_timed"] == 2 and v["percent"] == 33


def test_every_step_of_every_job_is_described():
    for job in catalogue.JOBS:
        for s in catalogue.plan(job):
            assert catalogue.step(s).does, s


@pytest.mark.parametrize("module, text, wanted", [
    ("app.canslim.runner", "CANSLIM: {'stocks': 2624, 'with_canslim': 2608, 'as_of': '2026-12-21'}", (2624, "2,608 stocks scored")),
    ("scripts.refresh_price_scores", "PRICE SCORES: 2624 stocks, 2519 Relative Strength scores changed\nDECISIONS: {'Avoid': 2}", (2624, "2,519 scores changed")),
    ("app.technical.setups.scan", "setups scan: {'kell': {'stocks': 2616, 'read': 2500}, 'harris': {'stocks': 2616, 'read': 2500}, 'day': '2026-12-24', 'seconds': 29.0}", (2616, "2 methods read, prices to 2026-12-24")),
    ("app.prices.runner", '{\n  "stocks": {"bars_appended": 5117, "rebuilt_for_adjustment": ["NSE:X"]},\n  "coverage": {"stocks": {"count": 2618}}\n}', (2618, "5,117 daily prices added, 1 adjusted for a split, bonus or dividend")),
    ("app.technical.bollinger.scan", "bollinger scan: {'stocks': 2624, 'failed': 0, 'rows': 15831}\nbollinger scan: 80 stocks outside Nifty 500 shortlisted; 2 new backfilled {'5m': 9}; 0 flags retired",
     (2624, "15,831 readings stored")),
    ("app.technical.bollinger.scan --live", "", (None, "Already up to date")),
    ("app.canslim.runner", "something else", (None, "Finished")),
])
def test_what_a_step_did_is_read_from_what_it_prints(module, text, wanted):
    assert catalogue.result(module, text) == wanted


def test_the_scheduled_scripts_keep_every_step_and_never_run_twice(tmp_path, script):
    """The real _common.sh, with the parts that touch the Mac left out."""
    common = (BACKEND / "scripts/scheduled/_common.sh").read_text()
    wrapper = common[common.index("RUN=\n"):]
    script("print('did it')")
    ledger_at = f"import app.jobs.ledger as l, pathlib; l.PATH = pathlib.Path({str(tmp_path / 'jobs.sqlite')!r})"
    (tmp_path / "sitecustomize.py").write_text(ledger_at)
    job = f"cd {str(BACKEND)!r}\nJOB=weekly\n{wrapper}\n$PY -m a_step\necho after\n"
    env = {**os.environ, "PYTHONPATH": f"{tmp_path}:{BACKEND}"}
    first = subprocess.run(["/bin/zsh", "-c", job], capture_output=True, text=True, env=env)
    assert "did it" in first.stdout and "after" in first.stdout, first.stderr
    r = ledger.runs("weekly")[0]
    assert r["status"] == "ok" and [s["step"] for s in r["steps"]] == ["a_step"]
    ledger.begin("weekly", [])                                      # this process stands for a job still running
    again = subprocess.run(["/bin/zsh", "-c", job], capture_output=True, text=True, env=env)
    assert "already running" in again.stdout and "after" not in again.stdout and "did it" not in again.stdout


# ── the weekly job that was missed ─────────────────────────────────────────────────────────────────────
@pytest.fixture()
def started(monkeypatch, tmp_path):
    seen = []
    (tmp_path / "cache").mkdir()
    monkeypatch.setattr(missed, "BACKEND", tmp_path)
    monkeypatch.setattr(missed.subprocess, "Popen", lambda argv, **k: seen.append(k["start_new_session"]))
    return seen


def _weekly(monkeypatch, *found):
    monkeypatch.setattr(ledger, "runs", lambda job, n: [{"started": d.timestamp(), "status": s} for d, s in found])
    monkeypatch.setattr(ledger, "running", lambda job: [])


def test_a_missed_sunday_is_made_up_once(started, monkeypatch):
    _weekly(monkeypatch, (datetime(2026, 12, 20, 9, 0, tzinfo=missed.IST), "ok"))
    assert missed.start("weekly", SUN) and started == [True]
    _weekly(monkeypatch, (SUN, "failed"))
    assert not missed.start("weekly", SUN)


def test_the_macs_own_start_comes_first_and_the_market_hours_stay_free(started, monkeypatch):
    _weekly(monkeypatch, (datetime(2026, 12, 20, 9, 0, tzinfo=missed.IST), "ok"))
    assert not missed.start("weekly", SUN.replace(minute=5))
    monday = datetime(2026, 12, 28, 10, 0, tzinfo=missed.IST)
    assert not missed.start("weekly", monday) and missed.start("weekly", monday.replace(hour=16)) and len(started) == 1


def test_one_cut_off_is_started_again_but_not_for_ever(started, monkeypatch):
    _weekly(monkeypatch, (SUN, "cut"))
    assert missed.start("weekly", SUN)
    _weekly(monkeypatch, *[(SUN, "cut")] * missed.TRIES)
    assert not missed.start("weekly", SUN)


def test_the_next_runs():
    now = datetime(2026, 12, 25, 19, 30, tzinfo=status.IST)       # a Friday
    assert status.next_due("ipo", now) == "2026-12-27T09:00:00+05:30"
    assert status.next_due("weekly", now) == "2026-12-27T09:00:00+05:30"
    assert status.next_due("fno-minutes", now) == "2026-12-28T09:10:00+05:30"
    assert status.next_due("daily", now) == "2027-01-23T20:30:00+05:30"
    assert status.next_due("evening", now) is None


def test_the_page_answers():
    from starlette.testclient import TestClient

    from app.main import app
    c = TestClient(app)
    ledger.begin("evening", ["app.canslim.runner"])
    got = c.get("/api/admin/jobs").json()
    assert {j["key"] for j in got["jobs"]} == set(catalogue.JOBS)
    assert [r["job"] for r in c.get("/api/admin/jobs/running").json()["running"]] == ["evening"]
    assert c.get("/api/admin/jobs/evening/runs").json()["runs"][0]["steps_total"] == 1
    assert c.get("/api/admin/jobs/nothing/runs").status_code == 404


def test_the_daytime_scans_do_not_borrow_the_time_of_a_whole_scan():
    times = {("evening", "app.technical.setups.scan --live"): 30.0}
    assert status._usual(times, "live", "app.technical.setups.scan --live") is None
    assert status._usual(times, "evening", "app.technical.setups.scan --live") == 30


def test_a_step_with_nothing_to_do_does_not_shorten_the_usual_time():
    run = ledger.begin("evening", ["x"])
    with ledger._db() as db:
        for seconds, work in ((30, "2 methods read"), (1, ledger.NOTHING_NEW), (1, ledger.NOTHING_NEW)):
            db.execute("insert into steps (run_id, step, started, ended, status, work) values (?, 'x', 0, ?, 'ok', ?)", (run, seconds, work))
    assert ledger.usual_seconds() == {("evening", "x"): 30}


def test_new_listings_run_once_a_week_and_never_wait_for_the_mac(started, monkeypatch):
    _weekly(monkeypatch, (datetime(2026, 12, 20, 9, 0, tzinfo=missed.IST), "ok"))
    assert missed.start("ipo", SUN.replace(minute=1)) and started == [True]
    _weekly(monkeypatch, (SUN, "ok"))
    assert not missed.start("ipo", SUN.replace(day=26, month=12, hour=18) + missed.timedelta(days=7))


def test_every_job_the_app_starts_has_its_script_and_says_what_was_added():
    for job in missed.JOBS:
        text = (BACKEND / "scripts" / "scheduled" / f"{job}.sh").read_text()
        assert f"JOB={job}\n" in text and all(f"$PY -m {s}" in text for s in catalogue.plan(job))
    printed = "  {'candidates': 233, 'created': 2, 'failed': 1, 'added': ['AAA', 'BBB'], 'not_in_equity_list': []}\ndone"
    assert catalogue.result("scripts.update_ipo_universe", printed) == (None, "233 listings checked, 2 new companies: AAA, BBB, 1 could not be read and will be tried again")
