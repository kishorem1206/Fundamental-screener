"""The bench environment (scripts/bench_env.sh) must never resolve to production: not the production
database, not a production Redis prefix, and no document writes."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.bench import assert_bench, bench_problems, database_name

BACKEND = Path(__file__).resolve().parents[1]


def _settings_under_bench_env() -> dict:
    script = (
        f'cd "{BACKEND}" && source scripts/bench_env.sh && '
        "uv run --quiet python -c 'import json; from app.config import Settings; s = Settings(); "
        "print(json.dumps({k: getattr(s, k) for k in (\"database_url\", \"redis_key_prefix\", "
        "\"technical_redis_key_prefix\", \"storage_read_only\", \"reports_dir\")}))'"
    )
    out = subprocess.run(["bash", "-c", script], capture_output=True, text=True, check=True)
    return json.loads(out.stdout.strip().splitlines()[-1])


def test_bench_env_resolves_to_bench_only():
    s = _settings_under_bench_env()
    assert database_name(s["database_url"]) == "screener_bench"
    assert s["redis_key_prefix"] == "fa_bench:"
    assert s["technical_redis_key_prefix"] == "screener_bench:"
    assert s["storage_read_only"] is True
    assert s["reports_dir"].endswith("/reports/bench/output")
    assert bench_problems(SimpleNamespace(**s)) == []


@pytest.mark.parametrize("override", [
    {"database_url": "postgresql://screener:screener@localhost:5434/screener"},
    {"redis_key_prefix": "fa:"},
    {"technical_redis_key_prefix": "screener:"},
    {"storage_read_only": False},
    {"reports_dir": "./reports"},
])
def test_any_production_value_is_refused(override):
    safe = {"database_url": "postgresql://screener:screener@localhost:5434/screener_bench",
            "redis_key_prefix": "fa_bench:", "technical_redis_key_prefix": "screener_bench:",
            "storage_read_only": True, "reports_dir": "./reports/bench/output"}
    cfg = SimpleNamespace(**(safe | override))
    assert bench_problems(cfg)
    with pytest.raises(SystemExit):
        assert_bench(cfg)


def test_default_settings_are_not_bench():
    from app.config import Settings

    s = Settings(_env_file=None, database_url="postgresql://x@h/screener", redis_key_prefix="fa:")
    assert s.technical_redis_key_prefix == "screener:"
    assert s.storage_read_only is False
    assert len(bench_problems(s)) == 5


@pytest.mark.parametrize("name, code", [("screener", 2), ("postgres", 2), ("screener_bench", 0), ("screener_bench_seed", 0)])
def test_reset_script_refuses_other_databases(name, code):
    script = BACKEND / "scripts" / "bench_reset.sh"
    guard = subprocess.run(["bash", "-c", f"sed -n '/^guard()/,/^}}/p' \"{script}\""], capture_output=True, text=True).stdout
    assert "guard()" in guard
    result = subprocess.run(["bash", "-c", f"{guard}\nguard {name}"], capture_output=True, text=True)
    assert result.returncode == code


def test_put_document_writes_nothing_when_read_only(monkeypatch):
    from app.infrastructure.storage import minio_client

    seen = []
    monkeypatch.setattr(minio_client.config, "storage_read_only", True)
    monkeypatch.setattr(minio_client, "_get_client", lambda: pytest.fail("MinIO client used in read-only mode"))
    monkeypatch.setattr(minio_client, "skipped_write_observers", [lambda *a: seen.append(a)])
    digest = minio_client.put_document("x/y.pdf", b"pdf bytes")
    assert digest and len(digest) == 64
    assert seen == [("x/y.pdf", digest, 9)]
