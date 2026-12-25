"""Gathers what the Setups page shows and hands it to the summary rules (app/insights). Reads only; no model is called. The figures
are the ones the page got from its own route, worked out again from the page's limits."""
from __future__ import annotations

from collections.abc import Collection
from datetime import datetime
from typing import Literal

from pydantic import Field

from app.insights import settings
from app.insights import render as say
from app.insights.contract import Gap, Reading
from app.insights.rules import setups as rules
from app.insights.rules.setups_own import OWN
from app.insights.rules.shared import list_mix, list_sectors

from .explain_screens import INDEX, Symbol, Universe, _In, _record
from .setups.scan import SETUPS
from .setups.settings import CHECK_POINTS, LENGTH_POINTS, TITLES

OWN_LIMITS = "You are seeing your own limits. The past results are for the standard ones."


class SetupIn(_In):
    setup: Literal[*SETUPS]
    limits: dict[str, float] = Field(default_factory=dict, max_length=30)


class SetupStockIn(SetupIn):
    symbol: str = Symbol


class SetupListIn(SetupIn):
    """`shown` names the stocks that pass the page's filters; their statuses are looked up here."""
    shown: list[str] = Field(max_length=6000)
    universe: Universe = "ALL"
    by_sector: bool = False


def stock(ask: SetupStockIn, data: dict, past: dict | None, closed: Collection[str], now: datetime) -> dict:
    """`data` is what the page's route gave it."""
    cfg, reading, name, r, s = settings.defaults(), Reading(asked=["setup"]), data["symbol"], data["reading"], data["limits"]
    if not data["last_trade"]:
        raise LookupError(f"No prices are stored for {name}, so there is nothing to describe")
    limits = [data["break"]["text"]] if data["break"] and r else []
    if not data["traded_last_day"]:
        limits.append(f"It did not trade on the last day. Its last session was {say.day(data['last_trade'])}.")
    if r is None:
        reading.gaps.append(Gap("SU_STATUS_001", "setup", str(data["why_not"] or "it could not be read").rstrip("."), missing=False))
    else:
        vcp, own = rules.is_vcp(r), OWN.get(ask.setup)
        m = SETUPS[ask.setup][1] if own else None                        # a later method brings its own words
        shape = [rules.rest(r, s, m) if r.get("kind") != "pop" and not hasattr(m, "OWN_REST") else None, *own(r, s)] if own else [rules.leader(r, s), rules.rest(r, s), rules.pullbacks(r, s)] if vcp else [rules.rest(r, s), rules.tightness(r, s)]
        found = [rules.status(r, s, m), *rules.failure(r, s, data.get("failure")), *shape, rules.checks(r, m), rules.stop(r, s, m)]
        if r["status"] != "NONE":  # a stock without the setup is not in the list, so its place in it and past breakouts say nothing
            found += [rules.score(r, (CHECK_POINTS, LENGTH_POINTS)), rules.history(past, r, m)]
        reading.findings += [f for f in found if f]
        if not r["eligible"]:
            limits.append(f"It trades less than the limits ask for or costs less, so it is not in the list: a close of {say.grouped(r['close'], 2)} and ₹{say.grouped(r['value_cr'], 1)} crore a day." if vcp or own else f"It moves or trades less than the limits ask for, so it is not in the list: an average daily range of {r['adr_pct']:.1f}% and ₹{say.grouped(r['value_cr'], 1)} crore a day.")
    if ask.limits:
        limits.append(OWN_LIMITS)
    return _record("su.stock", f"{name} · {TITLES[ask.setup]}", name, [data["name"], "Daily candles"], ask.model_dump(), reading, r["as_of"] if r else data["last_trade"], False, limits, cfg, closed, now)


def listing(ask: SetupListIn, data: dict, everyone: list[str | None], index: list[str | None] | None, past: dict | None, closed: Collection[str], now: datetime) -> dict:
    """`everyone` holds the sector of every stock there is, `index` those of the chosen index."""
    if not data["as_of"]:
        raise LookupError("Nothing is scanned yet, so there is nothing to describe")
    cfg, wanted = settings.defaults(), set(ask.shown)
    rows = [r for r in (*data["rows"], *data.get("others", ())) if r["symbol"] in wanted]
    whole, among = (INDEX[ask.universe], index) if index is not None else ("all stocks", everyone)
    found = [list_mix([rules.STATUS[r["status"]] for r in rows], data["read"], cfg), rules.in_view([r["status"] for r in rows]), *list_sectors([r["sector"] for r in rows], among, ask.by_sector, cfg, whole),
             rules.index(data.get("market")), rules.market(data["above_200_pct"], past), rules.history(past)]
    limits = [f"{len(data['left_out'])} stocks are left out because of an unexplained jump in their prices."] if len(data["left_out"]) > 1 else []
    if data["changed"]:
        limits.append(OWN_LIMITS)
    return _record("su.list", "Setups", "", [TITLES[ask.setup]], ask.model_dump(exclude={"shown"}) | {"shown": len(rows)}, Reading([f for f in found if f]), data["as_of"], False, limits, cfg, closed, now)
