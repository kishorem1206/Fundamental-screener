"""The commentary against the report's facts (reporting/facts.py, llm/claims.py, llm/narrative.py): the sentences that were printed wrong on
26 Dec 2026, and sentences made wrong on purpose. No model is called and no database is read."""
import copy

import pytest

from app.fundamental.pipeline import orchestrator as orch
from app.llm import claims, commentary, narrative
from app.reporting import facts as F

COMPANY = {"company_name": "Krishna Defence & Allied Industries Ltd.", "sector": "Capital Goods", "basic_industry": "Aerospace & Defense"}
METRICS = {
    "latest_fy": "FY2026", "revenue_cagr_3y": 57.0, "pat_cagr_3y": 98.0, "ebitda_margin": 21.63, "pat_margin": 16.73, "roce": 30.7, "roe": 25.4, "current_ratio": 3.99, "debt_to_equity": 0.032,
    "interest_coverage": 52.0, "fcf_to_pat": 160.98, "pe_ratio": 45.0, "ev_to_ebitda": 33.86, "pb_ratio": 10.2143,
    "revenue_series": {"FY2025": 1.90e9, "FY2026": 2.45e9}, "pat_series": {"FY2025": 2.2e8, "FY2026": 4.1e8}, "ebitda_series": {"FY2025": 3.1e8, "FY2026": 5.3e8}, "cfo_series": {"FY2025": -1.1e8, "FY2026": 8.6e8},
    "ebitda_margin_series": {"FY2025": 16.32, "FY2026": 21.63}, "pat_margin_series": {"FY2025": 11.58, "FY2026": 16.73}, "roce_series": {"FY2025": 24.0, "FY2026": 30.7}, "roe_series": {"FY2025": 18.49, "FY2026": 25.23},
    "curr_ratio_series": {"FY2025": 4.01, "FY2026": 3.99}}
SCORES = {"overall": 80.7, "growth": 97.2, "profitability": 89.6, "cash_flow": 90.0, "balance_sheet": 89.6, "efficiency": 69.5, "valuation": 28.9}
PEERS = {"sector_medians": {"pe_ratio": 81.78, "ev_to_ebitda": 54.18, "pb_ratio": 10.27, "roce": 18.75, "roe": 14.2, "ebitda_margin": 27.15, "pat_margin": 17.93}, "pe_benchmark": {"aggregate": 50.1467}, "company_ranks": {}}
QUARTER = {"quarter": "Q2 FY27", "sales": 75.0, "sales_year_ago": 48.0, "net_profit": 15.0, "net_profit_year_ago": 9.0}
CALL = [{"metric": "revenue_growth", "kind": "MANAGEMENT_EXPECTATION", "target": "about 30%", "target_value": 30.0, "period": None, "entity": None},
        {"metric": "revenue_growth", "kind": "MANAGEMENT_EXPECTATION", "target": "about 20%", "target_value": 20.0, "period": None, "entity": {"name": "Waveoptix", "relation": "associate company"}}]
RISKS = [{"title": "Low Order Book", "description": "Order book below 1.5 times a year's sales: less than 18 months of work in hand at that pace."}]


def build(**changes):
    given = {"metrics": METRICS, "scores": SCORES, "peers": PEERS, "risks": RISKS, "quarter": QUARTER, "borrowings": {"period": "FY2026", "prior": "FY2025", "now": 2.0, "before": 10.0},
             "balance": {"date": "2026-09-30", "borrowings": 5.83, "leases": 1.17, "cash": 10.09, "current_investments": 0.0, "net_debt": -4.26}, "call": CALL, **changes}
    m, s, p, r = (given.pop(k) for k in ("metrics", "scores", "peers", "risks"))
    return F.build(m, s, p, r, **given)


FACTS = build()
BY = {f.id: f for f in FACTS}


def why(sentence, facts=FACTS, scores=SCORES, **kw):
    return claims.check(sentence, facts, scores, names=[COMPANY["company_name"]], **kw)[0]


# ── the direction is worked out in code ──
def test_directions_on_the_underlying_values():
    assert [F.compare(*x) for x in ((1, 2), (2, 1), (2, 2), (None, 2), (2, None))] == [F.LOWER, F.HIGHER, F.EQUAL, F.UNAVAILABLE, F.UNAVAILABLE]
    assert F.compare(10.214, 10.211, 2) == F.SAME_AS_PRINTED and F.compare(10.2143, 10.27, 2) == F.LOWER


