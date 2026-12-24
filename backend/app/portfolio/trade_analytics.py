"""A person's trade analytics: what the earlier Zerodha dashboard's /analytics routes answered,
built on this app's data instead of a separate database and Kite's history calls.

  Trades       pf_trades, restated for every split and bonus NSE recorded after the trade
               (nse_corporate_actions), so a bonus does not look like shares from nowhere.
  Holdings     the person's broker holdings (pf_holdings) are the list of what is held; the
               tradebook's weighted average cost is the cost, as Kite shows it.
  Prices       the app's price store (today's live candle while the market is open); ETFs,
               which are not in it, from Yahoo once a day.
  Sector, size this app's classification of every listed stock; ETFs by their AMFI category.
  Daily value  rebuilt for every trading day from the trades and the stored closes.
  Benchmarks   the same cash on the same dates put into Nifty 50, Nifty Next 50, Nifty
               Midcap 150 and Nifty Smallcap 250 from the stored index closes.
  Dividends    estimated: shares held on each ex-date times the dividend NSE recorded.
"""
from __future__ import annotations

from bisect import bisect_right
from collections import defaultdict
from dataclasses import replace
from types import SimpleNamespace
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.infrastructure.database.models import PortfolioHolding, PortfolioTrade, Stock
from app.portfolio import trade_engine as te

IST = ZoneInfo("Asia/Kolkata")
BENCHMARKS = ["Nifty 50", "Nifty Next 50", "Nifty Midcap 150", "Nifty Smallcap 250"]
_CAP = {"LARGE_CAP": "Large Cap", "MID_CAP": "Mid Cap", "SMALL_CAP": "Small Cap"}
SECONDARY = "ZERODHA_SECONDARY"   # the person's own Zerodha secondary demat, uploaded from Console (importers.SECONDARY)
BROKER_HOLDINGS = ("KITE", SECONDARY, "DHAN", "UPSTOX", "GROWW", "DHAN_CSV", "ZERODHA_CSV", "CSV")


def today() -> date:
    return datetime.now(IST).date()


def broker_symbol(sym: str) -> str:
    return sym.upper().replace("-EQ", "").replace("-BE", "")


def moved_to_secondary(db: Session, user_id: int, result: te.FifoResult) -> dict[str, float]:
    """Shares that left the primary demat by off-market transfer and now sit in the person's own secondary
    demat: per symbol, the smaller of what the transfers took and what the secondary demat holds. They are
    still the person's, so a check of the trades against the broker counts them as held. The transfer itself
    stays: FIFO runs per demat, so later sales in the primary demat never draw on these lots."""
    there: dict[str, float] = defaultdict(float)
    for sym, qty in db.query(PortfolioHolding.symbol, PortfolioHolding.quantity).filter(
            PortfolioHolding.user_id == user_id, PortfolioHolding.source == SECONDARY, PortfolioHolding.symbol.isnot(None)):
        there[broker_symbol(sym)] += float(qty or 0)
    if not there:
        return {}
    moved: dict[str, float] = defaultdict(float)
    for lot in result.lots:
        if lot.transfer:
            moved[lot.symbol] += lot.qty
    return {s: min(q, there[s]) for s, q in moved.items() if there.get(s, 0) > 0}


# ── Trades ────────────────────────────────────────────────────────────────────

