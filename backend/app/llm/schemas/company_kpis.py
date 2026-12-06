"""Structured output for app/fundamental/company_kpis/extract.py on Claude (plan 1g). The same shape the prompts already
describe ({"kpis": [...], "plans": [...]}); one schema for both passes, so the second pass reuses the cached
PDF. extract.clean() still checks every value against the page it cites."""
from __future__ import annotations

from pydantic import BaseModel, Field


class KpiValue(BaseModel):
    period: str = Field(description="The period label exactly as printed, such as 'Q2 FY27'")
    value: float = Field(description="The number exactly as printed, without commas")


class KpiItem(BaseModel):
    section: str
    segment: str
    metric: str
    unit: str
    page: int = Field(description="Position in this PDF, the first page being 1")
    values: list[KpiValue]


class PlanItem(BaseModel):
    topic: str
    text: str
    quote: str = Field(description="Exact words from the page, under 200 characters")
    page: int = Field(description="Position in this PDF, the first page being 1")


class DeckReading(BaseModel):
    kpis: list[KpiItem]
    plans: list[PlanItem]
