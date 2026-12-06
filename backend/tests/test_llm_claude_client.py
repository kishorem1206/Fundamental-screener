"""app/llm/client.py::ask with fake Anthropic and Groq clients and a fake clock: every row of the failure
policy, deadlines, streaming discard, tier -> model, schema validation, thread-local flags, cost maths.
No network, no real sleeping."""
from __future__ import annotations

import threading
from types import SimpleNamespace

import anthropic
import httpx2
import pytest
from openai import RateLimitError as GroqRateLimitError
from pydantic import BaseModel

from app.llm import client as llm
from app.llm import pricing


class Brands(BaseModel):
    brands: list[str]


# ── fakes ───────────────────────────────────────────────────────────────────────────────────────
class Clock:
    def __init__(self):
        self.t = 1000.0
        self.sleeps: list[float] = []

    def now(self) -> float:
        return self.t

    def sleep(self, s: float) -> None:
        self.sleeps.append(s)
        self.t += s


def message(text='{"brands": ["Dove"]}', stop="end_turn", model="claude-haiku-5-5", inp=1000, out=200,
            read=0, write=0, category=None, extra=()):
    return SimpleNamespace(
        content=[SimpleNamespace(type="text", text=text), *extra], stop_reason=stop,
        stop_details=SimpleNamespace(category=category) if stop == "refusal" else None, model=model,
        usage=SimpleNamespace(input_tokens=inp, output_tokens=out, cache_read_input_tokens=read,
                              cache_creation_input_tokens=write, cache_creation=None),
        _request_id="req_test", id="msg_test")


_REQ = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")


def status_error(cls, status, body=None, headers=None):
    return cls("boom", response=httpx2.Response(status, request=_REQ, headers=headers or {}), body=body)


class Advance:
    """A scripted step that moves the clock forward before its outcome (a slow failing call)."""

    def __init__(self, seconds, outcome):
        self.seconds, self.outcome = seconds, outcome


class FakeMessages:
    def __init__(self, script, clock):
        self.script, self.clock, self.calls = script, clock, []

    def _next(self):
        item = self.script.pop(0)
        if isinstance(item, Advance):
            self.clock.t += item.seconds
            item = item.outcome
        if isinstance(item, BaseException):
            raise item
        return item

    def create(self, **kw):
        self.calls.append(("create", kw))
        return self._next()

    def stream(self, **kw):
        self.calls.append(("stream", kw))
        outer = self

        class _Stream:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def get_final_message(self):
                return outer._next()

        return _Stream()


class FakeAnthropic:
    def __init__(self, script, clock):
        self.messages = FakeMessages(script, clock)
        self.beta = SimpleNamespace(messages=self.messages)


class FakeOpenAI:
    def __init__(self, outcomes):
        self.outcomes, self.calls = list(outcomes), []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def with_options(self, **kw):
        return self

    def _create(self, **kw):
        self.calls.append(kw)
        item = self.outcomes.pop(0)
        if isinstance(item, BaseException):
            raise item
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=item), finish_reason="stop")],
                               usage=SimpleNamespace(prompt_tokens=50, completion_tokens=10))


def groq_429():
    import httpx

    req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    return GroqRateLimitError("rate limited", response=httpx.Response(429, request=req), body=None)


@pytest.fixture()
def env(monkeypatch):
    clock = Clock()
    script: list = []
    fake = FakeAnthropic(script, clock)
    groq = FakeOpenAI([])
    ollama = FakeOpenAI([])
    monkeypatch.setattr(llm, "_now", clock.now)
    monkeypatch.setattr(llm, "_sleep", clock.sleep)
    monkeypatch.setattr(llm, "_anthropic_client", fake)
    monkeypatch.setattr(llm.config, "llm_primary", "claude")
    monkeypatch.setattr(llm.llm_client, "_client", groq)
    monkeypatch.setattr(llm.llm_client, "_fallback_client", ollama)
    monkeypatch.setattr(llm.random, "uniform", lambda a, b: 0.0)
    return SimpleNamespace(clock=clock, script=script, claude=fake.messages, groq=groq, ollama=ollama)


