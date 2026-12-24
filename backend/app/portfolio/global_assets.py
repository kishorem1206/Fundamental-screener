"""US-listed shares and crypto: holdings no Indian broker reports (the earlier dashboard's US
Investments and Crypto pages). Entered by hand or from a CSV as ticker, quantity and average cost,
and valued from Yahoo Finance in dollars, then in rupees at today's USD/INR.

Rupee cost: a dollar cost is turned into rupees at today's rate, so the rupee P&L leaves out what the
rupee did. Entering the cost in rupees (what was actually paid) keeps the currency effect in.
Stored as pf_holdings rows with source GLOBAL: INTERNATIONAL for US shares, CRYPTO for crypto, so the
allocation and review pages count them. The columns hold rupees; the dollar figures are in `raw`.
"""
from __future__ import annotations

import csv
import io
import re
import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.infrastructure.database.models import PortfolioHolding
from app.infrastructure.redis.client import cache_get_json, cache_set_json

SOURCE = "GLOBAL"                    # entered on the US & Crypto page
SOURCES = (SOURCE, "INDMONEY", "MANUAL")   # INDMONEY: read from the person's INDmoney account (app/portfolio/indmoney.py)
KINDS = {"US": "INTERNATIONAL", "CRYPTO": "CRYPTO"}
_FX = "USDINR=X"
_TICKER = re.compile(r"^[A-Z0-9][A-Z0-9.\-]{0,14}$")
_CACHE_SECONDS = 300


def yahoo_ticker(kind: str, ticker: str) -> str:
    """AAPL stays AAPL, BRK.B becomes BRK-B (Yahoo's spelling); BTC becomes BTC-USD."""
    t = ticker.strip().upper()
    if not _TICKER.match(t):
        raise ValueError(f"'{ticker}' is not a ticker")
    if kind == "CRYPTO":
        return t if t.endswith("-USD") else f"{t.removesuffix('-INR')}-USD"
    return t.replace(".", "-")


def _quotes(tickers: list[str]) -> dict[str, dict]:
    """Yahoo quotes for these tickers and USD/INR, each kept five minutes."""
    from app.markets.macro.watch import daily_quotes

    wanted = sorted({*tickers, _FX})
    out, missing = {}, []
    for t in wanted:
        hit = cache_get_json(f"pf:global:{t}")
        if hit:
            out[t] = hit
        else:
            missing.append(t)
    if missing:
        fresh = daily_quotes(missing)
        for t, q in fresh.items():
            cache_set_json(f"pf:global:{t}", q, _CACHE_SECONDS)
            out[t] = q
    return out


def _value(h: PortfolioHolding, q: dict | None, usd_inr: float | None) -> None:
    raw = dict(h.raw or {})
    if q and usd_inr:
        raw.update(price_usd=q["value"], day_change_pct=q.get("change_pct"), price_date=q.get("as_of"), usd_inr=usd_inr)
        h.last_price = round(q["value"] * usd_inr, 4)
        h.value = round(float(h.quantity) * q["value"] * usd_inr, 2)
        h.as_of = datetime.now(timezone.utc)
    if raw.get("cost_currency") == "USD" and usd_inr:
        h.avg_price = round(raw["avg_cost"] * usd_inr, 4)
    h.raw = raw


def priced_row(user_id: int, source: str, kind: str, ticker: str, quantity: float, avg_cost: float, cost_currency: str, name: str | None,
               quote: dict, usd_inr: float, extra: dict | None = None) -> PortfolioHolding:
    """A holding valued from Yahoo. `ticker` is already Yahoo's spelling."""
    symbol = ticker.removesuffix("-USD") if kind == "CRYPTO" else ticker
    h = PortfolioHolding(id=str(uuid.uuid4()), user_id=user_id, source=source, symbol=symbol, name=(name or "").strip() or symbol,
                         asset_class=KINDS[kind], class_basis="US-listed share" if kind == "US" else "crypto",
                         quantity=quantity, avg_price=avg_cost if cost_currency == "INR" else None, value=0, as_of=datetime.now(timezone.utc),
                         raw={"kind": kind, "yahoo": ticker, "avg_cost": float(avg_cost), "cost_currency": cost_currency,
                              # the exact rupee cost: quantity and price columns are rounded to 4 places
                              **({"invested_inr": float(quantity) * float(avg_cost)} if cost_currency == "INR" else {}), **(extra or {})})
    _value(h, quote, usd_inr)
    return h


def add(db: Session, user_id: int, kind: str, ticker: str, quantity: float, avg_cost: float, cost_currency: str | None = None,
        name: str | None = None) -> PortfolioHolding:
    kind = kind.upper()
    if kind not in KINDS:
        raise ValueError("kind must be US or CRYPTO")
    cost_currency = (cost_currency or "USD").upper()
    if cost_currency not in ("USD", "INR"):
        raise ValueError("cost currency must be USD or INR")
    if not quantity or quantity <= 0 or avg_cost is None or avg_cost < 0:
        raise ValueError("quantity must be above zero and the average cost zero or more")
    yt = yahoo_ticker(kind, ticker)
    quotes = _quotes([yt])
    if yt not in quotes:
        raise ValueError(f"Yahoo Finance has no price for {yt}" + (". Use the US ticker, e.g. AAPL" if kind == "US" else ". Use the coin's symbol, e.g. BTC"))
    usd_inr = (quotes.get(_FX) or {}).get("value")
    if not usd_inr:
        raise ValueError("Yahoo Finance has no USD/INR rate just now; try again in a minute")
    h = priced_row(user_id, SOURCE, kind, yt, quantity, avg_cost, cost_currency, name, quotes[yt], usd_inr)
    # one row per ticker: adding again replaces it rather than counting it twice
    db.query(PortfolioHolding).filter(PortfolioHolding.user_id == user_id, PortfolioHolding.source == SOURCE, PortfolioHolding.symbol == h.symbol,
                                      PortfolioHolding.asset_class == KINDS[kind]).delete()
    db.add(h)
    db.commit()
    return h


