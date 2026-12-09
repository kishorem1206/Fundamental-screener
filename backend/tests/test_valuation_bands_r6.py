"""R6: weekly P/E and P/B bands. No look-ahead (a week's bands use only earlier weeks); a fiscal year counts from 60
days after it ends; bands need 104 prior weeks; loss years give no P/E; Z by hand."""
import statistics
from datetime import date, timedelta

from app.fundamental.calculations import valuation_bands as vb

START = date(2015, 1, 2)


def _weeks(n: int, price=lambda i: 100.0 + i % 7):
    return [(START + timedelta(weeks=i), float(price(i))) for i in range(n)]


ANNUAL = [(date(y, 3, 31), 10.0 if y != 2019 else -2.0, 50.0) for y in range(2014, 2026)]


def test_fiscal_year_counts_from_sixty_days_after_it_ends():
    closes = [(date(2016, 5, 29), 100.0), (date(2016, 5, 30), 100.0)]          # FY2016 (31 Mar) is out from 30 May
    rows = vb.multiples(closes, ANNUAL, 1)
    assert rows[0][2] == date(2015, 3, 31) and rows[1][2] == date(2016, 3, 31)


def test_loss_year_gives_no_pe_but_book_value_still_works():
    closes = [(date(2019, 7, 1), 100.0)]                                       # FY2019 EPS is negative
    assert vb.multiples(closes, ANNUAL, 1)[0][1] is None
    assert vb.multiples(closes, ANNUAL, 2)[0][1] == 2.0


def test_bands_start_after_104_prior_weeks_and_never_look_ahead():
    series = [(d, p / 10.0, date(2014, 3, 31)) for d, p in _weeks(300)]
    rows = vb.bands(series)
    assert rows[103]["mean"] is None and rows[104]["mean"] is not None
    # changing a later value leaves every earlier row untouched
    later = list(series)
    later[250] = (later[250][0], 999.0, later[250][2])
    again = vb.bands(later)
    assert all(a == b for a, b in zip(rows[:250], again[:250]))
    assert (again[250]["mean"], again[250]["sd"]) == (rows[250]["mean"], rows[250]["sd"])   # its own bands use only earlier weeks
    assert again[251]["mean"] != rows[251]["mean"]


def test_z_by_hand_with_the_prior_156_weeks():
    series = [(d, p / 10.0, date(2014, 3, 31)) for d, p in _weeks(200)]
    rows = vb.bands(series)
    prior = [v for _, v, _ in series[200 - 1 - 156:199]]
    m, sd = statistics.mean(prior), statistics.pstdev(prior)
    last = rows[-1]
    assert abs(last["mean"] - m) < 1e-12 and abs(last["z"] - (series[-1][1] - m) / sd) < 1e-12


def test_summary_flags_coarse_history():
    series = [(d, p / 10.0, date(2022 + i // 60, 3, 31)) for i, (d, p) in enumerate(_weeks(200))]
    s = vb.summary(vb.bands(series))
    assert s["fiscal_years"] == 4 and s["coarse"] is False
    series3 = [(d, v, date(2022 + i // 80, 3, 31)) for i, (d, v, _) in enumerate(series)]
    assert vb.summary(vb.bands(series3))["coarse"] is True
