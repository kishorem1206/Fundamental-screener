"""Phase 4: stored facts added to the AI analysis context (fundamental/pipeline/ai_context.py). TANLA's 6 Dec figures are the
reference: CFO 642 -> 574 (-10.6%) vs operating profit 700 -> 777 (+11.0%); Sep-2026 quarter sales 1,352 vs 1,078
(+25.4%); ValueFirst acquisition filed 28 Jul 2026; Karix Supreme Court headline 26 Nov 2026; EBITDA margin at the
86th peer percentile. No live calls; the database is faked."""
from __future__ import annotations

import contextlib
from datetime import date, datetime, timezone
from types import SimpleNamespace

import pytest

from app.llm import client as llm
from app.fundamental.pipeline import ai_context as ac
from app.fundamental.pipeline import orchestrator as orch

SERIES = {
    "cf_operating_cash_flow": {"2024-03-31": 590.0, "2025-03-31": 642.0, "2026-03-31": 574.0},
    "cf_sched_op_profit_from_operations": {"2025-03-31": 700.0, "2026-03-31": 777.0},
    "qtr_sales": {"2025-06-30": 1041.0, "2025-09-30": 1078.0, "2026-06-30": 1226.0, "2026-09-30": 1352.0},
    "qtr_net_profit": {"2025-09-30": 125.0, "2026-09-30": 146.0},
}
NOW = datetime(2026, 12, 6, 6, 10, tzinfo=timezone.utc)


@pytest.fixture
def ledger(monkeypatch):
    def fake(db, company_id, key, statement_type):
        assert statement_type == "CONSOLIDATED"
        return dict(SERIES.get(key, {}))
    monkeypatch.setattr(ac, "quarter_series", fake)


@pytest.fixture(autouse=True)
def _basis(monkeypatch):
    """Which accounts are the company's current ones is read from the database."""
    monkeypatch.setattr(ac, "basis_of", lambda *a, **k: "CONSOLIDATED")


class FakeDb:
    """Answers the two SQL reads by table name; records savepoints."""

    def __init__(self, events=(), news=(), fail_on: str | None = None):
        self.events, self.news, self.fail_on, self.savepoints = list(events), list(news), fail_on, 0

    def execute(self, stmt, params):
        sql = str(stmt)
        if self.fail_on and self.fail_on in sql:
            raise RuntimeError("boom")
        rows = self.events if "bie_facts" in sql else self.news
        return SimpleNamespace(all=lambda: rows)

    @contextlib.contextmanager
    def begin_nested(self):
        self.savepoints += 1
        yield


def event(key, d, txt):
    return SimpleNamespace(key=key, period_end=d, value_text=txt)


def news(d, headline, provider="Mint"):
    return SimpleNamespace(published_at=d, headline=headline, provider=provider, source="PUBLISHER_RSS")


def test_cash_flow_matches_the_report(ledger):
    b = ac.cash_flow_block(None, "TANLA")
    assert (b["cfo_yoy_pct"], b["profit_before_working_capital_changes_yoy_pct"]) == (-10.6, 11.0)
    assert (b["cfo_to_profit_before_working_capital_changes_pct"], b["cfo_to_profit_before_working_capital_changes_prior_year_pct"]) == (73.9, 91.7)
    assert b["fiscal_year_end"] == "2026-03-31" and "consolidated" in b["basis"]


def test_cash_flow_absent_when_years_do_not_line_up(monkeypatch):
    monkeypatch.setattr(ac, "quarter_series", lambda db, c, key, st: {"cf_operating_cash_flow": {"2025-03-31": 1.0, "2026-03-31": 2.0},
                                                                     "cf_sched_op_profit_from_operations": {"2024-03-31": 1.0, "2025-03-31": 2.0}}.get(key, {}))
    assert ac.cash_flow_block(None, "X") is None


def test_latest_quarter_is_year_on_year(ledger):
    q = ac.latest_quarter_block(None, "TANLA")
    assert q["quarter_end"] == "2026-09-30" and (q["sales_yoy_pct"], q["net_profit_yoy_pct"]) == (25.4, 16.8)
    assert (q["sales"], q["sales_year_ago"]) == (1352.0, 1078.0)


def test_latest_quarter_absent_without_a_year_ago_quarter(monkeypatch):
    monkeypatch.setattr(ac, "quarter_series", lambda *a: {"2026-09-30": 10.0, "2026-06-30": 9.0})
    assert ac.latest_quarter_block(None, "X") is None


def test_events_are_labelled_and_trimmed():
    db = FakeDb(events=[event("ACQUISITION", date(2026, 7, 28), "Acquisition of ValueFirst MiddleEast FZC " + "x" * 400)])
    (e,) = ac.corporate_events(db, "TANLA", NOW.date())
    assert e == {"date": "2026-07-28", "type": "Acquisition", "filing": e["filing"]} and len(e["filing"]) == 240


