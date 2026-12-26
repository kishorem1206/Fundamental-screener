"""Zerodha's live feed: the packets, the connection's life, and how the chain, watchlist and positions use it."""
import json
import logging
import struct
import threading
import time
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from websockets.sync.server import serve

from app.fno.analysis.pricing import IST
from app.fno.marketdata import ticker as module
from app.fno.marketdata.eod import EodStore
from app.fno.marketdata.kite import KiteData
from app.fno.marketdata.models import Login
from app.fno.marketdata.service import MarketService
from app.fno.marketdata.ticker import Ticker, packets, read_packet
from app.fno.web.app import create_app
from tests.fno.test_marketdata import EXP, NO_WAIT, NOW, QUOTES, FakeKite

AT = int(datetime(2026, 12, 23, 13, 30, 5, tzinfo=IST).timestamp())
SPOT, VIX = 256265, 264969


def full(token, last, bid=0.0, ask=0.0, oi=0, volume=10, traded=AT - 1, at=AT):
    p = lambda x: round(x * 100)  # noqa: E731
    head = struct.pack(">16I", token, p(last), 1, p(last), volume, 1, 1, p(1), p(2), p(1), p(200), traded, oi, 0, 0, at)
    return head + b"".join(struct.pack(">IIH2x", 5, p(x), 1) for x in [bid, 0, 0, 0, 0, ask, 0, 0, 0, 0])


def index(token, last, at=AT):
    return struct.pack(">8I", token, round(last * 100), 2550000, 2530000, 2540000, 2536000, 0, at)


def message(*some):
    return len(some).to_bytes(2, "big") + b"".join(len(p).to_bytes(2, "big") + p for p in some)


def until(true, seconds=5.0):
    end = time.monotonic() + seconds
    while not true():
        assert time.monotonic() < end, "it did not happen in time"
        time.sleep(0.01)


def test_a_packet_reads_like_kites_own_quote():
    q = read_packet(full(1, 160.05, 159.9, 160.1, 3_000_000_000, 4_000_000_000))
    assert (q["instrument_token"], q["last_price"], q["oi"], q["volume"]) == (1, 160.05, 3_000_000_000, 4_000_000_000)
    assert q["ohlc"] == {"open": 1, "high": 2, "low": 1, "close": 200} and q["timestamp"] == datetime.fromtimestamp(AT, IST)
    assert q["depth"]["buy"][0]["price"] == 159.9 and q["depth"]["sell"][0]["price"] == 160.1 and len(q["depth"]["buy"]) == 5
    assert read_packet(full(1, 0, traded=0))["last_trade_time"] is None
    i = read_packet(index(SPOT, 25410.5))
    assert (i["last_price"], i["ohlc"]) == (25410.5, {"open": 25400, "high": 25500, "low": 25300, "close": 25360}) and i["timestamp"].hour == 13


def test_messages_are_split_and_broken_ones_are_harmless():
    a, b = full(1, 10), index(SPOT, 5)
    assert list(packets(message(a, b))) == [a, b]
    assert list(packets(b"\x00")) == [] and list(packets(b"")) == []  # the beat between prices
    assert list(packets(message(a, b)[:-1])) == [a] and list(packets(b"\x00\x02\x00\x00\x00")) == []


class Feed:
    """Zerodha's end of the line."""

    def __init__(self):
        self.lines, self.paths, self.heard = [], [], []
        self.server = serve(self._talk, "127.0.0.1", 0)
        self.url = f"ws://127.0.0.1:{self.server.socket.getsockname()[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def _talk(self, line):
        self.paths.append(line.request.path)
        self.lines.append(line)
        for text in line:
            self.heard.append(json.loads(text))

    def send(self, data):
        self.lines[-1].send(data)

    def asked(self, what):
        return [m["v"] for m in self.heard if m["a"] == what]


@pytest.fixture
def feed(monkeypatch):
    f = Feed()
    monkeypatch.setattr(module, "URL", f.url)
    yield f
    f.server.shutdown()


@pytest.fixture
def login():
    return [Login(True, "key", "secret-token")]


@pytest.fixture
def ticker(feed, login):
    t = Ticker(lambda: login[0])
    yield t
    t.stop()