def test_the_saved_comparison_of_multiples():
    assert [BY[f"{k}.peers"].state for k in ("pe_ratio", "ev_to_ebitda", "pb_ratio")] == [F.LOWER] * 3
    assert BY["multiples.peers"].said == "All three displayed multiples are below their respective peer benchmarks."
    assert BY["pe_ratio.peers"].said == "P/E is 45.00x, below the peers' aggregate of 50.1x." and BY["pe_ratio.peers"].other_period == "peers' aggregate"
    assert BY["ev_to_ebitda.peers"].other_period == "peers' median"
    assert "fixed ranges, not against these peers" in BY["valuation.score"].said      # two facts, never read as one


def test_a_mixed_and_an_equal_comparison_are_named_one_by_one():
    mixed = {f.id: f for f in build(peers={**PEERS, "sector_medians": {**PEERS["sector_medians"], "ev_to_ebitda": 20.0, "pb_ratio": 10.2101}})}
    assert mixed["multiples.peers"].said == "P/E is below its peer benchmark; EV/EBITDA is above its peer benchmark; P/B is level with its peer benchmark."
    assert mixed["pb_ratio.peers"].state == F.SAME_AS_PRINTED and "the same at the decimals shown" in mixed["pb_ratio.peers"].said
    assert "multiples.peers" not in {f.id for f in build(peers={"sector_medians": {}, "pe_benchmark": {"aggregate": 50.0}})}


def test_borrowings_the_current_ratio_and_september_stay_apart():
    assert BY["borrowings.year"].said == "Borrowings fell to ₹2 Cr at the end of FY26 from ₹10 Cr at the end of FY25."
    assert BY["current_ratio.year"].said == "The current ratio fell to 3.99x at the end of FY26 from 4.01x at the end of FY25."
    assert BY["net_position.level"].said == "On 30 Sep 2026 cash of ₹10 Cr stood against borrowings of ₹6 Cr: net cash of ₹4 Cr; leases of ₹1 Cr are not counted as borrowings."


def test_a_missing_figure_gives_no_fact():
    few = build(metrics={}, peers=None, quarter=None, borrowings=None, balance=None, call=None, risks=[])
    assert {f.kind for f in few} <= {"SCORE"}
    assert not {f.measure for f in build(lender=True)} & F._NOT_OF_A_LENDER


def test_a_figure_printed_with_another_definition_is_not_told_as_a_trend():
    assert "roe.year" not in BY       # the page prints Screener's 25.4%, the calculated series ends at 25.23%


# ── the sentences that were printed ──
KRISHNA = ["Borrowings fell to a current ratio of 2.0 from 10.0 a year earlier, and net cash of ₹4 Cr supports liquidity.",
           "P/E is 45 versus peer aggregate 50.1, EV/EBITDA is 33.86 versus peer median 54.18, and P/B is 10.21 versus peer median 10.27, indicating higher valuation than peers.",
           "Management expects revenue growth of about 30% and also cites a 20% growth target for a standalone segment."]
SJS = ["SJS demonstrates strong growth, profitability, and balance sheet strength, making it an attractive investment despite a higher valuation.",
       "PE of 29 and EV/EBITDA of 23 suggest a premium valuation relative to peers, but the strong fundamentals may justify it."]
ENRIN = ["Current PE of 59.4 and EV/EBITDA of 38.7 are far above peer averages, implying the stock is overvalued relative to fundamentals.",
         "The company operates in a capital‑goods niche with a solid moat, benefiting from high entry barriers and a diversified product portfolio."]


def _against(pe, ev, pb, peers):
    m = {**METRICS, "pe_ratio": pe, "ev_to_ebitda": ev, "pb_ratio": pb}
    return build(metrics=m, peers={"sector_medians": dict(zip(("pe_ratio", "ev_to_ebitda", "pb_ratio"), peers)), "company_ranks": {}})


@pytest.mark.parametrize("sentence", KRISHNA)
def test_krishna_defence_sentences_fall(sentence):
    assert why(sentence)