def load(db: Session, user_id: int, symbol: str | None = None, extra: list | None = None, pending: bool = False) -> list[te.Trade]:
    """Equity trades and opening lots, oldest first, restated for later splits and bonuses.
    Opening lots (IPO allotments, older holdings, transfers: app/portfolio/reconcile.py) come in as
    purchases of kind OPENING, never as trades. One of unknown cost comes in only with `pending`, for
    the matching (realised): everything that uses prices or cash flows leaves it out.
    `extra`: rows not stored yet (an import's preview), in the same shape, added before restating.
    Approved corporate events (pf_corporate_events): a RENAME moves the old symbol's rows to the new one; the
    others come in as markers that trade_engine applies on their date. With `symbol`, the companies it came
    from (a demerger's parent, a merged company) stay in, because its lots are built from theirs: callers
    keep only the stock's own results (realised(), covered(symbol))."""
    from app.infrastructure.database.models import PortfolioOpeningLot

    q = db.query(PortfolioTrade).filter(PortfolioTrade.user_id == user_id)   # every stock: a rename joins symbols, so `symbol` filters at the end
    rows = [r for r in q.order_by(PortfolioTrade.trade_date, PortfolioTrade.id) if (r.segment or "EQ") in ("EQ", "")]
    rows += [r for r in (extra or []) if (r.segment or "EQ") in ("EQ", "")]
    lots = db.query(PortfolioOpeningLot).filter(PortfolioOpeningLot.user_id == user_id, PortfolioOpeningLot.deleted_at.is_(None))
    lots = list(lots)
    opening = [lot for lot in lots if lot.source_type != "TRANSFER_OUT" and (pending or lot.price is not None)]
    rows += [SimpleNamespace(id=-lot.id, symbol=lot.symbol, trade_date=lot.acquired_on, trade_type="BUY", quantity=lot.quantity,
                             price=lot.price if lot.price is not None else 0, isin=lot.isin, stock_id=lot.stock_id, executed_at=None,
                             trade_id=None, kind="OPENING", pending=lot.price is None) for lot in opening]
    # shares that left by off-market transfer: they take lots at cost (trade_engine.fifo), never a sale
    rows += [SimpleNamespace(id=-lot.id, symbol=lot.symbol, trade_date=lot.acquired_on, trade_type="SELL", quantity=lot.quantity, price=0,
                             isin=lot.isin, stock_id=lot.stock_id, executed_at=None, trade_id=None, kind="TRANSFER", pending=False)
             for lot in lots if lot.source_type == "TRANSFER_OUT"]
    renamed, events = approved_events(db, user_id)
    isin_of: dict[str, str] = {}
    for r in rows:                       # a row with no ISIN takes its symbol's (one DEVYANI row in Zerodha's file has none)
        if r.isin and r.symbol not in isin_of:
            isin_of[r.symbol] = r.isin
    ids = sorted({r.stock_id for r in rows if r.stock_id})
    actions: dict[str, list[tuple[date, float, str]]] = defaultdict(list)
    if ids:
        for sid, ex, factor, purpose in db.execute(text(
                "select stock_id, ex_date, adjustment_factor, purpose from nse_corporate_actions where stock_id = any(:ids) "
                "and action_type in ('SPLIT', 'BONUS') and adjustment_factor <> 1 and ex_date <= :t order by ex_date"), {"ids": ids, "t": today()}):
            actions[sid].append((ex, float(factor), purpose))
    out = []
    for r in rows:
        t = te.Trade(r.id, _follow(renamed, r.symbol), r.trade_date, r.trade_type, float(r.quantity), float(r.price), r.isin or isin_of.get(r.symbol), r.stock_id,
                     at=r.executed_at, ref=r.trade_id, kind=getattr(r, "kind", "TRADE"), pending=getattr(r, "pending", False),
                     exchange=(getattr(r, "exchange", None) or None))
        later = [a for a in actions.get(r.stock_id, []) if a[0] > r.trade_date]
        if later:
            factor = 1.0
            for _, f, _ in later:
                factor *= f
            t = replace(t, qty=t.qty / factor, price=t.price * factor, adjusted=", ".join(f"{p} ({ex})" for ex, _, p in later))
        out.append(t)
    events = [replace(e, symbol=_follow(renamed, e.symbol), new_symbol=e.new_symbol and _follow(renamed, e.new_symbol)) for e in events]
    out += [te.marker(e) for e in events]
    if symbol:
        group = linked(symbol.upper(), events)
        out = [t for t in out if t.symbol in group]
    return te.chronological(out)    # opening lots and events in date order with the trades, not after them


def _follow(renamed: dict[str, str], symbol: str) -> str:
    seen = set()
    while symbol in renamed and symbol not in seen:      # a chain of renames, never a loop
        seen.add(symbol)
        symbol = renamed[symbol]
    return symbol


def approved_events(db: Session, user_id: int) -> tuple[dict[str, str], list[te.Event]]:
    """The person's approved corporate events: ({old symbol: new symbol} for renames, the others for the engine)."""
    from app.infrastructure.database.models import PortfolioCorporateEvent as Ev

    renamed: dict[str, str] = {}
    events: list[te.Event] = []
    for e in db.query(Ev).filter(Ev.user_id == user_id, Ev.status == "APPROVED").order_by(Ev.effective_on, Ev.id):
        if e.event_type == "RENAME":
            if e.new_symbol and e.new_symbol != e.symbol:
                renamed[e.symbol] = e.new_symbol
            continue
        if e.event_type not in ("DEMERGER", "MERGER", "DELISTING", "BUYBACK"):
            continue                         # IPO and EXISTING rows only record a rejected proposal
        events.append(te.Event(e.id, e.event_type, e.symbol, e.effective_on, e.new_symbol, float(e.ratio) if e.ratio is not None else 1.0,
                               float(e.cost_share) if e.cost_share is not None else 1.0, float(e.price) if e.price is not None else 0.0,
                               float(e.quantity) if e.quantity is not None else None))
    return renamed, events


