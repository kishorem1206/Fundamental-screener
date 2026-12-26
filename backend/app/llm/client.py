"""LLM client.

Two entry points:

1. `LLMClient.chat` / `chat_json` (unchanged behaviour): Groq gpt-oss and local Ollama. Every existing
   call site uses these. Two configurations share the class:

   - `llm_client` (`primary="groq"`, the default): Groq (gpt-oss-20b) primary, then Groq's larger free
     model (gpt-oss-120b, whose limits are counted separately; 23 Dec 2026), then local Ollama
     (llama3.2:3b). Groq's rate limit (429) was hit repeatedly throughout this project;
     every extraction call already has to survive Groq's own SDK-level retry-with-backoff, which still
     sometimes stalls a pipeline stage for minutes when several calls collide (2026-09 sessions). The
     fallback only triggers on an actual rate-limit error, not any failure: a malformed prompt or
     schema bug should surface as a real error, not silently degrade to a much smaller model.

   - `local_llm_client` (`primary="local"`, added 2026-09-13 for the Llama Report Interpretation
     Architecture, see `Sector md files/Summary.md`): local Ollama primary, Groq fallback. The user
     chose local Llama as the primary interpretation engine for that pipeline (free, private, no rate
     limits), accepting weaker prose than gpt-oss-20b. Ollama doesn't return rate-limit errors, it
     just fails to connect or times out when the daemon isn't running, so *any* exception from the
     local primary fails over to Groq.

   Callers should treat a fallback-served answer as lower-confidence. `last_used_fallback` (and
   `last_token_count`) say what happened on the last call. Both are per thread (the deep-report
   build runs on its own thread with the same client), so a thread only ever sees its own last call.

2. `ask()` (Claude migration, plan Phase 1): one call with a tier instead of a model.
   - tier "fast" -> `config.llm_fast_model` (Claude Haiku 5.5): extraction that needs little reasoning.
   - tier "reasoning" -> `config.llm_reasoning_model` (Claude Opus 5.5): analysis and writing.
   `config.llm_primary` is the rollback switch: "groq" sends every ask() to Groq gpt-oss (with the
   Ollama fallback above), "claude" sends it to Claude with Groq as the fallback.

   With `output=SomeModel` the reply is constrained to that pydantic model's JSON schema (Claude
   structured outputs; on Groq, JSON mode plus the schema in the prompt) and validated before it is
   returned. The SDK's parse helpers are deliberately not used: they validate as soon as a text block
   ends, which would raise on a truncated reply before `stop_reason` could be checked.

   Failure policy (the SDK's own retries are off; every wait and retry fits inside the deadline):

   | failure                          | behaviour                                                       |
   |----------------------------------|-----------------------------------------------------------------|
   | 429 rate limit                   | wait retry-after (else backoff with jitter, cap 60 s), up to 3 attempts, then Groq |
   | 429 spend cap                    | no retry; Groq; logged as an error                              |
   | connection error / timeout       | up to 2 retries, then Groq                                      |
   | 529 overloaded / 5xx             | up to 2 retries with backoff, then Groq                         |
   | 400 / 401 / 403 / 404 / 413 / 422 | raise LLMRequestError: a code or configuration fault, never hidden by a fallback |
   | stop_reason max_tokens           | discard; one fresh retry with double max_tokens; then raise LLMTruncatedError |
   | refusal (Opus)                   | server-side `fallbacks: "default"` re-runs it on Anthropic's choice of model; a refusal that remains is kept (failure_kind="refusal") |
   | refusal (Haiku)                  | kept (Haiku 5.5 has no server-side fallback)                   |
   | deadline                         | no new attempt, backoff or fallback starts unless enough time is left; failure_kind="deadline" |

   A Groq answer has provider="groq" and used_fallback=True whenever Claude was the primary; callers
   keep their existing rules for fallback answers. Streaming (Opus by default) only ever returns the
   final message after the stream ended normally and the schema validated; a partial stream is
   discarded.
"""
from __future__ import annotations

import json
import random
import re
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, Callable

from openai import OpenAI, RateLimitError

from app.config import config
from app.logger import logger
from app.llm import pricing
from app.orchestration import lanes
from app.orchestration.deadline import current_deadline, current_lanes
from app.orchestration.leases import QueueTimeout


