"""Trade reconciliation: the exceptions the FIFO ledger finds, and opening lots to resolve them.

Exceptions:
  UNMATCHED_SELL      a sale with no purchase or opening lot left to match (an IPO allotment sold, a
                      holding from before the tradebook, shares transferred in). Adds no profit.
  HELD_NOT_BOUGHT     the broker holds more than the trades and lots leave: shares still held that were
                      never bought in the tradebook (an IPO not yet sold, an older holding).
  PENDING_COST        an opening lot entered without a cost: left out of realised P&L and tax.
  PARTIAL             a sale matched only in part (shown with its stock).
Each is resolved by an opening lot of the right source type. A lot is never a trade: it lives in
pf_opening_lots, every create, edit and delete is audited, and the FIFO ledger is rebuilt after each.
A missing cost is never taken as zero: it stays PENDING COST BASIS until entered (only a corporate
action, such as a bonus, can carry a cost of zero).
"""
from __future__ import annotations

import re
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.infrastructure.database.models import (PortfolioFifoAllocation, PortfolioHolding, PortfolioOpeningLot, PortfolioOpeningLotAudit,
                                                PortfolioTrade, Stock)
from app.portfolio import fifo_ledger
from app.portfolio.tradebook import match

SOURCE_TYPES = {"IPO": "IPO allotment", "EXISTING": "Pre-existing demat holding", "TRANSFER": "Transferred from another broker",
                "CORPORATE_ACTION": "Corporate action", "RIGHTS": "Rights issue allotment", "OTHER": "Other opening position",
                "TRANSFER_OUT": "Transferred out (off-market, to another demat or a person)"}
OUT = "TRANSFER_OUT"   # shares leaving, not arriving: they take lots first in, first out at cost, with no gain or loss
_ISIN = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")


class ReconcileError(Exception):
    pass


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _view(lot: PortfolioOpeningLot) -> dict:
    qty = float(lot.quantity)
    price = None if lot.price is None else float(lot.price)
    return {"id": lot.id, "symbol": lot.symbol, "isin": lot.isin, "source_type": lot.source_type, "source_label": SOURCE_TYPES.get(lot.source_type),
            "quantity": qty, "price": price, "cost": None if price is None else round(qty * price, 2),
            "pending_cost": price is None and lot.source_type != OUT,
            "acquired_on": lot.acquired_on.isoformat(), "credited_on": lot.credited_on.isoformat() if lot.credited_on else None, "notes": lot.notes,
            "created_at": lot.created_at.isoformat(), "updated_at": lot.updated_at.isoformat(),
            "deleted_at": lot.deleted_at.isoformat() if lot.deleted_at else None}


def _suggest(listing: date | None, first: date) -> str:
    return "IPO" if listing and listing <= first and (first - listing).days <= 365 else "EXISTING"


