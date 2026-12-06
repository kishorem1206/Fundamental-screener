"""Task specs, the checks made when a task list is built, and the context the tasks share."""
from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass

from app.orchestration import lanes


class PipelineStop(Exception):
    """A task ended the run on purpose (the old pipeline's early `return`): the runner stops, no error."""


@dataclass(frozen=True)
class TaskSpec:
    name: str
    run: Callable[["PipelineContext"], None]
    deps: tuple[str, ...] = ()
    owns: tuple[str, ...] = ()        # datasets this task writes (tables, ledger metric families, cache keys)
    lane: str = "local"
    deadline_s: float = 600.0         # the whole task: waits, requests, retries, fallbacks
    group: str | None = None          # a group behaves like one try block: a failure skips the rest of it
    group_final: bool = False         # runs even after a failure in its group, to record the outcome
    parallel_safe: bool = False       # may run in a worker thread beside others (own DB session; touches no
                                      # analysis row or stage status); others run on the main thread, alone


class PipelineContext:
    """What the tasks share: the old pipeline's local variables, by name. Reading a name no earlier task set
    raises NameError, as reading an unassigned local did, so failure paths behave as before."""

    def __init__(self, **values):
        main_db = values.pop("db", None)
        self.__dict__.update(values)
        self.__dict__["_main_db"] = main_db
        self.__dict__["_thread"] = threading.local()
        self.__dict__.setdefault("group_errors", {})
        self.__dict__.setdefault("timed_out", [])

    @property
    def db(self):
        """The main session, or the worker thread's own session inside a parallel task (sessions are not
        thread-safe)."""
        return getattr(self._thread, "db", None) or self._main_db

    def bind_thread_db(self, session) -> None:
        self._thread.db = session

    def unbind_thread_db(self) -> None:
        self._thread.db = None

    def __getattr__(self, name: str):
        raise NameError(f"name '{name}' is not defined")

    def __contains__(self, name: str) -> bool:
        return name == "db" or name in self.__dict__

    def export(self, scope: dict, names: tuple[str, ...]) -> None:
        for name in names:
            if name in scope:
                self.__dict__[name] = scope[name]


def build(specs: list[TaskSpec]) -> list[TaskSpec]:
    """Check a task list and return it. Raises ValueError when:
    - two tasks share a name, or a dependency is unknown or declared later (the order must be runnable as is);
    - a lane is unknown, or a group-final task is not the last of its group;
    - two tasks write the same dataset and neither depends (directly or not) on the other, i.e. they could
      run at the same time once Phase 5 allows more than one worker."""
    seen: dict[str, TaskSpec] = {}
    for s in specs:
        if s.name in seen:
            raise ValueError(f"task {s.name!r} declared twice")
        for d in s.deps:
            if d not in seen:
                raise ValueError(f"task {s.name!r} depends on {d!r}, which is unknown or declared after it")
        lanes.check(s.lane)
        seen[s.name] = s
    groups: dict[str, list[TaskSpec]] = {}
    for s in specs:
        if s.group:
            groups.setdefault(s.group, []).append(s)
    for g, members in groups.items():
        finals = [m for m in members if m.group_final]
        if len(finals) > 1 or (finals and members[-1] is not finals[0]):
            raise ValueError(f"group {g!r}: the group-final task must be its last task")
    up = _ancestors(specs)
    owners: dict[str, list[str]] = {}
    for s in specs:
        for dataset in s.owns:
            for other in owners.get(dataset, []):
                if other not in up[s.name]:
                    raise ValueError(f"{s.name!r} and {other!r} both write {dataset!r} but neither waits for the other")
            owners.setdefault(dataset, []).append(s.name)
    return specs


def _ancestors(specs: list[TaskSpec]) -> dict[str, set[str]]:
    """Every task each task waits for, directly or not (declaration order is topological, checked in build)."""
    out: dict[str, set[str]] = {}
    for s in specs:
        found: set[str] = set()
        for d in s.deps:
            found |= {d} | out[d]
        out[s.name] = found
    return out
