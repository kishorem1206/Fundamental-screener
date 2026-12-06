"""How many tasks may use an outside service at once, across every process (plan Phase 5).

One Redis sorted set per lane (`<redis_key_prefix>lim:<lane>`): each member is a lease token, scored by its expiry
time from Redis's own clock, so every process agrees on time. All changes are atomic Lua scripts:
  acquire(lane, token, ttl)  drop expired leases (crash recovery), then add the token if fewer than `slots` are held
  release(lane, token)       remove that token only: a worker can never release another worker's lease
  renew(lane, token, ttl)    extend the expiry only if the token is still held (heartbeat for long tasks)
  outcome(lane, limited)     adaptive slots: a 429/529 halves the lane's slots (at least 1) and starts a cool-down;
                             20 successes in a row after the cool-down add one slot, up to the lane's cap

Waiting: acquire is retried with jittered backoff until the task's deadline, then QueueTimeout.
Redis down: each process falls back to an in-process semaphore of ONE slot per lane (logged); it never fails open.
"""
from __future__ import annotations

import random
import threading
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field

from app.config import config
from app.logger import logger
from app.orchestration import lanes

COOL_DOWN_MS = 60_000
GROW_AFTER = 20
HEARTBEAT_FRACTION = 3          # renew every ttl / 3
MIN_TTL_S = 30.0

_NOW = "local t = redis.call('TIME'); local now = tonumber(t[1]) * 1000 + math.floor(tonumber(t[2]) / 1000)\n"
_ACQUIRE = _NOW + """
local reaped = redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now)
local slots = tonumber(redis.call('GET', KEYS[2]) or ARGV[3])
if redis.call('ZSCORE', KEYS[1], ARGV[1]) then
  redis.call('ZADD', KEYS[1], now + tonumber(ARGV[2]), ARGV[1])
  return {1, reaped, slots}
end
if redis.call('ZCARD', KEYS[1]) < slots then
  redis.call('ZADD', KEYS[1], now + tonumber(ARGV[2]), ARGV[1])
  return {1, reaped, slots}
end
return {0, reaped, slots}
"""
_RELEASE = "return redis.call('ZREM', KEYS[1], ARGV[1])"
_RENEW = _NOW + """
if redis.call('ZSCORE', KEYS[1], ARGV[1]) then
  redis.call('ZADD', KEYS[1], 'XX', now + tonumber(ARGV[2]), ARGV[1])
  return 1
end
return 0
"""
_OUTCOME = _NOW + """
local keep = 86400000
local slots = tonumber(redis.call('GET', KEYS[1]) or ARGV[2])
local cap = tonumber(ARGV[3])
if ARGV[1] == 'limited' then
  local new = math.max(1, math.floor(slots / 2))
  redis.call('SET', KEYS[1], new, 'PX', keep)
  redis.call('SET', KEYS[2], 0, 'PX', keep)
  redis.call('SET', KEYS[3], now + tonumber(ARGV[4]), 'PX', keep)
  return {slots, new}
end
local streak = redis.call('INCR', KEYS[2])
redis.call('PEXPIRE', KEYS[2], keep)
local cool = tonumber(redis.call('GET', KEYS[3]) or 0)
if streak >= tonumber(ARGV[5]) and now >= cool and slots < cap then
  redis.call('SET', KEYS[1], slots + 1, 'PX', keep)
  redis.call('SET', KEYS[2], 0, 'PX', keep)
  return {slots, slots + 1}
end
return {slots, slots}
"""


class QueueTimeout(Exception):
    """No slot in the lane before the task's deadline (failure_kind=queue_timeout)."""


@dataclass
class LeaseMetrics:
    """One run's counters (logged and stored with the run)."""
    acquired: int = 0
    waited: int = 0
    wait_s_total: float = 0.0
    wait_s_max: float = 0.0
    queue_timeouts: int = 0
    reaped: int = 0
    limited: int = 0
    slot_changes: list = field(default_factory=list)
    fallback: bool = False
    by_lane: dict = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def add_wait(self, lane: str, seconds: float, reaped: int) -> None:
        with self._lock:
            self.acquired += 1
            self.reaped += reaped
            self.by_lane[lane] = self.by_lane.get(lane, 0) + 1
            if seconds > 0.05:
                self.waited += 1
                self.wait_s_total += seconds
                self.wait_s_max = max(self.wait_s_max, seconds)

    def as_dict(self) -> dict:
        with self._lock:
            return {k: (round(v, 3) if isinstance(v, float) else v) for k, v in self.__dict__.items() if not k.startswith("_")}


