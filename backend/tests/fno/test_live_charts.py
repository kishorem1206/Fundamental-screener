"""Charts over time: the calculations, and laying Kite's candles and quotes on one axis."""
import math
from datetime import date, datetime, timedelta

import numpy as np
import pytest

from app.fno.analysis import timecharts as tc
from app.fno.analysis.pricing import IST, price
from app.fno.marketdata import live
from app.fno.marketdata.eod import EodStore, read_session
from app.fno.marketdata.models import ChainSnapshot, DataUnavailable, Future, OptionQuote
from app.fno.marketdata.service import MarketService
from tests.fno.test_eod import raw, session_rows

EXP, NEXT = "2026-12-29", "2027-01-25"
STRIKES = [24_000 + 50 * i for i in range(61)]


def board(slices, spot, days, **kw):
    """`slices` is one {strike: ((ce, pe) price, (ce, pe) volume, (ce, pe) oi)} per point."""
    made = [tc.Slice(np.array(sorted(s), float), *(np.array([s[k][i] for k in sorted(s)], float) for i in range(3))) for s in slices]
    n = len(made)
    return tc.Board(at=days, day=[d[:10] for d in days], spot=spot, spot_before=[None] * n, vix=[None] * n, nearest=[EXP] * n,
                    slice=lambda t, e: made[t], before=lambda t, e: made[t - 1] if t else None, years=lambda t, e: 6 / 365, **kw)


def at(ce, pe, volume=(10, 10), oi=(100, 100)):
    return (ce, pe), volume, oi


def test_the_moving_straddle_follows_the_forward_and_compares_the_same_strike():
    a = {100: at(4, 2), 105: at(1.5, 4.5), 110: at(.4, 8.4)}
    b = {100: at(6.5, 1), 105: at(3, 2.6), 110: at(1, 5.6)}
    x = tc.strategy(board([a, b], [102, 105.4], ["2026-12-22", "2026-12-23"]), None, None)
    assert x["strike"] == [100, 105] and x["price"] == [6, pytest.approx(5.6)]
    assert x["before"] == [None, pytest.approx(6.0)]  # the 105 straddle the day before, not the 100 one
    assert x["legs"] == [[4, 3], [2, 2.6]] and x["ce_oi"] == [100, 100]


def test_vwap_starts_again_each_day_and_only_within_the_day():
    s = [{100: at(p, p, (v, v))} for p, v in ((1, 10), (2, 30), (5, 0), (3, 10))]
    days = ["2026-12-22T09:15", "2026-12-22T09:20", "2026-12-22T09:25", "2026-12-23T09:15"]
    legs = [("CE", 100, EXP, 1), ("PE", 100, EXP, 1)]
    assert tc.strategy(board(s, [100] * 4, days, intraday=True), legs, None)["vwap"] == [2, 3.5, 3.5, 6]
    assert tc.strategy(board(s, [100] * 4, days), legs, None)["vwap"] == [None] * 4


def test_a_sold_leg_counts_as_minus_and_a_missing_price_leaves_a_gap():
    s = [{100: at(4, 2), 105: at(1.5, 5)}, {100: at(4, 2), 105: at(math.nan, 5)}]
    x = tc.strategy(board(s, [100, 100], ["2026-12-22", "2026-12-23"]), [("CE", 100, EXP, 2), ("CE", 105, EXP, -1)], None)
    assert x["price"] == [6.5, None] and x["legs"][0] == [4, 4] and x["volume"][0] == 30 and x["pe_oi"] == [None, None]


def test_open_interest_pcr_and_change():
    s = [{100: at(1, 1, oi=(10, 30)), 105: at(1, 1, oi=(40, 20))}, {100: at(1, 1, oi=(20, 30)), 105: at(1, 1, oi=(40, 60))}]
    b = board(s, [100, 100], ["2026-12-22", "2026-12-23"])
    ce, pe = tc.open_interest(b, [EXP], None)
    assert (ce, pe) == ([50, 60], [50, 90]) and tc.change(pe) == [None, 40] and tc.ratio(ce, pe) == [1, 1.5]
    assert tc.open_interest(b, [EXP], {105.0}) == ([40, 40], [20, 60])
    assert tc.open_interest(b, [EXP], set()) == ([None, None], [None, None])
    assert tc.open_interest_change(b, [EXP], None) == ([None, 10], [None, 40])


