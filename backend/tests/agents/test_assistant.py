"""The assistant (app/agents/assistant/). Offline: a fake model and fake data, no Groq and no real analysis."""
import json
from datetime import datetime, timezone
from types import SimpleNamespace

from app.agents.assistant import chat, tools
from app.config import config

_STOCKS = [("NSE:HCLTECH", "HCLTECH", "HCL Technologies Ltd."), ("NSE:HCL-INSYS", "HCL-INSYS", "HCL Infosystems Limited"), ("NSE:VADILALIND", "VADILALIND", "Vadilal Inds."),
           ("NSE:VADILENT", "VADILENT", "Vadilal Enterprises Limited"), ("NSE:TCS", "TCS", "Tata Consultancy Services Ltd."), ("NSE:PETRONET", "PETRONET", "Petronet LNG Ltd.")]


class _Db:
    def __init__(self, latest=None):
        self.stocks = [SimpleNamespace(id=i, symbol=s, company_name=n, sector="IT", is_active=True) for i, s, n in _STOCKS]
        self.latest = latest

    def query(self, *a):
        return self

    def filter(self, *a):
        return self

    def order_by(self, *a):
        return self

    def all(self):
        return self.stocks

    def first(self):
        return self.latest


def _names(db, text):
    return [s.symbol for s in tools.match(db, text)]


def test_a_spoken_name_finds_its_stock():
    db = _Db()
    assert _names(db, "HCL Tech") == ["HCLTECH"] and _names(db, "tcs") == ["TCS"] and _names(db, "Tata Consultancy") == ["TCS"] and _names(db, "Petro net") == ["PETRONET"]
    assert _names(db, "HCL Technologies") == ["HCLTECH"] and _names(db, "Vadilal Industries") == ["VADILALIND"]


def test_a_name_that_fits_two_stocks_must_be_asked_about():
    assert set(_names(_Db(), "Vadilal")) == {"VADILALIND", "VADILENT"}
    found, problem = tools._one(_Db(), "HCL")
    assert found is None and len(problem["need_choice"]) == 2


def _turn():
    return {"actions": [], "analyses": 0, "blocks": []}


def test_an_analysis_starts_only_for_a_certain_stock(monkeypatch):
    started = []
    monkeypatch.setattr(tools.fundamental, "start_analysis", lambda req: started.append(req.stock_id) or {"analysis_id": "a1"})
    turn = _turn()
    assert "need_choice" in tools.run_full_analysis(_Db(), turn, "Vadilal") and not started
    assert tools.run_full_analysis(_Db(), turn, "HCL Tech")["started"] and started == ["NSE:HCLTECH"]
    assert turn["actions"][0]["analysis_id"] == "a1"


def test_one_message_cannot_start_more_than_the_limit(monkeypatch):
    started = []
    monkeypatch.setattr(tools.fundamental, "start_analysis", lambda req: started.append(req.stock_id) or {"analysis_id": "a"})
    turn = _turn()
    replies = [tools.run_full_analysis(_Db(), turn, s) for s in ("HCL Tech", "TCS", "Petronet")]
    assert len(started) == tools.MOST_ANALYSES and "error" in replies[-1]


def test_a_running_or_finished_analysis_is_not_repeated(monkeypatch):
    monkeypatch.setattr(tools.fundamental, "start_analysis", lambda req: (_ for _ in ()).throw(AssertionError("must not start")))
    running = SimpleNamespace(id="r", status="RUNNING", overall_progress=40, completed_at=None)
    done = SimpleNamespace(id="d", status="COMPLETED", overall_progress=100, completed_at=datetime.now(timezone.utc))
    assert tools.run_full_analysis(_Db(running), _turn(), "HCL Tech")["already_running"]
    assert tools.run_full_analysis(_Db(done), _turn(), "HCL Tech")["already_done"]


def test_asking_again_after_a_finished_run_does_run(monkeypatch):
    monkeypatch.setattr(tools.fundamental, "start_analysis", lambda req: {"analysis_id": "b"})
    done = SimpleNamespace(id="d", status="COMPLETED", overall_progress=100, completed_at=datetime.now(timezone.utc))
    assert tools.run_full_analysis(_Db(done), _turn(), "HCL Tech", again=True)["started"]


