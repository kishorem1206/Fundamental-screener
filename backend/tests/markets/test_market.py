"""Market structure (app/markets/structure/) on made-up prices. Offline."""
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from app.markets.structure import breadth, history, rs, runner, settings, structure

CFG = {k: float(v[0]) for k, v in settings.EDITABLE.items()}


def _days(n):
    return [date(2024, 1, 1) + timedelta(days=i) for i in range(n)]


def _prices(values):
    return pd.Series(np.array(values, float), index=_days(len(values)))


def test_rs_ratio_and_momentum_follow_the_documented_formula():
    close, base = _prices(100 + np.arange(60.0)), _prices(np.full(60, 100.0))
    out = rs.ratio_and_momentum(close, base, 20, 10).dropna()
    line = close / base
    ratio = 100 * line / line.rolling(20).mean()
    assert out["rs_ratio"].iloc[-1] == pytest.approx(ratio.iloc[-1])
    assert out["rs_momentum"].iloc[-1] == pytest.approx(100 * ratio.iloc[-1] / ratio.iloc[-10:].mean())


def test_an_index_moving_with_its_benchmark_sits_at_100():
    both = _prices(100 * 1.01 ** np.arange(60))
    out = rs.ratio_and_momentum(both, both, 20, 10).dropna()
    assert (out["rs_ratio"].round(6) == 100).all() and (out["rs_momentum"].round(6) == 100).all()


def test_the_four_quadrants_follow_the_rule():
    assert rs.quadrant(101, 101) == rs.LEADING and rs.quadrant(101, 99) == rs.WEAKENING and rs.quadrant(99, 99) == rs.LAGGING and rs.quadrant(99, 101) == rs.IMPROVING


def test_relative_return_is_not_the_raw_return():
    close, base = _prices([100, 110]), _prices([100, 100])
    assert rs.relative_return(close, base, 1).iloc[-1] == pytest.approx(10)
    assert rs.relative_return(close, _prices([100, 110]), 1).iloc[-1] == pytest.approx(0)


def test_a_week_ends_on_its_real_last_trading_day():
    days = [date(2026, 10, 26), date(2026, 10, 27), date(2026, 10, 29), date(2026, 11, 2)]     # no Friday that week
    week = rs.last_of_period(pd.Series([1.0, 2.0, 3.0, 4.0], index=days), "1W")
    assert list(week.index) == [date(2026, 10, 29), date(2026, 11, 2)]


def _wave(n=420, seed=3):
    rng = np.random.default_rng(seed)
    c = 100 * np.exp(np.cumsum(rng.normal(0.0004, 0.011, n)) + 0.06 * np.sin(np.arange(n) / 25))
    return pd.DataFrame({"high": c * 1.008, "low": c * 0.992, "close": c}, index=_days(n))


def test_a_past_date_reads_the_same_without_later_bars():
    frame, base = _wave(), _wave(seed=9)["close"]
    full = structure.states(frame, CFG)
    whole = rs.ratio_and_momentum(frame["close"], base, 20, 10)
    for cut in (300, 340, 400):
        part = structure.states(frame.iloc[:cut], CFG)
        assert part["price_state"].iloc[-1] == full["price_state"].iloc[cut - 1], cut
        again = rs.ratio_and_momentum(frame["close"].iloc[:cut], base.iloc[:cut], 20, 10)
        assert again["rs_ratio"].iloc[-1] == pytest.approx(whole["rs_ratio"].iloc[cut - 1])


def _steady(trend):
    days = _days(320)
    c = np.array([100 * (1 + trend) ** i for i in range(320)]) * (1 + 0.03 * np.sin(np.arange(320) / 6))
    return pd.DataFrame({"high": c * 1.005, "low": c * 0.995, "close": c}, index=days)


def test_price_state_reads_direction_not_relative_strength():
    assert structure.states(_steady(0.002), CFG)["price_state"].iloc[-1] in (structure.UPTREND, structure.BREAKOUT)
    assert structure.states(_steady(-0.002), CFG)["price_state"].iloc[-1] in (structure.DOWNTREND, structure.BREAKDOWN)


def test_price_state_needs_enough_history():
    assert structure.states(_steady(0.002).iloc[:150], CFG)["price_state"].iloc[-1] is None


def test_a_falling_index_is_never_an_emerging_leader_or_leading():
    assert structure.opportunity(rs.IMPROVING, structure.DOWNTREND, 97, True, CFG)[0] == structure.IMPROVING
    assert structure.opportunity(rs.LEADING, structure.DOWNTREND, 101, True, CFG)[0] != structure.LEADER
    assert structure.opportunity(rs.IMPROVING, structure.UPTREND, 99, True, CFG)[0] == structure.EMERGING


def test_opportunity_labels_follow_the_rules():
    assert structure.opportunity(rs.WEAKENING, structure.UPTREND, 103, False, CFG)[0] == structure.WEAKENING_LEADER
    assert structure.opportunity(rs.LAGGING, structure.DOWNTREND, 99, False, CFG)[0] == structure.UNDERPERFORMING
    assert structure.opportunity(rs.LAGGING, structure.CONSOLIDATION, 97, False, CFG)[0] == structure.LAGGING
    assert structure.opportunity(rs.LAGGING, structure.CONSOLIDATION, 99, False, CFG)[0] == structure.CONSOLIDATING
    assert all(structure.opportunity(q, structure.UPTREND, 100, True, CFG)[1] for q in (rs.LEADING, rs.IMPROVING, rs.WEAKENING, rs.LAGGING))