def test_open_interest_change_compares_one_expiry_with_itself_when_the_nearest_moves_on():
    each = {EXP: [10, 25, 0], NEXT: [4, 6, 9]}  # EXP is nearest at the first two points
    b = board([{100: at(1, 1)}] * 3, [100] * 3, ["2026-12-28", "2026-12-29", "2026-12-30"])
    b.nearest = [EXP, EXP, NEXT]
    b.slice = lambda t, e: tc.Slice(np.array([100.0]), np.ones((1, 2)), np.ones((1, 2)), np.full((1, 2), float(each[e][t])))
    assert tc.open_interest(b, None, None)[0] == [10, 25, 9]
    assert tc.open_interest_change(b, None, None)[0] == [None, 15, 3]


def test_max_pain_agrees_with_the_chain():
    from app.fno.analysis.chain import max_pain
    rng = np.random.default_rng(3)
    for _ in range(20):
        oi = {k: tuple(int(v) for v in rng.integers(0, 1000, 2)) for k in range(100, 200, 5)}
        b = board([{k: at(1, 1, oi=v) for k, v in oi.items()}], [150], ["2026-12-22"])
        quotes = [OptionQuote("x", k, r, 1, 1, None, None, 0, v[i]) for k, v in oi.items() for i, r in enumerate(("CE", "PE"))]
        assert tc.max_pain(b, None) == [max_pain(quotes)]


def test_volatility_at_the_money_and_at_one_strike():
    t = 6 / 365
    s = {k: at(*(price(r, 25_480, k, t, .1 + abs(k - 25_480) / 1e5) for r in ("CE", "PE"))) for k in STRIKES}
    b = board([s], [25_455], ["2026-12-22"])
    assert tc.option_iv(b, None)[0] == pytest.approx(.1002, abs=1e-4) and b.money(0, EXP).forward == pytest.approx(25_480, abs=.5)
    assert tc.option_iv(b, None, 25_600)[0] == pytest.approx(.1012, abs=1e-4)
    assert tc.option_iv(b, None, 1.0) == [None]


def test_iv_percentile_uses_only_the_days_before():
    past = [((date(2026, 1, 1) + timedelta(days=i)).isoformat(), .1 + i / 1000) for i in range(100)]
    b = board([{100: at(1, 1)}] * 2, [100, 100], ["2026-01-20", "2026-04-01"])
    assert tc.iv_percentile(b, [.15, .1445], past) == [None, pytest.approx(45 / 90)]  # too little history, then 45 of 90 days


# ---------- within the day ----------

SESSIONS = (date(2026, 12, 21), date(2026, 12, 22))
TODAY = date(2026, 12, 23)


class FakeKite:
    streaming = False
    """Quotes and five-minute candles. An option's close rises by one each candle, and its OI by 1,000."""
    name, connected, gives_prices = "Zerodha Kite", True, True

    def __init__(self):
        self.now = datetime(2026, 12, 23, 9, 32, tzinfo=IST)
        self.asked, self.fail = [], None

    def minutes(self):
        for day in (*SESSIONS, TODAY):
            t = datetime(day.year, day.month, day.day, 9, 15, tzinfo=IST)
            while t <= self.now and t.hour * 60 + t.minute < 15 * 60 + 30:
                yield t
                t += timedelta(minutes=5)

    def tokens(self, symbol):
        return {"spot": 1, "vix": 2}

    def contract_tokens(self, symbol):
        keys = [(e, float(k), r) for e in (EXP, NEXT) for k in STRIKES for r in ("CE", "PE")] + [(EXP, 0.0, "FUT")]
        return {k: 100 + i for i, k in enumerate(keys)}

    def past(self, token, minutes, since, until):
        self.asked.append(token)
        if self.fail and token > 2:
            raise DataUnavailable(self.fail)
        if token == 1:
            return [(t, 25_450.0, 0, 0) for t in self.minutes()]
        if token == 2:
            return [(t, 13.0, 0, 0) for t in self.minutes()]
        return [(t, 100.0 + i, 10, 1000 * (i + 1)) for i, t in enumerate(self.minutes())]

    def expiries(self, symbol):
        return [date.fromisoformat(EXP), date.fromisoformat(NEXT)]

    def chain(self, symbol, expiry):
        quotes = [OptionQuote(f"{k}{r}", float(k), r, 65, 555.0, None, None, 9999, 777_000 if abs(k - 25_450) <= 250 else 5) for k in STRIKES for r in ("CE", "PE")]
        return ChainSnapshot("NIFTY", self.name, True, self.now, expiry, tuple(self.expiries(symbol)), 25_460.0, 25_465.2, tuple(quotes), vix=13.5)

    def futures(self, symbol):
        return [Future("F", 25_500, date.fromisoformat(EXP), 65, None, 12_000_000)]


