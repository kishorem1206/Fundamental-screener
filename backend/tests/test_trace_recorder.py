"""app/bench/trace.py: what a run did, recorded in order, comparable between runs."""
from __future__ import annotations

from sqlalchemy import Column, Integer, String, create_engine, text
from sqlalchemy.orm import Session, declarative_base

from app.bench.trace import TraceRecorder, comparable, diff


class FakeRedis:
    def __init__(self):
        self.data = {}

    def get(self, key):
        return self.data.get(key)

    def setex(self, key, ttl, value):
        self.data[key] = value

    def delete(self, key):
        self.data.pop(key, None)

    def ping(self):
        return True


def test_redis_operations_are_recorded_with_prefix_stripped(monkeypatch):
    from app.config import config
    from app.infrastructure.redis import client as fa_redis

    fake = FakeRedis()
    monkeypatch.setattr(fa_redis, "_get_client", lambda: fake)
    rec = TraceRecorder()
    rec._install_redis()
    try:
        fa_redis.cache_set("screener_ingest:NSE:X", "1", 600)
        assert fa_redis.cache_get("screener_ingest:NSE:X") == "1"
        assert fa_redis.cache_get("missing") is None
        fa_redis.cache_delete("screener_ingest:NSE:X")
    finally:
        rec.uninstall()
    ops = [(e["op"], e["key"], e.get("ttl"), e.get("hit")) for e in rec.events]
    assert ops == [("setex", "screener_ingest:NSE:X", 600, None), ("get", "screener_ingest:NSE:X", None, True),
                   ("get", "missing", None, False), ("delete", "screener_ingest:NSE:X", None, None)]
    assert all(e["prefix"] == config.redis_key_prefix for e in rec.events)
    assert fa_redis._get_client() is fake  # restored


Base = declarative_base()


class Row(Base):
    __tablename__ = "rows"
    id = Column(Integer, primary_key=True)
    name = Column(String)


def test_database_writes_are_recorded():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    rec = TraceRecorder()
    rec._install_db(engine)
    try:
        with Session(engine) as s:
            s.add(Row(id=7, name="a"))
            s.commit()
            row = s.get(Row, 7)
            row.name = "b"
            s.commit()
            s.execute(text("DELETE FROM rows WHERE id = 7"))
            s.execute(text("SELECT 1"))
            s.commit()
    finally:
        rec.uninstall()
    summary = [(e["kind"], e["op"], e["table"], e.get("pk")) for e in rec.events]
    assert ("orm", "insert", "rows", ["7"]) in summary
    assert ("orm", "update", "rows", ["7"]) in summary
    assert ("sql", "INSERT", "rows", None) in summary
    assert ("sql", "UPDATE", "rows", None) in summary
    assert ("sql", "DELETE", "rows", None) in summary
    assert not any(e["kind"] == "sql" and e["op"] == "SELECT" for e in rec.events)


def test_stage_and_storage_events(monkeypatch):
    from app.infrastructure.storage import minio_client
    from app.fundamental.pipeline import orchestrator

    calls = []
    monkeypatch.setattr(orchestrator, "_set_stage", lambda db, a, key, status, *args, **kw: calls.append(key))
    monkeypatch.setattr(minio_client.config, "storage_read_only", True)
    rec = TraceRecorder()
    rec._install_stages()
    rec._install_storage()
    try:
        orchestrator._set_stage(None, None, "ratio_calculations", "RUNNING", 10, "x")
        minio_client.put_document("k.pdf", b"abc")
    finally:
        rec.uninstall()
    assert calls == ["ratio_calculations"]
    kinds = [(e["kind"], e.get("stage") or e.get("key")) for e in rec.events]
    assert kinds == [("stage", "ratio_calculations"), ("storage_write_skipped", "k.pdf")]
    assert minio_client.skipped_write_observers == []


def test_llm_calls_recorded_without_prompt_text(monkeypatch):
    from app.llm.client import LLMClient

    def fake_chat(self, system_prompt, user_prompt, json_mode=False, max_tokens=None):
        self.last_token_count, self.last_used_fallback = 42, False
        return "answer"

    monkeypatch.setattr(LLMClient, "chat", fake_chat)
    rec = TraceRecorder()
    rec._install_llm()
    try:
        LLMClient().chat("system secret", "user text")
    finally:
        rec.uninstall()
    (event,) = rec.events
    assert event["kind"] == "llm" and event["ok"] and event["info"]["tokens"] == 42
    assert "secret" not in str(event) and "user text" not in str(event)


def test_comparison_ignores_volatile_parts_only(tmp_path):
    a, b = TraceRecorder(), TraceRecorder()
    a.add("stage", stage="x", status="RUNNING", info={"duration_ms": 5})
    b.add("stage", stage="x", status="RUNNING", info={"duration_ms": 900})
    a.add("orm", op="insert", table="t", pk=["0b6f3f0e-1111-4222-8333-444455556666"])
    b.add("orm", op="insert", table="t", pk=["9a9a9a9a-1111-4222-8333-444455556666"])
    assert diff(a.events, b.events) == []
    b.add("redis", op="setex", key="k", ttl=60)
    assert diff(a.events, b.events) == ["length 2 != 3"]
    c = TraceRecorder()
    c.add("stage", stage="y", status="RUNNING")
    assert diff(a.events[:1], c.events)
    a.dump(tmp_path / "t.jsonl")
    assert comparable(TraceRecorder.load(tmp_path / "t.jsonl")) == comparable(a.events)
