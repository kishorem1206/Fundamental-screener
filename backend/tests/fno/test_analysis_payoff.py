import dataclasses
import math
from datetime import date, datetime

import pytest

from app.fno.analysis.payoff import Leg, analyse_payoff
from app.fno.analysis.pricing import IST
from app.fno.config import CostConfig

NOW = datetime(2026, 12, 23, 13, 30, tzinfo=IST)
EXP, LATER = date(2026, 12, 29), date(2027, 1, 5)
SPOT = 25_410.0
FREE = CostConfig(0, 0, 0, 0, 0)  # STT is not configurable, so buys are free but sells are not


def leg(right, side, strike, entry, iv=0.12, lots=1, expiry=EXP):
    return Leg(right, side, strike, expiry, lots, 65, entry, iv)


def at(result, level):
    return min(result.curve, key=lambda p: abs(p.underlying - level))


def test_long_call_limits_and_breakeven():
    r = analyse_payoff([leg("CE", "BUY", 25_400, 160)], SPOT, NOW, atm_iv=0.12)
    assert r.max_profit is None
    # worst case: the whole premium plus entry charges, with no exit order needed
    assert r.max_loss == pytest.approx(-(160 * 65 + r.entry_charges))
    assert len(r.breakevens) == 1
    # charges push break-even above strike + premium
    assert 25_560 < r.breakevens[0] < 25_563
    assert r.net_premium == 160 * 65
    assert r.delta > 0 and r.theta < 0 and r.vega > 0


def test_short_call_loss_is_unlimited_and_flagged():
    r = analyse_payoff([leg("CE", "SELL", 25_400, 160)], SPOT, NOW, atm_iv=0.12)
    assert r.max_loss is None
    assert r.max_profit == pytest.approx(160 * 65 - r.entry_charges)
    assert any("unlimited" in w for w in r.warnings)
    assert any("margin" in w for w in r.warnings)


def test_long_put_best_case_is_a_fall_to_zero():
    r = analyse_payoff([leg("PE", "BUY", 25_400, 115)], SPOT, NOW, atm_iv=0.12)
    assert 0.99 * (25_400 - 115) * 65 < r.max_profit < (25_400 - 115) * 65


def test_bull_call_spread_is_bounded_both_ways():
    r = analyse_payoff([leg("CE", "BUY", 25_400, 160), leg("CE", "SELL", 25_600, 78)], SPOT, NOW, atm_iv=0.12)
    debit = 82 * 65
    assert r.max_loss == pytest.approx(-(debit + r.entry_charges))
    assert (200 * 65 - debit) - 250 < r.max_profit < 200 * 65 - debit
    assert len(r.breakevens) == 1


def test_iron_condor_two_breakevens_and_probability():
    legs = [leg("PE", "BUY", 24_900, 20), leg("PE", "SELL", 25_100, 40),
            leg("CE", "SELL", 25_700, 45), leg("CE", "BUY", 25_900, 18)]
    r = analyse_payoff(legs, SPOT, NOW, atm_iv=0.12)
    lo, hi = r.breakevens
    credit = 47
    assert 25_100 - credit < lo < 25_100 and 25_700 < hi < 25_700 + credit
    assert 0 < r.prob_profit < 1
    assert r.max_profit < credit * 65 and r.max_loss < 0


def test_probability_of_profit_matches_the_lognormal():
    from app.fno.analysis.pricing import prob_above, years_to_expiry
    r = analyse_payoff([leg("CE", "BUY", 25_400, 160)], SPOT, NOW, atm_iv=0.12, forwards={EXP: 25_440.0})
    assert r.prob_profit == pytest.approx(prob_above(r.breakevens[0], 25_440, years_to_expiry(NOW, EXP), 0.12))


def test_position_opened_at_fair_value_loses_only_charges_today():
    from app.fno.analysis.pricing import price, years_to_expiry
    fair = price("CE", 25_440, 25_400, years_to_expiry(NOW, EXP), 0.12)
    r = analyse_payoff([leg("CE", "BUY", 25_400, fair)], SPOT, NOW, forwards={EXP: 25_440.0})
    assert at(r, SPOT).scenario == pytest.approx(-(r.entry_charges + r.exit_charges), abs=0.01)


