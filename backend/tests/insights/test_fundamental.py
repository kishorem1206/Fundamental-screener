"""The Full analysis tabs: each class at its limit, lenders never judged by an industrial company's tests, and a missing figure never read as a good sign."""
import re
from datetime import date, datetime, timedelta
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.fundamental import explain
from app.insights import registry_fa, settings
from app.insights import render as say
from app.insights.contract import Reading, Source
from app.insights.registry import RULES, problems
from app.insights.rules import fundamental as f
from app.insights.rules import industry, shared

CFG = settings.defaults()


def told(x) -> str:
    return say.fill(RULES[x.rule].say[x.cls], x, {"instrument": "ACME", "window": ""})


def run(rule, *a, **kw) -> Reading:
    r = Reading()
    rule(r, *a, **kw)
    assert not [t for t in map(told, r.findings) if re.search(r"\{|\bNone\b(?! of)|\bnan\b", t)]
    return r


classes = lambda r: [x.cls for x in r.findings]  # noqa: E731


def test_every_rule_is_complete_and_gives_advice_to_no_one():
    assert [p for r in registry_fa.RULES for p in problems(r)] == []
    for r in registry_fa.RULES:
        for text in r.say.values():
            assert not [w for w in ("buy ", "sell ", "bullish", "bearish", "support", "resistance", "expect", "because of", "due to") if w in text.lower()], (r.id, text)


def test_every_page_names_rules_that_exist():
    for page, rules in registry_fa.PAGES.items():
        assert all(f"FA_{k}_001" in RULES for k in rules.split()), page


# ── growth, margins, returns ──────────────────────────────────────────────────

YEARS = {"2023-03-31": 80.0, "2024-03-31": 90.0, "2025-03-31": 100.0}


@pytest.mark.parametrize("last,yearly,wanted", [(110, 5, "FASTER"), (110, 5.1, "STEADY"), (110, 15, "SLOWER"), (110, 14.9, "STEADY"), (90, 8, "FELL_LAST"), (90, -4, "SHRINKING"), (110, -4, "GREW_LAST")])
def test_growth_against_its_three_year_rate(last, yearly, wanted):
    assert classes(run(f.revenue_growth, YEARS | {"2026-03-31": last}, yearly, False, CFG)) == [wanted]


def test_growth_needs_two_years_that_follow_each_other_and_a_rate():
    assert run(f.revenue_growth, {"FY2026": 100}, 5, False, CFG).gaps[0].missing
    assert run(f.revenue_growth, {"FY2025": 0, "FY2026": 100}, 5, False, CFG).findings == []
    assert "not stored" in run(f.revenue_growth, {"FY2024": 90, "FY2026": 100}, 5, False, CFG).gaps[0].reason
    assert "a year is missing" in run(f.revenue_growth, {"FY2023": 80, "FY2025": 90, "FY2026": 100}, None, False, CFG).gaps[0].reason
    one = run(f.revenue_growth, {"FY2025": 80, "FY2026": 100}, None, True, CFG).findings[0]
    assert one.cls == "ONE_YEAR" and "Income changed by +25.0%" in told(one)


def test_growth_is_worked_out_from_the_years_and_names_what_the_page_shows_instead():
    """Vadilal Enterprises: its stored analysis says 16.8% a year where its years give 9.4%. HDFC Bank: two counts of income."""
    x = run(f.revenue_growth, {"2023-03-31": 930.0, "2024-03-31": 999.0, "2025-03-31": 1119.0, "2026-03-31": 1217.0}, None, False, CFG, {"FY2026": 1213.0}, 16.75).findings[0]
    assert x.values["rate"] == "9.4%" and [(e.label, e.value) for e in x.evidence][-1] == ("The rate on this page", "+16.8%") and x.evidence[0].value == "₹930 Cr"
    x = run(f.revenue_growth, YEARS | {"2026-03-31": 110.0}, 11.0, True, CFG, {"FY2026": 70.0}, 11.0).findings[0]
    assert [(e.label, e.value) for e in x.evidence if "page" in e.label] == [("FY2026 on this page", "₹70 Cr")]


@pytest.mark.parametrize("profit,wanted", [(10.9, "SAME"), (11, "FASTER"), (9, "SLOWER"), (9.1, "SAME")])
def test_profit_against_revenue(profit, wanted):
    assert classes(run(f.profit_vs_revenue, YEARS, YEARS, (10, profit), False, CFG)) == [wanted]


