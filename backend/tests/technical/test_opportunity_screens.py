"""The opportunity dashboard's added screens: the daily structure engine, the new categories and the Top list."""
from datetime import date, timedelta

import numpy as np

from app.technical.opportunities import screens, structure, top
from app.technical.opportunities.rules import DEFAULT
from tests.technical.test_opportunities import _cell, _stock


def _daily(closes, highs=None, lows=None, vols=None):
    c = np.array(closes, float)
    h = np.array(highs, float) if highs is not None else c * 1.01
    lo = np.array(lows, float) if lows is not None else c * 0.99
    v = np.array(vols, float) if vols is not None else np.full(len(c), 1000.0)
    dates = [(date(2025, 1, 1) + timedelta(days=i)).isoformat() for i in range(len(c))]
    return structure.Daily(dates, c, h, lo, c, v)


def test_pivots_need_five_sessions_on_each_side():
    closes = [100 + np.sin(i / 4) * 10 for i in range(60)]
    d = _daily(closes)
    hi, lo = structure.pivots(d)
    assert hi and lo and all(i <= len(d) - 1 - structure.PIVOT for i, _ in hi + lo)    # nothing in the last 5 sessions
    hi2, _ = structure.pivots(_daily(closes + [200.0]))                                  # a later bar never moves an old pivot
    assert [p for p in hi2 if p[0] < 50] == [p for p in hi if p[0] < 50]


def test_reclaim_needs_a_period_below_first():
    falling = [100 - i * 0.5 for i in range(60)]
    d = _daily(falling + [falling[-1] + 8])                                               # a jump back over the 20 EMA
    a = structure.averages(d)
    assert a["reclaim_ema20_ago"] == 0
    rising = [100 + i * 0.5 for i in range(61)]
    assert structure.averages(_daily(rising))["reclaim_ema20_ago"] is None                # always above: nothing to reclaim


def test_resistance_zone_breakout_and_failure():
    base = []
    for i in range(140):
        base.append(100 + 8 * np.sin(i / 7))                                             # repeated tops near 108
    highs = [x * 1.005 for x in base]
    d = _daily(base, highs=highs, lows=[x * 0.995 for x in base])
    hi, _ = structure.pivots(d)
    res = structure.resistance(d, hi, structure.atr(d))
    assert res and res["touches"] >= 2 and res["state"] in ("approaching", "below")
    up = base + [112.0, 113.0, 113.5]                                                    # two closes above the zone
    d2 = _daily(up, highs=[x * 1.005 for x in up], lows=[x * 0.995 for x in up])
    hi2, _ = structure.pivots(d2)
    r2 = structure.resistance(d2, hi2, structure.atr(d2))
    assert r2["state"] in ("confirmed", "developing") and r2["broken_ago"] <= 2
    down = up + [100.0]                                                                  # back well below it
    d3 = _daily(down, highs=[x * 1.005 for x in down], lows=[x * 0.995 for x in down])
    hi3, _ = structure.pivots(d3)
    assert structure.resistance(d3, hi3, structure.atr(d3))["state"] == "failed"


def test_reward_risk_has_no_invented_target():
    d = _daily([100 + i for i in range(80)])                                             # at a new high: nothing overhead
    rr = structure.reward_risk(d, [(70, 165.0)], None, structure.highs(d))
    assert rr["target_ref"] is None and rr["ratio"] is None and rr["invalidation_ref"] == 165.0


def _with_ds(**ds):
    st = _stock()
    st["ds"] = {"close": 100.0, "as_of": "2026-11-19", **ds}
    st["tl"] = {}
    return st


def test_volume_buildup_needs_participation_growing():
    res = {"state": "approaching", "top": 102.0, "dist_pct": -2.0, "touches": 3, "first_touch": "2026-06-01"}
    st = _with_ds(resistance=res, up_down_volume_20=1.5, volume_trend_10_20=1.0, pullback_volume_ratio=0.6, pullback_sessions=3)
    assert screens.volume_buildup(st, DEFAULT) is None                                  # up-day dominance, but nothing growing
    st["ds"]["volume_trend_10_20"] = 1.3
    got = screens.volume_buildup(st, DEFAULT)
    assert got and got["cols"]["evidence"] >= 2


def test_squeeze_direction_uses_price_position_and_higher_timeframes():
    sq = _cell("SQUEEZE", price=100.0, volume=1_000_000, bandwidth_pct=4.0, bandwidth_percentile=5.0, bandwidth_status="Stable",
               percent_b=0.7, middle_direction="Flat", upper=102.0, lower=98.0)
    st = _stock({"1D": sq})
    st["ds"] = {}
    assert screens.squeeze(st, DEFAULT)["label"] == "Bullish squeeze"                   # weekly and monthly up (the fixture)


