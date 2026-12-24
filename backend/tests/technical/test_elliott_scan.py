"""Elliott Wave scan (E2): agreement across timeframes, the ranking parts, invalidation tracking and the change log,
the live recompute set, one stock end to end on synthetic candles, a two-stock scan rolled back, the routes, and the
isolation rule (no score, gate or decision reads the Elliott readings)."""
from __future__ import annotations

import re
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest
from sqlalchemy import text

from app.technical.bollinger.candles import Candle
from app.technical.elliott import mtf
from app.technical.elliott import scan as sc

APP = Path(__file__).resolve().parents[2] / "app"


# ── agreement and the lower-timeframe turn ───────────────────────────────────────────────────────────────────────────
def test_agreement_weighs_the_three_timeframes_above_nearest_first():
    ctx = {"1M": "up", "1W": "down", "1D": "up"}
    a = mtf.agreement("4H", "up", ctx)            # 1D 0.5 with, 1W 0.3 against, 1M 0.2 with
    assert a["share"] == pytest.approx(0.7) and a["with"] == ["1D", "1M"] and a["against"] == ["1W"]


def test_timeframes_without_a_count_drop_out_of_the_weights():
    assert mtf.agreement("1D", "down", {"1M": None, "1W": "down"})["share"] == 1.0
    assert mtf.agreement("1M", "up", {})["share"] is None                 # nothing above the monthly
    assert mtf.agreement("1W", None, {"1M": "up"})["share"] is None


def test_lower_turn_reads_the_next_lower_running_leg():
    assert mtf.lower_turn("1D", "up", {"4H": "up"}) is True
    assert mtf.lower_turn("1D", "up", {"4H": "down"}) is False
    assert mtf.lower_turn("1D", "up", {}) is None
    assert mtf.lower_turn("1H", "up", {"4H": "up"}) is None                # nothing below the hourly


# ── ranking parts ────────────────────────────────────────────────────────────────────────────────────────────────────
def _reading(validity=80.0, n=3, width=1.0, htf=False, inval_atr=2.0, against=False, ewo_rising=True, volume=5.0):
    members = [{"price": 100, "label": "x", "base": "htf:1W:W1" if htf else "W1", "kind": "htf" if htf else "retracement"}]
    return {"atr": 1.0, "ewo": {"rising": ewo_rising},
            "primary": {"implication": "up", "validity": validity, "close_call_against": against,
                        "zone": {"low": 100.0, "high": 100.0 + width, "n": n, "members": members},
                        "fit": {"volume": volume}, "distance": {"inval_atr": inval_atr}}}


def test_parts_add_up_and_each_has_its_ceiling():
    r = mtf.rank(_reading(), 1.0, True, "Rising", "Rising")
    p = r["parts"]
    assert p == {"structure": 24.0, "confluence": 20.0, "confirmation": 20.0, "agreement": 15.0, "room": 10.0}
    assert r["total"] == pytest.approx(sum(p.values()))
    assert all(p[k] <= mtf.PARTS[k] for k in p)


@pytest.mark.parametrize("n,htf,width,pts", [(1, False, 1, 6), (2, False, 1, 14), (3, True, 1, 23), (5, True, 1, 25),
                                             (3, False, 4, 16), (2, False, 10, 6)])
def test_confluence_by_independent_bases_with_bonus_and_width_penalty(n, htf, width, pts):
    assert mtf.rank(_reading(n=n, htf=htf, width=width), None, None, None, None)["parts"]["confluence"] == pts


@pytest.mark.parametrize("atr,pts", [(-0.1, 0), (0.25, 5), (0.5, 10), (3, 10), (5.5, 5), (8, 0), (20, 0), (None, 5)])
def test_room_is_full_between_half_and_three_atr(atr, pts):
    assert mtf.rank(_reading(inval_atr=atr), None, None, None, None)["parts"]["room"] == pts


def test_a_close_call_pointing_the_other_way_costs_five_and_missing_evidence_earns_half():
    assert mtf.rank(_reading(against=True), None, None, None, None)["parts"]["structure"] == 19.0
    r = mtf.rank(_reading(volume=2.5), None, None, None, None)
    # EWO rising (with), RSI and MACD missing (half each), volume half, no lower timeframe (half)
    assert r["parts"]["confirmation"] == pytest.approx((1 + 0.5 + 0.5) / 3 * 10 + 2.5 + 2.5, abs=0.05)
    assert r["parts"]["agreement"] == 7.5


# ── invalidation of a stored count and the change log ─────────────────────────────────────────────────────────────────
def _c(day: int, lo: float, hi: float) -> Candle:
    return Candle(date(2026, 1, 1) + timedelta(days=day), (lo + hi) / 2, hi, lo, (lo + hi) / 2, 1000.0)


