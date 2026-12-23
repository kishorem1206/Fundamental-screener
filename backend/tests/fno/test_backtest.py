"""optopsy backtests: nothing lost on the way in, and Indian money on the way out."""
import math
from datetime import date, timedelta

import pytest

pytest.importorskip("optopsy")
from app.fno.analysis import backtest as bt  # noqa: E402
from app.fno.config import CostConfig  # noqa: E402
from app.fno.costs import Fill, fill_costs  # noqa: E402
from app.fno.instruments import Side  # noqa: E402
from app.fno.marketdata.eod import EodStore, read_session  # noqa: E402
from app.fno.marketdata.models import DataUnavailable  # noqa: E402
from tests.fno.test_eod import session_rows  # noqa: E402

START, END = date(2026, 6, 1), date(2026, 8, 31)
WEEKDAYS = [d for i in range((END - START).days + 1) if (d := START + timedelta(days=i)).weekday() < 5]
WAVE = {d: 25_000 * (1 + 0.012 * math.sin(i / 2.7)) for i, d in enumerate(WEEKDAYS)}


def tuesdays(day, n=3):
    ahead = (1 - day.weekday()) % 7
    return tuple(day + timedelta(days=ahead + 7 * i) for i in range(n))


def build(path, spots, symbol="NIFTY", lot=lambda d: 65, step=lambda d: 100, expiries=tuesdays, change=lambda rows, d: rows):
    store = EodStore(path / "eod.sqlite")
    for d, spot in spots.items():
        rows = session_rows(d, symbol, spot, lot(d), step=step(d), expiries=expiries(d), volume=50)
        store.add("NSE", d, read_session(change(rows, d), "NSE", d))
    return bt.prepare(store, symbol)


@pytest.fixture(scope="module")
def wave(tmp_path_factory):
    return build(tmp_path_factory.mktemp("wave"), WAVE)


def rules(name, **kw):
    return bt.Rules(name, tuple(leg[3] for leg in bt.STRATEGIES[name].legs), **{"spread": 0.0, **kw})


@pytest.mark.parametrize("name", bt.STRATEGIES)
def test_every_strategy_runs_and_no_expiry_is_lost(wave, name):
    # `run` itself raises if our legs and optopsy's totals disagree.
    r = bt.run(wave, rules(name))
    ended = {t["expiry"] for t in r["trades"]}
    assert ended == {d.isoformat() for d in WEEKDAYS if d.weekday() == 1 and d > START + timedelta(days=1)}
    assert r["unmatched_days"] == 0 and r["summary"]["trades"] == len(r["trades"])
    assert [(x["side"], x["right"], x["quantity"]) for x in r["trades"][0]["legs"]] == [leg[:3] for leg in bt.STRATEGIES[name].legs]


def test_a_call_held_to_expiry_pays_its_intrinsic_value_less_charges(wave):
    trades = bt.run(wave, rules("long_calls"))["trades"]
    assert {t["reason"] for t in trades} == {"Expiry"} and any(t["legs"][0]["exit"] == 0 for t in trades)
    for t in trades:
        leg, day = t["legs"][0], date.fromisoformat
        assert leg["exit"] == pytest.approx(max(WAVE[day(t["closed"])] - leg["strike"], 0))
        charges = fill_costs(Fill(day(t["opened"]), Side.BUY, leg["entry"], 65), CostConfig()).total
        if leg["exit"] >= 0.05:
            charges += fill_costs(Fill(day(t["closed"]), Side.SELL, leg["exit"], 65), CostConfig()).total
        assert t["charges"] == pytest.approx(charges)
        assert t["net"] == pytest.approx((leg["exit"] - leg["entry"]) * 65 - charges)


def test_one_trade_at_a_time_in_the_nearest_allowed_expiry(wave):
    trades = bt.run(wave, rules("long_puts", min_days=3, max_days=20))["trades"]
    for a, b in zip(trades, trades[1:]):
        assert b["opened"] >= a["closed"]
    for t in trades:
        ahead = (date.fromisoformat(t["expiry"]) - date.fromisoformat(t["opened"])).days
        assert 3 <= ahead < 10


def test_spread_is_paid_on_fills_but_not_at_settlement(wave):
    free, paid = (bt.run(wave, rules("long_calls", spread=s))["trades"][0] for s in (0.0, 0.02))
    assert paid["legs"][0]["entry"] == pytest.approx(free["legs"][0]["entry"] * 1.02)
    assert paid["legs"][0]["exit"] == free["legs"][0]["exit"]


def test_stop_target_and_time_limit(wave):
    reasons = lambda **kw: {t["reason"] for t in bt.run(wave, rules("long_calls", **kw))["trades"]}  # noqa: E731
    assert "Stop" in reasons(stop=0.4) and "Target" in reasons(target=0.4)
    for t in bt.run(wave, rules("long_calls", hold=2))["trades"]:
        assert t["reason"] == "Expiry" or (date.fromisoformat(t["closed"]) - date.fromisoformat(t["opened"])).days >= 2


def test_planned_exit_moves_earlier_for_a_holiday_never_later(tmp_path):
    monday = date(2026, 7, 13)
    p = build(tmp_path, {d: s for d, s in WAVE.items() if d != monday})
    trades = {t["expiry"]: t for t in bt.run(p, rules("iron_condor", min_days=3, exit_days=1))["trades"]}
    assert trades["2026-07-07"]["closed"] == "2026-07-06" and trades["2026-07-14"]["closed"] == "2026-07-10"
    assert {t["reason"] for t in trades.values()} == {"Planned exit"}