class LaneLimiter:
    def __init__(self, client=None, prefix: str | None = None, slots: dict | None = None, caps: dict | None = None):
        self._client = client
        self.prefix = (prefix if prefix is not None else config.redis_key_prefix) + "lim:"
        self.slots = dict(slots or lanes.LANES)
        self.caps = {**self.slots, **(caps if caps is not None else lanes.CAPS)}
        self._scripts = None
        self._local = {}
        self._local_lock = threading.Lock()
        self._warned = False

    # ── redis ──
    def _redis(self):
        if self._client is None:
            import redis as redis_lib
            self._client = redis_lib.from_url(config.redis_url, decode_responses=True, socket_timeout=5,
                                              socket_connect_timeout=5)
        if self._scripts is None:
            c = self._client
            self._scripts = {name: c.register_script(src) for name, src in
                             (("acquire", _ACQUIRE), ("release", _RELEASE), ("renew", _RENEW), ("outcome", _OUTCOME))}
        return self._scripts

    def _key(self, lane: str, part: str = "") -> str:
        return f"{self.prefix}{lane}{':' + part if part else ''}"

    def acquire(self, lane: str, token: str, ttl_s: float) -> tuple[bool, int]:
        ok, reaped, _ = self._redis()["acquire"](keys=[self._key(lane), self._key(lane, "slots")],
                                                args=[token, int(ttl_s * 1000), self.slots[lane]])
        return bool(ok), int(reaped)

    def release(self, lane: str, token: str) -> bool:
        return bool(self._redis()["release"](keys=[self._key(lane)], args=[token]))

    def renew(self, lane: str, token: str, ttl_s: float) -> bool:
        return bool(self._redis()["renew"](keys=[self._key(lane)], args=[token, int(ttl_s * 1000)]))

    def outcome(self, lane: str, limited: bool, metrics: LeaseMetrics | None = None) -> tuple[int, int] | None:
        if self.slots.get(lane) is None:
            return None
        try:
            before, after = self._redis()["outcome"](
                keys=[self._key(lane, "slots"), self._key(lane, "streak"), self._key(lane, "cool")],
                args=["limited" if limited else "ok", self.slots[lane], self.caps[lane], COOL_DOWN_MS, GROW_AFTER])
        except Exception as e:  # noqa: BLE001 — adaptive slots are best effort
            logger.warning("lane outcome not recorded", lane=lane, error=str(e))
            return None
        if metrics is not None:
            with metrics._lock:
                metrics.limited += int(limited)
                if before != after:
                    metrics.slot_changes.append((lane, int(before), int(after)))
        if before != after:
            logger.info("lane slots changed", lane=lane, before=before, after=after, reason="429/529" if limited else "steady")
        return int(before), int(after)

    # ── fallback ──
    def _fallback(self, lane: str) -> threading.Semaphore:
        with self._local_lock:
            if not self._warned:
                logger.error("lease store (Redis) unavailable: this process allows ONE task per lane until it is back")
                self._warned = True
            return self._local.setdefault(lane, threading.Semaphore(1))

    @contextmanager
    def lease(self, lane: str, deadline: float, ttl_s: float | None = None, metrics: LeaseMetrics | None = None):
        """Hold one slot of `lane` for the body. `deadline` is absolute (time.monotonic())."""
        if self.slots.get(lanes.check(lane)) is None:          # an unlimited lane
            yield
            return
        ttl = max(MIN_TTL_S, ttl_s or MIN_TTL_S)
        token = uuid.uuid4().hex
        started = time.monotonic()
        attempt = 0
        sem = None
        while True:
            try:
                ok, reaped = self.acquire(lane, token, ttl)
            except Exception as e:  # noqa: BLE001 — Redis unreachable: one slot per lane in this process
                logger.warning("lease store error; using the in-process lane limit", lane=lane, error=str(e))
                sem = self._fallback(lane)
                if metrics is not None:
                    metrics.fallback = True
                if not sem.acquire(timeout=max(0.0, deadline - time.monotonic())):
                    if metrics is not None:
                        with metrics._lock:
                            metrics.queue_timeouts += 1
                    raise QueueTimeout(f"no {lane} slot before the deadline (in-process limit)") from None
                ok, reaped = True, 0
            if ok:
                break
            if time.monotonic() >= deadline:
                if metrics is not None:
                    with metrics._lock:
                        metrics.queue_timeouts += 1
                raise QueueTimeout(f"no {lane} slot before the deadline")
            attempt += 1
            pause = min(1.0, 0.05 * 2 ** min(attempt, 5)) * random.uniform(0.5, 1.5)
            time.sleep(max(0.0, min(pause, deadline - time.monotonic())))
        if metrics is not None:
            metrics.add_wait(lane, time.monotonic() - started, reaped)
        stop = threading.Event()
        beat = None
        if sem is None:
            def heartbeat():
                while not stop.wait(ttl / HEARTBEAT_FRACTION):
                    try:
                        if not self.renew(lane, token, ttl):
                            logger.warning("lease lost before the task finished", lane=lane)
                            return
                    except Exception as e:  # noqa: BLE001
                        logger.warning("lease renew failed", lane=lane, error=str(e))
            beat = threading.Thread(target=heartbeat, name=f"lease-{lane}", daemon=True)
            beat.start()
        try:
            yield
        finally:
            stop.set()
            if sem is not None:
                sem.release()
            else:
                try:
                    self.release(lane, token)
                except Exception as e:  # noqa: BLE001 — the lease expires at its TTL anyway
                    logger.warning("lease release failed; it expires on its own", lane=lane, error=str(e))