STORED = {"status": "OK", "setup": "W3", "pattern": "impulse", "direction": "up", "family": "impulse", "name": "Wave 3 developing",
          "last_completed": "2026-01-11",
          "inv": {"price": 105.0, "side": "below", "rule": "a move back beyond W2's end means W2 is still running"},
          "pts": [{"date": "2026-01-01", "price": 99.0}, {"date": "2026-01-03", "price": 112.0}, {"date": "2026-01-06", "price": 105.0}]}


def _series(after: list[tuple[float, float]]) -> list[Candle]:
    base = [_c(0, 99, 101), _c(1, 100, 104), _c(2, 104, 112), _c(3, 108, 111), _c(4, 106, 109), _c(5, 105, 107)]
    base += [_c(d, 107, 110) for d in range(6, 11)]
    return base + [_c(11 + k, lo, hi) for k, (lo, hi) in enumerate(after)]


def test_a_wick_through_the_invalidation_after_the_stored_candle_breaks_the_count():
    got = sc.broke(STORED, _series([(106, 110), (104.5, 108)]))
    assert got["price"] == 105.0 and got["at"] == "2026-01-13" and "W2" in got["rule"]
    assert sc.broke(STORED, _series([(106, 110)])) is None
    early = dict(STORED, last_completed="2026-01-12")
    assert sc.broke(early, _series([(104.5, 108)])) is None              # that candle was already in the stored count


def test_the_w5_cap_also_breaks_a_running_wave_five():
    w5 = dict(STORED, setup="W5", inv={"price": 100.0, "side": "below", "rule": "r",
                                      "cap": {"price": 115.0, "side": "above", "rule": "W5 may not outgrow W3"}})
    assert sc.broke(w5, _series([(110, 115.5)]))["rule"] == "W5 may not outgrow W3"


def test_no_check_after_a_split_re_adjusted_the_history():
    halved = [Candle(c.start, c.open / 2, c.high / 2, c.low / 2, c.close / 2, c.volume) for c in _series([(104, 108)])]
    assert sc.adjusted(STORED["pts"], halved) and sc.broke(STORED, halved) is None


def test_change_log():
    w3 = {"points": [{"date": "2026-01-01"}], "family": "impulse", "direction": "up", "setup": "W3"}
    assert sc._change(dict(STORED, setup="W2"), w3, None, "2026-01-20") is None          # W2 → W3: the same count running on
    other = {"points": [{"date": "2026-01-06"}], "family": "correction", "direction": "down", "setup": "C"}
    brk = sc.broke(STORED, _series([(104, 108)]))
    e = sc._change(STORED, other, brk, "2026-01-20")
    assert e["why"].startswith("invalidated:") and e["from"]["setup"] == "W3" and e["to"]["setup"] == "C"
    assert sc._change(STORED, w3, brk, "2026-01-20")["why"].startswith("invalidated:")  # relabelled on the same swings
    done = dict(STORED, setup="ABC_DONE", family="correction")
    assert "run its course" in sc._change(done, other, None, "x")["why"]
    assert "fits clearly better" in sc._change(STORED, other, None, "x")["why"]


def test_an_invalidated_count_shows_for_five_candles_then_clears():
    r = {"status": "NO_COUNT", "as_of": "2026-01-13", "price": 104.0, "atr": 1.0, "leg": "down"}
    row = sc._row("NSE:X", "1D", r, STORED, _series([(106, 110), (104.5, 108)]), None, None)
    assert row["state"] == "INVALIDATED" and row["invalidated"]["at"] == "2026-01-13" and row["history"][0]["why"].startswith("invalidated")
    later = dict(STORED, status="NO_COUNT", invalidated=row["invalidated"], history=row["history"], last_completed="2026-01-13")
    after4 = _series([(106, 110), (104.5, 108)] + [(101, 103)] * 4)
    assert sc._row("NSE:X", "1D", r, later, after4, None, None)["state"] == "INVALIDATED"
    after5 = _series([(106, 110), (104.5, 108)] + [(101, 103)] * 5)
    row5 = sc._row("NSE:X", "1D", r, later, after5, None, None)
    assert row5["invalidated"] is None and row5["state"] is None and len(row5["history"]) == 1


def test_live_recomputes_the_due_timeframes_and_the_one_above_each():
    assert sc._compute_set({"1H"}) == ["4H", "1H"]
    assert sc._compute_set({"4H", "1H"}) == ["1D", "4H", "1H"]
    assert sc._compute_set({"1M", "1W", "1D"}) == ["1M", "1W", "1D"]


