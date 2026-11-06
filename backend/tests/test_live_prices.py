from datetime import date, timedelta

from sqlalchemy import text


def test_session_reads_the_capital_market_line():
    from app.prices.live import session

    status = {"marketState": [{"market": "Currency", "marketStatus": "Open", "tradeDate": "03-Nov-2026"},
                              {"market": "Capital Market", "marketStatus": "Closed", "tradeDate": "02-Nov-2026 15:30"}]}
    assert session(status) == (date(2026, 11, 2), False)
    assert session({"marketState": [{"market": "Capital Market", "marketStatus": "Open", "tradeDate": "03-Nov-2026 10:05"}]}) == (date(2026, 11, 3), True)
    assert session({}) == (None, False)


def test_a_stock_going_ex_today_gets_no_live_candle():
    from app.prices.live import agrees

    assert agrees(225.39, 225.39) and agrees(225.39, 226.0)
    assert not agrees(112.7, 225.39)  # a 1:1 bonus: NSE's previous close is already halved
    assert not agrees(None, 225.39) and not agrees(225.39, None)


def test_candle_keeps_the_day_range_between_updates():
    from app.prices.live import candle

    first = candle(100.0, 5000)
    assert first == {"open": 100.0, "high": 100.0, "low": 100.0, "close": 100.0, "volume": 5000}
    later = candle(97.0, 9000, before=first)
    assert later["open"] == 100.0 and later["high"] == 100.0 and later["low"] == 97.0 and later["close"] == 97.0
    # Yahoo's range wins where it is wider, and its open replaces the first price seen
    yahoo = candle(98.0, 9500, day={"open": 99.0, "high": 103.0, "low": 96.5}, before=later)
    assert yahoo == {"open": 99.0, "high": 103.0, "low": 96.5, "close": 98.0, "volume": 9500}


def test_live_candle_is_written_and_left_out_of_what_is_stored(db):
    from app.prices import store
    from app.prices.live import LIVE_NSE, write

    sid, symbol, last_day, close = db.execute(text(
        "select p.stock_id, s.symbol, p.bar_date, p.close::float from price_bars_daily p join stocks s on s.id = p.stock_id "
        "where coalesce(s.exchange, 'NSE') <> 'BSE' and p.source <> 'live_nse' order by p.bar_date desc, p.stock_id limit 1")).one()
    day = last_day + timedelta(days=1)
    db.execute(text("delete from price_bars_daily where bar_date >= :d"), {"d": day})
    snap = {"day": day, "open": True, "indices": {}, "stocks": {symbol: {"last": close * 1.01, "previous": close, "volume": 1234}}}
    got = write(db, snap)
    assert got["stocks"] == 1
    row = db.execute(text("select close::float, source, volume from price_bars_daily where stock_id = :s and bar_date = :d"), {"s": sid, "d": day}).one()
    assert abs(row[0] - close * 1.01) < 0.01 and row[1] == LIVE_NSE and row[2] == 1234
    assert store.last_price_dates(db)[sid] == last_day  # the nightly job still reads this day

    snap["stocks"][symbol]["previous"] = close * 1.5  # went ex today: no candle
    db.execute(text("delete from price_bars_daily where bar_date = :d"), {"d": day})
    assert write(db, snap)["mismatched"] == 1
