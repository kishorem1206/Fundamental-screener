"""Gathers what Trendline Pressure, the Stage Screener, the Opportunities lists and the technical list views show, and hands it to the
summary rules (app/insights). Reads only; no model is called. One stock's figures are the ones its page got from its own route."""
from __future__ import annotations

from collections.abc import Collection
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.insights import build, settings
from app.insights.contract import Gap, Page, Reading, Source
from app.insights.days import closed_days, sessions_since
from app.insights.rules import elliott as counts
from app.insights.rules import lists as list_rules
from app.insights.rules import stages as stage_rules
from app.insights.rules import technical as names
from app.insights.rules import trendlines as lines
from app.insights.rules.shared import list_mix, list_sectors

from .bollinger import classify
from .bollinger.sessions import IST, MINUTES, bucket
from .elliott_profile import CURRENT
from .mtf import macd, rsi
from .opportunities import top

Timeframe = Literal["1M", "1W", "1D", "4H", "2H", "1H", "30M", "15M", "10M", "5M"]
Universe = Literal["ALL", "nifty-50", "nifty-100", "nifty-200", "nifty-500", "nifty-total-market"]
INDEX = {"nifty-50": "the Nifty 50", "nifty-100": "the Nifty 100", "nifty-200": "the Nifty 200", "nifty-500": "the Nifty 500", "nifty-total-market": "the Nifty Total Market"}
Symbol = Field(min_length=1, max_length=40)
WEAK_TEST = "In the app’s own test, stocks with these setups did not clearly do better than an ordinary stock."


class _In(BaseModel):
    """What a page sends: its choices. Nothing else is accepted, so a browser cannot send a figure."""
    model_config = ConfigDict(extra="forbid")


class LineIn(_In):
    stock_id: str = Symbol
    timeframe: Literal["1W", "1D"]


class StageIn(_In):
    stock_id: str = Symbol


class LinesIn(_In):
    timeframe: Literal["1W", "1D"] = "1W"
    status: Literal["ACTIVE", "ALL", "PRE_BREAKOUT", "DEVELOPING", "EARLY", "BREAKING_OUT", "CONFIRMED", "FAILED", "EXTENDED", "INVALIDATED"] = "ACTIVE"
    q: str | None = Field(None, max_length=80)
    sector: str | None = Field(None, max_length=120)
    nifty_500: bool = False
    min_quality: float = Field(0, ge=0, le=100)
    min_touches: int = Field(0, ge=0, le=20)
    dried_up: bool = False
    accumulating: bool = False
    tightening: bool = False
    vcp: bool = False
    stages: str = Field("", max_length=4, pattern="^[1-4]*$")
    rotation: Literal["LEADING", "IMPROVING", "WEAKENING", "LAGGING"] | None = None


class StagesIn(_In):
    q: str | None = Field(None, max_length=80)
    sector: str | None = Field(None, max_length=120)
    stage: int | None = Field(None, ge=0, le=4)
    sub_stage: str | None = Field(None, max_length=40)
    min_confidence: float = Field(0, ge=0, le=100)
    min_rs: float | None = Field(None, ge=-1000, le=1000)
    preset: Literal["opportunities", "new_stage_2", "stage_2_rs", "transition_watch"] | None = None
    watchlist: bool = False
    rotation: Literal["LEADING", "IMPROVING", "WEAKENING", "LAGGING"] | None = None


class ShownIn(_In):
    """A list that is filtered in the browser. `shown` names the stocks that pass its filters; their classes are looked up here."""
    timeframe: Timeframe
    shown: list[str] = Field(max_length=6000)
    universe: Universe = "ALL"
    by_sector: bool = False


class OppIn(_In):
    settings: dict[str, str | int | float | bool] = Field(default_factory=dict, max_length=40)
    group: str | None = Field(None, max_length=40)
    chosen: str | None = Field(None, max_length=40)
    shown: list[str] = Field(default_factory=list, max_length=6000)
    universe: Universe = "ALL"
    by_sector: bool = False


class OppStockIn(_In):
    symbol: str = Symbol
    opened: str = Field(max_length=40)
    settings: dict[str, str | int | float | bool] = Field(default_factory=dict, max_length=40)


