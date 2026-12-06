"""Trade analytics arithmetic (app/portfolio/trade_engine.py), the broker trade-history parsers,
and the rule that a broker's own record of a trade wins over a file's or the sheet's."""
from datetime import date

import pytest

from app.portfolio import brokers, trade_engine as te, tradebook
from tests.portfolio.test_portfolio_connections import person


def T(i, sym, d, side, qty, price):
    return te.Trade(i, sym, date.fromisoformat(d), side, qty, price)


def test_realised_profit_is_first_in_first_out():
    trades = [T(1, "ITC", "2024-01-01", "BUY", 10, 100), T(2, "ITC", "2024-01-11", "BUY", 10, 200),
              T(3, "ITC", "2024-02-01", "SELL", 5, 180), T(4, "ITC", "2024-03-01", "BUY", 5, 120)]
    w = te.realise(trades)
    m = w.matches[0]
    assert m.buy_price == 100 and m.qty == 5 and m.profit == 400 and m.return_pct == 80     # the earliest lot, not an average
    assert m.buy_date == date(2024, 1, 1) and m.holding_days == 31
    lot = w.open_lots[0]
    assert lot.qty == 20 and lot.avg_price == pytest.approx((5 * 100 + 10 * 200 + 5 * 120) / 20)   # what is left of each lot
    neg = te.realise([T(1, "X", "2024-01-01", "SELL", 3, 10)])
    assert neg.negative_inventory == ["X"] and neg.unmatched_sells[0].qty == 3 and not neg.matches


def test_a_sale_across_two_lots_is_one_match_at_their_combined_cost():
    w = te.realise([T(1, "A", "2024-01-01", "BUY", 10, 100), T(2, "A", "2024-02-01", "BUY", 10, 200), T(3, "A", "2024-03-01", "SELL", 15, 300)])
    assert len(w.matches) == 1 and w.matches[0].qty == 15 and w.matches[0].invested == 2000 and w.matches[0].profit == 2500


def test_a_lot_of_unknown_cost_gives_no_profit_and_no_loss():
    opening = te.Trade(-7, "P", date(2024, 1, 1), "BUY", 10, 0.0, kind="OPENING", pending=True)
    w = te.realise([opening, T(1, "P", "2024-01-05", "BUY", 5, 100), T(2, "P", "2024-02-01", "SELL", 12, 150)])
    assert [(t.id, q) for t, q in w.pending_cost] == [(2, 10)]            # ten came from the lot of unknown cost
    assert w.matches[0].qty == 2 and w.matches[0].profit == 100           # only the two bought shares are realised
    assert not w.unmatched_sells and w.open_lots[0].qty == 3 and w.pending_held == {}


def test_same_day_buy_is_matched_before_the_sale():
    w = te.realise([T(2, "A", "2024-01-01", "SELL", 5, 11), T(1, "A", "2024-01-01", "BUY", 5, 10)])
    assert len(w.matches) == 1 and w.matches[0].holding_days == 0 and w.matches[0].profit == 5


def test_tax_lots_are_first_in_first_out():
    lots, still = te.run_fifo([T(1, "A", "2023-01-02", "BUY", 10, 100), T(2, "A", "2024-06-01", "BUY", 10, 200),
                               T(3, "A", "2024-08-01", "SELL", 15, 300)])
    assert [(lot.buy_date.isoformat(), lot.qty, lot.profit) for lot in lots] == [("2023-01-02", 10, 2000), ("2024-06-01", 5, 500)]
    assert te.tax_kind(lots[0].holding_days, lots[0].buy_date, lots[0].sell_date) == "LTCG"
    assert te.tax_kind(lots[1].holding_days, lots[1].buy_date, lots[1].sell_date) == "STCG"
    assert still == {"A": [[date(2024, 6, 1), 5, 200]]}


def test_tax_rates_follow_the_sale_date():
    assert te.tax_rate("STCG", date(2024, 7, 22)) == 15 and te.tax_rate("STCG", date(2024, 7, 23)) == 20
    assert te.tax_rate("LTCG", date(2024, 7, 22)) == 10 and te.tax_rate("LTCG", date(2025, 1, 1)) == 12.5
    assert te.ltcg_exemption(2023) == 100000 and te.ltcg_exemption(2024) == 125000
    assert te.financial_year(date(2025, 3, 31)) == "FY 2024-25" and te.financial_year(date(2025, 4, 1)) == "FY 2025-26"
    assert te.tax_kind(0, date(2024, 2, 29), date(2025, 3, 1)) == "STCG" and te.tax_kind(0, date(2024, 2, 29), date(2025, 3, 2)) == "LTCG"


