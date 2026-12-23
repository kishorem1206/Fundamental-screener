"""Technical signals, hourly candles and the screener's own arithmetic."""
import random
import time
from datetime import date, datetime, timedelta

import pytest

from app.fno.analysis import screener, signals
from app.fno.analysis.chain import max_pain
from app.fno.analysis.pricing import IST
from app.fno.marketdata.hourly import HourlyCandles, _finished
from app.fno.marketdata.models import DataUnavailable, OptionQuote


def days(n, end=date(2026, 12, 22), close=lambda i: 100.0, wick=1.0):
    out, d = [], end
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d -= timedelta(days=1)
    return [(x.isoformat(), (close(i), close(i) + wick, close(i) - wick, close(i))) for i, x in enumerate(reversed(out))]


def test_weeks_and_months_carry_their_last_trading_day():
    d = days(12, end=date(2026, 12, 2), close=float)  # Tuesday 17 November to Wednesday 2 December
    weeks, months = signals.group(d, "W"), signals.group(d, "M")
    assert [x for x, _ in weeks] == ["2026-11-20", "2026-11-27", "2026-12-02"] and [x for x, _ in months] == ["2026-11-30", "2026-12-02"]
    assert weeks[1][1] == (4.0, 9.0, 3.0, 8.0)  # first open, highest, lowest, last close
    assert signals.group(d, "D") == d


@pytest.mark.parametrize("day, frame, more", [("2026-12-22", "W", True), ("2026-12-25", "W", False), ("2026-12-31", "M", False), ("2026-12-30", "M", True), ("2026-10-30", "M", False), ("2026-12-22", "D", False)])
def test_a_week_or_month_still_running_is_marked(day, frame, more):
    assert signals.unfinished(day, frame) is more


def test_a_moving_average_counts_only_when_the_candle_reaches_it():
    d = days(60, close=lambda i: 100.0 + i)
    assert not [s for s in signals.recent(d, "D") if s["kind"] == "ma"]
    low = d[:-1] + [(d[-1][0], (159.0, 160.0, 130.0, 158.0))]  # falls through the 50-day average, then recovers
    s, = [s for s in signals.recent(low, "D") if s["kind"] == "ma"]
    assert (s["day"], s["name"], s["above"], s["frame"]) == ("2026-12-22", "50", True, "D")
    assert s["level"] == pytest.approx((sum(range(110, 159)) + 158) / 50)  # its own close is part of the average


def test_candle_patterns_and_the_ones_marked_as_more():
    d = days(30, close=lambda i: 100.0 + i % 2, wick=0.5)
    d = [(day, (b[0] - 0.4, *b[1:])) for day, b in d]
    d[-2], d[-1] = (d[-2][0], (101.0, 101.2, 99.8, 100.0)), (d[-1][0], (99.5, 103.05, 99.45, 103.0))
    found = {s["name"]: s for s in signals.recent(d, "D") if s["day"] == d[-1][0]}
    assert found["Bullish engulfing"]["side"] == 1 and not found["Bullish engulfing"]["more"] and "Bullish marubozu" in found
    assert not set(signals.MAIN) & set(signals.MORE)


