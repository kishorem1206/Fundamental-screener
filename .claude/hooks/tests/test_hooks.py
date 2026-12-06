"""The project's Claude Code hooks (.claude/hooks/). Run from backend/:  uv run pytest ../.claude/hooks/tests -q

The scripts are run as Claude Code runs them: a subprocess with the hook event as JSON on stdin."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

HOOKS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOOKS))
import handoff  # noqa: E402
import mcp_pretool  # noqa: E402


def _run(script: str, event: dict, project: Path, *args: str, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(HOOKS / script), *args], input=json.dumps(event), capture_output=True, text=True,
                          env={**os.environ, "CLAUDE_PROJECT_DIR": str(project), **(env or {})}, timeout=60)


# ── deny path ──────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("tool", ["mcp__claude_ai_Kite__place_order", "mcp__kite__cancel_order", "mcp__claude_ai_Kite__modify_gtt_order",
                                  "mcp__tradingview__alert_create", "mcp__tradingview__pine_save", "mcp__tradingview__watchlist_add_bulk",
                                  "mcp__tradingview__replay_trade", "mcp__claude_ai_INDMoney__save_analysis", "mcp__dhan__place_order"])
def test_write_tools_are_denied(tmp_path, tool):
    out = _run("mcp_pretool.py", {"tool_name": tool, "tool_input": {}}, tmp_path)
    decision = json.loads(out.stdout)["hookSpecificOutput"]
    assert out.returncode == 0 and decision["permissionDecision"] == "deny" and decision["hookEventName"] == "PreToolUse"


@pytest.mark.parametrize("tool", ["mcp__claude_ai_Kite__get_holdings", "mcp__kite__get_orders", "mcp__kite__get_trades",
                                  "mcp__tradingview__quote_get", "mcp__claude_ai_INDMoney__networth_holdings", "mcp__claude-artifacts__guide"])
def test_read_tools_pass_without_any_decision(tmp_path, tool):
    out = _run("mcp_pretool.py", {"tool_name": tool, "tool_input": {}}, tmp_path)
    assert out.returncode == 0 and out.stdout == ""          # silent: the normal permission flow decides


def test_the_hook_never_approves(tmp_path):
    for tool in ("mcp__nse-bhavcopy__get_stock_history", "mcp__tradingview__chart_get_state", "Bash"):
        out = _run("mcp_pretool.py", {"tool_name": tool}, tmp_path, env={"NSE_MCP_MIN_INTERVAL_S": "0"})
        assert "allow" not in out.stdout


# ── pacing across processes ───────────────────────────────────────────────────────────────────
_WORKER = """
import json, subprocess, sys, time
hook, project, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
for _ in range(n):
    subprocess.run([sys.executable, hook], input=json.dumps({"tool_name": "mcp__nse-bhavcopy__get_stock_history"}), text=True,
                   env={"CLAUDE_PROJECT_DIR": project, "NSE_MCP_MIN_INTERVAL_S": sys.argv[4], "PATH": ""}, check=True)
    print(time.time(), flush=True)
"""


def test_the_minimum_gap_holds_across_three_concurrent_processes(tmp_path):
    interval, per_process = 0.4, 3
    procs = [subprocess.Popen([sys.executable, "-c", _WORKER, str(HOOKS / "mcp_pretool.py"), str(tmp_path), str(per_process), str(interval)],
                              stdout=subprocess.PIPE, text=True) for _ in range(3)]
    times = sorted(float(t) for p in procs for t in p.communicate(timeout=60)[0].split())
    assert len(times) == 9
    gaps = [b - a for a, b in zip(times, times[1:])]
    assert min(gaps) >= interval * 0.9, gaps          # a little slack for the time between releasing the lock and printing
    assert (tmp_path / ".claude/runs/.pace/nse-bhavcopy").exists()


def test_servers_are_paced_separately(tmp_path):
    t = time.time()
    mcp_pretool.pace("nse-bhavcopy", tmp_path, 0.5)
    mcp_pretool.pace("cm-market", tmp_path, 0.5)
    assert time.time() - t < 0.4


# ── handoffs ───────────────────────────────────────────────────────────────────────────────────
def _git(project: Path, *a: str) -> None:
    subprocess.run(["git", "-C", str(project), "-c", "user.email=t@t", "-c", "user.name=t", *a], check=True, capture_output=True)


@pytest.fixture()
def repo(tmp_path):
    _git(tmp_path, "init", "-q", "-b", "main")
    _git(tmp_path, "commit", "-q", "--allow-empty", "-m", "first")
    (tmp_path / ".claude/runs").mkdir(parents=True)
    return tmp_path


def _write(project: Path, **over) -> None:
    body = {"run_id": "r1", "phase": "retrieval", "completed": ["t1"], "pending": ["t2"], "files": ["a.json"], "validation_status": "PASS", **over}
    handoff.path_for(project).write_text(json.dumps(body))


def test_a_fresh_matching_handoff_is_injected(repo):
    _write(repo)
    assert _run("handoff.py", {}, repo, "stamp").returncode == 0
    out = json.loads(_run("handoff.py", {}, repo, "inject").stdout)["hookSpecificOutput"]
    assert out["hookEventName"] == "SessionStart" and '"run_id": "r1"' in out["additionalContext"]


def test_an_old_handoff_is_ignored(repo):
    _write(repo)
    handoff.stamp(repo.resolve(), now=datetime.now(timezone.utc) - timedelta(hours=25))
    assert _run("handoff.py", {}, repo, "inject").stdout.startswith("stale handoff ignored: 25 hours old")


def test_a_new_commit_makes_the_handoff_stale(repo):
    _write(repo)
    handoff.stamp(repo.resolve())
    _git(repo, "commit", "-q", "--allow-empty", "-m", "second")
    assert "head differs" in _run("handoff.py", {}, repo, "inject").stdout


def test_another_branch_makes_the_handoff_stale(repo):
    _write(repo)
    handoff.stamp(repo.resolve())
    _git(repo, "checkout", "-q", "-b", "other")
    assert "branch differs" in _run("handoff.py", {}, repo, "inject").stdout


def test_an_unchanged_handoff_is_not_restamped(repo):
    _write(repo)
    old = datetime.now(timezone.utc) - timedelta(hours=30)
    assert handoff.stamp(repo.resolve(), now=old) == "stamped"
    assert handoff.stamp(repo.resolve()) == "unchanged"                       # a later Stop does not make it look new
    assert "30 hours old" in _run("handoff.py", {}, repo, "inject").stdout


def test_an_edited_unstamped_or_incomplete_handoff_is_ignored(repo):
    _write(repo)
    assert "not stamped" in _run("handoff.py", {}, repo, "inject").stdout
    handoff.stamp(repo.resolve())
    data = json.loads(handoff.path_for(repo).read_text())
    data["phase"] = "edited by hand"
    handoff.path_for(repo).write_text(json.dumps(data))
    assert "changed after it was stamped" in _run("handoff.py", {}, repo, "inject").stdout
    _write(repo, validation_status=None)
    data = json.loads(handoff.path_for(repo).read_text())
    del data["validation_status"]
    handoff.path_for(repo).write_text(json.dumps(data))
    handoff.stamp(repo.resolve())
    assert "missing validation_status" in _run("handoff.py", {}, repo, "inject").stdout


def test_no_handoff_says_nothing(repo):
    out = _run("handoff.py", {}, repo, "inject")
    assert out.returncode == 0 and out.stdout == ""
