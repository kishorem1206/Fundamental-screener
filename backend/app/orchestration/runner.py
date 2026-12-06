"""Run a built task list (tasks.build) on a PipelineContext.

run_sequential  the declared order, one task after another.
run_dag         a scheduler over the dependency graph that always starts the FIRST ready task in declared order.
                Declaration order is topological, so with max_workers=1 it runs exactly the sequential order.
                With more workers (Phase 5), tasks marked parallel_safe run side by side in worker threads, each
                with its own DB session, holding a slot of its lane (leases.py) for the whole task; every other
                task runs on the main thread, alone, once no worker is running.

Both: a task's exception ends the run (the caller's handler marks the analysis FAILED, as before), except inside
a group, where it is recorded in ctx.group_errors and the group's remaining tasks are skipped until its
group-final task, which records the outcome. PipelineStop ends the run quietly. Each task runs under its absolute
deadline (deadline.current_deadline), which covers waiting for a lane slot. In the parallel runner a task past
its deadline is marked timed_out and left running: its cancel flag stops it marking its step done in the cache,
its writes are idempotent, and the next main-thread task waits at most `grace_s` for it.
"""
from __future__ import annotations

import contextvars
import threading
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import nullcontext

from app.logger import logger
from app.orchestration.deadline import current_cancel, current_deadline, current_lanes
from app.orchestration.leases import LaneLimiter, LeaseMetrics, QueueTimeout
from app.orchestration.tasks import PipelineContext, PipelineStop, TaskSpec

GRACE_S = 30.0
LEASE_TTL_S = 90.0              # renewed every 30 s while the task runs; a crashed process's lease expires in 90 s


def _skipped(spec: TaskSpec, ctx: PipelineContext) -> bool:
    return bool(spec.group) and spec.group in ctx.group_errors and not spec.group_final


def _run_one(spec: TaskSpec, ctx: PipelineContext, log: list, deadline: float | None = None) -> None:
    started = time.monotonic()
    token = current_deadline.set(deadline if deadline is not None else started + spec.deadline_s)
    outcome = "done"
    try:
        spec.run(ctx)
    except PipelineStop:
        outcome = "stopped"
        raise
    except Exception as e:  # noqa: BLE001
        if spec.group and not spec.group_final:
            ctx.group_errors[spec.group] = e
            outcome = "group_failed"
            logger.warning("task failed; rest of its group skipped", task=spec.name, group=spec.group, error=str(e))
        else:
            outcome = "failed"
            raise
    finally:
        current_deadline.reset(token)
        elapsed = time.monotonic() - started
        log.append((spec.name, outcome, round(elapsed, 3)))
        if elapsed > spec.deadline_s:
            logger.warning("task over its time budget", task=spec.name, elapsed_s=round(elapsed, 1), budget_s=spec.deadline_s)


def run_sequential(specs: list[TaskSpec], ctx: PipelineContext) -> list[tuple]:
    log: list = []
    try:
        for spec in specs:
            if _skipped(spec, ctx):
                log.append((spec.name, "skipped", 0.0))
                continue
            _run_one(spec, ctx, log)
    except PipelineStop:
        pass
    return log


def run_dag(specs: list[TaskSpec], ctx: PipelineContext, max_workers: int = 1, *, limiter: LaneLimiter | None = None,
            metrics: LeaseMetrics | None = None, session_factory=None, grace_s: float = GRACE_S) -> list[tuple]:
    if max_workers < 1:
        raise ValueError("max_workers must be at least 1")
    if max_workers > 1:
        return _run_parallel(specs, ctx, max_workers, limiter, metrics, session_factory, grace_s)
    log: list = []
    done: set[str] = set()
    pending = list(specs)
    try:
        while pending:
            ready = [s for s in pending if all(d in done for d in s.deps)]
            if not ready:
                raise RuntimeError(f"no task can start: {[s.name for s in pending]}")
            spec = ready[0]
            pending.remove(spec)
            if _skipped(spec, ctx):
                log.append((spec.name, "skipped", 0.0))
            else:
                _run_one(spec, ctx, log)
            done.add(spec.name)
    except PipelineStop:
        pass
    return log


# ── Phase 5: several workers ──────────────────────────────────────────────────────────────────────────────
class _Lanes:
    """What app/llm/client.py sees as current_lanes inside a worker: model-lane leases and 429/529 reports."""

    def __init__(self, limiter: LaneLimiter, metrics: LeaseMetrics | None):
        self.limiter, self.metrics = limiter, metrics

    def lease(self, lane: str, deadline: float):
        return self.limiter.lease(lane, deadline, ttl_s=LEASE_TTL_S, metrics=self.metrics)

    def outcome(self, lane: str, limited: bool):
        return self.limiter.outcome(lane, limited, self.metrics)