class RowsIn(_In):
    """TradingView's rows are read by the browser and kept nowhere, so their number comes from it."""
    market: str = Field(min_length=1, max_length=40)
    rows: int = Field(ge=0, le=1_000_000)
    shown: int = Field(ge=0, le=1_000_000)
    filters: int = Field(ge=0, le=200)
    at: datetime


def _record(page: str, title: str, name: str, head: list[str], ask: dict, reading: Reading, as_of: str, provisional: bool, limits: list[str], cfg: dict, closed: Collection[str], now: datetime) -> dict:
    return build.record(Page(page, title, name, "", head, ask, as_of), reading, [Source("Prices", as_of, provisional)], cfg, now, sessions_since(as_of[:10], now.date(), closed), limits)


# One stock's page

def trendline(ask: LineIn, data: dict, close: float | None, other: tuple[str, float] | None, live: tuple[dict, dict], closed: Collection[str], now: datetime) -> dict:
    """`data` is what the page's route gave it, `close` the one its reading was made with, `live` the scanner's settings and weights."""
    cfg, reading, name = settings.defaults(), Reading(), data["symbol"]
    r, tf, scan = data["reading"], ask.timeframe, live[0][ask.timeframe]
    if not data["bars"]:
        raise LookupError(f"No prices are stored for {name}, so there is nothing to describe")
    head = [data["company_name"], f"{lines.FRAMES[tf].capitalize()} line"]
    reading.asked.append("falling line")
    if r is None:
        reading.gaps.append(Gap("TL_STATUS_001", "falling line", f"no line fits the {lines.FRAMES[tf]} chart now", missing=False))
        return _record("tl.stock", f"{name} · Trendline Pressure", name, head, ask.model_dump(), reading, data["bars"][-1]["date"], False, [], cfg, closed, now)
    closes = [(b["date"], b["close"]) for b in data["bars"] if b["date"] <= r["as_of"]]
    close = close if close is not None else closes[-1][1]
    line = r["detail"]["line"]
    focus = next((x for x in data["lifecycle"] if x["lead"] and x["number"] == line["number"]), None)
    since = lines.since_break([d for d, _ in closes], line["break"])
    found = [lines.status(r, focus, since, scan), lines.distance(r, close, scan), lines.touches(r, focus, scan), lines.slope(r, close, tf), lines.volume(r), lines.time_near(closes, line, scan),
             lines.earlier(data["lifecycle"], line["number"]), lines.next_line(data["lifecycle"], line["number"]), lines.frames(tf, r["status"], other), lines.pressure(r, live[1])]
    reading.findings += [f for f in found if f]
    limits = [WEAK_TEST]
    if tf == "1W" and lines.is_open_week(r["as_of"]):
        limits.append("The last weekly candle is still forming, and this page counts it.")
    if data.get("manual"):
        limits.append("Your own line on the chart is not read here.")
    return _record("tl.stock", f"{name} · Trendline Pressure", name, head, ask.model_dump(), reading, r["as_of"], False, limits, cfg, closed, now)


def stage(ask: StageIn, data: dict, live: dict[str, float], closed: Collection[str], now: datetime) -> dict:
    """`data` is what the page's route gave it."""
    cfg, reading, name = settings.defaults(), Reading(), data["symbol"]
    parts = {"conditions": stage_rules.conditions(data), "relative strength": stage_rules.strength(data)}
    reading.findings += [stage_rules.stage(data), *(f for f in parts.values() if f), *stage_rules.following(data, live)]
    reading.asked += ["stage", "relative strength"] + (["conditions", "checks for the next stage"] if data["stage"] else [])
    if parts["relative strength"] is None:
        reading.gaps.append(Gap("ST_RS_001", "relative strength", "there is too little price history"))
    limits = [f"{len(data['not_read'])} of the stage’s conditions could not be read."] if data["not_read"] else []
    if data["provisional"]:
        limits.append("The week is still open, so the stage can change before its last close.")
    return _record("st.stock", f"{name} · Stage", name, [data["company_name"], f"Weekly prices to {names.say.day(data['as_of'])}"], ask.model_dump(), reading, data["as_of"], data["provisional"], limits, cfg, closed, now)


# Lists

