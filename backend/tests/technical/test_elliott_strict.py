"""Completed-candle replay through the production pivot finder, in both directions."""
import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest

from app.routes.technical.elliott import chart_count
from app.technical.elliott import engine, strict
from app.technical.bollinger.candles import Candle

# Each pullback clears the fine threshold but stays inside the minor threshold.
FIVE = [100, 106, 103.5, 116, 113.5, 120, 114, 116.5, 110,
        122, 119, 143, 140, 150, 139, 142, 130, 139, 136, 154, 151, 160]
ABC = [153, 156, 144, 147, 140, 146, 143, 150, 142, 145, 131, 134, 125]


def series(knots, down=False):
    prices = np.interp(np.arange((len(knots)-1)*12 + 1), np.arange(len(knots))*12, knots)
    if down:
        prices = 260 - prices
    return [Candle(date(2024, 1, 1) + timedelta(days=i), float(p), float(p+.01), float(p-.01), float(p), None)
            for i, p in enumerate(prices)]


@pytest.mark.parametrize("down", [False, True])
@pytest.mark.parametrize("cycle", [False, True])
def test_verified_chain(down, cycle):
    data = series(FIVE + (ABC + [135] if cycle else [150]), down)
    r = engine.analyse(data, "1D")
    assert r["status"] == "OK", r.get("reason")
    p = chart_count(r)["primary"]
    assert p["setup"] == ("ABC_DONE" if cycle else "W5_DONE")
    assert "".join(x["label"] for x in p["points"]) == ("012345ABC" if cycle else "012345")
    assert [len(x["children"])-1 for x in p["segments"]] == [5,3,5,3,5] + ([5,3,5] if cycle else [])
    assert p["fit"]["volume"] == 0
    for i, segment in enumerate(p["segments"]):
        for a,b in zip(p["points"][i:i+2], segment["children"][::len(segment["children"])-1]):
            assert a["price"] == b["price"] == getattr(data[a["i"]], "high" if a["kind"] == "H" else "low")
            assert a["t"] == b["t"] and a["i"] < a["known"] < len(data)
    json.dumps(r, allow_nan=False)


def test_bpcl_uploaded_daily_wicks_do_not_support_wave_three():
    # Only high/low pairs are present in the audit. Use midpoints for the
    # unavailable bodies and retain the one known close.
    lo, hi = np.array(json.loads(Path(__file__).with_name("bpcl_ranges.json").read_text())).T
    assert len(lo) == 207
    p = [lo[25], hi[107], lo[162], hi[176]]
    assert (p[1]-p[2])/(p[1]-p[0]) == pytest.approx(.8611, abs=.0001)
    with pytest.raises(strict.Rejected, match="Wave 3"):
        strict.geometry(p, [])
    mid = (lo+hi)/2
    closes = mid.copy()
    closes[-1] = 291.8
    r = engine.analyse_arrays([f"{i:03}" for i in range(len(lo))], mid, hi, lo, closes, None, "1D")
    assert r["status"] == "NO_COUNT" and not r["primary"]


@pytest.mark.parametrize("down", [False, True])
def test_strict_geometry_and_child_failures(down):
    def check(prices):
        return strict.geometry([300-x if down else x for x in prices], [])
    check([100,120,110,140,125,170])
    with pytest.raises(strict.Rejected, match="shortest"):
        check([100,120,110,125,121,150])
    for bad in ([100,120,100], [100,120,110,120], [100,120,110,150,120], [100,120,110,150,130,150]):
        with pytest.raises(strict.Rejected):
            check(bad)
    for knots in ([100,120,110,150,130,160,140,150,125,135], FIVE[:3]+[108,105]+FIVE[5:]+[150]):
        r = engine.analyse(series(knots, down), "1D")
        assert not r.get("primary")


@pytest.mark.parametrize("i,price", [(72,100), (72,99), (168,120), (168,119)])
def test_interior_wick_and_touch(i, price):
    data = series(FIVE+[150])
    data[i].low = price
    assert not engine.analyse(data, "1D").get("primary")