class LLMClient:
    def __init__(self, primary: str = "groq"):
        self._primary_name = primary
        self._tls = threading.local()
        self._second_model: str | None = None

        groq_client = OpenAI(
            api_key=config.llm_api_key,
            base_url=config.llm_api_base_url,
            # The SDK's default retry-with-backoff on 429 is exactly what
            # caused the multi-minute pipeline stalls observed repeatedly
            # this project. One quick retry, then fail over instead of
            # waiting through Groq's full backoff sequence.
            max_retries=1,
        )
        ollama_client = None
        if config.llm_fallback_enabled:
            ollama_client = OpenAI(
                api_key="ollama",  # unused by Ollama's OpenAI-compat endpoint, SDK requires a non-empty string
                base_url=config.llm_fallback_base_url,
            )

        if primary == "local":
            if ollama_client is None:
                raise ValueError("LLMClient(primary='local') requires llm_fallback_enabled (Ollama) to be configured")
            self._client, self._model = ollama_client, config.llm_fallback_model
            self._fallback_client, self._fallback_model = groq_client, config.llm_model
            # See module docstring: any failure on a local primary fails over,
            # not just a rate limit (Ollama has no rate-limit concept here).
            self._fallback_exceptions: tuple[type[BaseException], ...] = (Exception,)
        else:
            self._client, self._model = groq_client, config.llm_model
            self._fallback_client, self._fallback_model = ollama_client, config.llm_fallback_model
            self._fallback_exceptions = (RateLimitError,)
            # Groq counts each model's limits separately, so its larger free model usually still has room when the
            # first one's day is used up. Tried before the small local model, whose answers are much weaker.
            if config.assistant_fallback_model and config.assistant_fallback_model != self._model:
                self._second_model = config.assistant_fallback_model

    # Per-thread "what happened on my last call" (see module docstring).
    @property
    def last_used_fallback(self) -> bool:
        return getattr(self._tls, "used_fallback", False)

    @last_used_fallback.setter
    def last_used_fallback(self, value: bool) -> None:
        self._tls.used_fallback = value

    @property
    def last_token_count(self) -> int | None:
        return getattr(self._tls, "token_count", None)

    @last_token_count.setter
    def last_token_count(self, value: int | None) -> None:
        self._tls.token_count = value

    @property
    def last_model(self) -> str | None:
        """The model that wrote this thread's last answer, for logs and for what the reader is told."""
        return getattr(self._tls, "model", None)

    def _answer(self, client, model: str, used_fallback: bool, max_tokens: int | None, kwargs: dict) -> str:
        response = client.chat.completions.create(model=model, max_tokens=max_tokens or config.llm_max_tokens, **kwargs)
        self.last_token_count = (response.usage.total_tokens if response.usage else None)
        self.last_used_fallback = used_fallback
        self._tls.model = model
        return response.choices[0].message.content or ""

    def chat(self, system_prompt: str, user_prompt: str, json_mode: bool = False,
              max_tokens: int | None = None, allow_local: bool = True, model: str | None = None) -> str:
        """`allow_local=False`: no answer rather than one from the small local model (raises RateLimitError).
        `model`: this one of the primary's models and no other, for a second try after a fault (app/llm/commentary.py)."""
        kwargs = {
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": config.llm_temperature,
        }
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        if model:
            return self._answer(self._client, model, False, max_tokens, kwargs)

        try:
            return self._answer(self._client, self._model, False, max_tokens, kwargs)
        except self._fallback_exceptions as e:
            if self._second_model:
                logger.warning("LLM primary rate-limited, trying the second free model", primary_model=self._model, second_model=self._second_model)
                try:
                    return self._answer(self._client, self._second_model, False, max_tokens, kwargs)
                except RateLimitError as second_error:
                    e = second_error
                except Exception as second_error:  # noqa: BLE001 - e.g. the request is too large for it: the usual fallback still applies
                    logger.warning("LLM second model failed", model=self._second_model, error=str(second_error))
            if not allow_local and self._fallback_model == config.llm_fallback_model:
                logger.warning("LLM free models are rate-limited; the local model is not used for this call", error=str(e))
                raise e
            if self._fallback_client is None:
                logger.error("LLM call failed, no fallback configured", error=str(e), model=self._model)
                raise e
            logger.warning("LLM primary failed, falling back",
                            primary_model=self._model, fallback_model=self._fallback_model, error=str(e))
            try:
                return self._answer(self._fallback_client, self._fallback_model, True, max_tokens, kwargs)
            except Exception as fallback_error:
                logger.error("LLM fallback call also failed", error=str(fallback_error), model=self._fallback_model)
                raise
        except Exception as e:
            logger.error("LLM call failed", error=str(e), model=self._model)
            raise

    def chat_json(self, system_prompt: str, user_prompt: str, max_tokens: int | None = None, allow_local: bool = True, model: str | None = None) -> dict:
        raw = self.chat(system_prompt, user_prompt, json_mode=True, max_tokens=max_tokens, allow_local=allow_local, model=model)
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            match = re.search(r'\{.*\}', raw, re.DOTALL)
            if match:
                return json.loads(match.group())
            raise ValueError(f"Could not parse JSON from LLM response: {raw[:200]}")


