"""Figures a company prints in its own filings: read with their period, page and words, and never from a target, a part or a chart
whose bars could be paired wrongly."""
from __future__ import annotations

from datetime import date

from app.fundamental.bie.stated_figures import contingent_liabilities, quarter_reported, read_shares
from app.fundamental.calculations.quarterly_intelligence.growth import exact_margin, rounding_error_pp, work_out_missing

FILED = date(2026, 11, 12)


def _one(text, **more):
    return {r["key"]: r for r in read_shares([text], filed=FILED, **more)}


def test_share_of_sales_abroad_with_its_year():
    r = _one("Exports contributed 42% of total revenue in the year.", fy_end=date(2026, 3, 31))["export_share"]
    assert r["value"] == 42 and r["period"] == "FY2026" and r["page"] == 0 and "42%" in r["quote"]


def test_a_target_or_an_earlier_figure_is_not_the_share():
    assert not _one("We aim that exports will contribute 50% of total revenue by FY30.")
    assert not _one("In this segment exports contributed 70% of segment revenue.")


def test_customers_must_nest():
    good = _one("Largest customer accounted for 2.1% of revenue. Top 5 customers accounted for 9.0% of revenue. Top 10 customers accounted for 15.2% of revenue.")
    assert (good["largest_customer"]["value"], good["top5_customers"]["value"], good["top10_customers"]["value"]) == (2.1, 9.0, 15.2)
    assert not _one("Top 5 customers accounted for 19.0% of revenue. Top 10 customers accounted for 15.2% of revenue.")


def test_a_margin_row_is_taken_only_when_its_own_change_proves_it():
    head = "Particulars Q2 FY27 Q2 FY26 YoY\n"
    r = _one(head + "EBITDA margin 19.4% 20.7% (128) bps")["ebitda_margin_quarter"]
    assert (r["value"], r["year_before"], r["period"]) == (19.4, 20.7, "Q2 FY27")
    assert not _one(head + "EBITDA margin 19.4% 20.7% (420) bps")


def test_spares_sales_in_crores_whatever_the_unit():
    assert _one("Aftermarket sales grew to ₹54 crore in Q2.")["aftermarket_sales"]["value"] == 54
    assert _one("Aftermarket sales grew to ₹540 million in Q2.")["aftermarket_sales"]["value"] == 54


def test_the_quarter_a_filing_reports():
    assert quarter_reported(date(2026, 11, 12)) == "Q2 FY27" and quarter_reported(date(2027, 1, 20)) == "Q3 FY27" and quarter_reported(date(2026, 5, 20)) == "Q4 FY26"


def test_contingent_liabilities_are_read_in_crores_with_clean_names():
    page = ("Note 38 Contingent liabilities\n(₹ in lakhs)\nParticulars As at March 31, 2026 As at March 31, 2025\n"
            "Income tax demands (refer note (a) below) 1,250.00 900.00\nBank guarantees given 400.00 -\n39 Related party disclosures\n")
    note = contingent_liabilities([page])
    assert [(r["label"], r["now"], r["before"]) for r in note["rows"]] == [("Income tax demands", 12.5, 9.0), ("Bank guarantees given", 4.0, 0.0)]
    assert contingent_liabilities(["Contingent liabilities are discussed elsewhere."]) is None


# ── quarters
def test_a_quarter_nobody_published_is_the_year_less_the_others():
    raw = {"sales": {"2025-06-30": 300.0, "2025-09-30": 420.0, "2026-03-31": 560.0}, "net_profit": {"2025-06-30": 30.0, "2025-09-30": 45.0}}
    filled, how = work_out_missing(raw, {"sales": {"2026-03-31": 1717.0}, "net_profit": {"2026-03-31": 193.0}})
    assert filled["sales"]["2025-12-31"] == 437.0 and list(how) == ["2025-12-31"]
    assert "2025-12-31" not in filled["net_profit"]                       # its March quarter is not on file
    assert "2025-12-31" not in raw["sales"]
    assert work_out_missing(raw, {"sales": {"2026-03-31": 1290.0}})[1] == {}      # ₹10 Cr is not a quarter of this company


def test_a_quarters_margin_to_one_decimal_only_where_the_rupees_carry_it():
    assert exact_margin({"q": 19.0}, {"q": 102.0}, {"q": 526.0}) == {"q": 19.4}
    assert exact_margin({"q": 19.0}, {"q": 19.0}, {"q": 98.0}) == {"q": 19.0}         # small sales: the rounding is bigger than the decimal
    assert exact_margin({"q": 25.0}, {"q": 102.0}, {"q": 526.0}) == {"q": 25.0}       # does not round to the printed one
    assert exact_margin({"q": 19.0}, {}, {"q": 526.0}) == {"q": 19.0}


def test_how_far_rounding_can_move_a_growth_rate():
    assert rounding_error_pp(52.0, 78.0) == 2.4
    assert rounding_error_pp(None, 78.0) is None and rounding_error_pp(52.4, 78.0) is None
