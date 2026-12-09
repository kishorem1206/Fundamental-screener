"""R10: Your ratios. The yearly-figure language (the My scripts interpreter with fields), what it refuses, and that
price scripts are unchanged."""
import numpy as np
import pytest

from app.fundamental.calculations import user_ratios as ur
from app.technical.chart import store

YEARS = ["2022-03-31", "2023-03-31", "2024-03-31", "2025-03-31"]


def _fields(**over):
    f = {k: np.full(4, np.nan) for k in list(ur.FIELDS) + list(ur.DERIVED)}
    f.update({k: np.array(v, dtype=float) for k, v in over.items()})
    return f


def test_values_by_hand():
    f = _fields(cfo=[80, 90, 120, 100], pat=[100, 100, 100, 125], revenue=[1000, 1100, 1210, 1210])
    assert ur.evaluate(YEARS, f, "cfo / pat") == [0.8, 0.9, 1.2, 0.8]
    growth = ur.evaluate(YEARS, f, "(revenue / prev(revenue, 1) - 1) * 100")
    assert growth[0] is None and growth[1:] == [10.0, 10.0, 0.0]
    assert ur.evaluate(YEARS, f, "x = cfo - pat; x / pat") == [-0.2, -0.1, 0.2, -0.2]
    assert ur.evaluate(YEARS, f, "cfo / (pat - 100)")[:3] == [None, None, None]     # a zero divisor gives a blank, not an error


@pytest.mark.parametrize("formula,why", [("close / pat", "price series"), ("atr(14)", "atr needs prices"), ("revenue = 1", "built-in"),
                                         ("foo / pat", "unknown name"), ("__import__('os')", "unexpected"), ("pat /", "unexpected end")])
def test_refused(formula, why):
    with pytest.raises(ValueError) as e:
        ur.check(formula)
    assert why in str(e.value)


def test_too_long_refused():
    with pytest.raises(ValueError):
        ur.check("pat + " * 60 + "pat")


def test_price_scripts_unchanged():
    assert store.check_script("fast = ema(close, 20); slow = ema(close, 50); plot spread = fast - slow") == ["spread"]
    assert store.check_script("plot a = atr(14)") == ["a"]
    with pytest.raises(ValueError):                                                 # ScriptError is a ValueError
        store.check_script("revenue / pat")                                         # yearly fields are not price names


def test_ratios_section_is_a_settings_section():
    assert "ratios" in store.SETTINGS_SECTIONS