def _listing(page: str, title: str, head: list[str], ask: dict, rows: list[tuple[str | None, str | None]], everyone: list[str | None], by_sector: bool, as_of: str, provisional: bool, limits: list[str],
             closed: Collection[str], now: datetime, index: tuple[str, list[str | None]] | None = None) -> dict:
    """`rows` are the class and sector of each stock that passes the filters, `everyone` the sector of every stock there is. `index` is the index
    chosen on the page, with its sectors: a list of index members is compared with that index."""
    whole, among = index or ("all stocks", everyone)
    cfg = settings.defaults()
    reading = Reading([list_mix([c for c, _ in rows], len(everyone), cfg), *list_sectors([s for _, s in rows], among, by_sector, cfg, whole)])
    return _record(page, title, "", head, ask, reading, as_of, provisional, limits, cfg, closed, now)


def trendline_list(ask: LinesIn, rows: list[tuple[str, str | None]], everyone: list[str | None], index: list[str | None], as_of: str, closed: Collection[str], now: datetime) -> dict:
    return _listing("tl.list", "Trendline Pressure", [f"{lines.FRAMES[ask.timeframe].capitalize()} lines"], ask.model_dump(), [("failed breakouts" if s == "FAILED" else lines.STATUS[s], sector) for s, sector in rows], everyone, bool(ask.sector or ask.rotation), as_of, False, [WEAK_TEST], closed, now,
                    (INDEX["nifty-500"], index) if ask.nifty_500 else None)


def stage_list(ask: StagesIn, rows: list[tuple[int | None, str | None]], everyone: list[str | None], as_of: str, provisional: bool, closed: Collection[str], now: datetime) -> dict:
    limits = ["The week is still open, so stages can change before its last close."] if provisional else []
    return _listing("st.list", "Stage Screener", ["Weekly stages"], ask.model_dump(), [(f"Stage {n}" if n else "without a stage", sector) for n, sector in rows], everyone, bool(ask.sector or ask.rotation), as_of, provisional, limits, closed, now)


def _index(db: Session, universe: str) -> tuple[str, list[str | None]] | None:
    """The chosen index and the sectors of its members."""
    if universe == "ALL":
        return None
    return INDEX[universe], [r[0] for r in db.execute(text("select sector from stocks where id in (select stock_id from index_constituents where effective_to is null and index_id = :i)"), {"i": universe})]


SCANS = {"rsi": ("list.rsi", "RSI", rsi.LABELS), "macd": ("list.macd", "MACD", macd.LABELS), "bollinger": ("list.bollinger", "Bollinger Bands", classify.LABELS), "elliott": ("list.elliott", "Elliott Wave", counts.SETUPS)}
_FROM = {"rsi": "mtf_scan t where indicator = 'RSI' and", "macd": "mtf_scan t where indicator = 'MACD' and", "bollinger": "bb_scan t where", "elliott": f"elliott_scan t where {CURRENT} and stock_id in (select stock_id from elliott_summary) and"}


def scan_list(db: Session, kind: str, ask: ShownIn, now: datetime | None = None) -> dict:
    now, (page, title, labels) = now or datetime.now(IST), SCANS[kind]
    got = db.execute(text(f"select s.symbol, s.sector, x.cls, x.last from stocks s join (select stock_id, {'setup' if kind == 'elliott' else 'signal'} cls, last_completed last from {_FROM[kind]} timeframe = :tf) x on x.stock_id = s.id"),
                     {"tf": ask.timeframe}).all()
    if not got:
        raise LookupError(f"No {names.NAMES[ask.timeframe]} scan is stored, so there is nothing to describe")
    known, last = {r.symbol: r for r in got}, max((r.last for r in got if r.last), default=None)
    if ask.timeframe in MINUTES and last:
        as_of = bucket(datetime.fromisoformat(last), MINUTES[ask.timeframe])[1].replace(tzinfo=None).isoformat(timespec="minutes")
    else:
        as_of = db.execute(text("select max(last_completed) from bb_scan where timeframe = '1D'")).scalar() or last
    if not as_of:
        raise LookupError("No completed candle is stored, so there is nothing to describe")
    shown = [known[s] for s in dict.fromkeys(ask.shown) if s in known]
    limits = ["Only a count that passes every rule of the strict check is named. A stock on the watchlist or under review has none yet."] if kind == "elliott" else []
    return _listing(page, title, [f"{names.NAMES[ask.timeframe].capitalize()} candles"], {"timeframe": ask.timeframe, "universe": ask.universe, "shown": len(shown)}, [(labels.get(r.cls, r.cls and r.cls.lower()), r.sector) for r in shown],
                    [r.sector for r in got], ask.by_sector, as_of[:16], False, limits, closed_days(), now, _index(db, ask.universe))