llm_client = LLMClient()
local_llm_client = LLMClient(primary="local")


# ══════════════════════════════════════════════════════════════════════════════════════════════════
# ask(): Claude by tier, Groq as fallback
# ══════════════════════════════════════════════════════════════════════════════════════════════════

TIERS = ("fast", "reasoning")
DEFAULT_EFFORT = {"fast": "low", "reasoning": "medium"}
DEFAULT_MAX_TOKENS = {"fast": 8_000, "reasoning": 32_000}  # thinking counts toward max_tokens
DEFAULT_TIMEOUT_S = {"fast": 120.0, "reasoning": 600.0}
MIN_ATTEMPT_S = {"fast": 5.0, "reasoning": 20.0}  # don't start an attempt with less time than this left
MIN_GROQ_S = 5.0
MAX_OUTPUT_TOKENS = 128_000
STREAM_ABOVE_MAX_TOKENS = 16_000  # the SDK refuses long non-streaming requests; stream these
FALLBACK_BETA = "server-side-fallback-2026-07-01"

RATE_LIMIT_ATTEMPTS = 3
TRANSIENT_ATTEMPTS = 3  # first try + 2 retries
BACKOFF_CAP_S = 60.0

# Patched by tests.
_now: Callable[[], float] = time.monotonic
_sleep: Callable[[float], None] = time.sleep

# Each finished ask() is passed to these (the bench trace listens here); exceptions in them are ignored.
call_observers: list[Callable[["LLMCallResult"], None]] = []


class LLMError(Exception):
    """Base for ask() errors that need a code or configuration fix."""


class LLMRequestError(LLMError):
    """The request itself was rejected (400/401/403/404/413/422, or too large for the model)."""


class LLMTruncatedError(LLMError):
    """The reply hit max_tokens twice, even with the doubled budget."""


class LLMSchemaError(LLMError):
    """Claude's reply did not validate against the requested pydantic model."""


@dataclass
class LLMCallResult:
    text: str | None = None
    parsed: Any = None
    provider: str = ""            # "claude" | "groq" | "ollama" | "" (nothing answered)
    model: str = ""               # the model that produced the answer
    tier: str = ""
    used_fallback: bool = False   # answered by a provider other than the primary
    server_fallback: bool = False  # Claude's server-side refusal fallback ran (another Claude model answered)
    failure_kind: str | None = None  # None | refusal | deadline | unavailable | fallback_schema
    refusal_category: str | None = None
    stop_reason: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    cache_write_tokens: int = 0
    cache_read_tokens: int = 0
    cost_usd: float | None = None
    request_id: str | None = None
    attempts: int = 0
    elapsed_s: float = 0.0
    errors: list[str] = field(default_factory=list)
    content: Any = None           # ask_turn(): the reply's content blocks (text and tool_use), unchanged

    @property
    def ok(self) -> bool:
        return self.failure_kind is None


# ── clients ─────────────────────────────────────────────────────────────────────────────────────
_anthropic_client = None
_anthropic_lock = threading.Lock()


def _claude():
    """The Anthropic client, built once with the key from backend/.env passed explicitly."""
    global _anthropic_client
    with _anthropic_lock:
        if _anthropic_client is None:
            import anthropic

            if not config.anthropic_api_key:
                raise LLMRequestError("ANTHROPIC_API_KEY is not set in backend/.env")
            _anthropic_client = anthropic.Anthropic(api_key=config.anthropic_api_key, max_retries=0)
        return _anthropic_client


