"""Bank results-filing extraction from OCR text (app/ingestion/banking_ingestion.py). Same fields as the
prompt there: the latest quarter column, standalone, amounts in crore; null when not in the text."""
from __future__ import annotations

from pydantic import BaseModel, Field


class BankFilingFigures(BaseModel):
    period_label: str | None = Field(description="DD.MM.YYYY of the latest quarter column, or null")
    unit: str | None = Field(description="The unit amounts are stated in, normally 'crore'")
    interest_earned: float | None
    interest_expended: float | None
    other_income: float | None
    operating_expenses: float | None
    provisions_and_contingencies: float | None
    net_profit: float | None
    capital_adequacy_ratio_pct: float | None
    gross_npa_pct: float | None
    net_npa_pct: float | None
    return_on_assets_pct: float | None
    advances: float | None
    deposits: float | None