def overview(db: Session, user_id: int) -> dict:
    from app.portfolio.trade_analytics import BROKER_HOLDINGS

    stocks = {s.symbol: s for s in db.query(Stock).filter(Stock.is_active.is_(True))}
    isins: dict[str, str] = {}
    for sym, isin in db.query(PortfolioTrade.symbol, PortfolioTrade.isin).filter(PortfolioTrade.user_id == user_id, PortfolioTrade.isin.isnot(None)):
        isins.setdefault(sym, isin)
    rows = db.query(PortfolioFifoAllocation).filter(PortfolioFifoAllocation.user_id == user_id).all()
    unmatched: dict[str, list] = defaultdict(list)
    by_sale: dict[int, set] = defaultdict(set)
    uncovered_transfers: dict[str, float] = defaultdict(float)
    for r in rows:
        if r.sale_kind in ("DELISTING", "BUYBACK"):      # an approved event's disposal (review.py), not a trade
            continue
        if r.sale_kind == OUT:
            if r.lot_kind == "UNMATCHED":
                uncovered_transfers[r.symbol] += float(r.quantity)
            continue
        by_sale[r.sell_trade_pk].add(r.lot_kind)
        if r.lot_kind == "UNMATCHED":
            unmatched[r.symbol].append(r)
    partial = {pk for pk, kinds in by_sale.items() if "UNMATCHED" in kinds and len(kinds) > 1}
    lots = db.query(PortfolioOpeningLot).filter(PortfolioOpeningLot.user_id == user_id).order_by(PortfolioOpeningLot.acquired_on).all()
    live = [lot for lot in lots if lot.deleted_at is None]

    exceptions = []
    for sym, rs in sorted(unmatched.items()):
        first = min(r.sell_date for r in rs)
        first_row = min(rs, key=lambda r: (r.sell_date, r.sell_trade_pk))
        st = stocks.get(sym)
        listing = st.ipo_listing_date if st else None
        exceptions.append({"kind": "UNMATCHED_SELL", "symbol": sym, "isin": isins.get(sym) or (st.isin if st else None), "name": st.company_name if st else sym,
                           "quantity": round(sum(float(r.quantity) for r in rs), 4), "first_date": first.isoformat(), "first_price": float(first_row.sell_price),
                           "proceeds": round(sum(float(r.proceeds) for r in rs), 2), "sales": len(rs),
                           "partial_sales": len({r.sell_trade_pk for r in rs} & partial), "suggested": _suggest(listing, first),
                           "listing_date": listing.isoformat() if listing else None,
                           "default_date": (listing if _suggest(listing, first) == "IPO" else first - timedelta(days=1)).isoformat()})
    # still held at the broker beyond what the trades and lots leave
    from app.portfolio import trade_engine as te
    from app.portfolio.trade_analytics import load

    from app.portfolio.trade_analytics import moved_to_secondary

    trades = load(db, user_id, pending=True)
    result = te.fifo(trades)
    held = {s: sum(q for _, q in v) for s, v in result.held.items()}
    for s, q in moved_to_secondary(db, user_id, result).items():   # transferred to the person's own secondary demat: still theirs
        held[s] = held.get(s, 0.0) + q
    broker: dict[str, float] = defaultdict(float)
    as_of = None
    for sym, qty, at in db.query(PortfolioHolding.symbol, PortfolioHolding.quantity, PortfolioHolding.as_of).filter(
            PortfolioHolding.user_id == user_id, PortfolioHolding.source.in_(BROKER_HOLDINGS), PortfolioHolding.symbol.isnot(None)):
        broker[sym.upper().replace("-EQ", "").replace("-BE", "")] += float(qty or 0)
        as_of = max(as_of, at) if as_of and at else (at or as_of)
    for sym, qty in sorted(broker.items()):
        extra = round(qty - held.get(sym, 0.0), 4)
        if extra > 1e-4 and sym not in unmatched:
            st = stocks.get(sym)
            listing = st.ipo_listing_date if st else None
            first_buy = db.query(PortfolioTrade.trade_date).filter(PortfolioTrade.user_id == user_id, PortfolioTrade.symbol == sym) \
                .order_by(PortfolioTrade.trade_date).first()
            ref = first_buy[0] if first_buy else date.today()
            exceptions.append({"kind": "HELD_NOT_BOUGHT", "symbol": sym, "isin": isins.get(sym) or (st.isin if st else None), "name": st.company_name if st else sym,
                               "quantity": extra, "held_at_broker": qty, "held_by_trades": round(held.get(sym, 0.0), 4), "first_date": None,
                               "suggested": "IPO" if listing and (date.today() - listing).days <= 365 else "EXISTING",
                               "listing_date": listing.isoformat() if listing else None,
                               "default_date": (listing or (ref - timedelta(days=1))).isoformat()})
    # the trades leave more than the broker holds: shares transferred out (or a sale the ledger lacks).
    # Only against a broker's holdings, and not counting the last day's purchases, which Kite lists
    # among holdings from the next trading day
    if broker:
        last_day = as_of.astimezone(timezone(timedelta(hours=5, minutes=30))).date() if as_of else date.today()
        fresh: dict[str, float] = defaultdict(float)
        last_trade: dict[str, date] = {}
        for t in trades:
            if te.is_marker(t):
                continue
            if t.side == "BUY" and t.kind == "TRADE" and t.day >= last_day:
                fresh[t.symbol] += t.qty
            last_trade[t.symbol] = max(last_trade.get(t.symbol, t.day), t.day)
        for sym, qty in sorted(held.items()):
            surplus = round(qty - broker.get(sym, 0.0) - fresh.get(sym, 0.0), 4)
            if surplus > 1e-4 and sym not in unmatched:
                st = stocks.get(sym)
                exceptions.append({"kind": "NOT_AT_BROKER", "symbol": sym, "isin": isins.get(sym) or (st.isin if st else None),
                                   "name": st.company_name if st else sym, "quantity": surplus, "held_at_broker": broker.get(sym, 0.0),
                                   "held_by_trades": round(qty, 4), "first_date": None, "suggested": OUT,
                                   "default_date": last_trade.get(sym, date.today()).isoformat()})
    for sym, qty in sorted(uncovered_transfers.items()):
        exceptions.append({"kind": "TRANSFER_UNCOVERED", "symbol": sym, "isin": isins.get(sym), "name": sym, "quantity": round(qty, 4), "first_date": None})
    for lot in live:
        if lot.price is None and lot.source_type != OUT:
            exceptions.append({"kind": "PENDING_COST", "symbol": lot.symbol, "isin": lot.isin, "name": lot.symbol, "quantity": float(lot.quantity),
                               "lot_id": lot.id, "source_type": lot.source_type, "first_date": lot.acquired_on.isoformat()})
    pending_sales = sum(float(r.quantity) for r in rows if r.lot_kind == "OPENING" and r.cost is None)
    summary = {
        "pending": len(exceptions), "unmatched_sell_qty": round(sum(e["quantity"] for e in exceptions if e["kind"] == "UNMATCHED_SELL"), 4),
        "ipo_to_enter": sum(1 for e in exceptions if e["kind"] in ("UNMATCHED_SELL", "HELD_NOT_BOUGHT") and e["suggested"] == "IPO"),
        "opening_to_enter": sum(1 for e in exceptions if e["kind"] in ("UNMATCHED_SELL", "HELD_NOT_BOUGHT") and e["suggested"] != "IPO"),
        "missing_cost": sum(1 for e in exceptions if e["kind"] == "PENDING_COST"), "pending_cost_sold_qty": round(pending_sales, 4),
        "partial_sales": len(partial), "completed": sum(1 for lot in live if lot.price is not None or lot.source_type == OUT),
        "transfers_to_enter": sum(1 for e in exceptions if e["kind"] == "NOT_AT_BROKER"),
    }
    # the review queue (review.py): proposals that would resolve these, each waiting for the person's decision
    from app.portfolio import review

    queue = review.proposals(db, user_id)
    by_symbol: dict[str, str] = {}
    for item in queue["items"]:
        for sym in (item["symbol"], item.get("new_symbol")):
            if sym:
                by_symbol.setdefault(sym, item["id"])
    for e in exceptions:
        e["proposal"] = by_symbol.get(e["symbol"])
    # held back from the review while trading days are missing (review.upload_gap): a trade on one of them,
    # a purchase (held, never bought; sold, no purchase) or a sale (not at the broker), probably explains it
    waiting = {w["symbol"]: w["why"] for w in queue.get("waiting", [])}
    for e in exceptions:
        if e["kind"] in ("UNMATCHED_SELL", "HELD_NOT_BOUGHT") and e["symbol"] in waiting:
            e["waiting"] = waiting[e["symbol"]]
        elif e["kind"] == "NOT_AT_BROKER" and queue.get("missing_days"):
            e["waiting"] = review.waiting_note({"days": queue["missing_days"]}).replace("a trade", "a sale")
    summary["to_review"] = queue["total"]
    summary["waiting_for_upload"] = sum(1 for e in exceptions if e.get("waiting"))
    audit = db.query(PortfolioOpeningLotAudit).filter(PortfolioOpeningLotAudit.user_id == user_id).order_by(PortfolioOpeningLotAudit.at.desc()).limit(100).all()
    return {"summary": summary, "exceptions": exceptions, "lots": [_view(lot) for lot in lots], "source_types": SOURCE_TYPES, "review": queue,
            "audit": [{"lot_id": a.lot_id, "action": a.action, "before": a.before, "after": a.after, "at": a.at.isoformat()} for a in audit]}


