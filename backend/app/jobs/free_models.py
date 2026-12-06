"""Scheduled and background jobs use the free models only (user, 2026-12-06): Groq's free tier, Gemini, and the
local Llama fallback, as before the Claude migration. Claude is billed, so it is used only for what the user starts
in the app (a full analysis, a report, the assistant).

The first 20:30 run after LLM_PRIMARY=claude spent the whole $20 API balance on company-KPI reads. These variables
override backend/.env for every step a job starts:
  scripts/scheduled/_common.sh    the launchd daily and weekly jobs (exported for every `python -m` step)
  app/jobs/nightly.py              the chain runner (NIGHTLY_RUNNER=chain)
  app/prices/live.py               the backend's catch-up and price recalculation, which start steps as subprocesses
"""
from __future__ import annotations

import os

FREE = {"LLM_PRIMARY": "groq", "COMPANY_KPI_READER": "gemini"}


def env() -> dict[str, str]:
    """The environment for a job step: the current one with the free-model switches forced."""
    return {**os.environ, **FREE}
