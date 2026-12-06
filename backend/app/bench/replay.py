"""SOURCE_REPLAY: record every external source a run reads, then replay it with no network access.

What is covered:
- HTTP through `requests` (Session.send), `httpx` and `httpx2` (Client.send / AsyncClient.send) and
  `curl_cffi` (Session.request, which yfinance uses). That includes Yahoo, NSE, BSE, Screener pages
  fetched over HTTP, news and analyst APIs, and the LLM providers (Groq, Gemini and Ollama all go
  through the OpenAI SDK, whose transport is httpx2), so LLM answers replay keyed by the exact request
  body (the prompt).
- In replay every socket connection to a non-local address is refused and logged as a miss, so a
  source reached some other way cannot go live unnoticed.
- Browser (Playwright) fetches, recorded at the function that returns the page content:
  openscreener's PlaywrightScraper.fetch_page/fetch_pages, Screener's full key points,
  TradingView segments and Trendlyne research reports.

Not covered (see NON_REPLAYABLE): local files (BSE/NSE PDF caches on disk, read before any fetch),
MinIO reads (urllib3; the bench never writes there), and wall-clock time — date-relative choices are
only reproducible when the replay runs on the same day as the recording.

A request is keyed by library, method, URL (volatile and secret query parameters removed, the rest
sorted) and a hash of the body. Repeated identical requests replay their recorded answers in order.
In replay mode a request that was never recorded fails like a connection error and is logged as a
miss, so a replay can never reach the network.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import importlib
import io
import json
import threading
import time
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

VOLATILE_PARAMS = {"_", "crumb", "period1", "period2", "t", "ts", "timestamp", "nocache", "cb", "rand"}
SECRET_PARAMS = {"key", "apikey", "api_key", "token", "access_token", "auth", "password", "secret", "x-api-key"}
DROP_RESPONSE_HEADERS = {"content-encoding", "content-length", "transfer-encoding", "set-cookie"}

# Browser fetches recorded at the function level: (module, attribute path).
FUNCTION_SOURCES = [
    ("openscreener.scraper", "PlaywrightScraper.fetch_page"),
    ("openscreener.scraper", "PlaywrightScraper.fetch_pages"),
    ("app.ingestion.screener_client", "_fetch_full_key_points"),
    ("app.ingestion.tradingview_segments_client", "fetch_segments"),
    ("app.ingestion.trendlyne_client", "fetch_research_reports"),
]

NON_REPLAYABLE = [
    "Local PDF caches on disk (app/ingestion/bse_client.py, nse_client.py): read before fetching; a run "
    "that downloads a PDF leaves it there, so the replay reads the same file without a request.",
    "MinIO reads (urllib3 inside the minio client): local and unchanged, since the bench never writes.",
    "Wall-clock time: periods chosen relative to today replay faithfully only on the recording day.",
    "The deep report (app/fundamental/bie) background thread: not started in bench runs (it would write at "
    "unpredictable times); migrated and tested on its own in Phase 1e.",
]

LOCAL_HOSTS = {"127.0.0.1", "::1", "localhost", "0.0.0.0"}  # Postgres, Redis, MinIO, Ollama

LLM_HOSTS = ("api.groq.com", "generativelanguage.googleapis.com", "localhost:11434", "api.anthropic.com")


def _strip_params(url: str) -> tuple[str, str]:
    """(key url without volatile or secret params, display url without secret params)."""
    parts = urlsplit(url)
    pairs = parse_qsl(parts.query, keep_blank_values=True)
    safe = [(k, v) for k, v in pairs if k.lower() not in SECRET_PARAMS]
    stable = sorted((k, v) for k, v in safe if k not in VOLATILE_PARAMS)
    key_url = urlunsplit((parts.scheme, parts.netloc.lower(), parts.path, urlencode(stable), ""))
    display = urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(safe), ""))
    return key_url, display


def _body_bytes(body) -> bytes:
    if body is None:
        return b""
    if isinstance(body, bytes):
        return body
    if isinstance(body, str):
        return body.encode()
    if isinstance(body, (dict, list, tuple)):
        return json.dumps(body, sort_keys=True, default=str).encode()
    try:
        return bytes(body)
    except Exception:  # noqa: BLE001
        return repr(body).encode()


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class ReplayMiss(ConnectionError):
    pass


def latency_from_traces(paths) -> dict[str, list[float]]:
    """Each request key's recorded times (seconds), in the order recorded, from record-mode trace.jsonl files.
    The order matches the cassette's answers for that key, which were stored as the requests finished."""
    out: dict[str, list[float]] = {}
    for path in paths:
        for line in Path(path).read_text().splitlines():
            if not line.strip():
                continue
            e = json.loads(line)
            if e.get("kind") == "http" and e.get("info", {}).get("mode") == "record" and e.get("key"):
                out.setdefault(e["key"], []).append(float(e["info"].get("elapsed_s") or 0.0))
    return out


