"""Batch 1e-4 (Opus): deep-report narrative, framework explanation, technical chat reply."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.fundamental.bie import editorial
from app.fundamental.framework import explain as fx
from app.llm import client as llm
from app.llm.schemas.batch3 import DecisionExplanation, EditorialNarrative
from app.agents import chat_agent

GOOD = {k: f"{k} sentence about the business, long enough to pass the length check here." for k, _ in editorial._QUESTIONS}


@pytest.fixture()
def claude(monkeypatch, tmp_path):
    monkeypatch.setattr(llm.config, "llm_primary", "claude")
    monkeypatch.setattr(llm.config, "anthropic_api_key", "test")
    monkeypatch.setattr(llm.config, "reports_dir", str(tmp_path / "reports"))
    monkeypatch.setattr(editorial, "_pack", lambda r, risks: {"company": "X", "figures": [10, 20]})
    monkeypatch.setattr(editorial, "rule_narrative", lambda r, risks: {"business": "rules"})
    calls = []

    def install(result):
        def ask(system, user, **kw):
            calls.append(kw)
            return result
        monkeypatch.setattr(llm, "ask", ask)
        return calls
    return install


def test_narrative_uses_opus_high_effort_and_caches_under_a_claude_key(claude, tmp_path):
    calls = claude(llm.LLMCallResult(parsed=EditorialNarrative(**GOOD), provider="claude", model="claude-opus-5-5"))
    out = editorial.write_narrative({}, [])
    assert out["author"] == "llm" and out["sections"]["business"] == GOOD["business"]
    assert calls[0]["tier"] == "reasoning" and calls[0]["effort"] == "high" and calls[0]["output"] is EditorialNarrative
    assert [p.name[:7] for p in (tmp_path / "reports" / ".narratives").iterdir()] == ["claude-"]
    assert editorial.write_narrative({}, [])["author"] == "llm" and len(calls) == 1   # reused from the cache


def test_narrative_with_numbers_outside_the_evidence_is_rejected(claude):
    bad = dict(GOOD, valuation="The stock trades at 37 times earnings, which is a valuation statement here.")
    claude(llm.LLMCallResult(parsed=EditorialNarrative(**bad), provider="claude"))
    out = editorial.write_narrative({}, [])
    assert out["author"] == "rules" and out["rejected"] == ["37"]


def test_narrative_takes_no_fallback_model_prose(claude):
    claude(llm.LLMCallResult(parsed=EditorialNarrative(**GOOD), provider="groq", used_fallback=True))
    assert editorial.write_narrative({}, [])["author"] == "rules"


def test_explanation_uses_opus_and_keeps_the_consistency_check(claude, monkeypatch):
    decision = {"classification": "Investable", "action": "Hold"}
    monkeypatch.setattr(fx, "pack", lambda *a: {"decision": decision})
    monkeypatch.setattr(fx, "fallback", lambda p: {"summary": "fixed text", "author": "rules"})
    db = SimpleNamespace(commit=lambda: None)
    row = SimpleNamespace(detail={})
    good = DecisionExplanation(summary="The stock is classed Investable because quality and fundamentals both hold up well.",
                               major_risks=["Margins"], what_would_change_it="A fall in returns.")
    calls = claude(llm.LLMCallResult(parsed=good, provider="claude", model="claude-opus-5-5"))
    out = fx.explain(db, row, {}, None)
    assert out["author"] == "claude-opus-5-5" and calls[0]["tier"] == "reasoning" and calls[0]["effort"] == "medium"
    row.detail = {}
    wrong = good.model_copy(update={"summary": "This stock is Non-investable because of weak and falling fundamentals overall."})
    claude(llm.LLMCallResult(parsed=wrong, provider="claude"))
    assert fx.explain(db, row, {}, None)["author"] == "rules"


def test_chat_reply_goes_to_opus_with_the_history(claude):
    calls = claude(llm.LLMCallResult(text="An answer.", provider="claude", model="claude-opus-5-5"))
    reply = chat_agent.LLMChatAgent()._llm_respond("and now?", "", [{"role": "user", "content": "hi"},
                                                                     {"role": "assistant", "content": "hello"}])
    assert reply == "An answer." and calls[0]["tier"] == "reasoning" and calls[0]["effort"] == "low"
    assert calls[0]["history"] == [("user", "hi"), ("assistant", "hello")]
