"""Cost engine tests. Expected values are hand-computed literals — never
derived from the code under test (gate 2a discipline, docs/06)."""
from datetime import date

import pytest

from app.fno.config import CostConfig
from app.fno.costs import Fill, MIN_SUPPORTED_DATE, PastFill, fill_costs, futures_costs, stt_rate_on
from app.fno.instruments import Side

CFG = CostConfig()  # brokerage 20, txn by day, sebi 1e-6, stamp 3e-5, gst 0.18


def test_stt_rate_boundaries():
    assert stt_rate_on(date(2026, 3, 31)) == 0.0010
    assert stt_rate_on(date(2026, 4, 1)) == 0.0015
    assert stt_rate_on(date(2024, 11, 1)) == 0.0010


def test_pre_nov_2024_dates_are_banned():
    with pytest.raises(ValueError, match="pre-Nov-2024"):
        stt_rate_on(date(2024, 10, 31))
    with pytest.raises(ValueError):
        fill_costs(
            Fill(day=date(2024, 6, 1), side=Side.SELL, premium_per_share=50, shares=65), CFG
        )


def test_buy_side_fills_also_banned_pre_nov_2024():
    # The ban must hold on every fill, not just sells (STT's own code path).
    with pytest.raises(ValueError, match="pre-Nov-2024"):
        Fill(day=date(2024, 5, 1), side=Side.BUY, premium_per_share=50, shares=65)


def test_fill_coerces_string_side():
    f = Fill(day=date(2026, 7, 7), side="SELL", premium_per_share=50, shares=65)
    assert f.side is Side.SELL
    c = fill_costs(f, CFG)
    assert c.stt > 0.0  # a string side must not silently skip STT


def test_sell_fill_full_breakdown_hand_computed():
    # SELL 65 shares @ Rs 60 on 2026-07-07 (0.15% STT regime).
    # turnover = 3900
    # stt   = 3900 * 0.0015    = 5.85
    # txn   = 3900 * 0.0003553 = 1.38567
    # sebi  = 3900 * 0.000001  = 0.0039
    # gst   = 0.18 * (20 + 1.38567 + 0.0039) = 3.8501226
    # stamp = 0 (sell side)
    c = fill_costs(
        Fill(day=date(2026, 7, 7), side=Side.SELL, premium_per_share=60.0, shares=65), CFG
    )
    assert c.brokerage == 20.0
    assert c.stt == pytest.approx(5.85, abs=1e-9)
    assert c.txn == pytest.approx(1.38567, abs=1e-9)
    assert c.sebi == pytest.approx(0.0039, abs=1e-9)
    assert c.gst == pytest.approx(3.8501226, abs=1e-9)
    assert c.stamp == 0.0
    assert c.total == pytest.approx(31.0896926, abs=1e-9)


def test_buy_fill_full_breakdown_hand_computed():
    # BUY 65 shares @ Rs 25 on 2026-07-07.
    # turnover = 1625
    # stt   = 0 (buy side)
    # txn   = 1625 * 0.0003553 = 0.5773625
    # sebi  = 1625 * 0.000001  = 0.001625
    # gst   = 0.18 * (20 + 0.5773625 + 0.001625) = 3.70421775
    # stamp = 1625 * 0.00003   = 0.04875, to the nearest rupee 0
    c = fill_costs(
        Fill(day=date(2026, 7, 7), side=Side.BUY, premium_per_share=25.0, shares=65), CFG
    )
    assert c.stt == 0.0
    assert c.txn == pytest.approx(0.5773625, abs=1e-9)
    assert c.sebi == pytest.approx(0.001625, abs=1e-9)
    assert c.gst == pytest.approx(3.70421775, abs=1e-9)
    assert c.stamp == 0.0
    assert c.total == pytest.approx(24.28320525, abs=1e-9)


