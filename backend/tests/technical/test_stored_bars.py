"""All Stocks scans read the price store instead of Yahoo (app/technical/data/stored_bars.py). Offline."""
from datetime import date

import pytest

from app.technical.data import stored_bars as sb
from app.technical.data.market_data import get_ohlcv
from app.technical.shared.errors import ValidationError

_ROWS = [(date(2026, 1, 5), 200, 210, 190, 200, 100, 10), (date(2026, 1, 6), 200, 220, 200, 210, 105, 30),
         (date(2026, 1, 12), 110, 115, 100, 110, 110, 20), (date(2026, 2, 2), 120, 125, 118, 121, 121, 5)]


def test_daily_bars_are_adjusted_like_yahoo():
    first, second, *_ = sb.to_bars(_ROWS, "1D")
    assert (first.date, first.open, first.high, first.low, first.close, first.volume) == ("2026-01-05", 100, 105, 95, 100, 10)
    assert second.close == 105


def test_weeks_and_months_roll_up():
    week = sb.to_bars(_ROWS, "1W")
    assert len(week) == 3 and (week[0].date, week[0].open, week[0].high, week[0].low, week[0].close, week[0].volume) == ("2026-01-06", 100, 110, 95, 105, 40)
    month = sb.to_bars(_ROWS, "1M")
    assert len(month) == 2 and month[0].close == 110 and month[0].volume == 60


def test_missing_open_high_low_fall_back_to_the_close():
    bar = sb.to_bars([(date(2026, 1, 5), None, None, None, 100, 100, None)], "1D")[0]
    assert (bar.open, bar.high, bar.low, bar.volume) == (100, 100, 100, 0)


def test_only_all_stocks_reads_the_store():
    assert sb.bars_source("NIFTY_500", "1H") is get_ohlcv
    assert sb.bars_source(sb.ALL_STOCKS, "1D", "1w", "1M") is sb.get_stored_ohlcv


@pytest.mark.parametrize("timeframe", ["1H", "4H", "15M", "5M"])
def test_hourly_on_all_stocks_is_refused_with_a_reason(timeframe):
    with pytest.raises(ValidationError, match="end-of-day"):
        sb.bars_source(sb.ALL_STOCKS, "1D", timeframe)


def test_stored_and_live_results_never_share_a_cache_entry():
    assert sb.cache_scope("k", get_ohlcv) == "k"
    assert sb.cache_scope("k", sb.get_stored_ohlcv) == "eod:k"
