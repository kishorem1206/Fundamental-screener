"""R7: moves on results days. Session rules (15:30 IST, weekends and holidays), earliest broadcast per quarter read
as IST wall clock, the Nifty subtraction and the summary, against hand-worked cases."""
from datetime import date, datetime
from types import SimpleNamespace

from app.fundamental.results import reaction as rx

DAYS = [date(2026, 10, d) for d in (6, 7, 8, 9, 12, 13)]          # 10 and 11 Oct: weekend


def test_after_close_reacts_next_session():
    assert rx.sessions_for(datetime(2026, 10, 8, 18, 36), DAYS) == (date(2026, 10, 8), date(2026, 10, 9))
    assert rx.sessions_for(datetime(2026, 10, 8, 15, 30), DAYS) == (date(2026, 10, 8), date(2026, 10, 9))


def test_before_open_or_during_session_reacts_same_day():
    assert rx.sessions_for(datetime(2026, 10, 8, 7, 5), DAYS) == (date(2026, 10, 7), date(2026, 10, 8))
    assert rx.sessions_for(datetime(2026, 10, 8, 13, 0), DAYS) == (date(2026, 10, 7), date(2026, 10, 8))


def test_weekend_broadcast_reacts_on_monday():
    assert rx.sessions_for(datetime(2026, 10, 10, 11, 0), DAYS) == (date(2026, 10, 9), date(2026, 10, 12))
    assert rx.sessions_for(datetime(2026, 10, 9, 20, 0), DAYS) == (date(2026, 10, 9), date(2026, 10, 12))


def test_no_session_after_or_before_gives_nothing():
    assert rx.sessions_for(datetime(2026, 10, 13, 18, 0), DAYS) is None
    assert rx.sessions_for(datetime(2026, 10, 1, 9, 0), DAYS) is None


def test_relative_move_subtracts_the_nifty():
    closes = {d: 100.0 + i for i, d in enumerate(DAYS)}            # 8 Oct 102, 9 Oct 103
    nifty = {d: 1000.0 for d in DAYS} | {date(2026, 10, 9): 1010.0}
    [r] = rx.reactions([(date(2026, 9, 30), datetime(2026, 10, 8, 19, 0))], closes, nifty)
    assert r["on"] == "2026-10-09" and r["move"] == round(103 / 102 - 1, 5) and r["nifty"] == 0.01
    assert r["relative"] == round(103 / 102 - 1 - 0.01, 5)
    [r] = rx.reactions([(date(2026, 9, 30), datetime(2026, 10, 8, 19, 0))], closes, {})
    assert r["relative"] is None


def test_summary_needs_four_and_uses_sizes():
    rows = [{"move": m, "relative": r} for m, r in ((0.03, 0.02), (-0.02, -0.04), (0.01, 0.005), (-0.05, -0.03), (0.0, None))]
    s = rx.summarise(rows)
    assert s["events"] == 4 and s["beat"] == 2 and s["lagged"] == 2
    assert abs(s["typical_relative"] - 0.025) < 1e-12 and s["largest_down"] == -0.04
    assert rx.summarise(rows[:3]) is None


def test_earliest_broadcast_per_quarter_on_the_indian_clock(monkeypatch):
    import app.ingestion.nse_filings as nf
    IST = nf.IST                                              # the parser tags NSE's times IST (fixed 7 Dec 2026)
    import app.infrastructure.redis.client as rc
    monkeypatch.setattr(rc, "cache_get_json", lambda k: None)
    monkeypatch.setattr(rc, "cache_set_json", lambda k, v, ttl=0: None)
    q = date(2026, 9, 30)
    filings = [SimpleNamespace(period_end=q, published_at=datetime(2026, 10, 8, 22, 7, tzinfo=IST)),
               SimpleNamespace(period_end=q, published_at=datetime(2026, 10, 8, 18, 30, tzinfo=IST)),
               SimpleNamespace(period_end=date(2026, 6, 30), published_at=None)]
    monkeypatch.setattr(nf, "NseFilings", lambda: SimpleNamespace(results=lambda s: filings))
    out = rx.broadcasts("XYZ")
    assert out == [(q, datetime(2026, 10, 8, 18, 30))]             # the earliest, on the Indian clock
