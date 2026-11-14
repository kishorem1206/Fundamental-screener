"""Kite tradebook import (app/portfolio/trade_import.py): idempotent, atomic, conflicts flagged, rows
validated, the per-stock reconciliation report. Rows are taken from a real Kite tradebook export."""
import uuid

import pytest

from app.auth import core
from app.infrastructure.database.models import AuthUser, PortfolioImport, PortfolioTrade, PortfolioTradeConflict
from app.portfolio import trade_import as ti

HEAD = "symbol,isin,trade_date,exchange,segment,series,trade_type,auction,quantity,price,trade_id,order_id,order_execution_time\n"
APRIL = HEAD + """MIDCAPETF,INF769K01IC9,2026-04-02,NSE,EQ,EQ,buy,false,254.000000,19.680000,401453774,1200000007894759,2026-04-02T09:28:44
KROSS,INE0O6601022,2026-04-02,NSE,EQ,EQ,buy,false,1.000000,152.949997,401962637,1200000021315136,2026-04-02T10:16:40
KROSS,INE0O6601022,2026-04-02,NSE,EQ,EQ,buy,false,12.000000,152.949997,401969719,1200000021315136,2026-04-02T10:16:40
KROSS,INE0O6601022,2026-04-02,NSE,EQ,EQ,buy,false,43.000000,152.949997,401962257,1200000021315136,2026-04-02T10:16:40
KROSS,INE0O6601022,2026-04-02,NSE,EQ,EQ,buy,false,9.000000,152.949997,401962467,1200000021315136,2026-04-02T10:16:40
"""
LATER = HEAD + """KROSS,INE0O6601022,2026-04-02,NSE,EQ,EQ,buy,false,9.000000,152.949997,401962467,1200000021315136,2026-04-02T10:16:40
MIDCAPETF,INF769K01IC9,2026-04-07,NSE,EQ,EQ,buy,false,245.000000,20.459999,404199051,1200000056577146,2026-04-07T12:48:59
KROSS,INE0O6601022,2026-04-17,NSE,EQ,EQ,sell,false,12.000000,192.009995,401839912,1200000018263389,2026-04-17T10:02:14
KROSS,INE0O6601022,2026-04-17,NSE,EQ,EQ,sell,false,46.000000,192.009995,401835652,1200000018263389,2026-04-17T10:02:14
KROSS,INE0O6601022,2026-04-17,NSE,EQ,EQ,sell,false,7.000000,192.009995,401839511,1200000018263389,2026-04-17T10:02:14
"""
IPO_SALE = HEAD + "PREMIERENE,INE0BS701011,2026-04-13,NSE,EQ,EQ,sell,false,10.000000,974.650024,405684057,1200000072442032,2026-04-13T13:42:31\n"


def person(db) -> int:
    u = AuthUser(email=f"import-{uuid.uuid4().hex[:6]}@example.com", name="T", role="member", status="active", can_use_ai=True,
                 signup_method="admin", created_at=core.now())
    db.add(u)
    db.flush()
    return u.id


def f(text: str, name: str = "tradebook.csv") -> list[tuple[str, bytes]]:
    return [(name, text.encode())]


def trades(db, uid):
    return db.query(PortfolioTrade).filter(PortfolioTrade.user_id == uid).count()


def test_first_import_then_the_same_file_again_adds_nothing(db):
    uid = person(db)
    p = ti.preview(db, uid, f(APRIL))
    assert p["new_records"] == 5 and p["duplicate_records"] == 0 and p["buy_records"] == 5 and p["symbols"] == 2
    assert trades(db, uid) == 0                                    # a preview writes nothing
    first = ti.commit(db, uid, f(APRIL))
    assert first["new_records"] == 5 and trades(db, uid) == 5
    again = ti.commit(db, uid, f(APRIL))
    assert again["new_records"] == 0 and again["duplicate_records"] == 5 and trades(db, uid) == 5
    kross = db.query(PortfolioTrade).filter(PortfolioTrade.user_id == uid, PortfolioTrade.symbol == "KROSS").all()
    assert len(kross) == 4 and len({t.order_id for t in kross}) == 1      # four fills of one order stay four trades
    assert all(t.import_id == first["import_id"] and t.auction is False and t.executed_at is not None for t in kross)


def test_overlapping_file_adds_only_the_new_trades_and_reports_each_stock(db):
    uid = person(db)
    ti.commit(db, uid, f(APRIL))
    out = ti.commit(db, uid, f(LATER))
    assert out["new_records"] == 4 and out["duplicate_records"] == 1 and trades(db, uid) == 9
    stocks = {s["symbol"]: s for s in out["stocks"]}
    assert stocks["KROSS"]["sell_qty"] == 65 and stocks["KROSS"]["held_by_trades"] == 0 and stocks["KROSS"]["status"] == "RECONCILED"
    assert stocks["MIDCAPETF"]["held_by_trades"] == 499 and stocks["MIDCAPETF"]["status"] == "RECONCILED"   # no broker holdings to compare with


