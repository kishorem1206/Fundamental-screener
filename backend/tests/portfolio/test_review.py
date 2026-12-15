"""Corporate events and the review queue (app/portfolio/review.py, trade_engine events, reset_trades.py):
a demerger keeps each lot's buy date and splits its cost, a merger moves the lots, a delisting or buyback is
a disposal, nothing proposed changes a figure until it is approved, and a reset backs up before it deletes."""
import json
import uuid
from datetime import date, datetime, timezone

import pytest
from sqlalchemy import text

from app.infrastructure.database.models import (IPOIssue, NseCorporateAction, PortfolioCorporateEvent, PortfolioEventAudit, PortfolioFifoAllocation,
                                                PortfolioHolding, PortfolioOpeningLot, PortfolioTrade, Stock)
from app.portfolio import reconcile as rc, reset_trades, review, trade_analytics as ta, trade_engine as te, trade_import as ti, trade_reports as tr
from tests.portfolio.test_trade_import import HEAD, f, person


def T(i, sym, d, side, qty, price, **kw):
    return te.Trade(i, sym, date.fromisoformat(d), side, qty, price, **kw)


def E(i, kind, sym, d, **kw):
    return te.marker(te.Event(i, kind, sym, date.fromisoformat(d), **kw))


# ── The engine ────────────────────────────────────────────────────────────────

def test_a_demerger_splits_each_lots_cost_and_keeps_its_buy_date_and_trade():
    trades = [T(1, "TMPV", "2024-06-03", "BUY", 100, 1000), T(2, "TMPV", "2025-01-10", "BUY", 60, 700),
              T(3, "TMPV", "2025-03-01", "SELL", 1, 800),          # before the demerger: full cost
              E(7, "DEMERGER", "TMPV", "2025-10-14", new_symbol="TMCV", ratio=1.0, cost_share=0.7),
              T(4, "TMCV", "2026-01-28", "SELL", 159, 300), T(5, "TMPV", "2026-01-28", "SELL", 159, 400)]
    r = te.fifo(trades)
    before = [x for x in r.lots if x.sell_id == 3][0]
    assert before.buy_value == pytest.approx(1000) and before.event_id is None
    child = [x for x in r.lots if x.sell_id == 4]
    assert [(x.buy_id, x.buy_date, x.qty) for x in child] == [(1, date(2024, 6, 3), 99), (2, date(2025, 1, 10), 60)]   # the original trades
    assert sum(x.buy_value for x in child) == pytest.approx(0.3 * (99 * 1000 + 60 * 700)) and all(x.event_id == 7 for x in child)
    parent = [x for x in r.lots if x.sell_id == 5]
    assert sum(x.buy_value for x in parent) == pytest.approx(0.7 * (99 * 1000 + 60 * 700))
    assert te.tax_kind(child[0].holding_days, child[0].buy_date, child[0].sell_date) == "LTCG"   # held from June 2024, not from the demerger
    assert te.tax_kind(child[1].holding_days, child[1].buy_date, child[1].sell_date) == "LTCG"
    assert not r.unmatched and not r.held
    total = sum(m.invested for m in te.realise(trades).matches)
    assert total == pytest.approx(1000 + 99 * 1000 + 60 * 700)        # the cost is split, never created or lost


def test_a_demerger_with_a_ratio_and_shares_sold_before_it():
    trades = [T(1, "ITC", "2024-01-01", "BUY", 100, 400), T(2, "ITC", "2024-06-01", "SELL", 40, 450),
              E(3, "DEMERGER", "ITC", "2025-01-06", new_symbol="ITCHOTELS", ratio=0.1, cost_share=0.9)]
    r = te.fifo(trades)
    assert [(b.symbol, q, b.price) for b, q in r.held["ITCHOTELS"]] == [("ITCHOTELS", pytest.approx(6), pytest.approx(400 * 0.1 / 0.1))]
    assert r.held["ITC"][0][1] == 60 and r.held["ITC"][0][0].price == pytest.approx(360)