def _warm(ctx: PipelineContext) -> None:
    """Load the expired columns of every ORM object the tasks share, on the main session and thread, so a worker
    reading `stock.id` never triggers a reload through a session that is not its own."""
    from sqlalchemy import inspect as sa_inspect
    from sqlalchemy.exc import NoInspectionAvailable

    for value in list(ctx.__dict__.values()):
        try:
            state = sa_inspect(value)
        except NoInspectionAvailable:
            continue
        mapper = getattr(state, "mapper", None)
        if mapper is None or state.session is None:
            continue
        columns = {a.key for a in mapper.column_attrs}
        if columns & set(state.unloaded):
            state.session.refresh(value)


def _work(spec: TaskSpec, ctx: PipelineContext, log: list, deadline: float, cancel: threading.Event,
          limiter: LaneLimiter | None, metrics: LeaseMetrics | None, session_factory) -> None:
    current_cancel.set(cancel)
    current_lanes.set(_Lanes(limiter, metrics) if limiter is not None else None)
    session = session_factory() if session_factory is not None else None
    if session is not None:
        ctx.bind_thread_db(session)
    try:
        hold = limiter.lease(spec.lane, deadline, ttl_s=LEASE_TTL_S, metrics=metrics) if limiter is not None else nullcontext()
        try:
            with hold:
                _run_one(spec, ctx, log, deadline=deadline)
        except QueueTimeout as e:
            ctx.timed_out.append(spec.name)
            log.append((spec.name, "queue_timeout", round(time.monotonic() - (deadline - spec.deadline_s), 3)))
            logger.warning("task never got a lane slot; continuing without it", task=spec.name, lane=spec.lane, error=str(e))
    finally:
        if session is not None:
            ctx.unbind_thread_db()
            session.close()


def _run_parallel(specs, ctx, max_workers, limiter, metrics, session_factory, grace_s) -> list[tuple]:
    log: list = []
    done: set[str] = set()
    pending = list(specs)
    running: dict = {}           # future -> (spec, deadline, cancel)
    stragglers: list = []
    pool = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="pipeline-task")
    try:
        while pending or running:
            for spec in list(pending):                          # declared order
                if not all(d in done for d in spec.deps):
                    continue
                if _skipped(spec, ctx):
                    pending.remove(spec)
                    log.append((spec.name, "skipped", 0.0))
                    done.add(spec.name)
                    continue
                if not spec.parallel_safe:
                    if running:
                        break                                     # main-thread tasks run alone
                    if stragglers:
                        wait(stragglers, timeout=grace_s)
                        stragglers = [f for f in stragglers if not f.done()]
                    pending.remove(spec)
                    _run_one(spec, ctx, log)
                    done.add(spec.name)
                    break                                         # rescan: more may be ready now
                if len(running) >= max_workers:
                    break
                pending.remove(spec)
                _warm(ctx)
                deadline = time.monotonic() + spec.deadline_s
                cancel = threading.Event()
                future = pool.submit(contextvars.copy_context().run, _work, spec, ctx, log, deadline, cancel, limiter,
                                     metrics, session_factory)
                running[future] = (spec, deadline, cancel)
            else:
                if not running and pending:
                    raise RuntimeError(f"no task can start: {[s.name for s in pending]}")
            if not running:
                continue
            nearest = min(d for _, d, _ in running.values())
            finished, _ = wait(list(running), timeout=max(0.0, nearest - time.monotonic()), return_when=FIRST_COMPLETED)
            for future in finished:
                spec, _, _ = running.pop(future)
                done.add(spec.name)
                error = future.exception()
                if error is not None:                            # not a group failure: end the run as before
                    for _, _, c in running.values():
                        c.set()
                    raise error
            now = time.monotonic()
            for future, (spec, dl, cancel) in list(running.items()):
                if now >= dl:
                    cancel.set()
                    running.pop(future)
                    stragglers.append(future)
                    done.add(spec.name)
                    ctx.timed_out.append(spec.name)
                    log.append((spec.name, "timed_out", round(spec.deadline_s, 3)))
                    logger.warning("task past its deadline; continuing without it", task=spec.name, budget_s=spec.deadline_s)
    except PipelineStop:
        pass
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    return log
