"""Exchange closing files: parsing, storing, and what is worked out from a year of them."""
import math
import threading
from datetime import date, datetime, timedelta

import pytest

from app.fno.analysis import history as h
from app.fno.analysis.chain import analyse
from app.fno.analysis.pricing import IST, MARKET_CLOSE, price, years_to_expiry
from app.fno.marketdata import eod
from app.fno.marketdata.eod import EodStore, read_session
from app.fno.marketdata.models import DataUnavailable

MON, TUE, WED = date(2026, 12, 21), date(2026, 12, 22), date(2026, 12, 23)
EXP, NEXT = date(2026, 12, 29), date(2027, 1, 25)
VOL = 0.12


def raw(symbol, kind, expiry, strike="", side="", close=0.0, volume=0, oi=0, spot=25_465.2, lot=65):
    return {"TckrSymb": symbol, "FinInstrmTp": kind, "XpryDt": expiry.isoformat(), "StrkPric": str(strike), "OptnTp": side,
            "ClsPric": str(close), "SttlmPric": str(close), "HghPric": str(close * 1.01), "LwPric": str(close * 0.99), "UndrlygPric": str(spot), "OpnIntrst": str(oi),
            "TtlTradgVol": str(volume), "NewBrdLotQty": str(lot)}


def session_rows(day, symbol="NIFTY", spot=25_465.2, lot=65, oi=6500, expiries=(EXP, NEXT), step=50, volume=10):
    """A tidy market priced at one volatility, with the forward equal to spot plus carry."""
    index = symbol in ("NIFTY", "BANKNIFTY", "SENSEX")
    rows = [raw(symbol, "IDF" if index else "STF", expiries[0], close=spot * 1.001, oi=1000, spot=spot, lot=lot)]
    mid = round(spot / step) * step
    for e in expiries:
        t = years_to_expiry(datetime.combine(day, MARKET_CLOSE, IST), e)
        for k in range(mid - 6 * step, mid + 7 * step, step):
            rows += [raw(symbol, "IDO" if index else "STO", e, k, s, price(s, spot * math.exp(0.065 * t), k, t, VOL),
                         volume, oi, spot, lot) for s in ("CE", "PE")]
    return rows


@pytest.fixture
def store(tmp_path):
    s = EodStore(tmp_path / "data" / "eod.sqlite")
    s.add("NSE", MON, read_session(session_rows(MON, spot=25_562.55, oi=5200), "NSE", MON))
    s.add("NSE", TUE, read_session(session_rows(TUE) + session_rows(TUE, "RELIANCE", 1235, 500, step=10), "NSE", TUE))
    return s


def test_volume_is_in_shares_on_both_exchanges():
    nse = read_session(session_rows(TUE), "NSE", TUE)
    bse = read_session(session_rows(TUE, "SENSEX", 82_800, 20, step=100, volume=200), "BSE", TUE)
    assert nse.contracts[0][6] == 10 * 65 and bse.contracts[0][6] == 200


def test_expiring_contracts_and_other_symbols_are_left_out():
    rows = session_rows(TUE) + [raw("NIFTY", "IDO", TUE, 25_400, "CE", 25_465.2, 5, 100), raw("FINNIFTY", "IDO", EXP, 27_000, "CE", 5, 5, 5)]
    s = read_session(rows, "NSE", TUE)
    assert {c[2] for c in s.contracts} == {EXP.isoformat(), NEXT.isoformat()} and {d[0] for d in s.daily} == {"NIFTY"}


def test_chain_at_the_close(store):
    c = store.chain("NIFTY", EXP)
    assert (c.spot, c.prev_close, c.live, c.closing) == (25_465.2, 25_562.55, False, True)
    assert c.captured_at == datetime(2026, 12, 22, 15, 30, tzinfo=IST) and c.expiries == (EXP, NEXT)
    assert c.future.ltp == pytest.approx(25_465.2 * 1.001)
    a = analyse(c)
    assert a.forward_basis == "parity" and a.atm_iv == pytest.approx(VOL, abs=1e-3)
    at = next(r for r in a.rows if r.strike == a.atm_strike)
    assert at.call.quote.bid is None and at.call.price_basis == "close" and at.call.oi_change == 1300
    assert (at.call.buildup, at.put.buildup) == ("Short build-up", "Long build-up")  # the index fell


def test_untraded_contract_has_no_price(store):
    s = read_session(session_rows(WED) + [raw("NIFTY", "IDO", EXP, 24_000, "CE", 1500, 0, 900)], "NSE", WED)
    store.add("NSE", WED, s)
    row = analyse(store.chain("NIFTY", EXP)).rows[0]
    assert row.strike == 24_000 and row.call.price is None and row.call.quote.oi == 900


def test_previous_oi_only_from_a_confirmed_previous_session(store):
    assert store.contracts_before("NIFTY", EXP, WED)[25_450, "CE"][1] == 6500
    # Thursday was never checked, so Tuesday's close cannot be called "the previous close" on Friday.
    assert store.contracts_before("NIFTY", EXP, date(2026, 12, 25)) is None
    store.add("NSE", WED, None)
    store.add("NSE", date(2026, 12, 24), None)
    assert store.contracts_before("NIFTY", EXP, date(2026, 12, 25))[25_450, "CE"][1] == 6500