# ── one stock end to end ─────────────────────────────────────────────────────────────────────────────────────────────
def _frames():
    """A daily impulse path (as in the engine tests) for 1D, coarser copies for 1W and 1M."""
    knots = [(0, 100), (10, 100), (25, 120), (35, 110), (60, 150), (70, 138), (85, 160), (100, 140)]
    xs, ys = zip(*knots)
    n = 160
    closes = np.interp(np.arange(n), [x * 1.6 for x in xs], ys)
    day0 = date(2025, 6, 2)
    d = [Candle(day0 + timedelta(days=i), closes[i - 1] if i else closes[0], max(closes[i], closes[i - 1] if i else closes[0]) + 0.3,
                min(closes[i], closes[i - 1] if i else closes[0]) - 0.3, closes[i], 1000.0) for i in range(n)]
    return {"1D": d, "1W": d[::5], "1M": d[::20]}


def test_one_stock_reads_each_timeframe_and_ranks_the_counts():
    rows = sc.analyse_stock("NSE:X", _frames(), ["1M", "1W", "1D"], {}, {"1D": {"rsi": "Falling", "macd": "Falling"}})
    by = {r["timeframe"]: r for r in rows}
    assert set(by) == {"1M", "1W", "1D"}
    d = by["1D"]
    assert d["status"] == "OK" and d["setup"] == "W5_DONE" and d["direction"] == "up" and d["implication"] == "down"
    assert d["total"] == pytest.approx(sum(d["parts"]["parts"].values()), abs=0.2)
    assert d["parts"]["confirmation"]["rsi"] == 1.0 and d["reading"]["primary"]["points"][0]["date"] == "2025-06-19"
    assert "disclaimer" not in d["reading"]
    s = sc.summary("NSE:X", by)
    assert s["best_tf"] in by and s["limited"] is False and s["intraday"] is False


def test_stored_higher_timeframes_lend_their_direction_on_a_live_run():
    frames = _frames()
    stored = {"1W": {"status": "OK", "context": "down", "leg": "down", "levels": []}, "1M": {"status": "OK", "context": "down"}}
    rows = sc.analyse_stock("NSE:X", {"1D": frames["1D"]}, ["1D"], stored, {})
    d = rows[0]
    assert d["parts"]["agreement"]["share"] == 1.0 and d["parts"]["agreement"]["with"] == ["1W", "1M"]


def test_a_count_that_still_holds_stays_primary():
    frames = _frames()
    first = sc.analyse_stock("NSE:X", frames, ["1D"], {}, {})[0]
    alt = first["reading"]["alternates"][0]
    stored = {"1D": {"status": "OK", "family": alt["family"], "direction": alt["direction"], "pts": alt["points"],
                     "setup": alt["setup"]}}
    again = sc.analyse_stock("NSE:X", frames, ["1D"], stored, {})[0]
    held = first["reading"]["primary"]["validity"] - alt["validity"] <= 10
    assert (again["setup"] == alt["setup"]) == held
    assert again["reading"]["primary"]["kept"] is held


# ── the database (rolled back) and the routes ────────────────────────────────────────────────────────────────────────
def _has_tables(db) -> bool:
    return db.execute(text("select to_regclass('elliott_scan')")).scalar() is not None


def test_two_stocks_scanned_and_rolled_back(db):
    if not _has_tables(db):
        pytest.skip("migration 0086 not applied to this database")
    before = db.execute(text("select count(*) from elliott_scan where stock_id in ('NSE:SBIN', 'NSE:ITC')")).scalar()
    got = sc.scan(db, stocks=["NSE:SBIN", "NSE:ITC"], log=lambda *_: None)
    assert got["stocks"] == 2 and got["failed"] == 0
    rows = db.execute(text("select stock_id, timeframe, status, total from elliott_scan where stock_id in ('NSE:SBIN', 'NSE:ITC')")).all()
    assert {r.timeframe for r in rows} >= {"1M", "1W", "1D"}
    assert all(r.total is not None for r in rows if r.status == "OK")
    assert db.execute(text("select count(*) from elliott_summary where stock_id in ('NSE:SBIN', 'NSE:ITC')")).scalar() == 2
    assert before is not None


def test_routes():
    from fastapi.testclient import TestClient

    from app.infrastructure.database.client import get_db
    from app.main import app
    db = get_db()
    try:
        if not _has_tables(db) or not db.execute(text("select 1 from elliott_scan where stock_id = 'NSE:SBIN' and timeframe = '1D'")).first():
            pytest.skip("no stored Elliott scan in this database")
    finally:
        db.close()
    c = TestClient(app)
    m = c.get("/api/technical/elliott/matrix").json()
    assert m["cell"][-1] == "parts" and m["rows"] and "not targets or stops" in m["disclaimer"]
    row = next(r for r in m["rows"] if r["sym"] == "SBIN")
    cell = row["tf"]["1D"]
    assert cell[0] != "OK" or len(cell) == len(m["cell"])
    ch = c.get("/api/technical/elliott/chart/SBIN", params={"tf": "1D"}).json()
    assert ch["available"] is True
    if ch.get("primary"):
        assert all(isinstance(p["t"], int) for p in ch["primary"]["points"])
    assert c.get("/api/technical/elliott/chart/SBIN", params={"tf": "2D"}).status_code == 400
    cd = c.get("/api/technical/elliott/candles/SBIN", params={"tf": "1W", "bars": 60}).json()["candles"]
    assert len(cd) == 60 and any(x["ewo"] is not None for x in cd if x["done"])
    s = c.get("/api/technical/elliott/stock/SBIN").json()
    assert "1D" in s["timeframes"] and s["summary"]