def linked(symbol: str, events: list[te.Event]) -> set[str]:
    """The stock and every company its lots came from through a demerger or merger."""
    group = {symbol}
    grew = True
    while grew:
        grew = False
        for e in events:
            if e.type in ("DEMERGER", "MERGER") and e.new_symbol in group and e.symbol not in group:
                group.add(e.symbol)
                grew = True
    return group


def realised(db: Session, user_id: int, symbol: str | None = None) -> te.Realised:
    """Realised P&L, first in, first out, over trades and every opening lot (those of unknown cost too,
    so a sale they cover is pending rather than unmatched). With `symbol`, that stock's results only."""
    r = te.realise(load(db, user_id, symbol, pending=True))
    if symbol:
        s = symbol.upper()
        r.matches = [m for m in r.matches if m.symbol == s]
        r.open_lots = [x for x in r.open_lots if x.symbol == s]
        r.unmatched_sells = [t for t in r.unmatched_sells if t.symbol == s]
        r.negative_inventory = [x for x in r.negative_inventory if x == s]
        r.pending_cost = [(t, q) for t, q in r.pending_cost if t.symbol == s]
        r.pending_held = {k: v for k, v in r.pending_held.items() if k == s}
    return r


def in_range(d: date, start: date | None, end: date | None) -> bool:
    return (start is None or d >= start) and (end is None or d <= end)


# ── Classification ────────────────────────────────────────────────────────────

def classify(db: Session, trades: list[te.Trade], extra: list[tuple[str, str | None, str | None]] = ()) -> dict[str, dict]:
    """{symbol: {sector, market_cap, name, stock_id, kind}} for every symbol traded or held."""
    from app.portfolio import amfi

    seen: dict[str, tuple[str | None, str | None]] = {}
    for t in trades:
        seen.setdefault(t.symbol, (t.stock_id, t.isin))
    for symbol, sid, isin in extra:
        if symbol not in seen or (sid and not seen[symbol][0]):
            seen[symbol] = (sid, isin)
    stocks = {s.id: s for s in db.query(Stock).filter(Stock.id.in_([sid for sid, _ in seen.values() if sid]))} if seen else {}
    out = {}
    for symbol, (sid, isin) in seen.items():
        s = stocks.get(sid)
        if s is not None:
            out[symbol] = {"sector": s.sector or "Others", "industry": s.basic_industry or s.industry, "market_cap": _CAP.get(s.market_cap_category or "", "Small Cap"),
                           "name": s.company_name, "stock_id": s.id, "kind": "STOCK"}
            continue
        fund = amfi.lookup(db, isin) if isin and isin.startswith("INF") else None
        name = fund.scheme_name if fund else symbol
        if fund or (isin or "").startswith("INF") or symbol.endswith(("BEES", "ETF", "IETF")):
            liquid = "LIQUID" in f"{symbol} {name}".upper() or (fund is not None and fund.asset_class == "DEBT")
            gold = fund is not None and fund.asset_class == "GOLD"
            out[symbol] = {"sector": "ETF", "industry": "Gold" if gold else "Liquid" if liquid else (fund.asset_class.title().replace("_", " ") if fund else "ETF"),
                           "market_cap": "Liquid" if liquid else "ETF", "name": name, "stock_id": None, "kind": "ETF"}
        else:
            out[symbol] = {"sector": "Others", "industry": None, "market_cap": "Small Cap", "name": symbol, "stock_id": None, "kind": "UNLISTED"}
    return out


# ── Prices ────────────────────────────────────────────────────────────────────

