"""Units, scale and owner of a figure in a management statement, read from its own words; and what may be said beside the call before
(user, 26 Dec 2026: "INR400 crores to INR450 crores" was printed as "400–450 INR", an associate's 20% as the company's growth, and
17 of 52 first calls said "NEW")."""
from __future__ import annotations

from types import SimpleNamespace as N

import pytest

from app.fundamental.interpretation import concall_report_data as crd
from app.fundamental.interpretation.said_amounts import read_amount, shown, supported, to_crore, whose, whose_said
from app.infrastructure.database.models import ManagementGuidance

KRISHNA = ("In the current setup, we see that we can get to in the product range about INR400 plus crore revenue. So that's the number that we can do from our current capacity. "
           "INR400 crores to INR450 crores with the incremental capex that we are doing.")
WAVEOPTIX = ("Waveoptix, yes, we are serving orders for the MoD around that is there. So because they are an associate company, though no revenues come in our books around with that. "
             "But as a standalone for Waveoptix, they've been -- they've continued to do what they've been doing, and they should also grow at about 20-odd percent on a year-on-year basis. "
             "Very difficult to compare on a quarter or on a half-yearly basis, but on a year-on-year basis, they will continue to grow 20% plus.")


@pytest.mark.parametrize("words, figures, unit, text", [
    (KRISHNA, [400, 450], "INR", "₹400–450 Cr"),                                                                               # Krishna Defence
    ("So our overall DevCo investment is expected to be INR500 crores on a revolving in nature.", [500], "INR", "₹500 Cr"),     # Suzlon
    ("Currently, we will probably in the range of INR200 crores to INR300 crores.", [200, 300], "INR", "about ₹200–300 Cr"),    # Suzlon
    ("For the year, the expense is expected to be about around INR 58 crores for the entire year.", [58], "INR", "about ₹58 Cr"),   # Nippon Life India AMC
    ("Capex planned is Rs. 2,700 million to Rs. 2,850 million.", [2700, 2850], "million", "₹2,700–2,850 million (₹270–285 Cr)"),
    ("The value could be ₹200 to 300 crore.", [200, 300], "crore", "₹200–300 Cr"),
    ("We will spend Rs 50 lakhs on it.", [50], "INR", "₹50 lakh (₹0.5 Cr)"),
    ("It will be a 2.9 billion dollar+ powerhouse.", [2.9], "USD", "$2.9 billion"),
    ("There will be a deficit of around 0.88 million tons of metal.", [0.88], "tons", "about 0.88 million tons"),
    ("Maybe we'll be going to 3.1 million, 3.2 million next year onwards.", [3.1, 3.2], "million tons", "3.1–3.2 million tons"),
    ("adding between 18 MM to 20 MM customers", [18, 20], "million", "18–20 million customers"),
    ("a guidance of 10 to 15 basis point compression", [10, 15], "percent", "10–15 bps"),
    ("a guidance of INR2.15 to INR2.20 based on our order pipeline", [2.15, 2.2], "INR", "₹2.15–2.20"),
    ("we declared an Interim Dividend of INR 9.50 per share", [9.5], "INR per share", "₹9.50 per share"),
    ("we will continue to grow at about 30%", [30], "percent", "about 30%"),
])
def test_the_words_beside_the_figure_give_its_unit(words, figures, unit, text):
    assert shown(read_amount(words, figures, unit)) == text


@pytest.mark.parametrize("words, figures, unit", [
    ("We will maintain our EBITDA 35 to 40.", [35, 40], None),
    ("We'll be somewhere ending up with around '26, '27 you are talking.", [26, 27], "percent"),        # two years, not a growth of 26–27%
    ("we would like to operate between 110 and 120", [110, 120], None),
])
def test_a_figure_without_a_unit_is_left_to_the_quotation(words, figures, unit):
    assert read_amount(words, figures, unit) is None


def test_company_money_needs_its_scale_and_a_growth_is_never_in_rupees():
    assert not supported("revenue", read_amount("revenue of INR 400 next year", [400], "INR"))
    assert supported("other", read_amount("a guidance of INR2.15 per unit", [2.15], "INR"))
    assert not supported("revenue_growth", read_amount("came down from INR15 crores to INR5 crores", [15], "%"))


@pytest.mark.parametrize("value, scale, crore", [(1, "crore", 1), (100, "lakh", 1), (10, "million", 1), (1, "billion", 100), (1, "lakh crore", 100000), (1, "thousand crore", 1000), (1, "trillion", 100000)])
def test_conversion_to_crore(value, scale, crore):
    assert to_crore(value, "INR", scale) == pytest.approx(crore)


def test_nothing_is_converted_without_a_scale_or_from_another_currency():
    assert to_crore(400, "INR", None) is None and to_crore(1, "USD", "million") is None
    assert read_amount("a 2.9 billion dollar powerhouse", [2.9], "USD").crore is None


def test_an_associates_growth_is_its_own():
    who = whose(WAVEOPTIX, [20.0], "Krishna Defence & Allied Industries Limited", {"Waveoptix Defence Solution Private Limited": "Associate"})
    assert who == {"name": "Waveoptix", "relation": "associate company", "basis": "standalone"}
    assert whose(WAVEOPTIX, [20.0])["name"] == "Waveoptix"          # the words alone are enough
    assert "not a figure for the company or the group" in whose_said(who)


