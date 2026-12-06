"""Claude prices, for the cost of each call (app/llm/client.py::ask records it on every result).

Source: https://platform.claude.com/docs/en/about-claude/pricing, read 2026-12-05 (VERIFIED_ON).
Re-check before relying on the numbers after that date. US dollars per million tokens.

Haiku 5.5 has two tiers, chosen per request by the prompt's total size, i.e. input tokens plus
cache-write and cache-read tokens: up to 100K tokens the low tier applies, above it the high tier,
for every token of that request (output included). Opus 5.5 has a single tier.
Batch processing (not used yet) is half price; US-only inference (not used) is x1.1.
"""
from __future__ import annotations

from dataclasses import dataclass

VERIFIED_ON = "2026-12-05"
SOURCE = "https://platform.claude.com/docs/en/about-claude/pricing"
HAIKU_TIER_THRESHOLD = 100_000


@dataclass(frozen=True)
class Rates:
    input: float
    output: float
    cache_write_5m: float
    cache_write_1h: float
    cache_read: float


OPUS_5_5 = Rates(input=4.00, output=20.00, cache_write_5m=5.00, cache_write_1h=8.00, cache_read=0.20)
HAIKU_5_5_LOW = Rates(input=0.10, output=0.50, cache_write_5m=0.125, cache_write_1h=0.20, cache_read=0.01)
HAIKU_5_5_HIGH = Rates(input=0.50, output=2.50, cache_write_5m=0.625, cache_write_1h=1.00, cache_read=0.05)


def rates_for(model: str, prompt_tokens: int) -> Rates | None:
    if model.startswith("claude-opus-5-5"):
        return OPUS_5_5
    if model.startswith("claude-haiku-5-5"):
        return HAIKU_5_5_HIGH if prompt_tokens > HAIKU_TIER_THRESHOLD else HAIKU_5_5_LOW
    return None  # unknown model (e.g. a server-side fallback model): cost not computed


def cost_usd(model: str, *, input_tokens: int, output_tokens: int, cache_write_5m_tokens: int = 0,
             cache_write_1h_tokens: int = 0, cache_read_tokens: int = 0) -> float | None:
    """Cost of one request in US dollars, or None for a model without a price here."""
    prompt = input_tokens + cache_write_5m_tokens + cache_write_1h_tokens + cache_read_tokens
    r = rates_for(model, prompt)
    if r is None:
        return None
    total = (input_tokens * r.input + output_tokens * r.output + cache_write_5m_tokens * r.cache_write_5m
             + cache_write_1h_tokens * r.cache_write_1h + cache_read_tokens * r.cache_read)
    return round(total / 1_000_000, 6)
