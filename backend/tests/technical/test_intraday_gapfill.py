"""5-minute gap fill (app/technical/bollinger/gapfill.py): finds trading days with no or partial 5-minute candles in
Yahoo's 60-day window, fills only those stocks, never on holidays or today, once a day per stock on chart open."""
from datetime import date, datetime

from sqlalchemy import text

from app.technical.bollinger import gapfill as g
from app.technical.bollinger.sessions import IST

NOW = datetime(2026, 12, 7, 20, 30, tzinfo=IST)


def test_gaps_use_the_nse_calendar_and_skip_today(db):
    days = g.trading_days(db, date(2026, 11, 19), date(2026, 12, 7))
    assert date(2026, 11, 24) not in days and date(2026, 11, 22) not in days      # a holiday and a Sunday
    found = g.gaps(db, ["NSE:RELIANCE"], NOW)
    assert all(d < NOW.date() and d in g.trading_days(db, d, d) for d in found.get("NSE:RELIANCE", []))


def test_a_planted_partial_day_is_found(db):
    day = g.trading_days(db, date(2026, 11, 10), date(2026, 11, 30))[3]
    db.execute(text("delete from intraday_bars where stock_id = 'NSE:RELIANCE' and interval = '5m' and (bar_start at time zone 'Asia/Kolkata')::date = :d "
                    "and extract(hour from bar_start at time zone 'Asia/Kolkata') >= 12"), {"d": day})
    assert day in g.gaps(db, ["NSE:RELIANCE"], NOW)["NSE:RELIANCE"]


def test_fill_only_backfills_stocks_with_gaps(db, monkeypatch):
    seen = []
    import app.technical.bollinger.backfill as bf
    monkeypatch.setattr(bf, "backfill", lambda _db, ids, intervals=("5m", "60m"): seen.append((ids, intervals)) or {"5m": 0})
    monkeypatch.setattr(g, "gaps", lambda _db, ids, now=None: {i: [date(2026, 12, 1)] for i in ids if i == "NSE:AAA"})
    monkeypatch.setattr(g, "_remember", lambda left: None)
    out = g.fill(db, ["NSE:AAA", "NSE:BBB"], NOW)
    assert seen == [(["NSE:AAA"], ("5m",))] and out["stocks_with_gaps"] == 1


def test_chart_open_tries_once_a_day(db, monkeypatch):
    calls = []
    monkeypatch.setattr(g, "gaps", lambda _db, ids, now=None: {ids[0]: [date(2026, 12, 1)]})
    monkeypatch.setattr(g, "fill", lambda _db, ids, now=None: calls.append(ids) or {"ok": True})
    g._tried.pop("NSE:ZZZ", None)
    assert g.fill_on_open(db, "NSE:ZZZ", NOW) == {"ok": True}
    assert g.fill_on_open(db, "NSE:ZZZ", NOW) is None and len(calls) == 1


def test_days_yahoo_cannot_fill_are_not_asked_again(monkeypatch):
    """A day still short after a fill (the Muhurat hour, a thin stock) is remembered and skipped next time."""
    import app.infrastructure.redis.technical_client as rc
    from app.technical.bollinger import gapfill as g

    class Fake:
        def __init__(self): self.kv = {}
        def mget(self, keys): return [self.kv.get(k) for k in keys]
        def pipeline(self): return self
        def set(self, k, v, ex=None): self.kv[k] = v
        def execute(self): pass
    fake = Fake()
    monkeypatch.setattr(rc, "get_redis", lambda: fake)
    g._remember({"NSE:AAA": [date(2026, 11, 8)]})
    g._remember({"NSE:AAA": [date(2026, 11, 9)]})
    assert g._tried_days(["NSE:AAA", "NSE:BBB"]) == {"NSE:AAA": {date(2026, 11, 8), date(2026, 11, 9)}}
