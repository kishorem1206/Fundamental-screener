"""Who may call what, in one place.

Every path needs a signed-in, approved account except the few PUBLIC ones.
On top of that:
- ADMIN: shared settings, recalculations and data ingests (they change what
  everyone sees), the admin pages, the F&O pages (one person's positions and drafts), the MCP endpoint and the API docs.
- AI: anything that spends LLM credits (full analyses, deep reports,
  explanations, the assistant, voice); the admin switches it on or off per person.
Portfolio routes need only an account: each person sees and changes only their own.
"""
from __future__ import annotations

import re

PUBLIC = re.compile(r"^/(health|api/auth/(config|me|signin|signup|signout|google/start|google/callback))$")

# Paths outside /api that still need an account (everything else is the frontend's business).
GUARDED_ROOTS = ("/api/", "/mcp", "/docs", "/redoc", "/openapi.json")

ADMIN_ANY_METHOD = re.compile(r"^/(mcp|docs|redoc|openapi\.json)(/|$)|^/api/(admin|fno)(/|$)")

_ADMIN_WRITES = [
    r"/api/market/(universe|settings|recalculate)",
    r"/api/screening/bulk-metrics/refresh-batch",
    r"/api/framework/convergence/(settings|recalculate)",
    r"/api/banking/.*",
    r"/api/governance/.+/ingest",
    r"/api/valuation/.+/ingest",
    r"/api/analyst-consensus/.+",
    r"/api/trendlines/(settings|recalculate|manual)",
    r"/api/stages/(thresholds|watchlist|recalculate)",
    r"/api/bie/[^/]+/overrides(/.*)?",
    r"/api/company-kpis/[^/]+/read",
    r"/api/technical/(universes/refresh|nifty/.*)",
    r"/api/portfolio/amfi/refresh",
]
ADMIN_WRITE = re.compile("^(" + "|".join(_ADMIN_WRITES) + ")$")

_AI_WRITES = [
    r"/api/fundamental/analyses(/[^/]+/generate-report)?",
    r"/api/bie/[^/]+/build",
    r"/api/framework/[^/]+/explain",
    r"/api/voice/transcribe",
    r"/api/technical/chat/sessions(/.*)?",
    r"/api/technical/stocks/explain",
]
AI_WRITE = re.compile("^(" + "|".join(_AI_WRITES) + ")$")

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def guarded(path: str) -> bool:
    return path.startswith(GUARDED_ROOTS) and not PUBLIC.match(path)


def needs(method: str, path: str) -> str:
    """'admin', 'ai' or 'user': what an account must have to make this request."""
    if ADMIN_ANY_METHOD.match(path):
        return "admin"
    if method not in SAFE_METHODS:
        if ADMIN_WRITE.match(path):
            return "admin"
        if AI_WRITE.match(path):
            return "ai"
    return "user"
