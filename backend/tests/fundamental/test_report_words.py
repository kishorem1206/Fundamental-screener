"""Words in the report that must be borne out by the figures: guidance labels, measures quoted from filings, risks and catalysts,
plain text (23 Dec 2026)."""
from datetime import date

import pytest

from app.fundamental.bie import kpis
from app.fundamental.calculations.plain_text import plain
from app.fundamental.interpretation.guidance_sense import excerpt, label_for
from app.fundamental.pipeline import risks_catalysts
from app.fundamental.pipeline.orchestrator import _comparable

CREDIT_COST = "For the first half, the credit cost run rate is 3%. So in the second half, even if it inches up, still for the full year, we should be within 4% and the NIMs hold."


# ── guidance ─────────────────────────────────────────────────────────────────
def test_the_label_is_the_measure_named_beside_the_figure():
    assert label_for("cost_to_income", CREDIT_COST.replace("3%. So", "3%, so credit cost"), [4.0], "percent") != "cost_to_income"
    assert label_for("cost_to_income", "Our C/I ratio should stay at 29% to 30%.", [29.0, 30.0], "percent") == "cost_to_income"
    assert label_for("other", "We raised our guidance for FY27, ROA of 5.2% to 5.8%.", [5.2, 5.8], "percent") == "roa"
    assert label_for("casa_ratio", "I think 60% of the growth came from the new factory.", [60.0], "%") == "other"


@pytest.mark.parametrize("statement", ["Let's wait for the quarter to close because things are so volatile, demand will be known then.",
                                       "Demand was good across the country in the last quarter.", "It is very difficult to say where demand will go."])
def test_a_remark_that_says_nothing_about_the_future_is_not_guidance(statement):
    assert label_for("demand", statement, [], None) is None


def test_the_sentence_with_the_figure_is_the_one_shown():
    assert excerpt("Thank you all. We had a good half. We expect capex of 1,500 crores this year. Happy to answer.", [1500.0]) == "We expect capex of 1,500 crores this year."


# ── measures quoted from filings ─────────────────────────────────────────────
def measures(group: str) -> tuple:
    return next(m for name, _, m in kpis.GROUPS if name == group)


def read(group: str, text: str) -> dict:
    return {h["key"]: h for h in kpis.read_measures([text], measures(group) if group != "General" else kpis.GENERAL, "", date(2026, 10, 28))}


def test_a_group_row_is_read_with_the_year_before_and_not_one_countrys():
    page = ("o Netherlands revenues were 1,395 million. Liquid steel production was 1.52 mn tons and deliveries were 1.30 mn tons.\n"
            "India1 Consolidated\n2QFY27 1QFY27 2QFY26 2QFY27 1QFY27 2QFY26\nDeliveries (mn ton) 5.98 5.17 5.55 7.92 7.27 7.91\n"
            "2QFY27 1QFY27 2QFY26\nProduction (mn tons)1\n8.07 7.69 7.73\nDeliveries (mn tons) 7.92 7.27 7.91\n")
    got = read("Steel", page)
    assert (got["deliveries"]["value"], got["deliveries"]["year_before"]) == (7.92, 7.91)
    assert (got["production"]["value"], got["production"]["year_before"]) == (8.07, 7.73) and got["production"]["period_kind"] == "quarter"


def test_a_part_a_target_or_a_rupee_table_is_not_the_companys_figure():
    assert "capacity" not in read("Cement", "The company commissioned a new cement mill, raising capacity by 3.0 million tonnes at Ras Al Khaimah.")
    assert read("Stores", "Star operates 87 stores. We now operate a portfolio of over 1300 large-box fashion stores.")["stores"]["value"] == 1300
    assert "units_sold" not in read("Vehicles", "Total 19,581.61 15,100.20\n")
    assert "deliveries" not in read("Steel", "On volume targets: deliveries will reach 27 million tons by FY2030.")


def test_wording_of_vehicles_lenders_insurers_refiners_and_coal():
    assert read("Vehicles", "The overall two and three-wheeler sales grew by 27% at 1.9 Million units")["volume_growth"]["value"] == 27
    lender = read("Non-bank lenders", "Robust capital position with a CRAR of 26.9%\nNIM % 15.1%")
    assert lender["capital_ratio"]["value"] == 26.9 and lender["interest_margin"]["value"] == 15.1
    life = read("Life insurance", "VoNB Margin stands at 27.9%\n13th month persistency 87.6% 87.1%\nSolvency ratio of 1.97 as on")
    assert (life["new_business_margin"]["value"], life["persistency_13m"]["value"], life["solvency"]["value"]) == (27.9, 87.6, 1.97)
    assert read("Refining", "GRM (BPCL)# US $/bbl 32.53 10.78 36.90")["refining_margin"]["value"] == 32.53
    coal = read("Coal", "Coal Production (MT)\n321.00\nH1 26-27\nH1 25-26: 329.14\n")["production"]
    assert (coal["value"], coal["year_before"], coal["period_kind"]) == (321.0, 329.14, "half year")


def test_the_period_right_after_the_figure_counts_more_than_the_sentence_before():
    page = "announced its results for the first half of FY27 and the second quarter of FY27. The Company has recorded booking value of Rs. 10,199.57 crores for H1FY27"
    assert read("Real estate", page)["sales_bookings"]["period_kind"] == "half year"


