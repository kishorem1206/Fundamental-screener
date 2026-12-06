"""app/bench/replay.py: sources recorded once replay exactly, with no network access, and secrets in URLs
never reach the cassette. Uses a local HTTP server only."""
from __future__ import annotations

import json
import sys
import threading
import types
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
import httpx2
import pytest
import requests

from app.bench.replay import Cassette, ReplayMiss, _strip_params
from app.bench.trace import TraceRecorder


class Handler(BaseHTTPRequestHandler):
    hits = 0

    def do_GET(self):
        Handler.hits += 1
        body = json.dumps({"path": self.path, "n": Handler.hits}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_POST = do_GET

    def log_message(self, *args):
        pass


@pytest.fixture()
def server():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def test_strip_params_drops_secrets_and_volatile():
    key, display = _strip_params("https://x.com/a?b=2&apikey=SECRET&a=1&_=123&period2=99")
    assert "SECRET" not in key and "SECRET" not in display
    assert key == "https://x.com/a?a=1&b=2"
    assert "period2=99" in display


def test_record_then_replay_offline(server, tmp_path):
    Handler.hits = 0
    rec = TraceRecorder()
    cas = Cassette(tmp_path, "record", recorder=rec).install()
    try:
        first = requests.get(f"{server}/q?sym=INFY&token=SECRET").json()
        second = requests.get(f"{server}/q?sym=INFY&token=SECRET").json()
        via_httpx = httpx.post(f"{server}/llm", json={"prompt": "p"}).json()
    finally:
        cas.uninstall()
    assert (first["n"], second["n"], via_httpx["n"]) == (1, 2, 3)
    assert "SECRET" not in (tmp_path / "index.json").read_text()
    assert [e["kind"] for e in rec.events] == ["http", "http", "http"]

    replayed = Cassette(tmp_path, "replay").install()
    try:
        # identical requests come back in recorded order, and the server is never asked
        assert requests.get(f"{server}/q?sym=INFY&token=OTHER").json() == first
        assert requests.get(f"{server}/q?sym=INFY&token=OTHER").json() == second
        assert httpx.post(f"{server}/llm", json={"prompt": "p"}).json() == via_httpx
        with pytest.raises(requests.exceptions.ConnectionError):
            requests.get(f"{server}/never-recorded")
        with pytest.raises(httpx.ConnectError):
            httpx.post(f"{server}/llm", json={"prompt": "different prompt"})
    finally:
        replayed.uninstall()
    assert Handler.hits == 3
    assert len(replayed.misses) == 2


def test_function_sources_record_and_replay(tmp_path, monkeypatch):
    module = types.ModuleType("bench_fake_source")
    calls = []

    def fetch(symbol):
        calls.append(symbol)
        return {"symbol": symbol, "rows": [1, 2]}

    module.fetch = fetch
    monkeypatch.setitem(sys.modules, "bench_fake_source", module)

    cas = Cassette(tmp_path, "record")
    cas._install_function("bench_fake_source", "fetch")
    assert module.fetch("INFY") == {"symbol": "INFY", "rows": [1, 2]}
    cas.uninstall()

    replayed = Cassette(tmp_path, "replay")
    replayed._install_function("bench_fake_source", "fetch")
    try:
        assert module.fetch("INFY") == {"symbol": "INFY", "rows": [1, 2]}
        with pytest.raises(ReplayMiss):
            module.fetch("TCS")
    finally:
        replayed.uninstall()
    assert calls == ["INFY"]
    assert module.fetch is fetch


def test_httpx2_llm_transport_records_and_replays(server, tmp_path):
    httpx2 = pytest.importorskip("httpx2")
    Handler.hits = 0
    cas = Cassette(tmp_path, "record").install()
    try:
        answer = httpx2.post(f"{server}/v1/chat/completions", json={"messages": ["m"]}).json()
    finally:
        cas.uninstall()
    replayed = Cassette(tmp_path, "replay").install()
    try:
        assert httpx2.post(f"{server}/v1/chat/completions", json={"messages": ["m"]}).json() == answer
        with pytest.raises(httpx2.ConnectError):
            httpx2.post(f"{server}/v1/chat/completions", json={"messages": ["other"]})
    finally:
        replayed.uninstall()
    assert Handler.hits == 1


def test_replay_blocks_non_local_network(tmp_path):
    import socket

    original = socket.socket.connect
    replayed = Cassette(tmp_path, "replay").install()
    try:
        s = socket.socket()
        with pytest.raises(ConnectionRefusedError):
            s.connect(("203.0.113.9", 443))  # TEST-NET address: never reachable anyway
        s.close()
    finally:
        replayed.uninstall()
    assert replayed.misses == ["socket|203.0.113.9:443"]
    assert socket.socket.connect is original  # restored


def test_recorded_429_is_skipped_in_replay(tmp_path):
    cas = Cassette(tmp_path, "replay")
    cas.entries = {"k": [{"status": 429}, {"status": 429}, {"status": 200, "body": "b"}]}
    assert cas._next("k")["status"] == 200
    assert cas._next("k")["status"] == 200  # exhausted: the last answer repeats
    cas.entries = {"j": [{"status": 429}]}
    assert cas._next("j")["status"] == 429  # nothing better was recorded


def test_latency_replay_waits_each_answers_recorded_time_in_order(tmp_path, monkeypatch):
    from app.bench import replay

    trace = tmp_path / "trace.jsonl"
    trace.write_text("\n".join(json.dumps(e) for e in [
        {"kind": "http", "key": "k", "status": 429, "info": {"mode": "record", "elapsed_s": 0.1}},
        {"kind": "http", "key": "k", "status": 200, "info": {"mode": "record", "elapsed_s": 1.5}},
        {"kind": "http", "key": "k", "status": 200, "info": {"mode": "record", "elapsed_s": 2.0}},
        {"kind": "http", "key": "x", "status": "MISS", "info": {"mode": "replay", "elapsed_s": 9.0}},
        {"kind": "sql", "info": {}},
    ]) + "\n")
    latency = replay.latency_from_traces([trace])
    assert latency == {"k": [0.1, 1.5, 2.0]}
    slept = []
    monkeypatch.setattr(replay.time, "sleep", slept.append)
    cas = Cassette(tmp_path / "c", "replay", latency=latency)
    cas.entries = {"k": [{"status": 429}, {"status": 200, "body": "a"}, {"status": 200, "body": "b"}]}
    assert [cas._next("k")["body"] for _ in range(3)] == ["a", "b", "b"]
    assert slept == [1.5, 2.0, 2.0] and cas.waited_s == 5.5          # the skipped 429's time is not waited
    assert Cassette(tmp_path / "d", "replay")._delay("k", 0) == 0.0     # no latency given: instant, as before


def test_latency_replay_does_not_hold_the_lock_while_waiting(tmp_path):
    cas = Cassette(tmp_path, "replay", latency={"k": [0.3, 0.3, 0.3]})
    cas.entries = {"k": [{"status": 200, "body": "a"}] * 3}
    threads = [threading.Thread(target=cas._next, args=("k",)) for _ in range(3)]
    import time as _time

    started = _time.monotonic()
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert _time.monotonic() - started < 0.75                        # side by side, not 0.9 s in a row


def test_recorded_failure_replays_with_same_type_and_message(tmp_path):
    cas = Cassette(tmp_path, "record").install()
    try:
        with pytest.raises(requests.exceptions.ConnectionError) as recorded:
            requests.get("http://127.0.0.1:9/closed-port", timeout=2)
    finally:
        cas.uninstall()
    replayed = Cassette(tmp_path, "replay").install()
    try:
        with pytest.raises(requests.exceptions.ConnectionError) as again:
            requests.get("http://127.0.0.1:9/closed-port", timeout=2)
    finally:
        replayed.uninstall()
    assert type(again.value) is type(recorded.value)
    assert str(again.value) == str(recorded.value)
    assert replayed.misses == []


def test_live_hosts_bypass_the_cassette_and_the_socket_guard(server, tmp_path):
    Handler.hits = 0
    cas = Cassette(tmp_path, "record").install()
    try:
        recorded = requests.get(f"{server}/source").json()
    finally:
        cas.uninstall()
    rec = TraceRecorder()
    host = server.split("//")[1].split(":")[0]
    replayed = Cassette(tmp_path, "replay", recorder=rec, live_hosts={host}).install()
    try:
        assert requests.get(f"{server}/source").json() == recorded  # requests library: still replayed
        live = httpx2.get(f"{server}/model").json()                 # httpx2 to a live host: real call
    finally:
        replayed.uninstall()
    assert Handler.hits == 2 and live["path"] == "/model"
    assert any(e.get("live") for e in rec.events) and replayed.misses == []


def test_missing_answers_come_from_shared_cassettes(server, tmp_path):
    first, second = tmp_path / "A", tmp_path / "B"
    cas = Cassette(first, "record").install()
    try:
        crumb = requests.get(f"{server}/getcrumb").json()  # process-wide state, fetched during stock A
    finally:
        cas.uninstall()
    cas = Cassette(second, "record").install()
    try:
        requests.get(f"{server}/data")
    finally:
        cas.uninstall()
    replayed = Cassette(second, "replay", shared_dirs=[first, second]).install()
    try:
        assert requests.get(f"{server}/getcrumb").json() == crumb  # B alone never asked; A's answer serves
        with pytest.raises(requests.exceptions.ConnectionError):
            requests.get(f"{server}/nowhere")
    finally:
        replayed.uninstall()
    assert len(replayed.shared_used) == 1 and len(replayed.misses) == 1