def test_profit_and_revenue_rates_come_from_the_same_years():
    x = run(f.profit_vs_revenue, YEARS, {k: v * 2 for k, v in YEARS.items()}, (10, None), False, CFG).findings[0]
    assert x.cls == "SAME" and x.values == {"profit": "+11.8%", "revenue": "+11.8%", "span": "2 years"}
    for profit in ({}, YEARS | {"2023-03-31": -5.0}, {"2025-03-31": 90.0, "2024-03-31": 80.0}):
        assert run(f.profit_vs_revenue, YEARS, profit, (10, None), False, CFG).gaps[0].missing


def test_a_low_roce_is_not_called_close_when_it_is_a_third_lower():
    years = {"FY2022": 8, "FY2023": 8, "FY2024": 8, "FY2025": 8, "FY2026": 8}
    assert classes(run(f.returns, 5.2, years, False, CFG)) == ["BELOW"] and classes(run(f.returns, 6.1, years, False, CFG)) == ["NEAR"]
    high = {k: 40 for k in years}
    assert classes(run(f.returns, 42.9, high, False, CFG)) == ["NEAR"] and classes(run(f.returns, 43, high, False, CFG)) == ["ABOVE"]
    assert run(f.returns, 8, {"FY2025": 8, "FY2026": 8, "FY2024": 8}, False, CFG).gaps[0].missing


# ── cash ──────────────────────────────────────────────────────────────────────

def cash(share, summed=None, n=3, profit=100):
    return {"period": "2026-03-31", "conversion": {"latest": {"ratio_pct": share}, "prior_ratio_pct": None, "cumulative_3y": {"cumulative_cfo_to_pat_pct": summed, "periods_used": n, "cumulative_pat": 300e7, "cumulative_cfo": 200e7}},
            "reconciliation": {"cfo_bridge": {"operating_profit": profit}}}


@pytest.mark.parametrize("share,wanted", [(49.9, "WEAK"), (50, "ADEQUATE"), (89.9, "ADEQUATE"), (90, "STRONG")])
def test_cash_from_profit(share, wanted):
    assert classes(run(f.cash_conversion, cash(share, 60), False)) == [wanted] and classes(run(f.cash_conversion, cash(share), False)) == [wanted + "_ONLY"]


def test_two_times_profit_is_not_printed_as_a_share():
    assert "5.3 times net profit" in told(run(f.cash_conversion, cash(100, 530), False).findings[0]) and "60.0% of net profit" in told(run(f.cash_conversion, cash(100, 60), False).findings[0])


def test_no_share_of_a_loss():
    r = run(f.cash_conversion, cash(80, profit=-5), False)
    assert r.findings == [] and "no profit" in r.gaps[0].reason


@pytest.mark.parametrize("up,wanted", [(0, "NONE"), (3, "SOME"), (5, "ALL")])
def test_years_with_free_cash(up, wanted):
    assert classes(run(f.free_cash, {"period": "2026-03-31", "free_cash_flow": {"quality": {"periods_available": 5, "positive_periods": up}}}, False)) == [wanted]


# ── debt ──────────────────────────────────────────────────────────────────────

def sheet(ratio, owed=100e7, equity=100e7, **d):
    return {"period": "2026-09-30", "derived_metrics": {"debt_to_equity": ratio, "total_equity": equity, "net_debt": 50e7} | d, "liabilities": {"borrowings": owed}}


@pytest.mark.parametrize("ratio,limits,wanted", [(0.75, [], "WITHIN"), (0.76, [], "ABOVE"), (3.0, [], "ABOVE"), (3.01, [], "FAR_ABOVE"), (1.5, [1.5], "WITHIN_ITS_OWN"), (0.7, [1.5], "WITHIN"), (1.6, [1.5], "ABOVE"), (3.5, [1.5], "FAR_ABOVE"), (3.5, [2, 4], "ABOVE")])
def test_debt_at_each_limit(ratio, limits, wanted):
    assert classes(run(f.leverage, sheet(ratio), limits, None, False)) == [wanted]


def test_a_limit_is_named_after_the_rule_it_comes_from():
    say_ = lambda ratio, limits: told(run(f.leverage, sheet(ratio), limits, None, False).findings[0])  # noqa: E731
    assert "this industry’s limit of 1.5" in say_(1.6, [1.5]) and "general limit of 3" in say_(3.5, [1.5]) and "this industry’s limit of 4" in say_(4.5, [2, 4])


