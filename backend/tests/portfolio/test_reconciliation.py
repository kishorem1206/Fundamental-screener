"""Opening lots, the FIFO allocation ledger and the reconciliation page (app/portfolio/reconcile.py,
fifo_ledger.py): IPO allotments and older holdings close sales that have no purchase in the tradebook,
an unknown cost stays pending (never zero), every change is audited and rematched."""
import uuid

import pytest

from app.auth import core
from app.infrastructure.database.models import (AuthUser, PortfolioFifoAllocation, PortfolioFifoRebuild, PortfolioImport, PortfolioOpeningLot,
                                                PortfolioOpeningLotAudit, PortfolioTrade)
from app.portfolio import reconcile as rc, trade_analytics as ta, trade_import as ti
from tests.portfolio.test_trade_import import HEAD, IPO_SALE, f, person

PARTIAL = HEAD + """PREMIERENE,INE0BS701011,2026-04-13,NSE,EQ,EQ,sell,false,10.000000,974.650024,405684057,1200000072442032,2026-04-13T13:42:31
"""
OLD_HOLDING = HEAD + """ITC,INE154A01025,2026-05-04,NSE,EQ,EQ,buy,false,5.000000,400.000000,501,601,2026-05-04T10:00:00
ITC,INE154A01025,2026-05-20,NSE,EQ,EQ,sell,false,12.000000,450.000000,502,602,2026-05-20T10:00:00
"""


def lot(**kw):
    base = {"symbol": "PREMIERENE", "isin": "INE0BS701011", "source_type": "IPO", "quantity": 15, "price": 450, "cost_unknown": False,
            "acquired_on": "2026-04-01", "credited_on": None, "notes": None}
    return {**base, **kw}


def allocations(db, uid, symbol):
    return db.query(PortfolioFifoAllocation).filter_by(user_id=uid, symbol=symbol).order_by(PortfolioFifoAllocation.id).all()


def test_an_ipo_sale_is_an_exception_until_the_allotment_is_entered(db):
    """Scenarios 4 and 5: shares allotted in an IPO and sold; part of the allotment is still held."""
    uid = person(db)
    ti.commit(db, uid, f(IPO_SALE))
    before = rc.overview(db, uid)
    exc = [e for e in before["exceptions"] if e["symbol"] == "PREMIERENE"]
    assert exc[0]["kind"] == "UNMATCHED_SELL" and exc[0]["quantity"] == 10 and before["summary"]["unmatched_sell_qty"] == 10
    assert ta.realised(db, uid).matches == []                         # no profit from a sale with nothing behind it

    out = rc.create_lot(db, uid, lot())
    assert out["changed_symbols"] == ["PREMIERENE"]
    rows = allocations(db, uid, "PREMIERENE")
    assert [(r.lot_kind, float(r.quantity)) for r in rows] == [("OPENING", 10)] and rows[0].opening_lot_id == out["lot"]["id"]
    assert float(rows[0].realised) == pytest.approx(10 * (974.650024 - 450), abs=0.01)
    m = ta.realised(db, uid, "PREMIERENE").matches[0]
    assert m.qty == 10 and m.buy_price == pytest.approx(450) and m.trade_cost == 0     # the lot is not a trade: no broker charges
    held = {lot.symbol: lot.qty for lot in ta.realised(db, uid).open_lots}
    assert held["PREMIERENE"] == pytest.approx(5)                     # fifteen allotted, ten sold
    assert not [e for e in rc.overview(db, uid)["exceptions"] if e["kind"] == "UNMATCHED_SELL"]
    # the lot is not a trade
    assert db.query(PortfolioTrade).filter_by(user_id=uid, symbol="PREMIERENE").count() == 1


def test_an_unknown_cost_is_pending_not_zero(db):
    """Scenario 7: the cost of an older holding is not known yet."""
    uid = person(db)
    ti.commit(db, uid, f(IPO_SALE))
    with pytest.raises(rc.ReconcileError, match="never taken as zero"):
        rc.create_lot(db, uid, lot(price=None))
    with pytest.raises(rc.ReconcileError, match="above zero"):
        rc.create_lot(db, uid, lot(price=0))
    made = rc.create_lot(db, uid, lot(source_type="EXISTING", price=None, cost_unknown=True, quantity=10))
    rows = allocations(db, uid, "PREMIERENE")
    assert rows[0].lot_kind == "OPENING" and rows[0].cost is None and rows[0].realised is None
    r = ta.realised(db, uid)
    assert r.matches == [] and [q for _, q in r.pending_cost] == [10]
    view = rc.overview(db, uid)
    assert [e["kind"] for e in view["exceptions"]] == ["PENDING_COST"] and view["summary"]["missing_cost"] == 1
    # entering the cost later turns it into realised profit, and the change is audited
    rc.update_lot(db, uid, made["lot"]["id"], lot(source_type="EXISTING", price=500, quantity=10))
    assert ta.realised(db, uid).matches[0].profit == pytest.approx(10 * (974.650024 - 500), abs=0.01)
    actions = [a.action for a in db.query(PortfolioOpeningLotAudit).filter_by(lot_id=made["lot"]["id"]).order_by(PortfolioOpeningLotAudit.id)]
    assert actions == ["CREATE", "UPDATE"]


