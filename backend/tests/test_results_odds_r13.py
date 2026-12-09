"""R13: results broadcast times read by date range, and the results-odds model. The feeds are parsed and split at the
cap; every fact is known before the results; the test year is never used to fit; the regression recovers a known
model."""
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd

from app.fundamental.results import broadcasts as bc
from app.fundamental.results import odds


def test_parse_both_feeds_and_keep_the_earliest():
    legacy = bc.parse_legacy([{"symbol": "TCS", "toDate": "30-Jun-2022", "broadCastDate": "08-Jul-2022 17:38:04", "consolidated": "Consolidated"},
                              {"symbol": "TCS", "toDate": "30-Jun-2022", "broadCastDate": "09-Jul-2022 10:00:00", "consolidated": "Consolidated"},
                              {"symbol": "X", "toDate": None, "broadCastDate": "09-Jul-2022 10:00:00"}])
    integ = bc.parse_integrated([{"symbol": "INFY", "qe_Date": "30-SEP-2026", "broadcast_Date": None, "creation_Date": "16-Oct-2026 16:05:48",
                                  "consolidated": "Standalone"}])
    rows = bc.earliest(legacy + integ)
    assert len(rows) == 2
    tcs = next(r for r in rows if r["symbol"] == "TCS")
    assert tcs["quarter_end"] == date(2022, 6, 30) and tcs["basis"] == "CONSOLIDATED"
    assert (tcs["broadcast_at"].hour, tcs["broadcast_at"].minute) == (17, 38)                # the IST clock time
    assert tcs["broadcast_at"].utcoffset() == timedelta(hours=5, minutes=30)
    infy = next(r for r in rows if r["symbol"] == "INFY")
    assert infy["basis"] == "STANDALONE" and infy["feed"] == "integrated"


def test_months_cover_the_range():
    m = bc.months(date(2022, 1, 15), date(2022, 3, 10))
    assert m == [(date(2022, 1, 15), date(2022, 1, 31)), (date(2022, 2, 1), date(2022, 2, 28)), (date(2022, 3, 1), date(2022, 3, 10))]


class _FakeNse:
    """The integrated feed stops at 3,000 rows: a month of 4,000 must be split."""
    def __init__(self, per_day):
        self.per_day = per_day

    def _json(self, path):
        q = dict(p.split("=", 1) for p in path.split("?", 1)[1].split("&"))
        a, b = (datetime.strptime(q[k], "%d-%m-%Y").date() for k in ("from_date", "to_date"))
        rows = [{"symbol": f"S{d.day}_{i}", "qe_Date": "30-JUN-2026", "creation_Date": f"{d:%d-%b-%Y} 16:00:00", "consolidated": "Consolidated"}
                for d in (a + timedelta(days=k) for k in range((b - a).days + 1)) for i in range(self.per_day)]
        return {"data": rows[:3000], "totalCount": min(len(rows), 3000)}


def test_a_capped_answer_is_split_until_nothing_is_cut():
    calls = []
    rows = bc.read_range(_FakeNse(130), "integrated", date(2026, 8, 1), date(2026, 8, 31), calls)
    assert len(rows) == 31 * 130                                                                # 4,030 rows, all kept
    assert calls[0][3] >= bc.CAP and all(c[3] < bc.CAP for c in calls[1:])


def _panel(n=320, stocks=3, seed=3):
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2023-01-02", periods=n).date
    close = pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(0, 0.02, (n, stocks)), axis=0)), index=days, columns=[f"NSE:S{i}" for i in range(stocks)])
    high = close * 1.01
    vol = pd.DataFrame(rng.integers(1000, 5000, (n, stocks)).astype(float), index=days, columns=close.columns)
    return close, high, vol


def test_no_fact_uses_data_after_the_session_before():
    close, high, vol = _panel()
    t = 280
    a = odds.features_panel(close, high, vol, odds.market_level(close))
    c2, h2, v2 = close.copy(), high.copy(), vol.copy()
    c2.iloc[t + 1:] *= 3.0; h2.iloc[t + 1:] *= 3.0; v2.iloc[t + 1:] *= 10                     # change everything after t
    b = odds.features_panel(c2, h2, v2, odds.market_level(c2))
    for k in a:
        assert np.allclose(a[k].iloc[:t + 1].to_numpy(), b[k].iloc[:t + 1].to_numpy(), equal_nan=True), k


def test_events_reaction_session_outcome_and_previous_move():
    close, high, vol = _panel()
    days = list(close.index)
    market = odds.market_level(close)
    panel = odds.features_panel(close, high, vol, market)
    d1, d2 = days[250], days[300]
    evts = [("NSE:S0", date(2023, 9, 30), datetime.combine(d1, datetime.min.time()).replace(hour=16)),     # after the close: next session
            ("NSE:S0", date(2023, 12, 31), datetime.combine(d2, datetime.min.time()).replace(hour=11))]    # during the session: that day
    ev = odds.event_table(evts, close, market, panel)
    first, second = ev.iloc[0], ev.iloc[1]
    assert (first["before"], first["on"]) == (days[250], days[251])
    assert (second["before"], second["on"]) == (days[299], days[300])
    move = close.loc[days[251], "NSE:S0"] / close.loc[days[250], "NSE:S0"] - 1
    rel = move - (market.loc[days[251]] / market.loc[days[250]] - 1)
    assert abs(first["rel"] - rel) < 1e-12 and first["y"] == int(rel > 0)
    assert first["prev_rel"] == 0.0 and abs(second["prev_rel"] - first["rel"]) < 1e-12
    assert abs(second["gap50"] - panel["gap50"].loc[days[299], "NSE:S0"]) < 1e-12              # read at the close before


def test_logistic_recovers_a_known_model():
    rng = np.random.default_rng(11)
    X = rng.normal(size=(20000, 3))
    w = np.array([-0.4, 1.0, -0.5, 0.0])
    y = (rng.random(20000) < odds.predict(w, X)).astype(int)
    got = odds.fit_logistic(X, y, ridge=0.0)
    assert np.allclose(got, w, atol=0.06)
    assert abs(odds.auc(np.array([0, 0, 1, 1]), np.array([0.1, 0.4, 0.35, 0.8])) - 0.75) < 1e-12


def test_the_test_year_is_never_fitted_on():
    rng = np.random.default_rng(5)
    n = 3000
    start = date(2022, 1, 3)
    ev = pd.DataFrame({f: rng.normal(size=n) for f in odds.FEATURES})
    ev["on"] = [start + timedelta(days=int(k)) for k in np.sort(rng.integers(0, 1500, n))]
    ev["move"] = 0.01
    ev["y"] = (rng.random(n) < 1 / (1 + np.exp(-ev["gap50"]))).astype(int)
    m = odds.evaluate(ev)
    cutoff = ev["on"].max() - timedelta(days=odds.TEST_DAYS)
    assert m["train"]["events"] == int((ev["on"] <= cutoff).sum()) and m["test"]["events"] == int((ev["on"] > cutoff).sum())
    assert date.fromisoformat(m["train"]["to"]) <= cutoff < date.fromisoformat(m["test"]["from"])
    assert sum(f["train_events"] for f in m["fifths"]) == m["train"]["events"]
    assert m["test"]["auc"] > 0.6 and m["fifths"][4]["test_beat"] > m["fifths"][0]["test_beat"]
    assert odds.fifth_of(-1.0, m["cuts"]) == 1 and odds.fifth_of(2.0, m["cuts"]) == 5