def _error_entry(e: BaseException) -> dict:
    """A failed source call, kept so the replay fails the same way: same exception type and message."""
    return {"error": str(e)[:2000], "error_type": type(e).__name__, "error_module": type(e).__module__}


def _rebuild_error(entry: dict, module, fallback, **kwargs) -> BaseException:
    """The recorded exception: its own class when the library (or builtins) has it, else `fallback`;
    always with the original message."""
    import builtins

    message = entry["error"]
    cls = None
    if entry.get("error_module"):
        try:
            cls = getattr(importlib.import_module(entry["error_module"]), entry.get("error_type", ""), None)
        except ImportError:
            cls = None
    if cls is None and module is not None:
        cls = getattr(module, entry.get("error_type", ""), None)
    if cls is None:
        cls = getattr(builtins, entry.get("error_type", ""), None)
    for candidate in (cls, fallback):
        if not (isinstance(candidate, type) and issubclass(candidate, BaseException)):
            continue
        for args in ((message,), ()):
            for kw in (kwargs, {}):
                try:
                    return candidate(*args, **kw)
                except Exception:  # noqa: BLE001  (constructor needs other arguments)
                    continue
    return fallback(message)


class Cassette:
    def __init__(self, directory: str | Path, mode: str, recorder=None, live_hosts: set[str] | None = None,
                 shared_dirs: list[str | Path] | None = None, latency: dict[str, list[float]] | None = None):
        """`live_hosts` (replay only): requests to these hosts go to the network instead of the cassette,
        e.g. {"api.anthropic.com"} to replay every source while a migrated call runs live (an A/B test
        whose only difference is that call). Nothing they return is written to the cassette.

        `shared_dirs` (replay only): the other stocks' cassettes from the same recorded run. Some state
        lives for the whole process (yfinance's session cookie and crumb): a stock recorded after another
        never asked for it, so replaying that stock alone needs the earlier stock's answer. A request
        missing from this cassette is answered from them (recorded as shared); one missing everywhere is
        still a miss.

        `latency` (replay only, `latency_from_traces`): each key's recorded request times, in recorded order. An
        answer is then served after the time its request took when recorded, so a replay keeps the recording's
        network waits (the Phase 7 benchmark) while the sources stay identical. Without it answers are instant."""
        if mode not in ("record", "replay"):
            raise ValueError("mode must be record or replay")
        self.latency = latency or {}
        self.waited_s = 0.0
        self.dir = Path(directory)
        self.mode = mode
        self.rec = recorder
        self.live_hosts = set(live_hosts or ())
        self._live = threading.local()
        self.entries: dict[str, list[dict]] = {}
        self.cursor: dict[str, int] = {}
        self.misses: list[str] = []
        self._lock = threading.Lock()
        self._restore: list = []
        (self.dir / "bodies").mkdir(parents=True, exist_ok=True)
        if mode == "replay":
            index = self.dir / "index.json"
            self.entries = json.loads(index.read_text()) if index.exists() else {}
        self.shared: dict[str, tuple[dict, Path]] = {}
        if mode == "replay":
            for d in shared_dirs or ():
                d = Path(d)
                if d.resolve() == self.dir.resolve() or not (d / "index.json").exists():
                    continue
                for key, answers in json.loads((d / "index.json").read_text()).items():
                    usable = [a for a in answers if a.get("status") not in (429, None) or a.get("body")]
                    if usable and key not in self.shared:
                        self.shared[key] = (usable[-1], d)
        self.shared_used: list[str] = []

    # ── storage ────────────────────────────────────────────────────────────
    def _put_body(self, data: bytes) -> str:
        name = _digest(data)
        path = self.dir / "bodies" / name
        if not path.exists():
            path.write_bytes(data)
        return name

    def _get_body(self, name: str) -> bytes:
        path = self.dir / "bodies" / name
        if not path.exists():  # an answer taken from a shared cassette
            for _, d in self.shared.values():
                if (d / "bodies" / name).exists():
                    return (d / "bodies" / name).read_bytes()
        return path.read_bytes()

    def save(self) -> None:
        (self.dir / "index.json").write_text(json.dumps(self.entries, indent=1, sort_keys=True))
        (self.dir / "misses.json").write_text(json.dumps(self.misses, indent=1))

    def _store(self, key: str, entry: dict) -> None:
        with self._lock:
            self.entries.setdefault(key, []).append(entry)

    def _delay(self, key: str, i: int | None) -> float:
        times = self.latency.get(key)
        if not times:
            return 0.0
        return times[i] if i is not None and i < len(times) else times[-1]

    def _next(self, key: str) -> dict | None:
        with self._lock:
            answers = self.entries.get(key)
            if not answers:
                if key in self.shared:
                    self.shared_used.append(key)
                    answer, delay = self.shared[key][0], self._delay(key, None)
                else:
                    self.misses.append(key)
                    return None
            else:
                i = self.cursor.get(key, 0)
                # A recorded 429 is skipped when a later answer exists: the caller would only wait and ask
                # again, and the final answer it ends up with is the same.
                while i < len(answers) - 1 and answers[i].get("status") == 429:
                    i += 1
                self.cursor[key] = i + 1
                answer, delay = answers[min(i, len(answers) - 1)], self._delay(key, i)
            self.waited_s += delay
        if delay > 0:
            time.sleep(delay)          # outside the lock: other threads' requests wait side by side, as on a network
        return answer

    def _trace(self, lib, method, display_url, key, entry, elapsed):
        if self.rec is None:
            return
        info = {"elapsed_s": round(elapsed, 3), "mode": self.mode, "url": display_url}
        if entry is None:
            self.rec.add("http", lib=lib, method=method, key=key, status="MISS", info=info)
            return
        if any(h in display_url for h in LLM_HOSTS) and entry.get("body"):
            try:
                usage = json.loads(self._get_body(entry["body"])).get("usage")
                if usage:
                    info["usage"] = usage
            except Exception:  # noqa: BLE001
                pass
        self.rec.add("http", lib=lib, method=method, key=key, status=entry.get("status") or entry.get("error"),
                     body=(entry.get("body") or "")[:16], info=info)

    # ── installation ───────────────────────────────────────────────────────
    def _patch(self, owner, name, replacement):
        original = getattr(owner, name)
        setattr(owner, name, replacement)
        self._restore.append(lambda: setattr(owner, name, original))
        return original

    def install(self) -> "Cassette":
        if self.mode == "replay":
            self._install_socket_guard()
        self._install_requests()
        self._install_httpx()
        self._install_curl_cffi()
        for module, path in FUNCTION_SOURCES:
            self._install_function(module, path)
        return self

    def uninstall(self) -> None:
        while self._restore:
            self._restore.pop()()
        if self.mode == "record":
            self.save()
        else:
            (self.dir / "replay_misses.json").write_text(json.dumps(self.misses, indent=1))

    # ── requests ───────────────────────────────────────────────────────────
    def _install_requests(self):
        import requests
        from requests.structures import CaseInsensitiveDict

        cas = self
        original = requests.Session.send

        def send(session, request, **kwargs):
            key_url, display = _strip_params(request.url)
            key = f"requests|{request.method}|{key_url}|{_digest(_body_bytes(request.body))[:16]}"
            started = time.monotonic()
            if cas.mode == "replay":
                entry = cas._next(key)
                cas._trace("requests", request.method, display, key, entry, time.monotonic() - started)
                if entry is None:
                    raise requests.exceptions.ConnectionError(f"SOURCE_REPLAY miss: {display}", request=request)
                if entry.get("error"):
                    raise _rebuild_error(entry, requests.exceptions, requests.exceptions.ConnectionError, request=request)
                body = cas._get_body(entry["body"])
                r = requests.models.Response()
                r.status_code = entry["status"]
                r.reason = entry.get("reason") or ""
                r.headers = CaseInsensitiveDict(entry.get("headers") or {})
                r._content = body
                r._content_consumed = True
                r.raw = io.BytesIO(body)
                r.url = request.url
                r.request = request
                r.encoding = entry.get("encoding")
                r.elapsed = dt.timedelta(0)
                r.cookies = requests.cookies.cookiejar_from_dict(entry.get("cookies") or {})
                return r
            try:
                r = original(session, request, **kwargs)
                body = r.content
            except Exception as e:
                entry = _error_entry(e)
                cas._store(key, entry)
                cas._trace("requests", request.method, display, key, entry, time.monotonic() - started)
                raise
            entry = {"status": r.status_code, "reason": r.reason, "encoding": r.encoding,
                     "headers": {k: v for k, v in r.headers.items() if k.lower() not in DROP_RESPONSE_HEADERS},
                     "cookies": r.cookies.get_dict(), "body": cas._put_body(body)}
            cas._store(key, entry)
            cas._trace("requests", request.method, display, key, entry, time.monotonic() - started)
            return r

        self._patch(requests.Session, "send", send)

    # ── httpx ──────────────────────────────────────────────────────────────
    def _httpx_key(self, request):
        key_url, display = _strip_params(str(request.url))
        try:
            body = request.read() if hasattr(request, "read") else request.content
        except Exception:  # noqa: BLE001  (a streaming upload)
            body = b"<stream>"
        # httpx and httpx2 share a key: the same request through either replays the same answer
        return f"httpx|{request.method}|{key_url}|{_digest(_body_bytes(body))[:16]}", display

    def _httpx_replay(self, mod, request, key, display, started):
        entry = self._next(key)
        self._trace(mod.__name__, request.method, display, key, entry, time.monotonic() - started)
        if entry is None:
            raise mod.ConnectError(f"SOURCE_REPLAY miss: {display}", request=request)
        if entry.get("error"):
            raise _rebuild_error(entry, mod, mod.ConnectError, request=request)
        r = mod.Response(entry["status"], headers=entry.get("headers") or {},
                         content=self._get_body(entry["body"]), request=request)
        r.elapsed = dt.timedelta(0)
        return r

    def _httpx_entry(self, r) -> dict:
        return {"status": r.status_code,
                "headers": {k: v for k, v in r.headers.items() if k.lower() not in DROP_RESPONSE_HEADERS},
                "body": self._put_body(r.content)}

    def _install_httpx(self):
        # httpx: the app's own clients (Screener pages, NSE, news...). httpx2: the OpenAI and Anthropic
        # SDKs' transport, i.e. every LLM call (Groq, Gemini, Ollama).
        for name in ("httpx", "httpx2"):
            try:
                mod = importlib.import_module(name)
            except ImportError:
                continue
            self._install_httpx_module(mod)

    def _install_httpx_module(self, mod):
        cas = self
        lib = mod.__name__
        original = mod.Client.send
        original_async = mod.AsyncClient.send

        def send(client, request, **kwargs):
            key, display = cas._httpx_key(request)
            started = time.monotonic()
            if cas.mode == "replay" and request.url.host in cas.live_hosts:
                cas._live.active = True
                try:
                    r = original(client, request, **kwargs)
                    r.read()
                finally:
                    cas._live.active = False
                if cas.rec is not None:
                    cas.rec.add("http", lib=lib, method=request.method, key=key, status=r.status_code, live=True,
                                info={"url": display, "mode": "live", "elapsed_s": round(time.monotonic() - started, 3)})
                return r
            if cas.mode == "replay":
                return cas._httpx_replay(mod, request, key, display, started)
            try:
                r = original(client, request, **kwargs)
                r.read()
            except Exception as e:
                entry = _error_entry(e)
                cas._store(key, entry)
                cas._trace(lib, request.method, display, key, entry, time.monotonic() - started)
                raise
            entry = cas._httpx_entry(r)
            cas._store(key, entry)
            cas._trace(lib, request.method, display, key, entry, time.monotonic() - started)
            return r

        async def send_async(client, request, **kwargs):
            key, display = cas._httpx_key(request)
            started = time.monotonic()
            if cas.mode == "replay":
                return cas._httpx_replay(mod, request, key, display, started)
            try:
                r = await original_async(client, request, **kwargs)
                await r.aread()
            except Exception as e:
                entry = _error_entry(e)
                cas._store(key, entry)
                cas._trace(lib, request.method, display, key, entry, time.monotonic() - started)
                raise
            entry = cas._httpx_entry(r)
            cas._store(key, entry)
            cas._trace(lib, request.method, display, key, entry, time.monotonic() - started)
            return r

        self._patch(mod.Client, "send", send)
        self._patch(mod.AsyncClient, "send", send_async)

    # ── no network at all in replay ────────────────────────────────────────
    def _install_socket_guard(self):
        """In replay, any connection to a non-local address is refused and logged as a miss, so a source
        reached through a library this module does not patch shows up instead of going live."""
        import socket

        cas = self
        original = socket.socket.connect
        original_ex = socket.socket.connect_ex

        def _local(address) -> bool:
            if not isinstance(address, tuple):
                return True  # unix sockets
            return str(address[0]) in LOCAL_HOSTS

        def connect(sock, address):
            if not _local(address) and not getattr(cas._live, "active", False):
                with cas._lock:
                    cas.misses.append(f"socket|{address[0]}:{address[1]}")
                if cas.rec is not None:
                    cas.rec.add("http", lib="socket", method="CONNECT", key=f"socket|{address[1]}", status="MISS",
                                info={"url": f"{address[0]}:{address[1]}", "mode": "replay"})
                raise ConnectionRefusedError(f"SOURCE_REPLAY: network blocked ({address[0]}:{address[1]})")
            return original(sock, address)

        def connect_ex(sock, address):
            if not _local(address) and not getattr(cas._live, "active", False):
                with cas._lock:
                    cas.misses.append(f"socket|{address[0]}:{address[1]}")
                return 111  # ECONNREFUSED
            return original_ex(sock, address)

        self._patch(socket.socket, "connect", connect)
        self._patch(socket.socket, "connect_ex", connect_ex)

    # ── curl_cffi (yfinance) ───────────────────────────────────────────────
    def _install_curl_cffi(self):
        try:
            from curl_cffi.requests import Session
            from curl_cffi.requests.cookies import Cookies
            from curl_cffi.requests import exceptions as curl_exceptions
            from curl_cffi.requests.exceptions import ConnectionError as CurlConnectionError
            from curl_cffi.requests.headers import Headers
            from curl_cffi.requests.models import Response
        except ImportError:
            return

        cas = self
        original = Session.request

        def request(session, method, url, params=None, data=None, content=None, json=None, **kwargs):
            full = url
            if params:
                sep = "&" if urlsplit(url).query else "?"
                full = url + sep + urlencode(list(params.items()) if isinstance(params, dict) else list(params))
            key_url, display = _strip_params(full)
            body = _body_bytes(json if json is not None else (data if data is not None else content))
            key = f"curl|{method}|{key_url}|{_digest(body)[:16]}"
            started = time.monotonic()
            if cas.mode == "replay":
                entry = cas._next(key)
                cas._trace("curl", method, display, key, entry, time.monotonic() - started)
                if entry is None:
                    raise CurlConnectionError(f"SOURCE_REPLAY miss: {display}")
                if entry.get("error"):
                    raise _rebuild_error(entry, curl_exceptions, CurlConnectionError)
                r = Response()
                r.status_code = entry["status"]
                r.reason = entry.get("reason") or ""
                r.ok = entry["status"] < 400
                r.headers = Headers(entry.get("headers") or {})
                r.content = cas._get_body(entry["body"])
                r.url = full
                r.cookies = Cookies(entry.get("cookies") or {})
                if entry.get("cookies"):
                    session.cookies.update(entry["cookies"])
                return r
            try:
                r = original(session, method, url, params=params, data=data, content=content, json=json, **kwargs)
            except Exception as e:
                entry = _error_entry(e)
                cas._store(key, entry)
                cas._trace("curl", method, display, key, entry, time.monotonic() - started)
                raise
            entry = {"status": r.status_code, "reason": r.reason,
                     "headers": {k: v for k, v in r.headers.items() if k.lower() not in DROP_RESPONSE_HEADERS},
                     "cookies": dict(r.cookies.items()) if r.cookies else {},
                     "body": cas._put_body(r.content or b"")}
            cas._store(key, entry)
            cas._trace("curl", method, display, key, entry, time.monotonic() - started)
            return r

        self._patch(Session, "request", request)

    # ── browser fetches, at the function level ─────────────────────────────
    def _install_function(self, module_name: str, path: str):
        try:
            module = importlib.import_module(module_name)
        except ImportError:
            return
        owner = module
        *parents, name = path.split(".")
        for p in parents:
            owner = getattr(owner, p)
        original = getattr(owner, name)
        is_method = bool(parents)
        cas = self

        def wrapped(*args, **kwargs):
            call_args = list(args[1:]) if is_method else list(args)
            extra = {"consolidated": getattr(args[0], "consolidated", None)} if is_method else {}
            ident = json.dumps([call_args, kwargs, extra], sort_keys=True, default=str)
            key = f"fn|{module_name}.{path}|{_digest(ident.encode())[:16]}"
            started = time.monotonic()
            if cas.mode == "replay":
                entry = cas._next(key)
                cas._trace("fn", "CALL", f"{path}{ident}", key, entry, time.monotonic() - started)
                if entry is None:
                    raise ReplayMiss(f"SOURCE_REPLAY miss: {path}")
                if entry.get("error"):
                    raise _rebuild_error(entry, None, RuntimeError)
                return json.loads(cas._get_body(entry["body"]))
            try:
                value = original(*args, **kwargs)
            except Exception as e:
                entry = _error_entry(e)
                cas._store(key, entry)
                cas._trace("fn", "CALL", f"{path}{ident}", key, entry, time.monotonic() - started)
                raise
            entry = {"status": "returned", "body": cas._put_body(json.dumps(value, default=str).encode())}
            cas._store(key, entry)
            cas._trace("fn", "CALL", f"{path}{ident}", key, entry, time.monotonic() - started)
            return value

        self._patch(owner, name, wrapped)
