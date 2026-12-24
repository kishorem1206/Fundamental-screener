"""Gathers what the score pages show (Combined Score, Stock Quality, Quick Screener, CANSLIM, the stock drawer, the landing page and
Assumptions) and hands it to the summary rules (app/insights). Reads only, through the pages' own functions; no model is called."""
from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.insights import build, settings
from app.insights.contract import Page, Reading, Source
from app.insights.days import closed_days, sessions_since
from app.insights.rules import scores as rules
from app.insights.rules.shared import list_mix, list_sectors

Text = Field(None, max_length=120)
Rotation = Literal["LEADING", "IMPROVING", "WEAKENING", "LAGGING"]
Part = Literal["overall", "growth", "growth_annual", "growth_quarterly", "profitability", "cash_flow", "balance_sheet", "efficiency", "valuation"]


class _In(BaseModel):
    """What a page sends: its choices. Nothing else is accepted, so a browser cannot send a figure."""
    model_config = ConfigDict(extra="forbid")


class SymbolIn(_In):
    symbol: str = Field(min_length=1, max_length=60)


class ScoresIn(_In):
    q: str | None = Text
    sector: str | None = Text
    trend: str | None = Text
    direction: str | None = Text
    classification: str | None = Text
    research_class: str | None = Text
    stage: int | None = Field(None, ge=0, le=4)
    trendline: str | None = Text
    rotation: Rotation | None = None


class QuickIn(_In):
    q: str | None = Text
    sector: str | None = Text
    ipo_only: bool = False
    ipo_since: str | None = Field(None, pattern=r"^\d{4}-\d\d-\d\d$")
    ranges: dict[Part, tuple[float, float]] = Field(default_factory=dict)


class LettersIn(_In):
    q: str | None = Text
    sector: str | None = Text
    strong: str = Field("", max_length=7, pattern="^[canslim]*$")


class UniverseIn(_In):
    macro_sector: str | None = Text
    sector: str | None = Text
    industry: str | None = Text
    basic_industry: str | None = Text
    search: str = Field("", max_length=80)


class EstimatesIn(_In):
    symbol: str = Field(min_length=1, max_length=40)
    scenario: Literal["Bear", "Base", "Bull"] = "Base"


def _record(page: str, title: str, name: str, head: list[str], ask: BaseModel, r: Reading, sources: list[Source], now: datetime, limits: list[str] | None = None) -> dict:
    sources = [s for s in sources if s.as_of]
    as_of = max((str(s.as_of)[:10] for s in sources), default=now.date().isoformat())
    daily = [str(s.as_of)[:10] for s in sources if not s.dated]
    behind = sessions_since(max(daily), now.date(), closed_days()) if daily else 0
    return build.record(Page(page, title, name, "", head, ask.model_dump(exclude_none=True), as_of), r, sources, settings.defaults(), now, behind, limits)


def _usual(days: list[str]) -> str | None:
    """The day most of the stocks were scored on: one analysed since has a later one."""
    return Counter(days).most_common(1)[0][0] if days else None


def _listing(rows: list[tuple[str | None, str | None]], everyone: list[str | None], by_sector: bool) -> Reading:
    cfg = settings.defaults()
    return Reading([list_mix([c for c, _ in rows], len(everyone), cfg), *list_sectors([s for _, s in rows], everyone, by_sector, cfg)])


def combined_stock(ask: SymbolIn, fw: dict, live: dict[str, float], version: str, now: datetime) -> dict:
    """`fw` is what the page's route gave it, `live` and `version` the settings as they stand."""
    r, c = Reading(), fw.get("convergence") or {}
    rules.research_class(r, c, bool(c) and c.get("method_version") != version)
    rules.gates(r, c, fw)
    rules.confidence(r, c)
    rules.drivers(r, c, live)
    rules.quality_parts(r, fw)
    rules.quality_change(r, fw)
    rules.levels(r, c)
    rules.class_change(r, c.get("history") or [])
    limits = ["The settings were changed after this reading was worked out, so the page and the settings can differ."] if c and c.get("method_version") != version else []
    used = (c.get("scores") or {}).get("fundamental_quality")
    if used is not None and fw.get("quality") is not None and rules.one(used) != rules.one(fw["quality"]):
        limits.append(f"The class and the combined number still rest on a Quality of {rules.one(used)}. They are worked out again at the next update.")
    return _record("cs.stock", f"{fw['symbol']} · Combined Score", fw["symbol"], [fw["company_name"]], ask, r, [Source("The stored scores", str(c.get("as_of") or fw["as_of"]))], now, limits)


