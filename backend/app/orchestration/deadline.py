"""Per-task context the runner sets and lower layers read, without changing any signature.

current_deadline  the running task's absolute deadline (time.monotonic()); app/llm/client.py::ask caps its own
                  deadline by it, so a task's budget covers its model calls, retries and fallbacks.
current_cancel    set by the parallel runner: an Event that is set once the task is past its deadline. The
                  orchestrator's cache_set checks it, so a timed-out step is never marked done.
current_lanes     set by the parallel runner: an object with lease(lane, deadline) (a context manager holding one
                  slot of a lane) and outcome(lane, limited). app/llm/client.py wraps each Claude/Groq request in
                  the model's lane and reports 429/529s, which shrink the lane (leases.py).
All three are None outside a pipeline task, where everything behaves as before.
"""
from __future__ import annotations

from contextvars import ContextVar

current_deadline: ContextVar[float | None] = ContextVar("current_deadline", default=None)
current_cancel: ContextVar[object | None] = ContextVar("current_cancel", default=None)
current_lanes: ContextVar[object | None] = ContextVar("current_lanes", default=None)