def _yahoo_history(symbols: list[str], start: date) -> dict[str, dict[str, float]]:
    """Daily closes for symbols not in the price store (ETFs), from Yahoo, kept a few hours."""
    from app.infrastructure.redis.client import cache_get_json, cache_set_json

    out, missing = {}, []
    for s in symbols:
        hit = cache_get_json(f"pf:etf:{s}:{start}")
        if hit is not None:
            out[s] = hit
        else:
            missing.append(s)
    if missing:
        import yfinance as yf

        try:
            frame = yf.download([f"{s}.NS" for s in missing], start=start.isoformat(), interval="1d", auto_adjust=False,
                                group_by="ticker", progress=False, threads=False)
        except Exception:  # noqa: BLE001 — without Yahoo, ETFs are valued at cost
            frame = None
        for s in missing:
            closes: dict[str, float] = {}
            try:
                col = frame[f"{s}.NS"]["Close"] if len(missing) > 1 else frame["Close"]
                col = col.iloc[:, 0] if hasattr(col, "columns") else col
                closes = {d.date().isoformat(): float(v) for d, v in col.dropna().items()}
            except Exception:  # noqa: BLE001
                pass
            out[s] = closes
            cache_set_json(f"pf:etf:{s}:{start}", closes, 6 * 3600)
    return out


def history(db: Session, cls: dict[str, dict], start: date) -> dict[str, tuple[list[date], list[float]]]:
    """{symbol: (dates, closes)} from `start`, sorted, for every symbol in `cls`."""
    ids = {v["stock_id"]: s for s, v in cls.items() if v["stock_id"]}
    out: dict[str, tuple[list[date], list[float]]] = {}
    if ids:
        series: dict[str, list[tuple[date, float]]] = defaultdict(list)
        for sid, d, c in db.execute(text("select stock_id, bar_date, close from price_bars_daily where stock_id = any(:ids) and bar_date >= :s "
                                         "order by bar_date"), {"ids": list(ids), "s": start}):
            series[ids[sid]].append((d, float(c)))
        out.update({s: ([d for d, _ in rows], [c for _, c in rows]) for s, rows in series.items()})
    others = [s for s, v in cls.items() if v["kind"] == "ETF"]
    for s, closes in _yahoo_history(others, start).items():
        days = sorted(closes)
        out[s] = ([date.fromisoformat(d) for d in days], [closes[d] for d in days])
    return out


def close_on(series: tuple[list[date], list[float]] | None, d: date) -> float | None:
    """The last close on or before `d`."""
    if not series or not series[0]:
        return None
    i = bisect_right(series[0], d)
    return series[1][i - 1] if i else None


_NSE_MINUTE_AGE = timedelta(minutes=10)   # the live feed reads NSE every minute while open, every 5 minutes otherwise


def _nse_minute() -> dict[str, dict]:
    """{symbol: {last, previous}} from the live price feed's latest NSE reading (app/prices/live.py), when it is
    recent; {} when the feed is not running in this process or its reading is old."""
    from app.prices.live import feed

    snap, at = feed.snap, feed.snap_at
    if not snap or at is None or datetime.now(ZoneInfo("Asia/Kolkata")) - at > _NSE_MINUTE_AGE:
        return {}
    return snap.get("stocks") or {}


def quotes(db: Session, cls: dict[str, dict], held: dict[str, PortfolioHolding] | None = None) -> dict[str, dict]:
    """{symbol: {ltp, previous}}: the price store's latest close and the one before it (previous only
    when both are the market's last two sessions; the live feed keeps today's row moving every minute);
    for what the store does not have (ETFs, gold funds), NSE's latest minute reading from the live feed,
    else a broker's own last price, else Yahoo's daily close."""
    out: dict[str, dict] = {}
    ids = {v["stock_id"]: s for s, v in cls.items() if v["stock_id"]}
    # the market's last two sessions (Nifty 50's stored days): a stock's day change counts only when its two
    # prices are for exactly those sessions, so a gap in the store never passes an older day off as today's
    sessions = [d for (d,) in db.execute(text("select bar_date from index_bars_daily where index_name = 'Nifty 50' order by bar_date desc limit 2"))]
    if ids:
        for sid, closes, days in db.execute(text(
                "select stock_id, (array_agg(close order by bar_date desc))[1:2], (array_agg(bar_date order by bar_date desc))[1:2] "
                "from price_bars_daily where stock_id = any(:ids) and bar_date >= current_date - 20 group by stock_id"), {"ids": list(ids)}):
            current = len(sessions) == 2 and len(days) == 2 and days[0] == sessions[0] and days[1] == sessions[1]
            out[ids[sid]] = {"ltp": float(closes[0]), "previous": float(closes[1]) if current else None, "as_of": days[0]}
    nse = _nse_minute()
    for s, v in cls.items():
        if s in out:
            continue
        q = nse.get(s)
        if q and q.get("last"):          # ETFs and gold funds: not in the price store, but in NSE's minute reading
            out[s] = {"ltp": q["last"], "previous": q.get("previous")}
            continue
        h = (held or {}).get(s)
        raw = (h.raw or {}) if h is not None else {}
        if h is not None and h.last_price:
            prev = raw.get("close_price")
            out[s] = {"ltp": float(h.last_price), "previous": float(prev) if prev else None}
        elif v["kind"] == "ETF":
            series = history(db, {s: v}, today() - timedelta(days=15)).get(s)
            if series and series[1]:
                out[s] = {"ltp": series[1][-1], "previous": series[1][-2] if len(series[1]) > 1 else None}
    return out


