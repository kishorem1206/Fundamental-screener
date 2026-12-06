"""Brand extraction output (app/fundamental/interpretation/brand_extraction.py)."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class Brand(BaseModel):
    brand_name: str = Field(description="A brand the company sells under, named explicitly in the text")
    category: str | None = Field(description="Product category the brand competes in, if stated or clearly implied")
    ownership: Literal["owned", "licensed"] | None = Field(description="Only if the text explicitly says so")
    market_share_pct: float | None = Field(description="A percentage copied verbatim from the text, else null")
    market_share_context: str | None = Field(description="The qualifier that share applies to, copied from the text")
    license_expiry: str | None = Field(description="When a licence ends, only if the text states it")


class Brands(BaseModel):
    brands: list[Brand]