def from_csv(db: Session, user_id: int, text: str) -> dict:
    """Columns: kind (US or CRYPTO), ticker, quantity, avg_cost, and optionally cost_currency (USD or INR) and name."""
    reader = csv.DictReader(io.StringIO(text.lstrip("﻿")))
    heads = {(h or "").strip().lower() for h in reader.fieldnames or []}
    if not {"kind", "ticker", "quantity", "avg_cost"} <= heads:
        raise ValueError("the CSV needs the columns kind, ticker, quantity and avg_cost (cost_currency and name are optional)")
    added, problems = [], []
    for n, row in enumerate(reader, start=2):
        r = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
        if not r.get("ticker"):
            continue
        try:
            h = add(db, user_id, r["kind"], r["ticker"], float(r["quantity"].replace(",", "")), float(r["avg_cost"].replace(",", "")),
                    r.get("cost_currency") or None, r.get("name") or None)
            added.append(h.symbol)
        except ValueError as exc:   # refused before anything is written
            problems.append(f"row {n}: {exc}")
    return {"added": added, "problems": problems}


def refresh(db: Session, user_id: int | None = None) -> int:
    """Today's price for every US share and coin held (one person's, or everyone's for the nightly job)."""
    q = db.query(PortfolioHolding).filter(PortfolioHolding.source.in_((SOURCE, "INDMONEY")))
    if user_id is not None:
        q = q.filter(PortfolioHolding.user_id == user_id)
    rows = q.all()
    if not rows:
        return 0
    rows = [h for h in rows if (h.raw or {}).get("yahoo")]   # rows entered as a value have nothing to follow
    if not rows:
        return 0
    quotes = _quotes([h.raw["yahoo"] for h in rows])
    usd_inr = (quotes.get(_FX) or {}).get("value")
    done = 0
    for h in rows:
        q1 = quotes.get((h.raw or {}).get("yahoo"))
        if q1 and usd_inr:
            _value(h, q1, usd_inr)
            done += 1
    db.commit()
    return done


def _as_entered(h: PortfolioHolding) -> dict:
    """A US or crypto holding entered as a value only (e.g. INDMoney's crypto total, which names no coins): no price to follow."""
    raw = h.raw or {}
    invested = raw.get("invested")
    value = float(h.value)
    return {"id": h.id, "kind": "US" if h.asset_class == "INTERNATIONAL" else "CRYPTO", "symbol": h.symbol or h.name, "name": h.name, "yahoo": None,
            "quantity": None, "avg_cost": None, "cost_currency": None, "price_usd": None, "value_usd": None, "value": value, "invested": invested,
            "pnl": value - invested if invested is not None else None, "pnl_pct": (value / invested - 1) * 100 if invested else None, "pnl_usd": None,
            "day_change_pct": None, "price_date": h.as_of.date().isoformat(), "as_entered": True, "note": h.class_basis, "source": h.source}


def view(db: Session, user_id: int) -> dict:
    refresh(db, user_id)
    return stored(db, user_id)


def stored(db: Session, user_id: int) -> dict:
    """The page's figures as last saved, without asking for new prices."""
    mine = db.query(PortfolioHolding).filter(PortfolioHolding.user_id == user_id, PortfolioHolding.source.in_(SOURCES),
                                             PortfolioHolding.asset_class.in_(list(KINDS.values()))).all()
    rows = [h for h in mine if (h.raw or {}).get("yahoo")]
    out, usd_inr = [_as_entered(h) for h in mine if not (h.raw or {}).get("yahoo")], None
    for h in rows:
        raw = h.raw or {}
        usd_inr = raw.get("usd_inr") or usd_inr
        qty = float(h.quantity or 0)
        value = float(h.value)
        invested = raw.get("invested_inr") or (qty * float(h.avg_price) if h.avg_price is not None else None)
        price_usd = raw.get("price_usd")
        cost_usd = raw["avg_cost"] * qty if raw.get("cost_currency") == "USD" else None
        out.append({"id": h.id, "kind": raw.get("kind"), "symbol": h.symbol, "name": h.name, "yahoo": raw.get("yahoo"), "quantity": qty,
                    "avg_cost": raw.get("avg_cost"), "cost_currency": raw.get("cost_currency"), "price_usd": price_usd,
                    "value_usd": price_usd * qty if price_usd is not None else None, "value": value, "invested": invested,
                    "pnl": value - invested if invested is not None else None, "pnl_pct": (value / invested - 1) * 100 if invested else None,
                    "pnl_usd": price_usd * qty - cost_usd if price_usd is not None and cost_usd is not None else None,
                    "day_change_pct": raw.get("day_change_pct"), "price_date": raw.get("price_date"), "as_entered": False,
                    "note": raw.get("broker"), "source": h.source})
    totals = {}
    for kind in KINDS:
        mine = [r for r in out if r["kind"] == kind]
        inv = [r["invested"] for r in mine if r["invested"] is not None]
        val = sum(r["value"] for r in mine)
        totals[kind] = {"value": val, "invested": sum(inv) if mine else 0, "pnl": val - sum(inv) if mine and len(inv) == len(mine) else None, "count": len(mine)}
    return {"holdings": sorted(out, key=lambda r: -r["value"]), "totals": totals, "usd_inr": usd_inr,
            "source": "Yahoo Finance, latest daily close (today's while the market is open); rupees at today's USD/INR"}
