"""Prices saved every minute: nothing is lost or changed on disk, the job knows when to run, and the charts say what was saved."""
from datetime import date, datetime, timedelta

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.fno.analysis import timecharts as tc
from app.fno.analysis.pricing import IST
from app.fno.marketdata import minutes as m
from app.fno.marketdata import record
from app.fno.marketdata.eod import EodStore, read_session
from app.fno.marketdata.live import daily_board
from app.fno.marketdata.models import DataUnavailable
from app.fno.marketdata.nse import NseData
from app.fno.marketdata.service import MarketService
from app.ingestion.nse_live_pages import NseUnavailable
from tests.fno.site import create_app
from tests.fno.test_eod import session_rows

DAY, BEFORE, EXP, LATER = date(2026, 12, 23), date(2026, 12, 22), "2026-12-29", "2027-01-25"
at = lambda h, mi, s=0, day=DAY: datetime(day.year, day.month, day.day, h, mi, s, tzinfo=IST)  # noqa: E731


def options(when, ce=100.0, volume=10, oi=50, strikes=(25_400, 25_500), lot=65):
    return m.Block.of(when, lot, {(float(k), r): (ce + i + (r == "PE"), volume * lot, oi * lot) for i, k in enumerate(strikes) for r in ("CE", "PE")})


def market(when, spot=25_450.0, vix=13.0):
    return m.Block.of(when, 1, {m.SPOT: (spot, 0, 0), m.VIX: (vix, 0, 0), (EXP, "FUT"): (spot + 10, 0, 6500), (LATER, "FUT"): (spot + 90, 0, 1300)})


@pytest.fixture
def store(tmp_path):
    return m.MinuteStore(tmp_path / "minutes.sqlite")


def fill(store, moments, **kw):
    for i, when in enumerate(moments):
        store.add([("NIFTY", m.MARKET, market(when, 25_450 + i)), ("NIFTY", EXP, options(when, 100 + i, 10 * (i + 1), **kw))])


# On disk ------------------------------------------------------------------------------------

def test_a_block_comes_back_the_same_whatever_is_in_it():
    rng = np.random.default_rng(7)
    keys = tuple((24_000.0 + 50 * i, r) for i in range(40) for r in ("CE", "PE"))
    b = m.Block(65, np.cumsum(rng.integers(30, 90, 375)) + 1_798_000_000, keys, rng.integers(0, 2_000_000_000, (375, 80, 3)))
    assert m.decode(m.encode(b)).same(b)
    with pytest.raises(ValueError):
        m.encode(m.Block(65, b.at[:1], keys[:1], np.array([[[3_000_000_000, 0, 0]]])))


def test_packing_keeps_every_figure_and_removes_the_loose_minutes(store):
    moments = [at(9, 15, 5) + timedelta(seconds=61 * i) for i in range(30)]
    fill(store, moments)
    loose = store.block("NIFTY", EXP, "2026-12-23")
    assert store.pack(DAY) == 2 and store.block("NIFTY", EXP, "2026-12-23").same(loose)
    with store._open() as db:
        assert db.execute("select count(*) from live").fetchone()[0] == 0
    assert store.status() | {"bytes": 0} == {"symbols": ["NIFTY"], "since": "2026-12-23", "last": moments[-1].isoformat(), "days": 1, "bytes": 0, "large": False}


def test_a_restart_in_the_middle_of_a_day_adds_to_what_was_packed(store):
    fill(store, [at(9, 16), at(9, 17)])
    store.pack(DAY)
    fill(store, [at(13, 0)], strikes=(25_400, 25_500, 25_600))  # a strike listed later that day
    b = store.block("NIFTY", EXP, "2026-12-23")
    assert len(b.at) == 3 and len(b.keys) == 6
    store.pack(DAY)
    again = store.block("NIFTY", EXP, "2026-12-23")
    assert again.same(b) and again.values[0, again.keys.index((25_600.0, "CE"))].tolist() == [0, 0, 0]


def test_a_copy_that_does_not_match_deletes_nothing(store, monkeypatch):
    fill(store, [at(9, 16), at(9, 17)])
    real, calls = m.decode, []

    def wrong(body):
        calls.append(1)
        b = real(body)
        return b if len(calls) < 3 else m.Block(b.lot, b.at, b.keys, b.values + 1)
    monkeypatch.setattr(m, "decode", wrong)
    with pytest.raises(ValueError):
        store.pack(DAY)
    monkeypatch.setattr(m, "decode", real)
    assert len(store.block("NIFTY", EXP, "2026-12-23").at) == 2
    with store._open() as db:
        assert db.execute("select (select count(*) from live), (select count(*) from packed)").fetchone() == (4, 0)


