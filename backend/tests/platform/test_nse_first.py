"""NSE as the source of truth (15 Nov 2026): prices adjusted from NSE's listed corporate actions (demergers from the
special-session open, missing splits inferred), market
figures from NSE's quote, plus the Editorial report fixes found comparing ADANIPORTS with Mindful Finance."""
from datetime import date
from types import SimpleNamespace

import pytest

from app.fundamental.calculations.balance_sheet_intelligence import leverage
from app.llm.ai_schema import normalise
from app.prices import nse_market, nse_stocks


def bar(d, close, prev=None, high=None, low=None, vol=1000):
    return {"date": date.fromisoformat(d), "prev_close": prev, "open": close, "high": high or close, "low": low or close, "close": close, "volume": vol}


def act(d, kind, factor=1.0, purpose=""):
    return SimpleNamespace(ex_date=date.fromisoformat(d), action_type=kind, adjustment_factor=factor, purpose=purpose)


def test_a_bonus_is_adjusted_from_nses_listed_action_not_from_prev_close():
    # RELIANCE's 1:1 bonus, ex 28 Oct 2024: NSE's file shows prev close 2655.70 and an open of 1337 (prev close not adjusted)
    raw = [bar("2024-10-24", 2679.6, 2677.05), bar("2024-10-25", 2655.7, 2679.6), bar("2024-10-28", 1334.35, 2655.7), bar("2024-10-29", 1340.0, 1334.35)]
    acts = [act("2024-10-28", "BONUS", 0.5)]
    rows = nse_stocks.adjusted("NSE:RELIANCE", raw, acts)
    assert [r["close"] for r in rows] == pytest.approx([1339.8, 1327.85, 1334.35, 1340.0])
    assert rows[0]["volume"] == 2000 and all(r["adj_close"] == r["close"] for r in rows)   # price only: dividends not adjusted
    assert nse_stocks.unexplained_jumps(rows) == []
    assert nse_stocks.unexplained_jumps(nse_stocks.adjusted("NSE:RELIANCE", raw, [])) != []   # without the action the halving shows


def test_a_split_and_bonus_on_one_day_multiply_and_a_holiday_ex_date_still_applies():
    raw = [bar("2025-06-12", 9000.0), bar("2025-06-13", 9100.0), bar("2025-06-17", 915.0)]
    acts = [act("2025-06-16", "SPLIT", 0.5), act("2025-06-16", "BONUS", 0.2)]   # 16 Jun not in the data
    assert [r["close"] for r in nse_stocks.adjusted("NSE:BAJFINANCE", raw, acts)] == pytest.approx([900, 910, 915])


def test_a_demerger_uses_the_special_session_price():
    raw = [bar("2025-10-13", 660.75, 678.95), dict(bar("2025-10-14", 395.45, 660.75), open=400.0)]
    rows = nse_stocks.adjusted("NSE:TMPV", raw, [act("2025-10-14", "OTHER", 1.0, "Demerger")])
    assert rows[0]["close"] == pytest.approx(660.75 * 400 / 660.75)


def test_nse_market_figures_replace_yahoos_and_restate_ratios():
    market = {"market_cap": 400.0, "enterprise_value": 500.0, "ev_to_ebitda": 10.0, "price_to_book": 4.0, "trailing_pe": 30.0, "current_price": 90.0}
    q = {"last_price": 100.0, "market_cap": 440.0, "issued_shares": 4.4, "pe": 32.5, "week52_high": 120.0, "week52_low": 80.0}
    out = nse_market.apply_to_market(market, q)
    assert out["market_cap"] == 440 and out["current_price"] == 100 and out["trailing_pe"] == 32.5
    assert out["enterprise_value"] == 540 and out["ev_to_ebitda"] == pytest.approx(10.8) and out["price_to_book"] == pytest.approx(4.4)
    assert out["sources"]["market_cap"] == "NSE" and out["week52_high"] == 120


def test_ai_lists_nested_inside_the_bull_case_are_put_back():
    ai = {"bull_case": ["Demand", "bear_case", ":", ["Margins fall"], "key_risks", ":", ["Debt"]], "bear_case": [], "key_risks": []}
    out = normalise(ai)
    assert out["bull_case"] == ["Demand"] and out["bear_case"] == ["Margins fall"] and out["key_risks"] == ["Debt"]


def test_borrowings_are_not_called_net_debt_without_a_cash_figure():
    out = leverage.compute_leverage(10.0, 90.0, 500.0, 900.0, 1000.0, None, ebitda=100.0)
    assert out["net_debt"] is None and out["net_debt_to_ebitda"] is None and out["net_debt_source"] == "BORROWINGS_ONLY_NO_CASH_FOR_PERIOD"


def test_a_split_missing_from_nses_list_is_inferred_and_a_relisting_starts_history():
    # HEG's 1:5 split, ex 18 Oct 2024, is not in NSE's corporate-action feed; the prices show it (2570.40 → open 509)
    raw = [bar("2024-10-16", 2479.3), bar("2024-10-17", 2570.4), dict(bar("2024-10-18", 496.35), open=509.0), bar("2024-10-21", 462.85)]
    rows = nse_stocks.adjusted("NSE:HEG", raw, [])
    raw2, acts, notes = nse_stocks._resolve("NSE:HEG", raw, [], nse_stocks.unexplained_jumps(rows))
    assert notes[0]["kind"] == "INFERRED" and notes[0]["factor"] == pytest.approx(0.2)
    assert [r["close"] for r in nse_stocks.adjusted("NSE:HEG", raw2, acts)] == pytest.approx([495.86, 514.08, 496.35, 462.85])
    # a relisting after suspension (₹10 → ₹213) is not a split: the history starts there
    relist = [bar("2026-08-28", 10.0), dict(bar("2026-09-01", 223.65), open=213.0), bar("2026-09-02", 234.83)]
    raw3, _, notes3 = nse_stocks._resolve("NSE:MBECL", relist, [], nse_stocks.unexplained_jumps(nse_stocks.adjusted("NSE:MBECL", relist, [])))
    assert notes3[0]["kind"] == "HISTORY_RESET" and raw3[0]["date"] == date(2026, 9, 1)