# ── public entry point ──────────────────────────────────────────────────────────────────────────
def ask(system: str, user: str | list[dict], *, tier: str = "fast", output: type | None = None,
        effort: str | None = None, max_tokens: int | None = None, stream: bool | None = None,
        deadline: float | None = None, timeout_s: float | None = None,
        cache_system: bool = False, history: list[tuple[str, str]] | None = None) -> LLMCallResult:
    """One model call. `user` is text or a list of content blocks (text, document, image); `history` is the
    conversation before it, as (role, text) pairs with role "user" or "assistant".
    `deadline` is an absolute time on time.monotonic(); without it, `timeout_s` (default per tier)
    from now. Returns an LLMCallResult; raises LLMRequestError / LLMTruncatedError / LLMSchemaError
    for faults that need a code fix (see the module docstring for the full policy)."""
    if tier not in TIERS:
        raise ValueError(f"tier must be one of {TIERS}")
    started = _now()
    if deadline is None:
        deadline = started + (timeout_s or DEFAULT_TIMEOUT_S[tier])
    task_deadline = current_deadline.get()        # the running pipeline task's budget (app/orchestration/)
    if task_deadline is not None:
        deadline = min(deadline, task_deadline)
    result = LLMCallResult(tier=tier)
    try:
        if config.llm_primary == "claude":
            _ask_claude(result, system, user, tier=tier, output=output, effort=effort or DEFAULT_EFFORT[tier],
                        max_tokens=max_tokens or DEFAULT_MAX_TOKENS[tier], stream=stream,
                        deadline=deadline, cache_system=cache_system, history=history)
            if result.provider == "" and result.failure_kind not in ("refusal", "deadline"):
                _ask_groq(result, system, user, output=output, max_tokens=max_tokens, deadline=deadline,
                          as_fallback=True, history=history)
        else:
            _ask_groq(result, system, user, output=output, max_tokens=max_tokens, deadline=deadline,
                      as_fallback=False, history=history)
    finally:
        result.elapsed_s = round(_now() - started, 3)
        _report(result)
    return result


def ask_free(system: str, user: str, *, output: type | None = None, max_tokens: int | None = None,
             timeout_s: float = 30.0) -> LLMCallResult:
    """The free models only (Groq, with its own Gemini/local fallbacks), whatever LLM_PRIMARY says: for features the
    chart pins to free models (user, 2026-12-07: AI range, "Alert me when…"). Claude is never called here."""
    started = _now()
    result = LLMCallResult(tier="fast")
    try:
        _ask_groq(result, system, user, output=output, max_tokens=max_tokens, deadline=started + timeout_s, as_fallback=False)
    finally:
        result.elapsed_s = round(_now() - started, 3)
        _report(result)
    return result


def ask_turn(system: str, messages: list[dict], tools: list[dict], *, tier: str = "reasoning",
             effort: str | None = None, max_tokens: int = 8_000, deadline: float | None = None) -> LLMCallResult:
    """One step of a tool loop on Claude (the assistant, plan 1f). `messages` are Anthropic messages
    (content may be block lists: tool_use / tool_result); `tools` are Anthropic tool definitions. On success
    `result.content` holds the reply's blocks unchanged and `result.stop_reason` is "end_turn" or "tool_use".
    The same failure policy as ask(), but there is no Groq step here: a tool loop that has already run tools
    can't be handed to another provider mid-way, so the caller decides (result.provider == "" means no answer).
    Not streamed (max_tokens stays below STREAM_ABOVE_MAX_TOKENS), so tool inputs arrive whole and validated."""
    if tier not in TIERS:
        raise ValueError(f"tier must be one of {TIERS}")
    started = _now()
    deadline = deadline if deadline is not None else started + DEFAULT_TIMEOUT_S[tier]
    result = LLMCallResult(tier=tier)
    try:
        _ask_claude(result, system, None, tier=tier, output=None, effort=effort or DEFAULT_EFFORT[tier],
                    max_tokens=max_tokens, stream=False, deadline=deadline, cache_system=False,
                    messages=messages, tools=tools)
        if result.provider == "" and result.failure_kind is None:
            result.failure_kind = "unavailable"
    finally:
        result.elapsed_s = round(_now() - started, 3)
        _report(result)
    return result


@contextmanager
def _lane(lane: str | None, deadline: float):
    """Hold one slot of a model lane while a request runs, when the parallel runner set current_lanes."""
    guard = current_lanes.get()
    if guard is None or lane is None:
        yield
        return
    with guard.lease(lane, deadline):
        yield


