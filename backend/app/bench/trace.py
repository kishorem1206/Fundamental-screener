"""Trace of what one run did, in order: pipeline stages, Redis cache operations, database writes,
LLM calls, skipped document writes and external requests (added by app/bench/replay.py).

Phase 4's sequential-equivalence check compares two traces event by event, so every event carries only
values that should be identical between equivalent runs; volatile values (timings, generated ids,
timestamps) sit under the separate "info" key, which `comparable()` drops.

    rec = TraceRecorder()
    rec.install(engine=get_engine())
    try: run...
    finally: rec.uninstall()
    rec.dump(path)
"""
from __future__ import annotations

import hashlib
import json
import re
import threading
import time
from pathlib import Path
from typing import Any, Callable

_WRITE_SQL = re.compile(r'^\s*(INSERT\s+INTO|UPDATE|DELETE\s+FROM)\s+("?[\w.]+"?)', re.IGNORECASE)

# Redis client methods worth recording: (operation, ttl argument position or kwarg).
_REDIS_OPS = {
    "get", "mget", "exists", "set", "setex", "psetex", "delete", "expire", "incr", "incrby",
    "hget", "hgetall", "hset", "hdel", "lpush", "rpush", "lrange", "ltrim", "sadd", "smembers",
    "zadd", "zrange", "zrangebyscore", "zrem", "zremrangebyscore", "publish",
}


def sha(value: Any) -> str:
    if not isinstance(value, (bytes, str)):
        value = json.dumps(value, sort_keys=True, default=str)
    if isinstance(value, str):
        value = value.encode()
    return hashlib.sha256(value).hexdigest()[:16]


class _RedisProxy:
    """Stands in for a redis client and records cache operations before passing them on."""

    def __init__(self, real, recorder: "TraceRecorder", prefixes: tuple[str, ...]):
        self._real = real
        self._rec = recorder
        self._prefixes = prefixes

    def _strip(self, key):
        if isinstance(key, bytes):
            key = key.decode(errors="replace")
        if isinstance(key, str):
            for p in self._prefixes:
                if key.startswith(p):
                    return p, key[len(p):]
        return None, key

    def __getattr__(self, name):
        attr = getattr(self._real, name)
        if name not in _REDIS_OPS or not callable(attr):
            return attr

        def recorded(*args, **kwargs):
            result = attr(*args, **kwargs)
            prefix, key = self._strip(args[0]) if args else (None, None)
            event: dict = {"op": name, "key": key, "prefix": prefix}
            if name == "setex" and len(args) > 1:
                event["ttl"] = int(args[1].total_seconds()) if hasattr(args[1], "total_seconds") else args[1]
            elif name == "set" and ("ex" in kwargs or "px" in kwargs):
                event["ttl"] = kwargs.get("ex") or kwargs.get("px")
            elif name == "expire" and len(args) > 1:
                event["ttl"] = args[1]
            if name in ("get", "hget"):
                event["hit"] = result is not None
            self._rec.add("redis", **event)
            return result

        return recorded


