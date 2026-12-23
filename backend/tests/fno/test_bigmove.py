"""The big-move signal: indicators, rules, trade following, and above all no looking ahead."""
from datetime import date, datetime, timedelta

import numpy as np
import pytest

from app.fno.analysis.bigmove import FIRST_ENTRY, FLAT, LAST_ENTRY, Costs, Frame, Market, Signal, bollinger, rsi, squeezed
from app.fno.analysis.bigmove_view import picture
from app.fno.analysis.pricing import IST
from app.fno.marketdata.candles import DAY, Candles, CandleStore, day_of, ist_minute, merge, when_of
from app.fno.marketdata.models import DataUnavailable

FREE = Costs(index_slippage=0, stock_slippage=0)
MON = ist_minute(datetime(2026, 6, 1, tzinfo=IST))


def walk(days=12, seed=1, symbol="TEST"):
    """Random minutes whose volatility keeps shrinking and bursting, so squeezes and breakouts happen."""
    rng = np.random.default_rng(seed)
    start = np.concatenate([MON + d * DAY + 555 + np.arange(375) for d in range(days)])
    calm = np.repeat(rng.choice([0.15, 0.4, 1.5, 3.0], len(start) // 25), 25)
    drift = np.repeat(rng.choice([-0.4, 0, 0, 0.4], len(start) // 25), 25)
    close = 1000 + np.cumsum(rng.normal(0, 1, len(start)) * calm + drift * calm)
    open_ = np.concatenate([[1000], close[:-1]])
    wick = rng.random((2, len(start))) * calm * 0.5
    return Market(symbol, Candles(start, open_, np.maximum(open_, close) + wick[0], np.minimum(open_, close) - wick[1], close,
                                  rng.integers(100, 2000, len(start)).astype(float)))


def flat_day(prices, symbol="TEST"):
    """Minutes from 09:15 on one day; each price is (open, high, low, close) or a close."""
    rows = [(p, p, p, p) if not isinstance(p, tuple) else p for p in prices]
    a = np.array(rows, dtype=float)
    return Market(symbol, Candles(MON + 555 + np.arange(len(a)), *a.T, np.ones(len(a))))


SIGNALS = {
    "base": lambda m: m.base(), "three": lambda m: m.three_minute(), "top_down": lambda m: m.top_down(),
    "filter": lambda m: m.without_opposing_divergence(), "divergence": lambda m: m.divergence_only(),
    "volume": lambda m: m.busy(), "shorts": lambda m: m.base(sides=(-1,), without={-1: ("rsi",)}),
}


@pytest.mark.parametrize("name", SIGNALS)
def test_nothing_looks_ahead(name):
    whole = walk(days=40)
    signals = SIGNALS[name](whole)
    trades = whole.trades(signals, FREE)
    assert len(signals) >= 3, "the made-up market must give this rule something to find"
    rng = np.random.default_rng(5)
    cuts = [s.minute for s in signals[::max(1, len(signals) // 6)]] + [int(x) for x in rng.choice(whole.one.start[2000:], 6)]
    for cut in cuts:
        part = Market("TEST", whole.one.where(whole.one.start + 1 <= cut))
        assert SIGNALS[name](part) == [s for s in signals if s.minute <= cut]
        # The last trade may still be open at the cut, and its 10-candle window may not be over.
        done = [t for t in part.trades(SIGNALS[name](part), FREE) if t.exit_minute < cut]
        match = [t for t in trades if t.exit_minute < cut]
        assert [(t.entry_minute, t.exit_minute, t.exit, t.reason) for t in done] == [(t.entry_minute, t.exit_minute, t.exit, t.reason) for t in match]


def test_an_unfinished_candle_is_never_used():
    m = walk()
    five = m.frame(5)
    k = 700
    # With only 3 of its 5 minutes traded, the candle exists but is not closed yet.
    part = Market("TEST", m.one.where(m.one.start < five.start[k] + 3)).frame(5)
    now = int(five.start[k]) + 3
    assert len(part) == k + 1 and part.last_closed(now) == k - 1
    assert five.last_closed(int(five.end[k])) == k and five.last_closed(int(five.end[k]) - 1) == k - 1


def test_entries_and_exits_stay_inside_the_hours():
    m = walk(days=40)
    for t in m.trades(m.base(), FREE) + m.trades(m.divergence_only(), FREE):
        assert FIRST_ENTRY <= t.entry_minute % DAY <= LAST_ENTRY and t.exit_minute % DAY <= FLAT
        assert t.entry_minute // DAY == t.exit_minute // DAY and t.entry_minute < t.exit_minute


def test_one_trade_at_a_time():
    m = walk(days=40)
    trades = m.trades(m.base(3), FREE)
    assert all(b.entry_minute >= a.exit_minute for a, b in zip(trades, trades[1:]))


def test_base_rules_written_out_by_hand():
    """The same rules again, one candle at a time and straight from the wording."""
    m = walk(days=40)
    f = m.frame(5)
    c = f.close
    expected = []
    for i in range(130, len(f)):
        def width(j):
            x = c[j - 19:j + 1]
            return 4 * x.std() / x.mean()
        tight = any(sum(width(j) > width(k) for k in range(j - 99, j + 1)) < 20 for j in range(i - 5, i))
        x = c[i - 19:i + 1]
        up, down = x.mean() + 2 * x.std(), x.mean() - 2 * x.std()
        long = c[i] > up and c[i] > f.high[i - 1] and f.rsi[i] > 60 and f.macd[i] > f.macd_signal[i] and f.hist[i] > f.hist[i - 1]
        short = c[i] < down and c[i] < f.low[i - 1] and f.rsi[i] < 40 and f.macd[i] < f.macd_signal[i] and f.hist[i] < f.hist[i - 1]
        if tight and (long or short) and 570 <= f.end[i] % DAY <= 885:
            expected.append((int(f.end[i]), 1 if long else -1, float(f.low[i] if long else f.high[i])))
    assert len(expected) > 5
    assert [(s.minute, s.side, s.stop) for s in m.base()] == expected


def test_indicators_on_known_values():
    mid, up, low = bollinger(np.arange(1.0, 21.0))
    assert mid[-1] == 10.5 and up[-1] == pytest.approx(10.5 + 2 * np.sqrt(33.25)) and np.isnan(mid[-2])
    assert rsi(np.arange(50.0))[-1] == 100 and rsi(np.full(50, 7.0))[-1] == 50
    # Wilder's own worked example: 14 changes, then smoothed.
    x = np.array([44.34, 44.09, 44.15, 43.61, 44.33, 44.83, 45.10, 45.42, 45.84, 46.08, 45.89, 46.03, 45.61, 46.28, 46.28, 46.00])
    assert rsi(x)[14:] == pytest.approx([70.46, 66.25], abs=0.01)
    w = np.r_[np.arange(100.0, 0, -1), 50]
    assert squeezed(w)[99] and not squeezed(w)[100] and not squeezed(w)[:99].any()


def test_five_minute_candles_from_minutes():
    f = Frame(Candles(MON + 555 + np.arange(7), *np.array([[1, 5, 0, 2]] * 5 + [[3, 9, 3, 4]] * 2, dtype=float).T, np.ones(7)), 5)
    assert list(f.start % DAY) == [555, 560] and list(f.end % DAY) == [560, 565]
    assert (f.open[0], f.high[0], f.low[0], f.close[0], f.volume[0]) == (1, 5, 0, 2, 5) and f.close[1] == 4


def test_hour_candles_start_at_the_open():
    assert list(walk(days=1).frame(60).start % DAY) == [555, 615, 675, 735, 795, 855, 915]


ENTRY = MON + 575  # 09:35, after 20 minutes


def follow(after, side=1, stop=99.0, atr=1.0, **kw):
    m = flat_day([100.0] * 20 + after)
    return m.follow(Signal(ENTRY, side, 100.0, stop, atr, 5), FREE, **kw)


def test_stop_counts_before_a_target_in_the_same_minute():
    t = follow([(100, 103, 98.5, 102)], target=2.0)
    assert (t.reason, t.exit, t.best) == ("stop", 99.0, 0.0)


def test_a_gap_through_the_stop_fills_at_the_open():
    assert follow([(97, 98, 96, 97)]).exit == 97
    assert follow([(103, 104, 102, 103)], side=-1, stop=101.0).exit == 103


def test_target_fills_at_its_price_or_a_better_open():
    assert follow([(100, 102.5, 100, 101)], target=2.0).exit == 102
    assert follow([(104, 105, 104, 104)], target=2.0).exit == 104
    assert follow([(100, 100, 97.5, 98)], side=-1, stop=101.0, target=2.0).exit == 98


def test_out_by_quarter_past_three():
    t = follow([100.0 + k / 1000 for k in range(355)], band_exit=False)
    assert t.reason == "close of day" and t.exit_minute % DAY == 15 * 60 + 15


def test_band_exit_waits_for_the_five_minute_close():
    m = flat_day([100.0] * 95 + [102.0] * 30 + [100.4] * 30)
    s = Signal(MON + 555 + 110, 1, 102.0, 95.0, 1.0, 5)
    t = m.follow(s, FREE)
    five = m.frame(5)
    k = five.last_closed(t.exit_minute)
    assert t.reason == "middle band" and five.end[k] == t.exit_minute and five.close[k] < five.mid[k] and t.exit == 100.4


def test_big_move_is_judged_over_ten_candles_even_after_a_stop():
    rise = [(100, 100, 98, 99)] + [100.0] * 47 + [(100, 102, 100, 102)]
    assert follow(rise).big_move and follow(rise).reason == "stop"
    assert not follow([100.0] * 50 + [(100, 105, 100, 105)]).big_move


def test_swings_are_known_three_candles_later():
    lows = [10, 9, 8, 5, 8, 9, 10, 9, 8, 4, 8, 9, 10]
    f = Frame(Candles(MON + 555 + 5 * np.arange(13), *np.array([lows, np.add(lows, 1), lows, lows], dtype=float), np.ones(13)), 5)
    f.rsi = np.where(np.arange(13) == 9, 40.0, 30.0)  # the lower low comes with a higher RSI
    assert list(f.swings[-1]) == [3, 9]
    assert f.divergence(11, 1) is None and f.divergence(12, 1) == (3, 9) and f.divergence(12, -1) is None


def test_charges_add_up():
    # One lot of 65 at 25,000 bought and sold flat, after the April 2026 tax rise.
    c = Costs(index_slippage=1.0, lot=lambda d: 65)
    turnover = 25_000 * 65
    fees = 40 + 2 * turnover * 0.0000183 + 2 * turnover * 0.000001
    expected = fees * 1.18 + turnover * 0.0005 + turnover * 0.00002 + 2 * 65
    assert c.per_share("NIFTY", date(2026, 6, 1), 1, 25_000, 25_000) * 65 == pytest.approx(expected)
    assert c.per_share("NIFTY", date(2026, 3, 31), 1, 25_000, 25_000) < c.per_share("NIFTY", date(2026, 4, 1), 1, 25_000, 25_000)
    stock = c.per_share("INFY", date(2026, 6, 1), 1, 1000, 1000) * 500
    assert stock == pytest.approx((40 + 1e6 * 0.0000307 + 1) * 1.18 + 5e5 * 0.00025 + 5e5 * 0.00003 + 1e6 * 0.0003)


def test_store_keeps_the_newest_copy_and_rejects_odd_names(tmp_path):
    at = datetime(2026, 6, 1, 9, 15, tzinfo=IST)
    row = lambda k, c: (at + timedelta(minutes=k), c, c, c, c, 1)  # noqa: E731
    store = CandleStore(tmp_path / "x")
    store.add("INFY", Candles.of([row(1, 2.0), row(0, 1.0)]))
    both = store.add("INFY", Candles.of([row(1, 5.0), row(2, 3.0)]))
    assert list(both.close) == [1, 5, 3] and store.symbols() == ["INFY"] and when_of(both.start[0]) == at
    assert day_of(both.start[0]) == date(2026, 6, 1) and store.load("TCS") is None
    assert list(merge(both, both).close) == [1, 5, 3]
    with pytest.raises(DataUnavailable):
        store.load("../secrets")


class FakeKite:
    def __init__(self):
        self.asked = []

    def candles(self, symbol, since, until):
        self.asked.append(since)
        at = datetime(2026, 6, 1, 9, 15, tzinfo=IST)
        return [(at + timedelta(minutes=k), 1, 1, 1, k, 0) for k in range(10)]


def test_top_up_leaves_out_the_minute_still_trading(tmp_path):
    store, kite = CandleStore(tmp_path), FakeKite()
    c = store.top_up("INFY", kite, datetime(2026, 6, 1, 9, 20, 30, tzinfo=IST), days=10)
    assert list(c.close) == [0, 1, 2, 3, 4] and kite.asked == [date(2026, 5, 22)]


def test_picture_never_uses_the_candle_still_forming():
    m = walk(days=12)
    day = m.one.start[-1] // DAY * DAY
    cut = Candles(*(x[m.one.start < day + 12 * 60 + 3] for x in (m.one.start, m.one.open, m.one.high, m.one.low, m.one.close, m.one.volume)))
    p = picture("TEST", cut, FREE)
    assert p["until"][11:16] == "12:03" and p["closed"][11:16] == "12:00" and p["candles"][-1]["end"] == p["closed"]
    assert p["in_hours"] and all(s["in"] <= p["until"] for s in p["signals"])


def test_picture_marks_an_open_trade_and_a_fresh_signal():
    m = walk(days=40)
    trades = m.trades(m.base(), FREE)
    t = next(t for t in trades if t.exit_minute - t.entry_minute > 10 and t.entry_minute // DAY > m.one.start[0] // DAY + 25)
    during = picture("TEST", m.one.where(m.one.start + 1 <= t.entry_minute + 3), FREE)
    assert during["signals"][0]["reason"] == "open" and not during["fresh"]
    at_once = picture("TEST", m.one.where(m.one.start + 1 <= t.entry_minute), FREE)
    assert [f["side"] for f in at_once["fresh"]] == [t.side] and all(at_once["checks"]["long" if t.side > 0 else "short"].values())