def test_charges_grow_with_sell_side_stt():
    free = analyse_payoff([leg("CE", "BUY", 25_400, 100)], SPOT, NOW, cfg=FREE)
    assert free.entry_charges == 0
    assert free.exit_charges > 0  # STT on the eventual sale


def test_calendar_spread_values_the_later_leg_with_time_left():
    legs = [leg("CE", "SELL", 25_400, 160), leg("CE", "BUY", 25_400, 240, expiry=LATER)]
    r = analyse_payoff(legs, SPOT, NOW, atm_iv=0.12)
    assert r.horizon == EXP
    assert r.max_profit is not None and r.max_loss is not None
    assert max(r.curve, key=lambda p: p.at_expiry).underlying == pytest.approx(25_400, abs=60)
    assert any("different days" in w for w in r.warnings)
    with pytest.raises(ValueError, match="needs an IV"):
        analyse_payoff([legs[0], leg("CE", "BUY", 25_400, 240, iv=None, expiry=LATER)], SPOT, NOW)


def test_stock_options_warn_about_delivery():
    stock = Leg("CE", "BUY", 1230, EXP, 1, 500, 20, 0.2)
    assert any("settle in shares" in w for w in analyse_payoff([stock], 1225, NOW, is_stock=True).warnings)


@pytest.mark.parametrize("bad", [
    dict(right="CALL"), dict(side="HOLD"), dict(lots=0), dict(strike=-1), dict(entry=-5)])
def test_bad_legs_rejected(bad):
    good = dict(right="CE", side="BUY", strike=25_400, expiry=EXP, lots=1, lot_size=65, entry=100, iv=0.1)
    with pytest.raises(ValueError):
        Leg(**{**good, **bad})


def test_bad_positions_rejected():
    with pytest.raises(ValueError):
        analyse_payoff([], SPOT, NOW)
    with pytest.raises(ValueError, match="expired"):
        analyse_payoff([leg("CE", "BUY", 25_400, 1, expiry=date(2026, 12, 22))], SPOT, NOW)


def test_payoff_works_after_the_close_on_expiry_day():
    late = datetime(2026, 12, 29, 15, 45, tzinfo=IST)
    r = analyse_payoff([leg("CE", "BUY", 25_400, 100)], SPOT, late)
    assert r.prob_profit is None and math.isfinite(r.delta)


def test_grid_agrees_with_the_curve_at_both_ends():
    r = analyse_payoff([leg("CE", "BUY", 25_400, 160)], SPOT, NOW, atm_iv=0.12)
    still = r.grid.pnl[r.grid.moves.index(0)]
    assert still[0] == pytest.approx(at(r, SPOT).scenario) and still[-1] == pytest.approx(at(r, SPOT).at_expiry)
    assert r.grid.times[0] == NOW and all(t.weekday() < 5 for t in r.grid.times)
    assert list(r.grid.moves) == sorted(r.grid.moves, reverse=True)


def test_scenario_cannot_run_past_expiry_and_volatility_helps_a_buyer():
    legs = [leg("CE", "BUY", 25_400, 160)]
    end = analyse_payoff(legs, SPOT, NOW, atm_iv=0.12, days_ahead=400)
    assert all(p.scenario == pytest.approx(p.at_expiry) for p in end.curve)
    up = analyse_payoff(legs, SPOT, NOW, atm_iv=0.12, iv_shift=0.02)
    base = analyse_payoff(legs, SPOT, NOW, atm_iv=0.12)
    assert at(up, SPOT).scenario - at(base, SPOT).scenario == pytest.approx(2 * base.vega, rel=0.03)


def test_target_price_and_day():
    legs = [leg("CE", "SELL", 25_500, 131.85, iv=0.104)]
    now, later = (analyse_payoff(legs, SPOT, NOW, atm_iv=0.104, target=25_300, interval=50, days_ahead=n) for n in (0, 3))
    assert now.target == 25_300 and later.target_pnl > now.target_pnl > 0  # time passing helps the seller
    assert now.target_expiry_pnl == pytest.approx(131.85 * 65 - now.entry_charges)
    assert now.when == NOW and later.when.date() == date(2026, 12, 26)
    row = next(p for p in now.table if p.underlying == 25_300)
    assert (row.scenario, row.at_expiry) == (now.target_pnl, now.target_expiry_pnl) and len(now.table) == 21
    v = now.legs[0]
    assert v.delta < 0 < v.theta and v.gamma < 0 and v.vega < 0 and v.decay == pytest.approx(v.theta, rel=0.25)
    odd = analyse_payoff(legs, SPOT, NOW, target=25_446.7, interval=50)
    assert 25_446.7 in [p.underlying for p in odd.table] and len(odd.table) == 22


