"""Claude for the technical screener (Claude migration, plan Phase 1). The same provider interface as
gpt_oss.py; calls go through app/llm/client.py::ask, so the failure policy, Groq fallback, deadlines and
cost accounting are shared with the rest of the app. Selected by app/llm/providers/factory.py when
config.llm_primary == "claude".
"""
from __future__ import annotations

import time

from app.llm.providers.types import LLMCompletionOptions, LLMCompletionResult


class ClaudeProvider:
    provider_id = "claude"

    def __init__(self, tier: str = "fast", effort: str = "low"):
        from app.config import config

        self.tier, self.effort = tier, effort
        self.model = config.llm_fast_model if tier == "fast" else config.llm_reasoning_model

    def is_configured(self) -> bool:
        from app.config import config

        return bool(config.anthropic_api_key)

    def complete(self, options: LLMCompletionOptions, output: type | None = None) -> LLMCompletionResult:
        """The last message is the user turn; earlier user/assistant messages are the history. With `output`
        (a pydantic model) the reply is constrained to it and `content` is its JSON. Raises RuntimeError when
        no answer came back (the callers already treat an exception as "no answer")."""
        from app.llm.client import ask

        messages = [m for m in options.messages if m.role in ("user", "assistant")]
        if not messages or messages[-1].role != "user":
            raise ValueError("the last message must be the user's")
        started = time.time()
        r = ask(options.system_prompt or "", messages[-1].content, tier=self.tier, output=output, effort=self.effort,
                max_tokens=max(options.max_tokens or 0, 4000 if self.tier == "fast" else 16000),   # thinking counts too
                history=[(m.role, m.content) for m in messages[:-1]])
        if not r.ok:
            raise RuntimeError(f"no answer from {self.model} ({r.failure_kind})")
        content = r.parsed.model_dump_json(exclude_none=True) if r.parsed is not None else (r.text or "")
        return LLMCompletionResult(content=content, model=r.model, provider=r.provider, input_tokens=r.input_tokens,
                                   output_tokens=r.output_tokens, duration_ms=(time.time() - started) * 1000)