@pytest.fixture
def world(tmp_path):
    store = EodStore(tmp_path / "eod.sqlite")
    for day, spot in zip(SESSIONS, (25_562.55, 25_465.2)):
        store.add("NSE", day, read_session(session_rows(day, spot=spot), "NSE", day))
    kite = FakeKite()
    service = MarketService(kite, None, store, ttl=0)
    return kite, live.LiveCharts(service), live.daily_board(store, "NIFTY"), store


def loaded(charts, need, closes, every="5m"):
    charts.board("NIFTY", every, need, closes)
    live.wait(charts)
    return charts.board("NIFTY", every, need, closes)


def test_strikes_near_the_price_come_first_and_nothing_is_shown_early(world):
    kite, charts, closes, _ = world
    need = live.Need(near=frozenset([EXP]), full=frozenset([EXP]))
    _, first = charts.board("NIFTY", "5m", need, closes)
    assert first.done < first.total and not first.full and first.seconds > 0
    live.wait(charts)
    b, p = charts.board("NIFTY", "5m", need, closes)
    assert p.done == p.total and p.full == {EXP} and p.near == {EXP}
    tokens = {v: k for k, v in kite.contract_tokens("NIFTY").items()}
    order = [tokens[t][1] for t in kite.asked if t > 2]
    assert len(order) == len(set(t for t in kite.asked if t > 2))  # each contract once
    late = order[order.index(25_200):]  # the money is at 25,460 and never far from it, so these wait
    assert set(late) == {25_200, 25_250, 25_650, 25_700} and set(order) - set(late) == set(range(25_300, 25_650, 50))
    assert b.at[0] == "2026-12-21T09:15:00+05:30" and b.at[-1] == "2026-12-23T09:30:00+05:30" and len(b) == 75 * 2 + 4


def test_the_newest_point_comes_from_quotes_and_small_contracts_keep_the_last_close(world):
    kite, charts, closes, store = world
    b, _ = loaded(charts, live.Need(near=frozenset([EXP]), full=frozenset([EXP])), closes)
    s, t = b.slice(len(b) - 1, EXP), len(b) - 1
    i, far = s.find(25_450), s.find(25_750)
    assert s.price[i].tolist() == [555, 555] and s.oi[i].tolist() == [777_000, 777_000] and b.spot[t] == 25_460 and b.vix[t] == 13.5
    assert s.volume[i, 0] == 9999 - 30  # the day's volume less the three candles before
    assert b.slice(t - 1, EXP).price[i, 0] == 100 + t - 1
    # No candles are fetched for the small ones: each day shows the open interest of the close before it.
    held = {k: oi for (k, r), (_, oi) in store.contracts_before("NIFTY", date.fromisoformat(EXP), TODAY).items() if r == "CE"}
    assert held[25_750] == 6500 == b.slice(t - 1, EXP).oi[far, 0] and s.oi[far, 0] == 5
    assert np.isnan(b.slice(t - 1, EXP).price[far, 0])


