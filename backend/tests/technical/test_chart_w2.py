"""W2 price-built chart types (app/technical/chart/constructions.py): each construction follows its rule on hand-made
candles, and the endpoint builds them from stored candles."""
from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.technical.bollinger import candles as cd
from app.technical.bollinger.sessions import IST
from app.technical.chart import constructions as k


def closes(vals, start=date(2026, 1, 1)):
    return [cd.Candle(start + timedelta(days=i), v, v, v, v, 1000.0) for i, v in enumerate(vals)]


def test_renko_needs_one_box_on_and_two_to_reverse():
    b = k.renko(closes([100, 101, 103, 104.5, 102, 99, 98.4, 101, 105]), 2)
    assert [(x["o"], x["c"]) for x in b] == [(102, 104), (102, 100), (102, 104)]
    assert all(abs(abs(x["c"] - x["o"]) - 2) < 1e-9 for x in b)
    ts = [x["t"] for x in k.renko(closes([100, 110]), 2)]           # five bricks from one candle: unique times
    assert len(ts) == 4 and ts == sorted(set(ts))


def test_line_break_three_line_reversal():
    lb = k.line_break(closes([10, 11, 12, 13, 12.5, 11.5, 10.5, 9.9]), 3)
    # up lines 10→11→12→13; 12.5, 11.5 and 10.5 stay inside the last three lines (11..13); 9.9 breaks below 10
    assert [x["up"] for x in lb] == [True, True, True, True, False] and lb[-1]["c"] == 9.9 and lb[-1]["o"] == 12


def test_kagi_turns_on_the_reversal_amount():
    kg = k.kagi(closes([100, 104, 108, 105, 103, 107, 111, 112]), 4)
    vals = [x["v"] for x in kg]
    assert vals[0] == 108 and vals[1] == 103 and vals[-1] == 112
    assert kg[-1]["thick"] is True                                    # above the last shoulder (108)
    # a fall below the last waist turns the line thin, and it stays thin until it clears a shoulder
    kg2 = k.kagi(closes([100, 110, 104, 108, 98, 103, 101, 112]), 4)
    # 104 is the waist; 98 falls below it (thin); 103 → 101 is under the reversal; 112 clears the 108 shoulder (thick)
    assert [(x["v"], x["thick"]) for x in kg2] == [(110, True), (104, True), (108, True), (98, False), (112, True)]


def test_point_and_figure_columns():
    cs = [cd.Candle(date(2026, 1, 1) + timedelta(days=i), *v, 1000.0) for i, v in enumerate(
        [(100, 101, 99, 100), (100, 106, 100, 105), (105, 105, 99, 100), (100, 101, 96, 97), (97, 104, 97, 103)])]
    cols = k.pnf(cs, 1, 3)
    assert [c["up"] for c in cols] == [True, False, True]
    assert cols[0]["top"] == 106 and cols[1]["bottom"] == 96 and cols[2]["top"] == 104
    assert all(c["boxes"] == round((c["top"] - c["bottom"]) / 1) + 1 for c in cols)


def test_range_bars_span_the_box():
    cs = [cd.Candle(date(2026, 1, 1) + timedelta(days=i), *v, 1000.0) for i, v in enumerate([(100, 103, 99, 102), (102, 107, 101, 106)])]
    bars = k.range_bars(cs, 2)
    done = [b for b in bars if not b.get("forming")]
    assert done and all(abs((b["h"] - b["l"]) - 2) < 1e-9 for b in done)


def test_value_area_holds_seventy_percent():
    poc, vah, val = k._value_area({100: 5, 101: 20, 102: 40, 103: 25, 104: 10})
    assert poc == 102 and val <= 101 and vah >= 103
    covered = sum(v for p, v in {100: 5, 101: 20, 102: 40, 103: 25, 104: 10}.items() if val <= p <= vah)
    assert covered >= 70


def test_profiles_from_stored_five_minute_candles(db):
    from app.technical.chart import candles as ch
    now = datetime(2026, 12, 4, 16, 0, tzinfo=IST)
    five = ch.series(db, "NSE:RELIANCE", "5m", now)
    tpo, row = k.profiles(five, "tpo", 5)
    svp, _ = k.profiles(five, "svp", 5)
    assert len(tpo) == 5 and len(svp) == 5 and row > 0
    s = max(tpo, key=lambda x: len("".join(r["letters"] for r in x["rows"])))     # a full session (the store has partial days)
    letters = "".join(r["letters"] for r in s["rows"])
    assert "A" in letters and set(letters) <= set("ABCDEFGHIJKLM")          # 09:15 … 15:30 in 30-minute periods
    assert s["val"] <= s["poc"] <= s["vah"] and s["l"] <= s["poc"] <= s["h"] + row
    from app.technical.bollinger.sessions import ist
    day = [c for c in five if ist(c.start).date() == ist(five[-1].start).date()]
    assert abs(sum(r["n"] for r in svp[-1]["rows"]) - sum(c.volume or 0 for c in day)) / max(1, sum(c.volume or 0 for c in day)) < 1e-6


def test_construct_endpoint():
    from app.main import app
    c = TestClient(app)
    for kind in k.TYPES:
        r = c.get("/api/technical/chart/RELIANCE/construct", params={"type": kind, "tf": "1D"})
        assert r.status_code == 200, (kind, r.text)
        j = r.json()
        assert j["items"], kind
        ts = [x["t"] for x in j["items"]]
        assert ts == sorted(ts) and len(set(ts)) == len(ts), kind
    assert c.get("/api/technical/chart/RELIANCE/construct", params={"type": "heikin"}).status_code == 400
    r = c.get("/api/technical/chart/RELIANCE/construct", params={"type": "renko", "tf": "1D", "box": 25}).json()
    assert r["params"]["box"] == 25 and all(abs(abs(x["c"] - x["o"]) - 25) < 1e-6 for x in r["items"])