def test_a_merger_moves_the_lots_with_their_cost_and_dates():
    trades = [T(1, "A", "2024-01-01", "BUY", 10, 100), T(2, "B", "2024-03-01", "BUY", 5, 300),
              E(4, "MERGER", "A", "2024-06-01", new_symbol="B", ratio=0.5), T(3, "B", "2024-09-01", "SELL", 6, 400)]
    r = te.fifo(trades)
    assert "A" not in r.held
    sale = [x for x in r.lots if x.sell_id == 3]
    assert (sale[0].buy_date, sale[0].qty, sale[0].buy_value) == (date(2024, 1, 1), 5, pytest.approx(1000))   # earliest lot first: A's
    assert (sale[1].buy_date, sale[1].qty) == (date(2024, 3, 1), 1)


def test_a_delisting_written_off_is_a_loss_and_a_buyback_a_sale_at_its_price():
    trades = [T(1, "RHFL", "2023-01-01", "BUY", 10, 50), E(2, "DELISTING", "RHFL", "2024-08-01", price=0.0),
              T(3, "INFY", "2025-01-01", "BUY", 30, 1500), E(4, "BUYBACK", "INFY", "2025-11-14", price=1800.0, qty=5)]
    w = te.realise(trades)
    d = [m for m in w.matches if m.symbol == "RHFL"][0]
    assert d.profit == pytest.approx(-500) and d.exit_value == 0
    b = [m for m in w.matches if m.symbol == "INFY"][0]
    assert b.qty == 5 and b.profit == pytest.approx(5 * 300)
    lots = te.fifo(trades).lots
    assert {x.sale_kind for x in lots} == {"DELISTING", "BUYBACK"} and {x.event_id for x in lots} == {2, 4}
    assert [lot.qty for lot in w.open_lots if lot.symbol == "INFY"] == [25]


def test_events_move_no_money_in_the_cash_flow_measures():
    base = [T(1, "TMPV", "2024-06-03", "BUY", 100, 1000), T(5, "TMCV", "2026-01-28", "SELL", 100, 300)]
    with_event = base + [E(7, "DEMERGER", "TMPV", "2025-10-14", new_symbol="TMCV", ratio=1.0, cost_share=0.7)]
    rows, left_out = te.covered(with_event)
    assert left_out == {}                                             # the TMCV sale now has a cost behind it
    assert sum(t.qty * t.price * (1 if t.side == "SELL" else -1) for t in rows if t.kind == "EVENT") == pytest.approx(0, abs=1e-6)
    x = te.windowed_xirr(with_event, None, date(2026, 6, 1), {"TMPV": 800})
    flows_in = 100 * 300 + 100 * 800
    assert x["new_capital"] == pytest.approx(100_000) and x["end_value"] == pytest.approx(100 * 800)
    assert x["gain"] == pytest.approx(80_000 - 100_000)               # same as without the event; the sale's proceeds are not counted in gain
    assert flows_in > 0
    one = te.windowed_xirr(with_event, None, date(2026, 6, 1), {"TMPV": 800}, symbol="TMCV")
    assert one["new_capital"] == pytest.approx(30_000)                # the child's cost arrives on the demerger date


def test_markers_are_not_trades():
    trades = [T(1, "A", "2024-01-01", "BUY", 10, 100), E(2, "DEMERGER", "A", "2024-02-01", new_symbol="B", ratio=1.0, cost_share=0.5)]
    assert te.period_charges(trades)["total"] == te.period_charges(trades[:1])["total"]
    assert te.intraday_sessions(trades) == [] and te.anomalies(trades, te.realise(trades)) == []
    assert te.chronological([trades[0], T(3, "A", "2024-02-01", "BUY", 1, 1), trades[1]])[1].side == "EVENT"   # an event opens its day


def test_an_intraday_short_pairs_with_the_later_buy_of_the_day():
    trades = [T(1, "WIPRO", "2025-01-20", "SELL", 10, 310, at=datetime(2025, 1, 20, 9, 20)),
              T(2, "WIPRO", "2025-01-20", "BUY", 10, 300, at=datetime(2025, 1, 20, 14, 0))]
    r = te.fifo(trades)
    assert len(r.lots) == 1 and r.lots[0].intraday and r.lots[0].profit == pytest.approx(100) and not r.unmatched


# ── The review queue ──────────────────────────────────────────────────────────

