"""Daily Market Intelligence (app/markets/daily/): NSE's bhavcopy file, and the session table's formulas."""
from datetime import date

import pandas as pd
import pytest

from app.markets.daily import bhavcopy, session

SAMPLE = """SYMBOL, SERIES, DATE1, PREV_CLOSE, OPEN_PRICE, HIGH_PRICE, LOW_PRICE, LAST_PRICE, CLOSE_PRICE, AVG_PRICE, TTL_TRD_QNTY, TURNOVER_LACS, NO_OF_TRADES, DELIV_QTY, DELIV_PER
20MICRONS, EQ, 11-Nov-2026, 187.33, 187.50, 189.78, 186.20, 187.15, 188.12, 188.40, 52116, 98.19, 2089, 29010, 55.66
21STCENMGM, BE, 11-Nov-2026, 54.53, 57.20, 57.25, 56.10, 57.00, 56.58, 57.06, 25557, 14.58, 151, -, -
GOLDBOND, GB, 11-Nov-2026, 6000, 6001, 6002, 5999, 6000, 6000, 6000, 10, 0.6, 2, 10, 100
"""


def test_the_bhavcopy_is_read_with_delivery_and_other_series_left_out():
    rows = bhavcopy.parse(SAMPLE, date(2026, 11, 11))
    assert [r["symbol"] for r in rows] == ["20MICRONS", "21STCENMGM"]
    m = rows[0]
    assert m["close"] == 188.12 and m["prev_close"] == 187.33 and m["volume"] == 52116 and m["deliv_qty"] == 29010 and m["deliv_pct"] == 55.66
    assert rows[1]["deliv_qty"] is None and rows[1]["deliv_pct"] is None   # NSE's "-" is unavailable, not zero
    with pytest.raises(bhavcopy.BhavcopyError):
        bhavcopy.parse("A,B\n1,2\n", date(2026, 11, 11))


def test_the_file_is_expected_only_after_the_evening_publish():
    from datetime import datetime, timezone

    assert bhavcopy.latest_due(datetime(2026, 11, 12, 6, 0, tzinfo=timezone.utc)) == date(2026, 11, 11)    # 11:30 IST
    assert bhavcopy.latest_due(datetime(2026, 11, 12, 13, 0, tzinfo=timezone.utc)) == date(2026, 11, 12)   # 18:30 IST


def test_rsi_is_wilders_and_needs_thirty_sessions():
    up = pd.DataFrame({"A": [100 + i for i in range(40)], "B": [100.0] * 10 + [None] * 30})
    out = session._rsi(up)
    assert out["A"] == 100.0 and pd.isna(out["B"])
    zigzag = pd.DataFrame({"C": [100 + (i % 2) for i in range(60)]})
    assert 45 < session._rsi(zigzag)["C"] < 55


def test_the_session_table_follows_its_formulas(db):
    if not session.sessions(db):
        pytest.skip("no bhavcopy stored")
    out = session.build(db)
    rows = [r for r in out["rows"] if r["prev_close"] and r["avg_vol20"] and r["volume"]]
    assert rows and out["session"] and out["previous_session"] < out["session"]
    for r in rows[:300]:
        assert r["change_pct"] == pytest.approx((r["close"] / r["prev_close"] - 1) * 100, abs=0.05)
        assert r["rvol"] == pytest.approx(r["volume"] / r["avg_vol20"], rel=0.01, abs=0.011)
        if r["deliv_pct"] is not None and r["deliv_pct_prev"] is not None:
            assert r["deliv_change_pp"] == pytest.approx(r["deliv_pct"] - r["deliv_pct_prev"], abs=0.011)


def test_a_holiday_file_that_repeats_the_last_session_is_not_a_session():
    with pytest.raises(bhavcopy.WrongDay):
        bhavcopy.parse(SAMPLE, date(2026, 11, 12))     # NSE serves the 11 Nov file for a holiday on the 12th


def _frame(values, n=260):
    return pd.DataFrame({"S": values if len(values) == n else [*values]})


def test_clv_places_the_close_in_the_range_and_skips_a_flat_day():
    c, h, lo = pd.Series([110.0, 100.0, 105.0, 50.0]), pd.Series([110.0, 110.0, 110.0, 50.0]), pd.Series([100.0, 100.0, 100.0, 50.0])
    out = session._clv(c, h, lo)
    assert list(out[:3]) == [1.0, -1.0, 0.0] and pd.isna(out[3])


