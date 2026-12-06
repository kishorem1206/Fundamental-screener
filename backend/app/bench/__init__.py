"""Benchmark tooling for the Claude migration (plan Phase 0): an isolated environment, a trace of what a
run did, and record/replay of every external source. Nothing here is imported by the app itself.

`assert_bench()` must pass before any bench script writes anything: the database must be the
`screener_bench` copy and both Redis prefixes must be bench-only, so production is never touched.
"""
from __future__ import annotations

from pathlib import Path
from urllib.parse import urlparse

BENCH_DATABASES = {"screener_bench"}
PRODUCTION_DATABASE = "screener"
PRODUCTION_PREFIXES = {"fa:", "screener:"}


def database_name(url: str) -> str:
    return urlparse(url).path.lstrip("/")


def bench_problems(cfg) -> list[str]:
    """Every reason the given settings are not a safe bench environment (empty when safe)."""
    problems = []
    db = database_name(cfg.database_url)
    if db not in BENCH_DATABASES:
        problems.append(f"database is '{db}', not a bench database")
    if cfg.redis_key_prefix in PRODUCTION_PREFIXES or "bench" not in cfg.redis_key_prefix:
        problems.append(f"redis prefix '{cfg.redis_key_prefix}' is not bench-only")
    if cfg.technical_redis_key_prefix in PRODUCTION_PREFIXES or "bench" not in cfg.technical_redis_key_prefix:
        problems.append(f"technical redis prefix '{cfg.technical_redis_key_prefix}' is not bench-only")
    if not cfg.storage_read_only:
        problems.append("storage is writable (STORAGE_READ_ONLY not set)")
    if "/reports/bench/" not in str(Path(cfg.reports_dir).resolve()) + "/":
        problems.append(f"reports_dir '{cfg.reports_dir}' is not under reports/bench/ (production report files)")
    return problems


def bench_files_root(cfg) -> Path:
    """reports/bench: the bench's reports (<root>/output) and PDF download cache (<root>/cache)."""
    return Path(cfg.reports_dir).resolve().parent


def assert_bench(cfg=None) -> None:
    if cfg is None:
        from app.config import config as cfg
    problems = bench_problems(cfg)
    if problems:
        raise SystemExit("not a bench environment (source scripts/bench_env.sh): " + "; ".join(problems))