def test_new_candles_come_from_quotes_but_a_gap_is_fetched_again(world):
    kite, charts, closes, _ = world
    need = live.Need(near=frozenset([EXP]))
    loaded(charts, need, closes)
    n = len(kite.asked)
    for minute in (37, 42):
        kite.now = kite.now.replace(minute=minute)
        b, p = charts.board("NIFTY", "5m", need, closes)
        assert p.done == p.total
    assert len(kite.asked) == n and b.at[-1][11:16] == "09:40" and b.at[-2][11:16] == "09:35"
    kite.now = kite.now.replace(hour=10, minute=30)
    b, p = charts.board("NIFTY", "5m", need, closes)
    assert p.done == 0 and EXP not in p.near and b.at[-1][11:16] == "10:30" and b.at[-2][11:16] == "10:25"
    live.wait(charts)
    assert charts.board("NIFTY", "5m", need, closes)[1].done == p.total


def test_after_hours_the_last_candle_stays_the_last(world):
    kite, charts, closes, _ = world
    for when, last in ((datetime(2026, 12, 23, 18, 0, tzinfo=IST), "2026-12-23T15:25"), (datetime(2026, 12, 24, 8, 50, tzinfo=IST), "2026-12-23T15:25")):
        kite.now = when
        b, _ = loaded(charts, live.Need(near=frozenset([EXP])), closes)
        assert b.at[-1].startswith(last)
    assert live.LiveCharts._bucket(1 * 1440 + 15 * 60 + 29, 60) % 1440 == 15 * 60 + 15


def test_previous_close_comes_from_the_exchange_files(world):
    _, charts, closes, store = world
    b, _ = loaded(charts, live.Need(near=frozenset([EXP]), futures=frozenset([EXP])), closes)
    x = tc.strategy(b, [("CE", 25_450, EXP, 1)], None)
    assert x["before"][-1] == store.contracts_before("NIFTY", date.fromisoformat(EXP), TODAY)[25_450, "CE"][0]
    assert b.spot_before[-1] == 25_465.2 and b.spot_before[80] == 25_562.55 and x["vwap"][-1] is not None
    assert b.futures[EXP][-1] == 12_000_000


def test_a_failure_is_reported_once_and_tried_again(world):
    kite, charts, closes, _ = world
    kite.fail = "Kite is limiting requests. It will retry shortly."
    need = live.Need(near=frozenset([EXP]))
    _, p = loaded(charts, need, closes)
    assert "limiting" in p.error and p.done == 0
    kite.fail = None
    _, p = loaded(charts, need, closes)
    assert p.error is None and p.done == p.total


def test_without_kite_only_daily_points_are_offered(world):
    kite, charts, closes, _ = world
    kite.connected = kite.gives_prices = False
    with pytest.raises(DataUnavailable, match="Log in to Kite"):
        charts.board("NIFTY", "5m", live.Need(), closes)
    assert closes.at == ["2026-12-21", "2026-12-22"] and closes.futures["all"][-1] and closes.nearest == [EXP, EXP]


def test_old_strikes_are_put_on_todays_share_count(tmp_path):
    store = EodStore(tmp_path / "eod.sqlite")
    monthly = (date(2026, 12, 29),)
    store.add("NSE", SESSIONS[0], read_session(session_rows(SESSIONS[0], "ABC", 1000, 500, step=20, expiries=monthly), "NSE", SESSIONS[0]))
    store.add("NSE", SESSIONS[1], read_session(session_rows(SESSIONS[1], "ABC", 500, 1000, step=10, expiries=monthly), "NSE", SESSIONS[1]))
    b = live.daily_board(store, "ABC")
    x = tc.strategy(b, [("CE", 500, EXP, 1)], None)
    assert b.spot == [500, 500] and x["price"][0] == pytest.approx(x["price"][1], rel=.2) and b.money(0, EXP).strike == b.money(1, EXP).strike