def test_no_debt_net_cash_negative_equity_and_a_finance_arm():
    assert classes(run(f.leverage, sheet(0, owed=0), [], None, False)) == ["NO_DEBT"] and classes(run(f.leverage, sheet(2, net_cash_position=True), [], None, False)) == ["NET_CASH"]
    assert classes(run(f.leverage, sheet(None, equity=-5e7), [], None, False)) == ["NEGATIVE_EQUITY"]
    assert classes(run(f.leverage, sheet(2), [], "The group lends.", False)) == ["ABOVE", "FINANCE_ARM"] and classes(run(f.leverage, sheet(0.5), [], "The group lends.", False)) == ["WITHIN"]
    assert run(f.leverage, {}, [], None, False).gaps[0].missing


@pytest.mark.parametrize("cover,wanted", [(-0.1, "LOSS"), (0.99, "UNDER_ONE"), (1, "UNDER_TWO"), (1.99, "UNDER_TWO"), (2, "COVERED")])
def test_interest_cover(cover, wanted):
    assert classes(run(f.interest_cover, cover, 100, False)) == [wanted]


def test_no_interest_is_no_reading_and_no_debt_is_no_gap():
    assert run(f.interest_cover, None, 100, False).gaps[0].missing and not run(f.interest_cover, None, 0, False).gaps[0].missing


def cycle(a, b, **parts):
    return {"working_capital": {"ccc_series": {"FY2025": a, "2026-03-31": b}} | {k: {"FY2025": v[0], "FY2026": v[1]} for k, v in parts.items()}}


def test_the_cash_cycle_and_what_moved_it():
    r = run(f.working_capital, cycle(60, 80, dso_series=(50, 52), dio_series=(40, 60), dpo_series=(30, 32)), False, CFG)
    assert classes(r) == ["LONGER"] and "Inventory days moved most" in told(r.findings[0])
    assert classes(run(f.working_capital, cycle(80, 60, dso_series=(50, 52), dio_series=(60, 40), dpo_series=(30, 32)), False, CFG)) == ["SHORTER"]
    assert classes(run(f.working_capital, cycle(60, 62.9), False, CFG)) == ["SAME"]
    assert "different sources" in run(f.working_capital, cycle(60, 80, dso_series=(50, 51)), False, CFG).gaps[0].reason


def test_inventory_that_screener_does_not_count_is_named():
    r = run(f.working_capital, cycle(45, 48, dso_series=(67, 71), dio_series=(37, 37), dpo_series=(22, 23)), False, CFG)
    assert [x.value for x in r.findings[0].evidence if x.label.startswith("Left out")] == ["inventory"]
    whole = run(f.working_capital, cycle(82, 85, dso_series=(67, 71), dio_series=(37, 37), dpo_series=(22, 23)), False, CFG)
    assert not [x for x in whole.findings[0].evidence if x.label.startswith("Left out")]


def flag(name, status="NOT_TRIGGERED", confidence="HIGH", evidence=()):
    return {"flag_id": name, "status": status, "confidence": confidence, "evidence": list(evidence), "severity": "AMBER", "metric": name}


def test_a_check_that_cannot_speak_is_never_counted_as_passed():
    r = run(f.balance_flags, {"risk_flags": [flag("ACCOUNTING_IMBALANCE"), flag("CONTINGENT_LIABILITY_RISK"), flag("RELATED_PARTY_EXPOSURE", "SOURCE_REQUIRED")]}, False)
    assert classes(r) == ["NONE", "NOT_TESTED"] and "1 check could be made" in told(r.findings[0]) and "contingent liabilities and loans to related parties" in told(r.findings[1])


def test_debt_alone_is_told_by_the_rule_on_debt():
    r = run(f.balance_flags, {"risk_flags": [flag("ACCOUNTING_IMBALANCE"), flag("HIGH_LEVERAGE", "TRIGGERED", evidence=["D/E 2.0x"])]}, False)
    assert classes(r) == ["ONLY_DEBT"]


# ── lenders and insurers ──────────────────────────────────────────────────────