def test_weakening_is_new_then_persistent_and_a_recovery_is_marked():
    q = pd.Series([rs.LEADING, rs.WEAKENING, rs.WEAKENING, rs.WEAKENING, rs.LEADING, rs.LEADING, rs.LEADING, rs.LAGGING, rs.LEADING])
    assert structure.weakening_kinds(q, 2) == [None, structure.NEW, structure.NEW, structure.PERSISTENT, structure.RECOVERING, structure.RECOVERING, None, None, None]


def _market(close, fast, slow, fast_up, slow_up):
    return {"close": close, "fast": fast, "slow": slow, "fast_up": fast_up, "slow_up": slow_up}


def test_market_condition_follows_its_rules_and_explains_itself():
    good = {"above_fast": 70.0, "above_slow": 70.0, "highs": 300, "lows": 20}
    assert structure.condition(_market(110, 105, 100, True, True), good, CFG)[0] == structure.STRONG_BULLISH
    assert structure.condition(_market(110, 105, 100, True, True), {**good, "above_fast": 55.0, "above_slow": 55.0}, CFG)[0] == structure.BULLISH
    assert structure.condition(_market(110, 105, 100, True, True), {**good, "above_fast": 30.0}, CFG)[0] == structure.MARKET_WEAKENING
    label, why = structure.condition(_market(90, 95, 100, False, False), {"above_fast": 17.0, "above_slow": 33.0, "highs": 221, "lows": 1612}, CFG)
    assert label == structure.BEARISH and "1612" in why[2] and "below" in why[0]
    assert structure.condition(_market(90, 95, 100, False, True), {**good, "above_slow": 45.0}, CFG)[0] == structure.MARKET_CONSOLIDATION


def _matrix(rows, days):
    return pd.DataFrame(rows, index=days, dtype=float)


def test_breadth_counts_only_stocks_that_traded_and_carries_a_gap():
    days = _days(4)
    raw = _matrix({"A": [10, 11, 12, 13], "B": [10, 9, np.nan, 8], "C": [10, 10, 10, 10]}, days)
    shares = breadth._shares(raw, raw, raw)
    out = breadth.table(shares, "all", None)
    assert out["advances"].tolist()[1:] == [1, 1, 1] and out["declines"].tolist()[1:] == [1, 0, 1] and out["unchanged"].iloc[1] == 1
    assert out["stocks"].iloc[2] >= 2


def test_a_day_when_few_stocks_traded_gives_no_reading():
    days = _days(6)
    raw = _matrix({c: [10, 11, 12, np.nan, 13, 14] for c in "ABC"} | {"D": [10, 11, 12, 12, 13, 14]}, days)
    out = breadth.table(breadth._shares(raw, raw, raw), "all", None)
    assert days[3] not in out.index


def test_breadth_members_are_counted_on_their_own():
    days = _days(4)
    raw = _matrix({"A": [10, 11, 12, 13], "B": [10, 9, 8, 7]}, days)
    assert breadth.table(breadth._shares(raw, raw, raw), "x", ["A"])["advances"].iloc[-1] == 1


def test_the_benchmark_has_no_quadrant_or_rank():
    frames = {"Nifty 50": _wave(), "Nifty IT": _wave(seed=5)}
    states = {n: structure.states(f, CFG) for n, f in frames.items()}
    rows = runner.readings("Nifty 50", frames, "Nifty 50", "1D", states, CFG) + runner.readings("Nifty IT", frames, "Nifty 50", "1D", states, CFG)
    runner.ranked(rows)
    mine = [r for r in rows if r["index_name"] == "Nifty 50"]
    assert all(r["quadrant"] == rs.BENCHMARK and r["rank"] is None and r["rs_ratio"] == 100 for r in mine)
    assert all(r["rank"] == 1 for r in rows if r["index_name"] == "Nifty IT")


def test_an_index_needs_enough_history():
    assert runner.eligible({"Old": _wave(), "New": _wave().iloc[:50]}) == ["Old"]


def test_settings_refuse_nonsense():
    with pytest.raises(ValueError):
        settings.check(CFG, {"no_such": 1})
    with pytest.raises(ValueError):
        settings.check(CFG, {"rs_window": 500})
    with pytest.raises(ValueError):
        settings.check(CFG, {"fast_ma": 100, "slow_ma": 100})
    with pytest.raises(ValueError):
        settings.check(CFG, {"weak_pct": 50, "bullish_pct": 45})


def test_history_looks_forward_only_to_measure_and_counts_each_move():
    days = pd.to_datetime(_days(120)).date
    quadrants = [rs.IMPROVING] * 40 + [rs.LEADING] * 40 + [rs.WEAKENING] * 40
    rows = pd.DataFrame({"index_name": "X", "bar_date": days, "quadrant": quadrants, "close": 100 * 1.001 ** np.arange(120), "rs_ratio": 100.0})
    out = history.transitions(rows, pd.Series(np.full(120, 100.0), index=days))
    up = next(t for t in out["transitions"] if t["from"] == rs.IMPROVING and t["to"] == rs.LEADING)
    assert up["events"] == 1 and up["held"] == 100 and up["mean_1m"] == pytest.approx((1.001 ** 21 - 1) * 100, abs=0.01)