@pytest.mark.parametrize("sentence,facts", [(s, _against(29.21, 23.09, 7.24, (55.5, 32.65, 7.56))) for s in SJS] + [(s, _against(59.39, 38.71, 18.23, (64.1, 58.22, 18.97))) for s in ENRIN])
def test_sjs_and_siemens_energy_sentences_fall(sentence, facts):
    assert why(sentence, facts)
    assert {f.id: f for f in facts}["multiples.peers"].state == F.LOWER       # both said the opposite


def test_the_direction_itself_is_the_reason():
    assert "lower" in why("EV/EBITDA is higher than the peers' median.")
    assert "lower" in why("The multiples are at a premium to peers.")
    assert why("The multiples are at a discount to peers.") is None


# ── made wrong on purpose ──
@pytest.mark.parametrize("sentence", [
    "Borrowings fell to a current ratio of 2.0 from 10.0.",                         # no rupee sign anywhere
    "Borrowings fell to a current ratio of 3.99 from 4.01.",                        # the figures are right, the subject is not
    "EBITDA margin is 30.7% and ROCE is 21.6%.",                                    # both valid, swapped
    "Sales were ₹41 Cr and net profit was ₹245 Cr in FY26.",
    "P/E of 33.86x is below the peers' median of 54.18x.",                          # EV/EBITDA's two figures
    "P/E is 50.1 versus peer aggregate 45.",                                        # the two sides swapped
    "Net profit fell to ₹22 Cr from ₹41 Cr.", "Net profit rose to ₹22 Cr from ₹41 Cr.",
    "Sales rose 57% in FY26.",                                                      # a three-year rate
    "Sales rose 28.9% in Q2 FY27.", "Sales rose 56.3% in FY26.",                    # another period's
    "Sales rose 28.9% on the previous quarter.",
    "Cash from operations was ₹86 Cr, against ₹11 Cr in FY25.",                     # it was −₹11 Cr
    "Borrowings were ₹245 Cr.", "Borrowings were 2% in FY26.", "Sales were ₹245 lakh in FY27.",
    "Sales did not rise.", "Sales never rose.", "The multiples are not below the peers' benchmarks.",
    "Margins are above the peers' median.", "Margins and returns are above the peers' median.",     # mixed: margins are not
    "Net profit rose because sales rose.", "Sales rose, driven by the margin.", "Sales will rise.", "Sales continue to rise.",
    "The shares are cheap.", "The company is a compelling buy.", "The company has a wide moat.", "Sales doubled.",
    "Revenue growth was 30%.", "Management spoke of 20% revenue growth.",           # Waveoptix's figure
    "Weak cash generation.", "Strong order book.", "High multiples.", "ROE rose."])
def test_a_wrong_sentence_made_of_right_figures_falls(sentence):
    assert why(sentence)


@pytest.mark.parametrize("sentence", [
    "Sales rose 28.9% to ₹245 Cr in FY26 from ₹190 Cr in FY25.", "Revenue climbed 28.9% in FY26.", "Net profit rose 66.7% to ₹15 Cr in Q2 FY27.", "Sales grew 57% a year over three years.",
    "P/E is 45, lower than the peers' aggregate of 50.1.", "The multiples are not above the peers' benchmarks.", "The EBITDA margin is below the peers' median while ROCE is above it.",
    "Borrowings fell to ₹2 Cr from ₹10 Cr in FY25.", "The current ratio fell to 3.99x from 4.01x.", "Free cash flow was 161% of net profit in FY26.", "Margins improved while borrowings fell.",
    "Strong sales growth", "Management spoke of about 20% revenue growth for Waveoptix.", "Order book remains low relative to sales"])
def test_a_right_sentence_stands(sentence):
    assert why(sentence) is None


def test_every_approved_sentence_passes_the_check_it_replaces():
    """The facts' own sentences with a figure are true by the same rules a model's sentence is held to."""
    for f in FACTS:
        if f.kind in ("YEAR", "QUARTER", "PEERS") and f.id != "fcf_to_pat.peers":
            assert why(f.said) is None, f.said


# ── putting the commentary together ──
class Model:
    _model, _second_model, last_model, last_token_count = "small", "large", "small", 900

    def __init__(self, *answers):
        self.answers, self.asked = list(answers), []

    def chat_json(self, system, user, **kw):
        self.asked.append((system, user, kw))
        a = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(a, Exception):
            raise a
        return copy.deepcopy(a)


