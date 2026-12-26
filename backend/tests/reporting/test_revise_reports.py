"""The batch of corrected revisions (scripts/report_ui/revise_reports.py): held to the free limits, taken up where it stopped, nothing written over.
No model is asked and no report is drawn."""
import json

import httpx
import openai
import pytest

from app.reporting import facts as F
from scripts.report_ui import revise_reports as R

FACTS = F.build({"latest_fy": "FY2026", "revenue_series": {"FY2025": 1e9, "FY2026": 2e9}, "pat_series": {"FY2025": 2e8, "FY2026": 4e8}}, {"overall": 70.0}, None, [])
ANSWER = {"choose": {"growth_outlook": ["net_profit.year"]}, "reading": {}}
OK = [{"model": "m", "code": "OK", "detail": None, "seconds": 0.1}]


class Client:
    _model, _second_model = R.FREE


@pytest.fixture()
def batch(tmp_path, monkeypatch):
    """INPUTS with one report, `revise` without the database, and a count of what a model was asked."""
    inputs = tmp_path / "in"
    inputs.mkdir()
    (inputs / "FA-2026-000900.json").write_text(json.dumps({"analysis": {"company_info": {"symbol": "X"}, "scores": {"overall": 70.0}}, "bundle": {}}))
    state = {"asked": 0, "answer": ANSWER, "price": 1.0}

    class Db:
        def execute(self, q): assert "read only" in str(q)
        def rollback(self): pass
        def close(self): pass

    def fake(db, payload, choose):
        log: list = []
        full = {**payload["analysis"], "price": state["price"]}
        full, _ = R.revise.commentary(db, {**full, "ai_analysis": None}, {}, log, choose)
        return {"analysis": {**full, "consistency": {"repeated": 1, "matches": 1, "discrepancies": 0}}, "bundle": {}}, log

    def ask(client, company, facts, scores):
        state["asked"] += 1
        return {"answer": state["answer"], "model": "m" if state["answer"] else None, "tokens": 9, "tries": OK if state["answer"] else [{"model": "m", "code": "RATE_LIMITED", "detail": "x", "seconds": 0}]}

    monkeypatch.setattr(R, "get_db", Db)
    monkeypatch.setattr(R.revise, "revise", fake)
    monkeypatch.setattr(F, "of_report", lambda *a: FACTS)
    monkeypatch.setattr(R.narrative, "ask", ask)
    return lambda client=Client(): R.one(inputs / "FA-2026-000900.json", tmp_path / "out", client, {}), state, tmp_path / "out"


def test_a_second_run_asks_nothing_and_writes_nothing(batch):
    go, state, out = batch
    first = go()
    assert first["status"] == "COMPLETE" and first["revision"] == "r1" and first["model"]["answered"] == "m" and first["scores"]["same"]
    before = {p: p.stat().st_mtime_ns for p in out.rglob("*.*")}
    assert go() == first and state["asked"] == 1 and {p: p.stat().st_mtime_ns for p in out.rglob("*.*")} == before


def test_a_correction_is_a_new_revision_and_asks_nothing_again(batch):
    go, state, out = batch
    go()
    state["price"] = 2.0
    assert go()["revision"] == "r2" and state["asked"] == 1 and (out / "FA-2026-000900/r1/manifest.json").exists()


def test_no_answer_is_marked_incomplete_and_made_good_by_the_next_run(batch):
    go, state, out = batch
    state["answer"] = None
    first = go()
    assert first["status"] == "INCOMPLETE" and first["revision"] == "r1" and not list((out / "answers").glob("*")) if (out / "answers").exists() else first["status"] == "INCOMPLETE"
    assert R._read(out / "FA-2026-000900/r1/payload.json.gz")["analysis"]["ai_analysis"]["growth_outlook"]       # the rules' statements stand meanwhile
    state["answer"] = ANSWER
    assert go()["revision"] == "r1" and go()["status"] == "COMPLETE" and state["asked"] == 2