def test_trades_and_an_older_holding_are_matched_first_in_first_out(db):
    """Scenarios 6, 8 and 11: an older holding sits ahead of the purchases; a sale larger than both is
    matched as far as it goes and the rest stays an exception."""
    uid = person(db)
    ti.commit(db, uid, f(OLD_HOLDING))
    rc.create_lot(db, uid, lot(symbol="ITC", isin="INE154A01025", source_type="EXISTING", quantity=4, price=300, acquired_on="2025-01-10"))
    rows = allocations(db, uid, "ITC")
    assert [(r.lot_kind, float(r.quantity)) for r in rows] == [("OPENING", 4), ("TRADE", 5), ("UNMATCHED", 3)]
    exc = [e for e in rc.overview(db, uid)["exceptions"] if e["symbol"] == "ITC"]
    assert exc[0]["kind"] == "UNMATCHED_SELL" and exc[0]["quantity"] == 3 and exc[0]["partial_sales"] == 1
    m = ta.realised(db, uid, "ITC").matches[0]
    assert m.qty == 9 and m.invested == pytest.approx(4 * 300 + 5 * 400) and m.trade_cost == pytest.approx(2000)
    assert rows[0].holding_days > 365                                 # long term for the older lot


def test_removing_a_lot_rematches_and_is_kept_in_the_audit(db):
    uid = person(db)
    ti.commit(db, uid, f(PARTIAL))
    made = rc.create_lot(db, uid, lot())
    gone = rc.delete_lot(db, uid, made["lot"]["id"])
    assert gone["changed_symbols"] == ["PREMIERENE"]
    assert [r.lot_kind for r in allocations(db, uid, "PREMIERENE")] == ["UNMATCHED"]
    stored = db.get(PortfolioOpeningLot, made["lot"]["id"])
    assert stored is not None and stored.deleted_at is not None       # soft delete
    view = rc.overview(db, uid)
    assert [a["action"] for a in view["audit"]][:2] == ["DELETE", "CREATE"]
    reasons = [r.reason for r in db.query(PortfolioFifoRebuild).filter_by(user_id=uid).order_by(PortfolioFifoRebuild.id)]
    assert any("added" in r for r in reasons) and any("removed" in r for r in reasons)


def test_undoing_an_import_rematches_the_ledger(db):
    uid = person(db)
    first = ti.commit(db, uid, f(OLD_HOLDING))
    assert len(allocations(db, uid, "ITC")) == 2                      # five matched, seven unmatched
    ti.undo(db, uid, first["import_id"])
    assert allocations(db, uid, "ITC") == []


def test_the_same_opening_lot_cannot_be_entered_twice():
    """Scenario 10. The duplicate is refused by the database, which rolls the session back, so this
    uses its own session and cleans up after itself."""
    from app.infrastructure.database.client import get_db

    db = get_db()
    u = AuthUser(email=f"lots-{uuid.uuid4().hex[:6]}@example.com", name="T", role="member", status="active", can_use_ai=False,
                 signup_method="admin", created_at=core.now())
    db.add(u)
    db.commit()
    uid = u.id
    try:
        ti.commit(db, uid, f(IPO_SALE))
        rc.create_lot(db, uid, lot())
        with pytest.raises(rc.ReconcileError, match="already entered"):
            rc.create_lot(db, uid, lot())
        assert db.query(PortfolioOpeningLot).filter_by(user_id=uid).count() == 1
    finally:
        db.rollback()
        for model in (PortfolioFifoAllocation, PortfolioFifoRebuild, PortfolioOpeningLotAudit, PortfolioOpeningLot, PortfolioTrade, PortfolioImport):
            db.query(model).filter_by(user_id=uid).delete()
        db.query(AuthUser).filter(AuthUser.id == uid).delete()
        db.commit()
        db.close()


