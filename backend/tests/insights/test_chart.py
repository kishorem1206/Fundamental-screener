"""The chart page's rules: each class at its limit, and what a replay and a moved chart may not read."""
from datetime import date, datetime, timedelta
from types import SimpleNamespace

import pytest

from app.insights import settings
from app.insights.contract import Finding
from app.insights.registry import RULES
from app.insights.rules import chart as rules
from app.technical import explain_chart as ex
from app.technical.bollinger.candles import Candle
from app.technical.bollinger.sessions import IST
from app.technical.chart import candles as ch

CFG = settings.defaults()
NOW = datetime(2026, 12, 24, 18, 0, tzinfo=IST)


def said(f: Finding) -> str:
    return RULES[f.rule].say[f.cls].format(ctx=SimpleNamespace(instrument="ACME"), **f.values, **f.words)


def days(n, until=date(2026, 12, 23), price=lambda i: 100 + i):
    dates, d = [], until
    while len(dates) < n:
        if d.weekday() < 5:
            dates.append(d)
        d -= timedelta(days=1)
    return [Candle(d, price(i), price(i) + 2, price(i) - 2, price(i), 1000.0) for i, d in enumerate(reversed(dates))]


@pytest.mark.parametrize("last,wanted", [(101, "ROSE"), (99, "FELL"), (100, "FLAT")])
def test_the_move_in_view(last, wanted):
    d = days(3, price=lambda i: (100, 120, last)[i])
    f = rules.range_move(d, "1D", [])
    assert f.cls == wanted and f.values["high"] == "122.00" and f.values["count"] == "3" and said(f)
    assert rules.range_move(d[:1], "1D", []) is None


def test_volume_in_view_is_compared_only_with_enough_before_it():
    d = days(20)
    assert any(r.label == "Average volume" for r in rules.range_move(d[10:], "1D", d[:10]).evidence)
    assert not any(r.label == "Average volume" for r in rules.range_move(d[10:], "1D", d[:9]).evidence)


@pytest.mark.parametrize("averages,wanted", [((90,), "ABOVE"), ((110,), "BELOW"), ((90, 110), "BETWEEN"), ((99.6,), "ONLY_NEAR"), ((99.6, 90), "ABOVE_NEAR"), ((100.4, 110), "BELOW_NEAR"), ((90, 100, 110), "BETWEEN_NEAR"), ((), None)])
def test_place_among_the_averages(averages, wanted):
    f = rules.averages(100, [(f"{v:g}-candle simple average", v) for v in averages], CFG)
    assert (f and f.cls) == wanted and (not f or said(f))


def test_an_average_exactly_at_the_limit_is_not_near():
    at = 100 / (1 + CFG["ma_near_pct"] / 100)
    assert rules.averages(100, [("x", at - 0.001)], CFG).cls == "ABOVE" and rules.averages(100, [("x", at + 0.001)], CFG).cls == "ONLY_NEAR"


@pytest.mark.parametrize("trends,wanted", [
    ("up up up up up up up", "AGREE_UP"), ("up up up up up up mixed", "AGREE_UP"), ("down down down down down down up", "AGREE_DOWN"),
    ("up up up down down down down", "LONG_AGAINST_SHORT"), ("up up up up up mixed mixed", "PART_UP"), ("mixed mixed down mixed mixed mixed mixed", "PART_DOWN"), ("mixed mixed mixed mixed mixed mixed mixed", "NO_TREND"), ("up up up up down mixed mixed", "SPLIT"), ("down down down up up up up", "LONG_AGAINST_SHORT")])
def test_the_timeframes_beside_each_other(trends, wanted):
    rows = [{"tf": tf, "status": "ok", "trend": t, "momentum": "rising", "rsi": 50.0} for tf, t in zip(("1M", "1W", "1D", "4H", "1H", "15M", "5M"), trends.split())]
    f = rules.frames({"rows": rows}, CFG)
    assert f.cls == wanted and said(f)
    if wanted == "LONG_AGAINST_SHORT":
        assert f.words == {"long": trends.split()[0], "short": trends.split()[-1]}


def test_too_few_timeframes_are_not_compared():
    rows = [{"tf": tf, "status": "ok", "trend": "up", "momentum": "rising"} for tf in ("1M", "1W", "1D")]
    assert rules.frames({"rows": rows + [{"tf": "5M", "status": "few"}]}, CFG) is None