def _stock(db, symbol, isin, **kw):
    now = datetime.now(timezone.utc)
    s = Stock(id=str(uuid.uuid4()), symbol=symbol, exchange="NSE", company_name=symbol, isin=isin, is_active=True, created_at=now, updated_at=now, **kw)
    db.add(s)
    db.flush()
    return s


def test_a_rename_is_proposed_and_changes_nothing_until_approved(db):
    """SETFGOLD is now SBIGOLD: same ISIN, the broker holds the new symbol."""
    uid = person(db)
    ti.commit(db, uid, f(HEAD + "SETFGOLD,INF200KA16D8,2025-01-17,NSE,EQ,EQ,buy,false,8,68.7,7101,8101,2025-01-17T10:00:00\n"))
    db.add(PortfolioHolding(id=str(uuid.uuid4()), user_id=uid, source="KITE", symbol="SBIGOLD", name="SBI Gold ETF", asset_class="EQUITY",
                            isin="INF200KA16D8", quantity=8, avg_price=68.7, value=920, as_of=datetime.now(timezone.utc)))
    db.flush()
    q = review.proposals(db, uid)
    item = [i for i in q["items"] if i["kind"] == "RENAME"][0]
    assert (item["symbol"], item["new_symbol"]) == ("SETFGOLD", "SBIGOLD")
    assert {lot.symbol for lot in ta.realised(db, uid).open_lots} == {"SETFGOLD"}          # not yet
    exc = rc.overview(db, uid)["exceptions"]
    assert exc and all(e["proposal"] == "RENAME:SETFGOLD" for e in exc)
    out = review.approve(db, uid, "RENAME:SETFGOLD")
    assert out["event"]["status"] == "APPROVED"
    assert {lot.symbol: lot.qty for lot in ta.realised(db, uid).open_lots} == {"SBIGOLD": 8}
    assert rc.overview(db, uid)["exceptions"] == [] and review.proposals(db, uid)["total"] == 0
    audit = db.query(PortfolioEventAudit).filter_by(user_id=uid).all()
    assert [a.action for a in audit] == ["APPROVE"]


def test_an_ipo_is_proposed_at_nses_issue_price_and_approved_as_a_lot(db):
    uid = person(db)
    _stock(db, "ZZIPO", "INE0ZZ901011")
    now = datetime.now(timezone.utc)
    db.add(IPOIssue(id=str(uuid.uuid4()), company_name="ZZ Ltd", symbol="ZZIPO", security_type="EQ", issue_price=1062, price_range_low=1008,
                    price_range_high=1062, issue_start_date=date(2025, 12, 5), issue_end_date=date(2025, 12, 9), listing_date=date(2025, 12, 12),
                    source="test", fetched_at=now, created_at=now, updated_at=now))
    ti.commit(db, uid, f(HEAD + "ZZIPO,INE0ZZ901011,2025-12-15,NSE,EQ,EQ,sell,false,14,1200,9101,9201,2025-12-15T10:00:00\n"))
    item = [i for i in review.proposals(db, uid)["items"] if i["symbol"] == "ZZIPO"][0]
    assert (item["kind"], item["quantity"], item["price"]) == ("IPO", 14, 1062)
    assert (item["acquired_on"], item["credited_on"]) == ("2025-12-10", "2025-12-11")      # issue close + 1, listing - 1
    assert item["evidence"]["band"] == [1008, 1062]
    assert ta.realised(db, uid).matches == []                                               # a proposal adds no profit
    out = review.approve(db, uid, "IPO:ZZIPO", {"price": 1000})                             # an edited price (a discount)
    assert out["lot"]["source_type"] == "IPO" and out["lot"]["price"] == 1000
    lot = db.get(PortfolioOpeningLot, out["lot"]["id"])
    assert lot.proposal["proposed"]["price"] == 1062
    assert ta.realised(db, uid).matches[0].profit == pytest.approx(14 * 200)


