"""The outside service each task mainly waits on. Phase 5 limits how many tasks use a lane at once (a Redis
semaphore per lane); in Phase 4 the lane is only declared and recorded. Slots are Phase 5's starting values."""
from __future__ import annotations

LANES = {
    "local": None,             # database and in-memory work only: not limited
    "screener": 1,
    "playwright": 1,
    "nse": 2,
    "bse": 1,
    "yahoo": 2,
    "web": 4,                  # other public sites (news, Trendlyne, TradingView, IndianAPI)
    "claude_fast": 2,
    "claude_reasoning": 1,
    "groq": 1,
}


# Adaptive growth limit (leases.py): the model lanes may grow after 20 straight successes; the rest stay fixed.
CAPS = {"claude_fast": 4, "claude_reasoning": 2, "groq": 1}


def for_llm(tier: str, provider: str) -> str:
    """The lane a model call uses."""
    if provider == "groq":
        return "groq"
    return "claude_fast" if tier == "fast" else "claude_reasoning"


def check(lane: str) -> str:
    if lane not in LANES:
        raise ValueError(f"unknown lane {lane!r}; known: {sorted(LANES)}")
    return lane