def _report_lanes(result: LLMCallResult) -> None:
    """Tell the lanes how the call went: a 429 or an overload (529) shrinks the lane, a success counts towards
    growing it again (leases.py). Only inside the parallel runner."""
    guard = current_lanes.get()
    if guard is None:
        return
    claude = lanes.for_llm(result.tier, "claude")
    if any(e.startswith("rate limit") or (e.startswith("transient") and ("529" in e or "overloaded" in e.lower()))
           for e in result.errors):
        guard.outcome(claude, True)
    elif result.provider == "claude":
        guard.outcome(claude, False)
    if any(e.startswith("groq 429") for e in result.errors):
        guard.outcome("groq", True)
    elif result.provider == "groq":
        guard.outcome("groq", False)


def _report(result: LLMCallResult) -> None:
    log = logger.info if result.ok else logger.warning
    log("llm ask", tier=result.tier, provider=result.provider, model=result.model, ok=result.ok,
        failure=result.failure_kind, fallback=result.used_fallback, input_tokens=result.input_tokens,
        output_tokens=result.output_tokens, cost_usd=result.cost_usd, attempts=result.attempts,
        elapsed_s=result.elapsed_s, request_id=result.request_id)
    try:
        _report_lanes(result)
    except Exception:  # noqa: BLE001 — lane bookkeeping never fails a call
        pass
    for observe in list(call_observers):
        try:
            observe(result)
        except Exception:  # noqa: BLE001
            pass


# ── Claude ──────────────────────────────────────────────────────────────────────────────────────
def _remaining(deadline: float) -> float:
    return deadline - _now()


def _backoff(attempt: int) -> float:
    return min(BACKOFF_CAP_S, 2.0 ** attempt + random.uniform(0, 1))


def _wait(seconds: float, deadline: float, tier: str) -> bool:
    """Sleep unless that would leave too little time for another attempt. True if it slept."""
    if _remaining(deadline) - seconds < MIN_ATTEMPT_S[tier]:
        return False
    _sleep(seconds)
    return True


def _is_spend_cap(err) -> bool:
    body = getattr(err, "body", None)
    text = json.dumps(body, default=str) if body is not None else str(err)
    return "enforced_spend_limit_reached" in text


def _error_type(err) -> str | None:
    """The API's error type ("overloaded_error", "rate_limit_error", ...). An error event inside a stream
    arrives as a plain APIStatusError with the stream's HTTP 200, so the body is what tells them apart."""
    etype = getattr(err, "type", None)
    if isinstance(etype, str) and etype:
        return etype
    body = getattr(err, "body", None)
    if isinstance(body, dict):
        inner = body.get("error") if isinstance(body.get("error"), dict) else body
        return inner.get("type")
    return None


def _classify(err) -> str:
    """rate_limit | transient | request, for an APIStatusError."""
    etype = _error_type(err)
    status = getattr(err, "status_code", 0) or 0
    if etype == "rate_limit_error" or status == 429:
        return "rate_limit"
    if etype in ("overloaded_error", "api_error", "timeout_error") or status in (408, 409, 529) or status >= 500:
        return "transient"
    if status == 200:  # some other error event mid-stream: the request was accepted, so retry it
        return "transient"
    return "request"


def _retry_after(err) -> float | None:
    response = getattr(err, "response", None)
    value = response.headers.get("retry-after") if response is not None else None
    try:
        return float(value) if value is not None else None
    except ValueError:
        return None


def _request(system: str, user, *, model: str, tier: str, output, effort: str, max_tokens: int,
             cache_system: bool, history=None, messages=None, tools=None) -> dict:
    import anthropic

    output_config: dict = {"effort": effort}
    if output is not None:
        output_config["format"] = {"type": "json_schema", "schema": anthropic.transform_schema(output)}
    system_param: Any = system
    if cache_system:
        system_param = [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}]
    if messages is None:
        content = user if isinstance(user, list) else [{"type": "text", "text": user}]
        messages = ([{"role": role, "content": text} for role, text in (history or [])]
                    + [{"role": "user", "content": content}])
    params = {
        "model": model,
        "max_tokens": max_tokens,
        "system": system_param,
        "messages": messages,
        "output_config": output_config,
    }
    if tools:
        params["tools"] = tools
    if tier == "reasoning":
        # Opus: on a safety decline the API re-runs the request on Anthropic's choice of model.
        params["betas"] = [FALLBACK_BETA]
        params["fallbacks"] = "default"
    return params


