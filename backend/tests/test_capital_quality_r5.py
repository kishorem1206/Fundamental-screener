"""R5: moat evidence, ROIIC, capex ÷ depreciation, the earnings-quality gap and margin position, against hand-worked
series. (On the bench, TCS reads 8/8 with the same evidence the reference page shows: ROCE ≥ 15% in 10 of 10 years,
median 52%, worst year 39%, OPM 27% vs industry 18%, FCF 94% of profit, #1 by market cap.)"""
from app.fundamental.calculations import capital_quality as cq

Y = [f"{y}-03-31" for y in range(2015, 2027)]           # 12 fiscal years


def _s(**cols):
    return {k: [(p, v) for p, v in zip(Y, vals)] for k, vals in cols.items()}


def strong():
    s = _s(bs_ratio_roce_percent=[30] * 12, pnl_opm=[25, 26, 25, 26, 25, 26, 25, 26, 25, 26, 25, 26],
           pnl_sales=[100 * 1.1 ** i for i in range(12)], cf_free_cash_flow=[9] * 12, pnl_net_profit=[10] * 12)
    return s


def test_moat_all_pass():
    m = cq.moat(strong(), industry_opm_median=15.0, cap_rank=2)
    assert (m["points"], m["of"], m["reading"]) == (8, 8, "wide moat evidence")
    assert all(t["passed"] for t in m["tests"])


def test_moat_fails_and_untestable():
    s = _s(bs_ratio_roce_percent=[20, 5, 18, 9, 12, 25, 30, 8, 14, 16, 11, 7], pnl_opm=[10, 20, 5, 15, 25, 8, 18, 3, 22, 12, 9, 16],
           pnl_sales=[100] * 12, cf_free_cash_flow=[2] * 12, pnl_net_profit=[10] * 12)
    m = cq.moat(s, industry_opm_median=None, cap_rank=None)
    by = {t["key"]: t["passed"] for t in m["tests"]}
    assert by["returns"] is False and by["worst_year"] is False and by["stable_margins"] is False
    assert by["margin_premium"] is None and by["size"] is None and by["cash"] is False and by["growth_with_returns"] is False
    assert m["points"] == 0 and m["of"] == 6            # untestable tests drop out of the denominator


def test_too_few_years_no_reading():
    s = _s(bs_ratio_roce_percent=[30] * 3)
    s = {k: v[-3:] for k, v in s.items()}
    assert cq.moat(s, None, None)["reading"] is None


def test_roiic_value_and_n_m():
    # capital 100 → 130 over three years, NOPAT (pbt + interest) × (1 − 25%) from 15 → 30: ROIIC = 15 ÷ 30 = 50%
    s = _s(pnl_pbt=[18, 20, 22, 38, 38, 38, 38, 38, 38, 38, 38, 38], pnl_interest=[2] * 12, pnl_tax_pct=[25] * 12,
           equity_capital=[10] * 12, reserves=[90, 100, 110, 120, 122, 123, 124, 125, 126, 127, 128, 129], borrowings=[0] * 12)
    full = cq.roiic(s, window=3)                        # only the last six windows are kept
    assert len(full) == 6
    first = [r for r in cq.roiic(_s(pnl_pbt=[18, 20, 22, 38], pnl_interest=[2] * 4, pnl_tax_pct=[25] * 4, equity_capital=[10] * 4,
                                    reserves=[90, 100, 110, 120], borrowings=[0] * 4), window=3)]
    assert first[0]["roiic_pct"] == 50.0 and first[0]["added_capital"] == 30
    assert all(r["n_m"] for r in full[-3:])            # capital grew by about 1 a year on ~135: under 5% in three years


def test_capex_is_cfo_minus_fcf():
    s = _s(cf_operating_cash_flow=[100] * 12, cf_free_cash_flow=[60] * 12, pnl_depreciation=[20] * 12,
           capital_work_in_progress=[5] * 12, fixed_assets=[100] * 12)
    rows = cq.capex(s)
    assert len(rows) == 5 and rows[-1]["capex"] == 40 and rows[-1]["capex_to_dep"] == 2.0 and rows[-1]["cwip_to_block"] == 0.05


def test_earnings_gap_sign():
    ahead = cq.earnings_gap(_s(cf_operating_cash_flow=[80] * 12, pnl_net_profit=[100] * 12))
    behind = cq.earnings_gap(_s(cf_operating_cash_flow=[150] * 12, pnl_net_profit=[100] * 12))
    assert ahead["gap"] == 0.2 and behind["gap"] == -0.5
    assert cq.earnings_gap(_s(cf_operating_cash_flow=[10] * 12, pnl_net_profit=[-5] * 12)) is None


def test_margin_position_and_direction():
    s = _s(pnl_opm=[20, 22, 24, 26, 28, 30, 25, 27, 23, 21, 29, 31])
    s["pnl_opm"].append(("TTM", 24.0))
    q = ["2024-06-30", "2024-09-30", "2024-12-31", "2025-03-31", "2025-06-30", "2025-09-30"]
    s["qtr_opm"] = list(zip(q, [25.0, 26.0, 24.0, 24.0, 22.0, 23.0]))      # the last two below a year earlier
    m = cq.margin_position(s)
    assert m["percentile"] == round(5 / 12 * 100) and m["direction"] == "down" and m["ttm"] == 24.0
