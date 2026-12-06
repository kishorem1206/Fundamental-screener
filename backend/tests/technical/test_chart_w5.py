"""W5: the full built-in indicator list (app/technical/chart/studies_more.py). Hand-worked values, causality for every
line study, indicators applied to another indicator, breadth on an index, counts-only wording, and the route's new
outputs (segments, markers, table)."""
import math

import numpy as np
import pytest

from app.technical.chart.studies import STUDIES, Bars, compute, sma
from app.technical.chart.studies_more import pivot_levels

DAY = 86400.0


def _bars(c, h=None, l=None, o=None, v=None, intraday=False, step=DAY):
    c = np.asarray(c, dtype=float)
    n = len(c)
    return Bars(1.7e9 + np.arange(n) * step, np.asarray(o if o is not None else c, float), np.asarray(h if h is not None else c + 1, float),
                np.asarray(l if l is not None else c - 1, float), c, np.asarray(v if v is not None else np.full(n, 1000.0), float), intraday)


def _walk(n=320, seed=3, intraday=False):
    rng = np.random.default_rng(seed)
    c = 500 + np.cumsum(rng.normal(0, 4, n))
    o = c + rng.normal(0, 1.5, n)
    h = np.maximum(o, c) + rng.uniform(0.2, 4, n)
    l = np.minimum(o, c) - rng.uniform(0.2, 4, n)
    v = rng.uniform(1e5, 5e5, n)
    return _bars(c, h, l, o, v, intraday, step=300 if intraday else DAY)


NEW = [sid for sid in STUDIES if STUDIES[sid].fn.__module__.endswith("studies_more")]
CTX = {"correlation", "correlation_log", "rel_strength", "ad_line", "ad_ratio", "ad_ratio_bars", "cvi"}
WINDOWED = {"vap"}                       # reads the first visible candle, by design


def test_the_list_is_complete():
    assert len(NEW) >= 90, len(NEW)
    assert len(STUDIES) >= 120
    groups = {STUDIES[s].group for s in NEW}
    assert {"Moving averages", "Trend", "Pivots", "Auto drawings", "Momentum", "Volatility", "Volume", "Breadth", "Other", "Rob Booker"} <= groups


@pytest.mark.parametrize("sid", [s for s in NEW if s not in CTX])
def test_runs_and_is_causal(sid):
    s = STUDIES[sid]
    b = _walk(intraday=s.intraday_only)
    out = compute(sid, b, {})
    series = {**out.get("lines", {}), **out.get("histogram", {})}
    for k, arr in series.items():
        assert len(arr) == len(b.c), (sid, k)
    if sid in WINDOWED or not series:
        return
    k = len(b.c) - 40                     # the same study on a shorter history agrees on every earlier candle
    short = Bars(b.t[:k], b.o[:k], b.h[:k], b.l[:k], b.c[:k], b.v[:k], b.intraday)
    part = compute(sid, short, {})
    for name, arr in {**part.get("lines", {}), **part.get("histogram", {})}.items():
        np.testing.assert_allclose(arr, series[name][:k], rtol=1e-9, atol=1e-9, equal_nan=True, err_msg=f"{sid}.{name}")


def test_pivot_levels_by_hand():
    t = pivot_levels("traditional", 110, 90, 100, 95)
    assert t == {"P": 100, "R1": 110, "S1": 90, "R2": 120, "S2": 80, "R3": 130, "S3": 70}
    f = pivot_levels("fibonacci", 110, 90, 100, 95)
    assert f["R1"] == pytest.approx(107.64) and f["S2"] == pytest.approx(87.64) and f["R3"] == 120
    c = pivot_levels("camarilla", 110, 90, 100, 95)
    assert c["R1"] == pytest.approx(100 + 22 / 12) and c["S4"] == pytest.approx(89)
    w = pivot_levels("woodie", 110, 90, 100, 96)
    assert w["P"] == pytest.approx((110 + 90 + 192) / 4)
    assert pivot_levels("dm", 110, 90, 100, 95)["P"] == pytest.approx((2 * 110 + 90 + 100) / 4)    # close above open