def test_an_ipo_without_a_price_cannot_be_approved_until_one_is_entered(db):
    uid = person(db)
    _stock(db, "ZZNEW", "INE0ZZ801011")
    sid = db.query(Stock.id).filter_by(symbol="ZZNEW").scalar()
    db.execute(text("insert into price_bars_daily (stock_id, bar_date, open, high, low, close, adj_close, volume, source) values "
                    "(:s, '2025-10-13', 330, 340, 320, 335, 335, 1, 'test')"), {"s": sid})
    ti.commit(db, uid, f(HEAD + "ZZNEW,INE0ZZ801011,2025-10-13,NSE,EQ,EQ,sell,false,522,335,9301,9401,2025-10-13T10:00:00\n"))
    item = [i for i in review.proposals(db, uid)["items"] if i["symbol"] == "ZZNEW"][0]
    assert item["kind"] == "IPO" and item["price"] is None and item["needs"] == "the issue price"
    with pytest.raises(rc.ReconcileError, match="acquisition price"):
        review.approve(db, uid, "IPO:ZZNEW")
    review.approve(db, uid, "IPO:ZZNEW", {"price": 326})
    assert ta.realised(db, uid).matches[0].invested == pytest.approx(522 * 326)


def test_a_rejected_proposal_is_not_offered_again_and_can_be_reopened(db):
    uid = person(db)
    ti.commit(db, uid, f(HEAD + "ZZOLD,INE0ZZ701011,2025-05-02,NSE,EQ,EQ,sell,false,5,100,9501,9601,2025-05-02T10:00:00\n"))
    item = [i for i in review.proposals(db, uid)["items"] if i["symbol"] == "ZZOLD"][0]
    assert item["kind"] == "EXISTING"
    out = review.reject(db, uid, item["id"], "checking the old contract notes")
    assert not [i for i in review.proposals(db, uid)["items"] if i["symbol"] == "ZZOLD"]
    review.reopen(db, uid, out["event"]["id"])
    assert [i for i in review.proposals(db, uid)["items"] if i["symbol"] == "ZZOLD"]


def test_a_demerger_is_proposed_from_nse_and_needs_the_cost_share(db):
    uid = person(db)
    parent = _stock(db, "ZZPAR", "INE0ZZ601011")
    _stock(db, "ZZKID", "INE0ZZ501011")
    db.add(NseCorporateAction(stock_id=parent.id, ex_date=date(2025, 10, 14), purpose="Demerger", action_type="OTHER", adjustment_factor=1,
                              retrieved_at=datetime.now(timezone.utc)))
    ti.commit(db, uid, f(HEAD + "ZZPAR,INE0ZZ601011,2024-06-03,NSE,EQ,EQ,buy,false,10,1000,9701,9801,2024-06-03T10:00:00\n"
                         "ZZKID,INE0ZZ501011,2026-01-28,NSE,EQ,EQ,sell,false,10,300,9702,9802,2026-01-28T10:00:00\n"))
    item = [i for i in review.proposals(db, uid)["items"] if i["kind"] == "DEMERGER"][0]
    assert (item["symbol"], item["new_symbol"], item["ratio"], item["held_on_date"], item["cost_share"]) == ("ZZPAR", "ZZKID", 1.0, 10, None)
    assert not [i for i in review.proposals(db, uid)["items"] if i["symbol"] == "ZZKID"]   # the child is not an IPO or an older holding
    with pytest.raises(review.ReviewError, match="share of cost"):
        review.approve(db, uid, item["id"])
    out = review.approve(db, uid, item["id"], {"cost_share": 68.85})
    assert out["event"]["cost_share"] == pytest.approx(0.6885)
    m = ta.realised(db, uid, "ZZKID").matches[0]
    assert m.buy_date == date(2024, 6, 3) and m.invested == pytest.approx(10 * 1000 * 0.3115)
    alloc = db.query(PortfolioFifoAllocation).filter_by(user_id=uid, symbol="ZZKID").one()
    buy = db.query(PortfolioTrade).filter_by(user_id=uid, symbol="ZZPAR").one()
    assert alloc.buy_trade_pk == buy.id and alloc.event_id == out["event"]["id"]   # the TMCV-style sale traced to the parent's buy