def test_it_connects_when_asked_and_gives_the_newest_price(feed, ticker):
    assert ticker.read(["NFO:A"]) == {} and not ticker.streaming and not feed.lines  # nothing is open until a page asks
    ticker.follow({"NFO:A": (1, {"last_price": 5.0}), "NFO:B": (2, None)})
    assert ticker.read(["NFO:A", "NFO:B", "NFO:C"]) == {"NFO:A": {"last_price": 5.0}, "NFO:B": None} and ticker.streaming
    until(lambda: feed.asked("mode"))
    assert feed.asked("subscribe") == [[1, 2]] and feed.asked("mode") == [["full", [1, 2]]]
    feed.send(message(full(1, 6.0), full(9, 1.0)))
    until(lambda: (ticker.read(["NFO:A"])["NFO:A"] or {})["last_price"] == 6.0)
    feed.send(message(full(1, 6.5)))
    until(lambda: ticker.read(["NFO:A"])["NFO:A"]["last_price"] == 6.5)
    feed.send('{"type": "order", "data": {}}')  # news of an order is not read
    ticker.follow({"NFO:C": (3, None)})
    until(lambda: len(feed.asked("subscribe")) == 2)
    assert feed.asked("subscribe")[1] == [3] and len(feed.lines) == 1  # the same line


def test_a_price_is_not_used_after_the_line_drops(feed, ticker, monkeypatch):
    monkeypatch.setattr(module, "FRESH", 0.0)
    ticker.follow({"NFO:A": (1, None)})
    until(lambda: feed.asked("mode"))
    feed.send(message(full(1, 6.0)))
    until(lambda: ticker.read(["NFO:A"]))
    feed.lines[0].close()
    until(lambda: ticker.read(["NFO:A"]) == {})
    until(lambda: len(feed.asked("mode")) == 2)  # it connects again by itself and asks for the same
    assert ticker.read(["NFO:A"]) == {}
    feed.send(message(full(1, 7.0)))
    until(lambda: ticker.read(["NFO:A"]))
    assert ticker.read(["NFO:A"])["NFO:A"]["last_price"] == 7.0


def test_a_silent_line_is_not_trusted(feed, ticker, monkeypatch):
    monkeypatch.setattr(module, "SILENT", 0.6)
    monkeypatch.setattr(module, "FRESH", 0.0)
    ticker.follow({"NFO:A": (1, None)})
    until(lambda: feed.asked("mode"))
    feed.send(message(full(1, 6.0)))
    until(lambda: ticker.read(["NFO:A"]))
    for _ in range(6):  # beats keep an unchanged price good
        time.sleep(0.1)
        feed.send(b"\x00")
    assert ticker.read(["NFO:A"])["NFO:A"]["last_price"] == 6.0
    until(lambda: ticker.read(["NFO:A"]) == {})
    until(lambda: len(feed.lines) == 2)


def test_it_lets_go_of_what_nobody_looks_at_and_hangs_up(feed, ticker, monkeypatch):
    monkeypatch.setattr(module, "UNSEEN", 0.8)
    ticker.follow({"NFO:A": (1, None), "NFO:B": (2, None)})
    until(lambda: feed.asked("mode"))
    until(lambda: ticker.read(["NFO:A"]) is not None and feed.asked("unsubscribe"))
    assert feed.asked("unsubscribe") == [[2]]
    until(lambda: ticker._thread is None)
    assert not ticker.streaming and ticker.read(["NFO:A"]) == {}


def test_a_new_login_makes_a_new_line_and_none_ends_it(feed, ticker, login):
    ticker.follow({"NFO:A": (1, None)})
    until(lambda: feed.asked("mode"))
    feed.send(b"\x00")
    login[0] = Login(True, "key", "next")
    until(lambda: len(feed.paths) == 2)
    assert "access_token=secret-token" in feed.paths[0] and "access_token=next" in feed.paths[1]
    login[0] = Login(True, "key")
    until(lambda: ticker._thread is None)


def test_it_never_holds_more_than_zerodha_allows(monkeypatch, login):
    monkeypatch.setattr(module, "MOST", 2)
    t = Ticker(lambda: Login())
    t.follow({f"NFO:{n}": (n, {}) for n in (1, 2, 3)})
    assert set(t.read(["NFO:1", "NFO:2", "NFO:3"])) == {"NFO:1", "NFO:2"}


