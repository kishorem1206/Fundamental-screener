from dataclasses import replace
from datetime import date, datetime, timedelta

import pytest

from app.fno.analysis.chain import analyse, fair_price, max_pain
from app.fno.analysis.pricing import IST, price, years_to_expiry
from app.fno.marketdata.models import ChainSnapshot, Future, OptionQuote

NOW = datetime(2026, 12, 23, 13, 30, tzinfo=IST)
EXP = date(2026, 12, 29)
FWD, VOL = 25_440.0, 0.12


def quote(strike, right, mid, oi=1000, **kw):
    base = dict(symbol=f"N{strike:g}{right}", strike=strike, right=right, lot_size=65, ltp=mid,
                bid=mid - 0.1, ask=mid + 0.1, volume=500, oi=oi, prev_close=mid + 5,
                last_trade_time=NOW)
    return OptionQuote(**{**base, **kw})


def chain(**kw):
    t = years_to_expiry(NOW, EXP)
    quotes = tuple(quote(k, r, price(r, FWD, k, t, VOL)) for k in range(25_200, 25_701, 50) for r in ("CE", "PE"))
    base = dict(underlying="NIFTY", source="test", live=True, captured_at=NOW, expiry=EXP, expiries=(EXP,),
                spot=25_410.0, prev_close=25_465.0, quotes=quotes, future=None, vix=13.0)
    return ChainSnapshot(**{**base, **kw})


def test_recovers_forward_and_volatility_from_prices():
    a = analyse(chain())
    assert a.forward_basis == "parity"
    assert a.forward == pytest.approx(FWD, abs=0.5)
    assert a.atm_iv == pytest.approx(VOL, abs=5e-4)
    assert a.atm_strike == 25_450
    for row in a.rows:
        assert row.call.iv == pytest.approx(VOL, abs=2e-3)
        assert row.put.iv == pytest.approx(VOL, abs=2e-3)
        assert row.call.greeks.delta - row.put.greeks.delta == pytest.approx(1, abs=0.01)


def test_change_in_volatility_since_the_close_before():
    day = date(2026, 12, 22)
    t = years_to_expiry(datetime(2026, 12, 22, 15, 30, tzinfo=IST), EXP)
    closes = {(q.strike, q.right): price(q.right, 25_500, q.strike, t, 0.14) for q in chain().quotes if q.strike != 25_600}
    a = analyse(chain(before=(day, closes)))
    assert a.atm_iv_change == pytest.approx(VOL - 0.14, abs=1e-3)
    by_strike = {r.strike: r for r in a.rows}
    assert by_strike[25_450].iv_change == pytest.approx(VOL - 0.14, abs=2e-3) and by_strike[25_600].iv_change is None
    assert analyse(chain()).atm_iv_change is None


def test_chance_of_profit_for_a_buyer():
    a = analyse(chain())
    ce, pe = ([getattr(r, s).chance for r in a.rows] for s in ("call", "put"))
    assert ce == sorted(ce, reverse=True) and pe == sorted(pe)  # further out is less likely
    assert all(0 < v < 0.5 for v in ce + pe)  # a buyer always needs more than the money


def test_stale_last_price_is_not_trusted():
    # Seen live on RELIANCE 1140 CE: last trade 220 a month ago, quoted 78.85 / 99.90 now.
    c = chain()
    old = datetime(2026, 11, 23, 10, 0, tzinfo=IST)
    q = quote(1140, "CE", 90, ltp=220, bid=78.85, ask=99.90, last_trade_time=old)
    assert fair_price(q, c) == (pytest.approx(89.375), "mid")
    assert fair_price(replace(q, bid=None, ask=None), c) == (None, "none")
    assert fair_price(replace(q, bid=None, ask=None, last_trade_time=NOW - timedelta(minutes=1)), c) == (220, "last")
    assert fair_price(replace(q, bid=10, ask=100), c) == (None, "none")  # too wide to mean anything
    assert fair_price(replace(q, bid=100, ask=90), c) == (None, "none")  # crossed


def test_forward_falls_back_to_future_then_carry():
    bare = tuple(replace(q, bid=None, ask=None) for q in chain().quotes)
    assert analyse(chain(quotes=bare, future=Future("F", 25_444, EXP))).forward == 25_444
    other = Future("F", 25_600, date(2027, 1, 27))
    a = analyse(chain(quotes=bare, future=other))
    assert a.forward_basis == "carry" and 25_410 < a.forward < 25_450


def test_open_interest_figures():
    quotes = (quote(100, "CE", 5, oi=10), quote(110, "CE", 2, oi=50), quote(100, "PE", 3, oi=90),
              quote(90, "PE", 1, oi=30))
    a = analyse(chain(quotes=quotes, spot=100.0))
    assert (a.call_oi, a.put_oi) == (60, 120)
    assert a.pcr_oi == 2
    assert (a.call_wall, a.put_wall) == (110, 100)
    # 90: puts@100 get 10*90 -> 900; 100: 0; 110: calls@100 get 10*10 -> 100
    assert a.max_pain == 100


def test_max_pain_brute_force_agrees():
    quotes = [quote(k, r, 1, oi=(k * 7 + (3 if r == "CE" else 11)) % 97) for k in range(50, 150, 10) for r in ("CE", "PE")]
    pain = {s: sum(q.oi * max(s - q.strike, 0) if q.right == "CE" else q.oi * max(q.strike - s, 0) for q in quotes)
            for s in range(50, 150, 10)}
    assert max_pain(quotes) == min(pain, key=pain.get)
    assert max_pain([quote(100, "CE", 1, oi=0)]) is None


def test_oi_change_prefers_previous_day_then_baseline():
    q = quote(25_400, "CE", 160, oi=1500)
    row = lambda c, b=None: analyse(c, b).rows[0].call.oi_change  # noqa: E731
    assert row(chain(quotes=(replace(q, prev_oi=1000),)), {q.symbol: 1}) == 500
    assert row(chain(quotes=(q,)), {q.symbol: 1400}) == 100
    assert row(chain(quotes=(q,))) is None


def test_no_day_change_for_a_contract_that_has_not_traded_today():
    q = quote(25_400, "CE", 160, prev_close=150)
    assert analyse(chain(quotes=(q,))).rows[0].call.change == pytest.approx(10)
    assert analyse(chain(quotes=(replace(q, volume=0),))).rows[0].call.change is None


def test_one_sided_empty_and_expired_chains():
    only_calls = tuple(q for q in chain().quotes if q.right == "CE")
    a = analyse(chain(quotes=only_calls))
    assert a.pcr_oi == 0 and a.straddle is None and a.put_wall is None
    with pytest.raises(ValueError):
        analyse(chain(quotes=()))
    done = analyse(chain(captured_at=datetime(2026, 12, 29, 15, 31, tzinfo=IST)))
    assert done.atm_iv is None and done.expected_move is None
