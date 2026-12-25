"""The evening update runs again the steps it missed (user, 25 Dec 2026). No step is run: subprocess.run is faked, except
where a real process has to keep the lock."""
from __future__ import annotations

import subprocess
import sys
from datetime import date
from types import SimpleNamespace

import pytest

from app.jobs import lock as joblock
from app.prices import catch_up_steps as cs
from app.prices import live

THU, FRI = date(2026, 12, 24), date(2026, 12, 25)
STEPS = live.CATCH_UP[1:]
FETCH = live.CATCH_UP[0]


@pytest.fixture()
def world(monkeypatch, tmp_path):
    """`stored`: NSE's newest stored session; `fails`: steps that fail; `cut`: the step at which the app is stopped."""
    w = SimpleNamespace(stored=THU, publishes=None, fails=set(), cut=None, ran=[], path=tmp_path / "steps.json")

    def run(argv, **k):
        step = " ".join(argv[2:])
        assert k["pass_fds"], "a step keeps the lock while it runs"
        if step == w.cut:
            raise KeyboardInterrupt
        w.ran.append(step)
        if step == FETCH and w.publishes:
            w.stored = w.publishes
        if step in w.fails:
            return SimpleNamespace(returncode=1, stderr="no")
        return SimpleNamespace(returncode=0, stderr="")

    monkeypatch.setattr(live.subprocess, "run", run)
    monkeypatch.setattr("app.config.config.nightly_runner", "script")
    monkeypatch.setattr(joblock, "LOCK_DIR", tmp_path)
    monkeypatch.setattr(cs, "PATH", w.path)
    monkeypatch.setattr(live.LiveFeed, "_stored_session", staticmethod(lambda: w.stored))

    def check(due):
        """One 15-minute check in a freshly started app; the steps it ran."""
        w.ran.clear()
        feed = live.LiveFeed()
        feed._catch_up_lock.acquire()
        try:
            feed._catch_up(w.stored, due)
        except KeyboardInterrupt:
            pass
        assert not feed._catch_up_lock.locked()
        return list(w.ran)

    w.check = check
    return w


def test_a_new_file_runs_every_step_once(world):
    world.publishes = FRI
    assert world.check(FRI) == [FETCH, *STEPS]
    assert world.check(FRI) == []


def test_a_holiday_asks_for_the_file_again_and_runs_nothing_else(world):
    world.check(THU)
    assert world.check(FRI) == [FETCH]
    assert world.check(FRI) == [FETCH]


def test_a_failed_step_and_those_after_it_run_again(world):
    bad = STEPS[5]
    world.fails = {bad}
    assert world.check(THU) == list(STEPS)             # the rest still run, as before
    world.fails = set()
    assert world.check(THU) == list(STEPS[5:])
    assert world.check(THU) == []


def test_a_step_that_keeps_failing_is_left_after_three_tries(world):
    world.fails = {STEPS[-1]}
    world.check(THU)
    assert world.check(THU) == [STEPS[-1]] and world.check(THU) == [STEPS[-1]]
    assert world.check(THU) == []
    world.publishes, world.fails = FRI, set()
    assert world.check(FRI) == [FETCH, *STEPS]         # the next session starts afresh


def test_an_update_cut_off_by_a_restart_goes_on_where_it_stopped(world):
    world.cut = STEPS[3]
    assert world.check(THU) == list(STEPS[:3])
    world.cut = None
    assert world.check(THU) == list(STEPS[3:])


def test_the_check_starts_an_update_only_when_something_is_missing(world, monkeypatch):
    started = []
    monkeypatch.setattr("app.markets.daily.bhavcopy.latest_due", lambda: THU)
    monkeypatch.setattr(live.threading, "Thread", lambda **k: SimpleNamespace(start=lambda: started.append(k["args"])))
    monkeypatch.setattr(live, "CATCH_UP_SECONDS", -1)
    assert live.LiveFeed().catch_up() is True and started == [(THU, THU)]
    world.check(THU)
    feed = live.LiveFeed()
    assert feed.catch_up() is False and not feed._catch_up_lock.locked()


def test_an_unreadable_list_means_every_step(world):
    for text in ("", "[]", "{}", '{"session": "2026-12-24", "failed": 3}'):
        world.path.write_text(text)
        assert cs.Steps(THU, STEPS).missing() == list(STEPS)


def test_a_step_left_running_by_a_restart_keeps_the_next_update_waiting(world, tmp_path):
    with cs.alone(tmp_path) as held:
        p = subprocess.Popen([sys.executable, "-c", "import sys; print('up', flush=True); sys.stdin.read()"],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, pass_fds=(held.fileno(),))
        p.stdout.readline()
    try:                                               # the app is gone, its step is not
        assert world.check(THU) == []
    finally:
        p.communicate()
    assert world.check(THU) == list(STEPS)