def test_the_same_answer_twice_is_saved_once_but_the_close_settles(store):
    assert store.add([("NIFTY", EXP, options(at(10, 0)))]) == 1 and store.add([("NIFTY", EXP, options(at(10, 0), 999))]) == 0
    assert store.block("NIFTY", EXP, "2026-12-23").values[0, 0, 0] == 10_000
    store.add([("NIFTY", EXP, options(at(15, 30)))])
    store.add([("NIFTY", EXP, options(at(15, 30), 120))])
    assert store.block("NIFTY", EXP, "2026-12-23").values[1, 0, 0] == 12_000


def test_only_days_older_than_a_year_go(store):
    old = DAY - timedelta(days=366)
    for day in (old, DAY - timedelta(days=364), DAY):
        store.add([("NIFTY", m.MARKET, market(at(10, 0, day=day)))])
    record.tidy(store, DAY, DAY, lambda _: None)
    assert list(store.held("NIFTY")) == ["2025-12-24", "2026-12-23"]


def test_nothing_saved_makes_no_file(store):
    assert store.held("NIFTY") == {} and store.status()["since"] is None and not store.path.exists()


# On the clock -------------------------------------------------------------------------------

def test_each_interval_ends_with_its_newest_prices_and_counts_its_own_volume(store):
    fill(store, [at(9, 15, 40), at(9, 16, 50), at(9, 18, 5), at(9, 30, 10)])
    s = m.sample(store.block("NIFTY", EXP, "2026-12-23"), 1)
    assert np.nonzero(s.ok)[0].tolist() == [0, 1, 2, 3, 15]  # NSE's time skipped 9:17, which shows the newest there was; 9:19 to 9:29 stay a gap
    ce = s.keys.index((25_400.0, "CE"))
    assert s.price[[0, 1, 2, 3, 15], ce].tolist() == [100, 101, 101, 102, 103]
    assert (s.volume[[0, 1, 2, 3, 15], ce] / 65).tolist() == [10, 10, 0, 10, 10] and s.oi[0, ce] == 50 * 65
    five = m.sample(store.block("NIFTY", EXP, "2026-12-23"), 5)
    assert np.nonzero(five.ok)[0].tolist() == [0, 3] and five.price[0, ce] == 102


def test_volume_before_saving_began_is_not_put_into_one_interval(store):
    fill(store, [at(13, 0), at(13, 1)])
    s = m.sample(store.block("NIFTY", EXP, "2026-12-23"), 1)
    assert (s.volume[s.ok][:, 0] / 65).tolist()[:2] == [0, 10]


def test_the_last_interval_takes_the_close_and_an_untraded_option_has_no_price(store):
    store.add([("NIFTY", EXP, options(at(15, 29, 30), 100)), ("NIFTY", LATER, options(at(15, 30), 7, volume=0))])
    store.add([("NIFTY", EXP, options(at(15, 30), 105))])
    s = m.sample(store.block("NIFTY", EXP, "2026-12-23"), 1)
    assert s.ok[-1] and s.price[-1, 0] == 105
    assert np.isnan(m.sample(store.block("NIFTY", LATER, "2026-12-23"), 60).price).all()


# Charts -------------------------------------------------------------------------------------

@pytest.fixture
def charts(tmp_path, store):
    eod = EodStore(tmp_path / "eod.sqlite")
    eod.add("NSE", BEFORE, read_session(session_rows(BEFORE), "NSE", BEFORE))
    return m.SavedCharts(store, eod), daily_board(eod, "NIFTY")


def test_a_board_from_saved_minutes_answers_like_any_other(charts, store):
    saved, closes = charts
    fill(store, [at(9, 15, 40), at(9, 20, 10), at(9, 26)])
    assert saved.covers("NIFTY") and not saved.covers("BANKNIFTY")
    b = saved.board("NIFTY", "5m", closes)
    assert b.at == [at(9, 15).isoformat(), at(9, 20).isoformat(), at(9, 25).isoformat()] and b.intraday and b.spot == [25_450, 25_451, 25_452]
    assert b.nearest == [EXP] * 3 and b.vix == [13] * 3 and b.future == [25_460, 25_461, 25_462] and b.futures[LATER] == [1300] * 3
    assert b.spot_before == [closes.spot[-1]] * 3
    x = tc.strategy(b, [("CE", 25_400.0, EXP, -1), ("PE", 25_400.0, EXP, -1)], None)
    assert x["price"] == [-201, -203, -205] and x["volume"] == [20 * 65] * 3 and x["before"][0] is not None
    assert tc.open_interest(b, None, None) == ([6500] * 3, [6500] * 3) and tc.max_pain(b, None)[0] is not None
    store.pack(DAY)
    assert saved.board("NIFTY", "5m", closes).spot == b.spot
    fill(store, [at(9, 31)])  # a newer minute is seen at once
    assert len(saved.board("NIFTY", "5m", closes)) == 4