def test_without_charges_and_with_booked_profit():
    legs = [leg("CE", "SELL", 25_500, 131.85)]
    plain, booked = (analyse_payoff(legs, SPOT, NOW, atm_iv=0.12, charged=False, booked=b) for b in (0, 1000))
    assert plain.max_profit == pytest.approx(131.85 * 65) and booked.max_profit == pytest.approx(131.85 * 65 + 1000)
    assert plain.breakevens[0] == pytest.approx(25_631.85, abs=0.01)
    assert booked.breakevens[0] == pytest.approx(25_631.85 + 1000 / 65, abs=0.01)


def test_one_standard_deviation():
    r = analyse_payoff([leg("CE", "BUY", 25_400, 160)], SPOT, NOW, atm_iv=0.12)
    assert r.sd == pytest.approx(SPOT * 0.12 * math.sqrt((6 + 2 / 24) / 365), rel=1e-3)


def test_volatility_of_one_leg_and_figures_at_the_target_day():
    legs = [leg("CE", "BUY", 25_550, 113.4), leg("CE", "SELL", 25_750, 43)]
    plain = analyse_payoff(legs, 25_526, NOW, atm_iv=0.1088, charged=False)
    assert (plain.max_profit, plain.max_loss, plain.breakevens[0]) == pytest.approx((8424, -4576, 25_620.4))  # Sensibull's figures for the same trade
    up = analyse_payoff([dataclasses.replace(legs[0], iv_shift=0.01), legs[1]], 25_526, NOW, atm_iv=0.1088, charged=False)
    assert up.target_pnl > plain.target_pnl and up.target_expiry_pnl == plain.target_expiry_pnl
    assert up.legs[0].price > plain.legs[0].price and up.legs[1] == plain.legs[1]
    level = plain.target_breakevens[0]
    assert len(plain.target_breakevens) == 1 and analyse_payoff(legs, 25_526, NOW, atm_iv=0.1088, charged=False, target=level).target_pnl == pytest.approx(0, abs=.01)
    (expiry, forward), = plain.target_forwards
    assert expiry == EXP and 25_526 < forward < 25_526 * 1.002


def test_no_leg_volatility_below_one_percent():
    r = analyse_payoff([dataclasses.replace(leg("CE", "BUY", 25_550, 113.4), iv_shift=-1)], 25_526, NOW)
    assert r.legs[0].price >= 0


@pytest.mark.parametrize("right", ["CE", "PE"])
def test_a_calendar_can_lose_all_that_was_paid(right):
    r = analyse_payoff([leg(right, "SELL", 25_600, 100), leg(right, "BUY", 25_600, 500, expiry=date(2027, 1, 25))], SPOT, NOW, atm_iv=0.12, charged=False)
    if right == "CE":
        assert r.max_loss == pytest.approx(-400 * 65, abs=1)
    else:  # deep in the money the later PE is worth a little less than the near one, by the interest on the strike
        assert -580 * 65 < r.max_loss <= -400 * 65 + 1


def test_a_put_calendar_counts_the_loss_below_the_chart():
    legs = [leg("PE", "SELL", 25_400, 89.4, 0.1015), leg("PE", "BUY", 25_400, 269.7, 0.1015, expiry=date(2027, 1, 25))]
    forwards = {date(2026, 12, 29): 25_502.2, date(2027, 1, 25): 25_667.2}
    now = datetime(2026, 12, 23, 15, 30, tzinfo=IST)
    r = analyse_payoff(legs, 25_526.0, now, atm_iv=0.1015, charged=False, forwards=forwards)
    deep = analyse_payoff(legs, 25_526.0, now, atm_iv=0.1015, charged=False, forwards=forwards, days_ahead=6, target=23_000.0)
    assert r.max_loss < r.curve[0].at_expiry  # worse than at the lowest price drawn
    assert r.max_loss <= deep.target_expiry_pnl < -r.net_premium  # and more than was paid
    assert len(r.breakevens) == 2