def test_a_lender_is_never_judged_by_an_industrial_companys_tests():
    r = Reading()
    f.leverage(r, sheet(8), [], None, True)
    f.cash_conversion(r, cash(10), True)
    f.free_cash(r, {}, True)
    f.cash_patterns(r, {}, True)
    f.interest_cover(r, 0.5, 100, True)
    f.returns(r, 5, {}, True, CFG)
    f.working_capital(r, {}, True, CFG)
    f.piotroski(r, None, True)
    f.moat(r, {}, True)
    assert r.findings == [] and r.asked == [] and not any(g.missing for g in r.gaps) and len(r.gaps) == 9


def test_an_old_industrial_risk_of_a_lender_is_left_out_and_said():
    listed = [{"title": "Low Interest Coverage", "severity": "HIGH", "description": "x"}, {"title": "Asset Quality", "severity": "MEDIUM", "description": "Bad loans rose"}]
    r = run(f.risks, listed, [], True)
    assert [x.values["title"] for x in r.findings] == ["Asset Quality"] and "does not fit" in r.gaps[0].reason


def test_an_industry_limit_on_debt_is_left_out_for_a_lender():
    rules = [SimpleNamespace(condition="debt_to_equity > 1", title="High debt", severity="HIGH", description=""), SimpleNamespace(condition="gross_npa > 3", title="Bad loans", severity="HIGH", description="")]
    sector = {"sector_name": "Banking", "red_flags": [], "key_metrics": [{"name": "gross_npa", "label": "Gross NPA", "unit": "%", "value": 4.0}]}
    r = run(industry.industry_rules, rules, sector, {"debt_to_equity": 8}, True)
    assert [(x.cls, x.values["actual"], x.values["limit"]) for x in r.findings] == [("OVER", "4.0%", "3.0%")] and len(r.gaps) == 1


@pytest.mark.parametrize("grew,wanted", [(12.1, "NEEDS_CAPITAL"), (12, "FUNDED")])
def test_growth_a_lender_can_pay_for(grew, wanted):
    roe = {"available": True, "start": {"run_rate_roe": 15, "payout_pct": 20}, "sustainability": {"self_funded_growth": 12, "balance_sheet_growth": grew}, "dupont": []}
    assert classes(run(industry.lender_quality, roe, {}, {"roa": 1.5}, True)) == ["ROA", wanted] and run(industry.lender_quality, roe, {}, {}, False).findings == []


# ── the industry's checks, peers, P/E ─────────────────────────────────────────

def test_a_missing_figure_is_not_checked_and_never_passed():
    rules = [SimpleNamespace(condition="plant_load_factor < 60", title="Low PLF", severity="HIGH", description=""), SimpleNamespace(condition="debt_to_equity > 2", title="Debt", severity="HIGH", description="")]
    sector = {"sector_name": "Power", "red_flags": [], "key_metrics": [{"name": "plant_load_factor", "label": "Plant Load Factor (PLF)", "unit": "%", "value": None}]}
    r = run(industry.industry_rules, rules, sector, {"debt_to_equity": 1}, False)
    assert classes(r) == ["NONE", "NOT_TESTED"] and told(r.findings[0]).startswith("1 check for this industry could be made") and "plant load factor (PLF)" in told(r.findings[1]) and r.gaps == []


def test_generic_companies_have_no_industry_checks():
    r = run(industry.industry_rules, [], {"sector_name": "Generic"}, {}, False)
    assert r.findings == [] and not r.gaps[0].missing


@pytest.mark.parametrize("pe,wanted", [(23.9, "IN_LINE"), (24, "ABOVE"), (16, "BELOW"), (16.1, "IN_LINE")])
def test_pe_against_peers(pe, wanted):
    peers = {"peer_count": 5, "pe_benchmark": {"aggregate": 20, "median": 21, "low": 10, "high": 40, "n_used": 4}}
    assert classes(run(industry.valuation_peers, {"pe_ratio": pe}, peers, False, CFG)) == [wanted]
    peers["pe_benchmark"]["n_used"] = 3
    assert classes(run(industry.valuation_peers, {"pe_ratio": pe}, peers, False, CFG)) == ["FEW_PEERS"]


def test_a_lender_is_read_by_its_book_value_first():
    r = run(industry.valuation_peers, {"pe_ratio": 20, "pb_ratio": 3}, {"peer_count": 5, "sector_medians": {"pb_ratio": 2}, "pe_benchmark": {}}, True, CFG)
    assert classes(r) == ["ABOVE_BOOK", "FEW_PEERS"] and r.findings[0].weight == "high"
    assert classes(run(industry.valuation_peers, {"pe_ratio": None}, {}, False, CFG)) == ["NOT_MEANINGFUL"]


