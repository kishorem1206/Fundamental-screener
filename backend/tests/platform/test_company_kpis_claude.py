"""app/fundamental/company_kpis/extract.py on Claude (plan 1g). Offline: ask() is faked, PDFs are built in memory."""
from __future__ import annotations

import io

import pypdf
import pytest

from app.fundamental.company_kpis import extract
from app.llm import client as llm
from app.llm.schemas.company_kpis import DeckReading


def _pdf(pages: int) -> bytes:
    w = pypdf.PdfWriter()
    for _ in range(pages):
        w.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    w.write(buf)
    return buf.getvalue()


def _count(pdf: bytes) -> int:
    return len(pypdf.PdfReader(io.BytesIO(pdf)).pages)


def test_a_small_filing_goes_whole_and_unchanged():
    pdf = _pdf(17)
    assert extract.chunks(pdf) == ([(1, pdf)], 17)


def test_a_long_filing_is_cut_to_the_page_limit():
    pieces, total = extract.chunks(_pdf(193))
    assert total == 193 and [first for first, _ in pieces] == [1] and _count(pieces[0][1]) == extract.CLAUDE_MAX_PAGES


def test_a_heavy_filing_is_split_into_pieces_under_the_request_limit(monkeypatch):
    monkeypatch.setattr(extract, "_CHUNK_BYTES", len(_pdf(10)))   # about 10 pages per piece
    pieces, total = extract.chunks(_pdf(30), max_pages=30)
    firsts = [f for f, _ in pieces]
    assert total == 30 and firsts[0] == 1 and len(pieces) > 1 and sum(_count(p) for _, p in pieces) == 30
    assert all(b - a == _count(p) for (a, p), (b, _) in zip(pieces, pieces[1:]))


@pytest.fixture()
def opus(monkeypatch):
    monkeypatch.setattr(extract.config, "llm_primary", "claude")
    monkeypatch.setattr(extract.config, "company_kpi_reader", "claude")
    calls = []

    def fake(system, user, **kw):
        calls.append({"system": system, "user": user, **kw})
        plans = user[1]["text"] == extract.PLANS_CLAUDE
        reading = {"kpis": [], "plans": [{"topic": "Capex", "text": "t", "quote": "q" * 20, "page": 2}]} if plans else \
                  {"kpis": [{"section": "s", "segment": "Company", "metric": "Volume", "unit": "units", "page": 3, "values": [{"period": "Q1 FY27", "value": 5.0}]}], "plans": []}
        return llm.LLMCallResult(provider="claude", parsed=DeckReading.model_validate(reading), text="")

    monkeypatch.setattr(llm, "ask", fake)
    return calls


def test_opus_reads_numbers_then_plans_from_one_cached_document(opus):
    out = extract.read_pdf(_pdf(5), "Information Technology")
    assert out["kpis"][0]["page"] == 3 and out["plans"][0]["page"] == 2 and out["pages_read"] == 5
    assert len(opus) == 2 and opus[0]["system"] == opus[1]["system"] and opus[0]["output"] is opus[1]["output"] is DeckReading
    doc = opus[0]["user"][0]
    assert doc["type"] == "document" and doc["source"]["media_type"] == "application/pdf" and doc["cache_control"] == {"type": "ephemeral"}
    assert opus[0]["user"][0] == opus[1]["user"][0]                      # same document both passes (cache hit)
    assert "constant currency" in opus[0]["user"][1]["text"] and opus[1]["user"][1]["text"] == extract.PLANS_CLAUDE
    assert extract.PLANS_CLAUDE.startswith(extract._PLANS) and "quote must include" in extract.PLANS_CLAUDE
    assert opus[0]["tier"] == "reasoning" and opus[0]["effort"] == "medium"


def test_pages_are_numbered_in_the_whole_file_when_split(opus, monkeypatch):
    monkeypatch.setattr(extract, "chunks", lambda pdf: ([(1, b"a"), (31, b"b")], 60))
    out = extract.read_pdf_claude(b"x", None)
    assert [k["page"] for k in out["kpis"]] == [3, 33] and [p["page"] for p in out["plans"]] == [2, 32]


def test_gemini_still_reads_when_not_in_claude_mode(monkeypatch):
    monkeypatch.setattr(extract.config, "llm_primary", "groq")
    monkeypatch.setattr(llm, "ask", lambda *a, **k: (_ for _ in ()).throw(AssertionError("Claude used")))
    seen = []
    monkeypatch.setattr(extract, "_ask", lambda pdf, instruction, model: seen.append(model) or {"kpis": [], "plans": []})
    assert extract.read_pdf(b"%PDF", None) == {"kpis": [], "plans": []} and len(seen) == 2


def test_a_named_gemini_model_is_used_even_in_claude_mode(monkeypatch):
    monkeypatch.setattr(extract.config, "llm_primary", "claude")
    monkeypatch.setattr(extract, "_ask", lambda pdf, instruction, model: {"kpis": [], "plans": []})
    assert extract.read_pdf(b"%PDF", None, model="gemini-x") == {"kpis": [], "plans": []}


def test_gemini_reads_in_claude_mode_unless_the_kpi_reader_is_claude(monkeypatch):
    """User, 2026-12-06: company KPIs stay on the free Gemini reader even with LLM_PRIMARY=claude."""
    monkeypatch.setattr(extract.config, "llm_primary", "claude")
    monkeypatch.setattr(extract.config, "company_kpi_reader", "gemini")
    monkeypatch.setattr(llm, "ask", lambda *a, **k: (_ for _ in ()).throw(AssertionError("Claude used")))
    seen = []
    monkeypatch.setattr(extract, "_ask", lambda pdf, instruction, model: seen.append(model) or {"kpis": [], "plans": []})
    assert extract.read_pdf(b"%PDF", None) == {"kpis": [], "plans": []} and len(seen) == 2
    assert extract.config.__class__.model_fields["company_kpi_reader"].default == "gemini"
    monkeypatch.setattr(extract.config, "llm_primary", "groq")
    monkeypatch.setattr(extract.config, "company_kpi_reader", "claude")      # the rollback switch still wins
    assert not extract.uses_claude()


def test_a_rate_limit_stops_the_run_and_other_failures_fail_the_filing(monkeypatch):
    monkeypatch.setattr(extract.config, "llm_primary", "claude")
    monkeypatch.setattr(extract.config, "company_kpi_reader", "claude")
    monkeypatch.setattr(llm, "ask", lambda *a, **k: llm.LLMCallResult(failure_kind="unavailable", errors=["rate limit: 429"]))
    with pytest.raises(extract.QuotaUsed):
        extract.read_pdf(_pdf(2), None)
    monkeypatch.setattr(llm, "ask", lambda *a, **k: llm.LLMCallResult(failure_kind="unavailable", errors=["transient: 529"]))
    with pytest.raises(RuntimeError):
        extract.read_pdf(_pdf(2), None)


def test_a_groq_answer_is_never_taken_for_a_pdf(monkeypatch):
    monkeypatch.setattr(extract.config, "llm_primary", "claude")
    monkeypatch.setattr(extract.config, "company_kpi_reader", "claude")
    monkeypatch.setattr(llm, "ask", lambda *a, **k: llm.LLMCallResult(provider="groq", used_fallback=True, parsed=DeckReading(kpis=[], plans=[])))
    with pytest.raises(RuntimeError):
        extract.read_pdf(_pdf(2), None)