def test_a_buyback_on_or_after_1_october_2024_is_a_dividend_and_a_capital_loss(db):
    uid = person(db)
    ti.commit(db, uid, f(HEAD + "ZZBB,INE0ZZ401011,2025-01-02,NSE,EQ,EQ,buy,false,30,1500,9901,9911,2025-01-02T10:00:00\n"))
    review.create_event(db, uid, {"event_type": "BUYBACK", "symbol": "ZZBB", "effective_on": "2025-11-14", "quantity": 5, "price": 1800})
    tax = tr.tax(db, uid, "FY 2025-26")
    entry = [e for e in tax["entries"] if e["symbol"] == "ZZBB"][0]
    assert entry["kind"] == "BUYBACK" and entry["sell_value"] == 0 and entry["profit"] == pytest.approx(-5 * 1500)
    assert tax["buyback_dividend"] == pytest.approx(9000) and tax["event_disposals"]["BUYBACK"] == 1
    alloc = db.query(PortfolioFifoAllocation).filter_by(user_id=uid, symbol="ZZBB").one()
    assert alloc.sale_kind == "BUYBACK" and alloc.sell_trade_pk is None and alloc.event_id is not None


def test_a_holding_not_in_the_stock_list_is_never_proposed_as_delisted(db):
    """JPL listed in October 2026 and is not in the stock list yet: held by the trades, not at the broker."""
    uid = person(db)
    ti.commit(db, uid, f(HEAD + "ZZFRESH,INE0ZZ101011,2026-10-28,NSE,EQ,EQ,buy,false,12,1119,9981,9982,2026-10-28T10:00:00\n"))
    db.add(PortfolioHolding(id=str(uuid.uuid4()), user_id=uid, source="KITE", symbol="ITC", name="ITC", asset_class="EQUITY", isin="INE154A01025",
                            quantity=1, avg_price=400, value=400, as_of=datetime.now(timezone.utc)))
    db.flush()
    assert not [i for i in review.proposals(db, uid)["items"] if i["kind"] == "DELISTING"]
    stale = _stock(db, "ZZGONE", "INE0ZZ001011")
    stale.is_active = False
    ti.commit(db, uid, f(HEAD + "ZZGONE,INE0ZZ001011,2023-05-02,NSE,EQ,EQ,buy,false,10,50,9983,9984,2023-05-02T10:00:00\n"))
    gone = [i for i in review.proposals(db, uid)["items"] if i["kind"] == "DELISTING"]
    assert [(i["symbol"], i["price"]) for i in gone] == [("ZZGONE", 0.0)]


def test_while_trade_days_are_missing_a_shortfall_after_them_waits_for_the_upload(db):
    """Monthly uploads: a holding bought on a day the app has no trades for is not proposed as an older holding
    (approving it would count the purchase twice once the file arrives); a sale with nothing behind it from
    before the missing days still is. Once those days are covered, the proposal is offered."""
    from app.infrastructure.database.models import PortfolioKiteDay

    uid = person(db)
    ti.commit(db, uid, f(HEAD + "ZZSOLD,INE0ZZ201011,2026-09-01,NSE,EQ,EQ,sell,false,4,100,9991,9992,2026-09-01T10:00:00\n"
                         "ITC,INE154A01025,2026-11-02,NSE,EQ,EQ,buy,false,1,400,9993,9994,2026-11-02T10:00:00\n"))
    db.add(PortfolioHolding(id=str(uuid.uuid4()), user_id=uid, source="KITE", symbol="ZZNEW", name="ZZNEW", asset_class="EQUITY", isin="INE0ZZ301011",
                            quantity=7, avg_price=50, value=350, as_of=datetime.now(timezone.utc)))
    db.add(PortfolioHolding(id=str(uuid.uuid4()), user_id=uid, source="KITE", symbol="ITC", name="ITC", asset_class="EQUITY", isin="INE154A01025",
                            quantity=1, avg_price=400, value=400, as_of=datetime.now(timezone.utc)))
    db.flush()
    gap = review.upload_gap(db, uid)
    assert gap and gap["first"] > date(2026, 11, 2)
    queue = review.proposals(db, uid)
    assert [i["symbol"] for i in queue["items"] if i["kind"] in ("IPO", "EXISTING")] == ["ZZSOLD"]     # sold before the missing days
    assert [(w["symbol"], w["held_beyond_trades"]) for w in queue["waiting"]] == [("ZZNEW", 7)]
    assert "not uploaded yet" in queue["waiting"][0]["why"] and queue["total"] == 1
    with pytest.raises(review.ReviewError, match="no longer open"):
        review.approve(db, uid, "EXISTING:ZZNEW", {"price": 50})
    view = rc.overview(db, uid)
    held = [e for e in view["exceptions"] if e["symbol"] == "ZZNEW"]
    assert held[0]["kind"] == "HELD_NOT_BOUGHT" and "not uploaded yet" in held[0]["waiting"] and view["summary"]["waiting_for_upload"] == 1
    # the missing days are covered (read from Kite, or a file uploaded): the shortfall is offered for a decision
    for d in gap["days"]:
        db.add(PortfolioKiteDay(user_id=uid, day=date.fromisoformat(d), trades=0, read_at=datetime.now(timezone.utc)))
    db.flush()
    queue = review.proposals(db, uid)
    assert not queue["waiting"] and "EXISTING:ZZNEW" in [i["id"] for i in queue["items"]]