def _clean(data: dict) -> dict:
    src = str(data.get("source_type") or "").upper()
    if src not in SOURCE_TYPES:
        raise ReconcileError(f"source type must be one of {', '.join(SOURCE_TYPES)}")
    symbol = str(data.get("symbol") or "").strip().upper()
    if not symbol:
        raise ReconcileError("symbol is required")
    isin = (str(data.get("isin") or "").strip().upper()) or None
    if isin and not _ISIN.match(isin):
        raise ReconcileError(f"'{isin}' is not an ISIN")
    try:
        qty = float(data.get("quantity"))
    except (TypeError, ValueError):
        raise ReconcileError("quantity must be a number") from None
    if qty <= 0:
        raise ReconcileError("quantity must be above zero")
    unknown = bool(data.get("cost_unknown"))
    price = data.get("price")
    if unknown or src == OUT:     # a transfer out leaves at the cost of the lots it takes
        price = None
    else:
        try:
            price = float(price)
        except (TypeError, ValueError):
            raise ReconcileError("enter the acquisition price, or mark the cost as not known yet (it is never taken as zero)") from None
        if price < 0 or (price == 0 and src != "CORPORATE_ACTION"):
            raise ReconcileError("the price must be above zero (only a corporate action such as a bonus can carry a cost of zero)")
    try:
        acquired = date.fromisoformat(str(data.get("acquired_on")))
    except ValueError:
        raise ReconcileError("acquisition (allotment) date is required, as YYYY-MM-DD") from None
    if acquired > date.today():
        raise ReconcileError("the acquisition date is in the future")
    credited = None
    if data.get("credited_on"):
        try:
            credited = date.fromisoformat(str(data["credited_on"]))
        except ValueError:
            raise ReconcileError("demat credit date must be YYYY-MM-DD") from None
        if credited < acquired:
            raise ReconcileError("the demat credit date is before the allotment date")
    notes = (str(data.get("notes") or "").strip() or None)
    return {"symbol": symbol, "isin": isin, "source_type": src, "quantity": qty, "price": price, "acquired_on": acquired, "credited_on": credited,
            "notes": notes[:1000] if notes else None}