# ── routing and request shape ───────────────────────────────────────────────────────────────────
def test_fast_tier_uses_haiku_with_schema_and_low_effort(env):
    env.script.append(message())
    r = llm.ask("sys", "text", tier="fast", output=Brands)
    assert r.ok and r.provider == "claude" and r.model == "claude-haiku-5-5"
    assert r.parsed == Brands(brands=["Dove"]) and not r.used_fallback
    kind, kw = env.claude.calls[0]
    assert kind == "create" and kw["model"] == "claude-haiku-5-5"
    assert kw["output_config"]["effort"] == "low"
    assert kw["output_config"]["format"]["type"] == "json_schema"
    assert "betas" not in kw and "fallbacks" not in kw and "temperature" not in kw and "thinking" not in kw
    assert kw["system"] == "sys" and kw["messages"] == [{"role": "user", "content": [{"type": "text", "text": "text"}]}]
    assert env.groq.calls == []


def test_reasoning_tier_streams_opus_with_server_fallback(env):
    env.script.append(message(text="analysis", model="claude-opus-5-5"))
    r = llm.ask("sys", "text", tier="reasoning")
    assert r.ok and r.text == "analysis" and r.model == "claude-opus-5-5"
    kind, kw = env.claude.calls[0]
    assert kind == "stream" and kw["model"] == "claude-opus-5-5"
    assert kw["betas"] == ["server-side-fallback-2026-07-01"] and kw["fallbacks"] == "default"
    assert kw["output_config"] == {"effort": "medium"}


def test_large_max_tokens_streams_even_on_fast_tier(env):
    env.script.append(message())
    llm.ask("sys", "text", tier="fast", max_tokens=20_000)
    assert env.claude.calls[0][0] == "stream"


def test_cache_system_marks_the_system_prompt(env):
    env.script.append(message())
    llm.ask("sys", "text", cache_system=True)
    assert env.claude.calls[0][1]["system"] == [{"type": "text", "text": "sys", "cache_control": {"type": "ephemeral"}}]


def test_document_blocks_pass_through(env):
    blocks = [{"type": "document", "source": {"type": "base64", "media_type": "application/pdf", "data": "AA=="}},
              {"type": "text", "text": "extract"}]
    env.script.append(message())
    llm.ask("sys", blocks)
    assert env.claude.calls[0][1]["messages"][0]["content"] == blocks


# ── 429 ─────────────────────────────────────────────────────────────────────────────────────────
def test_rate_limit_waits_retry_after_then_succeeds(env):
    env.script += [status_error(anthropic.RateLimitError, 429, headers={"retry-after": "7"}), message()]
    r = llm.ask("sys", "text", output=Brands)
    assert r.ok and r.attempts == 2 and env.clock.sleeps == [7.0]


def test_rate_limit_three_times_falls_back_to_groq(env):
    env.script += [status_error(anthropic.RateLimitError, 429)] * 3
    env.groq.outcomes.append('{"brands": ["Lux"]}')
    r = llm.ask("sys", "text", output=Brands)
    assert r.ok and r.provider == "groq" and r.used_fallback and r.parsed == Brands(brands=["Lux"])
    assert len(env.claude.calls) == 3 and len(env.clock.sleeps) == 2
    assert all(s <= llm.BACKOFF_CAP_S for s in env.clock.sleeps)
    assert "JSON Schema" in env.groq.calls[0]["messages"][0]["content"]
    assert env.groq.calls[0]["response_format"] == {"type": "json_object"}


def test_spend_cap_goes_straight_to_groq(env):
    body = {"type": "error", "error": {"type": "rate_limit_error", "details": {"error_code": "enforced_spend_limit_reached"}}}
    env.script.append(status_error(anthropic.RateLimitError, 429, body=body))
    env.groq.outcomes.append('{"brands": []}')
    r = llm.ask("sys", "text", output=Brands)
    assert r.provider == "groq" and r.used_fallback and len(env.claude.calls) == 1 and env.clock.sleeps == []


# ── connection, 529, 5xx, mid-stream errors ─────────────────────────────────────────────────────
def test_connection_errors_retry_twice_then_groq(env):
    env.script += [anthropic.APIConnectionError(request=_REQ), anthropic.APITimeoutError(request=_REQ),
                   anthropic.APIConnectionError(request=_REQ)]
    env.groq.outcomes.append("plain answer")
    r = llm.ask("sys", "text")
    assert r.provider == "groq" and r.text == "plain answer" and len(env.claude.calls) == 3


def test_connection_error_then_success(env):
    env.script += [anthropic.APIConnectionError(request=_REQ), message(text="ok")]
    r = llm.ask("sys", "text")
    assert r.ok and r.provider == "claude" and r.text == "ok" and r.attempts == 2