def test_the_tool_list_is_closed_and_cannot_touch_orders():
    names = {t["function"]["name"] for t in tools.SCHEMAS}
    assert names == set(tools._RUN) and not [n for n in names if "order" in n or "sql" in n or "trade" in n]
    assert "error" in tools.call(_Db(), _turn(), "place_order", {"symbol": "TCS"})
    assert "error" in tools.call(_Db(), _turn(), "open_page", {"nonsense": 1})


def test_a_page_outside_the_list_is_refused():
    turn = _turn()
    assert "error" in tools.open_page(_Db(), turn, "secret") and not turn["actions"]
    assert tools.open_page(_Db(), turn, "macro") and turn["actions"][0]["page"] == "macro"


class _Model:
    """Plays back the model's replies, and fails when told to."""

    def __init__(self, *steps, limited=()):
        self.steps, self.limited, self.used = list(steps), set(limited), []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, model, **kw):
        self.used.append(model)
        if model in self.limited:
            raise chat.RateLimitError("limit", response=SimpleNamespace(request=None, status_code=429, headers={}), body=None)
        return SimpleNamespace(choices=[SimpleNamespace(message=self.steps.pop(0))])


def _says(text):
    return SimpleNamespace(content=text, tool_calls=None)


def _calls(tool, **arguments):
    return SimpleNamespace(content="", tool_calls=[SimpleNamespace(id="c1", function=SimpleNamespace(name=tool, arguments=json.dumps(arguments)))])


def test_the_loop_runs_a_tool_then_answers():
    out = chat.reply(_Db(), [{"role": "user", "content": "open macro"}], _Model(_calls("open_page", page="macro"), _says("**Done**, opened it.")))
    assert {k: out[k] for k in ("reply", "actions")} == {"reply": "Done, opened it.", "actions": [{"type": "page", "page": "macro", "label": "Market & Macro"}]}
    assert [s["tool"] for s in out["steps"]] == ["open_page"] and out["blocks"] == []   # phase 12: the steps that ran, no blocks for a page


def test_a_rate_limit_moves_to_the_next_model():
    model = _Model(_says("Hello."), limited=[config.llm_model])
    assert chat.reply(_Db(), [{"role": "user", "content": "hi"}], model)["reply"] == "Hello."
    assert model.used == [config.llm_model, config.assistant_fallback_model]


def test_the_loop_cannot_run_forever():
    model = _Model(*[_calls("find_stock", name="TCS") for _ in range(9)])
    assert "could not" in chat.reply(_Db(), [{"role": "user", "content": "x"}], model)["reply"] and len(model.used) == chat._ROUNDS


def _macd(rows, screened=2600):
    return lambda **kw: {"total_matched": len(rows), "stocks_screened": screened, "results": rows, "asked": kw}


def _row(symbol, ago, macd=-5.0):
    return {"symbol": symbol, "company_name": symbol.title(), "last_crossover_bars_ago": ago, "histogram": 1.0, "macd": macd, "signal_line": macd - 1}


def test_a_macd_scan_defaults_to_every_stock_and_asks_for_exactly_what_was_said(monkeypatch):
    asked = {}
    monkeypatch.setattr(tools.macd_service, "scan", lambda **kw: asked.update(kw) or _macd([_row("BEL", 1)])(**kw))
    turn = _turn()
    assert tools.macd_scan(_Db(), turn, "BULLISH_BELOW_ZERO", 3)["matched"] == 1
    assert asked["universe"] == "ALL_STOCKS" and asked["cross_filters"] == ["BULLISH_BELOW_ZERO"] and asked["cross_bars"] == 2 and asked["limit"] == 5000


def test_the_result_says_what_was_scanned_and_the_nearest_crossover_comes_first(monkeypatch):
    monkeypatch.setattr(tools.macd_service, "scan", _macd([_row("OLDER", 2), _row("NEWEST", 0)]))
    turn = _turn()
    tools.macd_scan(_Db(), turn, "BULLISH_BELOW_ZERO", 3)
    text = turn["blocks"][0]
    assert "2 of 2,600 stocks" in text and "below zero" in text and "All Stocks" in text and text.index("NEWEST") < text.index("OLDER")


