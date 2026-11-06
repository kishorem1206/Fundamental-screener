"""The app's assistant: a short loop of the model choosing tools from `tools.py` until it can
answer. The conversation is passed in each time; the chat route stores it.
"""
from __future__ import annotations

import json

from openai import BadRequestError, OpenAI, RateLimitError

from app.assistant import tools
from app.config import config
from app.logger import logger

_ROUNDS = 5
_SYSTEM = """You are the assistant inside Kishore's Indian stock research app. You act through tools.

Do what the user asks with a tool rather than describing how. "Try", "run", "do" or "analyse" with a stock means run_full_analysis.
Pass the stock as the user said it. If a tool returns need_choice, ask which one and do nothing else.
Only state figures that came from a tool in this conversation. If you do not have one, say so.
Scores describe the app's readings. They are not advice, and you do not recommend buying or selling.
You cannot place, change or cancel orders, and nothing here can. Say so if asked.
If something is outside your tools, say what you can do instead.
Questions about the user's own trades, win rate or trading habits go to portfolio_insights. Questions about the market as a whole, breadth, or sector leadership and rotation go to market_condition. A MACD crossover alone goes to macd_scan. An RSI divergence goes to rsi_divergence_scan, also when combined with a MACD crossover. "Oversold", RSI, EMA, Bollinger or volume conditions go to technical_scan. Scan all stocks unless the user names an index: "all stocks", "entire NSE" and no index at all all mean all_stocks.
Reply in plain text, in one to three short sentences. For a list, use one short line per stock. No markdown."""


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


def reply(db, history: list[dict], client=None, user_id: int | None = None) -> dict:
    """`history`: the conversation so far, ending with the user's message. `user_id` is the signed-in
    person, for the tools that read their own data."""
    client = client or _client()
    models = [config.llm_model, config.assistant_fallback_model]
    messages = [{"role": "system", "content": _SYSTEM}, *history]
    turn: dict = {"actions": [], "analyses": 0, "blocks": [], "user_id": user_id}
    try:
        for _ in range(_ROUNDS):
            said = _ask(client, models, messages)
            if not said.tool_calls:
                text = (said.content or "").replace("**", "").strip() or "Done."
                # computed results speak for themselves: the model does not get to restate them
                return {"reply": "\n\n".join(turn["blocks"] if turn["blocks"] and not turn["actions"] else [text, *turn["blocks"]]), "actions": turn["actions"]}
            messages.append({"role": "assistant", "content": said.content or "", "tool_calls": [{"id": c.id, "type": "function", "function": {"name": c.function.name, "arguments": c.function.arguments}} for c in said.tool_calls]})
            for c in said.tool_calls:
                try:
                    arguments = json.loads(c.function.arguments or "{}")
                except json.JSONDecodeError:
                    arguments = {}
                result = tools.call(db, turn, c.function.name, arguments)
                logger.info("assistant: tool", tool=c.function.name, arguments=arguments)
                messages.append({"role": "tool", "tool_call_id": c.id, "content": json.dumps(result, default=str)})
    except BadRequestError:
        logger.warning("assistant: the model could not form a tool call")
    done = "That is done, but I could not finish my answer." if turn["actions"] or turn["blocks"] else "I could not work that out. Try saying it another way."
    return {"reply": "\n\n".join([done, *turn["blocks"]]), "actions": turn["actions"]}