def test_a_refused_or_broken_line_is_said_plainly_and_the_login_stays_out_of_the_logs(monkeypatch, login, caplog, capfd):
    logging.getLogger("websockets").setLevel(logging.DEBUG)
    server = serve(lambda line: None, "127.0.0.1", 0, process_request=lambda line, request: line.respond(403, "no"))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with caplog.at_level(logging.DEBUG):
            for url, problem in ((f"ws://127.0.0.1:{server.socket.getsockname()[1]}", "refused"), ("ws://127.0.0.1:1", "cannot be reached"), ("bad://x", "cannot be reached")):
                monkeypatch.setattr(module, "URL", url)
                t = Ticker(lambda: login[0])
                t.follow({"NFO:A": (1, None)})
                until(lambda: t.problem)  # noqa: B023
                assert problem in t.problem and "secret-token" not in t.problem and not t.streaming
                t.stop()
    finally:
        server.shutdown()
        logging.getLogger("websockets").setLevel(logging.NOTSET)
    ours = [r.getMessage() for r in caplog.records if not r.name.startswith("websockets.server")]  # that one is the pretend Zerodha
    assert "secret-token" not in "".join(ours) + "".join(capfd.readouterr())


class QuotesWithNumbers(FakeKite):
    """/quote with Kite's numbers in it, as the real one has them."""
    numbers = {"NSE:NIFTY 50": SPOT, "NSE:INDIA VIX": VIX, "NFO:NIFTY26DEC25400CE": 1, "NFO:NIFTY26DEC25400PE": 2, "NFO:NIFTY26DECFUT": 4}

    def __call__(self, *a, **k):
        r = super().__call__(*a, **k)
        if "/quote" in a[1] and r.status == 200:
            d = r.json()
            for key, q in d["data"].items():
                q["instrument_token"] = self.numbers[key]
            return type(r)(r.status, json.dumps(d).encode())
        return r

    @property
    def quotes(self):
        return sum(c[1] == "/quote" for c in self.calls)


@pytest.fixture
def kite(tmp_path, ticker, login):
    k = KiteData(lambda: login[0], tmp_path / "cache", QuotesWithNumbers(), lambda: NOW, NO_WAIT, ticker)
    k.fake = k._http
    return k


def test_the_chain_follows_the_feed_without_asking_again(feed, kite, tmp_path):
    first = kite.chain("NIFTY", EXP)
    assert first.quotes[0].ltp == 160 and first.streaming
    until(lambda: feed.asked("mode"))
    assert set(sum(feed.asked("subscribe"), [])) == {1, 2, 3, 4, SPOT, VIX}  # also the one that has not traded
    feed.send(message(index(SPOT, 25420), index(VIX, 13.5), full(1, 170, 169.9, 170.1, 700), full(2, 105, 104.9, 105.1, 800), full(3, 0.05, 0, 0.1), full(4, 25450, 25449, 25451)))
    until(lambda: kite.ticker._held[4].packet)
    asked = kite.fake.quotes
    c = kite.chain("NIFTY", EXP)
    assert kite.fake.quotes == asked and c.streaming and c.captured_at == datetime.fromtimestamp(AT, IST)
    assert (c.spot, c.prev_close, c.today, c.vix, c.future.ltp) == (25420, 25360, (25400, 25500, 25300), 13.5, 25450)
    ce = c.quotes[0]
    assert (ce.ltp, ce.bid, ce.ask, ce.oi, ce.prev_close, ce.last_trade_time) == (170, 169.9, 170.1, 700, 200, datetime.fromtimestamp(AT - 1, IST))
    assert [f.ltp for f in kite.futures("NIFTY")] == [25450] and kite.fake.quotes == asked
    day = kite.days(["NIFTY"], follow=True)["NIFTY"]
    assert day["bar"] == (25400, 25500, 25300, 25420) and day["token"] == SPOT and kite.fake.quotes == asked
    assert kite.days(["NIFTY"])["NIFTY"]["bar"][3] == QUOTES["NSE:NIFTY 50"]["last_price"] and kite.fake.quotes == asked + 1  # other pages do not use the feed


