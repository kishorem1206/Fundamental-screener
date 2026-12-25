"""What the later methods say in the Explain panel: every sentence filled in, for readings made by the methods themselves."""
from dataclasses import asdict

import numpy as np
import pytest

from app.insights import render as say
from app.insights.registry import RULES
from app.insights.rules import setups as rules
from app.insights.rules.setups_own import OWN
from app.technical.opportunities.structure import Daily
from app.technical.setups.common import Series
from app.technical.setups.scan import SETUPS

told = lambda f: say.fill(RULES[f.rule].say[f.cls], f, {"instrument": "ACME", "window": ""})  # noqa: E731


def walk(seed: int) -> Series:
    """A made-up stock: 300 days that rise in steps, with an RS Rating, an index, an industry and results beside them."""
    g = np.random.default_rng(seed)
    steps = g.normal(0.0012 * (1 + seed % 3), 0.017, 300)
    steps[g.integers(200, 299, 3)] += g.choice([-0.05, 0.05], 3)
    c = 100 * np.exp(np.cumsum(steps))
    o = c * np.exp(-steps * g.uniform(0, 1.2, 300))
    h, lo = np.maximum(o, c) * (1 + g.uniform(0, 0.012, 300)), np.minimum(o, c) * (1 - g.uniform(0, 0.012, 300))
    quarter = {"quarter": "2025-06-30", "public": "2025-08-14", "profit_growth": [None, 80.0, 12.0][seed % 3], "sales_growth": [55.0, 70.0, -4.0][seed % 3], "turned": seed % 3 == 0, "profit": seed % 5 != 4}
    return Series(Daily([str(np.datetime64("2025-01-01") + np.timedelta64(i, "D")) for i in range(300)], o, h, lo, c, g.uniform(4e5, 2.5e6, 300)), np.full(300, np.nan if seed % 7 == 0 else 60.0 + seed % 40),
                  100 * np.exp(np.cumsum(g.normal(0.0004, 0.008, 300))), np.full(300, 40.0 + seed % 30), [] if seed % 4 == 3 else [quarter])


@pytest.mark.parametrize("name", [k for k in SETUPS if k in OWN])
def test_every_sentence_is_filled(name):
    make, m = SETUPS[name]
    limits, statuses, said = asdict(make()), set(), set()
    for seed in range(60):
        x = walk(seed)
        for t in range(len(x) - 60, len(x), 4):
            r = m.read(x, make(), t)
            statuses.add(r["status"])
            found = [rules.status(r, limits, m), *rules.failure(r, limits, {"nifty_pct": -0.4, "past_fell_back_pct": 41.0}), *OWN[name](r, limits), rules.checks(r, m), rules.stop(r, limits, m)]
            for f in filter(None, found):
                text = told(f)
                rows = " ".join(f"{w.label} {w.value} {w.note}" for w in f.evidence)
                assert "{" not in text and not any(w in f"{text} {rows}" for w in ("nan", "None,", " None")), (name, seed, t, f.rule, f.cls, text, rows)
                said.add((f.rule, f.cls))
    assert {"NONE", "BUILDING", "READY", "BREAKOUT", "FAILED"} <= statuses | ({"READY"} if name == "zanger" else set()), statuses
    if hasattr(m, "HOLD"):
        assert ("SU_STATUS_001", "FAILED_LOW") in said and ("SU_FAIL_001", "LOW") in said and not {c for _, c in said} & {"FAILED", "BACK"}