def _stock_id(db: Session, symbol: str, isin: str | None) -> str | None:
    by_isin = {s.isin: s.id for s in db.query(Stock.isin, Stock.id).filter(Stock.isin == isin)} if isin else {}
    by_symbol = {s.symbol: s.id for s in db.query(Stock.symbol, Stock.id).filter(Stock.symbol == symbol)}
    return match(symbol, isin, by_symbol, by_isin)


def _audit(db: Session, lot: PortfolioOpeningLot, action: str, before: dict | None) -> None:
    db.flush()
    db.add(PortfolioOpeningLotAudit(lot_id=lot.id, user_id=lot.user_id, action=action, before=before,
                                    after=None if action == "DELETE" else _view(lot), at=_now()))


def create_lot(db: Session, user_id: int, data: dict) -> dict:
    v = _clean(data)
    now = _now()
    lot = PortfolioOpeningLot(user_id=user_id, stock_id=_stock_id(db, v["symbol"], v["isin"]), created_at=now, updated_at=now, **v)
    db.add(lot)
    try:
        _audit(db, lot, "CREATE", None)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ReconcileError("the same opening lot (stock, source, date and quantity) is already entered") from None
    ledger = fifo_ledger.rebuild(db, user_id, f"opening lot {lot.id} added ({v['symbol']})")
    return {"lot": _view(lot), "changed_symbols": ledger["changed_symbols"]}


