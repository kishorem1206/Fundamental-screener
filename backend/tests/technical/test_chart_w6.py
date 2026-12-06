"""W6: profiles, patterns as indicators, strategies and their backtest, and My scripts (the formula language and its
storage). Rolled-back transactions only."""
import numpy as np
import pytest

from app.technical.chart.studies import STUDIES, Bars, compute, ema
from app.technical.chart.studies_w6 import ScriptError, _rows, backtest, run_script

DAY = 86400.0


def _b(c, o=None, h=None, l=None, v=None, intraday=False, step=DAY):
    c = np.asarray(c, float)
    n = len(c)
    return Bars(1.7e9 + np.arange(n) * step, np.asarray(o if o is not None else c, float), np.asarray(h if h is not None else c + 1, float),
                np.asarray(l if l is not None else c - 1, float), c, np.asarray(v if v is not None else np.full(n, 1000.0), float), intraday)


def _walk(n=400, seed=5, intraday=False):
    rng = np.random.default_rng(seed)
    c = 300 + np.cumsum(rng.normal(0, 3, n))
    o = c + rng.normal(0, 1, n)
    return _b(c, o, np.maximum(o, c) + rng.uniform(0.2, 3, n), np.minimum(o, c) - rng.uniform(0.2, 3, n), rng.uniform(1e5, 4e5, n), intraday, 300 if intraday else DAY)


def test_catalog_tabs():
    tabs = {}
    for s in STUDIES.values():
        tabs.setdefault(s.tab, []).append(s.id)
    assert len(tabs["strategies"]) == 22 and len(tabs["profiles"]) == 8
    assert len([x for x in tabs["patterns"] if x.startswith("chart_")]) == 20 and len([x for x in tabs["patterns"] if x.startswith("cdl_")]) == 42
    assert tabs["scripts"] == ["script"]


def test_backtest_by_hand():
    b = _b([10, 11, 12, 11, 10, 11, 12], o=[10, 10.5, 11.5, 11.5, 10.5, 10.5, 11.5])
    sig = np.array([1, 0, -1, 0, 1, 0, 0])
    got = backtest(b, sig)
    t = got["strategy"]["trades"]
    # long at o[1]=10.5, out at o[3]=11.5 (+1); short at 11.5, out at o[5]=10.5 (+1); long at 10.5 to the last close 12 (open, +1.5)
    assert [(x["side"], x["entry"], x["exit"], x["pnl"]) for x in t] == [("long", 10.5, 11.5, 1.0), ("short", 11.5, 10.5, 1.0), ("long", 10.5, 12.0, 1.5)]
    assert t[-1]["open"] is True
    s = dict(got["strategy"]["summary"])
    assert s["Closed trades"] == "2" and s["Profitable"] == "100.0%" and s["Net profit (1 share)"] == "₹3.50"
    assert "Not a forecast" in got["strategy"]["note"]
    assert [m["text"] for m in got["markers"]] == ["Long", "Exit", "Short", "Exit", "Long"]
    only_long = backtest(b, sig, "long")["strategy"]["trades"]
    assert all(x["side"] == "long" for x in only_long) and len(only_long) == 2


@pytest.mark.parametrize("sid", [s for s in STUDIES if STUDIES[s].tab == "strategies"])
def test_every_strategy_runs(sid):
    out = compute(sid, _walk(), {})
    s = out["strategy"]
    assert len(s["equity"]) == 400 and dict(s["summary"])["Closed trades"].isdigit()
    words = " ".join(v for _, v in s["summary"]).lower() + " " + s["note"].lower()
    assert "buy and hold" not in words.replace("buy and hold (1 share)", "") and " sell" not in words


def test_profile_rows_poc_and_value_area():
    h, l = np.array([10.0, 10.0, 12.0]), np.array([9.0, 9.0, 11.0])
    got = _rows(h, l, np.array([100.0, 100.0, 10.0]), 3)
    assert got["poc"] == pytest.approx(9.5) and got["val"] == pytest.approx(9.0)
    assert sum(r[2] for r in got["rows"]) == pytest.approx(210)
    tpo = _rows(np.array([10.0, 11.0]), np.array([9.0, 10.0]), np.ones(2), 2, ["A", "B"])
    assert [r[3] for r in tpo["rows"]] == ["A", "AB"] or [r[3] for r in tpo["rows"]] == ["AB", "B"]


