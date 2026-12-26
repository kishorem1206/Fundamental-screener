"""Every way the commentary can fail has a code, a bounded number of tries, and never a made-up answer (user, 26 Dec 2026)."""
from __future__ import annotations

import httpx
import openai
import pytest

from app.fundamental.pipeline import orchestrator as orch
from app.llm import client as llm, commentary

REQ = httpx.Request("POST", "https://x")


def _err(cls, status, body):
    return cls(f"Error code: {status} - {body}", response=httpx.Response(status, request=REQ), body=body)


EMPTY_400 = _err(openai.BadRequestError, 400, {"error": {"message": "Failed to generate JSON.", "code": "json_validate_failed", "failed_generation": ""}})
BROKEN_400 = _err(openai.BadRequestError, 400, {"error": {"code": "json_validate_failed", "failed_generation": "{\"a\": "}})
GOOD = {"rating": "GOOD", "conviction": "LOW", "valuation_view": "FAIR", "investment_thesis": [], "bull_case": ["ROCE is 43.8%"], "bear_case": [], "key_risks": [], "key_catalysts": [], "monitoring_points": []}


class Fake:
    _model, _second_model, last_token_count = "small", "large", 10

    def __init__(self, *answers):
        self.answers, self.asked = list(answers), []

    def chat_json(self, system, user, allow_local=True, model=None):
        assert allow_local is False
        self.last_model = model or self._model
        self.asked.append(self.last_model)
        a = self.answers.pop(0)
        if isinstance(a, BaseException):
            raise a
        return a


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr(commentary, "_sleep", lambda s: None)


@pytest.mark.parametrize("exc, code", [
    (EMPTY_400, "EMPTY_RESPONSE"), (BROKEN_400, "INVALID_JSON"), (openai.APITimeoutError(request=REQ), "TIMEOUT"), (openai.APIConnectionError(request=REQ), "API_ERROR"),
    (_err(openai.RateLimitError, 429, {}), "RATE_LIMITED"), (_err(openai.InternalServerError, 503, {}), "API_ERROR"),
    (_err(openai.BadRequestError, 400, {"error": {"code": "context_length_exceeded"}}), "CONTEXT_LIMIT"), (_err(openai.APIStatusError, 413, "Request too large"), "CONTEXT_LIMIT"),
    (ValueError("Could not parse JSON from LLM response: "), "EMPTY_RESPONSE"), (ValueError("Could not parse JSON from LLM response: Sorry"), "INVALID_JSON"),
])
def test_each_failure_has_its_code(exc, code):
    assert commentary.reason_of(exc) == code and code in commentary.REASONS


def test_the_fault_of_report_145_is_answered_by_the_second_model():
    fake = Fake(EMPTY_400, GOOD)
    answer, problems, model, tries, tokens = commentary.ask(fake, "s", "u", lambda a: [])
    assert answer == GOOD and model == "large" and fake.asked == ["small", "large"] and tokens == 10
    assert [t["code"] for t in tries] == ["EMPTY_RESPONSE", "OK"]


def test_tries_are_bounded_and_a_hopeless_model_is_not_asked_again():
    fake = Fake(EMPTY_400, EMPTY_400, EMPTY_400, GOOD)
    assert commentary.ask(fake, "s", "u", lambda a: [])[0] is None and len(fake.asked) == commentary.MAX_TRIES
    fake = Fake(_err(openai.RateLimitError, 429, {}), EMPTY_400, GOOD)
    answer, *_ = commentary.ask(fake, "s", "u", lambda a: [])
    assert answer is None and fake.asked == ["small", "large"]


def test_the_best_formed_answer_is_kept():
    fake = Fake({"n": 3}, {"n": 1}, {"n": 2})
    answer, problems, *_ = commentary.ask(fake, "s", "u", lambda a: ["x"] * a["n"])
    assert answer == {"n": 1} and problems == ["x"]


ARGS = dict(company_info={"company_name": "Lohia Corp"}, metrics={"roce": 43.8, "data_years": 2}, scores={"overall": 80.4, "valuation_view": "FAIR"},
            sector_analysis={"sector_name": "Capital Goods"}, peers={}, risks=[], catalysts=[])


@pytest.fixture()
def model(monkeypatch):
    monkeypatch.setattr(llm.config, "llm_primary", "groq")

    def install(*answers):
        fake = Fake(*answers)
        monkeypatch.setattr(llm, "llm_client", fake)
        return fake
    return install


def test_no_answer_says_so_with_its_code_and_nothing_made_up(model):
    model(EMPTY_400, EMPTY_400, EMPTY_400)
    out = orch._run_ai_analysis(**ARGS)
    assert out["status"]["code"] == "EMPTY_RESPONSE" and len(out["status"]["tries"]) == 3
    assert "empty answer" in out["unavailable"] and not {"bull_case", "executive_summary", "rating"} & set(out)


def test_an_answer_whose_every_sentence_fails_is_not_shown(model):
    model({**GOOD, "bull_case": ["Sales will reach ₹9,999 Cr", "A wide moat"]})
    out = orch._run_ai_analysis(**ARGS)
    assert out["status"]["code"] == "ALL_CLAIMS_REJECTED" and "bull_case" not in out and out["_checks"]


def test_checks_that_break_hide_the_commentary(model, monkeypatch):
    from app.llm import ai_evidence
    model(GOOD)
    monkeypatch.setattr(ai_evidence, "check", lambda *a: 1 / 0)
    assert orch._run_ai_analysis(**ARGS)["status"]["code"] == "EVIDENCE_VALIDATION_FAILED"


def test_a_good_answer_carries_its_status_and_kinds(model):
    model(GOOD)
    out = orch._run_ai_analysis(**ARGS)
    assert out["bull_case"] == ["ROCE is 43.8%"] and out["kinds"]["bull_case"] == ["FACT"] and out["status"]["code"] == "OK" and "unavailable" not in out
