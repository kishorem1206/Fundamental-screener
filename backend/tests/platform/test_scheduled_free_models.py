"""Scheduled and background jobs run on the free models only (user, 2026-12-06; app/jobs/free_models.py): the launchd
scripts, the chain runner and the backend's catch-up and recalculation all force LLM_PRIMARY=groq and
COMPANY_KPI_READER=gemini for every step they start, whatever backend/.env says."""
import re
import subprocess
import sys
from pathlib import Path

from app.jobs import free_models

BACKEND = Path(__file__).resolve().parents[2]


def test_launchd_scripts_export_the_free_models_before_any_step():
    common = (BACKEND / "scripts/scheduled/_common.sh").read_text()
    export = common.index("export LLM_PRIMARY=groq COMPANY_KPI_READER=gemini")
    assert "$PY" not in common[:export]
    for job in ("daily.sh", "weekly.sh", "ipo.sh"):
        text = (BACKEND / "scripts/scheduled" / job).read_text()
        assert text.index('source "$(dirname "$0")/_common.sh"') < text.index("$PY")


def test_every_step_the_backend_or_the_chain_starts_gets_the_free_env():
    assert "env = {**free_models.env()," in (BACKEND / "app/jobs/steps.py").read_text()
    for rel in ("app/prices/live.py", "app/jobs/nightly.py"):       # both start their steps only there
        src = (BACKEND / rel).read_text()
        assert "steps.run(" in src and "subprocess" not in src, rel


def test_a_step_started_with_the_free_env_reads_groq_and_gemini_whatever_the_env_file_says():
    code = ("from app.config import config; from app.fundamental.company_kpis import extract; "
            "print(config.llm_primary, config.company_kpi_reader, extract.uses_claude())")
    env = free_models.env()
    env["LLM_PRIMARY"] = "claude"                      # what backend/.env holds in production
    env.update(free_models.FREE)                       # what the job sets
    out = subprocess.run([sys.executable, "-c", code], cwd=BACKEND, env=env, capture_output=True, text=True, timeout=120)
    assert out.stdout.split()[-3:] == ["groq", "gemini", "False"], out.stderr[-500:]