# ── risks, catalysts, peers ──────────────────────────────────────────────────
def test_lenders_are_not_given_industrial_risks():
    metrics = {"debt_to_equity": 6.5, "interest_coverage": 1.4, "roce": 7.0, "fcf_latest": -8.5e10}
    assert not risks_catalysts.risks(metrics, "Housing Finance")
    assert {"High Debt-to-Equity", "Weak Interest Coverage"} <= {r["title"] for r in risks_catalysts.risks(metrics, "Capital Goods")}


def test_profit_above_profit_before_tax_is_said():
    """NTPC FY26: ₹27,546 Cr after tax on ₹24,669 Cr before it."""
    stmts = {"years": ["2025-03-31", "2026-03-31"], "rows": {"2025-03-31": {}, "2026-03-31": {"pbt": 24669.0, "net_profit": 27546.0}}}
    (r,) = [x for x in risks_catalysts.risks({}, "Power", None, stmts) if "Tax Credit" in x["title"]]
    assert "₹2,877 Cr" in r["description"]


def test_multiples_of_a_loss_or_of_lost_equity_are_not_low_multiples():
    assert _comparable("pb_ratio", -0.02) is None and _comparable("debt_to_equity", -0.76) is None and _comparable("ev_to_ebitda", 0) is None
    assert _comparable("revenue_cagr_3y", 3442.0) is None and _comparable("debt_to_equity", 0) == 0 and _comparable("roce", -4.0) == -4.0


def test_markup_is_taken_out_of_text():
    assert plain("Two-wheeler loan - **0.1% **\n&#8377;5&nbsp;Cr &amp; more <b>now</b>") == "Two-wheeler loan - 0.1%\n₹5 Cr & more now"
    assert plain(None) is None


def test_a_lender_is_not_read_as_an_industrial_company():
    from app.llm.ai_schema import check_facts
    # LIC Housing: the model wrote non-breaking hyphens, which no check matched
    text = "Loans grew 5.7%. The balance sheet is weak due to a debt‑to‑equity of 6.5x. Interest coverage is only 1.36x."
    assert check_facts({"executive_summary": text}, {"financial_company": True})["executive_summary"] == "Loans grew 5.7%."
    assert check_facts({"executive_summary": text}, {"financial_company": False})["executive_summary"] == text


def test_a_claim_about_the_median_is_read_with_the_multiple_named_before_it():
    from app.llm.ai_schema import check_facts
    facts = {"pe": 42.7, "pe_peers": 60.7, "pe_median": 51.6}
    wrong, right = "The P/E of 42.7 is below the peer aggregate of 60.7 but above the median.", "The P/E is below peers, but margins are above the median."
    assert not check_facts({"executive_summary": wrong}, facts)["executive_summary"]
    assert check_facts({"executive_summary": right}, facts)["executive_summary"] == right


def test_guidance_without_a_figure_names_its_subject_and_looks_ahead_in_one_sentence():
    from app.fundamental.interpretation.guidance_sense import label_for
    assert label_for("revenue_growth", "Yes, I will finish one year next month.", []) is None      # Britannia, read as growth guidance
    assert label_for("revenue", "I will go through the deck, post that we can engage in the Q&A session.", []) is None
    assert label_for("pricing", "Tamil Nadu is a large state for biscuits. We will see how it goes from here onwards.", []) is None
    assert label_for("volume", "We still are quite confident that our volume growth story is moving well.", []) == "volume"


def test_a_short_term_rating_read_aloud_is_not_a_long_term_one():
    from app.fundamental.risk.rating_text import parse, spoken_short
    letter = 'ICRA Limited has re-affirmed its "[ICRA]A1+" (Reaffirmed) [pronounced "ICRA A one plus (Reaffirmed)"] rating to the Commercial Paper Programme'
    got = parse(letter)
    assert got.get("rating") is None and got["short_term"] == "A1+"          # Godrej Industries was shown as "A / A1+"
    assert spoken_short("A", letter)
    assert not spoken_short("AA+", "[ICRA]AA+ (Stable) (pronounced ICRA double A plus)")


def test_a_stock_movement_netted_off_material_cost_gives_no_gross_margin():
    from app.fundamental.calculations.screener_statements import rebase
    years = ["2024-03-31", "2025-03-31", "2026-03-31"]
    def stmts(costs):
        return {"years": years, "basis": "CONSOLIDATED", "balance_date": years[-1], "rows": {y: {"sales": 1000.0, "material_cost": c, "ebitda": 100.0} for y, c in zip(years, costs)}}
    assert not rebase({}, stmts([300, 60, -250]))["income"]["gross_profit"]      # Godrej Industries: 94% one year, nothing the next
    assert rebase({}, stmts([300, 310, 320]))["income"]["gross_profit"]


def test_words_inside_words_and_questions_are_not_guidance():
    from app.fundamental.interpretation.guidance_sense import asked, label_for
    # "unit" stands inside "opportunities": IndiGo's line on premium products was printed as volume guidance
    assert label_for("volume", "So going forward, we see opportunities to grow revenue contribution of the premium products.", []) is None
    assert label_for("volume", "Going forward we expect to sell more units in the second half.", []) == "volume"
    assert asked("Jinesh Joshi: Sir, I have a question which does not necessarily pertain to this quarter, but on the ASK guidance of 300 billion")
    assert not asked("Now given our 1H performance, perhaps we may end the year with an ASKM of about 178 to 180 billion.")
