"""E6: how past Elliott readings went (app/technical/elliott/backtest.py): the two levels each recorded setup is judged
by, the first-reached outcome, the coin-flip comparison, the aggregation, causality of the replay, and the route."""
from datetime import date, timedelta

import numpy as np
import pytest
from sqlalchemy import text

from app.technical.elliott import backtest as bt


def _count(setup, direction="up", prices=(100.0, 120.0, 110.0, 150.0), inv=100.0, zone=(105.0, 112.0, 2)):
    return {"setup": setup, "direction": direction, "points": [{"price": p, "date": f"2026-01-0{i + 1}"} for i, p in enumerate(prices)],
            "invalidation": {"price": inv, "side": "below" if direction == "up" else "above"},
            "zone": {"low": zone[0], "high": zone[1], "n": zone[2]}}


def test_each_setup_is_judged_by_its_own_two_levels():
    assert bt.levels("W2", _count("W2", prices=(100, 120, 110)), 110.0, 2.0) == (120.0, 100.0, 1)          # end of W1 vs start of W1
    assert bt.levels("W4", _count("W4", prices=(100, 120, 110, 150, 135), inv=120.0), 135.0, 2.0) == (150.0, 120.0, 1)
    ref, fail, side = bt.levels("W3", _count("W3", prices=(100, 120, 110, 125), inv=110.0), 125.0, 2.0)
    assert (round(ref, 2), fail, side) == (142.36, 110.0, 1)                                              # 110 + 1.618 × 20
    # C of a rising correction at its zone: held = a 38.2% retracement of B→C (down), failed = 1 ATR past the zone's top
    ref, fail, side = bt.levels("C", _count("C", prices=(100, 120, 110, 140), zone=(136.0, 141.0, 3)), 139.0, 2.0)
    assert (round(ref, 2), fail, side) == (128.54, 143.0, -1)
    assert bt.levels("W2", _count("W2", prices=(100, 120, 110)), 121.0, 2.0) is None                     # already past the reference
    assert bt.levels("W2", _count("W2", prices=(100, 120, 110)), 99.0, 2.0) is None                      # already broken


def test_the_first_level_reached_decides_and_a_candle_touching_both_is_failed():
    h = np.array([110, 112, 121, 125.0]); lo = np.array([108, 109, 111, 115.0])
    assert bt.outcome(h, lo, 0, 120.0, 100.0, 1, 60) == ("held", 2)
    lo2 = lo.copy(); lo2[2] = 99.0
    assert bt.outcome(h, lo2, 0, 120.0, 100.0, 1, 60) == ("failed", 2)                                  # both in one candle
    assert bt.outcome(h, lo, 0, 130.0, 100.0, 1, 60) == ("unresolved", None)
    assert bt.outcome(h, lo, 0, 120.0, 100.0, 1, 1) == ("unresolved", None)                             # beyond the horizon
    assert bt.outcome(np.array([100, 104.0]), np.array([95, 90.0]), 0, 92.0, 103.0, -1, 5) == ("failed", 1)


def test_aggregate_counts_groups_and_the_coin_flip_rate():
    rows = [{"timeframe": "1D", "setup": "W2", "direction": "up", "date": "2025-01-0%d" % (i + 1), "zone_n": z, "outcome": o, "bars": b,
             "chance": c, "stock_id": s} for i, (z, o, b, c, s) in enumerate([(3, "held", 5, 0.4, "NSE:A"), (1, "failed", 3, 0.6, "NSE:B"),
                                                                              (2, "unresolved", None, 0.5, "NSE:A")])]
    got = {r["grp"]: r for r in bt.aggregate(rows, {"NSE:A"})}
    a = got["all"]
    assert (a["readings"], a["held"], a["failed"], a["unresolved"], a["held_pct"], a["chance_pct"], a["median_bars"]) == (3, 1, 1, 1, 50.0, 50.0, 4.0)
    assert got["nifty500"]["readings"] == 2 and got["zone:3+"]["held"] == 1 and got["zone:1"]["failed"] == 1
    assert (a["first_date"], a["last_date"]) == ("2025-01-01", "2025-01-03")


def test_the_replay_never_reads_ahead():
    """A reading recorded on a shorter history is recorded the same way on the full one (only its outcome looks ahead)."""
    rng = np.random.default_rng(7)
    c = 100 * np.exp(np.cumsum(rng.normal(0.0005, 0.02, 700)))
    o = np.concatenate([[c[0]], c[:-1]]); h = np.maximum(o, c) * 1.006; lo = np.minimum(o, c) * 0.994
    dates = [(date(2022, 1, 3) + timedelta(days=i)).isoformat() for i in range(len(c))]
    v = np.full(len(c), 1e5)
    full = bt.replay(dates, o, h, lo, c, v, "1D")
    cut = 520
    short = bt.replay(dates[:cut], o[:cut], h[:cut], lo[:cut], c[:cut], v[:cut], "1D")
    key = lambda r: (r["setup"], r["direction"], r["date"], r["zone_n"], round(r["chance"] or 0, 6))
    assert full, "the random walk should give some readings"
    assert [key(r) for r in short] == [key(r) for r in full if r["date"] < dates[cut - 1]]


def test_baseline_route():
    from fastapi.testclient import TestClient

    from app.main import app
    d = TestClient(app).get("/api/technical/elliott/baseline").json()
    assert "not used to set any rule" in d["note"] and isinstance(d["rows"], list)
    if d["available"]:
        assert {r["setup"] for r in d["rows"]} <= {"W2", "W4", "W3", "C"} and all(r["readings"] >= r["held"] + r["failed"] for r in d["rows"])


def test_the_run_skips_without_its_table():
    from app.infrastructure.database.client import get_db
    db = get_db()
    try:
        if db.execute(text("select to_regclass('elliott_baseline') is not null")).scalar():
            pytest.skip("migration 0087 is applied here")
        assert bt.run(db, log=lambda m: None) == {"skipped": True}
    finally:
        db.close()
