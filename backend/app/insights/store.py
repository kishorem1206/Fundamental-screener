"""Saved wording, for phase A0b. The key follows the findings, not the prices, so the same words serve any day with the same
findings. It holds no name, figure or user. With Redis empty or off, everything is a miss, never an error."""
from __future__ import annotations

import hashlib
import json

from app.infrastructure.redis.client import cache_get_json, cache_set_json

from .contract import RECORD_VERSION
from .registry import RULES

DAYS = 90


def key(request: dict, record: dict, prompt_version: str, model: str) -> str:
    rules = {f["id"]: (f["rule"], RULES[f["rule"]].version) for f in record["findings"]}
    parts = [RECORD_VERSION, prompt_version, model, request, [rules[f["id"]] for f in request["findings"]]]
    return "insights:words:" + hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()[:32]


def load(k: str) -> dict | None:
    return cache_get_json(k)


def save(k: str, wording: dict) -> None:
    cache_set_json(k, wording, DAYS * 86_400)