class _DeadlineExceeded(Exception):
    """The request did not finish inside its deadline (see _send)."""


def _send(params: dict, *, stream: bool, timeout: float):
    """One request; returns the final message (streamed requests: only once the stream has ended).

    The SDK's timeout bounds each socket read, not the whole request: a connection kept alive without an
    answer can wait indefinitely (seen 2026-12-05: a Haiku call open for 20 minutes despite a 120 s
    timeout). So the request runs on a daemon thread and the caller waits at most `timeout`; past it the
    call counts as timed out (the policy's retry/fallback rules apply) and the thread is abandoned."""
    return _within(lambda: _send_now(params, stream=stream, timeout=timeout), timeout, f"Claude {params.get('model')}")


def _within(call, timeout: float, label: str):
    """`call()` on a daemon thread; its result, its exception, or _DeadlineExceeded after `timeout` seconds."""
    box: dict = {}

    def run():
        try:
            box["value"] = call()
        except BaseException as e:  # noqa: BLE001 — re-raised in the caller's thread
            box["error"] = e

    worker = threading.Thread(target=run, name="llm-request", daemon=True)
    worker.start()
    worker.join(max(0.0, timeout) + 1.0)
    if worker.is_alive():
        logger.error("LLM request exceeded its deadline; abandoned", call=label, timeout_s=round(timeout, 1))
        raise _DeadlineExceeded(f"no response within {timeout:.0f}s")
    if "error" in box:
        raise box["error"]
    return box["value"]


def _send_now(params: dict, *, stream: bool, timeout: float):
    client = _claude()
    beta = "betas" in params
    api = client.beta.messages if beta else client.messages
    if stream:
        with api.stream(**params, timeout=timeout) as s:
            message = s.get_final_message()
            # the final message of a stream has no _request_id; the stream's response headers do
            request_id = getattr(s, "request_id", None)
            if request_id:
                try:
                    message._request_id = request_id
                except Exception:  # noqa: BLE001
                    pass
            return message
    return api.create(**params, timeout=timeout)


def _record_usage(result: LLMCallResult, message, requested_model: str) -> None:
    usage = getattr(message, "usage", None)
    served = getattr(message, "model", None) or requested_model
    result.model = served
    result.request_id = getattr(message, "_request_id", None) or getattr(message, "id", None)
    result.server_fallback = served != requested_model or any(
        getattr(b, "type", None) == "fallback" for b in (getattr(message, "content", None) or [])
    )
    if usage is None:
        return
    inp = usage.input_tokens or 0
    out = usage.output_tokens or 0
    read = getattr(usage, "cache_read_input_tokens", None) or 0
    write = getattr(usage, "cache_creation_input_tokens", None) or 0
    split = getattr(usage, "cache_creation", None)
    w5 = getattr(split, "ephemeral_5m_input_tokens", None) if split is not None else None
    w1 = getattr(split, "ephemeral_1h_input_tokens", None) if split is not None else None
    if w5 is None and w1 is None:
        w5, w1 = write, 0
    result.input_tokens += inp
    result.output_tokens += out
    result.cache_write_tokens += write
    result.cache_read_tokens += read
    cost = pricing.cost_usd(served, input_tokens=inp, output_tokens=out, cache_write_5m_tokens=w5 or 0,
                            cache_write_1h_tokens=w1 or 0, cache_read_tokens=read)
    if cost is not None:
        result.cost_usd = round((result.cost_usd or 0.0) + cost, 6)


def _text_of(message) -> str:
    return "".join(b.text for b in (message.content or []) if getattr(b, "type", None) == "text")


