"""Trades for a price prediction: checked against Sensibull's Strategy Wizard, saved on 23 December 2026."""
from datetime import date, datetime

import pytest

from app.fno.analysis import wizard
from app.fno.analysis.chain import analyse
from app.fno.analysis.pricing import IST, price, years_to_expiry
from app.fno.marketdata.models import ChainSnapshot, OptionQuote

NOW, WEEK, MONTH = datetime(2026, 12, 23, 14, 0, tzinfo=IST), date(2027, 1, 5), date(2027, 1, 25)
# PE premiums that follow from the save's own break-evens (strike less break-even)
SEEN = {25150: 74.2, 25200: 85.0, 25250: 97.6, 25300: 111.0, 25350: 126.7, 25400: 143.4, 25450: 161.6, 25500: 182.4, 25550: 204.6, 25600: 226.4}


def chain(expiry=WEEK, iv=0.105, seen=None, spot=25_526.0, step=50, lot=65, drop=()):
    y, quotes = years_to_expiry(NOW, expiry), []
    for k in range(24_000, 27_050, step):
        for right in ("CE", "PE"):
            if (right, k) not in drop:
                fair = (seen or {}).get(k) if right == "PE" and k in (seen or {}) else max(price(right, spot * (1 + 0.06 * y), k, y, iv), 0.05)
                quotes.append(OptionQuote(f"{k}{right}", float(k), right, lot, ltp=fair, bid=fair, ask=fair, volume=100, oi=100, last_trade_time=NOW))
    return analyse(ChainSnapshot(underlying="NIFTY", spot=spot, prev_close=None, expiry=expiry, expiries=(expiry,), captured_at=NOW, source="test", live=True, quotes=tuple(quotes)))


def find(found, name, *strikes):
    return next(t for t in found if t["name"] == name and tuple(leg["strike"] for leg in t["legs"]) == strikes)


def test_the_two_expiries_searched():
    listed = [date(2026, 12, 29), WEEK, date(2027, 1, 12), date(2027, 1, 19), MONTH, date(2027, 2, 23)]
    assert wizard.expiries(listed, WEEK) == [WEEK, MONTH]
    assert wizard.expiries(listed, date(2027, 1, 6)) == [date(2027, 1, 12), MONTH]
    assert wizard.expiries(listed, date(2027, 1, 21)) == [MONTH, date(2027, 2, 23)]
    assert wizard.expiries(listed, date(2027, 2, 24)) == []


def test_figures_of_the_save():
    found = wizard.search([chain(seen=SEEN)], "above", 25_600, None, WEEK, "index")
    for k, profit, even, held in ((25_600, 14_716, 25_374, 180_000), (25_350, 8_236, 25_223, 174_000), (25_150, 4_826, 25_076, 170_000)):
        t = find(found, "PE", k)
        assert t["tag"] == "SELL" and t["profit"] == pytest.approx(profit, abs=10) and t["breakevens"][0] == pytest.approx(even, abs=1) and t["capital"] == pytest.approx(held, rel=0.01)
    for strikes, profit, even, held in (((25_600, 25_150), 9_890, 25_448, 65_000), ((25_600, 25_200), 9_191, 25_459, 62_000), ((25_550, 25_350), 5_064, 25_472, 52_000)):
        t = find(found, "PE spread", *strikes)
        assert t["tag"] == "BULL" and t["profit"] == pytest.approx(profit, abs=10) and t["breakevens"][0] == pytest.approx(even, abs=1) and t["capital"] == pytest.approx(held, rel=0.01)


def test_which_trades_are_listed():
    found = wizard.search([chain()], "above", 25_600, None, WEEK, "index")
    sold = [t["legs"][0]["strike"] for t in found if t["name"] == "PE"]
    assert min(sold) == 25_000 and max(sold) == 25_600  # ten strikes under the money, and none that ends in the money
    widths = {t["legs"][0]["strike"] - t["legs"][1]["strike"] for t in found if t["name"] == "PE spread"}
    assert widths == set(range(200, 501, 50))
    assert [t["profit"] for t in found] == sorted((t["profit"] for t in found), reverse=True) and all(t["profit"] > 0 for t in found)
    later = wizard.search([chain(MONTH)], "above", 25_600, None, WEEK, "index")
    assert max(t["legs"][0]["strike"] for t in later if t["name"] == "PE") > 25_600  # it still has time left


def test_risk_of_each_kind():
    up = wizard.search([chain()], "above", 26_000, None, WEEK, "index")
    bought = find(up, "CE", 25_600)
    paid = bought["legs"][0]["price"]
    assert bought["loss"] == pytest.approx(paid * 65) == bought["capital"] and bought["most"] is None and bought["profit"] == pytest.approx((400 - paid) * 65)
    assert find(up, "PE", 25_500)["loss"] == pytest.approx((25_500 - find(up, "PE", 25_500)["legs"][0]["price"]) * 65)
    for t in up:
        if "spread" in t["name"]:
            assert t["most"] + t["loss"] == pytest.approx(abs(t["legs"][0]["strike"] - t["legs"][1]["strike"]) * 65)
            assert t["profit"] <= t["most"] + 1e-6
    assert all(t["legs"][0]["strike"] >= 25_500 for t in up if t["name"] == "CE spread")
    assert 0 < find(up, "CE", 25_600)["chance"] < 0.5 < find(up, "PE", 25_300)["chance"] < 1


def test_below_mirrors_above():
    down = wizard.search([chain()], "below", 25_300, None, WEEK, "index")
    assert {t["tag"] for t in down} == {"SELL", "BUY", "BEAR"}
    assert min(t["legs"][0]["strike"] for t in down if t["name"] == "CE") == 25_300
    sold = find(down, "CE", 25_600)
    assert sold["loss"] is None and sold["breakevens"][0] == pytest.approx(25_600 + sold["legs"][0]["price"]) and sold["chance"] > 0.5
    spread = find(down, "PE spread", 25_500, 25_200)
    assert [leg["side"] for leg in spread["legs"]] == ["BUY", "SELL"] and spread["breakevens"][0] < 25_500


def test_between_counts_the_worst_price_of_the_range():
    found = wizard.search([chain()], "between", 25_400, 25_700, WEEK, "index")
    assert {t["name"] for t in found} == {"Straddle", "Strangle", "Iron butterfly", "Iron condor"}
    s = find(found, "Straddle", 25_550, 25_550)
    got = sum(leg["price"] for leg in s["legs"])
    assert s["profit"] == pytest.approx((got - 150) * 65) and s["loss"] is None and s["most"] == pytest.approx(got * 65)
    condor = find(found, "Iron condor", 25_200, 25_400, 25_700, 25_900)
    assert condor["profit"] == pytest.approx(condor["most"]) and condor["most"] + condor["loss"] == pytest.approx(200 * 65)


def test_options_without_a_price_are_left_out_and_wrong_questions_refused():
    found = wizard.search([chain(drop={("PE", 25_500)})], "above", 25_600, None, WEEK, "index")
    assert not any(leg["strike"] == 25_500 and leg["right"] == "PE" for t in found for leg in t["legs"])
    for view, low, high in (("above", 1, 2), ("between", 1, None), ("between", 2, 1), ("sideways", 1, None)):
        with pytest.raises(ValueError):
            wizard.search([chain()], view, low, high, WEEK, "index")
