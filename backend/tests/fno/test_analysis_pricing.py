import math
from datetime import date, datetime

import pytest

from app.fno.analysis.pricing import (
    IST, greeks, implied_vol, intrinsic, price, prob_above, years_to_expiry,
)

F, K, T, V, R = 25_450.0, 25_500.0, 6 / 365, 0.13, 0.065


def test_reference_value():
    # Hull, "Options, Futures and Other Derivatives", Black-76 example:
    # F=20, K=20, T=4/12, r=9%, vol=25% -> European put 1.12
    assert price("PE", 20, 20, 4 / 12, 0.25, 0.09) == pytest.approx(1.12, abs=0.005)


def test_put_call_parity():
    gap = price("CE", F, K, T, V, R) - price("PE", F, K, T, V, R)
    assert gap == pytest.approx(math.exp(-R * T) * (F - K), abs=1e-8)


@pytest.mark.parametrize("right", ["CE", "PE"])
@pytest.mark.parametrize("strike", [24_500, 25_450, 26_300])
@pytest.mark.parametrize("vol", [0.08, 0.13, 0.45])
def test_implied_vol_round_trip(right, strike, vol):
    premium = price(right, F, strike, T, vol, R)
    if premium - price(right, F, strike, T, 1e-4, R) < 0.01:
        pytest.skip("no time value left to invert")
    assert implied_vol(right, premium, F, strike, T, R) == pytest.approx(vol, abs=1e-4)


def test_implied_vol_refuses_impossible_prices():
    assert implied_vol("CE", 10.0, F, 25_000, T, R) is None  # below intrinsic
    assert implied_vol("CE", F * 2, F, K, T, R) is None  # above the forward
    assert implied_vol("CE", 0.0, F, K, T, R) is None
    assert implied_vol("CE", 50.0, F, K, 0.0, R) is None  # expired


@pytest.mark.parametrize("right", ["CE", "PE"])
def test_greeks_match_finite_differences(right):
    g = greeks(right, F, K, T, V, R)
    up, dn = price(right, F + 1, K, T, V, R), price(right, F - 1, K, T, V, R)
    mid = price(right, F, K, T, V, R)
    assert g.delta == pytest.approx((up - dn) / 2, rel=1e-4)
    assert g.gamma == pytest.approx(up - 2 * mid + dn, rel=1e-3)
    assert g.vega == pytest.approx(
        (price(right, F, K, T, V + 0.0001, R) - price(right, F, K, T, V - 0.0001, R)) / 0.02, rel=1e-4)
    h = 1 / 365 / 1000
    decay = (price(right, F, K, T - h, V, R) - price(right, F, K, T + h, V, R)) / 2 * 1000
    assert g.theta == pytest.approx(decay, rel=1e-3)
    assert g.theta < 0


def test_expired_option_is_intrinsic_with_step_delta():
    assert price("CE", 25_600, 25_500, 0, V) == 100
    assert price("PE", 25_600, 25_500, 0, V) == 0
    assert greeks("CE", 25_600, 25_500, 0, V).delta == 1
    assert greeks("PE", 25_600, 25_500, 0, V).delta == 0
    assert intrinsic("PE", 25_400, 25_500) == 100


def test_years_to_expiry_uses_the_1530_ist_close():
    assert years_to_expiry(datetime(2026, 12, 28, 15, 30, tzinfo=IST), date(2026, 12, 29)) \
        == pytest.approx(1 / 365)
    assert years_to_expiry(datetime(2026, 12, 29, 15, 31, tzinfo=IST), date(2026, 12, 29)) == 0
    with pytest.raises(ValueError):
        years_to_expiry(datetime(2026, 12, 28), date(2026, 12, 29))


def test_prob_above_is_a_probability_that_falls_with_level():
    ps = [prob_above(k, F, T, V) for k in (24_000, 25_000, 25_450, 26_000, 27_000)]
    assert all(0 <= p <= 1 for p in ps) and ps == sorted(ps, reverse=True)
    assert prob_above(25_000, F, 0, V) == 1.0


def test_bad_right_rejected():
    with pytest.raises(ValueError):
        price("CALL", F, K, T, V)
