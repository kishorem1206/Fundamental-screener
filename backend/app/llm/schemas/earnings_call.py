"""Earnings-call KPI extraction (app/ingestion/earnings_call_client.py). Same fields as the prompts there;
null means the transcript doesn't state it."""
from __future__ import annotations

from pydantic import BaseModel, Field

_PERIOD = "Quarter/period referenced, e.g. 'Q1 FY27', or null"


class ItKpis(BaseModel):
    period_label: str | None = Field(description=_PERIOD)
    attrition_pct: float | None
    utilization_pct: float | None
    large_deal_tcv_usd_bn: float | None


class FintechKpis(BaseModel):
    period_label: str | None = Field(description=_PERIOD)
    gtv_growth_pct: float | None
    take_rate_bps: float | None
    contribution_margin_pct: float | None
    merchant_count: float | None


class FmcgKpis(BaseModel):
    period_label: str | None = Field(description=_PERIOD)
    volume_growth_pct: float | None
    premium_share_pct: float | None
    rural_share_pct: float | None