def test_a_malformed_answer_is_detected_and_unrepairable_fields_are_emptied_with_a_note():
    from app.llm.ai_schema import finalise, shape_problems
    raw = {"rating": "SUPERB", "bull_case": ["Demand", "bear_case", ":", ["Margins fall"]], "bear_case": [], "key_risks": [],
           "investment_thesis": [], "key_catalysts": [], "monitoring_points": []}
    problems = shape_problems(raw)
    assert "bull_case is not a plain list of sentences" in problems and "rating has an unknown value" in problems
    out = finalise(raw, problems)
    assert out["bear_case"] == ["Margins fall"] and out["rating"] is None and out["_checks"][0]["check"] == "shape"
    assert shape_problems({**raw, "rating": "GOOD", "bull_case": ["Demand"]}) == []


def test_a_sentence_contradicting_the_computed_margin_trend_is_removed():
    from app.llm.ai_schema import check_directions
    ai = {"executive_summary": "Revenue grew 23%. Declining EBITDA margins are a concern.",
          "bear_case": ["Operating margins are compressing", "Debt is rising", "Regulation could compress margins"],
          "bull_case": ["Margins remain stable despite rising interest costs", "PAT margin expanded"]}
    out = check_directions(ai, {"ebitda_margin": "STABLE", "pat_margin": "EXPANSION"})
    assert out["executive_summary"] == "Revenue grew 23%."
    assert out["bear_case"] == ["Debt is rising", "Regulation could compress margins"]   # a hypothetical stays
    assert out["bull_case"] == ai["bull_case"]   # "stable … despite rising costs" is not a claim; PAT expansion agrees
    assert len(out["_checks"][0]["removed"]) == 2
    # an unqualified "margin" stays when one of the computed trends agrees (TCS: EBITDA up, PAT down)
    tcs = check_directions({"executive_summary": "Recent margin deterioration tempers enthusiasm."},
                           {"ebitda_margin": "EXPANSION", "pat_margin": "COMPRESSION"})
    assert tcs["executive_summary"] == "Recent margin deterioration tempers enthusiasm." and "_checks" not in tcs
    nestle = check_directions({"bull_case": ["Margin expansion", "Consistent revenue growth and margin expansion"]},
                              {"ebitda_margin": "STABLE", "pat_margin": "STABLE"})
    assert nestle["bull_case"] == []
    bank = check_directions({"bear_case": ["Deteriorating ROA indicating margin pressure"]}, {"pat_margin": "EXPANSION"})
    assert bank["bear_case"] == ["Deteriorating ROA indicating margin pressure"]   # a lender's "margin" is NIM


def test_the_report_check_flags_two_values_for_one_figure():
    from app.reporting.report_check import _compare
    assert _compare("EBITDA margin %", {"bridge": 62.3, "cascade": 59.04}, abs_=0.1)["status"] == "MISMATCH"
    assert _compare("Market cap", {"cover": 4.385e12, "metrics": 4.386e12}, rel=0.005)["status"] == "OK"
    assert _compare("ROCE %", {"metrics": 14.0, "peer table": None}, abs_=0.1)["status"] == "SKIPPED"   # missing is never zero


def test_the_report_check_reads_the_run_it_checks(monkeypatch):
    """The run is not complete yet, so the P&L engine ranked it against the previous run's peers: Coromandel's PAT margin was in
    the 57th percentile in one place and the 40th in the other (24 Dec 2026)."""
    from types import SimpleNamespace

    from app.fundamental.pipeline import analysis_in_hand
    from app.reporting import report_check

    seen = []
    monkeypatch.setattr(report_check, "_screener_latest", lambda *a: seen.append(analysis_in_hand._READING.get()) or {})
    monkeypatch.setattr(report_check, "_screener_pe", lambda *a: None)
    report_check.run(None, SimpleNamespace(id="FA-1", stock_id="NSE:X", company_info={}, metrics={}, financial_data={}, peers={}, scores={},
                                           sector_analysis={}, overall_score=None))
    assert seen == ["FA-1"] and analysis_in_hand._READING.get() is None


def test_beta_against_the_index_from_daily_returns():
    from datetime import timedelta

    from app.reporting.research_context import _beta
    d0 = date(2026, 1, 1)
    index = {d0 + timedelta(days=i): 100 * (1.01 if i % 2 else 0.995) ** i for i in range(200)}
    stock = {d: 50 * (v / 100) ** 1.0 for d, v in index.items()}   # moves exactly with the index
    b = _beta(stock, index)
    assert b["beta"] == pytest.approx(1.0, abs=0.01) and b["correlation"] == pytest.approx(1.0, abs=0.01)
    assert _beta(dict(list(stock.items())[:50]), index) is None   # too few sessions