GOOD = {"choose": {"growth_outlook": ["sales.year", "net_profit.year"], "bull_case": ["roce.peers"], "bear_case": ["ebitda_margin.peers"]},
        "reading": {"growth_outlook": "Sales and net profit both rose.", "business_quality_assessment": "Margins are above the peers' median."}}


@pytest.fixture(autouse=True)
def _no_wait(monkeypatch):
    monkeypatch.setattr(commentary, "_sleep", lambda s: None)


def test_the_model_chooses_and_the_app_writes():
    model = Model(GOOD)
    out = orch.choose_statements(COMPANY, SCORES, FACTS, client=model)
    assert out["growth_outlook"] == f"{BY['sales.year'].said} {BY['net_profit.year'].said}" and out["origin"]["growth_outlook"] == "CHOSEN"
    assert out["bull_case"] == [BY["roce.peers"].brief] and out["bear_case"] == [BY["ebitda_margin.peers"].brief]
    assert out["readings"] == {"growth_outlook": "Sales and net profit both rose."}      # the other reading is false
    assert out["valuation_commentary"].count("below the peers'") == 3 and out["origin"]["valuation_commentary"] == "RULE"
    assert out["_model"] == "small" and model.asked[0][2]["allow_local"] is False       # never the small local model
    lost = [a for a in out["_audit"] if a["result"] == "REJECTED"]
    assert [a["field"] for a in lost] == ["business_quality_assessment"] and "EBITDA margin" in lost[0]["reason"] and lost[0]["facts"]


def test_an_id_that_is_not_the_parts_own_is_refused():
    out = narrative.assemble({"choose": {"bull_case": ["ebitda_margin.peers", "made.up"], "bear_case": ["roce.peers"]}}, FACTS, SCORES)
    assert out["origin"]["bull_case"] == out["origin"]["bear_case"] == "RULE"
    assert {a["text"] for a in out["_audit"] if a["result"] == "REJECTED"} == {"ebitda_margin.peers", "made.up", "roce.peers"}


def test_no_answer_leaves_the_rules_choice_and_says_so():
    out = orch.choose_statements(COMPANY, SCORES, FACTS, client=Model(TimeoutError("slow")))
    assert out["note"].startswith("No AI commentary for this run: the model did not answer in time") and out["status"]["code"] == "TIMEOUT" and out["model"] is None
    assert set(out["origin"].values()) == {"RULE"} and out["executive_summary"] and out["valuation_commentary"]


SAVED = {"rating": "STRONG", "balance_sheet_assessment": KRISHNA[0], "valuation_commentary": KRISHNA[1], "management_execution": KRISHNA[2], "competitive_position": "It leads its market.",
         "growth_outlook": "Sales rose 28.9% in FY26. Sales will double.", "bull_case": ["Margins expand further", "bear_case", "Strong sales growth"], "bear_case": [], "key_risks": [], "key_catalysts": [], "investment_thesis": [], "monitoring_points": ["ROCE trend"],
         "_checks": [{"check": "direction", "note": "x", "removed": [{"text": "SECRET", "computed": "y"}]}], "model": "openai/gpt-oss-120b"}


def test_a_saved_commentary_keeps_what_holds_and_gets_facts_for_the_rest():
    out = narrative.hold(SAVED, FACTS, SCORES, narrative.company_of(COMPANY))
    assert out["balance_sheet_assessment"].startswith(BY["borrowings.year"].said) and out["origin"]["balance_sheet_assessment"] == "RULE"
    assert "All three displayed multiples are below" in out["valuation_commentary"]
    assert out["growth_outlook"] == "Sales rose 28.9% in FY26." and out["origin"]["growth_outlook"] == "MODEL"
    assert out["bull_case"] == ["Strong sales growth"] and "competitive_position" not in out
    assert "Waveoptix, an associate company" in out["management_execution"] and "segment" not in out["management_execution"]


def test_what_was_taken_out_does_not_reach_the_reader():
    held = narrative.hold(SAVED, FACTS, SCORES, narrative.company_of(COMPANY))
    said = str(narrative.for_reader(held))
    assert not any(x in said for x in ("_audit", "_checks", "SECRET", "2.0 from 10.0", "higher valuation", "will double"))
    assert narrative.for_reader(held)["left_out"] >= 5
    assert any(a["result"] == "REJECTED" and a["reason"] for a in held["_audit"])