def test_a_sale_without_a_purchase_is_an_exception_not_profit(db):
    uid = person(db)
    out = ti.preview(db, uid, f(IPO_SALE))
    s = out["stocks"][0]
    assert s["symbol"] == "PREMIERENE" and s["unmatched_sell_qty"] == 10 and s["status"] == "UNMATCHED_SELLS" and out["exception_count"] == 1


def test_a_known_trade_with_different_details_is_flagged_not_overwritten(db):
    uid = person(db)
    ti.commit(db, uid, f(APRIL))
    changed = APRIL.replace("19.680000,401453774", "19.990000,401453774")
    out = ti.commit(db, uid, f(changed))
    assert out["conflict_records"] == 1 and out["conflicts"][0]["differences"]["price"] == ["19.6800", "19.9900"]
    stored = db.query(PortfolioTrade).filter(PortfolioTrade.user_id == uid, PortfolioTrade.trade_id == "401453774").one()
    assert float(stored.price) == pytest.approx(19.68)          # never overwritten
    assert db.query(PortfolioTradeConflict).filter(PortfolioTradeConflict.user_id == uid).count() == 1


def test_bad_rows_are_rejected_with_reasons_and_a_wrong_file_is_refused(db):
    bad = HEAD + """MIDCAPETF,INF769K01IC9,2026-13-02,NSE,EQ,EQ,buy,false,254,19.68,1,2,2026-04-02T09:28:44
MIDCAPETF,INF769K01IC9,2026-04-02,NSE,EQ,EQ,hold,false,254,19.68,3,4,2026-04-02T09:28:44
MIDCAPETF,INF769K01IC9,2026-04-02,NSE,EQ,EQ,buy,false,-5,19.68,5,6,2026-04-02T09:28:44
MIDCAPETF,INF769K01IC9,2026-04-02,MCX,FO,EQ,buy,false,5,19.68,7,8,2026-04-02T09:28:44
MIDCAPETF,INF769K01IC9,2026-04-02,NSE,EQ,EQ,buy,false,5,19.68,,8,2026-04-02T09:28:44
"""
    p = ti.parse(bad)
    assert not p.rows and [r["line"] for r in p.rejected] == [2, 3, 4, 5, 6]
    reasons = " | ".join(r["reason"] for r in p.rejected)
    assert "not a date" in reasons and "not buy or sell" in reasons and "positive" in reasons and "not NSE or BSE" in reasons and "trade_id is empty" in reasons
    with pytest.raises(ti.ImportError_, match="missing column"):
        ti.parse("symbol,quantity,price\nX,1,2\n")


def test_undo_removes_only_that_imports_trades(db):
    uid = person(db)
    first = ti.commit(db, uid, f(APRIL))
    second = ti.commit(db, uid, f(LATER))
    ti.undo(db, uid, second["import_id"])
    assert trades(db, uid) == 5 and db.get(PortfolioImport, second["import_id"]).status == "UNDONE"
    assert db.get(PortfolioImport, first["import_id"]).status == "COMPLETED"


def test_a_failed_import_leaves_nothing_behind(monkeypatch):
    """Scenario 12: an error midway rolls the whole import back. Real commits, so it uses its own
    session and cleans up after itself."""
    from app.infrastructure.database.client import get_db

    db = get_db()
    u = AuthUser(email=f"import-rollback-{uuid.uuid4().hex[:6]}@example.com", name="T", role="member", status="active", can_use_ai=False,
                 signup_method="admin", created_at=core.now())
    db.add(u)
    db.commit()
    uid = u.id
    try:
        real_report = ti._report
        monkeypatch.setattr(ti, "_report", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("disk full")) if not k.get("simulate", True) else real_report(*a, **k))
        with pytest.raises(RuntimeError):
            ti.commit(db, uid, f(APRIL))
        assert db.query(PortfolioTrade).filter(PortfolioTrade.user_id == uid).count() == 0
        failed = db.query(PortfolioImport).filter(PortfolioImport.user_id == uid).all()
        assert [r.status for r in failed] == ["FAILED"] and "disk full" in failed[0].error
    finally:
        db.rollback()
        db.query(PortfolioImport).filter(PortfolioImport.user_id == uid).delete()
        db.query(AuthUser).filter(AuthUser.id == uid).delete()
        db.commit()
        db.close()
