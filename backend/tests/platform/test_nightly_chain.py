"""Phase 8: the cross-process price-jobs lock and the nightly/weekly chains on the task runner. No job is run:
subprocess.run is faked, except where a real second process holds the lock."""
from __future__ import annotations

import re
import subprocess
import sys
import threading
import time
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.jobs import lock as joblock
from app.jobs import nightly
from app.prices import live

SCHEDULED = Path(__file__).resolve().parents[2] / "scripts" / "scheduled"


def _script_steps(name: str) -> list[str]:
    """The `$PY -m ...` lines of the shell script's default path (after the chain switch), comments dropped."""
    text = SCHEDULED.joinpath(name).read_text().split("\nfi\n", 1)[1]
    return [re.sub(r"\s+#.*$", "", line[len("$PY -m "):]).strip() for line in text.splitlines() if line.startswith("$PY -m ")]


@pytest.fixture()
def ran(monkeypatch):
    calls: list[str] = []
    lock = threading.Lock()

    def fake(argv, cwd=None, timeout=None, **kw):
        with lock:
            calls.append(" ".join(argv[2:]))
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(nightly.subprocess, "run", fake)
    return calls


# ── the chains are the scripts' steps ──────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("script, chain", [("daily.sh", nightly.DAILY), ("weekly.sh", nightly.WEEKLY)])
def test_each_chain_has_exactly_the_scripts_steps_in_the_scripts_order(script, chain):
    assert [name for name, _, _ in chain] == _script_steps(script)


def test_dependencies_point_backwards_and_only_three_steps_are_independent():
    names = [n for n, _, _ in nightly.DAILY]
    for i, (name, deps, _) in enumerate(nightly.DAILY):
        assert all(names.index(d) < i for d in deps), name
    assert {n for n, deps, _ in nightly.DAILY if not deps} == {"app.portfolio.nightly", "app.prices.runner", "app.markets.macro.runner",
                                                              "app.fundamental.company_kpis.runner"}
    last, deps, _ = nightly.DAILY[-1]
    assert last == "app.fundamental.results.full_analysis" and set(deps) == set(names[:-1])


@pytest.mark.parametrize("which", ["daily", "weekly"])
def test_one_worker_runs_the_scripts_order_under_the_lock(ran, tmp_path, which):
    out = nightly.run(which, workers=1, lock_dir=tmp_path)
    assert ran == [n for n, _, _ in nightly.CHAINS[which]] and out["locked"] and out["failed"] == []


def test_a_failed_or_stuck_step_is_reported_and_the_chain_goes_on(monkeypatch, tmp_path):
    seen = []

    def fake(argv, cwd=None, timeout=None, **kw):
        seen.append(argv[2])
        if argv[2] == "app.canslim.runner":
            return SimpleNamespace(returncode=2)
        if argv[2] == "app.markets.macro.runner":
            raise subprocess.TimeoutExpired(argv, timeout or 1)
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(nightly.subprocess, "run", fake)
    out = nightly.run("daily", workers=1, lock_dir=tmp_path)
    assert len(seen) == len(nightly.DAILY) and seen[-1] == "app.fundamental.results.full_analysis"
    assert {f["step"]: f["outcome"][:4] for f in out["failed"]} == {"app.canslim.runner": "exit", "app.markets.macro.runner": "stop"}


def test_one_worker_has_no_time_limit_and_more_workers_do(monkeypatch, tmp_path):
    limits = {}
    monkeypatch.setattr(nightly.subprocess, "run", lambda argv, cwd=None, timeout=None, **kw: limits.setdefault(argv[2], timeout) and None
                        or SimpleNamespace(returncode=0))
    nightly.run("weekly", workers=1, lock_dir=tmp_path)
    assert set(limits.values()) == {None}
    limits.clear()
    nightly.run("weekly", workers=2, lock_dir=tmp_path)
    assert set(limits.values()) == {4 * 3600}