def test_missing_days(store):
    now = datetime(2026, 12, 23, 14, 0, tzinfo=IST)
    assert ("NSE", TUE) not in store.missing(now, 5) and ("BSE", TUE) in store.missing(now, 5)
    assert ("NSE", WED) not in store.missing(now, 5)  # not published yet
    assert ("NSE", WED) in store.missing(now.replace(hour=19), 5)
    sunday = date(2026, 12, 20)
    assert ("NSE", sunday) in store.missing(now, 5)  # there may have been a special session
    store.add("NSE", sunday, None)
    assert ("NSE", sunday) not in store.missing(now, 5)  # and once is enough


def test_fill_skips_failures_and_does_not_call_a_late_file_a_holiday(store, monkeypatch):
    def fake(job):
        x, day = job
        return (False, None) if x == "BSE" else (True, None)
    monkeypatch.setattr(eod, "download", fake)
    store.fill(datetime(2026, 12, 23, 19, 0, tzinfo=IST), 5)
    left = store.missing(datetime(2026, 12, 31, 19, 0, tzinfo=IST), 10)
    assert ("NSE", WED) in left and ("BSE", TUE) in left and ("NSE", date(2026, 12, 18)) not in left


def test_futures_by_month_and_the_last_day_of_an_expiry(store, monkeypatch):
    rows = session_rows(TUE) + [raw("NIFTY", "IDF", NEXT, close=25_669.8, oi=2000), {**raw("NIFTY", "IDO", TUE, 25_400, "PE", 25_465.2, 5, 100), "LastPric": "0.05"},
                                raw("NIFTY", "IDO", TUE, 25_450, "CE", 25_465.2, 0, 300)]
    monkeypatch.setattr(eod, "download", lambda job: (True, read_session(rows, "NSE", TUE) if job == ("NSE", TUE) else None))
    before = store.chain("NIFTY", EXP), store.daily("NIFTY"), store.by_expiry("NIFTY")
    with store._open() as db:  # as stored before these were kept
        for name in ("futures", "ending", "details"):
            db.execute(f"delete from {name}")
    assert store.without_details(MON) == [("NSE", TUE), ("NSE", MON)] and store.without_details(TUE) == [("NSE", TUE)]
    store.refill(datetime(2026, 12, 23, 14, 0, tzinfo=IST), 1)
    assert store.futures_by_month("NIFTY") == {TUE.isoformat(): {EXP.isoformat(): (pytest.approx(25_490.67, abs=.01), 1000), NEXT.isoformat(): (25_669.8, 2000)}}
    assert [tuple(c) for c in store.ending("NIFTY")[TUE.isoformat()]] == [(TUE.isoformat(), 25_400, "PE", 0.05, 325, 100, 65), (TUE.isoformat(), 25_450, "CE", None, 0, 300, 65)]
    assert store.without_details(TUE) == [] and before == (store.chain("NIFTY", EXP), store.daily("NIFTY"), store.by_expiry("NIFTY"))
    store.rename([("NIFTY", "NEW", WED.isoformat())])
    assert store.ending("NEW") and store.futures_by_month("NEW") and not store.ending("NIFTY")


def test_a_weekend_session_is_the_previous_close(store):
    saturday, monday = date(2026, 12, 26), date(2026, 12, 28)
    for day in (WED, date(2026, 12, 24), date(2026, 12, 25)):
        store.add("NSE", day, None)
    assert store.session_before("NIFTY", monday) == TUE
    store.add("NSE", saturday, read_session(session_rows(saturday), "NSE", saturday))
    assert store.session_before("NIFTY", monday) == saturday


def test_every_strike_of_every_day_is_kept(store):
    kept = store.contracts("NIFTY")
    assert list(kept) == [MON.isoformat(), TUE.isoformat()] and len(kept[TUE.isoformat()]) == 13 * 2 * 2
    expiry, strike, side, close, volume, oi, lot = kept[TUE.isoformat()][0]
    assert (expiry, strike, side, volume, oi, lot) == (EXP.isoformat(), 25_150, "CE", 650, 6500, 65) and close > 300


def test_high_and_low_are_on_the_cash_price(store):
    assert store.bars("NIFTY")[1] == ("2026-12-22", pytest.approx(25_465.2 * 1.01), pytest.approx(25_465.2 * 0.99), 25_465.2)


def test_one_connection_at_a_time(store):
    # SQLite 3.51.0 locks up for good when connections open and close at the same moment.
    done = threading.Event()
    with store._open():
        threading.Thread(target=lambda: (EodStore(store.path).coverage(), done.set()), daemon=True).start()
        assert not done.wait(0.2)
    assert done.wait(5)


