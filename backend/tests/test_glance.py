"""One stock across every page (app/glance.py): display only, and one missing page never hides the others."""
from app import glance
from app.auth import core
from app.infrastructure.database.models import Stock


def test_a_stock_is_found_by_id_or_symbol(db):
    db.add(Stock(id="NSE:GLANCETEST", symbol="GLANCETEST", company_name="Glance Test Ltd", exchange="NSE", is_active=True, created_at=core.now(), updated_at=core.now()))
    db.flush()
    assert glance.resolve(db, "NSE:GLANCETEST").symbol == "GLANCETEST"
    assert glance.resolve(db, "glancetest").id == "NSE:GLANCETEST"
    assert glance.resolve(db, "NO-SUCH-STOCK") is None


def test_a_stock_no_page_has_read_shows_every_section_empty(db, monkeypatch):
    db.add(Stock(id="NSE:GLANCETEST", symbol="GLANCETEST", company_name="Glance Test Ltd", exchange="NSE", is_active=True, created_at=core.now(), updated_at=core.now()))
    db.flush()
    out = glance.glance(db, db.get(Stock, "NSE:GLANCETEST"))
    assert out["symbol"] == "GLANCETEST" and out["technical"] is None
    assert all(out[k] in (None, []) for k in ("combined", "quick", "canslim", "stages", "trendlines", "analysis"))


def test_one_failing_page_leaves_the_others(db, monkeypatch):
    db.add(Stock(id="NSE:GLANCETEST", symbol="GLANCETEST", company_name="Glance Test Ltd", exchange="NSE", is_active=True, created_at=core.now(), updated_at=core.now()))
    db.flush()

    def broken(db, stock):
        raise RuntimeError("table missing")
    monkeypatch.setitem(glance.SECTIONS, "quick", broken)
    monkeypatch.setitem(glance.SECTIONS, "canslim", lambda db, stock: {"canslim": 80.0})
    out = glance.glance(db, db.get(Stock, "NSE:GLANCETEST"))
    assert out["quick"] is None and out["canslim"] == {"canslim": 80.0}