def _ask_claude(result: LLMCallResult, system, user, *, tier, output, effort, max_tokens, stream, deadline,
                cache_system, history=None, messages=None, tools=None) -> None:
    import anthropic

    model = config.llm_fast_model if tier == "fast" else config.llm_reasoning_model
    stream = (tier == "reasoning") if stream is None else stream
    truncated_once = False
    rate_limit_attempts = transient_attempts = 0

    while True:
        if _remaining(deadline) < MIN_ATTEMPT_S[tier]:
            result.failure_kind = "deadline"
            return
        params = _request(system, user, model=model, tier=tier, output=output, effort=effort,
                          max_tokens=max_tokens, cache_system=cache_system, history=history,
                          messages=messages, tools=tools)
        use_stream = stream or max_tokens > STREAM_ABOVE_MAX_TOKENS
        result.attempts += 1
        try:
            with _lane(lanes.for_llm(tier, "claude"), deadline):
                message = _send(params, stream=use_stream, timeout=_remaining(deadline))
        except QueueTimeout as e:   # the model's lane stayed full until the deadline (parallel runner only)
            result.errors.append(f"queue: {e}")
            result.failure_kind = "queue_timeout"
            return
        except (anthropic.APIConnectionError, anthropic.APITimeoutError, _DeadlineExceeded) as e:
            kind = "transient"   # timeouts (the SDK's and our hard deadline) are retried, then fall back
            err = e
        except anthropic.APIStatusError as e:
            kind = _classify(e)
            err = e
        else:
            kind = None
        if kind == "request":
            raise LLMRequestError(f"Claude rejected the request ({getattr(err, 'status_code', '?')}): {err}") from err
        if kind == "rate_limit":
            result.errors.append(f"rate limit: {err}")
            if _is_spend_cap(err):
                logger.error("Claude spend cap reached: falling back to Groq until it is raised", model=model)
                return
            rate_limit_attempts += 1
            if rate_limit_attempts >= RATE_LIMIT_ATTEMPTS:
                return
            if not _wait(_retry_after(err) or _backoff(rate_limit_attempts), deadline, tier):
                return
            continue
        if kind == "transient":
            result.errors.append(f"transient: {err}")
            transient_attempts += 1
            if transient_attempts >= TRANSIENT_ATTEMPTS or not _wait(_backoff(transient_attempts), deadline, tier):
                return
            continue

        _record_usage(result, message, model)
        result.stop_reason = message.stop_reason
        if message.stop_reason == "max_tokens":
            if truncated_once:
                raise LLMTruncatedError(f"{model} reply hit max_tokens={max_tokens} twice")
            truncated_once = True
            max_tokens = min(max_tokens * 2, MAX_OUTPUT_TOKENS)
            continue  # the truncated reply is discarded, never returned
        if message.stop_reason == "refusal":
            details = getattr(message, "stop_details", None)
            result.failure_kind = "refusal"
            result.refusal_category = getattr(details, "category", None)
            result.provider = "claude"
            return
        if message.stop_reason == "model_context_window_exceeded":
            raise LLMRequestError(f"input too large for {model}")
        done = ("end_turn", "stop_sequence") + (("tool_use", "pause_turn") if tools else ())
        if message.stop_reason not in done:
            result.errors.append(f"unexpected stop_reason {message.stop_reason}")
            return
        if tools:
            result.content = list(message.content or [])
        text = _text_of(message)
        parsed = None
        if output is not None:
            try:
                parsed = output.model_validate_json(text)
            except Exception as e:  # noqa: BLE001  (pydantic ValidationError / JSON error)
                raise LLMSchemaError(f"{model} reply failed {output.__name__} validation: {e}") from e
        result.text, result.parsed = text, parsed
        result.provider = "claude"
        return


# ── Groq (primary in rollback mode, otherwise the fallback) ─────────────────────────────────────
def _text_only(user) -> str | None:
    if isinstance(user, str):
        return user
    if all(isinstance(b, dict) and b.get("type") == "text" for b in user):
        return "\n\n".join(b["text"] for b in user)
    return None  # documents or images: Groq can't read them


def _extract_json(raw: str) -> str:
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    return match.group() if match else raw