def test_what_was_refused_is_in_the_manifest_and_not_in_the_report(batch):
    go, state, out = batch
    state["answer"] = {**ANSWER, "reading": {"growth_outlook": "Net profit fell."}}
    m = go()
    assert [x["text"] for x in m["commentary"]["rejected"]] == ["Net profit fell."]
    assert "Net profit fell" not in json.dumps(R._read(out / "FA-2026-000900/r1/payload.json.gz"))


# ── the limits ──
def _paced(monkeypatch, *answers):
    waited: list[float] = []
    clock = [0.0]
    monkeypatch.setattr(R.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(R.time, "sleep", lambda s: (waited.append(s), clock.__setitem__(0, clock[0] + s)))
    gates = {m: R.Gate(m) for m in R.FREE}
    todo = list(answers)

    class Raw:
        def __init__(self, headers): self.headers = headers
        def parse(self): return type("A", (), {"usage": None, "choices": [type("C", (), {"message": type("M", (), {"content": "{}"})})]})

    class Fake:
        chat = completions = with_raw_response = property(lambda s: s)
        def with_options(self, **k): return self
        def create(self, **k):
            a = todo.pop(0)
            if isinstance(a, BaseException):
                raise a
            return Raw(a)

    c = R.Paced(*R.FREE, gates)
    return lambda: c._answer(Fake(), R.FREE[0], False, None, {}), gates[R.FREE[0]], waited


def _limited(after):
    return openai.RateLimitError("limit", response=httpx.Response(429, headers={"retry-after": after}, request=httpx.Request("POST", "https://x")), body=None)


def test_a_minutes_limit_is_waited_for_and_a_days_limit_is_not(monkeypatch):
    go, gate, waited = _paced(monkeypatch, _limited("12"), {"x-ratelimit-limit-tokens": "8000", "x-ratelimit-remaining-tokens": "100", "x-ratelimit-reset-tokens": "45.5s"}, {}, _limited("3600"))
    assert go() == "{}" and gate.calls == 2 and gate.waits == 1
    go()
    assert 45.5 in [round(w, 1) for w in waited]       # no call before the room is back
    with pytest.raises(openai.RateLimitError):
        go()
    calls = gate.calls
    with pytest.raises(openai.RateLimitError):
        go()
    assert gate.calls == calls                         # the day's limit: not asked again


def test_a_paid_tier_stops_the_batch(monkeypatch):
    go, *_ = _paced(monkeypatch, {"x-ratelimit-limit-tokens": "250000"})
    with pytest.raises(R.NotFree):
        go()
    assert not issubclass(R.NotFree, Exception)


@pytest.mark.parametrize("said, seconds", [("7.66s", 7.66), ("2m59.56s", 179.56), ("1h2m3s", 3723), ("120ms", 0.12), ("20", 20), (None, 0)])
def test_the_waits_groq_names(said, seconds):
    assert R._seconds(said) == pytest.approx(seconds)


def test_the_risk_line_follows_the_values_of_the_methods():
    from app.reporting import revise

    line = "The valuation methods span ₹240 to ₹1,144 a share: the answer depends on the method chosen."
    deep = lambda **base: {"valuation": {"base": base}, "risks": [{"kind": "Valuation uncertainty", "severity": "High", "text": line}, {"kind": "Thin disclosure", "severity": "Low", "text": "x"}]}
    log: list = []
    same = deep(dcf=240.1, sotp=None, relative=1144.2)
    revise._methods_apart(same, log)
    assert same["risks"][0]["text"] == line and not log
    moved = deep(dcf=240.1, sotp=None, relative=1103.2)
    revise._methods_apart(moved, log)
    assert "₹240 to ₹1,103" in moved["risks"][0]["text"] and moved["risks"][0]["severity"] == "High" and len(log) == 1
    near = deep(dcf=1000.0, sotp=None, relative=1100.0)
    revise._methods_apart(near, log)
    assert [r["kind"] for r in near["risks"]] == ["Thin disclosure"]