def test_xirr_and_cagr():
    assert te.xirr_solve([(date(2024, 1, 1), -10000), (date(2025, 1, 1), 11000)]) == pytest.approx(9.97, abs=0.05)
    assert te.xirr_solve([(date(2024, 1, 1), -1000), (date(2024, 6, 1), -500)]) is None
    assert te.cagr(100000, 180000, 1.75) == pytest.approx(39.9, abs=0.1)
    w = te.windowed_xirr([T(1, "A", "2024-01-01", "BUY", 100, 100)], None, date(2025, 1, 1), {"A": 110})
    assert w["xirr"] == pytest.approx(9.97, abs=0.05) and w["gain"] == pytest.approx(1000)


def test_zerodha_charges():
    delivery = te.charges(100000, 110000, intraday=False)
    assert delivery["brokerage"] == 0 and delivery["stt"] == pytest.approx(210) and delivery["stamp"] == pytest.approx(15)
    intraday = te.charges(100000, 100500, intraday=True)
    assert intraday["brokerage"] == 40 and intraday["stt"] == pytest.approx(25.125) and intraday["stamp"] == pytest.approx(3)


def test_risk_of_ruin_needs_enough_trades_and_reads_payoffs():
    assert te.risk_of_ruin([5.0] * 5, 0.1) is None
    assert te.risk_of_ruin([2.0, -1.0] * 20, 0.05) == 0
    assert te.risk_of_ruin([-10.0] * 20, 0.5) == 100


def test_insights_and_anomalies():
    w = te.realise([T(1, "A", "2024-01-01", "BUY", 1, 100), T(2, "A", "2024-01-02", "SELL", 1, 90),
                    T(3, "B", "2024-01-01", "BUY", 1, 100), T(4, "B", "2024-06-01", "SELL", 1, 150)])
    out = te.insights(w.matches, [])
    titles = [i["title"] for i in out["insights"]]
    assert "B is your top performer" in titles and any("win rate is 50.0%" in t for t in titles)
    assert out["warnings"][0]["title"].startswith("Short-term trading")
    jump = te.anomalies([T(1, "C", "2024-01-01", "BUY", 1, 1000), T(2, "C", "2024-03-01", "BUY", 1, 90)], te.realise([]))
    assert jump[0]["type"] == "stock_split"


def test_dhan_and_upstox_trade_history_shapes():
    dhan = brokers.parse_dhan_trades([
        {"exchangeTradeId": "15095481", "exchangeOrderId": "1100000000001", "orderId": "112111182045", "transactionType": "BUY",
         "exchangeSegment": "NSE_EQ", "productType": "CNC", "tradingSymbol": "TATAMOTORS", "isin": "INE155A01022", "tradedQuantity": 40,
         "tradedPrice": 395.25, "instrument": "EQUITY", "exchangeTime": "2022-12-30 10:00:46", "createTime": "NA"},
        {"exchangeTradeId": "1", "transactionType": "SELL", "exchangeSegment": "NSE_FNO", "instrument": "DERIVATIVES", "tradedQuantity": 1, "tradedPrice": 1}])
    assert len(dhan) == 1 and dhan[0]["trade_date"] == date(2022, 12, 30) and dhan[0]["exchange"] == "NSE" and dhan[0]["trade_id"] == "15095481"
    upstox = brokers.parse_upstox_trades([{"exchange": "NSE", "segment": "EQ", "quantity": 5, "amount": 5000, "trade_id": "77",
                                           "trade_date": "2023-05-02", "transaction_type": "SELL", "price": 1000, "isin": "INE002A01018",
                                           "symbol": "RELIANCE"}])
    assert upstox[0]["symbol"] == "RELIANCE" and upstox[0]["trade_type"] == "SELL" and upstox[0]["quantity"] == 5
    with pytest.raises(brokers.BrokerError, match="no trade history"):
        brokers.fetch_trades("GROWW", "t")


def test_dhan_history_walks_back_until_the_trades_stop(monkeypatch):
    calls = []

    def fake(url, headers):
        calls.append(url)
        start = url.split("/trades/")[1].split("/")[0]
        page = int(url.rsplit("/", 1)[1])
        if page == 0 and start >= "2025-07-01":
            return [{"exchangeTradeId": start, "transactionType": "BUY", "exchangeSegment": "NSE_EQ", "instrument": "EQUITY",
                     "tradingSymbol": "ITC", "tradedQuantity": 1, "tradedPrice": 400, "exchangeTime": f"{start} 10:00:00"}]
        return []

    monkeypatch.setattr(brokers, "_get", fake)
    rows = brokers.fetch_trades("DHAN", "t", None, date(2026, 6, 30))
    assert len(rows) == 4 and len({r["trade_id"] for r in rows}) == 4
    assert sum(1 for u in calls if u.endswith("/0")) == 8   # four windows with trades, then four empty ones