def test_news_drops_tips_price_moves_and_duplicates():
    karix = "Tanla Platforms shares plunge 12% in 6 days amid SC's setback for subsidiary Karix Mobile"
    db = FakeDb(news=[news(NOW, karix), news(NOW, karix + " "),
                      news(NOW, "Buy, Sell Or Hold: Tata Motors, Infosys, Tanla Platforms"),
                      news(NOW, "Five Stocks To Buy Today, October 23: Oil India, Tanla Platforms"),
                      news(NOW, "Tanla Platforms Share Price Today: Up 5.91% at Rs 613.55 - Univest"),
                      news(NOW, "Dividend stocks alert: Record date Mon 2 Nov: Route Mobile vs Tanla Platforms")])
    assert ac.recent_news(db, "TANLA", NOW) == [{"date": "2026-12-06", "headline": karix, "source": "Mint"}]


def test_news_keeps_words_that_only_contain_tip_words():
    """"holding", "shareholders", "buyback", "upholds" are not tips (word boundaries)."""
    h = "Supreme Court upholds order; promoter holding steady ahead of buyback for shareholders"
    assert ac.recent_news(FakeDb(news=[news(NOW, h)]), "X", NOW)[0]["headline"] == h


PEERS = {"peers": [{"company_name": "A", "ebitda_margin": 12.7, "pe_ratio": 63.2}, {"company_name": "B", "ebitda_margin": 9.3, "pe_ratio": None}],
         "company_metrics": {"ebitda_margin": 16.43, "pe_ratio": 15.39, "roce": None, "ev_to_ebitda": 10.197755543849894},
         "sector_medians": {"ebitda_margin": 10.98, "pe_ratio": 63.16, "ev_to_ebitda": 24.56},
         "company_percentiles": {"ebitda_margin": 86, "pe_ratio": 17, "ev_to_ebitda": 29},
         "company_ranks": {"ebitda_margin": {"status": "OK", "text": "2nd of 7"}, "pe_ratio": {"status": "TOO_FEW_PEERS", "text": "only 1 peer with this figure"}},
         "pe_benchmark": {"aggregate": 47.62}}


def test_peer_position_carries_rank_median_and_aggregate():
    p = ac.peer_position(PEERS, PEERS["company_metrics"])
    m = p["metrics"]
    # as the report prints them: its places, not percentiles, and no more decimals than it shows
    assert m["ebitda_margin"] == {"value": 16.4, "peer_median": 11.0, "place": "2nd of 7", "peers_with_value": 2}
    assert m["pe_ratio"] == {"value": 15.39, "peer_median": 63.2, "peers_with_value": 1, "peer_aggregate": 47.6}
    assert m["ev_to_ebitda"]["value"] == 10.2 and "roce" not in m        # rounded; no value -> left out
    assert p["peers"] == ["A", "B"] and "1st = highest" in p["place_meaning"] and "not by itself undervaluation" in p["place_meaning"]


@pytest.fixture(autouse=True)
def no_calls_on_file(monkeypatch):
    monkeypatch.setattr(ac, "management_statements", lambda *a: None)
    monkeypatch.setattr(ac, "company_states", lambda *a: None)


def test_build_leaves_out_empty_blocks_and_isolates_failures(ledger):
    db = FakeDb(events=[event("REGULATORY_ORDER", date(2026, 4, 7), "Action(s) initiated or orders passed")], fail_on="company_news")
    out, failed = ac.build(db, "TANLA", PEERS, now=NOW)
    assert set(out) == {"cash_flow", "latest_quarter", "corporate_events", "peer_position"}
    assert failed == ["recent_news"] and db.savepoints == 7


def test_build_with_nothing_stored_adds_nothing(monkeypatch):
    monkeypatch.setattr(ac, "quarter_series", lambda *a: {})
    assert ac.build(FakeDb(), "X", None, now=NOW) == ({}, [])


ARGS = dict(company_info={"company_name": "Tanla", "sector": "Information Technology", "basic_industry": "Software Products"},
            metrics={"ebitda_margin": 16.43, "data_years": 5}, scores={"overall": 66, "valuation_view": "ATTRACTIVE"},
            sector_analysis={"sector_name": "Information Technology", "framework_class": "ITServicesSector"},
            peers={}, risks=[], catalysts=[])


def test_extra_context_reaches_the_model_on_both_paths(monkeypatch, ledger):
    extra, _ = ac.build(FakeDb(), "TANLA", PEERS, now=NOW)
    seen = {}

    def chat_json(system, user, **k):
        seen["user"] = user
        return {"rating": "GOOD"}

    monkeypatch.setattr(llm.config, "llm_primary", "groq")
    monkeypatch.setattr(llm.llm_client, "chat_json", chat_json)
    orch._run_ai_analysis(**ARGS, extra_context=extra)
    for needle in ('"cfo_yoy_pct": -10.6', '"sales_yoy_pct": 25.4', '"place": "2nd of 7"', '"peer_aggregate": 47.6',
                   "a margin above\nmost peers' is not \"modest\"", "Compare P/E with peer_aggregate", "do not estimate it"):
        assert needle in seen["user"], needle


def test_without_extra_context_the_prompt_has_no_new_blocks(monkeypatch):
    seen = {}
    monkeypatch.setattr(llm.config, "llm_primary", "groq")
    monkeypatch.setattr(llm.llm_client, "chat_json", lambda s, u, **k: seen.setdefault("user", u) and {"rating": "GOOD"})
    orch._run_ai_analysis(**ARGS)
    assert '"cash_flow"' not in seen["user"] and '"peer_position"' not in seen["user"]