# The lessons of the Learn page (frontend/tests/ui/learn.test.ts) state these figures, from NIFTY's close of 23 Dec 2026.
LESSONS = {
    "long_calls": ([("CE", "BUY", 25500, 133.8, 1)], None, -8697, [25633.8]),
    "short_puts": ([("PE", "SELL", 25500, 130.7, 1)], 8495.5, -1649004.5, [25369.3]),
    "long_call_spread": ([("CE", "BUY", 25500, 133.8, 1), ("CE", "SELL", 25800, 32.1, 1)], 12889.5, -6610.5, [25601.7]),
    "short_put_spread": ([("PE", "BUY", 25100, 24.15, 1), ("PE", "SELL", 25300, 58.9, 1)], 2258.75, -10741.25, [25265.25]),
    "call_back_spread": ([("CE", "SELL", 25500, 133.8, 1), ("CE", "BUY", 25700, 54.1, 2)], None, -11336, [25525.6, 25874.4]),
    "bull_condor": ([("CE", "BUY", 25600, 87.8, 1), ("CE", "SELL", 25800, 32.1, 1), ("CE", "SELL", 26000, 11.05, 1), ("CE", "BUY", 26200, 4.45, 1)],
                    9808.5, -3191.5, [25649.1, 26150.9]),
    "bull_butterfly": ([("CE", "BUY", 25500, 133.8, 1), ("CE", "SELL", 25700, 54.1, 2), ("CE", "BUY", 25900, 18.45, 1)], 10136.75, -2863.25, [25544.05, 25855.95]),
    "range_forward": ([("PE", "SELL", 25300, 58.9, 1), ("CE", "BUY", 25700, 54.1, 1)], None, -1644188, [25295.2]),
    "long_future": ([("FUT", "BUY", 0, 25502.2, 1)], None, -1657643, [25502.2]),
    "long_synthetic": ([("CE", "BUY", 25500, 133.8, 1), ("PE", "SELL", 25500, 130.7, 1)], None, -1657701.5, [25503.1]),
    "long_puts": ([("PE", "BUY", 25500, 130.7, 1)], 1649004.5, -8495.5, [25369.3]),
    "short_calls": ([("CE", "SELL", 25500, 133.8, 1)], 8697, None, [25633.8]),
    "long_put_spread": ([("PE", "BUY", 25500, 130.7, 1), ("PE", "SELL", 25200, 37.95, 1)], 13471.25, -6028.75, [25407.25]),
    "short_call_spread": ([("CE", "SELL", 25700, 54.1, 1), ("CE", "BUY", 25900, 18.45, 1)], 2317.25, -10682.75, [25735.65]),
    "put_back_spread": ([("PE", "SELL", 25500, 130.7, 1), ("PE", "BUY", 25300, 58.9, 2)], 1632338.5, -12161.5, [25112.9, 25487.1]),
    "bear_condor": ([("PE", "BUY", 25400, 89.4, 1), ("PE", "SELL", 25200, 37.95, 1), ("PE", "SELL", 25000, 15.9, 1), ("PE", "BUY", 24800, 7.05, 1)],
                    10231, -2769, [24842.6, 25357.4]),
    "bear_butterfly": ([("PE", "BUY", 25500, 130.7, 1), ("PE", "SELL", 25300, 58.9, 2), ("PE", "BUY", 25100, 24.15, 1)], 10591.75, -2408.25, [25137.05, 25462.95]),
    "risk_reversal": ([("PE", "BUY", 25300, 58.9, 1), ("CE", "SELL", 25700, 54.1, 1)], 1644188, None, [25295.2]),
    "short_future": ([("FUT", "SELL", 0, 25502.2, 1)], 1657643, None, [25502.2]),
    "short_synthetic": ([("PE", "BUY", 25500, 130.7, 1), ("CE", "SELL", 25500, 133.8, 1)], 1657701.5, None, [25503.1]),
    "short_straddles": ([("PE", "SELL", 25500, 130.7, 1), ("CE", "SELL", 25500, 133.8, 1)], 17192.5, None, [25235.5, 25764.5]),
    "iron_butterfly": ([("PE", "BUY", 25100, 24.15, 1), ("PE", "SELL", 25500, 130.7, 1), ("CE", "SELL", 25500, 133.8, 1), ("CE", "BUY", 25900, 18.45, 1)],
                       14423.5, -11576.5, [25278.1, 25721.9]),
    "short_strangles": ([("PE", "SELL", 25100, 24.15, 1), ("CE", "SELL", 25900, 18.45, 1)], 2769, None, [25057.4, 25942.6]),
    "iron_condor": ([("PE", "BUY", 24900, 10.4, 1), ("PE", "SELL", 25100, 24.15, 1), ("CE", "SELL", 25900, 18.45, 1), ("CE", "BUY", 26100, 6.5, 1)],
                    1670.5, -11329.5, [25074.3, 25925.7]),
    "batman": ([("PE", "SELL", 25100, 24.15, 2), ("PE", "BUY", 25300, 58.9, 1), ("CE", "BUY", 25700, 54.1, 1), ("CE", "SELL", 25900, 18.45, 2)],
               11193, None, [24927.8, 25272.2, 25727.8, 26072.2]),
    "double_plateau": ([("PE", "BUY", 24800, 7.05, 1), ("PE", "SELL", 25000, 15.9, 1), ("PE", "SELL", 25200, 37.95, 1), ("PE", "BUY", 25400, 89.4, 1),
                        ("CE", "BUY", 25600, 87.8, 1), ("CE", "SELL", 25800, 32.1, 1), ("CE", "SELL", 26000, 11.05, 1), ("CE", "BUY", 26200, 4.45, 1)],
                       7039.5, -5960.5, [24891.7, 25308.3, 25691.7, 26108.3]),
    "jade_lizard": ([("PE", "SELL", 25300, 58.9, 1), ("CE", "SELL", 25700, 54.1, 1), ("CE", "BUY", 25900, 18.45, 1)], 6145.75, -1638354.25, [25205.45, 25794.55]),
    "reverse_jade_lizard": ([("PE", "BUY", 25100, 24.15, 1), ("PE", "SELL", 25300, 58.9, 1), ("CE", "SELL", 25700, 54.1, 1)], 5775.25, None, [25211.15, 25788.85]),
    "long_straddles": ([("CE", "BUY", 25500, 133.8, 1), ("PE", "BUY", 25500, 130.7, 1)], None, -17192.5, [25235.5, 25764.5]),
    "long_strangles": ([("PE", "BUY", 25300, 58.9, 1), ("CE", "BUY", 25700, 54.1, 1)], None, -7345, [25187, 25813]),
    "long_iron_butterfly": ([("PE", "SELL", 25100, 24.15, 1), ("PE", "BUY", 25500, 130.7, 1), ("CE", "BUY", 25500, 133.8, 1), ("CE", "SELL", 25900, 18.45, 1)],
                            11576.5, -14423.5, [25278.1, 25721.9]),
    "reverse_iron_condor": ([("PE", "SELL", 25100, 24.15, 1), ("PE", "BUY", 25300, 58.9, 1), ("CE", "BUY", 25700, 54.1, 1), ("CE", "SELL", 25900, 18.45, 1)],
                            8424, -4576, [25229.6, 25770.4]),
    "ce_ratio_spread": ([("CE", "BUY", 25500, 133.8, 1), ("CE", "SELL", 25800, 32.1, 2)], 14976, None, [25569.6, 26030.4]),
    "pe_ratio_spread": ([("PE", "BUY", 25500, 130.7, 1), ("PE", "SELL", 25200, 37.95, 2)], 15938, -1622062, [24954.8, 25445.2]),
    "strip": ([("CE", "BUY", 25500, 133.8, 1), ("PE", "BUY", 25500, 130.7, 2)], None, -25688, [25302.4, 25895.2]),
    "strap": ([("CE", "BUY", 25500, 133.8, 2), ("PE", "BUY", 25500, 130.7, 1)], None, -25889.5, [25101.7, 25699.15]),
}


@pytest.mark.parametrize("name", LESSONS)
def test_the_figures_the_lessons_state(name):
    trades, most, least, evens = LESSONS[name]
    r = analyse_payoff([leg(right, side, k, entry, 0.1, lots) for right, side, k, entry, lots in trades], 25_526.0,
                       datetime(2026, 12, 23, 15, 30, tzinfo=IST), atm_iv=0.1015, charged=False)
    # the price is followed to one paisa, not to zero
    assert r.max_profit == (None if most is None else pytest.approx(most, abs=1))
    assert r.max_loss == (None if least is None else pytest.approx(least, abs=1))
    assert r.breakevens == pytest.approx(evens, abs=0.01)