def test_chart_workspace_route_serves_the_stored_count_and_counts_other_timeframes_now():
    """E4: a scanned timeframe returns the screener's own count; any other chart timeframe is counted on request."""
    from fastapi.testclient import TestClient

    from app.infrastructure.database.client import get_db
    from app.main import app
    db = get_db()
    try:
        if not _has_tables(db) or not db.execute(text("select 1 from elliott_scan where stock_id = 'NSE:SBIN' and timeframe = '1D'")).first():
            pytest.skip("no stored Elliott scan in this database")
        stored = db.execute(text("select setup, direction from elliott_scan where stock_id = 'NSE:SBIN' and timeframe = '1D'")).first()
    finally:
        db.close()
    c = TestClient(app)
    d = c.get("/api/technical/chart/SBIN/elliott", params={"tf": "1D"}).json()
    assert d["source"] == "stored" and d["available"] is True and "not targets or stops" in d["disclaimer"]
    if stored.setup:
        assert (d["primary"]["setup"], d["primary"]["direction"]) == (stored.setup, stored.direction)
        assert all(isinstance(p["t"], int) for p in d["primary"]["points"])
    w = c.get("/api/technical/chart/SBIN/elliott", params={"tf": "2D"}).json()
    assert w["source"] == "computed" and w["timeframe"] == "2D" and w["status"] in ("OK", "NO_COUNT", "INSUFFICIENT_DATA")
    if w.get("primary"):
        assert w["primary"]["invalidation"]["price"] > 0 and all(isinstance(p["t"], int) for p in w["primary"]["points"])
    assert c.get("/api/technical/chart/SBIN/elliott", params={"tf": "7X"}).status_code == 400


def test_epochs_are_ist_wall_clock_as_utc():
    from app.routes.technical.elliott import epoch_of
    assert epoch_of("2026-12-10") == 1796860800
    assert epoch_of("2026-12-10T09:15:00+05:30") == 1796860800 + 9 * 3600 + 15 * 60


def test_unscanned_timeframe_is_not_available():
    from fastapi.testclient import TestClient

    from app.main import app
    from app.infrastructure.database.client import get_db
    db = get_db()
    try:
        if not _has_tables(db):
            pytest.skip("migration 0086 not applied to this database")
        sid = db.execute(text("select id from stocks s where is_active and id like 'NSE:%' and not exists "
                              "(select 1 from elliott_scan e where e.stock_id = s.id and e.timeframe = '1H') limit 1")).scalar()
        sym = db.execute(text("select symbol from stocks where id = :s"), {"s": sid}).scalar()
    finally:
        db.close()
    assert TestClient(app).get(f"/api/technical/elliott/chart/{sym}", params={"tf": "1H"}).json()["available"] is False


# ── isolation ────────────────────────────────────────────────────────────────────────────────────────────────────────
ALLOWED = {"routes/technical/elliott.py", "technical/chart/studies_more.py", "technical/chart/patterns/charts_more.py"}
# the stored tables are read for display only: the screener's routes, the Opportunity lists (their own family, E5) and the
# stock summary, and the Explain panel; never by a score, gate, Combined, Stage or Decision module
READERS = {"routes/technical/elliott.py", "technical/opportunities/build.py", "technical/opportunities/screens_elliott.py", "glance.py", "technical/explain.py", "technical/explain_chart.py", "technical/explain_screens.py"}
_IMPORT = re.compile(r"^\s*(from app\.technical\.elliott\b|import app\.technical\.elliott\b|from app\.technical import .*\belliott\b)", re.M)


def test_only_the_screener_and_the_chart_use_the_elliott_engine_or_its_tables():
    importers, readers = set(), set()
    for f in APP.rglob("*.py"):
        rel = f.relative_to(APP).as_posix()
        if rel.startswith("technical/elliott/"):
            continue
        src = f.read_text()
        if _IMPORT.search(src):
            importers.add(rel)
        if re.search(r"\belliott_(scan|summary)\b", src):
            readers.add(rel)
    assert importers <= ALLOWED, importers - ALLOWED
    assert readers <= READERS, readers - READERS
    for r in readers:                                    # (the Opportunity lists never reach a framework score)
        assert not re.search(r"(score|gate|combined|decision|convergence|stages?/)", r.replace("opportunities", "")), r