class TraceRecorder:
    def __init__(self):
        self.events: list[dict] = []
        self._lock = threading.Lock()
        self._restore: list[Callable[[], None]] = []
        self._started = time.monotonic()

    # ── recording ──────────────────────────────────────────────────────────
    def add(self, kind: str, info: dict | None = None, **data) -> None:
        with self._lock:
            event = {"seq": len(self.events), "kind": kind, "thread": threading.current_thread().name, **data}
            event["info"] = {"t": round(time.monotonic() - self._started, 3), **(info or {})}
            self.events.append(event)

    def _patch(self, owner, name: str, replacement) -> None:
        original = getattr(owner, name)
        setattr(owner, name, replacement)
        self._restore.append(lambda: setattr(owner, name, original))

    # ── installation ───────────────────────────────────────────────────────
    def install(self, engine=None, *, redis: bool = True, stages: bool = True, llm: bool = True,
                storage: bool = True) -> "TraceRecorder":
        if redis:
            self._install_redis()
        if engine is not None:
            self._install_db(engine)
        if stages:
            self._install_stages()
        if llm:
            self._install_llm()
        if storage:
            self._install_storage()
        return self

    def uninstall(self) -> None:
        while self._restore:
            self._restore.pop()()

    def _install_redis(self) -> None:
        from app.config import config
        from app.infrastructure.redis import client as fa_redis
        from app.infrastructure.redis import technical_client as tech_redis

        prefixes = (config.redis_key_prefix, config.technical_redis_key_prefix)
        rec = self
        fa_get, tech_get = fa_redis._get_client, tech_redis.get_redis

        def fa_client():
            real = fa_get()
            return None if real is None else _RedisProxy(real, rec, prefixes)

        def tech_client():
            return _RedisProxy(tech_get(), rec, prefixes)

        self._patch(fa_redis, "_get_client", fa_client)
        self._patch(tech_redis, "get_redis", tech_client)

    def _install_db(self, engine) -> None:
        from sqlalchemy import event, inspect
        from sqlalchemy.orm import Session

        rec = self

        def before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
            m = _WRITE_SQL.match(statement)
            if not m:
                return
            op = m.group(1).split()[0].upper()
            rows = len(parameters) if executemany and isinstance(parameters, (list, tuple)) else 1
            rec.add("sql", op=op, table=m.group(2).strip('"'), rows=rows)

        def after_flush(session, flush_context):
            for label, objs in (("insert", session.new), ("update", session.dirty), ("delete", session.deleted)):
                for obj in list(objs):
                    if label == "update" and not session.is_modified(obj):
                        continue
                    try:
                        mapper = inspect(obj).mapper
                        pk = [str(v) for v in mapper.primary_key_from_instance(obj)]
                        table = mapper.local_table.name
                    except Exception:  # noqa: BLE001
                        continue
                    rec.add("orm", op=label, table=table, pk=pk)

        event.listen(engine, "before_cursor_execute", before_cursor_execute)
        event.listen(Session, "after_flush", after_flush)
        self._restore.append(lambda: event.remove(engine, "before_cursor_execute", before_cursor_execute))
        self._restore.append(lambda: event.remove(Session, "after_flush", after_flush))

    def _install_stages(self) -> None:
        from app.fundamental.pipeline import orchestrator

        rec = self
        set_stage, log_run = orchestrator._set_stage, orchestrator._log_agent_run

        def traced_set_stage(db, analysis, stage_key, status, *args, **kwargs):
            rec.add("stage", stage=stage_key, status=status)
            return set_stage(db, analysis, stage_key, status, *args, **kwargs)

        def traced_log_run(db, analysis_id, stage, agent, status, *args, **kwargs):
            rec.add("agent_run", stage=stage, agent=agent, status=status,
                    info={"duration_ms": kwargs.get("duration_ms"), "tokens": kwargs.get("token_count"),
                          "model": kwargs.get("model_used")})
            return log_run(db, analysis_id, stage, agent, status, *args, **kwargs)

        self._patch(orchestrator, "_set_stage", traced_set_stage)
        self._patch(orchestrator, "_log_agent_run", traced_log_run)

    def _install_llm(self) -> None:
        from app.llm.client import LLMClient

        rec = self
        chat = LLMClient.chat

        def traced_chat(client, system_prompt, user_prompt, json_mode=False, max_tokens=None):
            started = time.monotonic()
            prompt = sha([system_prompt, user_prompt])
            try:
                text = chat(client, system_prompt, user_prompt, json_mode=json_mode, max_tokens=max_tokens)
            except Exception as e:
                rec.add("llm", prompt=prompt, ok=False, info={"model": client._model, "error": str(e)[:200],
                                                            "elapsed_s": round(time.monotonic() - started, 2)})
                raise
            rec.add("llm", prompt=prompt, ok=True, json_mode=json_mode, response=sha(text),
                    used_fallback=client.last_used_fallback,
                    info={"model": client._fallback_model if client.last_used_fallback else client._model,
                          "tokens": client.last_token_count, "elapsed_s": round(time.monotonic() - started, 2)})
            return text

        self._patch(LLMClient, "chat", traced_chat)

        from app.llm import client as llm_module

        def observe_ask(result):
            rec.add("llm", api="ask", tier=result.tier, ok=result.ok, failure=result.failure_kind,
                    response=sha(result.text or ""), used_fallback=result.used_fallback,
                    info={"provider": result.provider, "model": result.model, "attempts": result.attempts,
                          "tokens": result.input_tokens + result.output_tokens, "cost_usd": result.cost_usd,
                          "elapsed_s": result.elapsed_s, "request_id": result.request_id})

        llm_module.call_observers.append(observe_ask)
        self._restore.append(lambda: llm_module.call_observers.remove(observe_ask))

    def _install_storage(self) -> None:
        from app.infrastructure.storage import minio_client

        def observe(storage_key, sha256, size):
            self.add("storage_write_skipped", key=storage_key, sha256=sha256[:16], size=size)

        minio_client.skipped_write_observers.append(observe)
        self._restore.append(lambda: minio_client.skipped_write_observers.remove(observe))

    # ── output ─────────────────────────────────────────────────────────────
    def dump(self, path: str | Path) -> None:
        Path(path).write_text("\n".join(json.dumps(e, default=str) for e in self.events) + "\n")

    @staticmethod
    def load(path: str | Path) -> list[dict]:
        return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
_ANALYSIS_ID = re.compile(r"FA-\d{4}-\d{6}")  # sequence-generated: differs when a subset of stocks is replayed


def comparable(events: list[dict]) -> list[dict]:
    """Events reduced to what must match between equivalent runs: no seq, timing or info, and
    generated UUIDs and analysis ids masked."""
    out = []
    for e in events:
        e = {k: v for k, v in e.items() if k not in ("seq", "info", "thread")}
        masked = _ANALYSIS_ID.sub("<analysis-id>", _UUID.sub("<uuid>", json.dumps(e, sort_keys=True, default=str)))
        out.append(json.loads(masked))
    return out


def diff(a: list[dict], b: list[dict], limit: int = 20) -> list[str]:
    """First differences between two comparable traces (empty when identical)."""
    ca, cb = comparable(a), comparable(b)
    problems = []
    for i, (x, y) in enumerate(zip(ca, cb)):
        if x != y:
            problems.append(f"event {i}: {json.dumps(x, sort_keys=True)} != {json.dumps(y, sort_keys=True)}")
            if len(problems) >= limit:
                break
    if len(ca) != len(cb):
        problems.append(f"length {len(ca)} != {len(cb)}")
    return problems
