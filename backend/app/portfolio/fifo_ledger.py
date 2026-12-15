"""The FIFO allocation ledger: how each sale was matched, first in, first out, to purchases and opening
lots, and the quantity left unmatched. One of the three separate records of the portfolio:

  pf_trades            what actually happened in Kite (imported, immutable)
  pf_opening_lots      shares acquired outside the tradebook (entered by hand, audited)
  pf_fifo_allocations  this ledger: derived from the two above by trade_engine.fifo, the same matching
                       that realised P&L, the journal and tax use

It is rebuilt whole after any change to trades or opening lots, under a per-person lock, and each
rebuild is logged with the stocks whose matches changed, so a change is never silent.
Quantities and prices are restated for later splits and bonuses, as the matching is.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.infrastructure.database.models import PortfolioFifoAllocation, PortfolioFifoRebuild
from app.logger import logger
from app.portfolio import trade_engine as te


def _signature(rows) -> dict[str, tuple]:
    """Per stock, what its matching amounts to: changes here are reported."""
    out: dict[str, list] = defaultdict(lambda: [0.0, 0.0, 0.0])
    for r in rows:
        s = out[r[0]]
        s[0] += float(r[1] or 0)          # quantity matched
        s[1] += float(r[2] or 0)          # realised
        s[2] += float(r[3] or 0) if r[4] == "UNMATCHED" else 0
    return {k: tuple(round(x, 2) for x in v) for k, v in out.items()}


def rebuild(db: Session, user_id: int, reason: str) -> dict:
    """Recompute the person's FIFO ledger and replace it. Commits."""
    from app.portfolio import trade_analytics as ta

    db.execute(text("select pg_advisory_xact_lock(7303, :u)"), {"u": user_id})
    before = _signature(db.query(PortfolioFifoAllocation.symbol, PortfolioFifoAllocation.quantity, PortfolioFifoAllocation.realised,
                                 PortfolioFifoAllocation.quantity, PortfolioFifoAllocation.lot_kind)
                        .filter(PortfolioFifoAllocation.user_id == user_id))
    trades = ta.load(db, user_id, pending=True)
    result = te.fifo(trades)
    sales = {t.id: t for t in trades if t.side == "SELL"} | result.sales
    now = datetime.now(timezone.utc)
    rows = []
    for lot in result.lots:
        sale = sales[lot.sell_id]
        opening = lot.buy_kind == "OPENING"
        cost = None if lot.pending else round(lot.buy_value, 2)
        if lot.transfer:   # shares that left by transfer: at cost, no gain or loss
            rows.append(PortfolioFifoAllocation(
                user_id=user_id, symbol=lot.symbol, sell_trade_pk=None, sale_kind="TRANSFER_OUT", transfer_lot_id=-lot.sell_id,
                lot_kind="OPENING" if opening else "TRADE", buy_trade_pk=None if opening else lot.buy_id, opening_lot_id=-lot.buy_id if opening else None,
                sell_date=lot.sell_date, buy_date=lot.buy_date, quantity=lot.qty, buy_price=None if lot.pending else lot.buy_value / lot.qty if lot.qty else None,
                sell_price=lot.buy_value / lot.qty if lot.qty else 0, cost=cost, proceeds=cost or 0, realised=None if cost is None else 0,
                holding_days=lot.holding_days, computed_at=now, event_id=lot.event_id))
            continue
        disposal = lot.sale_kind in ("DELISTING", "BUYBACK")     # made by an approved event: no trade row behind the sale
        rows.append(PortfolioFifoAllocation(
            user_id=user_id, symbol=lot.symbol, sell_trade_pk=None if disposal else lot.sell_id, sale_kind=lot.sale_kind,
            lot_kind="OPENING" if opening else "TRADE",
            buy_trade_pk=None if opening else lot.buy_id, opening_lot_id=-lot.buy_id if opening else None, sell_date=lot.sell_date,
            buy_date=lot.buy_date, quantity=lot.qty, buy_price=None if lot.pending else lot.buy_value / lot.qty if lot.qty else None,
            sell_price=sale.price, cost=cost, proceeds=round(lot.sell_value, 2), realised=None if cost is None else round(lot.sell_value - cost, 2),
            holding_days=lot.holding_days, computed_at=now, event_id=lot.event_id))
    for t, left in result.unmatched:
        transfer = t.kind == "TRANSFER"
        disposal = t.kind in ("DELISTING", "BUYBACK")
        rows.append(PortfolioFifoAllocation(user_id=user_id, symbol=t.symbol, sell_trade_pk=None if transfer or disposal else t.id,
                                            sale_kind="TRANSFER_OUT" if transfer else t.kind if disposal else "SALE", transfer_lot_id=-t.id if transfer else None,
                                            lot_kind="UNMATCHED", sell_date=t.day, quantity=left, sell_price=t.price,
                                            proceeds=round(left * t.price, 2), computed_at=now, event_id=t.event.id if t.event else None))
    db.query(PortfolioFifoAllocation).filter(PortfolioFifoAllocation.user_id == user_id).delete(synchronize_session=False)
    db.add_all(rows)
    after = _signature((r.symbol, r.quantity, r.realised, r.quantity, r.lot_kind) for r in rows)
    changed = sorted(s for s in set(before) | set(after) if before.get(s) != after.get(s))
    db.add(PortfolioFifoRebuild(user_id=user_id, at=now, reason=reason[:200], allocations=len(rows), changed_symbols=changed[:500]))
    db.commit()
    return {"allocations": len(rows), "changed_symbols": changed}


def rebuild_quietly(db: Session, user_id: int, reason: str) -> None:
    """After an import: a failure here must not undo the import (the ledger is rebuilt on the next change)."""
    try:
        rebuild(db, user_id, reason)
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.warning("fifo ledger: rebuild failed", user_id=user_id, reason=reason, error=str(exc))


def for_stock(db: Session, user_id: int, symbol: str) -> list[dict]:
    """The stored matching of one stock, sale by sale."""
    rows = db.query(PortfolioFifoAllocation).filter(PortfolioFifoAllocation.user_id == user_id, PortfolioFifoAllocation.symbol == symbol.upper()) \
        .order_by(PortfolioFifoAllocation.sell_date, PortfolioFifoAllocation.sell_trade_pk, PortfolioFifoAllocation.buy_date).all()
    num = lambda v: None if v is None else float(v)  # noqa: E731
    return [{"sell_trade_pk": r.sell_trade_pk, "sale_kind": r.sale_kind, "event_id": r.event_id, "transfer_lot_id": r.transfer_lot_id, "lot_kind": r.lot_kind, "buy_trade_pk": r.buy_trade_pk, "opening_lot_id": r.opening_lot_id,
             "sell_date": r.sell_date.isoformat(), "buy_date": r.buy_date.isoformat() if r.buy_date else None, "quantity": num(r.quantity),
             "buy_price": num(r.buy_price), "sell_price": num(r.sell_price), "cost": num(r.cost), "proceeds": num(r.proceeds),
             "realised": num(r.realised), "holding_days": r.holding_days} for r in rows]
