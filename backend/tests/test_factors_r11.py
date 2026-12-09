"""R11: momentum factors. 12-1 momentum skips the latest month; volatility-adjusted divides by the annualised std of
the same eleven monthly returns; residual momentum removes what the market and industry explain; percentiles 0–100."""
import numpy as np

from app.technical import factors as fx


def test_momentum_12_1_skips_the_latest_month():
    closes = [100.0] + [100.0 + i for i in range(1, 12)] + [150.0, 999.0]     # 14 month-ends; the last is skipped
    assert abs(fx.momentum_12_1(closes) - (150.0 / closes[-13] - 1)) < 1e-12
    assert fx.momentum_12_1(closes[:12]) is None


def test_vol_adjusted_by_hand():
    closes = [100 * 1.02 ** i for i in range(13)] + [1.0]
    closes[5] *= 1.01                                                          # some variation
    seg = np.array(closes[-13:-1]); r = seg[1:] / seg[:-1] - 1
    want = (closes[-2] / closes[-13] - 1) / (np.std(r, ddof=1) * np.sqrt(12))
    assert abs(fx.vol_adjusted(closes) - want) < 1e-12


def test_residual_finds_the_part_the_market_does_not_explain():
    rng = np.random.default_rng(7)
    market = rng.normal(0.01, 0.04, 36)
    industry = rng.normal(0.0, 0.03, 36)
    noise = rng.normal(0, 0.01, 36)
    plain = 0.002 + 1.2 * market + 0.5 * industry + noise
    ahead = plain.copy(); ahead[-12:-1] += 0.02                                 # 2% a month ahead in the window
    assert fx.residual(ahead, market, industry) > fx.residual(plain, market, industry) + 2
    assert fx.residual(plain[:20], market[:20], industry[:20]) is None          # fewer than 24 months


def test_percentiles():
    p = fx.percentiles({"a": -1.0, "b": 0.0, "c": 2.0, "d": 5.0})
    assert p == {"a": 25, "b": 50, "c": 75, "d": 100}
    assert fx.percentiles({}) == {}