def test_confirmation_and_prefix_replay():
    data = series(FIVE + ABC + [135])
    first = {}
    for i in range(120, len(data)+1):
        r = engine.analyse(data[:i], "1D")
        if r.get("primary"):
            p = r["primary"]
            assert all(x["known"] < i for x in p["points"])
            first.setdefault(p["setup"], p["points"])
            assert first[p["setup"]] == p["points"]
    assert set(first) == {"W5_DONE", "ABC_DONE"}
    assert first["ABC_DONE"][:6] == first["W5_DONE"]
    data[-1].complete = False
    assert engine.analyse(data, "1D")["primary"] == engine.analyse(data[:-1], "1D")["primary"]
    data[50].partial = True
    assert engine.analyse(data, "1D")["status"] == "INSUFFICIENT_DATA"


def test_flat_and_zigzag_are_distinct():
    assert strict.correction([160,140,158,135], flat=True) == "flat_regular"
    assert strict.correction([160,140,165,135], flat=True) == "flat_expanded"
    with pytest.raises(strict.Rejected):
        strict.correction([160,140,165,135])
    with pytest.raises(strict.Rejected):
        strict.correction([160,140,165,145], flat=True)
    for b in (159, 165):
        path = FIVE + [150,153,140,150,147,b,150,153,136,139,125,135]
        p = engine.analyse(series(path), "1D")
        assert p["status"] == "OK", p.get("reason")
        assert p["primary"]["pattern"] == ("flat_regular" if b == 159 else "flat_expanded")


def test_versioned_scan_and_chart_agree_and_legacy_rows_disappear(db, monkeypatch):
    from sqlalchemy import text
    from sqlalchemy.orm import Session
    from app.routes.technical import elliott as api
    from app.technical.elliott import scan
    from app.infrastructure.redis import client

    monkeypatch.setattr(client, "cache_get_json", lambda *_: None)
    monkeypatch.setattr(client, "cache_set_json", lambda *a, **kw: None)
    monkeypatch.setattr(api, "get_db", lambda: Session(bind=db.get_bind()))
    sid = "NSE:STRICTFIXTURE"
    db.execute(text("insert into stocks (id,symbol,exchange,company_name,is_active,created_at,updated_at) "
                    "values (:id,'STRICTFIXTURE','NSE','Fixture',true,now(),now())"), {"id": sid})
    rows = scan.analyse_stock(sid, {"1D": series(FIVE+ABC+[135])}, ["1D"], {}, {})
    scan._flush(db, rows, [scan.summary(sid, {"1D": rows[0]})])
    m = api.matrix()
    cell = next(r for r in m["rows"] if r["id"] == sid)["tf"]["1D"]
    chart = api.chart("STRICTFIXTURE")
    stock = api.stock("STRICTFIXTURE")["timeframes"]["1D"]["reading"]
    assert cell[1] == chart["primary"]["setup"] == stock["primary"]["setup"] == "ABC_DONE"
    assert api.chart_elliott("STRICTFIXTURE")["primary"] == chart["primary"]
    assert len(chart["primary"]["points"]) == 9
    db.execute(text("update elliott_scan set reading = '{}' where stock_id = :id"), {"id":sid})
    assert not any(r["id"] == sid for r in api.matrix()["rows"])
    assert not api.chart("STRICTFIXTURE")["available"]
    assert not api.chart_elliott("STRICTFIXTURE")["available"]


def test_developing_and_ambiguous_structures_cannot_rank():
    from app.technical.elliott.scan import analyse_stock, summary
    for knots, status in [(FIVE[:14]+[135], "DEVELOPING"),
                          ([*FIVE[:9], 116, 113.5, 126, 123.5, 130, 125, 127.5, 122,
                            130, 127, 146, 143, 150, 140], "REVIEW")]:
        rows = analyse_stock("NSE:X", {"1D": series(knots)}, ["1D"], {}, {})
        row = rows[0]
        assert row["status"] == status, row["reading"].get("reason")
        assert not row["reading"]["primary"] and row["total"] is None
        assert summary("NSE:X", {"1D":row})["best_tf"] is None