def _ask_groq(result: LLMCallResult, system, user, *, output, max_tokens, deadline, as_fallback, history=None) -> None:
    text_user = _text_only(user)
    if text_user is None:
        result.errors.append("groq: request has documents or images; not sent")
        result.failure_kind = result.failure_kind or "unavailable"
        return
    if _remaining(deadline) < MIN_GROQ_S:
        result.failure_kind = "deadline"
        return
    sys_prompt = system
    if output is not None:
        import anthropic

        schema = json.dumps(anthropic.transform_schema(output))
        sys_prompt = f"{system}\n\nReply with one JSON object that matches this JSON Schema exactly:\n{schema}"
    kwargs = {
        "messages": [{"role": "system", "content": sys_prompt}]
                    + [{"role": role, "content": text} for role, text in (history or [])]
                    + [{"role": "user", "content": text_user}],
        "temperature": config.llm_temperature,
        "max_tokens": min(max_tokens or config.llm_max_tokens, config.llm_max_tokens * 2),
    }
    if output is not None:
        kwargs["response_format"] = {"type": "json_object"}

    attempts = [("groq", llm_client._client, llm_client._model)]
    if not as_fallback and getattr(llm_client, "_second_model", None):
        attempts.append(("groq", llm_client._client, llm_client._second_model))      # its limits are counted separately
    if not as_fallback and llm_client._fallback_client is not None:
        attempts.append(("ollama", llm_client._fallback_client, llm_client._fallback_model))  # today's rule
    for provider, client, model in attempts:
        if _remaining(deadline) < MIN_GROQ_S:
            result.failure_kind = "deadline"
            return
        result.attempts += 1
        remaining = _remaining(deadline)
        try:
            with _lane("groq" if provider == "groq" else None, deadline):
                response = _within(lambda: client.with_options(timeout=remaining, max_retries=0).chat.completions.create(
                    model=model, **kwargs), remaining, f"{provider} {model}")
        except QueueTimeout as e:   # parallel runner only: the Groq lane stayed full until the deadline
            result.errors.append(f"queue: {e}")
            result.failure_kind = "queue_timeout"
            return
        except RateLimitError as e:
            result.errors.append(f"{provider} 429: {e}")
            continue
        except Exception as e:  # noqa: BLE001
            result.errors.append(f"{provider}: {e}")
            if provider == "groq" and not as_fallback:
                continue  # rollback mode keeps today's Groq -> Ollama order on failure
            break
        text = response.choices[0].message.content or ""
        usage = getattr(response, "usage", None)
        result.input_tokens += getattr(usage, "prompt_tokens", 0) or 0
        result.output_tokens += getattr(usage, "completion_tokens", 0) or 0
        result.provider, result.model = provider, model
        result.used_fallback = as_fallback or provider == "ollama"
        result.stop_reason = response.choices[0].finish_reason
        result.failure_kind = None
        result.text = text
        if output is not None:
            try:
                result.parsed = output.model_validate_json(_extract_json(text))
            except Exception as e:  # noqa: BLE001
                result.errors.append(f"{provider} schema: {e}")
                result.parsed = None
                result.failure_kind = "fallback_schema"
        return
    result.failure_kind = result.failure_kind or "unavailable"


# ── extract_json(): the drop-in for chat_json() at migrated extraction sites ────────────────────────
def extract_json(system: str, user: str, output: type, *, legacy_max_tokens: int | None = None,
                 tier: str = "fast", effort: str = "low", max_tokens: int = 8_000,
                 timeout_s: float | None = None) -> dict:
    """An extraction call that returns a dict, like `llm_client.chat_json`, routed by config.llm_primary.

    - "groq" (rollback): exactly `llm_client.chat_json(system, user, max_tokens=legacy_max_tokens)`.
    - "claude": `ask()` with the reply constrained to `output` (a pydantic model), returned as a dict.
      A Groq fallback answer is returned as its parsed JSON (validated against `output` when it fits,
      otherwise as Groq wrote it, which is what chat_json returned before).
      `llm_client.last_used_fallback` and `last_token_count` are set for this thread, so callers that
      already discard or re-check fallback answers keep doing so unchanged.

    Raises (as chat_json did) when there is no usable answer: refusal, deadline, all providers down,
    or a fallback reply that isn't JSON."""
    if config.llm_primary != "claude":
        return llm_client.chat_json(system, user, max_tokens=legacy_max_tokens)
    r = ask(system, user, tier=tier, output=output, effort=effort, max_tokens=max_tokens, timeout_s=timeout_s)
    llm_client.last_used_fallback = r.used_fallback
    llm_client.last_token_count = (r.input_tokens + r.output_tokens) or None
    if r.parsed is not None:
        return r.parsed.model_dump()
    if r.provider in ("groq", "ollama") and r.text:
        try:
            return json.loads(_extract_json(r.text))
        except ValueError as e:
            raise ValueError(f"fallback answer was not JSON: {r.text[:200]}") from e
    raise RuntimeError(f"no usable answer ({r.failure_kind or 'unavailable'}"
                       f"{', ' + r.refusal_category if r.refusal_category else ''})")
