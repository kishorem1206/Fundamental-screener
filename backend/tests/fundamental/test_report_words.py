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


def test_a_high_pe_says_when_the_industry_table_reads_it_differently():
    """Indian Hotels, 62.7x: "GOOD" by hotel levels and "Very High Valuation" by the one level for all."""
    def text(pe, status):
        return next((r["description"] for r in risks_catalysts.risks({"pe_ratio": pe}, "Hotels", pe_status=status) if r["title"] == "Very High Valuation"), None)
    assert "for every company" in text(62.7, "GOOD") and "reads the same P/E as Good" in text(62.7, "GOOD")
    assert "every company" not in text(120.0, "POOR") and "every company" not in text(62.7, None)      # they agree, or there is no table
    assert text(40.0, "GOOD") is None
    assert "above 50x" in risks_catalysts.pe_table_note(62.7, "GOOD")
    assert risks_catalysts.pe_table_note(62.7, "POOR") is None and risks_catalysts.pe_table_note(40.0, "GOOD") is None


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


def test_analyst_questions_bare_remarks_and_changes_in_a_return_are_not_guidance():
    from app.fundamental.interpretation.guidance_sense import label_for, unit_for
    asks = "Understood, sir. One last question from my side. Will the fluorination plant take capex of 500 crores in the second half?"
    assert label_for("capex", asks, [500.0], "crores") is None                                       # Coromandel: the analyst's own words
    assert label_for("capex", "To get you as a first question, capex will be 500 crores in the second half. Is that clear?", [500.0], "crores") == "capex"
    assert label_for("other", "Another six, seven would be 18-, 20-year plus going forward.", []) is None
    impact = "The impact will be around 25 to 30 bps on our ROA next year."
    assert label_for("roa", impact, [25.0, 30.0], "bps") is None                                     # a change, not the return guided to
    cost = "Our cost of funds will increase by only around 15 to 20 basis points from here."
    assert unit_for(cost, [15.0, 20.0], "%") == "bps"                                                # Chola: printed as 15-20%
    assert unit_for("We expect a margin of 15% to 20% next year, up 50 bps.", [15.0, 20.0], "%") == "%"


def _said(**kw):
    from app.infrastructure.database.models import ManagementGuidance
    return ManagementGuidance(**{"metric": "other", "category": "Operating", "period": None, "statement": "", "unit": None, "status": "NEW", **kw})


def test_the_summary_of_a_call_gives_only_figures_somebody_stated(monkeypatch):
    from types import SimpleNamespace
    from app.fundamental.interpretation import concall_highlights_fallback as f
    monkeypatch.setattr(f, "_company_figures", lambda *_: {})
    monkeypatch.setattr(f, "_group", lambda *_: {"company": "", "group": {}})

    rows = [_said(metric="roa", target_low=5.2, target_high=5.8, unit="percent", period="FY27", statement="We guide for ROA of 5.2% to 5.8% in FY27."),
            _said(metric="roa", target_low=5.2, target_high=5.8, unit="percent", period="FY27", statement="We guide for ROA of 5.2% to 5.8% in FY27."),
            _said(metric="volume", statement="We expect our volume growth to stay good going forward."),
            _said(statement="Another six, seven would be 18-, 20-year plus.")]
    found = {"ManagementGuidance": rows, "ConcallTranscript": [SimpleNamespace(id="t")]}

    class Query:
        def __init__(self, model): self.rows = found.get(getattr(model, "__name__", ""), [])
        def __getattr__(self, _): return lambda *a, **k: self
        def all(self): return self.rows
        def first(self): return self.rows[0] if self.rows else None

    db = SimpleNamespace(query=lambda *m: Query(m[0]))
    bullets = [b for s in f.generate_highlights_fallback(db, "t") or [] if s["heading"] == "What management said, with a figure" for b in s["bullets"]]
    assert bullets == ["ROA: 5.2–5.8% (FY27); guidance."]
    # a copy stored before the correction is worked out again; the exchange's or a model's own text is left alone
    old = SimpleNamespace(source="GENERATED", transcript_id="t", sections=[{"heading": "Management Guidance", "bullets": ["Other guidance reiterated for the guided period."]}])
    assert "reiterated" not in str(f.sections_of(db, old))
    assert f.sections_of(db, SimpleNamespace(source="SCREENER", transcript_id="t", sections=["as it was"])) == ["as it was"]


@pytest.mark.parametrize("words, said", [("INR20,000 crores", "₹20,000 Cr"), ("Rs. 20,000 crore", "₹20,000 Cr"), ("20,000 stores", "20,000 stores"), ("20,000 bps", "20,000 bps"), ("USD20,000 million", "$20,000 million")])
def test_units_are_written_the_way_people_write_them(words, said):
    from app.fundamental.interpretation.said_amounts import read_amount, shown
    assert shown(read_amount(f"We expect {words} by FY28.", [20000.0])) == said


def test_only_what_looks_ahead_is_quoted_from_the_call():
    from app.fundamental.interpretation.guidance_sense import said_ahead
    assert said_ahead("ebitda_margin", "Okay. I'll take the easier question first. The TSGENCO arbitration is sub-judice.") is None      # Wabag
    assert said_ahead("other", "I think we look at longer term. The market share number gets impacted by two things.") is None           # HDFC AMC
    assert said_ahead("ebitda_margin", "See, I think that is not the right way to look at it. But we expect the EBITDA margin to stay in the corridor next year.") \
        == "But we expect the EBITDA margin to stay in the corridor next year."
    assert said_ahead("other", "The ESOP cost for the full year FY27 would be around INR79 crores.")
    assert said_ahead("outlook", "External Document © 2025 Infosys Limited 21 company overall, we are comfortable with the guidance of 20% to 22%.").startswith("company overall")
    assert said_ahead("outlook", "Sir, I have a question on your guidance for FY27") is None


def test_one_measure_under_two_names_is_one_measure():
    from app.reporting.research_more import _same_measure
    assert _same_measure("Available Seat-Km (ASK)", "ASK") and _same_measure("CASK ex-Fuel", "CASK ex fuel")
    assert not _same_measure("Order Inflow", "Order Backlog") and not _same_measure("", "ASK")


def test_a_call_that_names_no_quarter_is_about_the_one_just_ended():
    from app.ingestion.quarterly_operating_metrics_ingestion import _quarter_of_call
    assert _quarter_of_call({"an_dt": "28-Oct-2026 19:02:11"}) == "2026-09-30"       # Infosys
    assert _quarter_of_call({}) is None and _quarter_of_call({"an_dt": "soon"}) is None


def test_an_editors_note_in_screeners_text_is_not_printed():
    said = "1 R&D centre each in Singapore and the USA. {# {# https://www.bseindia.com/x/fe0e.pdf#page=28 #}\n\nDistribution Network"
    assert plain(said) == "1 R&D centre each in Singapore and the USA.\n\nDistribution Network"
    assert plain("Export: 12% {#\n\nCapex\nNew plant") == "Export: 12%\n\nCapex\nNew plant" and plain("Rank #1 {in India} #2") == "Rank #1 {in India} #2"
    assert plain("Lead 88% https://b.in/c.pdf#page=20 #}\nExport: 12% {#\n\nFacility:{# https://b.in/a.pdf#page=18 #}\nThe plant") == "Lead 88%\nExport: 12%\n\nFacility:\nThe plant"
    assert plain("Solutions[1] {#\nThe company is a provider") == "Solutions[1]\nThe company is a provider"