@pytest.mark.parametrize("quadrant", ["LEADING", "WEAKENING", "LAGGING", "IMPROVING"])
def test_against_the_sector(quadrant):
    latest = {"quadrant": quadrant, "rs_ratio": 101.0, "rs_momentum": 99.0}
    assert said(rules.sector("Nifty Bank", False, latest, latest, {}, "NSE:X"))
    peers = {"rows": [{"stock_id": "NSE:Y", "rank": 1, "rel_3m": 2.0}, {"stock_id": "NSE:X", "rank": 2, "rel_3m": 1.0}], "group": "Private Sector Bank", "against": "Nifty Bank"}
    ranked = rules.sector("Nifty Bank", True, latest, None, peers, "NSE:X")
    assert ranked.cls == f"{quadrant}_RANKED" and "ranks 2 of 2 stocks" in said(ranked) and any(r.label == "Index used" for r in ranked.evidence)
    assert rules.sector("Nifty Bank", False, None, None, {}, "NSE:X") is None


def candle_pattern(t, confirmation, name="Doji"):
    return {"id": name.lower(), "name": name, "t": t, "confirmation": confirmation, "direction": "neutral", "prior_trend": None, "volume_confirms": None}


@pytest.mark.parametrize("confirmation,wanted", [("confirmed", "CONFIRMED"), ("failed", "FAILED"), ("pending", "PENDING"), ("unconfirmed", "UNCONFIRMED"), ("confirmed bullish", "LEFT_UP"), ("confirmed bearish", "LEFT_DOWN"), (None, "NO_TEST")])
def test_the_last_candlestick_pattern(confirmation, wanted):
    old, new = candle_pattern(1, "failed", "Hammer"), candle_pattern(2, confirmation)
    f, = rules.patterns({"candlestick": [new, old], "chart": []}, "1D", lambda t: f"2026-12-0{t}")
    assert f.cls == f"CANDLE_{wanted}" and "a doji, 2 Dec 2026" in said(f)


@pytest.mark.parametrize("status,wanted", [("forming", "FORMING"), ("confirmed", "CONFIRMED"), ("failed", "FAILED"), ("early formation", "OTHER")])
def test_the_newest_chart_pattern(status, wanted):
    made = lambda name, t: {"id": "x", "name": name, "status": status, "status_at": None, "points": [[t, 1.0]], "lines": [], "direction": "bullish", "confidence": "high", "notes": []}  # noqa: E731
    f, = rules.patterns({"candlestick": [], "chart": [made("Wedge", 5), made("Ascending triangle", 9)]}, "1D", str)
    assert f.cls == f"CHART_{wanted}" and "an ascending triangle" in said(f)


@pytest.mark.parametrize("trades,made,wanted", [(19, 50, "TOO_FEW"), (20, 50, "AHEAD_OF_HOLDING"), (20, 5, "BEHIND_HOLDING")])
def test_a_strategy_beside_simply_holding(trades, made, wanted):
    result = {"summary": [("Closed trades", str(trades)), ("Profitable", "40%")], "equity": [{"t": 1, "v": 0}, {"t": 2, "v": made}]}
    f = rules.strategy("RSI strategy", result, [100, 110], CFG)
    assert f.cls == wanted and said(f)
    if trades == 20:
        assert f.values["result"] == f"+{made}.0%" and f.values["hold"] == "+10.0%"


@pytest.mark.parametrize("lean,wanted", [(0.51, "strongly bullish"), (0.5, "leaning bullish"), (0.1, "neutral"), (-0.1, "neutral"), (-0.11, "leaning bearish"), (-0.5, "leaning bearish"), (-0.51, "strongly bearish")])
def test_the_dials_use_the_pages_words(lean, wanted):
    assert rules.band(lean) == wanted


def test_dials_that_disagree_are_named():
    count = lambda up, down, flat: {"bullish": up, "bearish": down, "neutral": flat}  # noqa: E731
    found = rules.dials({"summary": count(8, 7, 0), "ma": count(1, 6, 0), "oscillators": count(7, 1, 0)}, "1D")
    assert [f.cls for f in found] == ["LEAN", "PARTS_DISAGREE"] and "averages lean down while the oscillators lean up" in said(found[1])
    assert len(rules.dials({"summary": count(8, 7, 0), "ma": count(1, 6, 0), "oscillators": count(1, 1, 8)}, "1D")) == 1


def years(ups, of, month=11):
    return [{"year": 2026 - i, "partial": i == 0, "return": 5.0 if i % 2 else -5.0, "months": [None] * month + [None if i == 0 else 2.0 if i <= ups else -2.0] + [None] * (11 - month)} for i in range(of + 1)][::-1]


@pytest.mark.parametrize("ups,of,wanted", [(4, 4, None), (5, 5, "MOSTLY_UP"), (7, 10, "MOSTLY_UP"), (6, 10, "MIXED"), (4, 10, "MIXED"), (3, 10, "MOSTLY_DOWN")])
def test_a_month_in_past_years(ups, of, wanted):
    found = rules.seasons(years(ups, of), 2026, 12, CFG)
    assert [f.cls for f in found] == ([wanted, "FULL_YEARS"] if wanted else [])
    if found:
        assert found[0].values == {"up": str(ups), "years": str(of)} and "December" in said(found[0])


