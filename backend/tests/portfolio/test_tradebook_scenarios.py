"""The twelve scenarios of the tradebook import and reconciliation spec, each checking the FIFO ledger,
realised P&L, what is held and XIRR together. Scenario 12 (a failed import rolls back) needs real
commits and lives in test_trade_import.py::test_a_failed_import_leaves_nothing_behind.

Stocks here are made-up symbols, so no split or bonus in the database restates them."""
from datetime import date

import pytest

from app.infrastructure.database.models import PortfolioFifoAllocation, PortfolioTrade
from app.portfolio import reconcile as rc, trade_analytics as ta, trade_engine as te, trade_reports as tr, trade_import as ti
from tests.portfolio.test_trade_import import HEAD, f, person

END = date(2026, 11, 1)
_ids = iter(range(900000001, 900999999))


def row(symbol, day, side, qty, price, time="10:00:00", isin="INE000Z01011"):
    n = next(_ids)
    return f"{symbol},{isin},{day},NSE,EQ,EQ,{side},false,{qty},{price},{n},{n + 7000000},{day}T{time}\n"


def csv(*rows):
    return f(HEAD + "".join(rows))


def ledger(db, uid, symbol):
    return [(r.lot_kind, float(r.quantity), None if r.realised is None else float(r.realised))
            for r in db.query(PortfolioFifoAllocation).filter_by(user_id=uid, symbol=symbol).order_by(PortfolioFifoAllocation.sell_date, PortfolioFifoAllocation.id)]


def realised(db, uid):
    return round(sum(m.profit for m in ta.realised(db, uid).matches), 2)


def held(db, uid):
    return {lot.symbol: (lot.qty, round(lot.avg_price, 4), lot.opening_qty) for lot in ta.realised(db, uid).open_lots}


def xirr(db, uid, prices):
    return te.windowed_xirr(ta.load(db, uid), None, END, prices)


def opening(**kw):
    base = {"symbol": "ZIPO", "isin": "INE000Z01029", "source_type": "IPO", "quantity": 20, "price": 100, "cost_unknown": False,
            "acquired_on": "2026-03-02", "credited_on": None, "notes": None}
    return {**base, **kw}


HISTORY = [row("ZALPHA", "2026-01-05", "buy", 10, 100), row("ZALPHA", "2026-02-02", "buy", 10, 120),
           row("ZALPHA", "2026-03-02", "sell", 15, 150), row("ZBETA", "2026-01-12", "buy", 5, 400)]
NEW = [row("ZBETA", "2026-04-06", "sell", 5, 440), row("ZALPHA", "2026-04-06", "buy", 5, 130)]


def test_1_first_upload_of_a_complete_history(db):
    uid = person(db)
    out = ti.commit(db, uid, csv(*HISTORY))
    assert out["new_records"] == 4 and out["buy_qty"] == 25 and out["sell_qty"] == 15 and out["exception_count"] == 0
    assert ledger(db, uid, "ZALPHA") == [("TRADE", 10, 500.0), ("TRADE", 5, 150.0)]          # 10 @100 then 5 of the 120 lot
    assert realised(db, uid) == 650
    assert held(db, uid) == {"ZALPHA": (5, 120, 0), "ZBETA": (5, 400, 0)}
    x = xirr(db, uid, {"ZALPHA": 120, "ZBETA": 400})
    flows = [(date(2026, 1, 5), -1000.0), (date(2026, 1, 12), -2000.0), (date(2026, 2, 2), -1200.0), (date(2026, 3, 2), 2250.0), (END, 2600.0)]
    assert x["xirr"] == pytest.approx(te.xirr_solve(flows), rel=1e-6) and x["left_out"] == {}


def test_2_the_same_file_again_changes_nothing(db):
    uid = person(db)
    ti.commit(db, uid, csv(*HISTORY))
    before = (ledger(db, uid, "ZALPHA"), realised(db, uid), held(db, uid))
    again = ti.commit(db, uid, csv(*HISTORY))
    assert again["new_records"] == 0 and again["duplicate_records"] == 4
    assert (ledger(db, uid, "ZALPHA"), realised(db, uid), held(db, uid)) == before


def test_3_a_file_of_only_new_trades_is_added_to_the_history(db):
    uid = person(db)
    ti.commit(db, uid, csv(*HISTORY))
    out = ti.commit(db, uid, csv(*NEW))
    assert out["new_records"] == 2 and out["duplicate_records"] == 0
    assert realised(db, uid) == 650 + 200                                              # ZBETA 5 x (440 - 400)
    assert held(db, uid) == {"ZALPHA": (10, 125, 0)}                                  # 5 @120 and 5 @130