@pytest.mark.parametrize("err", [
    lambda: status_error(anthropic.OverloadedError, 529),
    lambda: status_error(anthropic.InternalServerError, 500),
    lambda: status_error(anthropic.APIStatusError, 200, body={"type": "error", "error": {"type": "overloaded_error"}}),
])
def test_overload_and_server_errors_retry_then_groq(env, err):
    env.script += [err(), err(), err()]
    env.groq.outcomes.append("from groq")
    r = llm.ask("sys", "text")
    assert r.provider == "groq" and len(env.claude.calls) == 3


# ── request faults are raised, never hidden by a fallback ───────────────────────────────────────
@pytest.mark.parametrize("cls, status", [(anthropic.BadRequestError, 400), (anthropic.AuthenticationError, 401),
                                         (anthropic.NotFoundError, 404), (anthropic.RequestTooLargeError, 413)])
def test_request_errors_raise_without_fallback(env, cls, status):
    env.script.append(status_error(cls, status, body={"type": "error", "error": {"type": "invalid_request_error"}}))
    with pytest.raises(llm.LLMRequestError):
        llm.ask("sys", "text")
    assert env.groq.calls == []


def test_context_window_exceeded_raises(env):
    env.script.append(message(stop="model_context_window_exceeded"))
    with pytest.raises(llm.LLMRequestError):
        llm.ask("sys", "text")


# ── max_tokens ──────────────────────────────────────────────────────────────────────────────────
def test_truncated_reply_is_discarded_and_retried_with_double_budget(env):
    env.script += [message(text='{"brands": ["Do', stop="max_tokens", model="claude-opus-5-5"),
                   message(text='{"brands": ["Dove"]}', model="claude-opus-5-5")]
    r = llm.ask("sys", "text", tier="reasoning", output=Brands, max_tokens=10_000)
    assert r.ok and r.parsed == Brands(brands=["Dove"]) and r.text == '{"brands": ["Dove"]}'
    assert [kw["max_tokens"] for _, kw in env.claude.calls] == [10_000, 20_000]
    assert r.input_tokens == 2000  # both attempts are billed and counted


def test_truncated_twice_raises(env):
    env.script += [message(stop="max_tokens"), message(stop="max_tokens")]
    with pytest.raises(llm.LLMTruncatedError):
        llm.ask("sys", "text")
    assert env.groq.calls == []


# ── refusals ────────────────────────────────────────────────────────────────────────────────────
def test_opus_refusal_after_server_fallback_is_kept(env):
    env.script.append(message(text="", stop="refusal", model="claude-opus-5-5", category="cyber"))
    r = llm.ask("sys", "text", tier="reasoning")
    assert not r.ok and r.failure_kind == "refusal" and r.refusal_category == "cyber"
    assert r.text is None and env.groq.calls == []


def test_haiku_refusal_is_kept(env):
    env.script.append(message(text="", stop="refusal", category=None))
    r = llm.ask("sys", "text")
    assert r.failure_kind == "refusal" and env.groq.calls == [] and len(env.claude.calls) == 1


def test_server_side_fallback_answer_is_flagged(env):
    env.script.append(message(text="answer", model="claude-opus-5",
                              extra=(SimpleNamespace(type="fallback"),)))
    r = llm.ask("sys", "text", tier="reasoning")
    assert r.ok and r.server_fallback and r.model == "claude-opus-5" and not r.used_fallback
    assert r.cost_usd is None  # no verified price for that model: not guessed


# ── schema ──────────────────────────────────────────────────────────────────────────────────────
def test_claude_schema_failure_raises(env):
    env.script.append(message(text='{"wrong": 1}'))
    with pytest.raises(llm.LLMSchemaError):
        llm.ask("sys", "text", output=Brands)


def test_groq_schema_failure_is_reported_not_raised(env):
    env.script += [status_error(anthropic.RateLimitError, 429)] * 3
    env.groq.outcomes.append("not json at all")
    r = llm.ask("sys", "text", output=Brands)
    assert r.failure_kind == "fallback_schema" and r.parsed is None and r.provider == "groq"


# ── deadlines ───────────────────────────────────────────────────────────────────────────────────
def test_no_attempt_when_deadline_already_too_close(env):
    r = llm.ask("sys", "text", deadline=env.clock.t + 2)
    assert r.failure_kind == "deadline" and env.claude.calls == [] and env.groq.calls == []