def test_new_highs_breakouts_ranges_and_blocks():
    n = 260
    close = [100.0] * (n - 1) + [120.0]
    high = [101.0] * (n - 1) + [121.0]
    low = [99.0] * (n - 1) + [110.0]
    vol = [1000.0] * (n - 1) + [5000.0]
    out = session._extended(_frame(close), _frame(high), _frame(low), _frame(vol))["S"]
    assert out["new_high52"] and not out["new_low52"] and out["breakout20"]
    assert out["high20"] == 101.0 and out["from_high52_pct"] == pytest.approx((120 / 121 - 1) * 100)
    assert out["clv"] == pytest.approx(((120 - 110) - (121 - 120)) / 11)
    assert out["vol_trend"] == pytest.approx((4 * 1000 + 5000) / 5 / 1000)
    assert out["range10_pct"] == pytest.approx((121 - 99) / 120 * 100)
    assert out["wk_change"] == pytest.approx(20.0) and out["wk_rvol"] == pytest.approx(9000 / 5000)


def test_a_young_listing_gets_no_52_week_reading():
    n = 260
    close = [None] * 100 + [100.0] * (n - 100)
    out = session._extended(_frame(close), _frame(close), _frame(close), _frame([1000.0] * n))["S"]
    assert not out["new_high52"] and pd.isna(out["high52"]) and pd.isna(out["low52_sessions_ago"])


def _base(n=80, drift=0.0, up_vol=3000.0, down_vol=1000.0):
    """A share oscillating in a tight range: alternate up and down days, volume heavier on one side."""
    close, high, low, vol, dp, dq = [], [], [], [], [], []
    for i in range(n):
        up = i % 2 == 0
        c = 100 + (1 if up else 0) + drift * i
        close.append(c); high.append(c + (0.2 if up else 1.0)); low.append(c - (1.0 if up else 0.2))
        vol.append(up_vol if up else down_vol)
        dp.append(40.0 if i < n - 10 else 50.0); dq.append(500.0)
    f = lambda v: pd.DataFrame({"S": v})  # noqa: E731
    return f(close), f(high), f(low), f(vol), f(dp), f(dq)


def test_heavy_up_day_volume_in_a_tight_range_scores_high_and_says_why():
    from app.markets.daily import accumulation

    out = accumulation.compute(*_base()).loc["S"]
    assert out["consolidating"] and out["updown_vol"] == pytest.approx(3.0) and out["obv_days"] > 0 and out["adl_days"] > 0
    assert out["deliv_trend_pp"] == pytest.approx(10.0) and out["acc_score"] >= 70
    reasons = accumulation.reasons(out.to_dict())
    assert reasons[0][0] is True and "3.00x" in reasons[0][1]


def test_heavy_down_day_volume_scores_low():
    from app.markets.daily import accumulation

    out = accumulation.compute(*_base(up_vol=1000.0, down_vol=3000.0)).loc["S"]
    assert out["updown_vol"] == pytest.approx(1 / 3) and out["obv_days"] < 0 and out["acc_score"] < 50


def test_a_share_that_has_run_gets_no_accumulation_reading():
    from app.markets.daily import accumulation

    out = accumulation.compute(*_base(drift=1.0)).loc["S"]      # up about 20% in 20 sessions
    assert not out["consolidating"] and pd.isna(out["acc_score"])


def test_research_readings_are_each_engines_own_numbers(db, monkeypatch):
    from app.markets.daily import research

    monkeypatch.setattr(research, "cache_get_json", lambda k: None)
    monkeypatch.setattr(research, "cache_set_json", lambda *a, **k: None)
    out = research.readings(db)["stocks"]
    if not out:
        pytest.skip("no engine readings stored")
    sid, r = next((k, v) for k, v in out.items() if "quality" in v and "stage" in v)
    from app.infrastructure.database.models import StageScore

    stage = db.get(StageScore, sid)
    assert r["stage"] == stage.stage and r["sub_stage"] == stage.sub_stage   # copied, not recomputed
    assert all(k in ("tl_d_status", "tl_w_status") or not k.startswith("tl_") or k.split("_")[1] in ("d", "w") for k in r)