def test_4_overlapping_old_and_new_trades(db):
    uid = person(db)
    ti.commit(db, uid, csv(*HISTORY[:2]))
    out = ti.commit(db, uid, csv(*HISTORY, *NEW))
    assert out["new_records"] == 4 and out["duplicate_records"] == 2
    assert db.query(PortfolioTrade).filter_by(user_id=uid).count() == 6 and realised(db, uid) == 850


def test_5_several_trades_on_one_day_are_ordered_buy_first_then_by_time(db):
    uid = person(db)
    out = ti.commit(db, uid, csv(row("ZDAY", "2026-05-04", "sell", 6, 210, "14:00:00"), row("ZDAY", "2026-05-04", "buy", 4, 200, "11:00:00"),
                                 row("ZDAY", "2026-05-04", "buy", 4, 205, "09:30:00"), row("ZDAY", "2026-05-04", "sell", 2, 190, "15:10:00")))
    assert out["exception_count"] == 0
    # the 09:30 buy (205) is the first lot, then the 11:00 buy (200); the 14:00 sale comes before the 15:10 one
    assert ledger(db, uid, "ZDAY") == [("TRADE", 4, 20.0), ("TRADE", 2, 20.0), ("TRADE", 2, -20.0)]
    assert realised(db, uid) == 20 and held(db, uid) == {}
    assert tr.intraday(db, uid)["sessions"][0]["symbol"] == "ZDAY"


def test_6_an_ipo_allotment_followed_by_a_sale_only(db):
    uid = person(db)
    ti.commit(db, uid, csv(row("ZIPO", "2026-03-10", "sell", 20, 160, isin="INE000Z01029")))
    assert ledger(db, uid, "ZIPO") == [("UNMATCHED", 20, None)] and realised(db, uid) == 0
    rc.create_lot(db, uid, opening())
    assert ledger(db, uid, "ZIPO") == [("OPENING", 20, 1200.0)] and realised(db, uid) == 1200
    assert held(db, uid) == {}
    x = xirr(db, uid, {})
    flows = [(date(2026, 3, 2), -2000.0), (date(2026, 3, 10), 3200.0)]                # the allotment paid once, the sale received once
    assert x["xirr"] == pytest.approx(te.xirr_solve(flows), rel=1e-6) and x["new_capital"] == 2000
    charged = tr.journal(db, uid)["entries"][0]["charges"]
    assert charged - te.DP_CHARGE < te.charges(2000, 3200, False)["total"]          # no buy-side charges on an allotment; one DP charge for the day


def test_7_an_older_holding_sold_without_a_buy_in_the_file(db):
    uid = person(db)
    ti.commit(db, uid, csv(row("ZOLD", "2026-06-01", "sell", 10, 300, isin="INE000Z01037")))
    rc.create_lot(db, uid, opening(symbol="ZOLD", isin="INE000Z01037", source_type="EXISTING", quantity=10, price=180, acquired_on="2024-01-15"))
    assert ledger(db, uid, "ZOLD") == [("OPENING", 10, 1200.0)]
    entry = tr.tax(db, uid, "FY 2026-27")["entries"][0]
    assert entry["tax_type"] == "LTCG" and entry["profit"] == pytest.approx(1200)    # held since 2024: long term


def test_8_part_of_an_ipo_allotment_sold(db):
    uid = person(db)
    ti.commit(db, uid, csv(row("ZIPO", "2026-03-10", "sell", 15, 160, isin="INE000Z01029")))
    rc.create_lot(db, uid, opening())
    assert ledger(db, uid, "ZIPO") == [("OPENING", 15, 900.0)] and realised(db, uid) == 900
    assert held(db, uid) == {"ZIPO": (5, 100, 5)}                                     # five left, all from the allotment
    x = xirr(db, uid, {"ZIPO": 170})
    flows = [(date(2026, 3, 2), -2000.0), (date(2026, 3, 10), 2400.0), (END, 850.0)]          # the whole allotment paid once
    assert x["end_value"] == pytest.approx(850) and x["xirr"] == pytest.approx(te.xirr_solve(flows), rel=1e-6)


def test_9_several_buy_lots_then_several_sales(db):
    uid = person(db)
    ti.commit(db, uid, csv(row("ZMULTI", "2026-01-05", "buy", 10, 100), row("ZMULTI", "2026-02-05", "buy", 10, 110),
                           row("ZMULTI", "2026-03-05", "buy", 10, 120), row("ZMULTI", "2026-04-06", "sell", 12, 130),
                           row("ZMULTI", "2026-05-05", "sell", 12, 140)))
    assert ledger(db, uid, "ZMULTI") == [("TRADE", 10, 300.0), ("TRADE", 2, 40.0), ("TRADE", 8, 240.0), ("TRADE", 4, 80.0)]
    assert realised(db, uid) == 660 and held(db, uid) == {"ZMULTI": (6, 120, 0)}
    x = xirr(db, uid, {"ZMULTI": 120})
    flows = [(date(2026, 1, 5), -1000.0), (date(2026, 2, 5), -1100.0), (date(2026, 3, 5), -1200.0), (date(2026, 4, 6), 1560.0),
             (date(2026, 5, 5), 1680.0), (END, 720.0)]
    assert x["xirr"] == pytest.approx(te.xirr_solve(flows), rel=1e-6)


