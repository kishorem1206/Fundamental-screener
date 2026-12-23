"""The sentences of the Market analysis page."""
from datetime import date, timedelta

import pytest

from app.fno.analysis import daybrief as b

DAY, THEN, NEXT = "2026-12-22", "2026-12-29", "2027-01-05"


def bars(closes, last=date(2026, 12, 22)):
    out, d = [], last
    for c in reversed(closes):
        while d.weekday() > 4:
            d -= timedelta(1)
        out.append((d.isoformat(), (c, c + 5, c - 5, c)))
        d -= timedelta(1)
    return out[::-1]


def options(expiry, ce, pe):
    return [(expiry, float(k), s, 10.0, 1, oi, 65) for s, held in (("CE", ce), ("PE", pe)) for k, oi in held.items()]


@pytest.mark.parametrize("value, places, text", [(1234567.8, 0, "12,34,568"), (999, 0, "999"), (-1000, 0, "−1,000"), (25465.2, 2, "25,465.20"), (-0.2, 0, "0")])
def test_indian_digits(value, places, text):
    assert b.digits(value, places) == text


def test_chart_sentences():
    up = b.chart("NIFTY", bars([100 + i for i in range(260)]))
    assert up[0] == "NIFTY closed at 359.00, up 0.28%." and up[1] == "It is above its 20, 50 and 200-day averages."
    down = b.chart("NIFTY", bars([1000 + i for i in range(100)] + [900]))
    assert down[1] == "It is below its 20 and 50-day averages." and down[2] == "It closed below the lowest price of the 20 sessions before."
    assert b.chart("NIFTY", bars([1])) == []


def test_open_interest_and_pcr():
    before = options(THEN, {25_500: 100_000, 26_000: 900_000}, {25_000: 700_000, 25_500: 100_000})
    now = options(THEN, {25_500: 500_000, 26_000: 1_000_000}, {25_000: 750_000, 25_500: 450_000}) + options(NEXT, {26_000: 500_000}, {25_000: 1_000_000})
    oi, pcr = b.options("NIFTY", DAY, now, before)
    assert oi == ["NIFTY, 29 Dec expiry: most CE open interest is at 26,000 (10.0 lakh), and most PE at 25,000 (7.5 lakh). Most was added at 25,500 CE (+4.0 lakh) and 25,500 PE (+3.5 lakh)."]
    assert pcr == ["NIFTY, 29 Dec expiry: 0.80, from 0.80 the day before. All expiries together: 1.10."]


def test_an_expiry_day_says_that_changes_mean_little():
    now = options(THEN, {26_000: 1_000_000}, {25_000: 750_000})
    oi, pcr = b.options("NIFTY", DAY, now, now + options(DAY, {25_500: 1}, {25_500: 1}))
    assert "had an expiry on this day" in oi[0] and "Most was added" not in str(oi) and "expiry day" in pcr[0] and "the day before" not in str(pcr)


def flow(futures=-795.98, cash=-2534.31):
    side = lambda net, change: {"net": net, "change": change}  # noqa: E731
    who = {k: {"index_options": {"view": v, "strength": s, "ce": side(-166_500, 55_834), "pe": side(332_307, 38_341)}} for k, v, s in (("fii", "Bearish", "Medium"), ("pro", "Indecisive", None), ("client", None, None))}
    return {"who": who, "fii_futures": {"amount": futures, "split": [{"name": "NIFTY", "amount": -523.45}, {"name": "BANKNIFTY", "amount": -287.77}, {"name": "MIDCPNIFTY", "amount": 14}]}, "cash": {"fii": {"net": cash}, "dii": {"net": 3331.44}}}


def test_the_figures_sensibull_gave_for_23_december():
    """Its page said "FII sold 800 Cr in futures" and "FII sold 2500 Cr in cash"."""
    assert b.futures(flow()) == ["FII sold ₹796 Cr of index futures on balance (NIFTY ₹523 Cr sold; BANKNIFTY ₹288 Cr sold)."]
    assert b.stocks(flow()) == ["FII sold ₹2,534 Cr of shares on balance.", "DII bought ₹3,331 Cr of shares on balance."]
    who = b.participants(flow())
    assert who[0] == "FII: bearish, medium. Net contracts held: CE −1,66,500 (+55,834 on the day), PE +3,32,307 (+38,341 on the day)." and len(who) == 2


def test_every_part_is_there_even_without_data():
    for got in (b.brief(DAY, {}, None), b.brief(DAY, {"NIFTY": {"bars": bars([100, 101]), "contracts": [], "before": []}}, flow())):
        assert [s["key"] for s in got] == list(b.TITLES)
        assert all(s["title"] and s["lines"] and all(s["lines"]) for s in got)