def test_a_long_result_says_how_many_more_there_are(monkeypatch):
    monkeypatch.setattr(tools.macd_service, "scan", _macd([_row(f"S{i}", 0) for i in range(tools._MOST_SHOWN + 5)]))
    turn = _turn()
    tools.macd_scan(_Db(), turn, "BULLISH", 3)
    assert "and 5 more" in turn["blocks"][0]


def test_a_named_index_is_respected_and_nonsense_is_refused(monkeypatch):
    asked = {}
    monkeypatch.setattr(tools.macd_service, "scan", lambda **kw: asked.update(kw) or _macd([])(**kw))
    tools.macd_scan(_Db(), _turn(), "BULLISH", 3, "nifty_50")
    assert asked["universe"] == "NIFTY_50" and "error" in tools.macd_scan(_Db(), _turn(), "SIDEWAYS") and "error" in tools.macd_scan(_Db(), _turn(), "BULLISH", 3, "moon")


def test_the_model_cannot_restate_a_computed_result(monkeypatch):
    monkeypatch.setattr(tools.macd_service, "scan", _macd([_row("TRENT", 0)]))
    model = _Model(_calls("macd_scan", crossover="BULLISH_BELOW_ZERO"), _says("TRENT is the best stock, all below zero!"))
    out = chat.reply(_Db(), [{"role": "user", "content": "scan"}], model)
    assert "best stock" not in out["reply"] and "TRENT" in out["reply"]


def test_technical_scans_default_to_every_stock(monkeypatch):
    seen = {}
    monkeypatch.setattr(tools.LLMChatAgent, "screen", lambda self, text, universe: seen.update(universe=universe) or "**Screen Results**")
    turn = _turn()
    tools.technical_scan(_Db(), turn, "oversold")
    assert seen["universe"] == "ALL_STOCKS" and turn["blocks"] == ["**Screen Results**"]
    tools.technical_scan(_Db(), turn, "oversold", "nifty_50")
    assert seen["universe"] == "NIFTY_50"


def _div(symbol, age, strength=50.0):
    return {"symbol": symbol, "company_name": symbol.title(), "divergence_age": age, "strength_score": strength, "pivot1_price": 100.0, "pivot2_price": 90.0, "pivot1_rsi": 25.0, "pivot2_rsi": 32.0}


def test_divergence_and_macd_must_both_hold_for_a_stock(monkeypatch):
    monkeypatch.setattr(tools.rsi_divergence_service, "scan", lambda **kw: {"divergences": [_div("BOTH", 3), _div("ONLYDIV", 3)], "stocks_screened": 2600})
    monkeypatch.setattr(tools.macd_service, "scan", _macd([_row("BOTH", 1), _row("ONLYMACD", 0)]))
    turn = _turn()
    assert tools.rsi_divergence_scan(_Db(), turn, macd_crossover="BULLISH_BELOW_ZERO")["matched"] == 1
    assert "BOTH" in turn["blocks"][0] and "ONLYDIV" not in turn["blocks"][0] and "ONLYMACD" not in turn["blocks"][0]


def test_divergence_scan_defaults_to_every_stock_and_its_window_cannot_go_below_the_confirming_candles(monkeypatch):
    asked = {}
    monkeypatch.setattr(tools.rsi_divergence_service, "scan", lambda **kw: asked.update(kw) or {"divergences": [], "stocks_screened": 2600})
    tools.rsi_divergence_scan(_Db(), _turn(), within_bars=1)
    assert asked["universe"] == "ALL_STOCKS" and asked["max_recency_bars"] == tools._CONFIRM_BARS and asked["limit"] == 5000 and asked["div_types"] == ["REGULAR_BULLISH"]


def test_a_stock_with_two_divergences_is_listed_once(monkeypatch):
    monkeypatch.setattr(tools.rsi_divergence_service, "scan", lambda **kw: {"divergences": [_div("TWICE", 3), _div("TWICE", 7)], "stocks_screened": 2600})
    turn = _turn()
    assert tools.rsi_divergence_scan(_Db(), turn)["matched"] == 1

