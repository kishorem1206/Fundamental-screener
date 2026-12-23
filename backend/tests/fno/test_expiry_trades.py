"""Trades for a view on the close at expiry: which strikes, and what they can make or lose."""
from datetime import date, datetime

import pytest

from app.fno.analysis import expirytrades as et
from app.fno.analysis.chain import analyse
from app.fno.analysis.pricing import IST, price
from app.fno.marketdata.models import ChainSnapshot, OptionQuote

NOW, EXPIRY = datetime(2026, 12, 23, 14, 50, tzinfo=IST), date(2026, 12, 24)


def chain(spot=82_881.93, step=100, lot=20, drop=(), symbol="SENSEX"):
    base = round(spot / step) * step
    quotes = []
    for k in range(base - 40 * step, base + 41 * step, step):
        for right in ("CE", "PE"):
            if (right, k) in drop:
                continue
            fair = max(price(right, spot, k, 1.03 / 365, 0.12), 0.05)
            quotes.append(OptionQuote(f"{k}{right}", float(k), right, lot, ltp=fair, bid=round(fair - .05, 2) if fair > .1 else fair, ask=round(fair + .05, 2), volume=100, oi=100, last_trade_time=NOW))
    return analyse(ChainSnapshot(underlying=symbol, spot=spot, prev_close=None, expiry=EXPIRY, expiries=(EXPIRY,), captured_at=NOW, source="test", live=True, quotes=tuple(quotes)))


def test_the_levels_are_the_ones_sensibull_showed():
    ideas = et.ideas(chain())
    assert [(x["risk"], x["name"]) for x in ideas["bullish"]] == [
        ("Defensive", "Above 82,800"), ("Moderate", "Above 82,900"), ("Aggressive", "Above 83,000"), ("YOLO", "Above 83,700")]
    later = et.ideas(chain(82_965.33))  # three hours on, from the Bearish and Neutral saves
    assert [(x["risk"], x["name"]) for x in later["bearish"]] == [
        ("Defensive", "Below 83,100"), ("Moderate", "Below 83,000"), ("Aggressive", "Below 82,900"), ("YOLO", "Below 82,100")]
    assert [(x["risk"], x["low"], x["high"]) for x in later["neutral"]] == [
        ("Defensive", 82_800, 83_200), ("Moderate", 82_900, 83_100), ("Aggressive", 83_000, 83_100)]
    boldest = ideas["bullish"][-1]
    assert [(leg["side"], leg["right"], leg["strike"]) for leg in boldest["legs"]] == [("BUY", "CE", 83_300), ("SELL", "CE", 83_700)]
    assert all(leg["iv"] == pytest.approx(0.12, abs=0.01) for leg in boldest["legs"])
    assert boldest["profit"] + boldest["loss"] == pytest.approx(400 * 20)  # 5,537 + 2,463 in the save


def test_profit_and_loss_follow_from_the_prices():
    for view, ideas in et.ideas(chain()).items():
        assert len(ideas) == (3 if view == "neutral" else 4)
        for x in ideas:
            paid = sum((1 if leg["side"] == "BUY" else -1) * leg["price"] for leg in x["legs"]) * 20
            assert x["premium"] == pytest.approx(paid) and x["profit"] > 0 and x["loss"] > 0
            at = {"bullish": x["low"], "bearish": x["high"], "neutral": x["low"]}[view]
            worth = sum((1 if leg["side"] == "BUY" else -1) * max(at - leg["strike"] if leg["right"] == "CE" else leg["strike"] - at, 0) for leg in x["legs"]) * 20
            assert worth - paid == pytest.approx(x["profit"])  # the whole profit is made exactly at the level
        assert [x["profit"] for x in ideas] == sorted(x["profit"] for x in ideas)  # bolder pays more
    assert all(x["premium"] < 0 for x in et.ideas(chain())["neutral"])


def test_a_missing_strike_leaves_a_trade_without_figures():
    x = et.ideas(chain(drop={("CE", 83_300)}))["bullish"][-1]
    assert x["name"] == "Above 83,700" and x["legs"] == [] and x["profit"] is None


def test_a_price_exactly_on_a_strike():
    ideas = et.ideas(chain(spot=25_500, step=50, lot=65, symbol="NIFTY"))
    assert [x["name"] for x in ideas["bullish"]] == ["Above 25,450", "Above 25,500", "Above 25,550", "Above 25,750"]
    assert [x["name"] for x in ideas["bearish"]] == ["Below 25,550", "Below 25,500", "Below 25,450", "Below 25,250"]


def test_when_trades_open_skips_weekends_and_holidays():
    christmas = [date(2026, 12, 25)]
    assert et.opens(date(2026, 12, 29), christmas) == date(2026, 12, 24)  # Sensibull: available in 18 hours, on the 23rd
    assert et.opens(date(2026, 12, 31), christmas) == date(2026, 12, 29)
    assert et.opens(EXPIRY, christmas) == date(2026, 12, 22)
