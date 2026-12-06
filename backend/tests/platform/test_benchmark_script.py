"""scripts/benchmark_full_analysis.py: the parts that need no database (Phase 7)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import benchmark_full_analysis as bench  # noqa: E402


def test_critical_path_is_the_longest_chain_of_dependent_tasks():
    deps = {"a": (), "b": ("a",), "c": ("a",), "d": ("b", "c"), "e": ()}
    tasks = [{"task": "a", "seconds": 2.0}, {"task": "b", "seconds": 10.0}, {"task": "c", "seconds": 3.0},
             {"task": "d", "seconds": 1.0}, {"task": "e", "seconds": 0.5}]
    assert bench.critical_path(tasks, deps) == (13.0, ["a", "b", "d"])
    assert bench.critical_path([], {}) == (0.0, [])


def test_configs_parse_and_refuse_unknown_runners():
    assert bench._configs("sequential:1, dag:2,dag") == [("sequential", 1), ("dag", 2), ("dag", 1)]
    with pytest.raises(SystemExit):
        bench._configs("parallel:4")
