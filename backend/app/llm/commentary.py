"""Asking the free models for the commentary, with every failure named (user, 26 Dec 2026).

Lohia Corp's report FA-2026-000145 said only "the language model did not answer". The stage log held the reason: Groq answered
HTTP 400 `json_validate_failed` with an empty generation, a fault that comes and goes (the same prompt was answered on each of the next
tries). It was asked once, the second free model was tried only on a rate limit, and the reason never left the log. So: at most three
tries over the two free models, a short wait between them, and a status with one code and one line a try, kept with the analysis.

No commentary is ever made up in place of an answer."""
from __future__ import annotations

import json
import time

from app.logger import logger

MAX_TRIES = 3
WAITS_S = (2.0, 5.0)
_sleep = time.sleep     # patched by tests

# code -> what the reader is told
REASONS = {
    "RATE_LIMITED": "the free models had reached their limits",
    "TIMEOUT": "the model did not answer in time",
    "API_ERROR": "the model's service returned an error",
    "INVALID_JSON": "the model's answer could not be read",
    "EMPTY_RESPONSE": "the model returned an empty answer",
    "CONTEXT_LIMIT": "the question or the answer was longer than the model allows",
    "SCHEMA_VALIDATION_FAILED": "the model's answer did not have the parts asked for",
    "ALL_CLAIMS_REJECTED": "every sentence the model wrote failed the checks against this report's figures",
    "EVIDENCE_VALIDATION_FAILED": "the checks on the model's answer could not be completed, so it is not shown",
    "NARRATIVE_ASSEMBLY_FAILED": "the commentary could not be put together",
}
# another try of the same model cannot help
_NO_USE_REPEATING = {"CONTEXT_LIMIT", "RATE_LIMITED"}

_PASSING = {"TIMEOUT", "API_ERROR", "EMPTY_RESPONSE", "INVALID_JSON"}      # faults of the service, which a short wait may outlast


def reason_of(exc: BaseException) -> str:
    """The code for an error of the model call."""
    import openai

    text = str(exc).lower()
    if isinstance(exc, openai.RateLimitError):
        return "RATE_LIMITED"
    if isinstance(exc, (openai.APITimeoutError, TimeoutError)):
        return "TIMEOUT"
    if "context_length" in text or "maximum context" in text or "too large" in text or "reduce the length" in text or getattr(exc, "status_code", None) == 413:
        return "CONTEXT_LIMIT"
    if "json_validate_failed" in text or "failed to generate json" in text:
        return "EMPTY_RESPONSE" if "'failed_generation': ''" in text or '"failed_generation": ""' in text else "INVALID_JSON"
    if isinstance(exc, (json.JSONDecodeError, ValueError)):
        return "EMPTY_RESPONSE" if text.rstrip().endswith("response:") else "INVALID_JSON"
    return "API_ERROR"


def unavailable(code: str, tries: list[dict]) -> dict:
    """What is stored when there is no commentary."""
    return {"unavailable": f"No AI commentary for this run: {REASONS[code]}. Every figure, score and flag in the report is calculated and does not depend on it.",
            "status": {"code": code, "reason": REASONS[code], "tries": tries}}


def _plan(client) -> list[str | None]:
    """The models to ask, in order. None is the client's own first choice (which goes to the second model by itself on a rate limit)."""
    second = getattr(client, "_second_model", None)
    return [None, second, None][:MAX_TRIES]


def ask(client, system: str, user: str, problems_of) -> tuple[dict | None, list[str], str | None, list[dict], int | None]:
    """(answer, what is wrong with its shape, the model that wrote it, one line a try, tokens used). `problems_of(answer)` lists shape faults;
    the best-formed answer wins, and the first one without a fault ends the asking. The answer is None when no try gave one."""
    best: tuple[dict | None, list[str], str | None] = (None, ["no answer"], None)
    tries: list[dict] = []
    tokens = 0
    given_up: set[str | None] = set()
    for i, model in enumerate(_plan(client)):
        if model in given_up:
            continue
        if tries and tries[-1]["code"] in _PASSING:
            _sleep(WAITS_S[min(len(tries) - 1, len(WAITS_S) - 1)])
        started = time.monotonic()
        line = {"model": model or getattr(client, "_model", None), "code": "OK", "detail": None}
        try:
            answer = client.chat_json(system, user, allow_local=False, **({"model": model} if model else {}))
            problems = problems_of(answer)
            line["model"] = getattr(client, "last_model", None) or line["model"]
            tokens += getattr(client, "last_token_count", None) or 0
            if best[0] is None or len(problems) < len(best[1]):
                best = (answer, problems, line["model"])
            if problems:
                line.update(code="SCHEMA_VALIDATION_FAILED", detail="; ".join(problems)[:300])
        except Exception as exc:  # noqa: BLE001 — named, logged and stored; the next try follows
            line.update(code=reason_of(exc), detail=str(exc)[:300])
            if line["code"] in _NO_USE_REPEATING:
                given_up.add(model)
        line["seconds"] = round(time.monotonic() - started, 1)
        tries.append(line)
        if line["code"] == "OK":
            break
        logger.warning("AI commentary: try failed", attempt=i + 1, model=line["model"], code=line["code"], detail=line["detail"])
    return best[0], best[1] if best[0] is not None else [], best[2], tries, tokens or None
