"""Phases I0 and I9 (23 Dec 2026): a lender's or insurer's own metrics reach the Sector tab and its AI prompt, and red
flags built on stored filing values show on the tab. Nothing here may move a score."""
from __future__ import annotations

import json

import pytest

from app.fundamental.calculations.scoring import compute_scores
from app.fundamental.pipeline import orchestrator as orch
from app.fundamental.sectors.base import _FRAMEWORK_FAMILY_TAGS
from app.fundamental.sectors.classification_map import BASIC_INDUSTRY_TO_FRAMEWORK
from app.fundamental.sectors.registry import _FRAMEWORKS, get_framework
from app.llm import client as llm
from app.orchestration.tasks import PipelineContext

LENDERS = [("Private Sector Bank", "Banks", 19), ("Public Sector Bank", "Banks", 19), ("Other Bank", "Banks", 19),
           ("Non Banking Financial Company (NBFC)", "NBFCs", 20), ("Housing Finance Company", "Housing Finance", 20),
           ("Microfinance Institutions", "Microfinance", 20)]


# ── metrics ──────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("basic_industry, name, n", LENDERS)
def test_every_lender_metric_is_shown(basic_industry, name, n):
    fw = get_framework("Financial Services", basic_industry=basic_industry)
    assert fw.sector_name == name
    assert fw.key_metrics_for(basic_industry) == fw.key_metrics() and len(fw.key_metrics()) == n


def test_an_insurer_is_shown_the_measures_of_its_own_business():
    """SBI Life listed combined and claims ratios as "not available", as if it insured cars (23 Dec 2026)."""
    fw = get_framework("Financial Services", basic_industry="Life Insurance")
    life, general = ({m.name for m in fw.key_metrics_for(b)} for b in ("Life Insurance", "General Insurance"))
    assert life - general == {"vnb_margin", "persistency_13m"}
    assert general - life == {"combined_ratio", "loss_ratio", "expense_ratio"}
    assert life | general == {m.name for m in fw.key_metrics()} and len(fw.key_metrics()) == 13
    assert not any("Combined" in r.title or "Claims" in r.title or "Underwriting" in r.title for r in fw.red_flag_rules_for("Life Insurance"))


def test_a_port_is_shown_cargo_and_not_an_order_book():
    fw = get_framework("Services", basic_industry="Port & Port services")
    port = {m.name for m in fw.key_metrics_for("Port & Port services")}
    roads = {m.name for m in fw.key_metrics_for("Road Assets–Toll, Annuity, Hybrid-Annuity")}
    assert "volume_growth_yoy" in port - roads and {"order_book_to_revenue", "book_to_bill"} <= roads - port


def test_an_asset_manager_has_its_own_framework():
    fw = get_framework("Financial Services", basic_industry="Asset Management Company")
    assert fw.sector_name == "Asset Management"
    assert {"aum_growth_yoy", "market_share", "revenue_yield_bps"} <= {m.name for m in fw.key_metrics()}
    assert all(m.thresholds for m in fw.key_metrics())


def test_family_tags_are_never_nse_basic_industries_and_stay_in_their_own_framework():
    assert not _FRAMEWORK_FAMILY_TAGS & set(BASIC_INDUSTRY_TO_FRAMEWORK)
    users = {t: {fw.sector_name for fw in _FRAMEWORKS for m in fw.key_metrics() if t in m.applicable_to} for t in _FRAMEWORK_FAMILY_TAGS}
    assert users == {"bank": {"Banks"}, "insurance": {"Insurance"}, "nbfc": {"NBFCs", "Housing Finance", "Microfinance", "Gold Loans"}}


def test_other_sectors_keep_the_same_metrics_as_before():
    """The old rule, applied to every mapped basic industry outside the lender and insurer frameworks."""
    checked = 0
    for bi in BASIC_INDUSTRY_TO_FRAMEWORK:
        name = bi.title() if bi != "pharmaceuticals" else "Pharmaceuticals"
        fw = get_framework(None, basic_industry=bi)
        if any(_FRAMEWORK_FAMILY_TAGS & set(m.applicable_to) for m in fw.key_metrics()):
            continue
        assert fw.key_metrics_for(name) == [m for m in fw.key_metrics() if name not in m.not_for and ("all" in m.applicable_to or name in m.applicable_to)]
        checked += 1
    assert checked > 150


def test_hospital_and_drugmaker_split_still_holds():
    fw = get_framework("Healthcare", basic_industry="Hospital")
    hospital, drugs = ({m.name for m in fw.key_metrics_for(b)} for b in ("Hospital", "Pharmaceuticals"))
    assert "bed_occupancy_pct" in hospital - drugs and "anda_pipeline" in drugs - hospital


# ── the real sector stage, without a database ────────────────────────────────
@pytest.fixture
def stage(monkeypatch):
    def run(sector: str, basic_industry: str, metrics: dict, ledger: dict) -> dict:
        monkeypatch.setattr(orch, "_set_stage", lambda *a, **k: None)
        monkeypatch.setattr(orch, "_update_analysis", lambda *a, **k: None)
        monkeypatch.setattr(orch, "inject_ledger_bridge", lambda fin, *a: fin.setdefault("_ledger_metrics", dict(ledger)))
        monkeypatch.setattr("app.fundamental.calculations.screener_metrics_override.apply_screener_primary_overrides",
                            lambda *a, **k: None)
        ctx = PipelineContext(db=None, analysis=None, analysis_id="x", stock_id="x", stock=type("S", (), {"id": "x"})(),
                              basic_industry=basic_industry, metrics=dict(metrics), sector_matched=True,
                              financial_data={"_banking_authoritative_metrics": dict(ledger)},
                              framework=get_framework(sector, basic_industry=basic_industry))
        orch._task_sector_finish(ctx)
        assert ctx.metrics == metrics, "stored filing values must not leak into the metrics that are scored"
        return ctx.sector_analysis
    return run