def test_open_interest_by_strike_between_two_moments():
    s = [{100: at(1, 1, oi=(10, 30)), 105: at(1, 1, oi=(40, 20))}, {100: at(1, 1, oi=(20, 30)), 105: at(1, 1, oi=(40, 60)), 110: at(1, 1, oi=(5, 0))},
         {100: at(1, 1, oi=(25, 10)), 105: at(1, 1, oi=(0, 60)), 110: at(1, 1, oi=(9, 1))}]
    b = board(s, [100, 101, 102], ["2026-12-21", "2026-12-22", "2026-12-23"])
    x = tc.by_strike(b, [EXP], "2026-12-21", "2026-12-23")
    assert (x["start"], x["end"], x["spot"], x["strikes"]) == ("2026-12-21", "2026-12-23", [100, 102], [100, 105, 110])
    assert x["was"] == {"ce": [10, 40, 0], "pe": [30, 20, 0]} and x["now"] == {"ce": [25, 0, 9], "pe": [10, 60, 1]}
    assert tc.by_strike(b, [EXP], None, None)["was"]["ce"] == [20, 40, 5]  # the session before
    assert tc.by_strike(b, [EXP, EXP], None, None)["now"]["ce"] == [50, 0, 18]  # expiries are added up
    assert tc.by_strike(b, [EXP], "2026-12-23", "2026-12-21")["was"] == tc.by_strike(b, [EXP], None, "2026-12-21")["now"]


def rolled(tmp_path):
    """Expiry on Tuesday 22 Dec, then 29 Dec (monthly), 5 Jan and 25 Jan (monthly). The first day has only a total."""
    first, ends, five, month = date(2026, 12, 21), date(2026, 12, 22), date(2027, 1, 5), date(2027, 1, 25)
    store = EodStore(tmp_path / "eod.sqlite")
    for day, spot, oi, december in ((date(2026, 12, 18), 25_600, 100, 900), (first, 25_500, 100, 1000), (ends, 25_550, 200, 1500), (date(2026, 12, 23), 25_500, 300, 1400)):
        rows = session_rows(day, spot=spot, oi=oi, expiries=(date(2026, 12, 29), five, month) if day >= ends else (ends, date(2026, 12, 29), five, month))
        rows = [r for r in rows if r["FinInstrmTp"] != "IDF"] + [raw("NIFTY", "IDF", e, close=spot, oi=n) for e, n in ((date(2026, 12, 29), december), (month, 200), (date(2027, 2, 23), 50))]
        if day == ends:
            rows += [{**raw("NIFTY", "IDO", ends, k, s, 1, 10, 7, spot=spot), "LastPric": "0.05"} for k in (25_400, 25_450) for s in ("CE", "PE")]
        store.add("NSE", day, read_session(rows, "NSE", day))
    with store._open() as db:
        db.execute("delete from futures where day='2026-12-18'")
    return live.daily_board(store, "NIFTY")


def test_weeks_and_months_roll_on_after_their_last_day(tmp_path):
    b = rolled(tmp_path)
    assert tc.rolling(b, 1, ["week", "next_week"]) == ["2026-12-22", "2026-12-29"] == tc.rolling(b, 2, ["week", "next_week"])
    assert tc.rolling(b, 3, ["week", "next_week"]) == ["2026-12-29", "2027-01-05"]
    assert tc.rolling(b, 0, tc.ROLLS) == ["2026-12-22", "2026-12-29", "2027-01-05"][:2] + ["2027-01-25"]  # months without the futures' dates
    assert tc.rolling(b, 3, tc.ROLLS) == ["2026-12-29", "2027-01-05", "2027-01-25"]  # one that is both a week and a month counts once
    each = 13  # strikes
    assert tc.rolling_oi(b, ["week"])[0] == [each * 100, each * 100, 14, each * 300]  # the last day of an expiry still counts
    assert tc.rolling_oi(b, [])[0] == [None] * 4


def test_futures_buildup(tmp_path):
    oi, moved, kinds = tc.rolling_futures(rolled(tmp_path), ["month", "next_month"])
    assert oi == [1150, 1200, 1700, 1600] and moved == [None, None, 500, -100]  # the first day has only the total of all months
    assert kinds == [None, None, "Long buildup", "Long unwinding"]
    assert tc.rolling_futures(rolled(tmp_path), ["next_month"])[2][2:] == ["No change", "No change"]


def test_the_future_is_priced_within_the_day_too(world):
    kite, charts, closes, _ = world
    b, _ = loaded(charts, live.Need(futures=frozenset([EXP]), price_of=EXP), closes)
    assert b.future[0] == 100 and b.future[-1] == 25_500 and closes.future[-1] == pytest.approx(25_465.2 * 1.001)