def test_stt_regime_selected_by_fill_date():
    before = fill_costs(
        Fill(day=date(2026, 3, 31), side=Side.SELL, premium_per_share=100.0, shares=65), CFG
    )
    after = fill_costs(
        Fill(day=date(2026, 4, 1), side=Side.SELL, premium_per_share=100.0, shares=65), CFG
    )
    assert before.stt == pytest.approx(6.5)   # 6500 * 0.0010
    assert after.stt == pytest.approx(9.75)   # 6500 * 0.0015


def test_min_supported_date_constant():
    assert MIN_SUPPORTED_DATE == date(2024, 11, 1)


@pytest.mark.parametrize("day,stt,txn", [
    (date(2022, 6, 1), 0.0005, 0.00053), (date(2023, 3, 31), 0.0005, 0.00053), (date(2023, 4, 1), 0.000625, 0.0005),
    (date(2024, 4, 1), 0.000625, 0.000495), (date(2024, 10, 1), 0.001, 0.0003503), (date(2026, 2, 28), 0.001, 0.0003503),
    (date(2026, 3, 1), 0.001, 0.0003553), (date(2026, 4, 1), 0.0015, 0.0003553)])
def test_a_past_fill_pays_the_charges_of_its_own_day(day, stt, txn):
    c = fill_costs(PastFill(day, Side.SELL, 100.0, 65), CostConfig())
    assert (c.stt, c.txn) == (pytest.approx(6500 * stt), pytest.approx(6500 * txn))


def test_only_past_fills_may_be_older_than_the_rule_allows():
    with pytest.raises(ValueError, match="banned"):
        Fill(date(2024, 10, 31), Side.BUY, 100.0, 65)
    with pytest.raises(ValueError, match="only known from"):
        PastFill(date(2020, 12, 31), Side.BUY, 100.0, 65)
    later = date(2026, 5, 4)
    assert fill_costs(PastFill(later, Side.SELL, 50.0, 65), CostConfig()) == fill_costs(Fill(later, Side.SELL, 50.0, 65), CostConfig())


def test_four_orders_match_the_brokers_own_charges_line_by_line():
    # A broker's charges page for four NIFTY orders of 23 Dec 2026, to the paisa.
    orders = [(Side.SELL, 152.0), (Side.BUY, 134.0), (Side.SELL, 117.45), (Side.BUY, 130.50)]
    got = [fill_costs(Fill(date(2026, 12, 23), side, price, 195), CFG) for side, price in orders]
    assert [round(sum(getattr(c, k) for c in got), 2) for k in ("brokerage", "stt", "txn", "gst", "stamp", "sebi")] == \
        [80.0, 78.81, 36.99, 21.08, 2.0, 0.10]
    assert round(sum(c.total for c in got), 2) == pytest.approx(218.99, abs=0.011)


def test_stamp_duty_goes_to_the_nearest_rupee_on_each_order():
    # Zerodha's own example: buying 100 at Rs 1.50 has a duty of Rs 0.0045 and pays none.
    duty = lambda price, shares: fill_costs(Fill(date(2026, 7, 7), Side.BUY, price, shares), CFG).stamp
    assert (duty(1.5, 100), duty(130.5, 195), duty(250.0, 200)) == (0.0, 1.0, 2.0)


def test_sensex_pays_bse_rates():
    def txn(day, costs=fill_costs):
        return costs(Fill(day, Side.SELL, 100.0, 20, "SENSEX"), CFG).txn
    assert txn(date(2026, 12, 23)) == pytest.approx(2000 * 0.000325)
    assert txn(date(2027, 1, 1)) == pytest.approx(2000 * 0.000355)
    assert txn(date(2026, 12, 23), futures_costs) == 0.0


def test_a_rate_set_in_the_config_is_used_instead():
    c = fill_costs(Fill(date(2026, 7, 7), Side.SELL, 100.0, 20, "SENSEX"), CostConfig(txn_charge_rate=0.0005))
    assert c.txn == pytest.approx(1.0)
