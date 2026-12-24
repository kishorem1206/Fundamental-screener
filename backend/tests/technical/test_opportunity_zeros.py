"""A reading of zero is a reading: a cross or a break on the last candle, and a close at the 52-week high, are not missing values."""
from app.technical.opportunities.rules import given


def test_zero_is_not_missing():
    assert given(0, 99) == 0 and given(0.0, -99) == 0.0 and given(None, 99) == 99 and given(3, 99) == 3
