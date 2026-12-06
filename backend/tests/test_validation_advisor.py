"""app/fundamental/validation/advisor.py (plan Phase 6). Offline: ask() is faked; no model is called."""
from __future__ import annotations

import pydantic
import pytest

from app.llm import client as llm
from app.fundamental.validation import advisor, gate
from app.fundamental.validation.result import PASS, REJECT, REQUIRES_RETRIEVAL, WARNING, CheckResult

C = "NSE:TEST"


def _results():
    return [CheckResult("pnl", PASS, C, "CONSOLIDATED", "2025-03-31"),
            CheckResult("quarters_vs_year:expenses", WARNING, C, "STANDALONE", "2025-03-31", difference=912.0, denominator=45532.0,
                        ratio=0.020029869, tolerance=910.64, details={"quarters": {"2025-03-31": 11268.0}, "year": 45532.0}),
            CheckResult("bs_identity", REJECT, C, "CONSOLIDATED", "2024-03-31", difference=5000.0, denominator=80000.0, ratio=0.0625),
            CheckResult("prices_fresh", REQUIRES_RETRIEVAL, C, reason="no_bars")]


def _answer(*items):
    return llm.LLMCallResult(provider="claude", model="claude-opus-5-5", stop_reason="end_turn", input_tokens=1500, output_tokens=600,
                             cost_usd=0.018, parsed=advisor.Advice(findings=[advisor.FindingAdvice(**i) for i in items]))


def _item(fid, cause="restatement", action="review_manually", text="The year differs from its quarters by 912.0."):
    return {"finding": fid, "likely_cause": cause, "suggested_action": action, "confidence": "medium", "explanation": text}


@pytest.fixture()
def asked(monkeypatch):
    seen = {"calls": [], "answer": None}

    def fake(system, user, **kw):
        seen["calls"].append({"system": system, "user": user, **kw})
        return seen["answer"]

    monkeypatch.setattr(llm, "ask", fake)
    return seen


def test_only_non_pass_findings_go_in_rejects_first_and_capped(monkeypatch):
    items = advisor.flagged(_results())
    assert [r.check for r in items] == ["bs_identity", "prices_fresh", "quarters_vs_year:expenses"]
    monkeypatch.setattr(advisor, "MOST_FINDINGS", 1)
    assert len(advisor.flagged(_results())) == 1


def test_one_opus_call_medium_effort_schema_output_and_no_call_without_findings(asked):
    asked["answer"] = _answer(_item("F1"))
    advisor.advise(C, _results())
    call = asked["calls"][0]
    assert len(asked["calls"]) == 1 and call["tier"] == "reasoning" and call["effort"] == "medium" and call["output"] is advisor.Advice
    assert '"id": "F1"' in call["user"] and "ratio_pct" in call["user"] and "advisor" not in call["user"]
    assert advisor.advise(C, [CheckResult("pnl", PASS, C)]) == {"ran": False} and len(asked["calls"]) == 1


def test_advice_is_stored_beside_the_finding_and_no_status_changes(asked):
    results = _results()
    before = [r.status for r in results]
    asked["answer"] = _answer(_item("F3", "restatement", "no_action"), _item("F1", "extraction_error", "fix_extractor", "Assets and liabilities differ."))
    out = advisor.advise(C, results)
    assert [r.status for r in results] == before
    qvy = results[1].details["advisor"]
    assert qvy["likely_cause"] == "restatement" and qvy["explanation"].endswith("912.0.") and qvy["provider"] == "claude"
    assert results[2].details["advisor"]["suggested_action"] == "fix_extractor"
    assert "advisor" not in results[3].details and out["advised"] == 2 and out["unanswered"] == 1 and out["cost_usd"] == 0.018


def test_the_schema_has_no_status_or_value_and_only_the_fixed_lists():
    with pytest.raises(pydantic.ValidationError):
        advisor.FindingAdvice(**_item("F1"), status=PASS)
    with pytest.raises(pydantic.ValidationError):
        advisor.FindingAdvice(**_item("F1", cause="the model's own idea"))


