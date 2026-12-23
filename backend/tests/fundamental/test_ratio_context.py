"""I2–I4: the reference frameworks, the business-model label and the peer comparison. The rules under test: enough peers
for each statistic, one basis and one fiscal year per comparison, no position without a person's approval, context
figures never ranked, and no company forced into a model."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import text

from app.fundamental.ratios import classification as cl
from app.fundamental.ratios import context as cx
from app.fundamental.ratios import frameworks as fw
from app.fundamental.ratios import registry
from app.fundamental.ratios.calculator import CONSOLIDATED, STANDALONE, Series
from app.infrastructure.database import metric_store
from app.infrastructure.database.models import Stock

FY, PREV = "2026-03-31", "2025-03-31"


# ── frameworks and routes ─────────────────────────────────────────────────────
def test_the_82_frameworks_and_their_ratios_resolve():
    kinds = [f["type"] for f in fw.all_frameworks()]
    assert (len(kinds), kinds.count("business_model"), kinds.count("industry_band"), kinds.count("under_review")) == (82, 55, 25, 2)
    assert len({f["id"] for f in fw.all_frameworks()}) == 82
    for f in fw.all_frameworks():
        used = [i["ratio"] for t in ("first_level", "supporting") for i in f[t]]
        assert len(used) == len(set(used)) and all(registry.get(r) for r in [*used, *f["valuation"]])


def test_data_file_is_the_one_the_catalogue_gives():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
    import build_ratio_frameworks as b
    assert json.loads(b.OUT.read_text()) == json.loads(json.dumps(b.build()))


def test_only_band_frameworks_carry_bands():
    for f in fw.all_frameworks():
        has = any(i.get("good") or i.get("fair") for t in ("first_level", "supporting") for i in f[t])
        assert not has or f["type"] == "industry_band"


def test_routes_point_to_real_frameworks_and_never_overlap():
    ids = {f["id"] for f in fw.all_frameworks()}
    assert set(fw.PROVISIONAL.values()) | set(fw.BAND.values()) | {m for v in fw.REVIEW.values() for m in v} | {fw.GENERAL} <= ids
    assert not set(fw.PROVISIONAL) & set(fw.REVIEW) and not set(fw.PROVISIONAL) & set(fw.BAND) and not set(fw.BAND) & set(fw.REVIEW)
    assert len(set(fw.PROVISIONAL.values())) == 35                       # the audit's count of clean routes


def test_routes_use_nse_spellings(db):
    known = {r[0] for r in db.execute(text("select distinct basic_industry from stocks where basic_industry is not null"))}
    assert (set(fw.PROVISIONAL) | set(fw.REVIEW) | set(fw.BAND)) - known == set()


@pytest.mark.parametrize("industry, status, framework", [
    ("Paints", cl.PROVISIONAL, "bm.paints_and_coatings"), ("Private Sector Bank", cl.BAND, "band.banks"),
    ("Pharmaceuticals", cl.REVIEW, None), ("Aerospace & Defense", cl.REVIEW, None), ("Holding Company", cl.REVIEW, None),
    ("Footwear", cl.BAND, fw.GENERAL), (None, cl.REVIEW, None), ("  ", cl.REVIEW, None),
])
def test_classification_from_the_industry(industry, status, framework):
    c = cl.from_industry(industry)
    assert (c.status, c.framework) == (status, framework)


# ── statistics ────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("n, given", [(0, set()), (3, set()), (4, {"median"}), (9, {"median"}), (10, {"median", "p25", "p75"}),
                                      (19, {"median", "p25", "p75"}), (20, {"median", "p25", "p75", "p10", "p90"})])
def test_each_statistic_needs_enough_peers(n, given):
    s = cx.peer_stats([float(i) for i in range(n)])
    assert s["n"] == n and {k for k, v in s.items() if k != "n" and v is not None} == given


def test_position_is_a_rank_and_a_group_of_equals_is_the_middle():
    group = [float(i) for i in range(12)]
    assert [cx.position(v, group) for v in (-1, 5.5, 99)] == ["lower", "middle", "upper"]
    assert cx.position(5.0, [5.0] * 12) == "middle"


def test_bands():
    good, fair = {"op": "max", "value": 0.7}, {"op": "max", "value": 1.5}
    assert [cx.band_rating(v, good, fair) for v in (0.7, 1.2, 1.6, None)] == ["good", "fair", "outside", None]
    assert cx.band_rating(1.0, None, None) is None


def test_basis_is_consolidated_unless_standalone_is_newer():
    def s(b, *fys): return Series(b, {"pnl_sales": dict.fromkeys(fys, 1.0)})
    assert cx.own_basis({CONSOLIDATED: s(CONSOLIDATED, FY), STANDALONE: s(STANDALONE, FY)}) == (CONSOLIDATED, FY)
    assert cx.own_basis({CONSOLIDATED: s(CONSOLIDATED, "2022-03-31"), STANDALONE: s(STANDALONE, FY)}) == (STANDALONE, FY)
    assert cx.own_basis({}) is None


# ── one company, stored data (rolled back) ────────────────────────────────────
@pytest.fixture
def market(db, monkeypatch):
    """Cement companies on their own: `add(basis → operating profit)`; sales are always 100, last year 80."""
    monkeypatch.setattr(db, "commit", db.flush)
    db.execute(text("update stocks set is_active = false where basic_industry = 'Cement & Cement Products'"))

    def add(figures: dict[str, float], fy: str = FY, industry: str = "Cement & Cement Products") -> str:
        sid, now = f"NSE:T{uuid.uuid4().hex[:8].upper()}", datetime.now(timezone.utc)
        db.add(Stock(id=sid, symbol=sid[4:], exchange="NSE", company_name=f"Co {sid[5:]}", basic_industry=industry, is_active=True,
                     created_at=now, updated_at=now))
        db.flush()
        for basis, op in figures.items():
            for key, period, value in (("pnl_sales", fy, 100), ("pnl_sales", f"{int(fy[:4]) - 1}{fy[4:]}", 80), ("pnl_opm", fy, op),
                                       ("pnl_operating_profit", fy, op), ("pnl_depreciation", fy, 2), ("bs_ratio_working_capital_days", fy, op)):
                metric_store.insert_metric_value(db, company_id=sid, metric_key=key, period=period, value=value, unit="cr", source="SCREENER",
                                                 source_tier=2, reported_or_calculated="REPORTED", confidence="MEDIUM", statement_type=basis)
        db.flush()
        return sid
    return add


def view(db, sid, industry="Cement & Cement Products"):
    d = cx.build(db, sid, industry)
    return d, {r["id"]: r for t in ("first_level", "supporting", "valuation") for r in d[t]}


def test_provisional_company_is_described_and_never_placed(db, market):
    me = market({CONSOLIDATED: 20})
    for i in range(12):
        market({CONSOLIDATED: 10 + i})
    d, r = view(db, me)
    assert d["classification"]["status"] == cl.PROVISIONAL and not d["ranked"] and d["peers"]["count"] == 12
    assert r["opm_reported"]["value"] == 20 and r["opm_reported"]["peers"]["median"] == 15.5 and r["opm_reported"]["peers"]["p25"] is not None
    assert all(x["position"] is None for x in r.values())


def test_approval_gives_a_position_but_never_to_a_context_ratio(db, market):
    me = market({CONSOLIDATED: 40})
    for i in range(12):
        market({CONSOLIDATED: 10 + i})
    cl.decide(db, me, "me@example.invalid", "bm.cement_manufacturing")
    d, r = view(db, me)
    assert d["ranked"] and r["opm_reported"]["position"] == "upper"
    wc = r["working_capital_days"]
    assert wc["direction"] == "context" and wc["peers"]["median"] is not None and wc["position"] is None


def test_nine_peers_are_too_few_for_a_position(db, market):
    me = market({CONSOLIDATED: 40})
    for i in range(9):
        market({CONSOLIDATED: 10 + i})
    cl.decide(db, me, "me@example.invalid", "bm.cement_manufacturing")
    _, r = view(db, me)
    assert r["opm_reported"]["peers"]["n"] == 9 and r["opm_reported"]["peers"]["p25"] is None and r["opm_reported"]["position"] is None


def test_bases_and_years_are_never_mixed(db, market):
    me = market({CONSOLIDATED: 20, STANDALONE: 1})
    for i in range(5):
        market({CONSOLIDATED: 10 + i, STANDALONE: 90})
    for _ in range(6):
        market({STANDALONE: 90})                    # standalone only
    market({CONSOLIDATED: 90}, fy=PREV)             # an older year
    market({CONSOLIDATED: 90}, fy="2025-12-31")     # another year end
    d, r = view(db, me)
    assert (d["basis"], d["peers"]["count"], d["peers"]["same_model"], d["basis_switched"]) == (CONSOLIDATED, 5, 13, False)
    assert r["opm_reported"]["peers"]["median"] == 12


def test_with_too_few_peers_the_company_and_its_peers_change_basis_together(db, market):
    me = market({CONSOLIDATED: 20, STANDALONE: 7})
    for i in range(5):
        market({STANDALONE: 10 + i})
    d, r = view(db, me)
    assert (d["basis"], d["basis_switched"]) == (STANDALONE, True)
    assert r["opm_reported"]["value"] == 7 and r["opm_reported"]["peers"]["median"] == 12


def test_missing_figures_say_why_and_have_no_peers(db, market):
    _, r = view(db, market({CONSOLIDATED: 20}))
    x = r["roce_avg_capital"]
    assert x["value"] is None and "NSE" in x["reason"] and x["peers"] is None


def test_company_under_review_gets_its_own_figures_only(db, market):
    d, r = view(db, market({CONSOLIDATED: 20}, industry="Pharmaceuticals"), "Pharmaceuticals")
    assert d["framework"] is None and len(d["candidates"]) == 3 and d["peers"]["count"] == 0
    assert r["opm_reported"]["value"] == 20 and all(x["peers"] is None for x in r.values())


def test_bank_gets_bands_and_no_peer_statistics(db, market):
    d, r = view(db, market({CONSOLIDATED: 20}, industry="Private Sector Bank"), "Private Sector Bank")
    assert d["framework"]["id"] == "band.banks" and "opm_reported" not in r and r["net_npa"]["fair"] == {"op": "max", "value": 1.5}
    assert all(x["peers"] is None for x in r.values())


# ── decisions ─────────────────────────────────────────────────────────────────
def test_a_decision_is_kept_audited_and_can_be_undone(db, market):
    me = market({CONSOLIDATED: 20}, industry="Pharmaceuticals")
    api, cdmo = "bm.pharmaceutical_api_and_intermediates", "bm.contract_research_and_pharmaceutical_manufacturing"
    cl.decide(db, me, "a@example.invalid", api, cdmo, "API is most of turnover")
    c = cl.decide(db, me, "a@example.invalid", cdmo)
    assert (c.status, c.framework, c.secondary) == (cl.CURATED, cdmo, None)
    cl.clear(db, me, "a@example.invalid")
    assert cl.classify(db, me, "Pharmaceuticals").status == cl.REVIEW
    rows = db.execute(text("select action, before->>'primary_model', after->>'primary_model' from company_business_model_audit "
                           "where stock_id = :s order by id"), {"s": me}).all()
    assert [tuple(r) for r in rows] == [("SET", None, api), ("CHANGE", api, cdmo), ("CLEAR", cdmo, None)]


def test_a_person_can_hold_a_provisional_company_for_review(db, market):
    me = market({CONSOLIDATED: 20})
    assert cl.decide(db, me, "a@example.invalid", None).status == cl.REVIEW
    assert view(db, me)[0]["framework"] is None


@pytest.mark.parametrize("primary, secondary", [("bm.nothing", None), ("band.banks", None), (None, "bm.fertilizers"), ("bm.fertilizers", "bm.fertilizers")])
def test_invalid_decisions_are_refused(db, market, primary, secondary):
    with pytest.raises(cl.Invalid):
        cl.decide(db, market({CONSOLIDATED: 20}), "a@example.invalid", primary, secondary)


def test_insurer_under_review_is_not_shown_margins_or_working_capital(db, market):
    sid = market({STANDALONE: 20}, industry="General Insurance")
    db.execute(text("update stocks set industry = 'Insurance', sector = 'Financial Services' where id = :s"), {"s": sid})
    _, r = view(db, sid, "General Insurance")
    assert "solvency_ratio" in r and not {"opm_reported", "working_capital_days", "roce_reported"} & set(r)