def test_hand_values():
    rising = _bars(np.arange(1, 61, dtype=float) * 10)
    assert compute("cmo", rising, {"length": 9})["lines"]["cmo"][-1] == pytest.approx(100)
    assert compute("rci", rising, {"length": 10})["lines"]["rci"][-1] == pytest.approx(100)
    assert compute("trend_strength", rising, {"length": 14})["lines"]["tsi"][-1] == pytest.approx(1)
    assert compute("momentum", rising, {"length": 10})["lines"]["mom"][-1] == pytest.approx(100)
    assert compute("aroon", rising, {"length": 14})["lines"]["up"][-1] == 100            # a new high on the last candle
    flat = _bars(np.full(60, 250.0))
    for sid in ("alma", "dema", "tema", "smma", "lsma", "mcginley"):
        line = next(iter(compute(sid, flat, {})["lines"].values()))
        assert line[-1] == pytest.approx(250), sid
    growth = _bars(100 * 1.01 ** np.arange(60))
    assert compute("hv", growth, {"length": 10})["lines"]["hv"][-1] == pytest.approx(0, abs=1e-6)
    w = _walk()
    np.testing.assert_allclose(compute("vwma", _bars(w.c), {"length": 20})["lines"]["vwma"], sma(w.c, 20), equal_nan=True)
    env = compute("envelope", w, {"length": 20, "percent": 10})["lines"]
    np.testing.assert_allclose(env["upper"], sma(w.c, 20) * 1.1, equal_nan=True)
    bop = compute("bop", _bars([10, 10], h=[12, 12], l=[8, 8], o=[9, 11]), {"length": 1})["lines"]["bop"]
    assert list(bop) == [0.25, -0.25]
    hl = compute("hilo52", w, {})["lines"]
    assert hl["high_52w"][-1] == pytest.approx(w.h[-365:].max()) and hl["low_52w"][-1] == pytest.approx(w.l[-365:].min())


def test_an_indicator_applied_to_another():
    w = _walk()
    rsi = compute("rsi", w, {"length": 14})["lines"]["rsi"]
    got = compute("sma", w, {"length": 5, "source": {"study": "rsi", "params": {"length": 14}, "line": "rsi"}})
    np.testing.assert_allclose(got["lines"]["sma"], sma(rsi, 5), equal_nan=True)
    assert got["params"]["source"]["study"] == "rsi"
    with pytest.raises(ValueError):
        compute("sma", w, {"source": {"study": "nope"}})


def test_drawings_markers_and_tables():
    w = _walk()
    z = compute("zigzag", w, {"deviation": 3, "depth": 6})
    assert len(z["segments"]) >= 3 and all(s["t0"] < s["t1"] for s in z["segments"])
    piv = compute("pivots_std", w, {"type": "camarilla", "period": "M", "back": 3})["segments"]
    assert {s["text"].split()[0] for s in piv} == {"P", "R1", "S1", "R2", "S2", "R3", "S3", "R4", "S4"}
    assert compute("fractals", w, {})["markers"]
    perf = dict(compute("performance", w, {})["table"])
    assert "1W" in perf and perf["1W"].endswith("%")


def test_ratings_are_counts_never_buy_or_sell():
    out = compute("ratings", _walk(), {})
    text = " ".join(v for _, v in out["table"]).lower() + " " + " ".join(STUDIES[s].label.lower() + " " + STUDIES[s].note.lower() for s in STUDIES)
    assert "of 15" in text and "of 11" in text
    assert not any(w in text.split() for w in ("buy", "sell", "strong_buy", "strong_sell"))


def test_breadth_on_nifty_50(db):
    from datetime import datetime

    from app.technical.bollinger.sessions import IST
    from app.technical.chart import candles as ch
    from app.technical.chart.sector import resolve
    st = resolve(db, "IDX:Nifty 50")
    full = ch.series(db, st.id, "1D", datetime.now(IST))[-60:]
    b = Bars(np.array([ch.epoch(c.start) for c in full], float), *(np.array([getattr(c, k) for c in full]) for k in ("open", "high", "low", "close")),
             np.full(len(full), math.nan), False, ctx={"db": db, "stock": st, "tf": "1D"})
    bars = compute("ad_ratio_bars", b, {})["histogram"]
    total = bars["advancers"] - bars["decliners"]
    assert total[-1] > 30 and (total <= 51).all()          # about 50 members each day
    with pytest.raises(ValueError):
        compute("ad_line", Bars(b.t, b.o, b.h, b.l, b.c, b.v, False, ctx={"db": db, "stock": resolve(db, "RELIANCE"), "tf": "1D"}), {})


def test_route_returns_segments_markers_tables():
    import json

    from fastapi.testclient import TestClient

    from app.main import app
    c = TestClient(app)
    specs = [{"key": "z", "id": "zigzag", "params": {}}, {"key": "p", "id": "performance", "params": {}}, {"key": "f", "id": "fractals", "params": {}},
             {"key": "s", "id": "sma", "params": {"length": 5, "source": {"study": "rsi", "params": {"length": 14}}}}]
    r = c.get("/api/technical/chart/RELIANCE/indicators", params={"tf": "1D", "specs": json.dumps(specs), "limit": 300})
    assert r.status_code == 200, r.text
    s = r.json()["series"]
    assert s["z"]["segments"] and s["p"]["table"] and s["f"]["markers"] and s["s"]["lines"]["sma"]