SBIN = [("2026-07-17", 1023.5, 1048.0, 1011.4, 1044.3), ("2026-07-24", 1041.6, 1067.0, 1000.8, 1015.0), ("2026-07-31", 1020.3, 1034.3, 1007.6, 1027.4), ("2026-08-07", 1035.0, 1124.5, 1030.9, 1097.2),
        ("2026-08-14", 1108.0, 1113.3, 1060.4, 1067.7), ("2026-08-21", 1064.2, 1068.8, 1040.1, 1048.7), ("2026-08-28", 1047.9, 1062.3, 1031.3, 1047.5), ("2026-09-04", 1041.2, 1060.0, 1016.1, 1016.1),
        ("2026-09-11", 1020.8, 1021.7, 992.4, 995.7), ("2026-09-18", 994.0, 1000.9, 968.0, 996.2), ("2026-09-25", 993.6, 1000.1, 975.8, 983.0), ("2026-10-01", 980.1, 982.5, 945.8, 954.1),
        ("2026-10-09", 959.0, 969.45, 937.5, 959.1), ("2026-10-16", 960.2, 965.9, 937.9, 962.6), ("2026-10-23", 962.6, 983.8, 949.95, 958.6), ("2026-10-30", 956.5, 971.9, 943.4, 961.85),
        ("2026-11-08", 965.0, 1025.0, 961.2, 1016.0), ("2026-11-13", 1030.0, 1090.7, 1022.3, 1080.0), ("2026-11-20", 1083.0, 1174.9, 1082.0, 1165.1), ("2026-11-27", 1178.55, 1181.6, 1123.05, 1123.9),
        ("2026-12-04", 1126.1, 1164.5, 1106.8, 1126.9), ("2026-12-11", 1124.1, 1144.6, 1118.4, 1141.0), ("2026-12-18", 1135.0, 1137.7, 1070.7, 1112.0)]  # real weeks


def test_the_weekly_patterns_sensibull_lists_for_sbin():
    found = [(s["day"], s["name"]) for s in signals.recent([(d, b) for d, *b in SBIN], "W") if s["kind"] == "candle" and not s["more"] and s["day"] > "2026-11"]
    assert {("2026-12-04", "Bullish harami"), ("2026-11-20", "Bullish marubozu"), ("2026-11-13", "Bullish marubozu"), ("2026-11-08", "Bullish marubozu")} <= set(found)
    assert set(found) - {("2026-11-27", "Dark cloud cover")} == set(found[:1] + found[2:])  # it does not list this one, which qualifies by 15 paise


def test_patterns_of_an_index_count_as_more():
    rows = signals.recent([(d, b) for d, *b in SBIN], "W", index=True)
    assert rows and all(s["more"] for s in rows if s["kind"] == "candle")


def test_the_record_counts_what_happened_next():
    d = days(120, close=lambda i: 100.0 + (i % 10 == 0))
    r = signals.record(d, "D", "ma", "50")
    assert len(r["candles"]) == len(r["average"]) == 90 and r["times"] == 120 - 49 - signals.AFTER and r["since"] == d[0][0]
    assert 0 < r["rose"] < 0.2 and signals.record(days(10), "D", "ma", "50")["rose"] is None


def test_max_pain_agrees_with_the_chain():
    rnd = random.Random(3)
    for _ in range(40):
        options = [(float(k), s, rnd.randrange(0, 500)) for k in range(100, 160, rnd.choice((5, 10))) for s in ("CE", "PE")]
        quotes = [OptionQuote(f"{k}{s}", k, s, 1, 1.0, None, None, 0, oi) for k, s, oi in options]
        assert screener.pain(options) == max_pain(quotes)
    assert screener.pain([(100.0, "CE", 0)]) is None and screener.pain([]) is None


def test_nearest_volatility_percentile_and_usual_volume():
    row = lambda day, expiry, iv: (day, expiry, 1, 100.0, iv, 0, 1, 1)  # noqa: E731
    assert screener.nearest_ivs([row("2026-12-21", "2026-12-29", 0.2), row("2026-12-21", "2027-01-25", 0.3), row("2026-12-29", "2026-12-29", 0.9), row("2026-12-29", "2027-01-25", 0.4)]) == [("2026-12-21", 0.2), ("2026-12-29", 0.4)]
    past = [i / 100 for i in range(100)]
    assert screener.percentile(0.25, past) == 0.25 and screener.percentile(0.25, past[:20]) is None and screener.percentile(None, past) is None
    shares = {f"2026-{m:02d}-{d:02d}": 100 for m in range(1, 5) for d in range(1, 28)}
    assert screener.usual_volume(shares, {}, "2026-12-01") == 100 and screener.usual_volume(shares, {}, "2026-01-20") is None
    assert screener.usual_volume(shares, dict.fromkeys(shares, 0.5), "2026-12-01") == 200  # twice the shares since a split