def _shown(sa: dict) -> set[str]:
    return {r["name"] for r in sa["red_flags"] if r["triggered"]}


def _value(sa: dict, name: str):
    return next(m for m in sa["key_metrics"] if m["name"] == name)


def test_bank_stage_shows_values_status_and_filing_flags(stage):
    sa = stage("Financial Services", "Private Sector Bank", {"roe": 14.0, "roa": 1.2, "revenue_cagr_3y": 12.0},
               {"gross_npa": 3.25, "net_npa": 0.95, "nim": 3.35, "casa_ratio": 22.0})
    assert len(sa["key_metrics"]) == 19
    assert (_value(sa, "gross_npa")["value"], _value(sa, "nim")["value"]) == (3.25, 3.35)
    assert _value(sa, "gross_npa")["status"] in {"FAIR", "GOOD", "POOR", "EXCELLENT"}
    assert _shown(sa) == {"Elevated Gross NPA", "Low CASA Ratio"} == {r["title"] for r in sa["sector_risks"]}


def test_missing_values_stay_missing_and_raise_no_flag(stage):
    sa = stage("Financial Services", "General Insurance", {"roe": 16.0, "revenue_cagr_3y": 12.0}, {})
    solvency = _value(sa, "solvency_ratio")
    assert len(sa["key_metrics"]) == 11 and solvency["value"] is None and solvency["status"] == "N/A" and solvency["na_message"]
    assert _shown(sa) == set()


@pytest.mark.parametrize("sector, basic_industry, metrics, ledger, title", [
    ("Healthcare", "Hospital", {}, {"bed_occupancy_pct": 40.0}, "Low Bed Occupancy"),                     # GPTHEALTH
    ("Capital Goods", "Heavy Electrical Equipment", {}, {"order_book_to_revenue": 0.5}, "Low Order Book"),  # SUZLON
    ("Financial Services", "Non Banking Financial Company (NBFC)", {}, {"gross_npa": 6.0}, "High Gross NPA"),
])
def test_flags_on_filing_values_reach_the_sector_tab(stage, sector, basic_industry, metrics, ledger, title):
    sa = stage(sector, basic_industry, metrics, ledger)
    assert title in _shown(sa) and _shown(sa) == {r["title"] for r in sa["sector_risks"]}


def test_flag_on_ordinary_metrics_is_unchanged(stage):
    sa = stage("Information Technology", "Computers - Software & Consulting", {"ebit_margin": 14.0}, {})
    assert "Below-Par EBIT Margin" in _shown(sa)


# ── the prompts (no model is called) ─────────────────────────────────────────
@pytest.fixture
def prompt(monkeypatch):
    def run(sector_name: str, sector_analysis: dict, metrics: dict) -> tuple[str, dict]:
        seen: list = []
        monkeypatch.setattr(llm.llm_client, "chat_json", lambda s, u, *a, **k: seen.append((s, u)) or {})
        orch._run_ai_analysis({}, metrics, compute_scores(dict(metrics), sector=sector_name),
                              {"sector_name": sector_name, **sector_analysis}, {}, [], [])
        system, user = seen[0]
        return system, json.JSONDecoder().raw_decode(user[user.index("{"):])[0]
    return run


def test_bank_prompt_gets_its_figures_and_names_only_the_missing_ones(stage, prompt):
    sa = stage("Financial Services", "Private Sector Bank", {"roe": 14.0}, {"nim": 3.35, "casa_ratio": 34.1})
    system, ctx = prompt("Banks", sa, {"roe": 14.0})
    assert ctx["key_metrics"]["nim"] == 3.35 and ctx["key_metrics"]["casa_ratio"] == 34.1
    assert "gross_npa" in ctx["unavailable_metrics"] and "nim" not in ctx["unavailable_metrics"]
    assert "not yet ingested" not in system and "do not invent values" in system


@pytest.mark.parametrize("name, basic_industry, own", [("NBFCs", "Non Banking Financial Company (NBFC)", {"nim": 9.0}),
                                                       ("Insurance", "Life Insurance", {"solvency_ratio": 1.77})])
def test_nbfc_and_insurer_prompts_get_the_figures_they_name(stage, prompt, name, basic_industry, own):
    """Phase I9: until then these prompts told the model to focus on ratios it was never given."""
    m = {"roe": 14.0, "pat_margin": 20.0}
    _, ctx = prompt(name, stage("Financial Services", basic_industry, m, own), m)
    assert ctx["key_metrics"] == m | own
    assert ctx["unavailable_metrics"] and not set(own) & set(ctx["unavailable_metrics"])


def test_a_non_financial_prompt_is_unchanged(stage, prompt):
    m = {"roe": 14.0, "ebitda_margin": 20.0}
    _, ctx = prompt("Capital Goods", stage("Capital Goods", "Heavy Electrical Equipment", m, {"order_book_to_revenue": 0.5}), m)
    assert ctx["key_metrics"] == {"ebitda_margin": 20.0, "roe": 14.0}
