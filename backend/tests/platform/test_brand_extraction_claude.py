"""brand_extraction on the Claude path (step 1b) and the unchanged rollback path, with fake model calls."""
from __future__ import annotations

import pytest

from app.fundamental.interpretation import brand_extraction as be
from app.llm import client as llm
from app.llm.schemas.brands import Brand, Brands

KEY_POINTS = ("Jyothy Labs sells Ujala, which holds 84.0% of the fabric whitener market, and Exo in "
              "dishwashing. Henko is licensed from Henkel. " + "Filler text about the business. " * 15)


def brand(name, share=None, ownership=None, category=None, context=None):
    return Brand(brand_name=name, category=category, ownership=ownership, market_share_pct=share,
                 market_share_context=context, license_expiry=None)


@pytest.fixture()
def claude_mode(monkeypatch):
    monkeypatch.setattr(llm.config, "llm_primary", "claude")
    calls = []

    def install(result):
        def fake_ask(system, user, **kw):
            calls.append({"system": system, "user": user, **kw})
            if isinstance(result, Exception):
                raise result
            return result
        monkeypatch.setattr(llm, "ask", fake_ask)
        return calls

    monkeypatch.setattr(be.local_llm_client, "chat_json",
                        lambda *a, **k: pytest.fail("local Llama must not be called in claude mode"))
    return install


def ok(parsed, provider="claude"):
    return llm.LLMCallResult(text="{}", parsed=parsed, provider=provider, model="claude-haiku-5-5", tier="fast")


def test_claude_path_asks_haiku_with_schema(claude_mode):
    calls = claude_mode(ok(Brands(brands=[brand("Ujala", 84.0, "owned", "Fabric Care", "of fabric whiteners")])))
    out = be.extract_brands(KEY_POINTS)
    assert [b["brand_name"] for b in out] == ["Ujala"]
    (call,) = calls
    assert call["tier"] == "fast" and call["output"] is Brands and call["effort"] == "low"
    assert call["system"] == be._BRAND_SYSTEM_RULES and KEY_POINTS in call["user"]


def test_ungrounded_share_is_still_dropped(claude_mode):
    claude_mode(ok(Brands(brands=[brand("Ujala", 84.0), brand("Exo", 37.5)])))  # 37.5 is not in the text
    assert [b["brand_name"] for b in be.extract_brands(KEY_POINTS)] == ["Ujala"]


def test_duplicate_brand_names_are_collapsed(claude_mode):
    claude_mode(ok(Brands(brands=[brand("Exo"), brand("exo "), brand("Henko", ownership="licensed")])))
    assert [b["brand_name"] for b in be.extract_brands(KEY_POINTS)] == ["Exo", "Henko"]


@pytest.mark.parametrize("result", [
    llm.LLMCallResult(failure_kind="refusal", provider="claude"),
    llm.LLMCallResult(failure_kind="deadline"),
    llm.LLMCallResult(failure_kind="fallback_schema", provider="groq"),
    llm.LLMSchemaError("bad"),
    llm.LLMRequestError("400"),
])
def test_failures_return_empty_and_never_raise(claude_mode, result):
    claude_mode(result)
    assert be.extract_brands(KEY_POINTS) == []


def test_groq_fallback_answer_is_used(claude_mode):
    claude_mode(ok(Brands(brands=[brand("Ujala")]), provider="groq"))
    assert [b["brand_name"] for b in be.extract_brands(KEY_POINTS)] == ["Ujala"]


def test_short_key_points_make_no_call(claude_mode):
    calls = claude_mode(ok(Brands(brands=[])))
    assert be.extract_brands("too short") == [] and calls == []


def test_rollback_mode_is_unchanged(monkeypatch):
    monkeypatch.setattr(llm.config, "llm_primary", "groq")
    monkeypatch.setattr(llm, "ask", lambda *a, **k: pytest.fail("ask() must not be called in groq mode"))
    seen = {}

    def chat_json(system, user, **k):
        seen["system"], seen["user"] = system, user
        return {"brands": [{"brand_name": "Ujala", "market_share_pct": 84.0}, {"brand_name": "Exo", "market_share_pct": 12}]}

    monkeypatch.setattr(be.local_llm_client, "chat_json", chat_json)
    out = be.extract_brands(KEY_POINTS)
    assert [b["brand_name"] for b in out] == ["Ujala"]  # 12 is not in the text
    assert seen["system"] == be._BRAND_SYSTEM_RULES and be._SCHEMA_HINT in seen["user"]


def test_schema_requires_every_field():
    import anthropic

    schema = anthropic.transform_schema(Brands)
    brand_schema = schema["$defs"]["Brand"]
    assert set(brand_schema["required"]) == set(Brand.model_fields)
    assert brand_schema["additionalProperties"] is False


def test_name_spelling_is_taken_from_the_text(claude_mode):
    text = "Its foods brands include Hellmann’s, Kissan and Knorr. " + "Filler about the business. " * 20
    claude_mode(ok(Brands(brands=[brand("Hellmann's"), brand("KISSAN")])))
    assert [b["brand_name"] for b in be.extract_brands(text)] == ["Hellmann’s", "Kissan"]


def test_names_absent_from_the_text_are_dropped(claude_mode):
    # the failure seen in production with the local model: the prompt's example brand copied into the data
    claude_mode(ok(Brands(brands=[brand("Exo"), brand("Surf Excel")])))
    assert [b["brand_name"] for b in be.extract_brands(KEY_POINTS)] == ["Exo"]


def test_verbatim_name_rules():
    text = "Brands: Lakmé, Hellmann’s and TRESemmé."
    assert be._verbatim_name("Lakmé", text) == "Lakmé"
    assert be._verbatim_name("Hellmann's", text) == "Hellmann’s"
    assert be._verbatim_name("tresemmé", text) == "TRESemmé"
    assert be._verbatim_name("Lakme", text) is None  # a different spelling is not the text's name
    assert be._verbatim_name("", text) is None