def test_rs_leaders_reads_excess_return_not_raw_return():
    st = _with_ds(ret_1m=10.0, ret_3m=15.0, ret_6m=20.0, rs_n500_1w=-0.5, rs_n500_1m=-1.0, rs_n500_3m=-2.0, rs_n500_6m=-3.0, rs_line_slope_21=-1.0)
    assert screens.rs_leaders(st, DEFAULT) is None                                      # rose, but less than the market
    st["ds"].update(rs_n500_1m=3.0, rs_n500_3m=6.0, rs_n500_6m=9.0, rs_line_slope_21=2.0)
    assert screens.rs_leaders(st, DEFAULT)["label"] == "Consistent outperformer"


def test_top_list_counts_a_family_once():
    item = lambda sym, rank, label="x": {"id": f"NSE:{sym}", "sym": sym, "name": sym, "sector": None, "idx": [], "price": 1.0, "chg": 0.0, "value_cr": 5.0,
                                         "rank": rank, "label": label, "why": ["w"], "readiness": None}
    cats = {"div_macd": {"title": "d", "qualifying": 10, "items": [item("A", 1)]},
            "monthly_lower": {"title": "m", "qualifying": 10, "items": [{**item("A", 1), "reversal": "Reversal developing", "structure": "Long-term range"}]},
            "squeeze": {"title": "s", "qualifying": 10, "items": [item("B", 1, "Bullish squeeze")]},
            "rs": {"title": "r", "qualifying": 10, "items": [item("B", 1)]}}
    got = {x["sym"]: x for x in top.build(cats, {}, 3)}
    assert got["A"]["n_families"] == 1 and got["B"]["n_families"] == 2               # two reversal screens are one family
    assert got["B"]["score"] > got["A"]["score"]


# ── phase 3 screens (screens_more.py) ─────────────────────────────────────────────────────────────────────────────
from app.technical.opportunities import screens_more as sm


def test_consolidation_tells_constructive_from_deteriorating():
    st = _with_ds(atr_percentile=10.0, atr_compressed_sessions=8, range20_pct=6.0, above_sma50=True, above_sma200=True, dist_52w_high_pct=-8.0, higher_lows=True)
    got = sm.consolidation(st, DEFAULT)
    assert got["label"].startswith("Constructive") and got["rankable"]
    st["ds"].update(above_sma50=False, above_sma200=False, sma50_slope_pct=-2.0)
    bad = sm.consolidation(st, DEFAULT)
    assert bad["label"].startswith("Deteriorating") and not bad["rankable"]


def test_healthy_pullback_needs_an_uptrend():
    up = dict(ema20=100.0, ema50=95.0, sma200=85.0, above_sma200=True, sma200_slope_pct=1.0, ema50_slope_pct=1.0, pullback_pct=-5.0,
              pullback_atrs=2.0, pullback_sessions=4, swing_high_close=105.0, higher_lows=True, pullback_volume_ratio=0.7)
    got = sm.healthy_pullback(_with_ds(**up), DEFAULT)
    assert got and got["label"] in ("Pullback at support", "Recovery developing")
    assert sm.healthy_pullback(_with_ds(**{**up, "above_sma200": False}), DEFAULT) is None


def test_macd_reversal_leaves_out_long_moves():
    mc = {"1D": _cell("BULLISH_CROSS", "bullish", "below zero", macd=-1.0, signal_line=-1.2, histogram=0.2, histogram_rising_candles=3, last_cross_ago=1,
                      last_cross="BULLISH below zero", above_zero=False)}
    assert sm.macd_reversal(_stock(macd=mc), DEFAULT)["label"] == "Bullish cross below zero"
    mc["1D"]["metrics"]["histogram_rising_candles"] = 9
    assert sm.macd_reversal(_stock(macd=mc), DEFAULT) is None


def test_favourable_reward_risk_needs_a_setup_and_a_target():
    rr = {"entry_ref": 100.0, "invalidation_ref": 96.0, "invalidation_basis": "the latest swing low", "target_ref": 112.0, "target_basis": "horizontal resistance",
          "risk_pct": 4.0, "reward_pct": 12.0, "ratio": 3.0}
    st = _with_ds(rr=rr)
    assert sm.favorable_rr(st, DEFAULT, {"NSE:TEST"})["label"] == "Strong reward:risk"
    assert sm.favorable_rr(st, DEFAULT, set()) is None                                   # no setup behind the ratio
    st["ds"]["rr"] = {**rr, "target_ref": None, "reward_pct": None, "ratio": None}
    assert sm.favorable_rr(st, DEFAULT, {"NSE:TEST"}) is None                            # nothing overhead: no target, no listing


def test_oversold_states():
    rsi = lambda v, d: {"1D": _cell("OVERSOLD", rsi=v, rsi_min_20=25.0, direction=d)}
    assert sm.oversold_recovery(_stock(rsi=rsi(27.0, "Falling")), DEFAULT)["label"] == "Oversold, still falling"
    got = sm.oversold_recovery(_stock(rsi=rsi(36.0, "Rising")), DEFAULT)
    assert got["label"] == "Stabilising" and got["rankable"]
