"""The parallel runner (app/orchestration/runner.py, plan Phase 5). Offline: fake tasks, fake sessions, fake lanes."""
from __future__ import annotations

import threading
import time
from contextlib import contextmanager

import pytest

from app.llm import client as llm
from app.orchestration import runner
from app.orchestration.deadline import current_lanes
from app.orchestration.leases import QueueTimeout
from app.orchestration.tasks import PipelineContext, TaskSpec, build
from app.fundamental.pipeline import orchestrator


class Session:
    made = []

    def __init__(self):
        self.closed = False
        Session.made.append(self)

    def close(self):
        self.closed = True


def _p(name, fn, deps=("root",), **kw):
    return TaskSpec(name, fn, deps=deps, parallel_safe=True, **kw)


def test_parallel_safe_tasks_really_run_side_by_side():
    gate = threading.Barrier(2, timeout=3)                   # would time out if they ran one after the other
    specs = build([TaskSpec("root", lambda c: None), _p("a", lambda c: gate.wait()), _p("b", lambda c: gate.wait()),
                   TaskSpec("end", lambda c: None, deps=("a", "b"))])
    log = runner.run_dag(specs, PipelineContext(), max_workers=2)
    assert {(n, o) for n, o, _ in log} == {("root", "done"), ("a", "done"), ("b", "done"), ("end", "done")}


def test_other_tasks_run_on_the_main_thread_once_no_worker_is_busy():
    seen = []
    specs = build([TaskSpec("root", lambda c: None),
                   _p("slow", lambda c: (time.sleep(0.2), seen.append(("slow", threading.current_thread().name)))),
                   TaskSpec("main", lambda c: seen.append(("main", threading.current_thread().name)), deps=("root",))])
    runner.run_dag(specs, PipelineContext(), max_workers=2)
    assert seen[0][0] == "slow" and seen[1] == ("main", threading.main_thread().name)


def test_each_worker_has_its_own_session_and_closes_it():
    Session.made.clear()
    main, seen = object(), {}
    specs = build([TaskSpec("root", lambda c: seen.update(root=c.db)),
                   _p("a", lambda c: seen.update(a=c.db)), _p("b", lambda c: seen.update(b=c.db)),
                   TaskSpec("end", lambda c: seen.update(end=c.db), deps=("a", "b"))])
    runner.run_dag(specs, PipelineContext(db=main), max_workers=2, session_factory=Session)
    assert seen["root"] is main and seen["end"] is main
    assert seen["a"] is not seen["b"] and {seen["a"], seen["b"]} == set(Session.made) and all(s.closed for s in Session.made)


def test_a_task_past_its_deadline_is_left_behind_and_never_marks_its_step_done(monkeypatch):
    written = []
    monkeypatch.setattr(orchestrator, "_cache_set_now", lambda key, value, ttl: written.append(key))

    def slow(ctx):
        time.sleep(0.6)
        orchestrator.cache_set("slow_step:X", "1", 60)

    def quick(ctx):
        orchestrator.cache_set("quick_step:X", "1", 60)

    ran = []
    specs = build([TaskSpec("root", lambda c: None), _p("slow", slow, deadline_s=0.2), _p("quick", quick),
                   TaskSpec("after", lambda c: ran.append("after"), deps=("slow", "quick"))])
    ctx = PipelineContext()
    log = runner.run_dag(specs, ctx, max_workers=2, grace_s=1.0)
    assert ("slow", "timed_out", 0.2) in log and ctx.timed_out == ["slow"] and ran == ["after"]
    time.sleep(0.1)                                           # the straggler finished inside the grace period
    assert written == ["quick_step:X"]


def test_the_grace_period_is_bounded():
    specs = build([TaskSpec("root", lambda c: None), _p("stuck", lambda c: time.sleep(2), deadline_s=0.1),
                   TaskSpec("after", lambda c: None, deps=("stuck",))])
    t = time.monotonic()
    runner.run_dag(specs, PipelineContext(), max_workers=2, grace_s=0.3)
    assert time.monotonic() - t < 1.2


def test_a_failure_in_a_parallel_group_task_skips_unstarted_ones_and_the_final_task_records_it():
    order = []
    specs = build([TaskSpec("root", lambda c: None),
                   _p("boom", lambda c: (_ for _ in ()).throw(RuntimeError("bad cache")), group="g"),
                   _p("later", lambda c: order.append("later"), deps=("boom",), group="g"),
                   TaskSpec("final", lambda c: order.append(str(c.group_errors["g"])), deps=("boom", "later"), group="g",
                            group_final=True)])
    runner.run_dag(specs, PipelineContext(), max_workers=2)
    assert order == ["bad cache"]


def test_a_failure_outside_a_group_in_a_worker_ends_the_run():
    specs = build([TaskSpec("root", lambda c: None), _p("bad", lambda c: 1 / 0)])
    with pytest.raises(ZeroDivisionError):
        runner.run_dag(specs, PipelineContext(), max_workers=2)


class FakeLanes:
    def __init__(self, full=()):
        self.full, self.held, self.outcomes = set(full), [], []

    @contextmanager
    def lease(self, lane, deadline, ttl_s=None, metrics=None):
        if lane in self.full:
            raise QueueTimeout(lane)
        self.held.append(lane)
        yield

    def outcome(self, lane, limited, metrics=None):
        self.outcomes.append((lane, limited))


def test_every_parallel_task_holds_its_lane_and_a_full_lane_times_out_without_running():
    lanes, ran = FakeLanes(full={"web"}), []
    specs = build([TaskSpec("root", lambda c: None), _p("nse_step", lambda c: ran.append("nse"), lane="nse"),
                   _p("web_step", lambda c: ran.append("web"), lane="web")])
    ctx = PipelineContext()
    runner.run_dag(specs, ctx, max_workers=2, limiter=lanes)
    assert ran == ["nse"] and lanes.held == ["nse"] and ctx.timed_out == ["web_step"]


def test_model_calls_report_429s_to_their_lane():
    lanes = FakeLanes()
    token = current_lanes.set(lanes)
    try:
        llm._report_lanes(llm.LLMCallResult(tier="fast", errors=["rate limit: 429"], provider="groq"))
        llm._report_lanes(llm.LLMCallResult(tier="reasoning", provider="claude"))
        llm._report_lanes(llm.LLMCallResult(tier="fast", errors=["transient: Error code: 529 overloaded"]))
    finally:
        current_lanes.reset(token)
    assert lanes.outcomes == [("claude_fast", True), ("groq", False), ("claude_reasoning", False), ("claude_fast", True)]


def test_a_full_model_lane_is_a_queue_timeout_not_a_crash(monkeypatch):
    monkeypatch.setattr(llm.config, "llm_primary", "claude")
    monkeypatch.setattr(llm, "_ask_groq", lambda result, *a, **k: None)
    token = current_lanes.set(FakeLanes(full={"claude_fast"}))
    try:
        r = llm.ask("s", "u", tier="fast")
    finally:
        current_lanes.reset(token)
    assert r.failure_kind == "queue_timeout" and r.errors[0].startswith("queue:")