# ── Holdings ──────────────────────────────────────────────────────────────────

def holdings(db: Session, user_id: int, by_account: bool = False) -> dict:
    """What is held now: the broker's holdings say which stocks, how many and at what average cost (the
    tradebook's cost only where the broker gives none). One row per stock; with `by_account`, a stock also
    held in the secondary demat gets a second row for it (account "SECONDARY"), as Kite lists them."""
    trades = load(db, user_id)
    wac = realised(db, user_id)
    book = {lot.symbol: lot for lot in wac.open_lots}
    broker_rows = db.query(PortfolioHolding).filter(PortfolioHolding.user_id == user_id, PortfolioHolding.source.in_(BROKER_HOLDINGS),
                                                    PortfolioHolding.symbol.isnot(None), PortfolioHolding.quantity.isnot(None)).all()
    Key = tuple[str, str]                               # (symbol, "SECONDARY" or "")
    held: dict[str, PortfolioHolding] = {}
    keys: dict[Key, None] = {}
    broker_qty: dict[Key, float] = defaultdict(float)
    broker_cost: dict[Key, float] = defaultdict(float)
    costed_qty: dict[Key, float] = defaultdict(float)   # quantity whose average cost the broker gave
    accounts: dict[Key, dict[str, float]] = defaultdict(dict)   # -> {source: quantity}: which account holds it
    for h in broker_rows:
        sym = broker_symbol(h.symbol)
        k = (sym, "SECONDARY" if by_account and h.source == SECONDARY else "")
        held.setdefault(sym, h)
        keys.setdefault(k, None)
        broker_qty[k] += float(h.quantity)
        if h.avg_price:
            broker_cost[k] += float(h.quantity) * float(h.avg_price)
            costed_qty[k] += float(h.quantity)
        accounts[k][h.source] = accounts[k].get(h.source, 0.0) + float(h.quantity)
    from_broker = bool(held)
    moved_since: dict[str, date] = {}                   # the oldest lot the transfers out took: when the secondary demat's shares were bought
    moved_cost: dict[str, tuple[float, float]] = {}     # (quantity, cost) the transfers out took: the cost where Console gives none
    if by_account and any(k[1] for k in keys):
        for lot in te.fifo(trades).lots:
            if lot.transfer:
                moved_since[lot.symbol] = min(moved_since.get(lot.symbol, lot.buy_date), lot.buy_date)
                q, c = moved_cost.get(lot.symbol, (0.0, 0.0))
                moved_cost[lot.symbol] = (q + lot.qty, c + lot.buy_value)
    cls = classify(db, trades, [(s, h.stock_id, h.isin) for s, h in held.items()])
    prices = quotes(db, cls, held)
    rows = []
    for k in (list(keys) if from_broker else [(s, "") for s in book]):
        sym, account = k
        lot = None if account else book.get(sym)
        if from_broker:
            qty_b = broker_qty[k]
            # the broker's quantity is what is held, at the broker's own average cost: its records cover every
            # trade and keep demats apart, where the tradebook can have gaps (sells or buys it has not seen)
            # and mixes demats. The tradebook's average is used only when the broker gives none (a CSV
            # without a cost column); realised P&L, the journal and tax still come from the tradebook.
            qty = qty_b
            uncosted = qty_b - costed_qty[k]
            fill = moved_cost[sym][1] / moved_cost[sym][0] if account and moved_cost.get(sym, (0, 0))[0] else \
                lot.avg_price if lot is not None and lot.qty > 0 else 0.0
            avg = (broker_cost[k] + uncosted * fill) / qty_b if qty_b else 0.0
        else:
            qty, avg = lot.qty, lot.avg_price
        q = prices.get(sym) or {}
        ltp, prev = q.get("ltp"), q.get("previous")
        cost = qty * avg
        value = qty * ltp if ltp else cost
        buy_date = moved_since.get(sym) if account else lot.buy_date if lot else None
        years = (today() - buy_date).days / 365 if buy_date else 0
        c = cls.get(sym, {})
        rows.append({
            "symbol": sym, "account": account or None, "name": c.get("name", sym), "isin": held[sym].isin if sym in held else None,
            "stock_id": c.get("stock_id"), "accounts": accounts.get(k) or None,
            "opening_qty": lot.opening_qty if lot else 0.0, "pending_cost_qty": 0.0 if account else wac.pending_held.get(sym, 0.0),
            "quantity": qty, "avg_cost": avg, "invested_value": cost, "current_value": value, "ltp": ltp,
            "day_change_pct": (ltp - prev) / prev * 100 if ltp and prev else None, "today_pnl": qty * (ltp - prev) if ltp and prev else None,
            "total_pnl": value - cost, "pnl_pct": (value - cost) / cost * 100 if cost else 0.0,
            "cagr": te.cagr(cost, value, years) if years >= 1 else None, "sector": c.get("sector", "Others"), "industry": c.get("industry"),
            "market_cap": c.get("market_cap", "Small Cap"), "kind": c.get("kind"), "buy_date": buy_date.isoformat() if buy_date else None,
            "priced": ltp is not None,
        })
    total_cost = sum(r["invested_value"] for r in rows)
    total_value = sum(r["current_value"] for r in rows)
    for r in rows:
        r["weight"] = r["invested_value"] / total_cost * 100 if total_cost else 0.0
        r["weight_now"] = r["current_value"] / total_value * 100 if total_value else 0.0
    rows.sort(key=lambda r: -r["current_value"])
    return {"holdings": rows, "source": "broker" if from_broker else "tradebook",
            "as_of": max((h.as_of for h in broker_rows), default=None) and max(h.as_of for h in broker_rows).isoformat()}


