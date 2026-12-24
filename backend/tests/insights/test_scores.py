"""The app's own scores and lists of them: class names are quoted and never advice, a neutral 50 is said to be one, and a changed setting changes the text."""
import re
from datetime import datetime
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.convergence.score import _levels
from app.fundamental import explain_scores as pages
from app.insights import registry_scores, settings
from app.insights import render as say
from app.insights.contract import Reading
from app.insights.registry import RULES, problems
from app.insights.rules import scores as s
from app.technical.bollinger.sessions import IST

CFG, NOW = settings.defaults(), datetime(2026, 12, 24, 18, 0, tzinfo=IST)
LIVE = {"weight_quality": 40, "weight_technical": 20, "weight_rs": 15, "weight_valuation": 15, "weight_risk_reward": 10}
told = lambda x: say.fill(RULES[x.rule].say[x.cls], x, {"instrument": "ACME", "window": ""})  # noqa: E731
classes = lambda r: [x.cls for x in r.findings]  # noqa: E731


def run(rule, *a) -> Reading:
    r = Reading()
    rule(r, *a)
    assert not [t for t in map(told, r.findings) if re.search(r"\{|\bNone\b(?! of)|\bnan\b", t)]
    return r


def test_every_rule_is_complete_and_gives_advice_to_no_one():
    assert [p for r in registry_scores.RULES for p in problems(r)] == []
    for r in registry_scores.RULES:
        for text in r.say.values():
            assert not [w for w in ("buy ", "sell ", "bullish", "bearish", "support", "resistance", "expect", "because of", "due to", "agree") if w in text.lower()], (r.id, text)


# ── Combined Score ────────────────────────────────────────────────────────────

def stored(**kw) -> dict:
    return {"classification": "Avoid", "why": "Quality is under 40.", "warnings": ["High debt", "Stage 4 decline"], "method_version": "v1", "combined": 41.2, "confidence_label": "Medium", "confidence_notes": ["the week is still open"],
            "scores": {"fundamental_quality": 38, "technical_stage": 30, "relative_strength": 55, "valuation": 60, "risk_reward": None}, "as_of": "2026-12-23", "qualifies": [], "invalidates": [],
            "high_gates": [{"gate": "Combined 70+", "passed": False}, {"gate": "No red flag", "passed": True}], "rr": {}, "history": []} | kw


def frame(**kw) -> dict:
    return {"symbol": "ACME", "company_name": "Acme Limited", "as_of": "2026-12-23", "quality": 38.0, "fundamental": 40.0, "business_quality": 35.0, "relative_strength": 55, "rs_improving": True, "valuation_view": "FAIR",
            "quality_direction": "STABLE", "detail": {"fundamental": {"components": {"growth": {"score": 30, "weight": 20}, "cash_flow": {"score": 61, "weight": 20}, "efficiency": {"score": None, "weight": 10}}}}} | kw


def test_a_class_name_is_a_quoted_label():
    r = run(s.research_class, stored(), False)
    assert told(r.findings[0]) == "The app’s research class is “Avoid”. Quality is under 40."
    assert told(r.findings[1]) == "The app notes: high debt; Stage 4 decline."
    assert classes(run(s.research_class, stored(classification="Not Rated", why=None), False)) == ["NOT_RATED"]


def test_gates_are_counted_and_a_missing_figure_is_not_called_a_failure():
    r = run(s.gates, stored(rr={"ratio": None}), frame(valuation_view=None))
    assert told(r.findings[0]) == "1 of the 2 gates for the highest class pass. Not passed: a combined number of 70 or more."
    assert told(r.findings[1]) == "Of these, there is no figure for reward against risk and valuation."
    assert classes(run(s.gates, stored(rr={"ratio": 2}, high_gates=[{"gate": "No red flag", "passed": True}]), frame())) == ["ALL"]


def test_every_gate_of_the_app_has_words():
    source = Path("app/convergence/score.py").read_text()
    names = {re.sub(r" (?:\{.*|[\d.]+\+)$", "", n) for n in re.findall(r'"gate": f?"([^"]+)"', source)}
    assert not names - set(s._GATES), names - set(s._GATES)


def test_the_weights_on_the_method_panel_change_what_adds_most():
    c = stored()
    assert run(s.drivers, c, LIVE).findings[0].words["best"] == "Fundamental Quality"
    assert run(s.drivers, c, LIVE | {"weight_quality": 5, "weight_valuation": 50}).findings[0].words["best"] == "Valuation"
    assert classes(run(s.drivers, stored(scores={"fundamental_quality": 73, "technical_stage": 85}), LIVE))[0] == "MADE_ONE"
    assert told(run(s.drivers, c, LIVE).findings[1]) == "It is worked out without Risk/Reward, for want of a score."


def test_a_changed_setting_is_said():
    same, changed = (pages.combined_stock(pages.SymbolIn(symbol="ACME"), frame(convergence=stored()), LIVE, v, NOW) for v in ("v1", "v2"))
    assert not [x for x in same["limits"] if "settings" in x] and [x for x in changed["limits"] if "settings were changed" in x]


