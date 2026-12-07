"""Network guard and environment check for the browser tests (D1), as the earlier bench checks used.

Refuses every socket connection to a non-local address and records the attempt. Refuses to run unless the bench
environment is set (bench database, live prices off), so a check can never touch production data."""
import os
import socket
import sys

ATTEMPTS: list[str] = []
_LOCAL = ("127.0.0.1", "::1", "localhost", "0.0.0.0")
_orig_connect = socket.socket.connect
_orig_connect_ex = socket.socket.connect_ex
_orig_getaddrinfo = socket.getaddrinfo


def _is_local(address) -> bool:
    if isinstance(address, tuple) and address:
        return str(address[0]) in _LOCAL
    return True  # unix sockets


def _connect(self, address):
    if not _is_local(address):
        ATTEMPTS.append(f"connect {address}")
        raise ConnectionRefusedError(f"network guard: {address}")
    return _orig_connect(self, address)


def _connect_ex(self, address):
    if not _is_local(address):
        ATTEMPTS.append(f"connect_ex {address}")
        return 111
    return _orig_connect_ex(self, address)


def _getaddrinfo(host, *a, **k):
    if host not in _LOCAL and host is not None:
        ATTEMPTS.append(f"dns {host}")
        raise socket.gaierror(f"network guard: {host}")
    return _orig_getaddrinfo(host, *a, **k)


def install() -> None:
    if os.environ.get("FA_BENCH") != "1" or "screener_bench" not in os.environ.get("DATABASE_URL", "") \
            or os.environ.get("LIVE_PRICES", "").lower() != "false" or os.environ.get("LLM_PRIMARY") != "groq":
        sys.exit("guard: not in the check environment (source scripts/bench_env.sh; LLM_PRIMARY=groq)")
    socket.socket.connect = _connect
    socket.socket.connect_ex = _connect_ex
    socket.getaddrinfo = _getaddrinfo
    sys.path.insert(0, os.getcwd())