def test_only_the_sentences_whose_fact_changed_are_written_again():
    out = narrative.assemble(GOOD, FACTS, SCORES)
    assert narrative.hold(out, FACTS, SCORES) is out        # same evidence, same rules: nothing is done
    later = build(quarter={**QUARTER, "sales": 40.0}, borrowings={"period": "FY2026", "prior": "FY2025", "now": 12.0, "before": 10.0})
    new = narrative.hold(out, later, SCORES)
    assert "Borrowings rose to ₹12 Cr" in new["balance_sheet_assessment"] and new["growth_outlook"] == out["growth_outlook"]
    assert new["readings"] == {}        # sales fell in the latest quarter, so "both rose" is no longer the whole of it
    assert new["evidence"] != out["evidence"] and new["origin"]["growth_outlook"] == "CHOSEN"


def test_a_reading_that_no_longer_holds_goes():
    out = narrative.assemble(GOOD, FACTS, SCORES)
    worse = copy.deepcopy(METRICS)
    worse["pat_series"] = {"FY2025": 4.1e8, "FY2026": 2.2e8}
    assert narrative.hold(out, build(metrics=worse), SCORES)["readings"] == {}


def test_the_prompt_gives_statements_and_no_loose_figures():
    system, user = narrative.prompt(narrative.company_of(COMPANY), FACTS, SCORES)
    assert BY["sales.year"].said in user and "sales.year [+]" in user and "pe_ratio.peers [0]" in user
    assert "No digits" in user and len(user) < 9000


@pytest.mark.parametrize("sentence", ["ROCE rose above the peers' median.", "The EBITDA margin fell below the peers' median.", "Interest cover climbed well above the peers' median."])
def test_a_crossing_of_the_peers_is_not_read_into_a_rise_and_a_place(sentence):
    assert "other side" in why(sentence)
    assert why("ROCE rose, and is above the peers' median.") is None


@pytest.mark.parametrize("reading, stands", [("Sales rose and grew.", False), ("Free cash flow rose, and free cash flow was high.", False), ("sales and net profit rose", True), ("Sales rose, and quarterly sales rose.", True)])
def test_a_reading_that_repeats_itself_is_left_out(reading, stands):
    part = "cash_flow_assessment" if "cash" in reading else "growth_outlook"
    out = narrative.assemble({"choose": {}, "reading": {part: reading}}, FACTS, SCORES, narrative.company_of(COMPANY))
    assert (part in out["readings"]) is stands and (not stands or out["readings"][part][0].isupper())


# ── the run hands the facts over on both paths ──
def _run(monkeypatch, primary, answer):
    from app.llm import client as llm

    monkeypatch.setattr(llm.config, "llm_primary", primary)
    monkeypatch.setattr(commentary, "ask", lambda *a: (answer, [], "free-model", [{"model": "free-model", "code": "OK", "detail": None, "seconds": 0.1}], 900))
    monkeypatch.setattr(orch, "_ai_analysis_with_claude", lambda *a: dict(answer))
    return orch._run_ai_analysis(COMPANY, METRICS, SCORES, {"sector_name": "Capital Goods"}, PEERS, RISKS, [], report_facts=FACTS)


def test_a_run_on_the_free_models_chooses_statements(monkeypatch):
    out = _run(monkeypatch, "groq", {"choose": {"balance_sheet_assessment": ["borrowings.year"]}, "reading": {}})
    assert out["balance_sheet_assessment"] == BY["borrowings.year"].said and out["prompt_version"] == narrative.PROMPT_VERSION and out["_model"] == "free-model"


def test_free_text_is_held_to_the_facts_as_well(monkeypatch):
    out = _run(monkeypatch, "claude", {"rating": "GOOD", "balance_sheet_assessment": "Borrowings fell to a current ratio of 2.0 from 10.0.", "key_risks": [], "bull_case": []})
    assert "current ratio of 2.0" not in str({k: v for k, v in out.items() if not k.startswith("_")}) and out["balance_sheet_assessment"].startswith("Borrowings fell to ₹2 Cr")
    assert out["origin"]["balance_sheet_assessment"] == "RULE" and out["status"]["code"] == "ALL_CLAIMS_REJECTED" and out["note"] and "unavailable" not in out
