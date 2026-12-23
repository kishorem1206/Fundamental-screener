from app.fno.analysis import patterns as p

FALL = [(110 - i, 110.6 - i, 108.4 - i, 109 - i) for i in range(12)]  # steady falling bodies of 1
RISE = [(90 + i, 91.6 + i, 89.4 + i, 91 + i) for i in range(12)]


def named(bars, last=None):
    days = [f"2026-01-{i + 1:02d}" for i in range(len(bars))]
    return [n for i, n in p.find(days, bars) if i == len(bars) - 1]


def test_each_shape_after_the_move_it_needs():
    # the last falling candle opens 99 and closes 98; the last rising one opens 101 and closes 102
    assert named(FALL + [(97.8, 99.4, 97.6, 99.2)]) == ["Bullish engulfing"]
    assert named(RISE + [(102.2, 102.4, 100.6, 100.8)]) == ["Bearish engulfing"]
    assert named(FALL + [(97.5, 97.75, 96, 97.7)]) == ["Hammer"]
    assert named(RISE + [(102.5, 102.75, 101, 102.7)]) == ["Hanging man"]
    assert named(FALL + [(97.5, 99, 97.45, 97.7)]) == ["Inverted hammer"]
    assert named(RISE + [(102.5, 104, 102.45, 102.7)]) == ["Shooting star"]
    assert named(RISE + [(102.5, 103.5, 101.5, 102.55)]) == ["Doji"]
    assert named(RISE + [(102.5, 104.52, 102.48, 104.5)]) == ["Bullish marubozu"]


def test_three_candle_shapes():
    star = [(98, 98.1, 95.9, 96), (95.8, 96, 95.5, 95.7), (95.9, 98.1, 95.8, 97.9)]
    assert named(FALL + star) == ["Morning star"]
    soldiers = [(98, 99.3, 97.8, 99.2), (98.8, 100.4, 98.6, 100.3), (100, 101.6, 99.8, 101.5)]
    assert named(FALL + soldiers) == ["Three white soldiers"]


def test_an_ordinary_candle_is_no_pattern():
    assert named(FALL) == [] and named(RISE) == [] and p.find([], []) == []


def test_report_counts_what_followed():
    bars = FALL + [(97.8, 99.4, 97.6, 99.2)] + [(99 + i, 100.6 + i, 98.4 + i, 100 + i) for i in range(6)]
    days = [f"2026-01-{i + 1:02d}" for i in range(len(bars))]
    r = p.report(days, bars)
    hit = next(f for f in r["found"] if f["name"] == "Bullish engulfing")
    assert (hit["day"], hit["side"], hit["times"], hit["rose"]) == ("2026-01-13", 1, 1, 1.0)
    assert all(f["day"] >= days[-2] for f in p.report(days, bars, recent=2)["found"]) and p.report([], [])["usual"] is None