def test_pcr_of_the_next_expiries_together_and_apart():
    row = lambda day, expiry, ce, pe: (day, expiry, 65, 100.0, 0.1, 0, ce, pe)  # noqa: E731
    rows = [row("2026-12-22", "2026-12-22", 9, 9), row("2026-12-22", "2027-01-25", 100, 150), row("2026-12-22", "2026-12-29", 300, 150), row("2026-12-22", "2027-01-05", 100, 75),
            row("2026-12-22", "2027-01-12", 0, 9), row("2026-12-22", "2027-01-19", 5, 900), row("2026-12-22", "2027-02-23", 100, 900), row("2026-12-21", "2026-12-29", 1, 9)]
    total, each = screener.pcrs(rows, "2026-12-22")
    assert total == 0.75 and each == [("2026-12-29", 0.5, True), ("2027-01-05", 0.75, True), ("2027-01-12", None, False), ("2027-01-19", 180, False), ("2027-01-25", 1.5, True)]
    assert screener.pcrs([], "2026-12-22") == (None, [])


def test_live_prices_replace_the_close():
    row = {"day": "2026-12-22", "close": 100.0, "change": 0.0, "usual_volume": 1_000.0, "volume_ratio": 1.0, "future": 100.5, "future_change": 0.0, "future_oi": 200, "month_oi_change": 0.1,
           "oi_change": 0.05, "near_oi_change": 0.04, "oi_action": None, "oi_live": False, "ois": {"2026-12-29": 200, "2027-01-25": 100}, "turnover": {"2026-12-22": 1e5}, "atm_iv": 0.2, "atm_iv_change": 0.01, "ivs": [0.1] * 100, "ivp": 1.0, "month_pcr": 0.8, "max_pain": 100}
    day = {"day": "2026-12-23", "bar": (100, 103, 99, 102.0), "before": 100.0, "volume": 1_500}
    month = {"at": datetime(2026, 12, 23, 11, tzinfo=IST), "price": 102.51, "before": 100.5, "oi": 220, "ois": {"2026-12-29": 220, "2027-01-25": 110, "2027-02-23": 6}}
    r = screener.refreshed(row, day, month, 0.22)
    assert (r["change"], r["volume_ratio"], r["month_oi_change"], r["future_change"]) == tuple(pytest.approx(x) for x in (0.02, 1.5, 0.1, 0.02))
    assert r["oi_action"] == "Long build-up" and r["oi_live"] and (r["oi_change"], r["near_oi_change"]) == (pytest.approx(0.12), pytest.approx(0.1)) and r["turnover"] == {"2026-12-22": 1e5, "2026-12-23": 102 * 1_500} and r["atm_iv_change"] == pytest.approx(0.02) and r["month_pcr"] == 0.8
    same = screener.refreshed(row, {**day, "day": "2026-12-22"}, {**month, "at": datetime(2026, 12, 22, 15, tzinfo=IST)}, 0.22)  # Kite still shows the stored day
    assert (same["month_oi_change"], same["oi_change"], same["oi_action"], same["oi_live"]) == (0.1, 0.05, "Long build-up", False) and same["atm_iv_change"] == pytest.approx(0.03)
    assert screener.refreshed(row, None, None, None) == row


def test_open_interest_of_three_months_and_what_it_says():
    was = {"2026-12-29": 800, "2027-01-25": 150, "2027-02-23": 50}
    assert screener.oi_changes({"2026-12-29": 500, "2027-01-25": 450, "2027-02-23": 80}, was) == (pytest.approx(0.03), pytest.approx(0))  # moved on, not closed
    three, two = screener.oi_changes({"2027-01-25": 165, "2027-02-23": 55, "2027-03-30": 10}, was)  # the day after an expiry
    assert (three, two) == (pytest.approx(0.15), pytest.approx(0.1))
    assert screener.oi_changes({}, was) == screener.oi_changes(dict.fromkeys(was, 0), was) == screener.oi_changes(was, {}) == (None, None)
    assert screener.action(0.012, 0.04) == "Long build-up" and screener.action(-0.012, 0.04) == "Short build-up" and screener.action(0.012, -0.04) == "Short covering"
    assert screener.action(0.009, 0.4) is None and screener.action(0.05, 0.029) is None and screener.action(None, 0.4) is None