def test_the_brokers_record_wins_over_the_sheet(db):
    me = person(db, "trade-engine-test@example.com")
    row = {"symbol": "ITC", "isin": "INE154A01025", "exchange": "NSE", "segment": "EQ", "series": "EQ", "trade_date": date(2026, 1, 5),
           "trade_type": "BUY", "quantity": 10.0, "price": 410.0, "trade_id": "999001", "order_id": None, "executed_at": None}
    assert tradebook.store(db, me, [row], "GSHEET")["added"] == 1
    again = tradebook.store(db, me, [row], "KITE")
    assert again["added"] == 0 and again["confirmed_by_broker"] == 1
    from app.infrastructure.database.models import PortfolioTrade
    assert db.query(PortfolioTrade.source).filter_by(user_id=me).scalar() == "KITE"
    assert tradebook.store(db, me, [row], "GSHEET")["added"] == 0
    assert db.query(PortfolioTrade.source).filter_by(user_id=me).scalar() == "KITE"   # the sheet never takes it back


def test_a_demerged_companys_trade_keeps_its_own_symbol():
    assert tradebook.match("TMCV", "INE155A01022", {"TMCV": "NSE:TMCV", "TMPV": "NSE:TMPV"}, {"INE155A01022": "NSE:TMPV"}) == "NSE:TMCV"
    assert tradebook.match("INFIBEAM", "INE483S01020", {}, {"INE483S01020": "NSE:CCAVENUE"}) == "NSE:CCAVENUE"


def test_a_same_day_sale_is_matched_to_that_days_purchase_first():
    """As Zerodha does: the day's buys and sells pair off as intraday, and older lots stay for later sales
    (DRREDDY on 13 Feb 2025 in the user's book)."""
    r = te.fifo([T(1, "A", "2025-01-29", "BUY", 10, 100), T(2, "A", "2025-02-13", "BUY", 10, 120), T(3, "A", "2025-02-13", "SELL", 10, 121),
                 T(4, "A", "2026-10-09", "SELL", 10, 119)])
    assert [(lot.buy_date.isoformat(), lot.sell_date.isoformat(), lot.intraday) for lot in r.lots] == [
        ("2025-02-13", "2025-02-13", True), ("2025-01-29", "2026-10-09", False)]


def test_a_transfer_out_takes_the_oldest_lots_at_cost_and_is_not_a_sale():
    out = te.Trade(-9, "INFY", date(2026, 7, 6), "SELL", 43, 0.0, kind="TRANSFER")
    trades = [T(1, "INFY", "2025-10-03", "BUY", 43, 1400), T(2, "INFY", "2026-07-06", "BUY", 19, 1035.5), out, T(3, "INFY", "2026-07-30", "SELL", 9, 1155.1)]
    r = te.realise(trades)
    assert len(r.matches) == 1 and r.matches[0].buy_price == 1035.5 and r.matches[0].profit == pytest.approx(9 * 119.6)
    assert r.open_lots[0].qty == 10 and not r.unmatched_sells
    moved = [lot for lot in te.fifo(trades).lots if lot.transfer]
    assert moved[0].qty == 43 and moved[0].profit == 0                       # at cost: no gain or loss
    assert te.covered(trades)[0] == te.chronological([t for t in trades if t.kind != "TRANSFER"])   # still owned, for XIRR


def test_period_charges_follow_the_trade_dates_and_spare_etfs():
    buy = te.Trade(1, "ITC", date(2026, 3, 30), "BUY", 100, 400, isin="INE154A01025")
    sell = te.Trade(2, "ITC", date(2026, 4, 2), "SELL", 100, 420, isin="INE154A01025")
    etf = te.Trade(3, "LIQUIDCASE", date(2026, 4, 2), "SELL", 100, 114, isin="INF0R8F01034")
    c = te.period_charges([buy, sell, etf], date(2026, 4, 1), date(2027, 3, 31))
    assert c["stt"] == pytest.approx(42) and c["stamp"] == 0                   # the purchase's STT and stamp were last year's
    assert c["dp"] == pytest.approx(2 * te.DP_CHARGE) and c["sebi"] == pytest.approx((42000 + 11400) * 0.000001)
    day = te.period_charges([te.Trade(4, "A", date(2026, 5, 4), "BUY", 10, 100), te.Trade(5, "A", date(2026, 5, 4), "SELL", 10, 101)])
    assert day["dp"] == 0 and day["stt"] == pytest.approx(1010 * 0.00025) and day["brokerage"] == pytest.approx(1000 * 0.0003 + 1010 * 0.0003)