def test_profiles_run():
    w = _walk(intraday=True)
    for sid in ("tpo", "session_tpo", "session_vp", "session_vp_hd", "periodic_vp", "visible_vp", "fixed_range_vp_ind", "auto_anchored_vp"):
        out = compute(sid, w, {})
        assert out["profiles"] and all(p["val"] <= p["poc"] <= p["vah"] for p in out["profiles"]), sid
    assert any(len(r[3]) > 1 for r in compute("session_tpo", w, {})["profiles"][-1]["rows"])


def test_patterns_as_indicators():
    from tests.technical.test_chart_patterns import FIXTURES, arrays
    o, h, l, c, v = arrays(FIXTURES["hammer"][0])
    b = Bars(1.7e9 + np.arange(len(c)) * DAY, o, h, l, c, v, False)
    assert [m["text"] for m in compute("cdl_hammer", b, {})["markers"]] == ["Hammer"]
    assert compute("cdl_all", b, {})["markers"]
    assert "markers" in compute("chart_all", _walk(), {})


def test_script_language():
    w = _walk()
    got = run_script("fast = ema(close, 10)\nslow = ema(close, 30)\nplot diff = fast - slow", w)
    np.testing.assert_allclose(got["diff"], ema(w.c, 10) - ema(w.c, 30), equal_nan=True)
    got = run_script("(high + low) / 2 - hl2", w)
    assert np.nanmax(np.abs(got["value"])) < 1e-9
    got = run_script("plot up = close > prev(close, 1) ? 1 : 0; plot x = max(close, open) >= close && 1", w)
    assert set(np.unique(got["up"][1:])) <= {0.0, 1.0} and np.nanmin(got["x"]) == 1
    assert run_script("plot r = rsi(close, 14)", w)["r"][-1] == pytest.approx(STUDIES["rsi"].fn(w, {"length": 14})["lines"]["rsi"][-1], rel=1e-6)
    for bad, msg in [("close +", "unexpected end"), ("foo(close)", "unknown function"), ("sma(close, 5000)", "1–1000"), ("close.__class__", "unexpected"),
                     ("open = 1", "built-in"), ("x" * 2100, "at most"), ("__import__('os')", "unexpected")]:
        with pytest.raises(ScriptError, match=msg):
            run_script(bad, w)


def test_script_study_and_pane():
    out = compute("script", _walk(), {"code": "plot m = sma(close, 5)", "pane": "price", "name": "mine"})
    assert out["pane"] == "price" and "m" in out["lines"]


def test_scripts_saved_per_user(db):
    from app.technical.chart import store
    from tests.technical.test_chart_store import _two_users
    a, b = _two_users(db)
    saved = store.save_script(db, a, "zz test", "plot d = close - sma(close, 20)", "own")
    assert saved["plots"] == ["d"]
    assert any(s["name"] == "zz test" for s in store.list_scripts(db, a))
    assert not any(s["name"] == "zz test" for s in store.list_scripts(db, b))
    with pytest.raises(ValueError):
        store.save_script(db, a, "zz bad", "close +", "own")
    assert store.delete_script(db, a, "zz test") and not store.delete_script(db, b, "zz test")


def test_script_endpoints():
    from fastapi.testclient import TestClient

    from app.main import app
    c = TestClient(app)
    assert c.post("/api/technical/chart/scripts/check", json={"code": "plot a = close"}).json() == {"ok": True, "plots": ["a"]}
    assert c.post("/api/technical/chart/scripts/check", json={"code": "nope("}).json()["ok"] is False
    r = c.put("/api/technical/chart/scripts", json={"name": "zz-endpoint", "code": "plot a = ema(close, 5)", "pane": "price"})
    try:
        assert r.status_code == 200 and any(s["name"] == "zz-endpoint" for s in c.get("/api/technical/chart/scripts").json()["scripts"])
    finally:
        assert c.delete("/api/technical/chart/scripts/zz-endpoint").json()["deleted"]
