"""Phase 6: the report's Stage Screener line says why the screener flagged the stock. `near_breakout` is set either by
proximity to the 52-week high or by a Stage 2 breakout in the last 8 weeks (app/technical/stages/runner.py); TANLA on 4 Dec 2026
was flagged for its 13 Nov breakout while 12.94% below the high, and the report printed "near breakout"."""
from __future__ import annotations

from datetime import date
from pathlib import Path
from types import SimpleNamespace

from app import glance
from app.reporting.research_more import _stage_detail

TANLA = {"stage": 2, "sub_stage": "Established Stage 2", "near_breakout": True, "high_distance_pct": -12.94, "last_breakout": "2026-11-13"}


def test_breakout_flag_names_the_breakout_and_the_distance_from_the_high():
    assert _stage_detail(TANLA) == "recent breakout (2026-11-13) · -12.9% from 52-week high"


def test_proximity_flag_says_near_52_week_high():
    assert _stage_detail({**TANLA, "last_breakout": None, "high_distance_pct": -4.2}) == "near 52-week high (-4.2%)"
    assert _stage_detail({**TANLA, "last_breakout": None, "high_distance_pct": None}) == "near 52-week high"


def test_not_flagged_shows_the_sub_stage():
    assert _stage_detail({**TANLA, "near_breakout": False}) == "Established Stage 2"


def test_glance_passes_the_last_breakout_through():
    row = SimpleNamespace(stage=2, sub_stage="Established Stage 2", weeks_in_stage=20, confidence=90, reason="", next_stage=None, rs=1.2,
                          near_breakout=True, high_distance_pct=-12.94, as_of=date(2026, 12, 4), provisional=False,
                          detail={"last_breakout": "2026-11-13"})
    out = glance._stage(SimpleNamespace(get=lambda model, key: row), SimpleNamespace(id="NSE:TANLA"))
    assert out["last_breakout"] == "2026-11-13" and out["near_breakout"] is True
    assert glance._stage(SimpleNamespace(get=lambda m, k: SimpleNamespace(**{**vars(row), "detail": None})), SimpleNamespace(id="X"))["last_breakout"] is None


def test_report_labels_the_rsi_and_macd_timeframe():
    template = Path(__file__).resolve().parents[1] / "app" / "reporting" / "templates" / "export_dashboard_template.html"
    assert "RSI (14) · MACD, daily" in template.read_text(encoding="utf-8")