def test_a_bonus_and_split_do_not_change_what_was_traded():
    """As BOSCHLTD on 23 Dec 2026: 20 shares for 1. Money traded needs no adjusting, the number of shares does."""
    before, after = "2026-12-22", "2026-12-23"
    past = [f"2026-{m:02d}-{d:02d}" for m in range(8, 11) for d in range(1, 29)]
    daily = {"B": [(d, 54_000.0, 1_000) for d in [*past, before]] + [(after, 2_700.0, 20_000)]}
    chain = {"B": [(d, "2026-12-29", 500 if d == after else 25, 100.0, 0.2, 1.0, 1, 1, 1) for d, *_ in daily["B"]]}
    futures = {"B": {before: {"2026-12-29": (54_000.0, 1_000)}, after: {"2026-12-29": (2_700.0, 20_000)}}}
    r, = screener.rows("2026-12", [{"symbol": "B", "day": after}], daily, chain, futures, {}, {"B": {**dict.fromkeys([*past, before], 100), after: 2_000}})
    assert r["turnover"] == {before: 5_400_000, after: 5_400_000} and r["volume_ratio"] == pytest.approx(1) and r["oi_change"] == pytest.approx(0) and not r["oi_live"]


def test_liquid_stocks_are_the_busiest_of_two_days():
    row = lambda n, a, b: {"symbol": f"S{n}", "turnover": {"2026-12-21": 1e9, "2026-12-22": a, "2026-12-23": b}}  # noqa: E731
    rows = [row(n, 100 - n, 100 - n) for n in range(60)] + [row(99, 1, 500), {"symbol": "NIFTY", "turnover": {}}]
    assert screener.mark_liquid(rows) == 51 and {r["symbol"] for r in rows if r["liquid"]} == {f"S{n}" for n in range(50)} | {"S99", "NIFTY"}
    bare = [{"symbol": "S1", "turnover": {}}]
    assert screener.mark_liquid(bare) == 0 and bare[0]["liquid"]  # nothing is known yet, so nothing is hidden


@pytest.mark.parametrize("now, last", [("09:40", "2026-12-22T15:15"), ("10:15", "2026-12-23T09:15"), ("15:20", "2026-12-23T14:15"), ("15:30", "2026-12-23T15:15"), ("08:00", "2026-12-22T15:15")])
def test_only_finished_hours_count(now, last):
    assert _finished(datetime.fromisoformat(f"2026-12-23T{now}:00+05:30")) == last


def test_hourly_candles_load_in_the_background_and_report_a_failure():
    now = datetime(2026, 12, 23, 11, 30, tzinfo=IST)

    class Kite:
        asked = []

        def days(self, names):
            return {n: {"token": i} for i, n in enumerate(names)}  # 0 is no token

        def hours(self, token, since, until):
            self.asked.append((token, since))
            return [(datetime(2026, 12, 23, h, 15, tzinfo=IST), 1, 2, 0, 1.5) for h in (9, 10, 11)]

    def settled(h, kite):
        for _ in range(200):
            bars, loading = h.read(kite, ["NONE", "NIFTY"], now)
            if loading is None:
                return bars
            time.sleep(0.01)
        raise AssertionError("still loading")

    h, kite = HourlyCandles(), Kite()
    assert [t for t, _ in settled(h, kite)["NIFTY"]] == ["2026-12-23T09:15", "2026-12-23T10:15"]  # the 11:15 candle is not over
    assert len(kite.asked) == 1 and settled(h, kite) and len(kite.asked) == 1  # not asked again within the hour

    class Broken(Kite):
        def days(self, names):
            raise DataUnavailable("Kite is down.")

    h = HourlyCandles()
    assert settled(h, Broken()) == {} and h.error == "Kite is down."
