"""The full analysis's AI interpretation (`fa_analyses.ai_analysis`, written by
app/fundamental/pipeline/orchestrator.py::_run_ai_analysis). Same fields and values the GPT-OSS prompt asked for;
app/llm/ai_schema.py's checks still run on the result.

Ranges and lengths are guidance in the descriptions, not validation limits: an out-of-range number
must not discard a whole analysis.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

_ONE_TO_TWO = "1-2 sentences"


class AiAnalysis(BaseModel):
    rating: Literal["STRONG", "GOOD", "FAIR", "WEAK", "POOR"]
    conviction: Literal["HIGH", "MEDIUM", "LOW"]
    confidence: float = Field(description="0.0 to 1.0")
    business_quality: int = Field(description="0 to 100")
    growth_quality: int | None = Field(description="0 to 100; null when growth_not_measured is present")
    financial_quality: int = Field(description="0 to 100")
    valuation_view: Literal["CHEAP", "ATTRACTIVE", "FAIR", "EXPENSIVE", "VERY_EXPENSIVE"]
    executive_summary: str = Field(description=f"{_ONE_TO_TWO}: overall assessment of the investment opportunity")
    business_quality_assessment: str = Field(description=f"{_ONE_TO_TWO} on business model quality, moat and competitive position")
    financial_health_summary: str = Field(description=f"{_ONE_TO_TWO} on balance sheet strength, leverage and cash generation")
    growth_outlook: str = Field(description=f"{_ONE_TO_TWO} on growth trajectory and its sustainability, from the data")
    valuation_commentary: str = Field(description=f"{_ONE_TO_TWO} on current valuation against what the data suggests is fair")
    investment_thesis: list[str] = Field(description="About 3 points, one sentence each")
    bull_case: list[str] = Field(description="About 3 points, one sentence each")
    bear_case: list[str] = Field(description="About 3 points, one sentence each")
    key_risks: list[str] = Field(description="About 3 points, one sentence each")
    key_catalysts: list[str] = Field(description="About 2 points, one sentence each")
    monitoring_points: list[str] = Field(description="About 3 metrics to watch, one sentence each")