def test_a_missing_isin_takes_the_symbols_own(db):
    uid = person(db)
    ti.commit(db, uid, f(HEAD + "DEVYANI,INE872J01023,2025-02-03,NSE,EQ,EQ,buy,false,5,170,9951,9961,2025-02-03T10:00:00\n"
                         "DEVYANI,,2025-02-04,NSE,EQ,EQ,buy,false,5,171,9952,9962,2025-02-04T10:00:00\n"))
    assert {t.isin for t in ta.load(db, uid)} == {"INE872J01023"}


# ── Reset ─────────────────────────────────────────────────────────────────────

def test_reset_backs_up_first_and_keeps_kite_and_transfers(db, tmp_path, monkeypatch):
    uid = person(db)
    monkeypatch.setattr(reset_trades, "BACKUP_DIR", tmp_path)
    ti.commit(db, uid, f(HEAD + "ZZR,INE0ZZ301011,2025-02-03,NSE,EQ,EQ,buy,false,5,170,9971,9981,2025-02-03T10:00:00\n"))
    now = datetime.now(timezone.utc)
    db.add(PortfolioTrade(user_id=uid, symbol="ZZK", trade_date=date(2026, 12, 1), trade_type="BUY", quantity=1, price=10, trade_id="K1",
                          exchange="NSE", segment="EQ", source="KITE", imported_at=now))
    for src, sym in (("IPO", "ZZI"), ("TRANSFER_OUT", "ZZR")):
        db.add(PortfolioOpeningLot(user_id=uid, symbol=sym, source_type=src, quantity=1, price=None if src == "TRANSFER_OUT" else 100,
                                   acquired_on=date(2025, 3, 1), created_at=now, updated_at=now))
    db.flush()
    plan = reset_trades.plan(db, uid)
    assert plan["trades_removed"] == {"TRADEBOOK_CSV": 1} and plan["trades_kept"] == {"KITE": 1} and plan["lots_removed"] == {"IPO": 1}
    assert db.query(PortfolioTrade).filter_by(user_id=uid).count() == 2          # a plan changes nothing
    out = reset_trades.reset(db, uid)
    saved = json.loads(open(out["backup"]).read())
    assert len(saved["tables"]["pf_trades"]) == 2 and len(saved["tables"]["pf_opening_lots"]) == 2
    assert [t.source for t in db.query(PortfolioTrade).filter_by(user_id=uid)] == ["KITE"]
    live = db.query(PortfolioOpeningLot).filter(PortfolioOpeningLot.user_id == uid, PortfolioOpeningLot.deleted_at.is_(None)).all()
    assert [lot.source_type for lot in live] == ["TRANSFER_OUT"]


def test_reset_deletes_nothing_when_the_backup_cannot_be_written(db, monkeypatch):
    uid = person(db)
    ti.commit(db, uid, f(HEAD + "ZZS,INE0ZZ201011,2025-02-03,NSE,EQ,EQ,buy,false,5,170,9991,9992,2025-02-03T10:00:00\n"))

    def broken(*_a, **_k):
        raise OSError("disk full")
    monkeypatch.setattr(reset_trades, "backup", broken)
    with pytest.raises(OSError):
        reset_trades.reset(db, uid)
    assert db.query(PortfolioTrade).filter_by(user_id=uid).count() == 1
    assert db.query(PortfolioCorporateEvent).filter_by(user_id=uid).count() == 0