def test_an_expiry_missing_at_a_moment_is_a_gap_and_not_a_zero(charts, store):
    fill(store, [at(9, 16)])
    store.add([("NIFTY", m.MARKET, market(at(9, 25)))])
    b = charts[0].board("NIFTY", "5m", charts[1])
    assert len(b) == 2 and b.slice(1, EXP) is None and tc.open_interest(b, [EXP], None)[0] == [6500, None]


def test_past_prices_of_a_set_need_every_leg(charts, store):
    fill(store, [at(9, 16), at(9, 31)])
    points, future = charts[0].closes("NIFTY", [("CE", 25_400.0, EXP), ("FUT", 0, EXP)], "2026-12-01")
    assert [(p[0][11:16], p[1], p[2]) for p in points] == [("09:15", [100, 25_460], 25_460), ("09:30", [101, 25_461], 25_461)] and future == EXP
    assert charts[0].closes("NIFTY", [("CE", 25_400.0, EXP), ("CE", 30_000.0, EXP)], "2026-12-01") == ([], None)
    assert charts[0].closes("NIFTY", [("CE", 25_400.0, LATER)], "2026-12-01") == ([], None)


def test_the_pages_use_saved_minutes_and_keep_closes_for_the_days_before(tmp_path):
    eod = EodStore(tmp_path / "data" / "eod.sqlite")
    for day in (date(2026, 12, 21), BEFORE):
        eod.add("NSE", day, read_session(session_rows(day), "NSE", day))
    client, legs = TestClient(create_app(tmp_path, MarketService(None, None, eod))), [{"right": "CE", "side": "SELL", "strike": 25_400, "expiry": EXP, "lots": 1, "lot_size": 65, "entry": 1}]
    past = lambda: client.post("/api/strategy-prices", json={"symbol": "NIFTY", "legs": legs}).json()  # noqa: E731
    ask = {"symbol": "NIFTY", "every": "5m", "strategies": [{}], "oi": {}, "pcr": {}, "max_pain": {}, "iv": {}, "vix": True, "future_price": True, "futures": [EXP], "futures_change": [EXP], "by_strike": {}}
    assert past()["every"] == "day" and client.get("/api/status").json()["minutes"]["since"] is None
    assert client.post("/api/live-charts", json=ask).status_code == 503
    today = datetime.now(IST).date()  # the route looks back 30 days from the real clock
    store = m.MinuteStore(tmp_path / "data" / "minutes.sqlite")
    for i in range(3):
        when = at(9, 16, day=max(today, DAY)) + timedelta(minutes=5 * i)
        store.add([("NIFTY", m.MARKET, market(when)), ("NIFTY", EXP, options(when, 100 + i, 10 * (i + 1)))])
    if today.isoformat() <= EXP:
        d = client.post("/api/live-charts", json=ask).json()
        assert d["live"] and len(d["at"]) == 3 and d["loading"] is None and d["error"] is None and d["futures_listed"] == [EXP, LATER]
        assert d["strategies"][0]["price"] and d["oi"]["ce"] == [6500] * 3 and d["pcr"]["pcr"] == [1] * 3 and d["futures"] == [6500] * 3 and d["vix"] == [13] * 3
    p = past()
    assert p["every"] == "saved" and [len(x["at"]) for x in p["points"]] == [10, 10, 25] and p["points"][-1] | {"at": 0} == {"at": 0, "price": -102, "future": 25_460}
    assert client.get("/api/status").json()["minutes"]["symbols"] == ["NIFTY"]


# The job ------------------------------------------------------------------------------------