# The page -----------------------------------------------------------------------------------

@pytest.fixture
def shown_chart(monkeypatch):
    """The page's reader over made-up daily candles, without a database."""
    def made(candles, **kw):
        monkeypatch.setattr(ex.sector, "resolve", lambda db, s: SimpleNamespace(id="NSE:ACME", symbol="ACME", is_index=False))
        monkeypatch.setattr(ex.ch, "series", lambda db, sid, tf, now, adj=False: list(candles))
        at = lambda i: ch.epoch(candles[i].start)  # noqa: E731
        body = {"symbol": "ACME", "tf": "1D", "start": at(kw.pop("first", 0)), "end": at(kw.pop("last", -1)), **kw}
        return ex.chart(None, ex.ChartIn(**body), NOW, {})
    return made


SMA = {"id": "sma", "params": {"length": 20, "source": "close"}}


def test_only_what_is_in_view_is_described(shown_chart):
    r = shown_chart(days(100), first=50, last=79, drawn=[SMA])
    move, average = (next(f for f in r["findings"] if f["rule"] == x) for x in ("CH_RANGE_MOVE_001", "TA_MA_POSITION_001"))
    assert "In the 30 candles in view, ACME rose" in move["text"] and "to 179.00" in move["text"]
    assert average["evidence"][0]["value"] == "169.50"            # read at the last candle in view, not today
    assert any("20 later completed candles are out of view" in x for x in r["limits"])


def test_a_replay_reads_nothing_after_its_moment(shown_chart):
    d = days(100)
    cut = ch.epoch(d[59].start)
    a = shown_chart(d, last=59, replay=cut, drawn=[SMA, {"id": "rsi", "params": {}}])
    b = shown_chart(d[:60] + [Candle(c.start, 1, 900, 1, 5, 9e9) for c in d[60:]], last=59, replay=cut, drawn=[SMA, {"id": "rsi", "params": {}}])
    assert a["fingerprint"] == b["fingerprint"] and [f["text"] for f in a["findings"]] == [f["text"] for f in b["findings"]]
    assert "This is a replay: nothing after the replay moment is read." in a["limits"]
    side = shown_chart(d, last=59, replay=cut, panel="sector")     # that panel holds today's figures
    assert any("Sector and peers panel reads today’s figures" in x for x in side["limits"]) and not any(f["rule"] == "CH_SECTOR_RS_001" for f in side["findings"])


def test_indicators_with_other_settings_or_without_a_rule_are_named(shown_chart):
    r = shown_chart(days(100), drawn=[{"id": "rsi", "params": {"length": 7}}, {"id": "supertrend", "params": {}}])
    said_ = " ".join(r["limits"])
    assert "other settings than the app’s screeners use" in said_ and "without a reading here: Supertrend" in said_
    assert [f["rule"] for f in r["findings"]] == ["CH_RANGE_MOVE_001"]


def test_an_unfinished_candle_is_left_out_and_averaged_candles_are_said(shown_chart):
    d = days(60, until=date(2026, 12, 24))
    d[-1].complete = False
    r = shown_chart(d, heikin=True)
    assert r["data_timestamp"] == "2026-12-23" and any("not final, and is left out" in x for x in r["limits"]) and any("Heikin Ashi" in x for x in r["limits"])


def test_no_more_findings_than_a_reader_takes_in(shown_chart):
    drawn = [SMA] + [{"id": i, "params": {}} for i in ("rsi", "macd", "bollinger", "vol_sma", "bb_strategy", "rsi_strategy")]
    r = shown_chart(days(200, price=lambda i: 100 + (i * 7) % 13), drawn=drawn)
    assert len(r["findings"]) <= CFG["chart_most"] + 1             # and at most the page's own reading of what is missing


def test_a_chart_without_completed_candles_and_wrong_requests(shown_chart):
    d = days(5)
    d[-1].complete = False
    with pytest.raises(LookupError):
        shown_chart(d, first=-1)
    for wrong in ({"tf": "7M5"}, {"rsi": 70}, {"panel": "news"}, {"start": -1}, {"drawn": [{"id": "rsi", "value": 70}]}):
        with pytest.raises(ValueError):
            ex.ChartIn(**{"symbol": "ACME", "tf": "1D", "start": 0, "end": 1} | wrong)
    with pytest.raises(ValueError):
        ex.SeasonsIn(symbol="ACME", span=7)
