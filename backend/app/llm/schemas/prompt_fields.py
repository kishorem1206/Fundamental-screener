"""Schemas built from an extraction prompt's own JSON block, for the extraction areas whose prompts already
spell out every field (app/ingestion/annual_report_ingestion.py, quarterly_operating_metrics_ingestion.py:
13 + 19 areas). Building the schema from the prompt keeps the two from ever drifting apart.

A prompt's block looks like
    {
      "casa_ratio_pct": number|null,
      "primary_segment_name": "string or null",
      "period_label": "as-at date printed in the text, or null"
    }
`number|null` becomes `float | None`; a quoted description (text) becomes `str | None`, and the description
is kept as the field's description. Every field is required, so the model states null explicitly.
"""
from __future__ import annotations

import re
from functools import lru_cache

from pydantic import BaseModel, Field, create_model

_FIELD = re.compile(r'^\s*"(\w+)":\s*(.+?),?\s*$', re.M)


def prompt_fields(prompt: str) -> list[tuple[str, str]]:
    """(name, declared type) for each field of the prompt's last JSON block."""
    if "{" not in prompt:
        raise ValueError("prompt has no JSON block")
    return _FIELD.findall(prompt[prompt.rindex("{"):])


@lru_cache(maxsize=None)
def schema_from_prompt(name: str, prompt: str) -> type[BaseModel]:
    spec: dict = {}
    for field, declared in prompt_fields(prompt):
        declared = declared.strip()
        if declared.startswith('"'):
            spec[field] = (str | None, Field(description=declared.strip('"')))
        elif declared.replace(" ", "") == "number|null":
            spec[field] = (float | None, ...)
        else:
            raise ValueError(f"{name}.{field}: unsupported declared type {declared!r}")
    if not spec:
        raise ValueError(f"{name}: no fields found in the prompt")
    return create_model(name, **spec)