def test_an_explanation_with_a_number_it_was_not_sent_is_dropped_but_the_advice_kept(asked):
    results = _results()
    asked["answer"] = _answer(_item("F3", text="Quarters sum to 45,531, so the gap is really 1.9%."))
    out = advisor.advise(C, results)
    a = results[1].details["advisor"]
    assert a["explanation"] is None and a["explanation_dropped"] == "ungrounded_number" and a["likely_cause"] == "restatement"
    assert out["explanations_dropped"] == 1


def test_numbers_as_sent_pass_the_grounding_check():
    sent = advisor.numbers(advisor.findings_text(C, advisor.flagged(_results())))
    assert advisor.grounded("A gap of 912.0 on 45,532 crore (2.0%), above the 910.64 limit.", sent)
    assert not advisor.grounded("A gap of 913 crore.", sent)


def test_unknown_and_repeated_ids_are_ignored(asked):
    results = _results()
    asked["answer"] = _answer(_item("F9"), _item("F1", "unknown", "review_manually", "x"), _item("F1", "rounding", "no_action", "y"))
    out = advisor.advise(C, results)
    assert results[2].details["advisor"]["likely_cause"] == "unknown" and out["advised"] == 1


def test_refetch_plans_at_most_one_statement_step_and_never_prices(asked):
    results = _results()
    asked["answer"] = _answer(_item("F2", action="refetch_source"), _item("F3", action="refetch_source"), _item("F1", action="refetch_source"))
    out = advisor.advise(C, results)
    assert out["refetch_planned"] == "balance_sheet_history"                     # bs_identity is F1, first in order
    planned = [r.check for r in results if (r.details or {}).get("advisor", {}).get("refetch_planned")]
    assert planned == ["bs_identity"]
    prices_only = [CheckResult("prices_fresh", REQUIRES_RETRIEVAL, C)]
    asked["answer"] = _answer(_item("F1", action="refetch_source"))
    assert advisor.advise(C, prices_only)["refetch_planned"] is None


def test_a_failed_or_fallback_answer_is_reported_and_changes_nothing(asked):
    results = _results()
    asked["answer"] = llm.LLMCallResult(failure_kind="unavailable")
    out = advisor.advise(C, results)
    assert out["ok"] is False and not any("advisor" in (r.details or {}) for r in results)
    asked["answer"] = _answer(_item("F1"))
    asked["answer"].provider, asked["answer"].used_fallback = "groq", True
    advisor.advise(C, results)
    assert results[2].details["advisor"]["used_fallback"] is True


class _Session:
    def rollback(self):
        pass

    def close(self):
        pass


@pytest.fixture()
def gated(monkeypatch):
    saved = []
    monkeypatch.setattr(gate.config, "validation_mode", "record")
    monkeypatch.setattr(gate, "get_db", _Session)
    monkeypatch.setattr(gate, "check_company", lambda db, cid: _results())
    monkeypatch.setattr(gate.store, "save", lambda db, run_id, results, **kw: saved.extend(results))
    return saved


def test_the_gate_asks_only_when_switched_on_and_records_the_advice(gated, asked, monkeypatch):
    monkeypatch.setattr(gate.config, "validation_advisor", "off")
    assert "advisor" not in gate.run(C) and asked["calls"] == []
    monkeypatch.setattr(gate.config, "validation_advisor", "on")
    asked["answer"] = _answer(_item("F1"))
    out = gate.run(C)
    assert out["advisor"]["advised"] == 1 and any("advisor" in (r.details or {}) for r in gated)
    assert [r.status for r in gated[-4:]] == [PASS, WARNING, REJECT, REQUIRES_RETRIEVAL]


def test_an_advisor_crash_never_stops_the_results_being_recorded(gated, monkeypatch):
    monkeypatch.setattr(gate.advisor, "advise", lambda *a, **k: 1 / 0)
    out = gate.run(C, advise=True)
    assert out["results"] == 4 and len(gated) == 4 and out["advisor"]["ran"] is False