def weekly(n, now, last_empty=False):
    day = date(2023, 1, 6)
    rows = [{"week": (day + timedelta(weeks=i)).isoformat(), "value": 10 + i % 10} for i in range(n)]
    s = {"week": rows[-1]["week"], "value": now}
    if last_empty:
        rows.append({"week": (day + timedelta(weeks=n)).isoformat(), "value": None})
    return {"pe": {"series": rows, "summary": s}, "window_weeks": 156, "min_prior_weeks": 104}


def test_pe_against_its_past_and_never_an_old_one_as_todays():
    assert run(industry.pe_history, weekly(103, 15)).gaps[0].missing and classes(run(industry.pe_history, weekly(110, 15))) == ["USUAL"]
    assert classes(run(industry.pe_history, weekly(110, 9))) == ["LOW"] and classes(run(industry.pe_history, weekly(110, 30))) == ["HIGH"]
    r = run(industry.pe_history, weekly(110, 15, last_empty=True))
    assert r.findings == [] and "no profit" in r.gaps[0].reason


# ── quarter, score, calls, measures ───────────────────────────────────────────

ENDS = ["2024-12-31", "2025-03-31", "2025-06-30", "2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"]


def quarterly(now, then, **kw):
    return {"period": ENDS[-1], "series": {"sales": dict.fromkeys(ENDS, 100) | {ENDS[-1]: 120}, "net_profit": dict.fromkeys(ENDS, 10) | {ENDS[-1]: now, ENDS[3]: then}, "opm": {}}} | kw


def test_a_loss_has_no_growth_rate():
    assert classes(run(f.quarter, quarterly(12, 10), CFG)) == ["SALES_UP_PROFIT_UP", "FOUR"]
    r = run(f.quarter, quarterly(12, -3), CFG)
    assert r.findings[0].cls == "SALES_UP_PROFIT_LOSS" and "−₹3 Cr" in told(r.findings[0])


def test_a_quarter_without_the_one_a_year_earlier():
    q = quarterly(1, 1)
    del q["series"]["sales"][ENDS[3]]
    r = run(f.quarter, q, CFG)
    assert r.findings == [] and r.gaps[0].missing


def test_a_part_of_the_score_without_figures_is_not_called_weak():
    s = {"overall": 48, "growth": 70, "profitability": 60, "cash_flow": 50, "balance_sheet": 55, "efficiency": 50, "valuation": 58}
    r = run(f.score_parts, s)
    assert classes(r) == ["PARTS", "NO_DATA"] and r.findings[0].words == {"best": "growth", "weak": "the balance sheet"}


def test_points_taken_off_say_why():
    s = {"overall": 48, "growth": 70, "profitability": 60, "refinement": {"governance": {"penalty": 3.0, "flags": [{"description": "Promoter holding fell from 35.96% (2025-03-31) to 32.66% (2025-12-31), a 3.30 percentage-point drop in one quarter."}]}}}
    assert told(run(f.score_parts, s).findings[-1]) == "The app cut the score by 3 points: promoter holding fell from 35.96% (31 Mar 2025) to 32.66% (31 Dec 2025)."
    s["refinement"]["governance"] = {"penalty": 1.0, "flags": []}
    assert told(run(f.score_parts, s).findings[-1]) == "The app cut the score by 1 point: a governance flag."


def test_a_target_is_repeated_only_when_its_subject_and_figure_are_in_the_words():
    g = lambda **kw: {"metric": "ebitda_margin", "unit": "%", "target_value": 24.0, "status": "NEW", "period": "FY27", "statement": "24% guidance. So that is what we are sticking to."} | kw  # noqa: E731
    call = lambda *gs: run(f.guidance, {"latest_transcript": {"call_date": "2026-10-19"}, "guidance": list(gs)})  # noqa: E731
    assert told(call(g()).findings[0]) == "On the operating margin, management said 24% for FY27."
    for bad in (g(metric="other"), g(target_value=25.0)):
        r = call(bad)
        assert classes(r) == ["NO_FIGURE"] and "1 stored figure has no clear subject" in r.gaps[0].reason
    assert classes(run(f.guidance, {})) == ["NO_TRANSCRIPT"] and classes(call(g(period=None))) == ["NEW_UNDATED"]


