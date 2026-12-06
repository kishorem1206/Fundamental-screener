"""extract_json() and the batch 1e-1 call sites (earnings-call KPIs, bank-filing OCR), with fake model calls."""
from __future__ import annotations

import pytest

from app.ingestion import banking_ingestion as bi
from app.ingestion import earnings_call_client as ecc
from app.llm import client as llm
from app.llm.schemas.bank_filing import BankFilingFigures
from app.llm.schemas.earnings_call import FintechKpis, FmcgKpis, ItKpis


@pytest.fixture()
def calls(monkeypatch):
    seen = {"chat_json": [], "ask": []}

    def chat_json(system, user, max_tokens=None):
        seen["chat_json"].append({"system": system, "user": user, "max_tokens": max_tokens})
        return {"from": "gpt-oss"}

    monkeypatch.setattr(llm.llm_client, "chat_json", chat_json)
    seen["result"] = None

    def ask(system, user, **kw):
        seen["ask"].append({"system": system, "user": user, **kw})
        return seen["result"]

    monkeypatch.setattr(llm, "ask", ask)
    return seen


def it_answer(**kw):
    return llm.LLMCallResult(parsed=ItKpis(period_label="Q1 FY27", attrition_pct=13.0, utilization_pct=84.9,
                                           large_deal_tcv_usd_bn=3.6), provider="claude", input_tokens=10,
                             output_tokens=5, **kw)


# ── extract_json ────────────────────────────────────────────────────────────────────────────────
def test_groq_mode_is_exactly_chat_json(calls, monkeypatch):
    monkeypatch.setattr(llm.config, "llm_primary", "groq")
    assert llm.extract_json("sys", "text", ItKpis, legacy_max_tokens=3000) == {"from": "gpt-oss"}
    assert calls["chat_json"] == [{"system": "sys", "user": "text", "max_tokens": 3000}] and calls["ask"] == []


def test_claude_mode_returns_the_schema_as_a_dict_and_sets_flags(calls, monkeypatch):
    monkeypatch.setattr(llm.config, "llm_primary", "claude")
    calls["result"] = it_answer()
    llm.llm_client.last_used_fallback = True
    out = llm.extract_json("sys", "text", ItKpis)
    assert out == {"period_label": "Q1 FY27", "attrition_pct": 13.0, "utilization_pct": 84.9, "large_deal_tcv_usd_bn": 3.6}
    assert calls["ask"][0]["output"] is ItKpis and calls["ask"][0]["tier"] == "fast" and calls["ask"][0]["effort"] == "low"
    assert llm.llm_client.last_used_fallback is False and llm.llm_client.last_token_count == 15
    assert calls["chat_json"] == []


def test_claude_mode_groq_fallback_json_is_returned_and_flagged(calls, monkeypatch):
    monkeypatch.setattr(llm.config, "llm_primary", "claude")
    calls["result"] = llm.LLMCallResult(text='noise {"attrition_pct": 12} noise', provider="groq", used_fallback=True,
                                        failure_kind="fallback_schema")
    assert llm.extract_json("sys", "text", ItKpis) == {"attrition_pct": 12}
    assert llm.llm_client.last_used_fallback is True
    llm.llm_client.last_used_fallback = False


@pytest.mark.parametrize("result", [llm.LLMCallResult(failure_kind="refusal", provider="claude"),
                                    llm.LLMCallResult(failure_kind="deadline"),
                                    llm.LLMCallResult(text="not json", provider="groq", failure_kind="fallback_schema")])
def test_no_usable_answer_raises_like_chat_json(calls, monkeypatch, result):
    monkeypatch.setattr(llm.config, "llm_primary", "claude")
    calls["result"] = result
    with pytest.raises((RuntimeError, ValueError)):
        llm.extract_json("sys", "text", ItKpis)


# ── call sites ──────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("fn, prompt, schema", [
    (ecc.extract_it_operational_metrics, ecc._IT_OPERATIONAL_PROMPT, ItKpis),
    (ecc.extract_fintech_operational_metrics, ecc._FINTECH_OPERATIONAL_PROMPT, FintechKpis),
    (ecc.extract_fmcg_operational_metrics, ecc._FMCG_OPERATIONAL_PROMPT, FmcgKpis),
])
def test_earnings_call_extractors_route_by_mode(calls, monkeypatch, fn, prompt, schema):
    text = "x" * 20_000
    monkeypatch.setattr(llm.config, "llm_primary", "groq")
    fn(text)
    assert calls["chat_json"][-1] == {"system": prompt, "user": text[:ecc._MAX_CHARS], "max_tokens": ecc._MAX_TOKENS}
    monkeypatch.setattr(llm.config, "llm_primary", "claude")
    calls["result"] = llm.LLMCallResult(parsed=schema.model_validate({f: None for f in schema.model_fields}),
                                        provider="claude")
    fn(text)
    assert calls["ask"][-1]["output"] is schema and calls["ask"][-1]["user"] == text[:ecc._MAX_CHARS]
    assert calls["ask"][-1]["system"] == prompt


def test_explicit_client_is_still_used_directly(calls, monkeypatch):
    monkeypatch.setattr(llm.config, "llm_primary", "claude")

    class Fake:
        def chat_json(self, system, user, max_tokens=None):
            return {"attrition_pct": 1}

    assert ecc.extract_it_operational_metrics("text", llm_client=Fake()) == {"attrition_pct": 1}
    assert bi.extract_metrics_from_ocr_text("text", llm_client=Fake()) == {"attrition_pct": 1}
    assert calls["ask"] == []


def test_bank_ocr_extraction_routes_by_mode(calls, monkeypatch):
    text = "y" * 9_000
    monkeypatch.setattr(llm.config, "llm_primary", "groq")
    bi.extract_metrics_from_ocr_text(text)
    assert calls["chat_json"][-1] == {"system": bi._EXTRACTION_SYSTEM_PROMPT, "user": text[:8000], "max_tokens": 3000}
    monkeypatch.setattr(llm.config, "llm_primary", "claude")
    calls["result"] = llm.LLMCallResult(
        parsed=BankFilingFigures.model_validate({f: None for f in BankFilingFigures.model_fields} | {"gross_npa_pct": 1.38}),
        provider="claude")
    out = bi.extract_metrics_from_ocr_text(text)
    assert out["gross_npa_pct"] == 1.38 and calls["ask"][-1]["output"] is BankFilingFigures