def test_two_values_of_quality_are_said_to_differ():
    x = pages.combined_stock(pages.SymbolIn(symbol="ACME"), frame(quality=39.0, convergence=stored()), LIVE, "v1", NOW)
    assert [t for t in x["limits"] if "still rest on a Quality of 38.0" in t]


def test_a_level_nearer_than_the_least_distance_keeps_its_own_distance():
    rr = {"ratio": 3.0, "target": 110.0, "upside_pct": 10.0, "target_basis": "the 52-week high", "invalidation": 98.3, "downside_pct": 5.0, "invalidation_basis": "the 20-week low"}
    f = run(s.levels, stored(rr=rr)).findings[0]
    assert "1.7% below" in told(f) or "(the 20-week low)" in told(f) and "1.7%" in told(f)
    assert any("5.0% away" in x.value for x in f.evidence)
    assert _levels(rr) == "+10% to the 52-week high, -1.7% to the 20-week low, counted as -5%."
    assert _levels(rr | {"invalidation": 90.0, "downside_pct": 10.0}) == "+10% to the 52-week high, -10% to the 20-week low."
    assert _levels({"upside_pct": 10, "target_basis": "a", "downside_pct": 5, "invalidation_basis": "b"}) == "+10% to a, -5% to b."


def test_quality_names_what_has_no_score():
    r = run(s.quality_parts, frame())
    assert classes(r) == ["MADE", "PARTS", "MISSING"] and r.findings[1].words == {"best": "cash flow", "weak": "growth"} and r.findings[2].words["names"] == "efficiency"
    assert classes(run(s.quality_parts, frame(business_quality=None)))[0] == "ONE_HALF"
    assert run(s.quality_parts, frame(quality=None)).gaps


def test_a_rebuilt_earlier_quality_is_weaker_evidence():
    was = lambda method: frame(detail={"momentum": {"12m": {"change": 6, "quality": 32, "method": method}}}, quality_direction="IMPROVING")  # noqa: E731
    assert run(s.quality_change, was("reconstructed")).findings[0].grade == "C" and run(s.quality_change, was("snapshot")).findings[0].grade == "B"
    assert run(s.quality_change, frame()).findings == []


def day(on, cls, **kw):
    return {"on": on, "classification": cls, "method_version": "v1", "quality": 50, "technical": 60, "relative_strength": 40, "valuation": 50, "stage": 2, "sub_stage": None, "risk_reward": None} | kw


def test_a_change_of_class():
    now = day("2026-12-22", "Watchlist", relative_strength=49)
    assert "Relative Strength moved most that day, from 40.0 to 49.0" in told(run(s.class_change, [now, day("2026-12-21", "Caution")]).findings[0])
    assert "from Stage 3 to Stage 2" in told(run(s.class_change, [now, day("2026-12-21", "Caution", stage=3)]).findings[0])
    assert classes(run(s.class_change, [now, day("2026-12-21", "Caution", method_version="v0")])) == ["METHOD"]
    assert classes(run(s.class_change, [now, day("2026-12-21", "Watchlist")])) == ["SAME"]
    assert run(s.class_change, [now]).findings == []


# ── lists ─────────────────────────────────────────────────────────────────────

def test_a_score_of_exactly_fifty_may_mean_no_figures():
    r = run(s.neutral, [{"growth": 50, "cash_flow": 50}, {"growth": 50}, {"growth": 50.1}])
    assert told(r.findings[0]).startswith("2 of the 3 stocks have a part scored exactly 50, which is what the app puts in when it has no figures. Most often it is growth")
    assert run(s.neutral, [{"growth": 49.9}]).findings == []


def test_warnings_are_counted_once_a_stock_and_by_kind():
    r = run(s.red_flags, [{"red_flags": ["Weak Interest Coverage (1.0x)", "Weak Interest Coverage (0.5x)"]}, {"red_flags": ["Weak Interest Coverage (1.2x)", "High Debt"]}, {}])
    assert told(r.findings[0]) == "2 of the 3 stocks have at least one warning. The most common is “Weak Interest Coverage”, on 2."
    assert classes(run(s.red_flags, [{}])) == ["NONE"] and run(s.red_flags, []).findings == []


def test_letters_the_page_filters_on_say_nothing():
    rows = [{"c": 90, "a": 80 if i < 10 else 20, "n": 75, "s": 10, "l": 70, "i": None} for i in range(20)]
    f = run(s.letters_in_list, rows, 100, "", CFG).findings[0]
    assert f.cls == "SPREAD" and "(C), on 20" in told(f) and f.values["shown"] == "20"
    assert "quarterly profit" not in told(run(s.letters_in_list, rows, 100, "c", CFG).findings[0])
    assert classes(run(s.letters_in_list, rows, 100, "canslim", CFG)) == ["PASS"]
    assert classes(run(s.letters_in_list, rows[:19], 100, "", CFG)) == ["TOO_FEW"] and classes(run(s.letters_in_list, [], 100, "", CFG)) == ["EMPTY"]


