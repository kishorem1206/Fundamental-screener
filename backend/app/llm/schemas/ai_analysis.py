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
    executive_summary: str = Field(description=f"{_ONE_TO_TWO}: the company's financial position: what is strong, what is weak")
    business_quality_assessment: str = Field(description=f"{_ONE_TO_TWO} on what the margins, returns and their steadiness say about the business")
    financial_health_summary: str = Field(description=f"{_ONE_TO_TWO} on balance sheet strength, leverage and cash generation")
    cash_flow_assessment: str | None = Field(default=None, description=f"{_ONE_TO_TWO} on cash from operations and free cash flow; null when neither is given")
    balance_sheet_assessment: str | None = Field(default=None, description=f"{_ONE_TO_TWO} on borrowings, cash and working capital")
    management_execution: str | None = Field(default=None, description=f"{_ONE_TO_TWO} on what management has said, each by its own type; null when management_statements is absent")
    growth_outlook: str = Field(description=f"{_ONE_TO_TWO} on how sales and profit have grown, by year and in the latest quarter")
    valuation_commentary: str = Field(description=f"{_ONE_TO_TWO} on how the company's multiples compare with its peers'")
    investment_thesis: list[str] = Field(description="About 3 points, one sentence each")
    bull_case: list[str] = Field(description="About 3 points, one sentence each")
    bear_case: list[str] = Field(description="About 3 points, one sentence each")
    key_risks: list[str] = Field(description="About 3 points, one sentence each")
    key_catalysts: list[str] = Field(description="About 2 points, one sentence each")
    monitoring_points: list[str] = Field(description="About 3 metrics to watch, one sentence each")
    key_uncertainties: list[str] = Field(default_factory=list, description="About 3 things the figures given cannot settle, one sentence each")
    thesis_breakers: list[str] = Field(default_factory=list, description="About 3 changes in the figures that would prove this reading wrong, one sentence each")
