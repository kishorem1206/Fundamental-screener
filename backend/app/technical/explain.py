"""Gathers what the RSI, MACD, Bollinger and Elliott views of one stock show and hands it to the summary rules (app/insights).
Reads only; no model is called. The figures come from the same functions as the pages, on completed candles."""
from __future__ import annotations

from collections.abc import Collection
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.glance import resolve
from app.insights import build, settings
from app.insights import render as say
from app.insights.contract import Finding, Gap, Page, Reading, Source
from app.insights.days import closed_days, sessions_since
from app.insights.rules import elliott as count_rules
from app.insights.rules import technical as rules
from app.insights.rules.shared import price_window

from .bollinger import candles as cd
from .bollinger import classify, engine
from .bollinger import confluence as bands_score
from .bollinger.candles import Candle
from .bollinger.sessions import INTRADAY, IST, MINUTES, TIMEFRAMES, bucket
from .elliott import scan as elliott_scan
from .elliott.settings import CLOSE_CALL
from .mtf import confluence as mtf_score
from .mtf import macd, rsi

Timeframe = Literal["1M", "1W", "1D", "4H", "2H", "1H", "30M", "15M", "10M", "5M"]


class StockIn(BaseModel):
    """What a stock's view sends: its choices. Nothing else is accepted, so a browser cannot send a figure."""
    model_config = ConfigDict(extra="forbid")
    symbol: str = Field(min_length=1, max_length=40)
    tf: Timeframe
    bars: int = Field(ge=30, le=600)


class ElliottIn(StockIn):
    tf: Literal["1M", "1W", "1D", "4H", "1H"]
    bars: int = Field(ge=30, le=1500)


class NotFound(LookupError):
    pass


def _iso(start: date | datetime) -> str:
    return start.isoformat()


def ended(c: Candle, tf: str, days: list[Candle]) -> str:
    """When a candle was over: the last session of its week or month, or its closing time."""
    if tf in MINUTES:
        return bucket(c.start, MINUTES[tf])[1].replace(tzinfo=None).isoformat(timespec="minutes")
    same = [d.start for d in days if cd._period(d.start, tf) == c.start]
    return _iso(max(same, default=c.start))


class _Seen:
    """The candles on the page's chart, and how old they are."""

    def __init__(self, tf: str, series: list[Candle], bars: int, days: list[Candle], closed: Collection[str], now: datetime) -> None:
        self.tf, self.last = tf, next((c for c in reversed(series) if c.complete), None)
        self.shown = [c for c in series[-min(max(bars, 30), 1500):] if c.complete]
        self.waiting = [c for c in series if not c.complete and (self.last is None or c.start > self.last.start)]
        self.end = ended(self.last, tf, days) if self.last else ""
        newest = _iso(max(d.start for d in days)) if tf not in MINUTES and days else self.end
        self.behind = sessions_since(newest[:10], now.date(), closed) if newest else 0
        self.source = Source("Prices", newest if self.behind > 1 else self.end or None)

    def price(self, cfg: dict) -> tuple[str, Finding | None]:
        window = f"over the last {len(self.shown)} completed candles shown"
        return window, price_window(self.shown[0].close, self.shown[-1].close, None, 0, window, cfg) if len(self.shown) > 1 else None

    def limits(self, now: datetime) -> list[str]:
        """What was left out at the end of the chart."""
        if not self.waiting:
            return []
        old = [c for c in self.waiting if self.tf not in MINUTES and self.tf == "1D" and c.start < now.date()]
        if old:
            return [f"{len(old)} later {'day is' if len(old) == 1 else 'days are'} left out, because NSE’s final prices for {'it' if len(old) == 1 else 'them'} are not stored yet."]
        return ["The candle still forming is left out."]


def _page(id_: str, title: str, symbol: str, ask: StockIn, window: str, seen: _Seen) -> Page:
    name = rules.NAMES[ask.tf]
    return Page(id_, title, symbol, window, [f"{symbol}, {name} chart", f"Completed candles to {say.moment(seen.end)}"],
                ask.model_dump(), seen.end)


def _finish(id_: str, title: str, symbol: str, ask: StockIn, seen: _Seen, reading: Reading, limits: list[str], cfg: dict, now: datetime) -> dict:
    if not seen.end:
        raise NotFound(f"No completed {rules.NAMES[ask.tf]} candles are stored for {symbol}, so there is nothing to describe")
    window, moved = seen.price(cfg)
    if moved:
        reading.findings.append(moved)
    return build.record(_page(id_, title, symbol, ask, window, seen), reading, [seen.source], cfg, now, seen.behind, limits + seen.limits(now))


def _frames_left_out(score: dict) -> list[str]:
    return ["No candles within the day are stored for this stock, so the score rests on the longer timeframes."] if not score.get("intraday") else []


def read_rsi(symbol: str, ask: StockIn, frames: dict[str, list[Candle]], closed: Collection[str], now: datetime) -> dict:
    cfg, cells = settings.defaults(), {tf: rsi.analyse(frames.get(tf) or []) for tf in TIMEFRAMES}
    seen, reading, mine = _Seen(ask.tf, frames.get(ask.tf) or [], ask.bars, frames["1D"], closed, now), Reading(), cells[ask.tf]
    rules.unread(cells, reading, "TA_RSI_STATE_001")
    if mine["status"] == "OK":
        reading.findings += [rules.rsi_state(mine, ask.tf), *rules.divergences(mine, ask.tf)]
    score = mtf_score.score(rsi, cells)
    reading.findings += [f for f in (rules.rsi_frames(cells, rsi.bullish_tf, cfg), rules.score_parts(score)) if f]
    return _finish("ta.rsi", "RSI", symbol, ask, seen, reading, _frames_left_out(score), cfg, now)


