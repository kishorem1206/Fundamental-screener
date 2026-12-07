"""W10: AI range. Facts are computed by the app from stored data, nothing after the range is read, and the write-up
comes from the free models only (never Claude); numbers the model adds are flagged."""
from datetime import datetime

import pytest

from app.technical.bollinger.sessions import IST
from app.technical.chart import ai_range
from app.technical.chart import candles as ch
from app.technical.chart.sector import resolve


@pytest.fixture
def rel(db):
    st = resolve(db, "RELIANCE")
    full = ch.series(db, st.id, "1D", datetime.now(IST))
    return st, full


def test_facts_by_hand(db, rel):
    st, full = rel
    a, z = full[-30], full[-10]
    fs = ai_range.facts(db, st, "1D", ch.epoch(a.start), ch.epoch(z.start))
    assert fs[0]["id"] == "F1" and f"{a.open:,.2f}" in fs[0]["text"] and f"{z.close:,.2f}" in fs[0]["text"]
    assert f"{(z.close / a.open - 1) * 100:+.2f}%" in fs[0]["text"]
    hi = max(c.high for c in full[-30:-9])
    assert f"{hi:,.2f}" in fs[1]["text"]
    assert all(f["source"] for f in fs)
    # nothing after the range: a later close never appears in the facts
    later = {f"{c.close:,.2f}" for c in full[-9:]} - {f"{c.close:,.2f}" for c in full[:-9]}
    assert not any(x in f["text"] for f in fs for x in later)
    with pytest.raises(ValueError):
        ai_range.facts(db, st, "1D", ch.epoch(z.start), ch.epoch(z.start))


def test_check_answer():
    fs = [{"id": "F1", "text": "closed 1,341.60 (+2.88%)"}, {"id": "F2", "text": "RSI(14) 53.7"}]
    assert ai_range.check_answer("It closed at 1,341.60, up 2.88% [F1]; RSI 53.7 [F2].", fs) == []
    probs = ai_range.check_answer("It will reach 1,500 [F1] [F9].", fs)
    assert "number not in the facts: 1,500" in probs and "cites a fact that does not exist: F9" in probs


def test_explain_free_models_only(db, rel, monkeypatch):
    import app.llm.client as client
    st, full = rel
    monkeypatch.setattr(client.config, "llm_primary", "claude", raising=False)
    monkeypatch.setattr(client, "_ask_claude", lambda *a, **k: (_ for _ in ()).throw(AssertionError("Claude must not be called")))
    seen = {}

    def fake(result, system, user, **k):
        seen["user"] = user
        result.text, result.provider = "The price rose over the range [F1].", "groq"
    monkeypatch.setattr(client, "_ask_groq", fake)
    out = ai_range.explain(db, st, "1D", ch.epoch(full[-30].start), ch.epoch(full[-10].start), "explain")
    assert out["provider"] == "groq" and out["answer"].endswith("[F1].") and out["problems"] == []
    assert "[F1]" in seen["user"] and "Never recommend" in ai_range.SYSTEM
    with pytest.raises(ValueError):
        ai_range.explain(db, st, "1D", ch.epoch(full[-30].start), ch.epoch(full[-10].start), "predict")


def test_round_bracket_citations_normalised(db, rel, monkeypatch):
    import app.llm.client as client
    st, full = rel
    monkeypatch.setattr(client, "_ask_groq", lambda result, *a, **k: (setattr(result, "text", "Rose (F1) and (F2, F3)."), setattr(result, "provider", "ollama")))
    out = ai_range.explain(db, st, "1D", ch.epoch(full[-30].start), ch.epoch(full[-10].start), "explain")
    assert out["answer"] == "Rose [F1] and [F2, F3]."
