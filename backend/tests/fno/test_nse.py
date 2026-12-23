"""Live prices from NSE's website: contracts become shares, the right moments, and what happens when NSE does not answer."""
from datetime import date, datetime

import pytest

from app.fno.analysis.pricing import IST
from app.fno.marketdata.eod import EodStore, read_session
from app.fno.marketdata.models import DataUnavailable
from app.fno.marketdata.nse import NseData
from app.fno.marketdata.service import MarketService
from app.ingestion.nse_live_pages import NseUnavailable
from tests.fno.test_eod import session_rows

EXP, NOW = date(2026, 12, 29), datetime(2026, 12, 23, 13, 30, tzinfo=IST)
STAMP = "23-Dec-2026 13:29:00"


class Nse:
    """NSE's answers, as read on 23 Dec 2026."""

    def __init__(self):
        self.down, self.stamp, self.asked = False, STAMP, []

    def __call__(self, path, params=None, ttl=60):
        self.asked.append(path)
        if self.down:
            raise NseUnavailable("down")
        if path == "option-chain-contract-info":
            return {"expiryDates": ["29-Dec-2026", "25-Jan-2027", "22-Dec-2026"]}
        if path == "allIndices":
            return {"data": [{"index": "NIFTY 50", "open": 25_409.6, "high": 25_526, "low": 25_312.4, "previousClose": 25_465.2}, {"index": "INDIA VIX", "last": 13.07, "previousClose": 13.38}]}
        if path == "option-chain-v3":
            leg = {"lastPrice": 160, "change": -40, "buyPrice1": 159.9, "sellPrice1": 160.1, "openInterest": 100, "changeinOpenInterest": 20, "totalTradedVolume": 7}
            return {"records": {"timestamp": self.stamp, "underlyingValue": 25_526, "data": [{"strikePrice": 25_400, "CE": leg, "PE": {**leg, "totalTradedVolume": 0}}, {"strikePrice": 25_450, "CE": {"lastPrice": 0, "openInterest": 0}}]}}
        return {"timestamp": self.stamp, "data": [{"instrumentType": "FUTIDX", "lastPrice": 25_517, "expiryDate": "29-Dec-2026", "prevClose": 25_499.9, "openInterest": 10}, {"instrumentType": "OPTIDX", "lastPrice": 5, "expiryDate": "29-Dec-2026"}]}


@pytest.fixture
def world(tmp_path):
    eod, site, clock = EodStore(tmp_path / "eod.sqlite"), Nse(), [NOW, 0.0]
    eod.add("NSE", date(2026, 12, 22), read_session(session_rows(date(2026, 12, 22)), "NSE", date(2026, 12, 22)))
    nse = NseData(eod, site, lambda: clock[0], lambda: clock[1])
    return MarketService(None, None, eod, ttl=0, nse=nse), nse, site, clock, eod


def test_the_chain_counts_shares_and_keeps_nses_own_time(world):
    c = world[0].chain("NIFTY", EXP).chain
    assert c.live and c.source == "NSE" and c.captured_at == datetime(2026, 12, 23, 13, 29, tzinfo=IST) and c.expiries == (EXP, date(2027, 1, 25))
    ce, pe = c.quotes  # an option nobody has quoted or held is left out
    assert (ce.bid, ce.ask, ce.ltp, ce.lot_size, ce.oi, ce.prev_oi, ce.volume, ce.prev_close) == (159.9, 160.1, 160, 65, 6500, 5200, 455, 200)
    assert pe.prev_close is None  # it did not trade today, so its change is not known
    assert (c.spot, c.prev_close, c.today, c.vix, c.vix_prev) == (25_526, 25_465.2, (25_409.6, 25_526, 25_312.4), 13.07, 13.38)
    assert (c.future.ltp, c.future.oi, c.future.prev_close) == (25_517, 650, 25_499.9) and c.before[0] == date(2026, 12, 22)


@pytest.mark.parametrize("at,live", [((2026, 12, 23, 9, 14), False), ((2026, 12, 23, 9, 16), True), ((2026, 12, 23, 17, 0), True), ((2026, 12, 26, 11, 0), False)])
def test_it_is_asked_from_the_open_until_the_closing_file_is_in(world, at, live):
    world[3][0] = datetime(*at, tzinfo=IST)
    assert world[1].gives_prices is live


def test_the_official_closes_take_over_once_stored(world):
    service, nse, _, clock, eod = world
    clock[0] = datetime(2026, 12, 23, 19, 0, tzinfo=IST)
    eod.add("NSE", date(2026, 12, 23), read_session(session_rows(date(2026, 12, 23)), "NSE", date(2026, 12, 23)))
    assert not nse.gives_prices and service.chain("NIFTY", EXP).chain.source == "Exchange closing prices"


def test_a_holiday_shows_closing_prices(world):
    service, _, site, _, _ = world
    site.stamp = "22-Dec-2026 15:30:00"
    assert service.chain("NIFTY", EXP).chain.source == "Exchange closing prices"
    n = len(site.asked)
    service.chain("NIFTY", EXP)
    assert len(site.asked) == n  # not asked again at once


def test_a_short_silence_is_an_error_and_a_long_one_gives_way_to_closes(world):
    service, nse, site, clock, _ = world
    assert service.chain("NIFTY", EXP).chain.live
    site.down = True
    with pytest.raises(DataUnavailable, match="NSE"):  # an old price must not pass for a live one
        service.chain("NIFTY", EXP)
    clock[1] = 200.0
    assert service.chain("NIFTY", EXP).chain.source == "Exchange closing prices" and "not answering" in nse.problem
    site.down, clock[1] = False, 300.0
    assert service.chain("NIFTY", EXP).chain.live and nse.problem is None


def test_sensex_trades_on_bse(world):
    assert not world[1].covers("SENSEX")