def test_an_expiry_moved_forward_for_a_holiday_settles_on_the_new_day(tmp_path):
    tuesday, monday = date(2026, 7, 14), date(2026, 7, 13)
    early = lambda d: tuple(monday if e == tuesday and d >= date(2026, 7, 8) else e for e in tuesdays(d))  # noqa: E731
    p = build(tmp_path, {d: s for d, s in WAVE.items() if d != tuesday}, expiries=early)
    trades = {t["expiry"]: t for t in bt.run(p, rules("long_calls", min_days=4))["trades"]}
    t = trades["2026-07-13"]
    assert t["opened"] == "2026-07-07" and t["closed"] == "2026-07-13" and "2026-07-14" not in trades


def test_a_contract_that_stops_trading_is_estimated_and_counted(tmp_path):
    def thin(rows, d):  # from 6 July only the far strikes trade
        return rows if d < date(2026, 7, 6) else [{**r, "TtlTradgVol": "0"} if r["FinInstrmTp"] == "IDO" and int(r["StrkPric"]) % 300 else r for r in rows]
    whole, part = build(tmp_path / "a", WAVE), build(tmp_path / "b", WAVE, change=thin)
    a, b = (p.frame.set_index(["quote_date", "expiration", "strike", "option_type"]) for p in (whole, part))
    guessed = b[b.estimated & (b.days > 1)].join(a[~a.estimated], rsuffix="_real", how="inner")
    assert len(guessed) > 200 and (guessed.price - guessed.price_real).abs().max() < 1
    assert guessed.delta.isna().all()  # an estimate is never used to open a trade
    assert bt.run(part, rules("long_calls", exit_days=1))["summary"]["estimated"] > 0


def monthly(day):
    return tuple(e for e in (date(2026, 6, 30), date(2026, 7, 28), date(2026, 8, 25), date(2026, 9, 29)) if e >= day)[:2]


def test_a_split_leaves_no_false_profit(tmp_path):
    split = date(2026, 7, 15)
    flat = {d: 1000.0 if d < split else 500.0 for d in WEEKDAYS}
    p = build(tmp_path, flat, "TCS", lot=lambda d: 500 if d < split else 1000, step=lambda d: 20 if d < split else 10, expiries=monthly)
    assert not p.restarted and set(p.bars.close) == {500.0}
    t = next(t for t in bt.run(p, rules("long_calls", min_days=10, max_days=40))["trades"] if t["expiry"] == "2026-07-28")
    assert t["opened"] < "2026-07-15" and t["lot"] == 1000 and t["legs"][0]["strike"] == 500 and t["legs"][0]["exit"] == 0


def test_a_crash_stays_in_and_a_demerger_starts_the_history_again(tmp_path):
    event = date(2026, 7, 15)
    fall = {d: 1000.0 if d < event else 940.0 for d in WEEKDAYS}
    assert not build(tmp_path / "crash", fall, "TCS", step=lambda d: 20, expiries=monthly).restarted
    p = build(tmp_path / "demerger", {d: 1000.0 if d < event else 400.0 for d in WEEKDAYS}, "TCS", step=lambda d: 20, expiries=monthly)
    r = bt.run(p, rules("short_puts", min_days=10, max_days=40))
    assert r["restarted"] and r["first"] == "2026-07-15" and min(t["net"] for t in r["trades"]) > 0


def test_signals_choose_the_days(wave):
    above = bt.signal_days(wave, "above_average").quote_date
    closes = wave.bars.set_index("quote_date").close
    assert 0 < len(above) < len(closes) and (closes[above] > closes.rolling(20).mean()[above]).all()
    opened = {t["opened"] for t in bt.run(wave, rules("long_calls", signal="above_average"))["trades"]}
    assert opened <= {d.date().isoformat() for d in above}
    assert bt.signal_days(wave, "iv_low").empty or len(wave.iv) >= bt.IV_HISTORY
    for name in bt.SIGNALS:
        bt.signal_days(wave, name)


@pytest.mark.parametrize("bad", [{"exit_days": 2}, {"max_days": 90}, {"min_days": 9, "max_days": 4}, {"stop": 0.0}, {"spread": 0.5}, {"signal": "x"}])
def test_impossible_rules_are_refused(bad):
    with pytest.raises(ValueError):
        rules("long_calls", **bad)
    with pytest.raises(ValueError, match="needs 4 deltas"):
        bt.Rules("iron_condor", (0.5,))


def test_likely_range_needs_enough_trades(wave):
    r = bt.run(wave, rules("long_calls"))["summary"]
    assert r["range"][0] < r["average"] < r["range"][1]
    assert bt._likely_average(bt.np.arange(9.0)) is None


def test_nothing_stored(tmp_path):
    with pytest.raises(DataUnavailable):
        bt.prepare(EodStore(tmp_path / "eod.sqlite"), "NIFTY")


def test_since_leaves_out_earlier_trades_but_changes_nothing_else(wave):
    whole, since = bt.run(wave, rules("long_calls")), date(2026, 7, 7)  # an expiry day, when the next trade opens
    part = bt.run(wave, rules("long_calls"), since=since)
    assert part["first"] == "2026-07-07" and part["sessions"] < whole["sessions"]
    assert part["trades"] == [t for t in whole["trades"] if t["opened"] >= "2026-07-07"]
    assert bt.run(wave, rules("long_calls"), since=date(2030, 1, 1))["summary"] is None


def test_trades_from_before_november_2024_are_tested_with_their_own_charges(tmp_path):
    days = [d for i in range(30) if (d := date(2023, 3, 13) + timedelta(days=i)).weekday() < 5]
    p = build(tmp_path, {d: 17_000 * (1 + .01 * math.sin(i)) for i, d in enumerate(days)}, lot=lambda d: 50)
    trades = bt.run(p, rules("short_calls"))["trades"]
    assert trades and trades[0]["opened"] < "2023-04-01" < trades[-1]["closed"] and {t["lot"] for t in trades} == {50}