def distribution(rows: list[dict]) -> dict:
    total = sum(r["invested_value"] for r in rows)
    total_now = sum(r["current_value"] for r in rows)

    def by(key: str) -> list[dict]:
        agg: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0])
        for r in rows:
            agg[r[key]][0] += r["invested_value"]
            agg[r[key]][1] += r["current_value"]
        return sorted(({"label": k, "invested_value": v[0], "current_value": v[1], "weight": v[0] / total * 100 if total else 0.0,
                        "weight_now": v[1] / total_now * 100 if total_now else 0.0} for k, v in agg.items()), key=lambda x: -x["invested_value"])
    return {"by_sector": by("sector"), "by_market_cap": by("market_cap")}


# ── Daily value, rebuilt from the trades ──────────────────────────────────────

def daily(db: Session, user_id: int, trades: list[te.Trade] | None = None) -> dict:
    """Every trading day from the first trade: value of what was held at that day's close,
    its cost, realised P&L so far, estimated dividends so far, and Nifty 50's close."""
    trades, _ = te.covered(trades if trades is not None else load(db, user_id))
    if not trades:
        return {"days": [], "dividends": {"total": 0.0, "by_symbol": {}, "by_year": {}}, "price_basis_corrected": []}
    start, end = trades[0].day, today()
    cls = classify(db, trades)
    prices = history(db, cls, start)
    nifty = dict(db.execute(text("select bar_date, close from index_bars_daily where index_name = 'Nifty 50' and bar_date >= :s order by bar_date"), {"s": start}).all())
    days = sorted(d for d in nifty if d <= end)
    basis = _price_basis(trades, prices)
    divs = _dividend_calendar(db, cls, start)
    state: dict[str, list[list[float]]] = defaultdict(list)   # symbol -> lots still held, oldest first: [qty, price]
    realised = dividends = 0.0
    div_by_symbol: dict[str, float] = defaultdict(float)
    div_by_year: dict[str, float] = defaultdict(float)
    i, out = 0, []
    pending_divs = sorted(divs)
    j = 0
    for d in days:
        while j < len(pending_divs) and pending_divs[j][0] <= d:
            ex, sym, dps = pending_divs[j]
            qty = sum(q for q, _ in state.get(sym, []))
            if qty > 1e-6:
                amount = qty * dps
                dividends += amount
                div_by_symbol[sym] += amount
                div_by_year[te.financial_year(ex)] += amount
            j += 1
        while i < len(trades) and trades[i].day <= d:
            t = trades[i]
            lots = state[t.symbol]
            if t.side == "BUY":
                lots.append([t.qty, t.price])
            else:                                  # first in, first out, as realised P&L
                left = t.qty
                while lots and left > 1e-9:
                    take = min(lots[0][0], left)
                    realised += take * (t.price - lots[0][1])
                    lots[0][0] -= take
                    left -= take
                    if lots[0][0] <= 1e-9:
                        lots.pop(0)
            i += 1
        cost = value = 0.0
        for sym, lots in state.items():
            qty = sum(q for q, _ in lots)
            if qty <= 1e-6:
                continue
            avg = sum(q * p for q, p in lots) / qty
            cost += qty * avg
            close = close_on(prices.get(sym), d)
            value += qty * (close * _factor(basis.get(sym), d) if close else avg)
        if cost > 0 or realised:
            out.append({"date": d.isoformat(), "portfolio_value": value, "invested_value": cost, "pnl": value - cost,
                        "realised": realised, "dividends": dividends, "nifty_close": float(nifty[d])})
    _returns(out)
    return {"days": out, "dividends": {"total": dividends, "by_symbol": dict(sorted(div_by_symbol.items(), key=lambda x: -x[1])),
                                       "by_year": dict(sorted(div_by_year.items()))},
            "price_basis_corrected": sorted(s for s, rows in basis.items() if any(abs(f - 1) > 1e-9 for _, f in rows))}