def test_the_company_keeps_its_own_figure():
    group = {"SJS Decoplast Private Limited": "Subsidiary", "Action Construction Equipment Limited Employees Welfare Trust": "Subsidiary"}
    assert whose("Including Decoplast, a subsidiary, we should grow at 25%.", [25.0], "S.J.S. Enterprises Limited", group) is None
    assert whose("About 55%-60% of the revenue we Action Construction Equipment Limited make comes in the second half.", [55.0, 60.0], "Action Construction Equipment Limited", group) is None
    assert whose("What we have envisaged, that we will continue to grow at about 30%, we are on track.", [30.0], "Krishna Defence & Allied Industries Limited") is None


# ── beside the call before ──
def _row(words, low, high=None, metric="revenue_growth", period="FY27", unit="percent"):
    return ManagementGuidance(metric=metric, period=period, unit=unit, target_low=low, target_high=high or low, target_value=None, statement=words, guidance_type="quantitative", conditional=False, status="NEW", quarter="Q2 FY27")


def _read(*rows):
    return crd._dedupe_guidance(list(rows))


NOW = "We expect revenue growth of 20% to 22% in FY27."


@pytest.mark.parametrize("before, words, answer", [
    (None, "", "NO_PRIOR_CALL"),
    ([], "", "NO_MATCH"),                                                   # the call before is on file but was not read for targets
    ([], "Our revenue is doing well.", "NO_MATCH"),                         # the subject was spoken of, without a target
    ([], "The monsoon was good.", "NEW"),
    (["We expect revenue growth of 20% to 22% in FY27.", 20, 22], "revenue", "UNCHANGED"),
    (["We expect revenue growth of 15% to 18% in FY27.", 15, 18], "revenue", "RAISED"),
    (["We expect revenue growth of 25% to 28% in FY27.", 25, 28], "revenue", "LOWERED"),
    (["We expect revenue growth of 18% to 24% in FY27.", 18, 24], "revenue", "RESTATED"),
    (["We expect revenue growth of 15% to 18% in FY26.", 15, 18, "revenue_growth", "FY26"], "revenue", "NO_COMPARABLE"),
])
def test_what_is_said_beside_the_call_before(before, words, answer):
    rows = None if before is None else _read(_row(*before)) if before else []
    (g,) = crd._set_beside(_read(_row(NOW, 20, 22)), rows, words)
    assert g.comparison == answer
    assert g.status == {"UNCHANGED": "REITERATED", "RAISED": "UPGRADED", "LOWERED": "DOWNGRADED", "NEW": "NEW"}.get(answer, "NOT_COMPARED")


def test_no_change_between_two_companies_or_two_units():
    (g,) = crd._set_beside(_read(_row(WAVEOPTIX, 20)), _read(_row("We expect revenue growth of 30% on the whole.", 30, period=None)), "revenue")
    assert g.entity["name"] == "Waveoptix" and g.comparison == "NO_MATCH"
    money = _row("We expect revenue of INR2,000 crores in FY27.", 2000, metric="revenue", unit="INR")
    share = _row("We expect revenue to be up 20% in FY27.", 20, metric="revenue")
    (g,) = crd._set_beside(_read(money), _read(share), "revenue")
    assert g.comparison == "NO_COMPARABLE"


def test_a_rupee_target_is_compared_across_scales():
    was = _row("We expect capex of Rs. 2,000 million in FY27.", 2000, metric="capex", unit="million")
    (g,) = crd._set_beside(_read(_row("We expect capex of INR200 crores in FY27.", 200, metric="capex", unit="INR")), _read(was), "capex")
    assert g.comparison == "UNCHANGED"


def test_two_parts_of_one_measure_are_not_compared():
    rows = _read(_row("Maintenance capex will be INR80 crores in FY27.", 80, metric="capex", unit="INR"), _row("We plan another INR400 crores of capex in FY27 for tower cranes.", 400, metric="capex", unit="INR"))
    out = crd._set_beside(rows, _read(_row("We expect capex of INR200 crores in FY27.", 200, metric="capex", unit="INR")), "capex")
    assert {g.comparison for g in out} == {"NO_COMPARABLE"}


def test_the_stored_row_is_not_changed():
    row = _row(KRISHNA, 400, 450, metric="revenue", period=None, unit="INR")
    (g,) = _read(row)
    assert (row.unit, row.statement, row.status) == ("INR", KRISHNA, "NEW") and g.stored_unit == "INR" and shown(g.amount) == "₹400–450 Cr"
    assert g.kind == "NOT_CLASSIFIABLE" and g.period is None                 # its meaning stays open: neither guidance nor a year


def test_new_rows_keep_the_scale_the_model_dropped(monkeypatch):
    from app.fundamental.interpretation import guidance_extraction as ge
    assert "INR crore" in ge._GUIDANCE_SYSTEM_RULES and "Never drop a word such as crore" in ge._GUIDANCE_SYSTEM_RULES
    assert not ge._one_thing({"target_value": 20.0, "unit": "percent"}, WAVEOPTIX, _row("We will grow 30% in FY27.", 30))
    assert ge._one_thing({"target_value": 20.0, "unit": "percent"}, "We will grow 20% in FY27.", _row("We will grow 30% in FY27.", 30))