def test_with_more_workers_the_independent_steps_run_beside_the_price_chain(monkeypatch, tmp_path):
    spans: dict[str, tuple[float, float]] = {}

    def fake(argv, cwd=None, timeout=None, **kw):
        start = time.monotonic()
        time.sleep(0.05 if argv[2] != "app.markets.macro.runner" else 0.3)
        spans[" ".join(argv[2:])] = (start, time.monotonic())
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(nightly.subprocess, "run", fake)
    nightly.run("daily", workers=3, lock_dir=tmp_path)
    macro, prices = spans["app.markets.macro.runner"], spans["app.prices.runner"]
    assert macro[0] < prices[1]                                          # started before the price chain's first step ended
    chain = [spans[n] for n in nightly._PRICE_CHAIN]
    assert all(a[1] <= b[0] for a, b in zip(chain, chain[1:]))           # the price chain still one after another
    full = spans.pop("app.fundamental.results.full_analysis")
    assert full[0] >= max(end for _, end in spans.values())               # last, after every other step ended


# ── the lock across processes ──────────────────────────────────────────────────────────────────────────
_HOLD = """
import sys, time
sys.path.insert(0, {backend!r})
from app.jobs.lock import JobLock
lock = JobLock("price_jobs", {directory!r})
assert lock.acquire("other process")
print("held", flush=True)
time.sleep(30)
"""


@pytest.fixture()
def other_process(tmp_path):
    backend = str(Path(__file__).resolve().parents[2])
    p = subprocess.Popen([sys.executable, "-c", _HOLD.format(backend=backend, directory=str(tmp_path))], stdout=subprocess.PIPE, text=True)
    assert p.stdout.readline().strip() == "held"
    yield p
    p.kill()
    p.wait()


def test_a_lock_held_by_another_process_is_refused_and_named(other_process, tmp_path):
    told = []
    lock = joblock.JobLock(directory=tmp_path)
    assert lock.acquire("me", on_wait=told.append) is False
    assert told[0]["job"] == "other process" and told[0]["pid"] == other_process.pid


def test_the_lock_comes_free_when_its_holder_dies(other_process, tmp_path):
    other_process.kill()
    other_process.wait()
    with joblock.held("me", directory=tmp_path) as got:
        assert got
    with joblock.held("me again", directory=tmp_path) as got:      # released at the end of the block
        assert got


def test_the_chain_waits_then_runs_without_the_lock_if_it_never_comes(ran, other_process, tmp_path, capsys):
    out = nightly.run("weekly", workers=1, lock_wait_s=0.2, lock_dir=tmp_path)
    assert out["locked"] is False and len(ran) == len(nightly.WEEKLY)
    assert "waiting for the price-jobs lock" in capsys.readouterr().out


# ── the backend's catch-up and recalculation ───────────────────────────────────────────────────────────
def _feed(monkeypatch, tmp_path, mode):
    monkeypatch.setattr(live.subprocess, "run", lambda *a, **k: _backend_ran.append(a[0][2]) or SimpleNamespace(returncode=0))
    monkeypatch.setattr("app.config.config.nightly_runner", mode)
    monkeypatch.setattr(joblock, "LOCK_DIR", tmp_path)
    monkeypatch.setattr("app.prices.catch_up_steps.PATH", tmp_path / "steps.json")
    monkeypatch.setattr(live.LiveFeed, "_stored_session", staticmethod(lambda: DAY))
    feed = live.LiveFeed()
    feed._catch_up_lock.acquire()
    feed._recalc_lock.acquire()
    return feed


_backend_ran: list = []
DAY = date(2026, 12, 24)


def test_in_chain_mode_the_backend_skips_while_a_chain_holds_the_lock(other_process, tmp_path, monkeypatch):
    _backend_ran.clear()
    feed = _feed(monkeypatch, tmp_path, "chain")
    feed._catch_up(None, DAY)
    feed._recalculate()
    assert _backend_ran == [] and feed.state["catching_up"] is None and feed.state["recalculating"] is False
    assert not feed._catch_up_lock.locked() and not feed._recalc_lock.locked()


def test_in_script_mode_nothing_changes_even_with_the_lock_held(other_process, tmp_path, monkeypatch):
    _backend_ran.clear()
    feed = _feed(monkeypatch, tmp_path, "script")
    feed._catch_up(None, DAY)
    feed._recalculate()
    assert _backend_ran == [m.split()[0] for m in (*live.CATCH_UP, *live.RECALCULATE)]
