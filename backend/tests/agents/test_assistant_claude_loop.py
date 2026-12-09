"""The assistant's Claude loop (app/agents/assistant/chat.py::_claude_reply, plan 1f). Offline: ask_turn is faked."""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from app.agents.assistant import chat, tools
from app.llm import client as llm
from tests.agents.test_assistant import _Db, _Model, _says, _macd, _row


def _text(t):
    return SimpleNamespace(type="text", text=t)


def _use(tool, id="tu_1", **arguments):
    return SimpleNamespace(type="tool_use", name=tool, id=id, input=arguments)


def _answer(text):
    return llm.LLMCallResult(provider="claude", stop_reason="end_turn", text=text, content=[_text(text)])


def _calls(*blocks):
    return llm.LLMCallResult(provider="claude", stop_reason="tool_use", text="", content=list(blocks))


def _failed(kind="unavailable"):
    return llm.LLMCallResult(failure_kind=kind)


@pytest.fixture()
def claude(monkeypatch):
    """Scripted ask_turn; records the messages each step was sent (copied, since the loop appends)."""
    monkeypatch.setattr(chat.config, "llm_primary", "claude")
    seen = SimpleNamespace(script=[], sent=[], kw=[])

    def fake(system, messages, tool_list, **kw):
        seen.sent.append([dict(m) for m in messages])
        seen.kw.append({"tools": tool_list, **kw})
        item = seen.script.pop(0)
        if isinstance(item, BaseException):
            raise item
        return item

    monkeypatch.setattr(llm, "ask_turn", fake)
    monkeypatch.setattr(chat, "_client", lambda: (_ for _ in ()).throw(AssertionError("Groq must not be used")))
    return seen


def test_a_tool_runs_then_opus_answers(claude):
    claude.script += [_calls(_use("open_page", page="macro")), _answer("**Done**, opened it.")]
    out = chat.reply(_Db(), [{"role": "user", "content": "open macro"}])
    assert {k: out[k] for k in ("reply", "actions")} == {"reply": "Done, opened it.", "actions": [{"type": "page", "page": "macro", "label": "Market & Macro"}]}
    assert [s["tool"] for s in out["steps"]] == ["open_page"] and out["blocks"] == []   # phase 12: the steps that ran, no blocks for a page
    assert claude.kw[0]["tier"] == "reasoning" and claude.kw[0]["effort"] == "low" and claude.kw[0]["tools"] is tools.ANTHROPIC_TOOLS


def test_parallel_tool_calls_all_run_and_go_back_in_one_message(claude):
    first, second = _use("open_page", "a", page="macro"), _use("open_page", "b", page="secret")
    claude.script += [_calls(_text("Opening."), first, second), _answer("Opened one.")]
    chat.reply(_Db(), [{"role": "user", "content": "open two pages"}])
    sent = claude.sent[1]
    assert sent[-2] == {"role": "assistant", "content": [sent[-2]["content"][0], first, second]}   # reply blocks unchanged
    results = sent[-1]["content"]
    assert sent[-1]["role"] == "user" and [r["tool_use_id"] for r in results] == ["a", "b"]
    assert "is_error" not in results[0] and results[1]["is_error"] is True and "error" in json.loads(results[1]["content"])


def test_claude_failing_before_any_tool_hands_over_to_groq(claude, monkeypatch):
    claude.script.append(_failed())
    model = _Model(_says("Hello from Groq."))
    monkeypatch.setattr(chat, "_client", lambda: model)
    assert chat.reply(_Db(), [{"role": "user", "content": "hi"}])["reply"] == "Hello from Groq."


def test_claude_failing_after_a_tool_ran_does_not_repeat_it_on_groq(claude):
    claude.script += [_calls(_use("open_page", page="macro")), _failed()]
    out = chat.reply(_Db(), [{"role": "user", "content": "open macro"}])
    assert out["reply"].startswith("That is done, but I could not finish") and len(out["actions"]) == 1


def test_a_request_error_after_a_tool_ran_also_ends_without_groq(claude):
    claude.script += [_calls(_use("open_page", page="macro")), llm.LLMRequestError("bad tool schema")]
    assert "could not finish" in chat.reply(_Db(), [{"role": "user", "content": "x"}])["reply"]


def test_a_refusal_runs_no_tool(claude):
    claude.script.append(_failed("refusal"))
    out = chat.reply(_Db(), [{"role": "user", "content": "x"}])
    assert out["actions"] == [] and "can't help" in out["reply"]


def test_the_claude_loop_cannot_run_forever(claude):
    claude.script += [_calls(_use("find_stock", name="TCS")) for _ in range(9)]
    assert "could not" in chat.reply(_Db(), [{"role": "user", "content": "x"}])["reply"] and len(claude.sent) == chat._ROUNDS


def test_every_round_shares_one_deadline(claude):
    claude.script += [_calls(_use("find_stock", name="TCS")), _answer("ok")]
    chat.reply(_Db(), [{"role": "user", "content": "x"}])
    assert claude.kw[0]["deadline"] == claude.kw[1]["deadline"]


def test_opus_cannot_restate_a_computed_result(claude, monkeypatch):
    monkeypatch.setattr(tools.macd_service, "scan", _macd([_row("TRENT", 0)]))
    claude.script += [_calls(_use("macd_scan", crossover="BULLISH_BELOW_ZERO")), _answer("TRENT is the best stock!")]
    out = chat.reply(_Db(), [{"role": "user", "content": "scan"}])
    assert "best stock" not in out["reply"] and "TRENT" in out["reply"]


def test_the_conversation_opens_with_the_user_and_joins_repeated_turns():
    got = chat._conversation([{"role": "assistant", "content": "earlier"}, {"role": "user", "content": "a"},
                              {"role": "user", "content": "b"}, {"role": "assistant", "content": ""}, {"role": "assistant", "content": "c"}])
    assert got == [{"role": "user", "content": "a\n\nb"}, {"role": "assistant", "content": "c"}]


def test_claude_tools_are_the_same_closed_list_and_strict():
    assert [t["name"] for t in tools.ANTHROPIC_TOOLS] == [s["function"]["name"] for s in tools.SCHEMAS]
    for t in tools.ANTHROPIC_TOOLS:
        assert t["strict"] is True and t["input_schema"]["additionalProperties"] is False and t["input_schema"]["type"] == "object"


def test_groq_mode_never_touches_claude(monkeypatch):
    monkeypatch.setattr(chat.config, "llm_primary", "groq")
    monkeypatch.setattr(llm, "ask_turn", lambda *a, **k: (_ for _ in ()).throw(AssertionError("Claude used")))
    assert chat.reply(_Db(), [{"role": "user", "content": "hi"}], _Model(_says("Hello.")))["reply"] == "Hello."