def test_no_groq_fallback_once_the_budget_is_spent(env):
    # each failing call takes 40 s of a 100 s budget (plus 2 s and 4 s backoffs); after the third
    # attempt the budget is gone, so the Groq fallback is not started
    env.script += [Advance(40, anthropic.APIConnectionError(request=_REQ))] * 3
    r = llm.ask("sys", "text", deadline=env.clock.t + 100)
    assert r.failure_kind == "deadline" and env.groq.calls == []
    assert len(env.claude.calls) == 3 and env.clock.sleeps == [2.0, 4.0]
    # each attempt was given only the time that was left
    assert [kw["timeout"] for _, kw in env.claude.calls] == [100.0, 58.0, 14.0]


def test_backoff_that_would_overrun_the_deadline_is_skipped(env):
    env.script.append(status_error(anthropic.RateLimitError, 429, headers={"retry-after": "50"}))
    env.groq.outcomes.append("groq answer")
    r = llm.ask("sys", "text", deadline=env.clock.t + 30)
    assert env.clock.sleeps == []  # 50 s wait doesn't fit in 30 s
    assert r.provider == "groq" and len(env.claude.calls) == 1


def test_deadline_exhausted_by_slow_failures_stops_everything(env):
    env.script += [Advance(27, anthropic.APIConnectionError(request=_REQ))]
    r = llm.ask("sys", "text", deadline=env.clock.t + 30)
    assert r.failure_kind == "deadline" and env.groq.calls == []
    assert len(env.claude.calls) == 1


# ── rollback mode: llm_primary=groq ─────────────────────────────────────────────────────────────
def test_groq_mode_never_touches_claude(env, monkeypatch):
    monkeypatch.setattr(llm.config, "llm_primary", "groq")
    env.groq.outcomes.append('{"brands": ["Rin"]}')
    r = llm.ask("sys", "text", tier="reasoning", output=Brands)
    assert r.ok and r.provider == "groq" and not r.used_fallback and env.claude.calls == []


def test_groq_mode_keeps_todays_ollama_fallback_on_429(env, monkeypatch):
    monkeypatch.setattr(llm.config, "llm_primary", "groq")
    env.groq.outcomes.append(groq_429())
    env.ollama.outcomes.append("from ollama")
    r = llm.ask("sys", "text")
    assert r.provider == "ollama" and r.used_fallback and r.text == "from ollama"


def test_groq_cannot_take_documents(env, monkeypatch):
    monkeypatch.setattr(llm.config, "llm_primary", "groq")
    r = llm.ask("sys", [{"type": "document", "source": {}}])
    assert r.failure_kind == "unavailable" and env.groq.calls == []


# ── observers, flags, cost ──────────────────────────────────────────────────────────────────────
def test_observers_see_every_call_and_their_errors_are_ignored(env, monkeypatch):
    seen = []
    monkeypatch.setattr(llm, "call_observers", [lambda r: seen.append(r.model), lambda r: 1 / 0])
    env.script.append(message())
    assert llm.ask("sys", "text").ok
    assert seen == ["claude-haiku-5-5"]


def test_chat_flags_are_per_thread():
    client = llm.llm_client
    client.last_used_fallback, client.last_token_count = True, 99
    seen = {}

    def other():
        seen["flag"], seen["tokens"] = client.last_used_fallback, client.last_token_count
        client.last_used_fallback = True

    t = threading.Thread(target=other)
    t.start()
    t.join()
    assert seen == {"flag": False, "tokens": None}
    assert client.last_used_fallback is True and client.last_token_count == 99
    client.last_used_fallback, client.last_token_count = False, None


def test_haiku_cost_uses_the_tier_of_the_whole_prompt():
    low = pricing.cost_usd("claude-haiku-5-5", input_tokens=50_000, output_tokens=1_000)
    assert low == pytest.approx((50_000 * 0.10 + 1_000 * 0.50) / 1e6)
    # 60K input + 50K cache read = 110K prompt: every token at the high tier, output included
    high = pricing.cost_usd("claude-haiku-5-5", input_tokens=60_000, output_tokens=1_000, cache_read_tokens=50_000)
    assert high == pytest.approx((60_000 * 0.50 + 1_000 * 2.50 + 50_000 * 0.05) / 1e6)


def test_opus_cost_with_cache_writes_and_reads():
    c = pricing.cost_usd("claude-opus-5-5", input_tokens=10_000, output_tokens=2_000, cache_write_5m_tokens=4_000,
                         cache_write_1h_tokens=1_000, cache_read_tokens=20_000)
    assert c == pytest.approx((10_000 * 4 + 2_000 * 20 + 4_000 * 5 + 1_000 * 8 + 20_000 * 0.20) / 1e6)
    assert pricing.cost_usd("some-other-model", input_tokens=1, output_tokens=1) is None