def read_macd(symbol: str, ask: StockIn, frames: dict[str, list[Candle]], closed: Collection[str], now: datetime) -> dict:
    cfg, cells = settings.defaults(), {tf: macd.analyse(frames.get(tf) or []) for tf in TIMEFRAMES}
    seen, reading, mine = _Seen(ask.tf, frames.get(ask.tf) or [], ask.bars, frames["1D"], closed, now), Reading(), cells[ask.tf]
    rules.unread(cells, reading, "TA_MACD_CROSS_001")
    if mine["status"] == "OK":
        reading.findings += [f for f in (rules.macd_cross(mine, ask.tf, macd.RECENT), rules.macd_histogram(mine, ask.tf)) if f]
    score = mtf_score.score(macd, cells)
    reading.findings += [f for f in (rules.score_parts(score),) if f]
    return _finish("ta.macd", "MACD", symbol, ask, seen, reading, _frames_left_out(score), cfg, now)


def read_bands(symbol: str, ask: StockIn, frames: dict[str, list[Candle]], closed: Collection[str], now: datetime) -> dict:
    cfg, cells = settings.defaults(), {}
    for tf in TIMEFRAMES:
        m = engine.metrics(frames.get(tf) or [], tf in INTRADAY)
        s = classify.classify(m)
        cells[tf] = {"status": m["status"], "signal": s["class"], "direction": s["direction"], "detail": s["detail"], "metrics": {**m, "volume_flag": s["volume"], "extended": s["extended"]}}
    seen, reading, mine = _Seen(ask.tf, frames.get(ask.tf) or [], ask.bars, frames["1D"], closed, now), Reading(), cells[ask.tf]
    rules.unread(cells, reading, "TA_BB_POSITION_001")
    if mine["status"] == "OK":
        m = mine["metrics"]
        width = rules.bands_width(m, ask.tf)
        reading.asked.append("how wide the bands are against the past")
        if width is None:
            reading.gaps.append(Gap("TA_BB_WIDTH_001", "how wide the bands are against the past", "too few candles are stored"))
        reading.findings += [f for f in (rules.bands_position(m, ask.tf, classify.LABELS[mine["signal"]]), width, rules.bands_breakout(m, {"class": mine["signal"], "detail": mine["detail"]}, ask.tf), rules.volume_ratio(m, ask.tf)) if f]
    score = bands_score.score(cells)
    reading.findings += [f for f in (rules.score_parts(score),) if f]
    return _finish("ta.bollinger", "Bollinger Bands", symbol, ask, seen, reading, _frames_left_out(score), cfg, now)


def read_elliott(symbol: str, ask: ElliottIn, row: dict | None, past: dict | None, frames: dict[str, list[Candle]], closed: Collection[str], now: datetime) -> dict:
    """`row` is the stored count, `past` the stored test of such readings."""
    cfg, reading, limits = settings.defaults(), Reading(), []
    seen = _Seen(ask.tf, frames.get(ask.tf) or [], ask.bars, frames["1D"], closed, now)
    reading.asked.append("Elliott count")
    if row and row["status"] == "OK":
        reading.findings += [f for f in (count_rules.count(row), count_rules.second(row, CLOSE_CALL), count_rules.baseline(past, cfg["ew_errors"])) if f]
        since = sum(1 for c in (frames.get(ask.tf) or []) if c.complete and _iso(c.start) > row["last_completed"])
        if since:
            limits.append(f"The count was made before the last {since} completed {'candle' if since == 1 else 'candles'}.")
    else:
        why = "this timeframe has not been scanned for this stock" if not row else "no count passes the rules" if row["status"] == "NO_COUNT" else "there is too little price history"
        reading.gaps.append(Gap("EW_COUNT_001", "Elliott count", why, missing=False))
        if row and row["state"] == "INVALIDATED":
            limits.append("The app’s earlier count failed, and nothing has replaced it.")
    return _finish("ta.elliott", "Elliott Wave", symbol, ask, seen, reading, limits, cfg, now)


def _stock(db: Session, symbol: str):
    stock = resolve(db, symbol)
    if stock is None or not stock.id.startswith("NSE:"):
        raise NotFound(f"{symbol} is not an NSE stock in the app")
    return stock


def indicator(db: Session, page: str, ask: StockIn, now: datetime | None = None) -> dict:
    now, stock = now or datetime.now(IST), _stock(db, ask.symbol)
    read = {"rsi": read_rsi, "macd": read_macd, "bollinger": read_bands}[page]
    return read(stock.symbol, ask, cd.all_timeframes(db, stock.id, now), closed_days(), now)


def elliott(db: Session, ask: ElliottIn, now: datetime | None = None) -> dict:
    now, stock = now or datetime.now(IST), _stock(db, ask.symbol)
    found = db.execute(text("select * from elliott_scan where stock_id = :s and timeframe = :tf"), {"s": stock.id, "tf": ask.tf}).first()
    row, past = dict(found._mapping) if found else None, None
    if row and row["status"] == "OK":
        first = row["reading"]["primary"]
        if key := count_rules.tested(first["setup"], first["state"]):
            got = db.execute(text("select * from elliott_baseline where timeframe = :tf and setup = :k and direction = :d and grp = 'all'"), {"tf": ask.tf, "k": key, "d": first["direction"]}).first()
            past = dict(got._mapping) if got else None
    frames = cd.all_timeframes(db, stock.id, now, with_intraday=ask.tf in elliott_scan.INTRADAY, tfs={ask.tf, "1D"}, days=elliott_scan.DAYS)
    return read_elliott(stock.symbol, ask, row, past, frames, closed_days(), now)
