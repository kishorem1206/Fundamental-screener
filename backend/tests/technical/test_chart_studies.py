"""Chart indicator library (app/technical/chart/studies.py, /api/technical/chart/{symbol}/indicators)."""
import math
from datetime import datetime

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.technical.bollinger.sessions import IST
from app.technical.chart import studies as st
from app.technical.chart.studies import Bars, compute

NaN = math.nan


def bars(c, h=None, l=None, o=None, v=None, intraday=False, t=None):
    c = np.array(c, dtype=float)
    n = len(c)
    return Bars(np.array(t if t is not None else [86400 * i for i in range(n)], dtype=float), np.array(o if o is not None else c, dtype=float),
                np.array(h if h is not None else c, dtype=float), np.array(l if l is not None else c, dtype=float), c,
                np.array(v if v is not None else [1.0] * n, dtype=float), intraday)


def close(a, b, tol=1e-9):
    return all((math.isnan(x) and math.isnan(y)) or abs(x - y) <= tol for x, y in zip(a, b))


# ── hand-worked values ───────────────────────────────────────────────────────────────────────────────────────────
def test_sma_wma_roc_by_hand():
    b = bars([1, 2, 3, 4, 5])
    assert close(compute("sma", b, {"length": 3})["lines"]["sma"], [NaN, NaN, 2, 3, 4])
    assert close(compute("wma", b, {"length": 3})["lines"]["wma"], [NaN, NaN, (1 + 4 + 9) / 6, (2 + 6 + 12) / 6, (3 + 8 + 15) / 6])
    assert close(compute("roc", b, {"length": 2})["lines"]["roc"], [NaN, NaN, 200.0, 100.0, 100 * (5 / 3 - 1)])


def test_donchian_williams_by_hand():
    b = bars([5, 6, 7], h=[6, 8, 7.5], l=[4, 5, 6])
    d = compute("donchian", b, {"length": 2})["lines"]
    assert close(d["upper"], [NaN, 8, 8]) and close(d["lower"], [NaN, 4, 5]) and close(d["middle"], [NaN, 6, 6.5])
    w = compute("willr", b, {"length": 2})["lines"]["willr"]
    assert close(w, [NaN, -100 * (8 - 6) / 4, -100 * (8 - 7) / 3])


def test_obv_and_pivots_by_hand():
    b = bars([10, 11, 10.5, 12], v=[100, 200, 50, 80], h=[10.5, 11.5, 11, 12.5], l=[9.5, 10.5, 10, 11.5])
    assert close(compute("obv", b, {})["lines"]["obv"], [0, 200, 150, 230])
    p = compute("pivots", b, {})["lines"]
    pv = (10.5 + 9.5 + 10) / 3
    assert close([p["p"][1]], [pv]) and close([p["r1"][1]], [2 * pv - 9.5]) and close([p["s1"][1]], [2 * pv - 10.5])


def test_session_vwap_resets_each_day():
    t = [0, 300, 86400, 86700]            # two candles on each of two days
    b = bars([10, 12, 20, 22], h=[10, 12, 20, 22], l=[10, 12, 20, 22], v=[1, 3, 2, 2], intraday=True, t=t)
    vw = compute("vwap", b, {})["lines"]["vwap"]
    assert close(vw, [10, (10 + 36) / 4, 20, 21])
    with pytest.raises(ValueError):
        compute("vwap", bars([1, 2, 3]), {})


def test_stochastic_and_cci_known_shapes():
    up = bars(list(range(1, 31)))
    k = compute("stoch", up, {})["lines"]["k"]
    assert close(k[13:], [100.0] * 17)                     # a steady rise closes at the top of its range
    cci = compute("cci", up, {"length": 20})["lines"]["cci"]
    assert all(x > 0 for x in cci[19:])


# ── same numbers as the screeners ────────────────────────────────────────────────────────────────────────────────
def test_ema_and_atr_agree_with_the_screener_copies():
    from app.technical.opportunities.structure import ema as s_ema
    from app.technical.trendlines.engine import Bars as TB, atr as t_atr
    rng = np.random.default_rng(7)
    c = 100 + np.cumsum(rng.normal(0, 1, 300))
    h, l = c + rng.uniform(0, 2, 300), c - rng.uniform(0, 2, 300)
    b = bars(c, h=h, l=l)
    assert close(compute("ema", b, {"length": 20})["lines"]["ema"], s_ema(c, 20))
    assert close(compute("atr", b, {"length": 14})["lines"]["atr"], t_atr(TB(np.arange(300), c, h, l, c, np.ones(300)), 14))