def test_result_cost_is_recorded(env):
    env.script.append(message(inp=2_000, out=500, read=1_000))
    r = llm.ask("sys", "text")
    assert r.cost_usd == pytest.approx((2_000 * 0.10 + 500 * 0.50 + 1_000 * 0.01) / 1e6)
    assert r.request_id == "req_test" and r.cache_read_tokens == 1_000


def test_history_goes_before_the_user_turn_on_both_providers(env):
    env.script.append(message(text="reply"))
    llm.ask("sys", "now?", history=[("user", "hi"), ("assistant", "hello")])
    assert env.claude.calls[0][1]["messages"] == [
        {"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"},
        {"role": "user", "content": [{"type": "text", "text": "now?"}]}]
    env.script += [status_error(anthropic.RateLimitError, 429)] * 3
    env.groq.outcomes.append("groq reply")
    llm.ask("sys", "now?", history=[("user", "hi"), ("assistant", "hello")])
    assert [m["role"] for m in env.groq.calls[0]["messages"]] == ["system", "user", "assistant", "user"]


def test_a_request_that_never_answers_is_abandoned_at_its_deadline(monkeypatch):
    """The SDK timeout is per socket read; a kept-alive connection with no answer must not hang the caller."""
    import threading
    import time as real_time

    release = threading.Event()

    def never_answers(params, *, stream, timeout):
        release.wait(30)
        return message()

    monkeypatch.setattr(llm, "_send_now", never_answers)
    monkeypatch.setattr(llm.config, "llm_primary", "claude")
    monkeypatch.setattr(llm, "_ask_groq", lambda result, *a, **k: setattr(result, "failure_kind", result.failure_kind or "unavailable"))
    started = real_time.monotonic()
    r = llm.ask("sys", "text", timeout_s=7.0)
    elapsed = real_time.monotonic() - started
    release.set()
    assert elapsed < 12 and not r.ok
    assert any("no response within" in e for e in r.errors)


# ── ask_turn(): one step of a tool loop (assistant, plan 1f) ─────────────────────────────────────
_TOOL = {"name": "open_page", "description": "d", "strict": True,
         "input_schema": {"type": "object", "properties": {"page": {"type": "string"}}, "additionalProperties": False}}


def _tool_use(name="open_page", input=None, id="tu_1"):
    return SimpleNamespace(type="tool_use", name=name, input=input or {"page": "macro"}, id=id)


def test_ask_turn_returns_tool_use_blocks_unchanged_and_sends_tools_unstreamed(env):
    block = _tool_use()
    env.script.append(message(text="", stop="tool_use", model="claude-opus-5-5", extra=(block,)))
    msgs = [{"role": "user", "content": "open macro"}]
    r = llm.ask_turn("sys", msgs, [_TOOL], effort="low")
    assert r.ok and r.stop_reason == "tool_use" and r.content[-1] is block and r.provider == "claude"
    kind, kw = env.claude.calls[0]
    assert kind == "create" and kw["tools"] == [_TOOL] and kw["messages"] is msgs and kw["model"] == "claude-opus-5-5"
    assert kw["output_config"] == {"effort": "low"} and env.groq.calls == []


def test_ask_turn_never_falls_back_to_groq(env):
    env.script.extend([status_error(anthropic.InternalServerError, 500)] * 3)
    r = llm.ask_turn("sys", [{"role": "user", "content": "x"}], [_TOOL])
    assert not r.ok and r.provider == "" and r.failure_kind == "unavailable" and env.groq.calls == []


def test_ask_turn_discards_a_truncated_tool_call_and_retries_with_more_room(env):
    env.script.extend([message(text="", stop="max_tokens", extra=(_tool_use(input={"pa": "m"}),)),
                       message(text="", stop="tool_use", extra=(_tool_use(),))])
    r = llm.ask_turn("sys", [{"role": "user", "content": "x"}], [_TOOL], max_tokens=8_000)
    assert r.ok and r.content[-1].input == {"page": "macro"}
    assert [kw["max_tokens"] for _, kw in env.claude.calls] == [8_000, 16_000]


def test_ask_turn_keeps_a_refusal_without_its_tool_calls(env):
    env.script.append(message(text="", stop="refusal", category="cyber", extra=(_tool_use(),)))
    r = llm.ask_turn("sys", [{"role": "user", "content": "x"}], [_TOOL])
    assert r.failure_kind == "refusal" and r.content is None