# Opportunities

def _dashboard(db: Session, chosen: dict) -> tuple[dict, object]:
    from .opportunities.build import cached
    from .opportunities.rules import from_query

    cfg = from_query({k: str(v).lower() if isinstance(v, bool) else str(v) for k, v in chosen.items()})
    data = cached(db, cfg)
    if not data["as_of"]:
        raise LookupError("The lists have not been built yet")
    return data, cfg


def opportunities(db: Session, ask: OppIn, now: datetime | None = None) -> dict:
    now, cfg = now or datetime.now(IST), settings.defaults()
    data, live = _dashboard(db, ask.settings)
    cats, group = data["categories"], next((g for g in data["groups"] if g["id"] == ask.group), None)
    reading, head = Reading(list_rules.fullest(cats, group["categories"] if group else [], data.get("context"))), [f"Group: {group['title']}"] if group else ["All groups"]
    reading.findings.append(list_rules.several(top.kinds(cats), live.top_families))
    if ask.chosen in cats:
        wanted, everyone = set(ask.shown), [r[0] for r in db.execute(text("select sector from stocks where is_active and id in (select distinct stock_id from bb_scan)"))]
        shown = [x for x in cats[ask.chosen]["items"] if x["sym"] in wanted]
        whole, among = _index(db, ask.universe) or ("all stocks", everyone)
        for f in [list_mix([x["label"] for x in shown], len(everyone), cfg), *list_sectors([x["sector"] for x in shown], among, ask.by_sector, cfg, whole)]:
            f.part = "chosen"
            reading.findings.append(f)
        head.append(f"Open list: {cats[ask.chosen]['title']}")
    late = (data.get("freshness") or {}).get("notes") or []
    return _record("opp.lists", "Opportunities", "", head, ask.model_dump(exclude={"shown"}) | {"shown": len(ask.shown)}, reading, data["as_of"], False, [n[0].upper() + n[1:] + "." for n in late], cfg, closed_days(), now)


def opportunity(db: Session, ask: OppStockIn, now: datetime | None = None) -> dict:
    now, cfg, name, reading = now or datetime.now(IST), settings.defaults(), ask.symbol.upper(), Reading()
    data, _ = _dashboard(db, ask.settings)
    found = {k: x for k, c in data["categories"].items() if (x := next((x for x in c["items"] if x["sym"] == name), None))}
    row = db.execute(text("select s.company_name, d.metrics->'resistance' level from stocks s left join daily_structure d on d.stock_id = s.id where s.id = :s"), {"s": f"NSE:{name}"}).first()
    if row is None:
        raise LookupError(f"{name} is not in the scan")
    if found:
        reading.findings += list_rules.place(found, data["categories"], ask.opened)
    else:
        reading.gaps.append(Gap("OPP_STOCK_001", "place on a list", "the stock is on none of the lists with these rules", missing=False))
    if made := list_rules.level(row.level):
        reading.findings.append(made)
    head = [row.company_name] + ([f"Opened from: {data['categories'][ask.opened]['title']}"] if ask.opened in found else [])
    return _record("opp.stock", f"{name} · Opportunities", name, head, ask.model_dump(), reading, data["as_of"], False, ["No list here has a measured success rate."], cfg, closed_days(), now)


def tradingview(ask: RowsIn, now: datetime | None = None) -> dict:
    now, cfg = now or datetime.now(IST), settings.defaults()
    at = ask.at.astimezone(IST).replace(tzinfo=None).isoformat(timespec="minutes")
    reading = Reading([list_rules.scan(ask.rows, ask.shown, ask.filters, ask.market)])
    return build.record(Page("tv.rows", "TradingView screener", "", "", [f"Market: {ask.market}"], ask.model_dump(mode="json"), at), reading, [Source("TradingView’s prices", at, True)], cfg, now, 0, ["TradingView’s figures can be delayed."])
