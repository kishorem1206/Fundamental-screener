import math
from datetime import date, datetime, timedelta

import pytest

np = pytest.importorskip("numpy")

from app.fno.analysis.pricing import IST  # noqa: E402
from app.fno.research.option_model_check import Bar, TradingClock  # noqa: E402
from app.fno.research.option_signal_study import (  # noqa: E402
    ExitRule, SignalRule, Study, atr, bollinger, resample, rsi,
)


def sessions(days, seed=1, vol=9.0):
    """Synthetic 5-minute NIFTY bars for full weekday sessions."""
    rng = np.random.default_rng(seed)
    bars, px, d = [], 25_000.0, date(2026, 3, 2)
    while len(bars) < days * 75:
        if d.weekday() < 5:
            for k in range(75):
                ts = datetime(d.year, d.month, d.day, 9, 15, tzinfo=IST) + timedelta(minutes=5 * k)
                calm = 0.3 if (len(bars) // 40) % 3 else 1.8  # alternate quiet and busy spells
                c = px + rng.normal(0, vol * calm)
                hi, lo = max(px, c) + abs(rng.normal(0, 2)), min(px, c) - abs(rng.normal(0, 2))
                bars.append(Bar(ts, px, hi, lo, c))
                px = c
        d += timedelta(days=1)
    return bars


def study_of(bars, vix=13.0):
    return Study(bars, {b.ts: vix for b in bars})


@pytest.fixture(scope="module")
def bars():
    return sessions(40)


def test_resample_is_anchored_to_the_open(bars):
    h = resample(bars[:75], 60)
    assert [b.ts.strftime("%H:%M") for b in h] == ["09:15", "10:15", "11:15", "12:15", "13:15", "14:15", "15:15"]
    assert h[0].open == bars[0].open and h[0].close == bars[11].close
    assert h[0].high == max(b.high for b in bars[:12]) and h[-1].close == bars[74].close


def test_indicators():
    x = np.array([float(i % 7) for i in range(60)])
    mid, up, lo = bollinger(x)
    assert math.isnan(mid[18]) and mid[30] == pytest.approx(x[11:31].mean())
    assert up[30] - mid[30] == pytest.approx(2 * x[11:31].std())
    assert rsi(np.arange(40.0))[-1] == 100 and rsi(-np.arange(40.0))[-1] == 0
    flat = [Bar(None, 100, 105, 95, 100)] * 30
    assert atr(flat)[-1] == pytest.approx(10)


@pytest.mark.parametrize("minutes", [5, 15])
def test_signals_never_use_the_future(bars, minutes, monkeypatch):
    """Cutting the data off at a signal's entry bar must not change it or any earlier one."""
    monkeypatch.setattr("app.fno.research.option_signal_study.FULL_DAY_BARS", 1)
    rule = SignalRule(40, 50)
    full = study_of(bars).signals(minutes, rule)
    assert len(full) >= 5
    for s in (full[len(full) // 2], full[-1]):
        cut = study_of(bars[:s.entry + 1]).signals(minutes, rule)
        assert cut == [x for x in full if x.entry <= s.entry] and cut[-1] == s


def test_trade_ignores_bars_after_its_exit(bars):
    st, rule = study_of(bars), ExitRule()
    i = 75 * 20 + 20
    t = st.trade(i, 1, 15.0, rule)
    end = i + t.minutes // 5
    spiked = bars[:end] + [Bar(b.ts, b.open + 500, b.high + 500, b.low + 500, b.close + 500) for b in bars[end:]]
    assert study_of(spiked).trade(i, 1, 15.0, rule) == t


def shaped(path, bars):
    """Replace one mid-session stretch with the given (high, low, close) moves from its open."""
    i = 75 * 20 + 24
    base, out = bars[i].open, list(bars)
    for k in range(12):
        hi, lo, c = path[k] if k < len(path) else path[-1]
        out[i + k] = Bar(bars[i + k].ts, base if k == 0 else base + path[min(k, len(path)) - 1][2], base + hi, base + lo, base + c)
    return study_of(out), i


def test_target_stop_and_time_exits(bars):
    up, i = shaped([(5, -5, 0), (60, 0, 55)], bars)
    assert up.trade(i, 1, 15.0, ExitRule()).reason == "target"
    down, i = shaped([(5, -5, 0), (0, -260, -250)], bars)
    lost = down.trade(i, 1, 15.0, ExitRule())
    assert lost.reason == "stop" and lost.net < -0.35 * lost.premium
    flat, i = shaped([(5, -5, 0)], bars)
    idle = flat.trade(i, 1, 15.0, ExitRule())
    assert idle.reason == "time" and idle.minutes == 60
    assert idle.gross < 0  # nothing moved, so decay is the only thing left
    assert idle.net == pytest.approx(idle.gross - 2 - idle.costs)
    assert flat.trade(i, 1, 15.0, ExitRule(minutes=30)).minutes == 30


def test_stop_is_assumed_first_when_one_bar_touches_both(bars):
    st, i = shaped([(300, -300, 0)], bars)
    assert st.trade(i, 1, 15.0, ExitRule()).reason == "stop"
    assert st.trade(i, -1, 15.0, ExitRule()).reason == "stop"


def test_middle_band_exit_waits_for_a_cross(bars):
    st = study_of(bars)
    side = st._band_side[5]
    i = next(k for k in range(75 * 20 + 10, len(bars)) if side[k - 1] > 0 and side[k] > 0 and st.tradable(k))
    t = st.trade(i, 1, 15.0, ExitRule(middle_band=5, stop=0.99))
    last = i + t.minutes // 5 - 1
    assert (side[i:last] > 0).all()
    assert side[last] < 0 or last == st.day_end[bars[i].ts.date()]


def test_trading_clock_skips_nights_and_weekends():
    clock = TradingClock([date(2026, 12, 23)], date(2026, 12, 29))
    at = lambda d, h, m: datetime(2026, 12, d, h, m, tzinfo=IST)  # noqa: E731
    year = 375 * 252
    # Wed 23 -> Tue 29 with Friday 25 closed: Thu, Mon, Tue sessions remain after today's close
    assert clock.years(at(23, 15, 30), date(2026, 12, 29), "trading") * year == pytest.approx(3 * 375)
    assert clock.years(at(23, 9, 15), date(2026, 12, 29), "trading") * year == pytest.approx(4 * 375)
    both = [clock.years(at(23, 12, 0), date(2026, 12, 29), c) for c in ("calendar", "trading", "blend")]
    assert both[2] == pytest.approx((both[0] + both[1]) / 2)
    with pytest.raises(ValueError):
        clock.years(at(23, 12, 0), date(2026, 12, 29), "lunar")


