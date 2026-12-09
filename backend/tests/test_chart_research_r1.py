"""R1: the chart Research panel's Snapshot. Its pure parts are tested against hand-worked values: returns over each
period, the 52-week range (highs and lows where held) and the relative points against the Nifty."""
from datetime import date, timedelta

from app.technical.chart import research


def _series(n: int, start: float = 100.0, step: float = 1.0, end: date = date(2026, 12, 4)):
    return [(end - timedelta(days=n - 1 - i), start + step * i) for i in range(n)]


def test_returns_use_the_close_on_or_before_each_lookback():
    s = _series(400)                                   # 100 … 499, one a day
    r = research.returns(s)
    # 1M: last 499 vs the close 30 days earlier (469)
    assert r["1M"] == round((499 / 469 - 1) * 100, 2)
    assert r["1Y"] == round((499 / 134 - 1) * 100, 2)  # 365 days back = index 34 → 134
    assert r["3Y"] is None                             # history shorter than three years


def test_lookback_falls_back_to_the_last_trading_day_before_it():
    end = date(2026, 12, 4)
    s = [(end - timedelta(days=40), 100.0), (end - timedelta(days=25), 110.0), (end, 121.0)]   # no bar exactly 30 days back
    assert research.returns(s)["1M"] == 21.0          # uses the bar 40 days back


def test_52_week_range_prefers_highs_and_lows():
    s = _series(400)
    hl = [(d, c + 5, c - 5) for d, c in s]
    r = research.range_52w(s, hl)
    assert r["high"] == 504.0 and r["low"] == 134 + 1 - 5 and r["source"] == "NSE daily highs and lows"
    assert r["from_high_pct"] == round((499 / 504 - 1) * 100, 2)
    closes_only = research.range_52w(s, [])
    assert closes_only["high"] == 499.0 and closes_only["source"] == "NSE daily closes"


def test_relative_points_are_stock_minus_index():
    stock, index = _series(400, 100, 1), _series(400, 100, 0.5)
    rows = {r["period"]: r for r in research.vs_nifty(stock, index)}
    one = rows["1M"]
    assert one["relative_pts"] == round(one["stock"] - one["index"], 2)
    assert rows["3Y"]["relative_pts"] is None


def test_empty_history_is_handled():
    assert research.range_52w([]) is None
    assert all(v is None for v in research.returns([]).values())


# ── R2 ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_read_only_research_context_never_starts_a_deep_report(monkeypatch):
    """The chart's Research panel reads research context with start=false: a company without a deep report gets
    'not built', and no build is started. The default (Full Analysis) still starts one, as before."""
    from types import SimpleNamespace

    import app.fundamental.bie.jobs as jobs
    import app.routes.analysis.bie as bie
    from app.reporting import research_context

    started = []
    monkeypatch.setattr(bie, "_built_at", lambda db, sid: None)
    monkeypatch.setattr(jobs, "start_in_background", lambda symbol, if_older_than=None: started.append(symbol) or "started")
    stock = SimpleNamespace(id="NSE:XYZ", symbol="XYZ")
    assert research_context._valuation_and_segments(None, stock, start_deep=False) == {"deep_report": False, "deep_report_status": "not built"}
    assert started == []
    assert research_context._valuation_and_segments(None, stock)["deep_report_status"] == "started"
    assert started == ["XYZ"]