_BASIS_GAP = 0.25   # NSE's daily price bands stop at 20%, so a trade this far from the day's close means another basis


def _price_basis(trades: list[te.Trade], prices: dict[str, tuple[list[date], list[float]]]) -> dict[str, list[tuple[date, float]]]:
    """{symbol: [(trade date, factor)]}: where the stored close disagrees with what the person
    actually paid or got that day by more than 25% (an adjustment NSE did not record, a rename
    onto another company's history, a demerger's cost split), closes from that trade on are
    scaled to the trade's own price, so the daily value stays on the trades' basis."""
    out: dict[str, list[tuple[date, float]]] = defaultdict(list)
    for t in te.chronological(trades):
        if t.kind not in ("TRADE", "OPENING"):      # an event's cost move or disposal is not a price paid that day
            continue
        close = close_on(prices.get(t.symbol), t.day)
        if not close or not t.price:
            continue
        ratio = t.price / close
        out[t.symbol].append((t.day, ratio if abs(ratio - 1) > _BASIS_GAP else 1.0))
    return out


def _factor(rows: list[tuple[date, float]] | None, d: date) -> float:
    if not rows:
        return 1.0
    i = bisect_right([r[0] for r in rows], d)
    return rows[i - 1][1] if i else rows[0][1]


def _dividend_calendar(db: Session, cls: dict[str, dict], start: date) -> list[tuple[date, str, float]]:
    """(ex-date, symbol, dividend per share in today's share units) for every dividend recorded."""
    ids = {v["stock_id"]: s for s, v in cls.items() if v["stock_id"]}
    if not ids:
        return []
    splits: dict[str, list[tuple[date, float]]] = defaultdict(list)
    for sid, ex, f in db.execute(text("select stock_id, ex_date, adjustment_factor from nse_corporate_actions where stock_id = any(:ids) "
                                      "and action_type in ('SPLIT', 'BONUS') and adjustment_factor <> 1"), {"ids": list(ids)}):
        splits[sid].append((ex, float(f)))
    out = []
    for sid, ex, dps in db.execute(text("select stock_id, ex_date, dividend_per_share from nse_corporate_actions where stock_id = any(:ids) "
                                        "and action_type = 'DIVIDEND' and dividend_per_share > 0 and ex_date >= :s and ex_date <= :t"),
                                   {"ids": list(ids), "s": start, "t": today()}):
        factor = 1.0
        for sx, f in splits.get(sid, []):
            if sx > ex:
                factor *= f
        out.append((ex, ids[sid], float(dps) * factor))
    return out