def test_the_companys_own_measures_and_their_units():
    v = lambda a, b, unit: {"sections": [{"name": "A", "periods": ["2QFY27", "2QFY26"], "rows": [{"segment": "", "metric": "Revenue", "unit": unit, "values": {"2QFY27": {"value": a, "page": 1}, "2QFY26": {"value": b, "page": 1}}}]}]}  # noqa: E731
    assert "₹35,620 Cr in 2QFY27, against ₹31,942 Cr" in told(run(f.company_kpis, v(35620, 31942, "₹ Cr")).findings[0])
    assert "14% in" in told(run(f.company_kpis, v(14, 18, "%")).findings[0]) and "7 stores" in told(run(f.company_kpis, v(7, 5, "stores")).findings[0])
    assert classes(run(f.company_kpis, {})) == ["NOT_READ"]


def test_text_is_cut_at_a_sentence():
    long = "Borrowings are 3.48 times equity. " + "word " * 80
    assert f.sentence(long) == "Borrowings are 3.48 times equity." and f.sentence("word " * 80).endswith("word …") and f.plain("as of 2026-09-30") == "As of 30 Sep 2026"


def test_the_deep_report_is_never_built_by_the_panel():
    assert classes(run(f.deep_values, None, False)) == ["NOT_BUILT"]
    v = {"scenarios": {"Base": {"dcf": 100, "sotp": 149, "relative": None}}, "weights": {}}
    assert classes(run(f.deep_values, v, True)) == ["CLOSE"]
    for high, wanted in ((150, "WIDE"), (200, "VERY_WIDE")):
        v["scenarios"]["Base"]["sotp"] = high
        assert classes(run(f.deep_values, v, True)) == [wanted]
    v["scenarios"]["Base"]["dcf"] = -5
    assert classes(run(f.deep_values, v, True)) == ["NEGATIVE"]


def test_headlines_never_enter_the_payload():
    r = run(f.news_count, ["2026-12-01T10:00:00", "2026-09-01"], "2026-12-24")
    assert r.findings[0].values == {"count": "2", "since": "1 Sep 2026", "latest": "1 Dec 2026", "recent": "1", "days": "30"} and not r.findings[0].words


# ── what a browser may send, and dates ────────────────────────────────────────

def test_a_browser_sends_choices_only():
    explain.TabIn(analysis_id="FA-1", basis="STANDALONE")
    for bad in ({"analysis_id": "FA-1", "roce": 40}, {"analysis_id": "FA-1", "basis": "BOTH"}, {}):
        with pytest.raises(ValidationError):
            explain.TabIn(**bad)
    with pytest.raises(ValidationError):
        explain.ScreenIn(symbol="ACME", pe=3)


def test_an_index_or_a_missing_analysis_is_refused():
    now = datetime(2026, 12, 24)
    db = SimpleNamespace(get=lambda *a: None)
    with pytest.raises(LookupError):
        explain.tab(db, "overview", explain.TabIn(analysis_id="x"), {}, now)
    with pytest.raises(LookupError):
        explain.screen(db, "financials", explain.ScreenIn(symbol="NIFTY"), SimpleNamespace(id="INDEX:NIFTY"), {}, now)


def test_dated_sources_give_one_line():
    got = shared.freshness([Source("the balance sheet", "2026-09-30", dated=True), Source("prices", "2026-12-23", dated=True)], 0, CFG)
    assert [x.cls for x in got] == ["DATED"] and "the balance sheet of 30 Sep 2026 and prices of 23 Dec 2026" in told(got[0])


def test_a_rupee_sign_stands_in_front_of_a_measure():
    assert industry._ratio(42350.0, "₹") == "₹42,350" and industry._ratio(56.0, "days") == "56 days"


def test_a_peer_comparison_names_the_accounts_it_uses():
    """GPT Healthcare files standalone figures only: 24 hospitals' standalone ROCE of the same year, median 12.4%, not the consolidated 14.5%."""
    line = {"id": "roce_reported", "label": "ROCE (Screener)", "unit": "%", "value": 20.0, "period": "2026-03-31", "formula": "As printed", "peers": {"n": 24, "median": 12.37}}
    x = run(industry.peer_position, {"framework": {"type": "business_model"}, "basis": "STANDALONE", "first_level": [line, line | {"id": "arpob"}]}, False).findings
    assert [e.note for f_ in x for e in f_.evidence if e.label == "Median"] == ["24 companies, standalone figures", "24 companies"]
