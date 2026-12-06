"""The assistant's Phase 6 conditions: argument guard, call limits, figure check, freshness note, 24-hour reuse,
tool descriptions. Offline: fake model, fake data."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.agents.assistant import arg_guard, chat, freshness, tools
from app.llm import client as llm
from tests.agents.test_assistant import _Db, _Model, _calls as _groq_calls, _says, _macd, _row
from tests.agents.test_assistant_claude_loop import _answer, _calls, _text, _use, claude  # noqa: F401 — fixture


def _turn():
    return {"actions": [], "analyses": 0, "blocks": [], "user_id": None}


def _params(name):
    return tools._PARAMETERS[name]


# ── argument guard ─────────────────────────────────────────────────────────────────────────────
def test_only_a_tools_own_arguments_all_required_ones_and_nulls_dropped():
    assert arg_guard.check("open_page", _params("open_page"), {"page": "macro", "x": 1})[1] == "open_page has no argument x"
    assert arg_guard.check("open_page", _params("open_page"), {})[1] == "open_page needs page"
    assert arg_guard.check("macd_scan", _params("macd_scan"), {"crossover": "BULLISH", "universe": None}) == ({"crossover": "BULLISH"}, None)
    assert arg_guard.check("open_page", _params("open_page"), ["macro"])[1].endswith("must be an object")


def test_types_enums_lengths_and_bounds():
    p = _params("macd_scan")
    assert arg_guard.check("macd_scan", p, {"crossover": "BULLISH", "within_bars": "5"}) == ({"crossover": "BULLISH", "within_bars": 5}, None)
    assert "one of" in arg_guard.check("macd_scan", p, {"crossover": "SIDEWAYS"})[1]
    assert "from 1 to 100" in arg_guard.check("macd_scan", p, {"crossover": "BULLISH", "within_bars": 5000})[1]
    assert "whole number" in arg_guard.check("macd_scan", p, {"crossover": "BULLISH", "within_bars": True})[1]
    assert arg_guard.check("run_full_analysis", _params("run_full_analysis"), {"stock": "TCS", "again": "true"})[0]["again"] is True
    assert arg_guard.check("stock_summary", _params("stock_summary"), {"stock": "x" * 81})[1] == "stock is too long"
    assert arg_guard.check("technical_scan", _params("technical_scan"), {"request": "rsi below 30 " * 30})[0]   # requests may be longer
    assert arg_guard.check("stock_summary", _params("stock_summary"), {"stock": "   "})[1] == "stock must be text"


def test_a_refused_argument_never_reaches_the_tool(monkeypatch):
    monkeypatch.setattr(tools.fundamental, "start_analysis", lambda req: (_ for _ in ()).throw(AssertionError("must not start")))
    out = tools.call(_Db(), _turn(), "run_full_analysis", {"stock": "TCS", "again": "maybe"})
    assert out == {"error": "again must be true or false"}


# ── call limits ────────────────────────────────────────────────────────────────────────────────
def test_one_message_runs_at_most_eight_tool_calls():
    turn = _turn()
    outs = [tools.call(_Db(), turn, "find_stock", {"name": "TCS"}) for _ in range(tools.MOST_CALLS + 1)]
    assert all("matches" in o for o in outs[:-1]) and "8 tool calls" in outs[-1]["error"]


def test_claude_runs_at_most_three_tools_from_one_reply(claude):  # noqa: F811
    uses = [_use("open_page", f"t{i}", page="macro") for i in range(4)]
    claude.script += [_calls(*uses), _answer("Opened.")]
    out = chat.reply(_Db(), [{"role": "user", "content": "open macro four times"}])
    results = claude.sent[1][-1]["content"]
    assert len(out["actions"]) == 3 and len(results) == 4 and results[3]["is_error"] and "At most 3" in results[3]["content"]


def test_groq_runs_at_most_three_tools_from_one_reply():
    four = SimpleNamespace(content="", tool_calls=[SimpleNamespace(id=f"c{i}", function=SimpleNamespace(name="open_page", arguments='{"page": "macro"}'))
                                                   for i in range(4)])
    out = chat.reply(_Db(), [{"role": "user", "content": "x"}], _Model(four, _says("Opened.")))
    assert len(out["actions"]) == 3


# ── figures must come from a tool ──────────────────────────────────────────────────────────────
def test_a_figure_no_tool_returned_is_sent_back_once_and_a_corrected_answer_goes_out(claude, monkeypatch):  # noqa: F811
    claude.script += [_answer("TCS trades at 4,123.50."), _calls(_use("live_quote", stock="TCS")), _answer("TCS is at 3,980.10.")]
    monkeypatch.setattr(tools, "LLMChatAgent", lambda: SimpleNamespace(quote=lambda s: "Price: ₹3,980.10"))
    out = chat.reply(_Db(), [{"role": "user", "content": "tcs price"}])
    assert "[app check]" in claude.sent[1][-1]["content"] and "4,123.50" in claude.sent[1][-1]["content"]
    assert out["reply"] == "TCS is at 3,980.10."


def test_a_figure_still_unchecked_after_one_retry_is_marked_not_hidden(claude):  # noqa: F811
    claude.script += [_answer("Nifty is at 26,100."), _answer("Nifty is at 26,100.")]
    out = chat.reply(_Db(), [{"role": "user", "content": "nifty"}])
    assert out["reply"] == "Nifty is at 26,100.\n(Not from the app's data: 26,100.)" and len(claude.sent) == 2


def test_figures_from_the_conversation_or_rounded_tool_values_pass():
    turn = {**_turn(), "seen": ['{"score": 72.46}']}
    history = [{"role": "user", "content": "is rsi below 30?"}]
    assert chat.unchecked("Its score is 72.5, RSI 30, top 3 of them.", history, turn) == []
    assert chat.unchecked("Its score is 81.", history, turn) == ["81"]


def test_groq_answers_are_checked_too():
    model = _Model(_says("Up 12.5% this year."), _says("I don't have that figure."))
    assert chat.reply(_Db(), [{"role": "user", "content": "x"}], model)["reply"] == "I don't have that figure."


# ── freshness ──────────────────────────────────────────────────────────────────────────────────
def test_the_note_names_the_date_each_kind_and_anything_older_than_its_policy():
    turn = _turn()
    assert freshness.note(turn) == ""
    freshness.stamp(turn, "prices", "2026-12-04")
    freshness.stamp(turn, "prices", date(2026, 12, 3))            # the oldest of a kind is shown
    assert freshness.note(turn, today=date(2026, 12, 5)) == "(data as of 3 Dec 2026 to 4 Dec 2026)"
    freshness.stamp(turn, "full_analysis", datetime(2026, 10, 1, 9, tzinfo=timezone.utc))
    assert freshness.note(turn, today=date(2026, 12, 5)) == "(data as of full analysis 1 Oct 2026, prices 3 Dec 2026 to 4 Dec 2026; full analysis older than usual)"
    freshness.stamp(turn, "unknown_kind", "2026-01-01")
    freshness.stamp(turn, "prices", None)
    assert set(turn["as_of"]) == {"prices", "full_analysis"}


def test_an_all_stocks_scan_reply_ends_with_the_price_date_the_code_wrote(monkeypatch):
    monkeypatch.setattr(tools.macd_service, "scan", _macd([_row("TRENT", 0)]))
    monkeypatch.setattr(freshness, "latest_price_day", lambda db: date.today())
    out = chat.reply(_Db(), [{"role": "user", "content": "macd"}], _Model(_groq_calls("macd_scan", crossover="BULLISH"), _says("Here.")))
    assert out["reply"].endswith(f"(data as of {date.today().day} {date.today():%b %Y})")


def test_an_index_scan_is_read_live_so_it_carries_no_date(monkeypatch):
    monkeypatch.setattr(tools.macd_service, "scan", _macd([_row("TRENT", 0)]))
    monkeypatch.setattr(freshness, "latest_price_day", lambda db: (_ for _ in ()).throw(AssertionError("not read")))
    turn = _turn()
    tools.macd_scan(_Db(), turn, "BULLISH", universe="nifty_50")
    assert "as_of" not in turn


# ── 24-hour reuse ──────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("hours, reused", [(23, True), (25, False)])
def test_a_finished_analysis_under_24_hours_old_is_reused(monkeypatch, hours, reused):
    monkeypatch.setattr(tools.fundamental, "start_analysis", lambda req: {"analysis_id": "new"})
    done = SimpleNamespace(id="d", status="COMPLETED", overall_progress=100, completed_at=datetime.now(timezone.utc) - timedelta(hours=hours))
    out = tools.run_full_analysis(_Db(done), _turn(), "TCS")
    assert out.get("already_done", False) is reused and out.get("started", False) is not reused


# ── descriptions ───────────────────────────────────────────────────────────────────────────────
def test_every_description_says_when_to_use_what_it_returns_and_its_side_effects():
    for s in tools.SCHEMAS:
        d = s["function"]["description"]
        assert d.startswith("Use ") and "Returns" in d and ("No side effects" in d or "Side effects:" in d or "Reads only" in d), s["function"]["name"]