def update_lot(db: Session, user_id: int, lot_id: int, data: dict) -> dict:
    lot = db.query(PortfolioOpeningLot).filter(PortfolioOpeningLot.id == lot_id, PortfolioOpeningLot.user_id == user_id,
                                               PortfolioOpeningLot.deleted_at.is_(None)).first()
    if lot is None:
        raise ReconcileError("no such opening lot")
    before = _view(lot)
    v = _clean({**before, **data})
    for k, val in v.items():
        setattr(lot, k, val)
    lot.stock_id, lot.updated_at = _stock_id(db, v["symbol"], v["isin"]), _now()
    try:
        _audit(db, lot, "UPDATE", before)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ReconcileError("the same opening lot (stock, source, date and quantity) is already entered") from None
    ledger = fifo_ledger.rebuild(db, user_id, f"opening lot {lot.id} edited ({lot.symbol})")
    return {"lot": _view(lot), "changed_symbols": ledger["changed_symbols"]}


def delete_lot(db: Session, user_id: int, lot_id: int) -> dict:
    lot = db.query(PortfolioOpeningLot).filter(PortfolioOpeningLot.id == lot_id, PortfolioOpeningLot.user_id == user_id,
                                               PortfolioOpeningLot.deleted_at.is_(None)).first()
    if lot is None:
        raise ReconcileError("no such opening lot")
    before = _view(lot)
    lot.deleted_at = lot.updated_at = _now()   # kept, so its history stays readable
    _audit(db, lot, "DELETE", before)
    db.commit()
    ledger = fifo_ledger.rebuild(db, user_id, f"opening lot {lot.id} removed ({lot.symbol})")
    return {"removed": lot_id, "changed_symbols": ledger["changed_symbols"]}


def convert_trades(db: Session, user_id: int, trade_pks: list[int], source_type: str, note: str) -> dict:
    """Move purchases that were stored as trades but never happened in Kite (an IPO allotment or a
    demerger's cost split, entered by hand in the earlier dashboard: no exchange trade ID) into opening
    lots. One transaction: each lot keeps the trade's date, quantity and price, its audit row (CONVERT)
    keeps the trade as it was, and the trade is removed. Trades with an exchange trade ID are refused."""
    if source_type not in SOURCE_TYPES:
        raise ReconcileError(f"source type must be one of {', '.join(SOURCE_TYPES)}")
    trades = db.query(PortfolioTrade).filter(PortfolioTrade.user_id == user_id, PortfolioTrade.id.in_(trade_pks)).all()
    if len(trades) != len(set(trade_pks)):
        raise ReconcileError("some of those trades do not exist")
    for t in trades:
        if t.trade_type != "BUY" or (t.trade_id or "").strip():
            raise ReconcileError(f"trade {t.id} is not a purchase without an exchange trade ID")
    isins = {s: i for s, i in db.query(PortfolioTrade.symbol, PortfolioTrade.isin)
             .filter(PortfolioTrade.user_id == user_id, PortfolioTrade.isin.isnot(None), PortfolioTrade.isin != "")}
    now = _now()
    lots = []
    try:
        for t in trades:
            before = {"trade_pk": t.id, "symbol": t.symbol, "isin": t.isin, "trade_date": t.trade_date.isoformat(), "trade_type": t.trade_type,
                      "quantity": float(t.quantity), "price": float(t.price), "source": t.source, "imported_at": t.imported_at.isoformat()}
            isin = t.isin or isins.get(t.symbol)
            lot = PortfolioOpeningLot(user_id=user_id, stock_id=t.stock_id or _stock_id(db, t.symbol, isin), symbol=t.symbol, isin=isin,
                                      source_type=source_type, quantity=t.quantity, price=t.price, acquired_on=t.trade_date,
                                      notes=f"{note} (was trade #{t.id} from {t.source}, no exchange trade ID)"[:500], created_at=now, updated_at=now)
            db.add(lot)
            _audit(db, lot, "CONVERT", before)
            db.delete(t)
            lots.append(lot)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ReconcileError("one of those purchases is already entered as an opening lot") from None
    except Exception:
        db.rollback()
        raise
    symbols = sorted({lot.symbol for lot in lots})
    ledger = fifo_ledger.rebuild(db, user_id, f"{len(lots)} hand-entered purchases moved to opening lots ({', '.join(symbols)})"[:200])
    return {"converted": len(lots), "symbols": symbols, "changed_symbols": ledger["changed_symbols"]}