def test_a_transfer_out_is_entered_and_keeps_later_sales_on_newer_lots(db):
    """The user's INFY: 43 older shares moved to another demat on 6 Jul 2026; the 9 sold on 30 Jul came
    from the 19 bought on 6 Jul, as Zerodha's P&L matches them."""
    uid = person(db)
    ti.commit(db, uid, f(HEAD + """INFY,INE009A01021,2025-10-03,NSE,EQ,EQ,buy,false,43,1400,7001,8001,2025-10-03T10:00:00
INFY,INE009A01021,2026-07-06,NSE,EQ,EQ,buy,false,19,1035.5,7002,8002,2026-07-06T12:47:47
INFY,INE009A01021,2026-07-30,NSE,EQ,EQ,sell,false,9,1155.1,7003,8003,2026-07-30T15:19:47
"""))
    made = rc.create_lot(db, uid, lot(symbol="INFY", isin="INE009A01021", source_type="TRANSFER_OUT", quantity=43, price=None, acquired_on="2026-07-06"))
    assert made["lot"]["pending_cost"] is False
    rows = allocations(db, uid, "INFY")
    assert [(r.sale_kind, r.lot_kind, float(r.quantity), float(r.realised)) for r in rows] == [
        ("TRANSFER_OUT", "TRADE", 43, 0.0), ("SALE", "TRADE", 9, pytest.approx(9 * 119.6))]
    assert ta.realised(db, uid).matches[0].buy_price == pytest.approx(1035.5)


def test_shares_moved_to_the_secondary_demat_are_still_held_and_listed_apart(db):
    """INFY 43 moved to the person's own secondary demat (uploaded from Console at Zerodha's cost): no
    exception, the Holdings page shows it as a row of its own, every other page one row per stock."""
    from datetime import datetime, timezone

    from app.infrastructure.database.models import PortfolioHolding

    uid = person(db)
    ti.commit(db, uid, f(HEAD + """INFY,INE009A01021,2025-10-03,NSE,EQ,EQ,buy,false,43,1400,7001,8001,2025-10-03T10:00:00
INFY,INE009A01021,2026-07-06,NSE,EQ,EQ,buy,false,19,1035.5,7002,8002,2026-07-06T12:47:47
INFY,INE009A01021,2026-07-30,NSE,EQ,EQ,sell,false,9,1155.1,7003,8003,2026-07-30T15:19:47
"""))
    rc.create_lot(db, uid, lot(symbol="INFY", isin="INE009A01021", source_type="TRANSFER_OUT", quantity=43, price=None, acquired_on="2026-07-06"))
    now = datetime.now(timezone.utc)
    for src, qty, avg in (("KITE", 10, 1035.5), (ta.SECONDARY, 43, 1411.83)):
        db.add(PortfolioHolding(id=str(uuid.uuid4()), user_id=uid, source=src, symbol="INFY", name="INFY", asset_class="EQUITY", isin="INE009A01021",
                                quantity=qty, avg_price=avg, value=qty * 1164.1, as_of=now))
    db.flush()
    assert not [e for e in rc.overview(db, uid)["exceptions"] if e["symbol"] == "INFY"]
    split = {r["account"]: r for r in ta.holdings(db, uid, by_account=True)["holdings"] if r["symbol"] == "INFY"}
    assert (split[None]["quantity"], split["SECONDARY"]["quantity"]) == (10, 43)
    assert split["SECONDARY"]["avg_cost"] == pytest.approx(1411.83)            # Zerodha's cost, not the tradebook's
    assert split["SECONDARY"]["buy_date"] == "2025-10-03" and split["SECONDARY"]["accounts"] == {ta.SECONDARY: 43}
    merged = [r for r in ta.holdings(db, uid)["holdings"] if r["symbol"] == "INFY"]
    assert len(merged) == 1 and merged[0]["quantity"] == 53
    # without the secondary upload, the moved shares are not counted as held
    db.query(PortfolioHolding).filter_by(user_id=uid, source=ta.SECONDARY).delete()
    db.flush()
    assert ta.moved_to_secondary(db, uid, ta.te.fifo(ta.load(db, uid))) == {}


def test_a_renamed_stock_follows_the_brokers_symbol_once_approved(db):
    """SETFGOLD is now SBIGOLD: same ISIN, the broker holds the new symbol. The rename is proposed (review.py)
    and applies only once approved; tests/portfolio/test_review.py covers it in full."""
    from datetime import datetime, timezone

    from app.infrastructure.database.models import PortfolioHolding
    from app.portfolio import review

    uid = person(db)
    ti.commit(db, uid, f(HEAD + "SETFGOLD,INF200KA16D8,2025-01-17,NSE,EQ,EQ,buy,false,8,68.7,7101,8101,2025-01-17T10:00:00\n"))
    db.add(PortfolioHolding(id=str(uuid.uuid4()), user_id=uid, source="KITE", symbol="SBIGOLD", name="SBI Gold ETF", asset_class="EQUITY", isin="INF200KA16D8", quantity=8, avg_price=68.7, value=920,
                            as_of=datetime.now(timezone.utc)))
    db.flush()
    review.approve(db, uid, "RENAME:SETFGOLD")
    assert {lot.symbol: lot.qty for lot in ta.realised(db, uid).open_lots} == {"SBIGOLD": 8}
    assert rc.overview(db, uid)["exceptions"] == []