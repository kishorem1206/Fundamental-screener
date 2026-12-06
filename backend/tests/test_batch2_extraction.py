"""Batch 1e-2: annual-report areas and quarterly sector KPIs routed through extract_json, with schemas built
from each area's own prompt."""
from __future__ import annotations

import pytest

from app.ingestion import annual_report_ingestion as ari
from app.ingestion import quarterly_operating_metrics_ingestion as qomi
from app.llm import client as llm
from app.llm.schemas.prompt_fields import prompt_fields, schema_from_prompt


@pytest.mark.parametrize("module, prefix", [(ari, "AnnualReport"), (qomi, "QuarterlyKpi")])
def test_every_area_has_a_schema_matching_its_prompt(module, prefix):
    for area, prompt in module._AREA_PROMPTS.items():
        schema = schema_from_prompt(f"{prefix}_{area}", prompt)
        assert list(schema.model_fields) == [f for f, _ in prompt_fields(prompt)], area
        for name, declared in prompt_fields(prompt):
            ann = schema.model_fields[name].annotation
            assert ann == ((str | None) if declared.strip().startswith('"') else (float | None)), (area, name)
            assert schema.model_fields[name].is_required()


def test_unsupported_declared_types_are_refused():
    with pytest.raises(ValueError):
        schema_from_prompt("Bad", 'Respond with JSON:\n{\n  "x": [number]\n}')


@pytest.fixture()
def calls(monkeypatch):
    seen = {"chat_json": [], "extract_json": []}
    monkeypatch.setattr(llm.llm_client, "chat_json",
                        lambda system, user, max_tokens=None: seen["chat_json"].append((system, user, max_tokens)) or {})

    def extract_json(system, user, output, legacy_max_tokens=None):
        seen["extract_json"].append((system, user, output, legacy_max_tokens))
        return {"ok": True}

    monkeypatch.setattr(llm, "extract_json", extract_json)
    return seen


def test_annual_report_area_routes_through_extract_json(calls):
    text = "z" * 20_000
    assert ari.extract_area("funding", text) == {"ok": True}
    system, user, output, legacy = calls["extract_json"][0]
    assert system == ari._AREA_PROMPTS["funding"] and user == text[:ari._MAX_CHARS_PER_AREA]
    assert legacy == ari._MAX_TOKENS and "casa_ratio_pct" in output.model_fields
    ari.extract_area("rd_expenditure", text)
    assert len(calls["extract_json"][1][1]) == ari._MAX_CHARS_OVERRIDE["rd_expenditure"]


def test_quarterly_area_keeps_the_prefix_in_the_prompt_not_the_schema(calls):
    qomi.extract_area("fmcg", "deck text", prefix="Company: HUL. ")
    system, user, output, legacy = calls["extract_json"][0]
    assert system == "Company: HUL. " + qomi._AREA_PROMPTS["fmcg"] and user == "deck text"
    assert list(output.model_fields) == [f for f, _ in prompt_fields(qomi._AREA_PROMPTS["fmcg"])]


def test_explicit_clients_bypass_extract_json(calls):
    class Fake:
        def chat_json(self, system, user, max_tokens=None):
            return {"fake": True}

    assert ari.extract_area("capital", "t", llm_client=Fake()) == {"fake": True}
    assert qomi.extract_area("fmcg", "t", llm_client=Fake()) == {"fake": True}
    assert calls["extract_json"] == []


def test_groq_mode_calls_chat_json_with_the_same_arguments_as_before(monkeypatch):
    seen = []
    monkeypatch.setattr(llm.config, "llm_primary", "groq")
    monkeypatch.setattr(llm.llm_client, "chat_json", lambda s, u, max_tokens=None: seen.append((s, u, max_tokens)) or {})
    ari.extract_area("capital", "x" * 9000)
    qomi.extract_area("banking", "y" * 9000, prefix="P. ")
    assert seen == [(ari._AREA_PROMPTS["capital"], "x" * 8000, ari._MAX_TOKENS),
                    ("P. " + qomi._AREA_PROMPTS["banking"], "y" * 8000, qomi._MAX_TOKENS)]


def test_quarterly_values_not_on_the_page_are_nulled():
    text = "Volumes 676,209 units; revenue US$ 5.082 billion; UVG 4%"
    kept = qomi._grounded({"units_sold": 676209.0, "revenue_usd_mn": 5082.0, "uvg_pct": 4.0,
                           "units_sold_yoy_prior_quarter": 604635.0, "segment": "Domestic"}, text, "X")
    assert kept == {"units_sold": 676209.0, "revenue_usd_mn": 5082.0, "uvg_pct": 4.0,
                    "units_sold_yoy_prior_quarter": None, "segment": "Domestic"}


def test_earnings_call_values_not_in_the_transcript_are_not_stored(monkeypatch, db):
    from app.infrastructure.database import metric_store
    from app.ingestion import earnings_call_client as ecc

    class _Session:
        def get(self, url, **kw):
            return type("R", (), {"status_code": 200, "content": b"%PDF-1.4 x %%EOF"})()

    monkeypatch.setattr(ecc.nse_client, "_session", lambda: _Session())
    monkeypatch.setattr(ecc, "_latest_transcript_filing", lambda symbol, session: {
        "attchmntFile": "https://nsearchives.nseindia.com/corporate/t.pdf", "an_dt": "28-Oct-2026 17:38:42"})
    monkeypatch.setattr(ecc, "_store_transcript_document", lambda *a, **k: None)
    monkeypatch.setattr(ecc, "_locate_kpi_text", lambda pdf, terms=None: "LTM attrition was 13.0%")
    job = ecc._EXTRACTION_JOBS["it"]
    monkeypatch.setitem(ecc._EXTRACTION_JOBS, "it", (job[0], lambda text: {
        "attrition_pct": 13.0, "utilization_pct": 85.0, "large_deal_tcv_usd_bn": None}, job[2]))
    assert ecc.ingest_earnings_call_transcript(db, "NSE:INFY", "INFY", extract_it_metrics=True)["metrics_inserted"] == 1
    assert metric_store.get_latest_period_value(db, "NSE:INFY", "utilization_rate") is None or \
        metric_store.get_latest_period_value(db, "NSE:INFY", "utilization_rate").source != "NSE_CONCALL"


def test_claude_mode_reads_more_of_the_located_pages(calls, monkeypatch):
    text = "z" * 60_000
    monkeypatch.setattr(llm.config, "llm_primary", "claude")
    ari.extract_area("capital", text)
    assert len(calls["extract_json"][-1][1]) == ari._CLAUDE_MAX_CHARS
    monkeypatch.setattr(llm.config, "llm_primary", "groq")
    assert ari.area_max_chars("capital") == ari._MAX_CHARS_PER_AREA
