"""One way of rounding, in the page and in the words beside it (user, 26 Dec 2026: 56.25% was 56.3% in a table and 56.2% in the commentary)."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

from app.fundamental.calculations.display import half_up, shown
from app.fundamental.calculations.money import crore
from app.fundamental.pipeline.ai_context import _pct, printed

_FRONTEND = Path(__file__).resolve().parents[3] / "frontend"
# (figure, decimals, as shown): ties up and down, ties the computer holds a hair below or above, near-ties, zeros
CASES = [(56.25, 1, "56.3"), (-56.25, 1, "-56.3"), (156.3636, 1, "156.4"), (12.35, 1, "12.4"), (-12.35, 1, "-12.4"), (12.349999, 1, "12.3"), (12.350001, 1, "12.4"),
         (56.2499999, 1, "56.2"), (1.005, 2, "1.01"), (2.675, 2, "2.68"), (0.5, 0, "1"), (1.5, 0, "2"), (2.5, 0, "3"), (-2.5, 0, "-3"), (0.05, 1, "0.1"), (-0.04, 1, "0.0"),
         (0, 1, "0.0"), (45, 2, "45.00"), (1234.565, 2, "1234.57"), (33.85, 1, "33.9"), (1e-9, 1, "0.0")]


@pytest.mark.parametrize("value, digits, said", CASES)
def test_a_tie_goes_away_from_zero(value, digits, said):
    assert shown(value, digits) == said


def test_the_page_rounds_as_the_words_do():
    source = (_FRONTEND / "src/shared/lib/display.ts").read_text(encoding="utf-8")
    script = ('const ts=require("typescript");const m={exports:{}};new Function("exports","module",ts.transpileModule(' + json.dumps(source)
              + ',{compilerOptions:{module:"commonjs"}}).outputText)(m.exports,m);'
              + f"console.log(JSON.stringify({json.dumps([[v, d] for v, d, _ in CASES])}.map(([v,d])=>m.exports.fixed(v,d))))")
    out = subprocess.run(["node", "-e", script], cwd=_FRONTEND, capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [said for _, _, said in CASES]


def test_no_page_of_the_report_rounds_in_its_own_way():
    own = [f"{p.name}:{i}" for d in ("pages/full-analysis", "shared/components/metrics", "shared/charts") for p in (_FRONTEND / "src" / d).rglob("*.ts*")
           for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1) if re.search(r"\.toFixed\(", line)]
    assert own == [], "use fixed() of shared/lib/display.ts"


def test_the_model_is_given_the_figure_the_page_prints():
    assert _pct(75, 48) == 56.3 and _pct(-75, -48) == -56.3        # ₹48 Cr to ₹75 Cr is exactly 56.25%
    assert printed("ebitda_margin", 12.35) == 12.4
    assert printed("roce", None) is None and shown(None) is None      # missing is not zero


def test_amounts_follow_the_same_rule():
    assert (crore(2.5), crore(-2.5), crore(-0.4), crore(123456.5)) == ("₹3 Cr", "−₹3 Cr", "₹0 Cr", "₹1,23,457 Cr")
    assert half_up(-0.01, 1) == 0 and str(half_up(-0.01, 1)) == "0.0"
