"""Batch 1e-3 call sites: Claude with a schema when config.llm_primary == "claude", the previous calls otherwise."""
from __future__ import annotations

import json

import pytest

from app.fundamental.bie import entities_llm, llm_assist
from app.fundamental.interpretation import guidance_extraction as ge
from app.llm import client as llm
from app.llm.schemas.batch3 import GroupEntities, OperatingMeasures, ScreenFilters, SegmentMatches, guidance_schema, topic_schema
from app.agents import chat_agent


@pytest.fixture()
def seen(monkeypatch):
    calls = {"extract_json": [], "ask": [], "chat_json": []}

    def extract_json(system, user, output, **kw):
        calls["extract_json"].append((system, user, output, kw))
        return {"guidance_items": [], "topic_items": [], "entities": []}

    monkeypatch.setattr(llm, "extract_json", extract_json)
    monkeypatch.setattr(llm.llm_client, "chat_json", lambda s, u, max_tokens=None: calls["chat_json"].append((s, u)) or {})
    return calls


def test_guidance_and_topics_use_enforced_vocabularies(seen, monkeypatch):
    monkeypatch.setattr(llm.config, "llm_primary", "claude")
    ge._extract(ge._GUIDANCE_SYSTEM_RULES, "Utterance 1: ...", "guidance")
    ge._extract(ge._TOPIC_SENTIMENT_SYSTEM_RULES, "Utterance 1: ...", "topics")
    (_, _, g, gkw), (_, _, t, tkw) = seen["extract_json"]
    assert g is guidance_schema() and t is topic_schema() and gkw["effort"] == tkw["effort"] == "medium"
    metric = g.model_fields["guidance_items"].annotation.__args__[0].model_fields["metric"].annotation
    assert set(metric.__args__) == set(ge._CANONICAL_METRICS)
    monkeypatch.setattr(llm.config, "llm_primary", "groq")
    ge._extract("sys", "user", "guidance")
    assert seen["chat_json"] == [("sys", "user")]


def test_off_vocabulary_answers_are_rejected_by_the_schema():
    with pytest.raises(Exception):
        topic_schema().model_validate({"topic_items": [{"utterance_index": 1, "topic": "vibes", "sentiment": "POSITIVE"}]})


def test_entities_route(seen, monkeypatch):
    monkeypatch.setattr(llm.config, "llm_primary", "claude")
    entities_llm._read(object(), "page text")
    assert seen["extract_json"][0][2] is GroupEntities

    class Client:
        def chat_json(self, s, u):
            return {"entities": ["groq"]}

    monkeypatch.setattr(llm.config, "llm_primary", "groq")
    assert entities_llm._read(Client(), "t") == {"entities": ["groq"]}


def test_llm_assist_rejects_fallback_answers_and_keeps_segments_shape(monkeypatch):
    monkeypatch.setattr(llm.config, "llm_primary", "claude")
    parsed = SegmentMatches(segments=[{"segment": "Cement", "industry": "Cement & Cement Products"}])
    monkeypatch.setattr(llm, "ask", lambda *a, **k: llm.LLMCallResult(parsed=parsed, provider="claude"))
    assert llm_assist._ask("s", "u", output=SegmentMatches) == {"segments": [{"segment": "Cement", "industry": "Cement & Cement Products"}]}
    monkeypatch.setattr(llm, "ask", lambda *a, **k: llm.LLMCallResult(parsed=parsed, provider="groq", used_fallback=True))
    llm_assist.UNAVAILABLE = False
    assert llm_assist._ask("s", "u", output=SegmentMatches) is None and llm_assist.UNAVAILABLE is True
    llm_assist.UNAVAILABLE = False


def test_filter_extraction_uses_the_schema_and_returns_the_same_shape(monkeypatch):
    monkeypatch.setattr(llm.config, "llm_primary", "claude")
    monkeypatch.setattr(llm.config, "anthropic_api_key", "test")
    filters = ScreenFilters(universe="NIFTY_500", rank_by=None, conditions=[
        {"type": "indicator", "indicator": "bollinger", "field": "percent_b", "timeframe": "1D", "op": "gte", "value": 0.95},
        {"type": "classification", "indicator": None, "field": "market_cap_category", "timeframe": None, "op": "in", "value": ["LARGE_CAP"]}])
    captured = {}

    def ask(system, user, **kw):
        captured.update(kw, system=system, user=user)
        return llm.LLMCallResult(parsed=filters, provider="claude", model="claude-haiku-5-5")

    monkeypatch.setattr(llm, "ask", ask)
    out = chat_agent._llm_extract_filters("large caps touching the upper band")
    assert captured["output"] is ScreenFilters and captured["tier"] == "fast" and captured["system"] == chat_agent._FILTER_EXTRACTION_SYSTEM
    assert out == {"universe": "NIFTY_500", "conditions": [
        {"type": "indicator", "indicator": "bollinger", "field": "percent_b", "timeframe": "1D", "op": "gte", "value": 0.95},
        {"type": "classification", "field": "market_cap_category", "op": "in", "value": ["LARGE_CAP"]}]}
    monkeypatch.setattr(llm, "ask", lambda *a, **k: llm.LLMCallResult(failure_kind="refusal", provider="claude"))
    assert chat_agent._llm_extract_filters("x") is None


def test_stray_indicator_conditions_are_dropped_and_timeframe_defaults(monkeypatch):
    monkeypatch.setattr(llm.config, "llm_primary", "claude")
    monkeypatch.setattr(llm.config, "anthropic_api_key", "test")
    filters = ScreenFilters(universe=None, rank_by=None, conditions=[
        {"type": "indicator", "indicator": None, "field": "value", "timeframe": None, "op": "eq", "value": 0.0},
        {"type": "indicator", "indicator": "rsi", "field": "value", "timeframe": None, "op": "lt", "value": 30.0}])
    monkeypatch.setattr(llm, "ask", lambda *a, **k: llm.LLMCallResult(parsed=filters, provider="claude"))
    assert chat_agent._llm_extract_filters("weekly RSI below 30") == {"conditions": [
        {"type": "indicator", "indicator": "rsi", "field": "value", "op": "lt", "value": 30.0, "timeframe": "1D"}]}
