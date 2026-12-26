"""app/fundamental/consolidated.py: consolidated unless standalone is asked for, or no current group accounts exist."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest

from app.fundamental.consolidated import CONSOLIDATED, STANDALONE, basis_of, choose, read, read_many, why
from app.infrastructure.database import metric_store
from app.infrastructure.database.models import Stock


def years(*ys):
    return [f"{y}-03-31" for y in ys]


@pytest.mark.parametrize("group, own, side", [
    (years(2026), years(*range(2015, 2027)), CONSOLIDATED),                   # one group year against twelve: Lohia Corp
    (years(2025, 2026), years(2025, 2026), CONSOLIDATED),
    (years(2026), None, CONSOLIDATED),
    (None, None, CONSOLIDATED),
    (years(2025, 2026), years(2026) + ["2026-09-30"], CONSOLIDATED),          # the parent's half-year sheet comes first
    (years(2022), years(2025, 2026), STANDALONE),                             # stopped: GPT Healthcare
    (years(2025), years(2026), STANDALONE),
    (None, years(2026), STANDALONE),
    (["TTM"], years(2026), STANDALONE),
])
def test_the_side_for_a_years_figures(group, own, side):
    assert choose({CONSOLIDATED: group, STANDALONE: own}) == side


def test_quarters_move_when_the_group_stops_reporting_them():
    assert choose({CONSOLIDATED: ["2026-09-30"], STANDALONE: ["2024-09-30", "2026-09-30"]}, quarterly=True) == CONSOLIDATED
    assert choose({CONSOLIDATED: ["2026-03-31"], STANDALONE: ["2026-09-30"]}, quarterly=True) == STANDALONE


def test_the_reason_is_in_words():
    assert why({STANDALONE: years(2026)}) == "Standalone: no consolidated accounts on file"
    assert why({CONSOLIDATED: years(2022), STANDALONE: years(2026)}) == \
        "Standalone: the last consolidated accounts are for Mar 2022, the company's own run to Mar 2026"
    assert why({CONSOLIDATED: years(2026), STANDALONE: years(2026)}) == "Consolidated, to Mar 2026"


@pytest.fixture
def company(db) -> str:
    now = datetime.now(timezone.utc)
    sid = f"TEST:{uuid.uuid4().hex[:10].upper()}"
    db.add(Stock(id=sid, symbol=sid[5:], exchange="TEST", company_name="Test Ltd", is_active=True, created_at=now, updated_at=now))
    db.flush()
    return sid


def put(db, sid, key, values: dict, basis=CONSOLIDATED):
    for period, value in values.items():
        metric_store.insert_metric_value(db, company_id=sid, metric_key=key, period=period, value=value, unit="cr", source="SCREENER", source_tier=2,
                                         reported_or_calculated="REPORTED", confidence="MEDIUM", statement_type=basis)
    db.flush()


def test_a_figure_the_group_lacks_is_empty_and_never_the_parents(db, company):
    put(db, company, "pnl_sales", {"2025-03-31": 80, "2026-03-31": 90}, STANDALONE)
    put(db, company, "borrowings", {"2026-03-31": 7}, STANDALONE)
    put(db, company, "pnl_sales", {"2026-03-31": 100, "TTM": 110})
    got = read(db, company, "pnl_sales", "borrowings")
    assert (got.basis, got.values, got.latest("pnl_sales")) == (CONSOLIDATED, {"pnl_sales": {"2026-03-31": 100, "TTM": 110}}, 100)
    assert basis_of(db, company) == CONSOLIDATED


def test_standalone_only_when_asked_or_when_there_is_nothing_else(db, company):
    put(db, company, "pnl_sales", {"2026-03-31": 90}, STANDALONE)
    assert read(db, company, "pnl_sales").reason == "Standalone: no consolidated accounts on file"
    put(db, company, "pnl_sales", {"2026-03-31": 100})
    assert read(db, company, "pnl_sales").values["pnl_sales"] == {"2026-03-31": 100}
    asked = read_many(db, [company], ["pnl_sales"], standalone=True)[company]
    assert (asked.values["pnl_sales"], asked.reason) == ({"2026-03-31": 90}, "Standalone, as asked")


def test_the_accounts_decide_for_every_figure(db, company):
    from app.fundamental.calculations import screener_roce
    put(db, company, "pnl_sales", {"2025-03-31": 80, "2026-03-31": 90}, STANDALONE)
    put(db, company, "bs_ratio_roce_percent", {"2025-03-31": 31, "2026-03-31": 29}, STANDALONE)
    put(db, company, "pnl_sales", {"2026-03-31": 100})
    put(db, company, "sr_roce_percent", {"2026-12-25": 22.4})
    assert basis_of(db, company, "bs_ratio_roce_percent") == CONSOLIDATED
    assert screener_roce.series(db, company)["values"] == {} and screener_roce.latest(db, company) == 22.4


def test_years_and_quarters_are_read_apart(db, company):
    with pytest.raises(ValueError):
        read(db, company, "pnl_sales", "qtr_sales")
    assert read(db, company, "qtr_sales").reason == "Nothing on file"