def quality(page: str, ask: SymbolIn, fw: dict, now: datetime) -> dict:
    r = Reading()
    rules.quality_parts(r, fw)
    rules.quality_change(r, fw)
    limits = ["The page’s own classification and action are not repeated here."]
    if fw.get("basis") and fw["basis"] != "FULL":
        limits.append("There is no full analysis of this company, so some parts rest on fewer figures.")
    return _record(page, "Stock Quality", fw["symbol"], [fw["company_name"]], ask, r, [Source("The stored scores", str(fw["as_of"]))], now, limits)


def combined_list(ask: ScoresIn, rows: list[dict], everyone: list[dict], now: datetime) -> dict:
    r = _listing([(f"in the class “{x['research_class']}”" if x["research_class"] else None, x["sector"]) for x in rows], [x["sector"] for x in everyone], bool(ask.sector or ask.rotation))
    return _record("cs.list", "Combined Score", "", [], ask, r, [Source("The stored scores", _usual([str(x["as_of"])[:10] for x in everyone]))], now,
                   ["The seven counts at the top of the page cover all stocks, whatever the filters."])


def quick_list(ask: QuickIn, rows: list[dict], everyone: list[str | None], now: datetime) -> dict:
    r = _listing([(f"rated “{x['overall_rating'].capitalize()}”" if x["overall_rating"] else None, x["sector"]) for x in rows], everyone, bool(ask.sector))
    rules.red_flags(r, rows)
    rules.neutral(r, rows)
    days = [x["scored_at"][:10] for x in rows if x.get("scored_at")]
    return _record("qs.list", "Quick Screener", "", [], ask, r, [Source("the newest quick score", max(days), dated=True), Source("the oldest", min(days), dated=True)] if days else [], now,
                   ["Quick scores come from Yahoo Finance’s statements and are approximate."])


def letters_list(ask: LettersIn, d: dict, everyone: int, now: datetime) -> dict:
    r = Reading()
    rules.letters_in_list(r, d["results"], everyone, ask.strong, settings.defaults())
    rules.market_letter(r, d.get("market"))
    return _record("cn.list", "CANSLIM", "", [], ask, r, [Source("The stored letters", d.get("as_of"))], now)


def letters_stock(ask: SymbolIn, row: dict, now: datetime) -> dict:
    r = Reading()
    rules.letters(r, {k: row[k] for k in rules.LETTERS}, row.get("detail") or {})
    rules.market_letter(r, (row.get("detail") or {}).get("m"))
    return _record("cn.stock", f"{row['symbol']} · CANSLIM", row["symbol"], [row["company_name"]], ask, r, [Source("The stored letters", row.get("as_of"))], now)


def drawer(ask: SymbolIn, g: dict, now: datetime) -> dict:
    r = Reading()
    rules.glance(r, g, settings.defaults())
    newest = max((str(x)[:10] for x in ((g.get("technical") or {}).get("as_of"), (g.get("combined") or {}).get("as_of"), (g.get("stages") or {}).get("as_of")) if x), default=None)
    limits = ["Each page’s decision word, such as Hold, is not repeated here."] + (["The Elliott Wave count is one reading of several, so it is not repeated here."] if g.get("elliott") else [])
    return _record("gl.stock", f"{g['symbol']} across the app", g["symbol"], [g["company_name"]], ask, r, [Source("The newest readings", newest)], now, limits)


def universe(ask: UniverseIn, stocks: list[dict], most: int, now: datetime) -> dict:
    needle, r = ask.search.lower(), Reading()  # as the page looks for it
    found = [s for s in stocks if not needle or needle in s["company_name"].lower() or needle in s["symbol"].lower()]
    rules.universe(r, found)
    limits = ["Market values are the app’s stored ones and carry no date."] + ([f"The page shows the first {most:,} companies only, so these figures cover those."] if len(stocks) >= most else [])
    return _record("ex.universe", "Companies by industry", "", [x for x in (ask.basic_industry or ask.industry or ask.sector or ask.macro_sector,) if x], ask, r, [], now, limits)


def estimates(ask: EstimatesIn, fetch: Callable[[], dict | None], now: datetime) -> dict:
    r, d = Reading(), fetch()
    rules.overrides(r, d, ask.scenario)
    limits = ["Your typed reasons are not read here."] if d and d.get("analyst_overrides") else []
    return _record("as.estimates", "Report estimates", ask.symbol.upper(), [f"{ask.symbol.upper()}, {ask.scenario} case"], ask, r, [], now, limits)
