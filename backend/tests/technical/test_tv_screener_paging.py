"""Pages of a TradingView scan, without the network: a limit holds, a second page follows the first, and bonds, for which TradingView
ignores the range and always sends its first rows, are cut here."""
import pytest

from app.technical.services import tv_screener_service as svc
from app.technical.tradingview_screener import query as library
from app.technical.tradingview_screener.screeners import bond, crypto

ROWS = [{"s": f"X:{i}", "d": [i]} for i in range(30)]


@pytest.fixture
def sent(monkeypatch):
    """TradingView as it answers a visitor who is not logged in (seen 26 Dec 2026)."""
    asked = []

    class Reply:
        ok = True

        def __init__(self, body): self.body = body
        def json(self): return self.body

    def post(url, json, **_):
        asked.append(json["range"])
        a, b = json["range"]
        width = len(json["columns"])
        rows = [{"s": r["s"], "d": r["d"] * width} for r in ROWS]
        if "/bond/" in url:
            return Reply({"totalCount": 36199, "data": rows[:10]})
        if a >= b or a >= len(rows):
            return Reply({"totalCount": 30, "error": f"invalid range [{a}:{b}] (symbols length = 30)", "data": None})
        return Reply({"totalCount": 30, "data": rows[a:b]})

    monkeypatch.setattr(library.requests, "post", post)
    return asked


def _names(q):
    return list(q.get_scanner_data()[1]["ticker"])


def test_a_bond_limit_holds_and_the_query_is_left_as_it_was(sent):
    q = bond().limit(5)
    assert _names(q) == [f"X:{i}" for i in range(5)]
    assert q.query["range"] == [0, 5]


def test_later_bonds_are_never_the_first_ones_again(sent):
    assert _names(bond().offset(5).limit(8)) == ["X:5", "X:6", "X:7"]
    assert _names(bond().offset(10).limit(20)) == []


def test_other_markets_are_asked_as_before(sent):
    assert _names(crypto().offset(3).limit(6)) == ["X:3", "X:4", "X:5"]
    assert sent == [[3, 6]]


def _scan(**kw):
    return svc.tv_screener_service.scan(**{**dict(markets=["india"], columns=["name"], filters=None, sort_by=None, ascending=False, limit=10,
                                                 offset=0, tickers=[], index=None, asset_scope="all", use_cache=False), **kw})


def test_the_pages_of_a_scan_follow_each_other(sent, monkeypatch):
    monkeypatch.setattr(svc, "cache_set", lambda *a, **k: None)
    pages = [[r["ticker"] for r in _scan(offset=o)["rows"]] for o in (0, 10, 20, 30)]
    assert pages == [[f"X:{i}" for i in range(o, o + 10)] for o in (0, 10, 20)] + [[]]
    assert sent == [[0, 10], [10, 20], [20, 30], [30, 40]]


def test_a_real_refusal_is_told(monkeypatch):
    class Reply:
        ok = True
        def json(self): return {"totalCount": 0, "error": "Unknown field \"x\"", "data": None}
    monkeypatch.setattr(library.requests, "post", lambda *a, **k: Reply())
    with pytest.raises(ValueError, match="Unknown field"):
        crypto().get_scanner_data()