def _returns(days: list[dict]) -> None:
    """Day return net of money added or taken out, over what was at work that day (yesterday's value
    plus the day's purchases), Nifty's day return, and the difference."""
    for k, d in enumerate(days):
        prev = days[k - 1] if k else None
        if prev is None:
            d.update(day_return_pct=0.0, nifty_day_pct=None, alpha=None, beat_nifty=None)
        else:
            flow = d["invested_value"] - prev["invested_value"] - (d["realised"] - prev["realised"])
            # money put in during the day was at work from its purchase price to the close
            base = prev["portfolio_value"] + max(flow, 0.0)
            d["day_return_pct"] = (d["portfolio_value"] - flow - prev["portfolio_value"]) / base * 100 if base > 0 else 0.0
            d["nifty_day_pct"] = (d["nifty_close"] - prev["nifty_close"]) / prev["nifty_close"] * 100 if prev["nifty_close"] else None
            d["alpha"] = d["day_return_pct"] - d["nifty_day_pct"] if d["nifty_day_pct"] is not None else None
            d["beat_nifty"] = d["alpha"] > 0 if d["alpha"] is not None else None
        total = d["pnl"] + d["realised"]
        d["total_pnl"] = total
        d["total_return_pct"] = total / d["invested_value"] * 100 if d["invested_value"] > 0 else 0.0


# ── Benchmarks ────────────────────────────────────────────────────────────────

def benchmarks(db: Session, trades: list[te.Trade], portfolio_xirr: float | None, daily_rows: list[dict]) -> list[dict]:
    """For each index: the XIRR the same cash would have earned in it (every buy buys the index at
    that day's close, every sale sells it), its plain CAGR over the same years, and beta and
    tracking error from the daily returns."""
    if not trades:
        return []
    start, end = trades[0].day, today()
    rows = db.execute(text("select index_name, bar_date, close from index_bars_daily where index_name = any(:n) and bar_date >= :s order by bar_date"),
                      {"n": BENCHMARKS, "s": start}).all()
    series: dict[str, tuple[list[date], list[float]]] = {}
    for name, d, c in rows:
        series.setdefault(name, ([], []))
        series[name][0].append(d)
        series[name][1].append(float(c))
    port = {r["date"]: r["day_return_pct"] for r in daily_rows[1:]}
    out = []
    for name in BENCHMARKS:
        s = series.get(name)
        if not s or not s[0]:
            continue
        units, flows = 0.0, []
        for t in te.covered(trades)[0]:
            if t.kind == "EVENT":                  # a demerger or merger's cost move: no money in or out
                continue
            px = close_on(s, t.day)
            if not px:
                continue
            amount = t.qty * t.price
            if t.side == "BUY":
                units += amount / px
                flows.append((t.day, -amount))
            else:
                units -= min(units, amount / px)
                flows.append((t.day, amount))
        last = s[1][-1]
        if units * last > 0:
            flows.append((end, units * last))
        bench_xirr = te.xirr_solve(flows)
        years = (s[0][-1] - s[0][0]).days / 365
        rets = {s[0][k].isoformat(): (s[1][k] / s[1][k - 1] - 1) * 100 for k in range(1, len(s[0]))}
        pairs = [(port[d], rets[d]) for d in port if d in rets]
        beta = tracking = None
        if len(pairs) > 20:
            pm = sum(p for p, _ in pairs) / len(pairs)
            bm = sum(b for _, b in pairs) / len(pairs)
            var = sum((b - bm) ** 2 for _, b in pairs)
            beta = sum((p - pm) * (b - bm) for p, b in pairs) / var if var else None
            diff = [p - b for p, b in pairs]
            dm = sum(diff) / len(diff)
            tracking = (sum((x - dm) ** 2 for x in diff) / (len(diff) - 1)) ** 0.5 * (252 ** 0.5)
        out.append({"name": name, "xirr": bench_xirr, "cagr": te.cagr(s[1][0], last, years), "value_now": units * last,
                    "alpha": portfolio_xirr - bench_xirr if portfolio_xirr is not None and bench_xirr is not None else None,
                    "beta": beta, "tracking_error": tracking, "from": s[0][0].isoformat(), "to": s[0][-1].isoformat()})
    return out


def current_prices(db: Session, user_id: int) -> tuple[dict[str, float], list[dict]]:
    h = holdings(db, user_id)["holdings"]
    return {r["symbol"]: r["ltp"] for r in h if r["ltp"]}, h


def unrealised(rows: list[dict]) -> float:
    return sum(r["total_pnl"] for r in rows if r["priced"])

