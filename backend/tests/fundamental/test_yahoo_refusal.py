"""An analysis does not need Yahoo: statements are Screener's, price and market value NSE's (Kotak stopped at its first step, 23 Dec 2026)."""
from app.ingestion import yfinance_client as yf_client


class _Refuses:
    def __init__(self, *_a):
        pass

    @property
    def info(self):
        raise RuntimeError("Too Many Requests. Rate limited. Try after a while.")


def test_the_last_good_copy_is_used_without_its_old_prices(monkeypatch):
    kept = {"yf:last:nse:kotakbank": {"income": {"net_income": {"FY2026": 1.0}}, "balance": {}, "cash_flow": {}, "market": {"beta": 0.9, "current_price": 100.0, "market_cap": 5.0}, "error": None}}
    monkeypatch.setattr(yf_client, "cache_get_json", kept.get)
    monkeypatch.setattr(yf_client.yf, "Ticker", _Refuses)
    got = yf_client.fetch_financial_data("NSE", "KOTAKBANK")
    assert got["market"] == {"beta": 0.9} and got["income"] and got["error"] is None
    assert "Too Many Requests" in got["refused"]
    from app.fundamental.quick_analysis.runner import _is_throttled
    assert _is_throttled(got)      # the bulk run still slows down


def test_without_a_copy_the_refusal_is_reported(monkeypatch):
    monkeypatch.setattr(yf_client, "cache_get_json", lambda *_: None)
    monkeypatch.setattr(yf_client.yf, "Ticker", _Refuses)
    got = yf_client.fetch_financial_data("NSE", "KOTAKBANK")
    assert not got["income"] and "Too Many Requests" in got["error"]


def test_metrics_can_be_worked_out_from_nothing():
    from app.fundamental.calculations.engine import compute_metrics
    assert isinstance(compute_metrics(yf_client._empty_result("NSE", "X")), dict)
