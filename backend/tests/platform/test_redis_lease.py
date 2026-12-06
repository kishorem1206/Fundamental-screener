"""app/orchestration/leases.py against the local Redis, under a throwaway key prefix (plan Phase 5)."""
from __future__ import annotations

import json
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

import pytest

from app.orchestration import leases
from app.orchestration.leases import LaneLimiter, LeaseMetrics, QueueTimeout

BACKEND = Path(__file__).resolve().parents[2]


@pytest.fixture()
def redis_client():
    import redis

    from app.config import config
    client = redis.from_url(config.redis_url, decode_responses=True, socket_connect_timeout=2)
    try:
        client.ping()
    except Exception:  # noqa: BLE001
        pytest.skip("Redis not reachable")
    prefix = f"fa_test_lease:{uuid.uuid4().hex[:8]}:"
    yield client, prefix
    for key in client.scan_iter(prefix + "*"):
        client.delete(key)


def _limiter(redis_client, slots=1, caps=None):
    client, prefix = redis_client
    return LaneLimiter(client=client, prefix=prefix, slots={"nse": slots, "claude_fast": slots}, caps=caps or {})


def test_a_lane_never_holds_more_than_its_slots(redis_client):
    lim = _limiter(redis_client, slots=2)
    assert lim.acquire("nse", "a", 30)[0] and lim.acquire("nse", "b", 30)[0]
    assert not lim.acquire("nse", "c", 30)[0]
    assert lim.acquire("nse", "a", 30)[0]                     # the same token again just renews


def test_only_the_holder_can_release_its_lease(redis_client):
    lim = _limiter(redis_client)
    assert lim.acquire("nse", "mine", 30)[0]
    assert lim.release("nse", "someone-else") is False
    assert not lim.acquire("nse", "other", 30)[0]
    assert lim.release("nse", "mine") is True and lim.acquire("nse", "other", 30)[0]


def test_an_abandoned_lease_expires_and_is_reaped(redis_client):
    lim = _limiter(redis_client)
    assert lim.acquire("nse", "crashed", 0.3)[0]
    assert not lim.acquire("nse", "next", 30)[0]
    time.sleep(0.45)
    ok, reaped = lim.acquire("nse", "next", 30)
    assert ok and reaped == 1


def test_renew_extends_only_a_lease_still_held(redis_client):
    lim = _limiter(redis_client)
    assert lim.acquire("nse", "a", 0.4)[0]
    assert lim.renew("nse", "a", 30) and not lim.renew("nse", "ghost", 30)
    time.sleep(0.5)
    assert not lim.acquire("nse", "b", 30)[0]                 # still held thanks to the renewal


def test_waiting_ends_with_queue_timeout_at_the_deadline(redis_client):
    lim, m = _limiter(redis_client), LeaseMetrics()
    assert lim.acquire("nse", "holder", 30)[0]
    t = time.monotonic()
    with pytest.raises(QueueTimeout):
        with lim.lease("nse", time.monotonic() + 0.4, metrics=m):
            pass
    assert 0.35 < time.monotonic() - t < 1.5 and m.queue_timeouts == 1


def test_429s_halve_a_lane_and_steady_success_grows_it_back_to_its_cap(redis_client, monkeypatch):
    monkeypatch.setattr(leases, "COOL_DOWN_MS", 0)
    lim, m = _limiter(redis_client, slots=4, caps={"claude_fast": 4}), LeaseMetrics()
    assert lim.outcome("claude_fast", True, m) == (4, 2)
    assert lim.outcome("claude_fast", True, m) == (2, 1)
    assert lim.outcome("claude_fast", True, m) == (1, 1)          # never below one
    for _ in range(leases.GROW_AFTER - 1):
        assert lim.outcome("claude_fast", False, m)[1] == 1
    assert lim.outcome("claude_fast", False, m) == (1, 2)
    assert m.limited == 3 and ("claude_fast", 4, 2) in m.slot_changes


def test_no_growth_during_the_cool_down(redis_client):
    lim = _limiter(redis_client, slots=2, caps={"claude_fast": 4})
    lim.outcome("claude_fast", True)                               # 2 -> 1, cool-down 60 s
    for _ in range(leases.GROW_AFTER + 5):
        lim.outcome("claude_fast", False)
    assert lim.outcome("claude_fast", False)[1] == 1


def test_redis_down_means_one_slot_per_lane_in_this_process_never_unlimited():
    class Down:
        def register_script(self, src):
            def run(**kw):
                raise ConnectionError("redis down")
            return run

    lim, m = LaneLimiter(client=Down(), prefix="x:", slots={"nse": 4}), LeaseMetrics()
    inside, peak, lock = [0], [0], threading.Lock()

    def worker():
        with lim.lease("nse", time.monotonic() + 5, metrics=m):
            with lock:
                inside[0] += 1
                peak[0] = max(peak[0], inside[0])
            time.sleep(0.1)
            with lock:
                inside[0] -= 1

    threads = [threading.Thread(target=worker) for _ in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert peak[0] == 1 and m.fallback


_PROCESS = """
import json, sys, time
sys.path.insert(0, sys.argv[1])
import redis
from app.config import config
from app.orchestration.leases import LaneLimiter
lim = LaneLimiter(client=redis.from_url(config.redis_url, decode_responses=True), prefix=sys.argv[2], slots={"nse": 2})
spans = []
for _ in range(4):
    with lim.lease("nse", time.monotonic() + 30):
        start = time.time(); time.sleep(0.15); spans.append((start, time.time()))
print(json.dumps(spans))
"""


def test_four_processes_never_hold_more_than_two_slots(redis_client):
    _, prefix = redis_client
    procs = [subprocess.Popen([sys.executable, "-c", _PROCESS, str(BACKEND), prefix], stdout=subprocess.PIPE, text=True,
                              cwd=BACKEND) for _ in range(4)]
    spans = [s for p in procs for s in json.loads(p.communicate(timeout=60)[0].strip().splitlines()[-1])]
    assert len(spans) == 16
    events = sorted([(a, 1) for a, _ in spans] + [(b, -1) for _, b in spans], key=lambda e: (e[0], e[1]))
    held, peak = 0, 0
    for _, step in events:
        held += step
        peak = max(peak, held)
    assert peak == 2