def test_10_a_sale_larger_than_the_holding_is_an_exception(db):
    uid = person(db)
    ti.commit(db, uid, csv(row("ZOVER", "2026-01-05", "buy", 5, 100), row("ZOVER", "2026-02-05", "sell", 8, 150)))
    assert ledger(db, uid, "ZOVER") == [("TRADE", 5, 250.0), ("UNMATCHED", 3, None)]
    assert realised(db, uid) == 250 and held(db, uid) == {}                          # never negative, never a made-up buy
    x = xirr(db, uid, {})
    assert x["left_out"] == {"ZOVER": 3}                                             # the 3 uncovered shares are not counted as money in
    assert x["xirr"] == pytest.approx(te.xirr_solve([(date(2026, 1, 5), -500.0), (date(2026, 2, 5), 750.0)]), rel=1e-6)
    assert [e["kind"] for e in rc.overview(db, uid)["exceptions"]] == ["UNMATCHED_SELL"]


def test_11_a_missing_acquisition_cost_stays_pending(db):
    uid = person(db)
    ti.commit(db, uid, csv(row("ZIPO", "2026-03-10", "sell", 15, 160, isin="INE000Z01029")))
    rc.create_lot(db, uid, opening(price=None, cost_unknown=True))
    assert ledger(db, uid, "ZIPO") == [("OPENING", 15, None)] and realised(db, uid) == 0
    r = ta.realised(db, uid)
    assert r.pending_held == {"ZIPO": 5} and held(db, uid) == {}
    assert xirr(db, uid, {}) == {"na": True}                                         # proceeds with no known cost are not a return
    t = tr.tax(db, uid, "FY 2025-26")
    assert t["entries"] == [] and t["pending_cost"][0]["quantity"] == 15


def test_12_realised_and_unrealised_each_have_their_own_pnl_and_xirr(db):
    """The Performance page: realised is the shares sold in the range (by sale date), with each sold lot's cost
    out on its purchase date and the sale in on the sale date; unrealised is what is held at the range's end.
    A past range's unrealised is at that day's close. ITC has real NSE closes."""
    uid = person(db)
    ti.commit(db, uid, csv(row("ITC", "2025-05-02", "buy", 10, 430, isin="INE154A01025"), row("ITC", "2025-12-01", "sell", 4, 405, isin="INE154A01025"),
                           row("ITC", "2026-06-01", "sell", 2, 420, isin="INE154A01025"), row("ZDAY", "2026-06-02", "buy", 5, 100),
                           row("ZDAY", "2026-06-02", "sell", 5, 90)))
    fy = tr.performance(db, uid, date(2025, 4, 1), date(2026, 3, 31))
    assert fy["realised_pnl"] == pytest.approx(4 * (405 - 430)) and fy["realised_cost"] == pytest.approx(4 * 430)
    assert fy["realised_xirr"] == pytest.approx(te.xirr_solve([(date(2025, 5, 2), -1720.0), (date(2025, 12, 1), 1620.0)]), rel=1e-6)
    days = [d for d in ta.daily(db, uid)["days"] if d["date"] <= "2026-03-31"]
    assert fy["unrealised_as_of"] == days[-1]["date"] and fy["unrealised_cost"] == pytest.approx(6 * 430)
    assert fy["unrealised_pnl"] == pytest.approx(days[-1]["portfolio_value"] - 6 * 430)
    assert fy["xirr"] is None and fy["cagr"] is None                                  # the whole portfolio's rates are for all time only
    now = tr.performance(db, uid, date(2026, 4, 1), date(2027, 3, 31))
    assert now["realised_pnl"] == pytest.approx(2 * (420 - 430) - 50) and now["realised_pnl_delivery"] == pytest.approx(2 * (420 - 430))
    assert now["unrealised_as_of"] == ta.today().isoformat() and now["unrealised_cost"] == pytest.approx(4 * 430)
    assert now["total_pnl"] == pytest.approx(now["realised_pnl"] + now["unrealised_pnl"])
    whole = tr.performance(db, uid)
    assert whole["realised_pnl"] == pytest.approx(fy["realised_pnl"] + now["realised_pnl"]) and whole["xirr"] is not None
    assert tr.overview(db, uid, date(2026, 4, 1), date(2027, 3, 31))["realised_xirr"] == now["realised_xirr"]