def test_the_service_answers_every_second_only_while_prices_stream(feed, kite, tmp_path, monkeypatch):
    clock = [100.0]
    s = MarketService(kite, None, EodStore(tmp_path / "e.sqlite"), monotonic=lambda: clock[0])
    one = s.chain("NIFTY", EXP)
    clock[0] += 1
    assert s.chain("NIFTY", EXP) is not one
    monkeypatch.setattr(Ticker, "streaming", property(lambda self: False))
    clock[0] += 1
    two = s.chain("NIFTY", EXP)
    clock[0] += 2
    assert s.chain("NIFTY", EXP) is two and not two.chain.streaming
    clock[0] += 2
    assert s.chain("NIFTY", EXP) is not two


def test_open_positions_take_the_price_of_this_second(feed, kite, login):
    row = {"symbol": "NIFTY", "right": "CE", "strike": 25400.0, "expiry": EXP, "quantity": 65, "last": 158.0}
    shut = {**row, "right": "PE", "quantity": 0, "last": 90.0}
    held = {"rows": [row, shut], "shares": [], "others": 0}
    assert kite.priced(held)["rows"] == [{**row, "last": 160}, shut] and held["rows"][0]["last"] == 158.0
    until(lambda: feed.asked("mode"))
    feed.send(message(full(1, 171.5)))
    until(lambda: kite.priced(held)["rows"][0]["last"] == 171.5)
    kite.ticker._held.clear()
    kite.fake.fail = (429, b"{}")
    assert kite.priced(held) == held  # Kite is busy: what it gave with the positions stands
    kite.fake.fail = (403, b'{"status":"error","error_type":"PermissionException","message":"x"}')
    login[0] = Login(True, "key", "free")
    assert kite.priced(held) == held and not kite.gives_prices


def test_without_a_feed_everything_is_as_before(tmp_path, login):
    k = KiteData(lambda: login[0], tmp_path / "cache", FakeKite(), lambda: NOW, NO_WAIT)
    assert not k.streaming and not k.chain("NIFTY", EXP).streaming


def test_the_pages_are_told_that_prices_stream(feed, kite, tmp_path, monkeypatch):
    p = {"exchange": "NFO", "tradingsymbol": "NIFTY26DEC25400CE", "quantity": 65, "average_price": 100, "last_price": 150, "product": "NRML", "buy_value": 6500}
    ask = kite._http
    kite._http = lambda method, url, *a, **k: type(ask("GET", "/session/token", {}))(200, json.dumps({"data": {"net": [p]}}).encode()) if "/portfolio" in url else ask(method, url, *a, **k)
    c = TestClient(create_app(tmp_path, MarketService(kite, None, EodStore(tmp_path / "eod.sqlite"))))
    assert c.get("/status").json()["kite"] == {"configured": True, "account": True, "connected": True, "streaming": False, "feed_problem": None}
    assert c.get("/chain", params={"symbol": "NIFTY", "expiry": EXP.isoformat()}).json()["streaming"] and c.get("/status").json()["kite"]["streaming"]
    until(lambda: feed.asked("mode"))
    feed.send(message(full(1, 172)))
    until(lambda: kite.ticker._held[1].packet)
    held = c.get("/open-legs/worth").json()
    assert held["streaming"] and held["rows"][0]["price"] == 172 and held["rows"][0]["unbooked"] == 72 * 65
    d = c.get("/desk").json()
    d["lists"][0]["items"] = [{"id": "n", "symbol": "NIFTY"}]
    assert c.put("/desk", json=d).status_code == 200
    got = c.get("/watch").json()
    assert got["streaming"] and got["live"] and "n" in got["items"]


def test_an_error_told_by_the_feed_is_noted_and_harmless(monkeypatch):
    told = []
    monkeypatch.setattr(module.logger, "warning", lambda text, **k: told.append(k["reason"]))
    for text in ('{"type": "error", "data": "Too many instruments"}', '{"type": "order", "data": {"order_id": "1"}}', "not json", "[]"):
        Ticker._told(text)
    assert told == ["Too many instruments"]