def _api_rows(client, path, **params):
    r = client.get(path, params=params)
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.parametrize("tf", ["1D", "1H", "15M"])
def test_rsi_macd_bollinger_equal_the_screener_charts(tf):
    """The chart's RSI, MACD and Bollinger equal what the RSI/MACD and Bollinger screens draw, candle by candle (the
    chart's 1D reaches back further than the screener's 800 days; Wilder/EMA memory makes that difference vanish
    within ~1e-9 long before the compared window)."""
    from app.main import app
    from app.technical.chart.candles import epoch
    client = TestClient(app)
    specs = '[{"key":"r","id":"rsi"},{"key":"m","id":"macd"},{"key":"b","id":"bollinger"}]'
    mine = _api_rows(client, "/api/technical/chart/RELIANCE/indicators", tf=tf, specs=specs, limit=300)["series"]

    def as_t(s):
        dt = datetime.fromisoformat(s)
        return epoch(dt if dt.tzinfo else dt.date()) if "T" in s else epoch(datetime.fromisoformat(s).date())

    rsi = {p["t"]: p["v"] for p in mine["r"]["lines"]["rsi"]}
    macd = {p["t"]: p["v"] for p in mine["m"]["lines"]["macd"]}
    upper = {p["t"]: p["v"] for p in mine["b"]["lines"]["upper"]}
    theirs_rsi = _api_rows(client, "/api/technical/mtf/rsi/chart/RELIANCE", tf=tf, bars=200)["candles"]
    theirs_macd = _api_rows(client, "/api/technical/mtf/macd/chart/RELIANCE", tf=tf, bars=200)["candles"]
    theirs_bb = _api_rows(client, "/api/technical/bollinger/chart/RELIANCE", tf=tf, bars=200)["candles"]
    n = 0
    for row in theirs_rsi:
        if row.get("rsi") is not None and row["done"]:
            t = as_t(row["t"]); n += 1
            assert abs(rsi[t] - row["rsi"]) < 0.01, (tf, row["t"])
    nm = nb = 0
    for row in theirs_macd:
        if row.get("macd") is not None and row["done"]:
            nm += 1
            assert abs(macd[as_t(row["t"])] - row["macd"]) < 1e-3, (tf, row["t"])
    for row in theirs_bb:
        if row.get("up") is not None and row["done"]:
            nb += 1
            assert abs(upper[as_t(row["t"])] - row["up"]) < 1e-3, (tf, row["t"])
    assert n > 50 and nm > 50 and nb > 50, (n, nm, nb)


def test_catalog_and_errors():
    from app.main import app
    client = TestClient(app)
    cat = _api_rows(client, "/api/technical/chart/indicators/catalog")["indicators"]
    assert {"rsi", "macd", "bollinger", "supertrend", "adx", "vwap", "ichimoku", "psar", "mfi", "cmf"} <= {c["id"] for c in cat}
    got = _api_rows(client, "/api/technical/chart/RELIANCE/indicators", tf="1D", specs='[{"key":"x","id":"nope"},{"key":"v","id":"vwap"}]')
    assert got["errors"]["x"] == "unknown indicator" and "intraday" in got["errors"]["v"]
    ids = [c["id"] for c in cat if not c["intraday_only"] and c["group"] != "Breadth" and c["id"] != "script" and c.get("tab") not in ("patterns", "fundamentals", "options")]
    # breadth: index charts only; script: needs code; a pattern may simply be absent on this stock
    seen = 0
    for i in range(0, len(ids), 10):
        batch = '[' + ",".join(f'{{"key":"{x}","id":"{x}"}}' for x in ids[i:i + 10]) + ']'
        out = _api_rows(client, "/api/technical/chart/RELIANCE/indicators", tf="1D", specs=batch, limit=200)
        assert not out["errors"], out["errors"]
        for key, s in out["series"].items():
            seen += 1
            assert any(len(pts) for pts in s["lines"].values()) or any(len(pts) for pts in s["histogram"].values()) or \
                s.get("segments") or s.get("markers") or s.get("table") or s.get("profiles") or s.get("strategy"), key
    assert seen == len(ids)
    intraday = _api_rows(client, "/api/technical/chart/RELIANCE/indicators", tf="15M", specs='[{"key":"v","id":"vwap"}]', limit=200)
    assert len(intraday["series"]["v"]["lines"]["vwap"]) > 100
