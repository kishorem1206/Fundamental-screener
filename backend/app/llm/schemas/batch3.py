"""Structured output for the batch 1e-3 call sites: concall guidance and topic tone
(app/fundamental/interpretation/guidance_extraction.py), the deep report's group entities, segment industries and
operating measures (app/fundamental/bie/entities_llm.py, app/fundamental/bie/llm_assist.py), and the technical screener's
natural-language filters (app/agents/chat_agent.py).

Fixed vocabularies are enforced by the schema, taken from the same constants the prompts list, so the
model can no longer invent a metric or topic name (the reason cross-quarter guidance comparison failed
before _CANONICAL_METRICS existed). The modules' own validators still run on every answer.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import BaseModel, Field, create_model


@lru_cache(maxsize=None)
def guidance_schema() -> type[BaseModel]:
    from app.fundamental.interpretation import guidance_extraction as g

    Item = create_model(
        "GuidanceItem",
        utterance_index=(int, ...),
        metric=(Literal[tuple(g._CANONICAL_METRICS)], ...),
        category=(Literal[tuple(sorted(g._VALID_CATEGORIES))] | None, ...),
        period=(str | None, Field(description="null or a short token like 'FY27' or 'Q2 FY27'")),
        guidance_type=(Literal[tuple(sorted(g._VALID_GUIDANCE_TYPES))], ...),
        target_low=(float | None, ...),
        target_high=(float | None, ...),
        target_value=(float | None, ...),
        unit=(str | None, ...),
        tone=(str | None, ...),
        confidence=(str | None, ...),
        certainty=(str | None, ...),
        conditional=(bool, ...),
    )
    return create_model("GuidanceItems", guidance_items=(list[Item], ...))


@lru_cache(maxsize=None)
def topic_schema() -> type[BaseModel]:
    from app.fundamental.interpretation import guidance_extraction as g

    Item = create_model(
        "TopicItem",
        utterance_index=(int, ...),
        topic=(Literal[tuple(g._TOPIC_SENTIMENT_TOPICS)], ...),
        sentiment=(Literal[tuple(sorted(g._VALID_SENTIMENTS))], ...),
    )
    return create_model("TopicItems", topic_items=(list[Item], ...))


class GroupEntity(BaseModel):
    name: str = Field(description="Legal entity name exactly as printed")
    relationship: Literal["Subsidiary", "Associate", "Joint venture"]
    held_pct: float | None = Field(description="Percentage held, only if printed; else null")


class GroupEntities(BaseModel):
    entities: list[GroupEntity]


class SegmentMatch(BaseModel):
    segment: str = Field(description="The segment label exactly as given")
    industry: str | None = Field(description="One industry copied exactly from the list, or null")


class SegmentMatches(BaseModel):
    segments: list[SegmentMatch]


class OperatingMeasure(BaseModel):
    label: str
    value: float = Field(description="The number as printed, without commas")
    unit: str
    period: str | None
    quote: str = Field(description="10 to 120 characters copied exactly from the text, containing the number")


class OperatingMeasures(BaseModel):
    measures: list[OperatingMeasure]


class EditorialNarrative(BaseModel):
    """app/fundamental/bie/editorial.py: two or three sentences each, from the evidence pack only."""
    business: str
    profit_engine: str
    changing: str
    risks: str
    valuation: str


class DecisionExplanation(BaseModel):
    """app/fundamental/framework/explain.py"""
    summary: str = Field(description="3-5 sentences")
    major_risks: list[str]
    what_would_change_it: str = Field(description="1 sentence")


class ScreenCondition(BaseModel):
    type: Literal["indicator", "classification"]
    indicator: Literal["rsi", "rsi_momentum", "bollinger", "macd", "volume_strength"] | None
    field: str
    timeframe: Literal["1H", "4H", "1D", "1W", "1M"] | None
    op: Literal["gt", "gte", "lt", "lte", "eq", "in"]
    value: float | list[str]


class ScreenRankBy(BaseModel):
    indicator: str
    field: str
    timeframe: Literal["1H", "4H", "1D", "1W", "1M"] | None
    order: Literal["asc", "desc"]


class ScreenFilters(BaseModel):
    universe: Literal["NIFTY_50", "NIFTY_500", "NIFTY_TOTAL_MARKET", "ALL_STOCKS"] | None
    conditions: list[ScreenCondition]
    rank_by: ScreenRankBy | None
