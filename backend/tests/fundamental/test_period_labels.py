"""One reader for the period labels companies print. September 2026 filings say "quarter and half year ended", which the old
pattern did not know: every one was skipped and the operating figures stayed at June (23 Dec 2026)."""
from datetime import date

import pytest

from app.fundamental.calculations.period_labels import quarter_before, quarter_end, when, year_before

SEP = date(2026, 9, 30)


@pytest.mark.parametrize("label", ["Q2 FY27", "2QFY27", "Q2’FY27", "Q2`FY27", "Q2-FY27", "Q2 & H1 FY27", "Q2 FY 2026-27", "Q2 FY 26-27", "Q2 2026-27",
                                   "Q2'27", "Q2 26-27", "FY27 Q2", "Q2 F27", "Q22027", "Q3CY26", "quarter ended September 30, 2026",
                                   "Quarter-2 ended September, 2026"])
def test_every_way_of_writing_the_september_quarter(label):
    assert when(label) == ("Q", SEP)


@pytest.mark.parametrize("label, expected", [
    ("H1 26-27", ("H1", SEP)), ("1HFY27", ("H1", SEP)), ("H1'27", ("H1", SEP)), ("Half Year ended September 2026", ("H1", SEP)),
    ("9M FY26", ("9M", date(2025, 12, 31))), ("FY26", ("FY", date(2026, 3, 31))), ("FY 2025-26", ("FY", date(2026, 3, 31))), ("2025-26", ("FY", date(2026, 3, 31))),
    ("Sep'26", ("AT", SEP)), ("30th September 2026", ("AT", SEP)), ("as on 30.09.2026", ("AT", SEP)),
    ("October FY 2026-27", ("AT", date(2026, 10, 31))), ("Sep FY26", ("AT", date(2025, 9, 30)))])
def test_other_periods(label, expected):
    assert when(label) == expected


@pytest.mark.parametrize("label", ["Current", "2032", "FY27 Guidance", "H2 FY27", "Total", "YoY", "NIM 2.58", "", None, "2010-2036"])
def test_what_names_no_period_gives_none(label):
    assert when(label) is None


@pytest.mark.parametrize("text", [
    "Unaudited financial results for the quarter and half year ended 30th September 2026",
    "Results for the second quarter and six months ended September 30, 2026, against the year ended 31st March 2026",
    "for the quarter/half-year ended September 30, 2026", "2QFY27 1QFY27 2QFY26", "Key ratios Q1-2027 Q2-2027 FY2026"])
def test_the_quarter_a_filing_reports(text):
    assert quarter_end(text, today=date(2026, 12, 23)) == SEP


def test_a_quarter_still_to_come_is_not_the_one_reported():
    assert quarter_end("Q2 FY27 highlights. Commissioning is expected in Q4 FY27.", today=date(2026, 12, 23)) == SEP
    assert quarter_end("nothing here") is None


def test_a_call_is_about_the_quarter_that_ended_before_it():
    assert quarter_before(date(2026, 11, 12)) == SEP and quarter_before(date(2026, 1, 20)) == date(2025, 12, 31)
    assert year_before(SEP) == date(2025, 9, 30)
