"""orchestrator._run_ai_analysis on the Claude path (step 1c) and the unchanged GPT-OSS path, with fake calls."""
from __future__ import annotations

import pytest

from app.llm import client as llm
from app.llm.schemas.ai_analysis import AiAnalysis
from app.fundamental.pipeline import orchestrator as orch

ARGS = dict(company_info={"company_name": "Test Co", "sector": "FMCG", "industry": "Personal Care"},
            metrics={"revenue_cagr_3y": 9.1, "ebitda_margin": 23.4, "roe": 20.0, "data_years": 5},
            scores={"overall": 66, "overall_rating": "GOOD", "valuation_view": "FAIR"},
            sector_analysis={"sector_name": "Fast Moving Consumer Goods", "framework_class": "FMCGSector"},
            peers={}, risks=[], catalysts=[])


def analysis(**over) -> AiAnalysis:
    base = dict(rating="GOOD", conviction="MEDIUM", confidence=0.7, business_quality=80, growth_quality=60,
                financial_quality=85, valuation_view="FAIR", executive_summary="A steady compounder.",
                business_quality_assessment="Sells personal care goods under its own brands.", financial_health_summary="Debt free.",
                growth_outlook="Mid single digit growth.", valuation_commentary="Fairly valued.",
                investment_thesis=["Brands", "Distribution", "Cash"], bull_case=["Rural recovery"],
                bear_case=["Competition"], key_risks=["Input costs"], key_catalysts=["Price cuts"],
                monitoring_points=["Volume growth"])
    return AiAnalysis(**(base | over))


@pytest.fixture()
def fake_ask(monkeypatch):
    monkeypatch.setattr(llm.config, "llm_primary", "claude")
    monkeypatch.setattr(llm.llm_client, "chat_json", lambda *a, **k: pytest.fail("GPT-OSS must not be called"))
    calls = []

    def install(result):
        def ask(system, user, **kw):
            calls.append({"system": system, "user": user, **kw})
            return result
        monkeypatch.setattr(llm, "ask", ask)
        return calls
    return install


def ok(parsed=None, provider="claude", text=None, model="claude-opus-5-5"):
    return llm.LLMCallResult(text=text, parsed=parsed, provider=provider, model=model, tier="reasoning",
                             input_tokens=3000, output_tokens=900, cost_usd=0.03, used_fallback=provider != "claude")


def test_claude_path_uses_opus_medium_effort_with_schema(fake_ask):
    calls = fake_ask(ok(analysis()))
    out = orch._run_ai_analysis(**ARGS)
    (call,) = calls
    assert call["tier"] == "reasoning" and call["output"] is AiAnalysis and call["effort"] == "medium"
    assert call["stream"] is True and '"schema"' not in call["user"]  # the shape comes from the schema, not the prompt
    assert "Do not invent company facts" in call["user"] and '"revenue_cagr_3y": 9.1' in call["user"]
    assert out["rating"] == "GOOD" and out["bull_case"] == ["Rural recovery"]
    assert out["_model"] == "claude-opus-5-5" and out["_token_count"] == 3900 and out["_cost_usd"] == 0.03
    assert "_checks" not in out


def test_direction_check_still_runs_on_claude_answers(fake_ask):
    fake_ask(ok(analysis(growth_outlook="EBITDA margins expanded sharply. Volumes grew.")))
    out = orch._run_ai_analysis(**ARGS, margin_directions={"ebitda_margin": "STABLE"})
    assert out["growth_outlook"] == "Volumes grew."
    assert out["_checks"][0]["check"] == "direction"


def test_groq_fallback_json_goes_through_shape_checks(fake_ask):
    text = ('{"rating": "FAIR", "bull_case": ["a", "bear_case", ":", ["b"]], "bear_case": [], "investment_thesis": [], '
            '"key_risks": [], "key_catalysts": [], "monitoring_points": []}')
    fake_ask(ok(None, provider="groq", text=text, model="openai/gpt-oss-20b"))
    out = orch._run_ai_analysis(**ARGS)
    assert out["bear_case"] == ["b"] and out["bull_case"] == ["a"]  # normalise() repaired the nesting
    assert out["_model"] == "openai/gpt-oss-20b"


@pytest.mark.parametrize("result", [
    llm.LLMCallResult(failure_kind="refusal", provider="claude", refusal_category="cyber"),
    llm.LLMCallResult(failure_kind="deadline"),
    llm.LLMCallResult(failure_kind="unavailable"),
])
def test_no_usable_answer_raises_so_the_stage_fails_as_before(fake_ask, result):
    fake_ask(result)
    with pytest.raises(RuntimeError):
        orch._run_ai_analysis(**ARGS)


def test_gpt_oss_path_is_unchanged(monkeypatch):
    monkeypatch.setattr(llm.config, "llm_primary", "groq")
    monkeypatch.setattr(llm, "ask", lambda *a, **k: pytest.fail("ask() must not be called in groq mode"))
    seen = {}

    def chat_json(system, user, **k):
        seen["user"] = user
        return analysis().model_dump()

    monkeypatch.setattr(llm.llm_client, "chat_json", chat_json)
    monkeypatch.setattr(llm.llm_client, "last_token_count", 1234)
    out = orch._run_ai_analysis(**ARGS)
    assert '"rating": "STRONG|GOOD|FAIR|WEAK|POOR"' in seen["user"]  # the inline schema prompt, as before
    assert seen["user"].rstrip().endswith("say so explicitly in the relevant fields.")
    assert out["_token_count"] == 1234 and "_cost_usd" not in out
    assert out["_model"] == (llm.llm_client.last_model or llm.config.llm_model)        # the model that really answered is named, not the one configured
