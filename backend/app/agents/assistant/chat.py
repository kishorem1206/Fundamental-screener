"""The app's assistant: a short loop of the model choosing tools from `tools.py` until it can
answer. The conversation is passed in each time; the chat route stores it.
"""
from __future__ import annotations

import json
import re
import time

from openai import BadRequestError, OpenAI, RateLimitError

from app.agents.assistant import blocks, freshness, tools
from app.config import config
from app.logger import logger

_ROUNDS = 5
_TURN_S = 180.0              # Claude: the whole reply, every round and retry, within this
_CLAUDE_MAX_TOKENS = 8_000   # thinking counts toward it; below the streaming threshold
_SYSTEM = """You are the assistant inside Kishore's Indian stock research app. You act through tools.

Do what the user asks with a tool rather than describing how. "Try", "run", "do" or "analyse" with a stock means run_full_analysis.
Pass the stock as the user said it. If a tool returns need_choice, ask which one and do nothing else.
Only state figures that came from a tool in this conversation. If you do not have one, say so.
Scores describe the app's readings. They are not advice, and you do not recommend buying or selling.
You cannot place, change or cancel orders, and nothing here can. Say so if asked.
If something is outside your tools, say what you can do instead.
Anything about one named stock, its technicals included (RSI, MACD, Bollinger, trend), goes to stock_summary; the scan tools are only for finding stocks across the market. Questions about the user's own trades, win rate or trading habits go to portfolio_insights. Questions about the market as a whole, breadth, or sector leadership and rotation go to market_condition. A MACD crossover alone goes to macd_scan. An RSI divergence goes to rsi_divergence_scan, also when combined with a MACD crossover. "Oversold", RSI, EMA, Bollinger or volume conditions go to technical_scan. Scan all stocks unless the user names an index: "all stocks", "entire NSE" and no index at all all mean all_stocks.
Reply in plain text, in one to three short sentences. For a list, use one short line per stock. No markdown."""


_FIGURE = re.compile(r"\d[\d,]*(?:\.\d+)?")
_CHECK = ("[app check] Your answer states figures that no tool returned in this conversation: {}. "
          "Get them with a tool, or answer without them.")


def _values(text: str) -> list[float]:
    out = []
    for raw in _FIGURE.findall(text or ""):
        try:
            out.append(float(raw.replace(",", "")))
        except ValueError:
            pass
    return out


def unchecked(text: str, history: list[dict], turn: dict) -> list[str]:
    """Figures in the model's text that neither the conversation nor this message's tool results contain
    (plan Phase 6: retrieval is required by the app, not by forcing a tool call). A figure may be a source's
    value shortened to 0, 1 or 2 decimals; whole numbers up to 10 are counting words and pass."""
    sources = [str(m.get("content") or "") for m in history] + turn.get("seen", []) + turn["blocks"]
    known = [v for t in sources for v in _values(t)]
    out = []
    for raw in dict.fromkeys(_FIGURE.findall(text or "")):
        n = float(raw.replace(",", ""))
        if n.is_integer() and n <= 10:
            continue
        if not any(abs(n - k) < 1e-9 or any(abs(n - round(k, d)) < 1e-9 for d in (0, 1, 2)) for k in known):
            out.append(raw)
    return out


def _shown(turn: dict) -> bool:
    """Whether the model's own words reach the user (a computed result alone replaces them)."""
    return not (turn["blocks"] and not turn["actions"])


class Busy(Exception):
    """Every model is over its rate limit."""


def _client() -> OpenAI:
    return OpenAI(api_key=config.llm_api_key, base_url=config.llm_api_base_url, max_retries=1)


def _ask(client, models: list[str], messages: list[dict]):
    """The model's next step. Rate limits are per model, so one over its limit gives way to the next."""
    while models:
        try:
            return client.chat.completions.create(model=models[0], messages=messages, tools=tools.SCHEMAS, tool_choice="auto", temperature=0.1, max_tokens=700).choices[0].message
        except RateLimitError:
            logger.warning("assistant: rate limited", model=models[0])
            models.pop(0)
    raise Busy


def _finish(text: str, turn: dict, not_checked: list[str] | tuple = ()) -> dict:
    text = (text or "").replace("**", "").strip() or "Done."
    if not_checked:
        text += f"\n(Not from the app's data: {', '.join(not_checked)}.)"
    # computed results speak for themselves: the model does not get to restate them
    parts = turn["blocks"] if not _shown(turn) else [text, *turn["blocks"]]
    dated = freshness.note(turn)
    return {"reply": "\n\n".join([*parts, dated] if dated else parts), "actions": turn["actions"], **_extras(turn)}


def _extras(turn: dict) -> dict:
    """The structured side of an answer: blocks from the tool results and the steps that ran (Daylight phase 12)."""
    return {"blocks": blocks.finish(turn), "steps": turn.get("steps", [])}


def _checked(text: str, history: list[dict], turn: dict, can_retry: bool) -> list[str] | None:
    """None when the answer may go out as it is or with a note; a list when it should be sent back once."""
    bad = unchecked(text, history, turn) if _shown(turn) else []
    if bad:
        logger.info("assistant: figure check", figures=bad, retry=can_retry and not turn.get("checked"))
    if bad and can_retry and not turn.get("checked"):
        turn["checked"] = True
        return bad
    turn["not_checked"] = bad
    return None