class Nse:
    """NSE's pages on a clock that `sleep` moves. Its own time runs 40 seconds behind."""

    def __init__(self, start):
        self.now, self.down, self.asked, self.stuck, self.slept = start, lambda _: False, 0, None, []

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += timedelta(seconds=seconds)

    def __call__(self, path, params=None, ttl=60):
        self.asked += 1
        if self.down(self.now):
            raise NseUnavailable("down")
        stamp = f"{self.stuck or self.now - timedelta(seconds=40):%d-%b-%Y %H:%M:%S}"
        if path == "option-chain-contract-info":
            return {"expiryDates": ["29-Dec-2026", "25-Jan-2027"]}
        if path == "allIndices":
            return {"data": [{"index": "INDIA VIX", "last": 13.07}]}
        if path == "option-chain-v3":
            if params["expiry"] == "25-Jan-2027":
                return {"records": {}}  # listed, not traded yet
            leg = {"lastPrice": 160, "openInterest": 100, "totalTradedVolume": 7}
            return {"records": {"timestamp": stamp, "underlyingValue": 25_526, "data": [{"strikePrice": 25_400, "CE": leg, "PE": leg}]}}
        return {"timestamp": stamp, "data": [{"instrumentType": "FUTIDX", "lastPrice": 25_517, "expiryDate": "29-Dec-2026", "openInterest": 10}]}


@pytest.fixture
def job(tmp_path, store, monkeypatch):
    monkeypatch.setattr(record, "WANTED", {"NIFTY": (6, 2)})
    eod, said = EodStore(tmp_path / "eod.sqlite"), []
    eod.add("NSE", BEFORE, read_session(session_rows(BEFORE), "NSE", BEFORE))

    def run(start, holidays=None, **kw):
        site = Nse(start)
        for k, v in kw.items():
            setattr(site, k, v)
        n = record.record(store, NseData(eod, site, lambda: site.now), holidays or {}, lambda: site.now, site.sleep, said.append)
        return n, site
    return run, said


def test_a_whole_day_from_before_the_open_to_the_packed_block(job, store):
    n, _ = job[0](at(9, 10))
    b = store.block("NIFTY", EXP, "2026-12-23")
    assert 374 <= n <= 377 and len(b.at) == n and b.at[-1] % m.SECONDS == (15 * 60 + 30) * 60
    assert list(store.held("NIFTY")["2026-12-23"]) == [m.MARKET, EXP]
    with store._open() as db:
        assert db.execute("select count(*) from live").fetchone()[0] == 0


@pytest.mark.parametrize("start,holidays", [(at(9, 10, day=date(2026, 12, 26)), {}), (at(9, 10), {"2026-12-23": "Christmas"}), (at(6, 0), {}), (at(20, 0), {})])
def test_it_asks_nothing_when_the_market_is_closed(job, store, start, holidays):
    n, site = job[0](start, holidays)
    assert n == 0 and site.asked == 0 and store.held("NIFTY") == {}


def test_a_holiday_the_calendar_does_not_know_ends_the_job(job, store):
    n, site = job[0](at(9, 10), stuck=at(15, 30, day=BEFORE))
    assert n == 0 and site.now < at(9, 50) and store.held("NIFTY") == {} and "no session" in job[1][-1]


def test_a_silence_is_a_gap_and_nse_is_asked_less_often(job, store):
    n, site = job[0](at(11, 0), down=lambda t: at(12, 0) <= t < at(13, 0))
    clock = store.block("NIFTY", EXP, "2026-12-23").at % m.SECONDS
    assert not ((clock > 12 * 3600) & (clock < 13 * 3600 - 60)).any() and (clock > 13 * 3600).any()
    assert max(site.slept) <= record.LONGEST and max(site.slept) > record.EVERY


def test_a_second_copy_refuses_to_start(tmp_path):
    with record.alone(tmp_path / "x.lock") as first, record.alone(tmp_path / "x.lock") as second:
        assert first and not second
    with record.alone(tmp_path / "x.lock") as again:
        assert again


def test_the_expiries_worth_saving():
    days = [date(2026, 12, 29), date(2027, 1, 5), date(2027, 1, 12), date(2027, 1, 19), date(2027, 1, 25), date(2027, 2, 2), date(2027, 2, 23), date(2027, 3, 30), date(2027, 6, 29)]
    assert record.chosen(days, 6, 2) == days[:8] and record.chosen([days[0], days[4], days[6], days[7]], 3, 0) == [days[0], days[4], days[6]]


def test_no_expiry_at_all_is_an_error(job, tmp_path):
    with pytest.raises(DataUnavailable):
        record.read(NseData(EodStore(tmp_path / "eod.sqlite"), Nse(at(8, 0, day=BEFORE)), lambda: at(11, 0)), "NIFTY")