def test_letters_of_one_stock():
    have = dict.fromkeys("canslim", None) | {"c": 70, "a": 69.9, "n": 90, "s": 10}
    r = run(s.letters, have, {"i": {"text": "FII 12.0%, DII 0.0%"}})
    assert classes(r) == ["SOME", "MISSING"] and told(r.findings[0]).startswith("Quarterly profit (C) and nearness to the high (N) pass")
    assert any("counts as zero" in x.value for x in r.findings[0].evidence)
    assert classes(run(s.letters, have | {"c": None}, {})) == ["TOO_FEW"]


@pytest.mark.parametrize("view", ["uptrend", "uptrend under pressure", "rally attempt below the 200-day average", "correction: below its 50- and 200-day averages"])
def test_the_market_letter_knows_every_view_of_the_app(view):
    assert f'"{view}"' in Path("app/canslim/score.py").read_text() and len(run(s.market_letter, {"view": view, "text": ""}).findings) == 1


# ── drawer, landing page, Assumptions ─────────────────────────────────────────

def test_the_drawer_gives_readings_with_dates_and_no_verdict():
    g = {"symbol": "ACME", "company_name": "Acme", "combined": {"research_class": "Watchlist", "combined": 55, "action": "HOLD", "as_of": "2026-12-23"}, "quick": {"overall": 61, "rating": "GOOD", "as_of": "2026-12-15"},
         "stages": {"stage": 2, "sub_stage": None, "weeks_in_stage": 1, "as_of": "2026-12-23"}, "trendlines": [], "technical": {"as_of": "2026-12-23", "rsi": {"value": 61.23}, "macd": {"histogram": -0.4}}}
    r = run(s.glance, g, CFG)
    assert classes(r) == ["SCORE", "QUICK", "STAGE", "RSI", "MACD_UNDER", "MISSING", "APART"] and "for 1 week." in told(r.findings[2])
    assert "HOLD" not in str(pages.drawer(pages.SymbolIn(symbol="ACME"), g, NOW))
    assert "APART" not in classes(run(s.glance, g, CFG | {"gl_days": 9}))


def test_the_landing_page_counts_companies_without_a_value_apart():
    firm = lambda n, v, i="Banks": {"company_name": n, "symbol": n.upper(), "market_cap_cr": v, "basic_industry": i}  # noqa: E731
    r = run(s.universe, [firm("a", 75), firm("b", 25, "Tea"), firm("c", None)])
    assert classes(r) == ["SUMMARY", "NO_VALUE", "LARGEST"] and "a, is 75.0% of the total" in told(r.findings[0]) and "1 company has no market value" in told(r.findings[1])
    assert classes(run(s.universe, [])) == ["EMPTY"] and classes(run(s.universe, [firm("a", None)])) == ["ONE", "NO_VALUE"]
    assert pages.universe(pages.UniverseIn(sector="X", search="B"), [firm("a", 75), firm("b", 25)], 1000, NOW)["findings"][0]["text"] == "Only one company passes: b."


def test_the_reasons_typed_in_assumptions_never_leave():
    d = {"analyst_overrides": 1, "system_assumptions": 40, "before": {"average": 100}, "after": {"average": 110, "dcf": 90, "sotp": 180},
         "overrides": [{"metric": "beta", "unit": "Company", "year": None, "value": 1.1, "system": 0.9, "reason": "my secret view"}]}
    x = pages.estimates(pages.EstimatesIn(symbol="acme"), lambda: d, NOW)
    assert "secret" not in str(x) and [f["class"] for f in x["findings"]] == ["CHANGED", "WIDE"]
    assert pages.estimates(pages.EstimatesIn(symbol="acme"), lambda: None, NOW)["findings"][0]["class"] == "NOT_BUILT"
    assert "NEGATIVE" in classes(run(s.overrides, d | {"after": {"average": 10, "dcf": -5, "sotp": 180}}, "Base"))


@pytest.mark.parametrize("model,sent", [(pages.SymbolIn, {"symbol": "A", "combined": 99}), (pages.ScoresIn, {"rows": []}), (pages.QuickIn, {"ranges": {"mood": [0, 1]}}), (pages.LettersIn, {"strong": "xyz"}), (pages.UniverseIn, {"stocks": []}), (pages.EstimatesIn, {"symbol": "A", "scenario": "Best"})])
def test_a_page_can_send_only_its_choices(model, sent):
    with pytest.raises(ValidationError):
        model(**sent)


def test_no_route_hides_another():
    """/fa-{tab} would answer for a path of its own that comes after it."""
    from app.routes.insights import router
    seen: list = []
    for r in router.routes:
        assert not [p.path for p in seen if "{" in p.path and p.path_regex.match(r.path)], r.path
        seen.append(r)