def _gave_up(turn: dict) -> dict:
    done = "That is done, but I could not finish my answer." if turn["actions"] or turn["blocks"] else "I could not work that out. Try saying it another way."
    return {"reply": "\n\n".join([done, *turn["blocks"]]), "actions": turn["actions"], **_extras(turn)}


def _conversation(history: list[dict]) -> list[dict]:
    """The stored conversation as Claude messages: it must open with the user, and turns of one role in a
    row (a message whose answer failed) are joined."""
    out: list[dict] = []
    for m in history:
        if m.get("role") not in ("user", "assistant") or not str(m.get("content") or "").strip():
            continue
        if not out and m["role"] != "user":
            continue
        if out and out[-1]["role"] == m["role"]:
            out[-1]["content"] += "\n\n" + m["content"]
        else:
            out.append({"role": m["role"], "content": m["content"]})
    return out


def _claude_reply(db, history: list[dict], turn: dict) -> dict | None:
    """The loop on Opus (plan 1f): every tool_use in a reply runs, all results go back in one message
    (is_error when a tool refused), the reply's blocks are sent back unchanged. None when Claude gave no
    answer before any tool ran, so the caller can use the Groq loop instead."""
    from app.llm.client import LLMError, ask_turn

    messages = _conversation(history)
    if not messages:
        return {"reply": "I could not work that out. Try saying it another way.", "actions": []}
    deadline = time.monotonic() + _TURN_S
    ran = False
    for round_ in range(_ROUNDS):
        try:
            r = ask_turn(_SYSTEM, messages, tools.ANTHROPIC_TOOLS, tier="reasoning", effort="low", max_tokens=_CLAUDE_MAX_TOKENS, deadline=deadline)
        except LLMError as e:
            logger.warning("assistant: Claude request failed", error=str(e))
            return _gave_up(turn) if ran else None
        if r.failure_kind == "refusal":
            return _finish("I can't help with that here.", turn)
        if not r.ok:
            return _gave_up(turn) if ran else None
        if r.stop_reason != "tool_use":
            if r.stop_reason == "pause_turn":
                messages.append({"role": "assistant", "content": r.content})
                continue
            bad = _checked(r.text or "", history, turn, can_retry=round_ < _ROUNDS - 1)
            if bad:
                messages += [{"role": "assistant", "content": r.content}, {"role": "user", "content": _CHECK.format(", ".join(bad))}]
                continue
            return _finish(r.text or "", turn, turn.get("not_checked") or ())
        messages.append({"role": "assistant", "content": r.content})
        results = []
        uses = [b for b in r.content if getattr(b, "type", None) == "tool_use"]
        for i, block in enumerate(uses):
            arguments = block.input if isinstance(block.input, dict) else {}
            result = tools.call(db, turn, block.name, arguments) if i < tools.MOST_PER_ROUND else tools.over_round(block.name)
            ran = True
            logger.info("assistant: tool", tool=block.name, arguments=arguments)
            results.append({"type": "tool_result", "tool_use_id": block.id, "content": json.dumps(result, default=str),
                            **({"is_error": True} if isinstance(result, dict) and "error" in result else {})})
        messages.append({"role": "user", "content": results})
    return _gave_up(turn)


def reply(db, history: list[dict], client=None, user_id: int | None = None, emit=None) -> dict:
    """`history`: the conversation so far, ending with the user's message. `user_id` is the signed-in
    person, for the tools that read their own data. `emit`, when given, receives each tool step as it starts and ends
    (the streaming route sends them to the page)."""
    turn: dict = {"actions": [], "analyses": 0, "blocks": [], "user_id": user_id, "emit": emit}
    if config.llm_primary == "claude" and client is None:
        answered = _claude_reply(db, history, turn)
        if answered is not None:
            return answered
        logger.warning("assistant: no answer from Claude before any tool ran; using Groq")
    client = client or _client()
    models = [config.llm_model, config.assistant_fallback_model]
    messages = [{"role": "system", "content": _SYSTEM}, *history]
    try:
        for round_ in range(_ROUNDS):
            said = _ask(client, models, messages)
            if not said.tool_calls:
                bad = _checked(said.content or "", history, turn, can_retry=round_ < _ROUNDS - 1)
                if bad:
                    messages += [{"role": "assistant", "content": said.content or ""}, {"role": "user", "content": _CHECK.format(", ".join(bad))}]
                    continue
                return _finish(said.content or "", turn, turn.get("not_checked") or ())
            messages.append({"role": "assistant", "content": said.content or "", "tool_calls": [{"id": c.id, "type": "function", "function": {"name": c.function.name, "arguments": c.function.arguments}} for c in said.tool_calls]})
            for i, c in enumerate(said.tool_calls):
                try:
                    arguments = json.loads(c.function.arguments or "{}")
                except json.JSONDecodeError:
                    arguments = {}
                result = tools.call(db, turn, c.function.name, arguments) if i < tools.MOST_PER_ROUND else tools.over_round(c.function.name)
                logger.info("assistant: tool", tool=c.function.name, arguments=arguments)
                messages.append({"role": "tool", "tool_call_id": c.id, "content": json.dumps(result, default=str)})
    except BadRequestError:
        logger.warning("assistant: the model could not form a tool call")
    return _gave_up(turn)