def test_empty_store_explains_itself(tmp_path):
    s = EodStore(tmp_path / "eod.sqlite")
    with pytest.raises(DataUnavailable, match="app.fno.marketdata.eod"):
        s.underlyings()
    with pytest.raises(DataUnavailable, match="TCS"):
        s.chain("TCS", EXP)


# ---------- a year of closes ----------

def test_constant_iv_interpolates_variance_and_ignores_the_last_days():
    assert h.constant_iv([(20, 0.10), (40, 0.10)]) == pytest.approx(0.10)
    mixed = h.constant_iv([(20, 0.10), (40, 0.20)])
    assert mixed == pytest.approx(math.sqrt((0.01 * 20 * 0.5 + 0.04 * 40 * 0.5) / 30))
    assert h.constant_iv([(1, 0.90), (28, 0.12), (35, 0.12)]) == pytest.approx(0.12)
    assert h.constant_iv([(7, 0.12)]) is None and h.constant_iv([(90, 0.12)]) is None


def year(n=120, close=lambda i: 100 + i % 5, lot=lambda i: 10, iv=lambda i: 0.2 + i * 0.001):
    days = [(date(2026, 1, 1) + timedelta(days=i)).isoformat() for i in range(n)]
    ahead = lambda d: (date.fromisoformat(d) + timedelta(days=30)).isoformat()  # noqa: E731
    return ([(d, close(i), 1000) for i, d in enumerate(days)],
            [(d, e, lot(i), 100, iv(i), 8, 500, 400, 100) for i, d in enumerate(days) for e in (ahead(d), "2027-06-30")])


def test_standing_against_the_past_year():
    s = h.standing(h.series(*year()))
    assert s["percentile"] == 1 and s["rank"] == pytest.approx(1) and s["days"] == 120
    assert h.standing(h.series(*year(40))) is None


def test_a_split_is_adjusted_but_a_crash_is_not():
    half = lambda i: 200 if i < 60 else 100  # noqa: E731
    split = h.series(*year(close=half, lot=lambda i: 10 if i < 60 else 20))
    assert split[0]["close"] == 100 and split[70]["rv"] == pytest.approx(0)
    crash = h.series(*year(close=half))
    assert crash[0]["close"] == 200 and crash[70]["rv"] > 1


def test_a_split_on_a_day_of_a_large_move():
    """BOSCHLTD on 23 December 2026: 20 shares for one, and the share rose 19% the same day."""
    old, new = {"2026-12-29": 25, "2027-01-25": 15}, {"2026-12-29": 500, "2027-01-25": 300, "2027-03-30": 300}
    assert h.split_between(old, 54_742.64, new, 3_269.62) == 20
    assert h.split_between(old, 54_742.64, old, 43_000) == 1  # a real fall
    assert h.split_between({"a": 25}, 1000, {"a": 50}, 1010) == 1 and h.split_between({"a": 100}, 1000, {"a": 125}, 990) == 1  # only the lot was changed
    assert h.split_between({"a": 25}, 1000, {"b": 50}, 500) == 1  # no contract in common
    assert h.split_between({"a": 100}, 1000, {"a": 120}, 850) == 1.2
    daily, rows = year(close=lambda i: 200 if i < 60 else 100, lot=lambda i: 10 if i < 60 else 20)
    days = h.series(daily, rows)
    assert days[0]["future_oi"] == 2000 and days[0]["call_oi"] == 2000 and days[70]["future_oi"] == 1000  # on today's share count
    assert h.expiry_oi(daily, rows, "2027-06-30")[0]["put_oi"] == 800 and h.expiry_oi(daily, rows, "2027-06-30")[-1]["put_oi"] == 400


def test_scorecard_compares_the_cost_with_the_move():
    days = ["2026-12-15", "2026-12-16", "2026-12-22"]
    daily = [(days[0], 26_000, 0), (days[1], 25_900, 0), (days[2], 25_465.2, 0)]
    rows = [("2026-12-14", "2026-12-15", 65, 26_000, 0.1, 100, 1, 1, 1), (days[0], days[2], 65, 26_000, 0.1, 378.95, 1, 1, 1),
            (days[1], days[2], 65, 25_900, 0.1, 300, 1, 1, 1)]
    assert h.scorecard(daily, rows) == [{"start": days[0], "expiry": days[2], "strike": 26_000, "cost": 378.95,
                                         "move": pytest.approx(534.8), "close": 25_465.2}]


@pytest.mark.parametrize("price_change,oi_change,name", [
    (1, 1, "Long build-up"), (-1, 1, "Short build-up"), (1, -1, "Short covering"), (-1, -1, "Long unwinding"), (0, 5, None), (None, 5, None)])
def test_buildup(price_change, oi_change, name):
    assert h.buildup(price_change, oi_change) == name


def test_screen(store):
    rows = {r["symbol"]: r for r in h.screen(store.daily(), store.by_expiry())}
    assert set(rows) == {"NIFTY"}  # RELIANCE has a single day, so nothing to compare
    assert rows["NIFTY"]["change"] == pytest.approx(25_465.2 / 25_562.55 - 1) and rows["NIFTY"]["percentile"] is None
