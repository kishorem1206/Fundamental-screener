"""The named setups on the Opportunity dashboard (screens_setups.py) and in the stock view: read from the stored scan, never into a score."""
import re

import pytest
from sqlalchemy import text

from app.technical.opportunities import build, top
from app.technical.opportunities import screens_setups as named
from app.technical.opportunities.rules import DEFAULT
from tests.technical.test_opportunities import _stock


def _st(status="READY", **kw):
    st = _stock()
    broke = {"date": "2026-12-23", "age": 1, "volume_ratio": 1.2, "strong_volume": False} if status == "BREAKOUT" else None
    st["setups"] = {"qullamaggie": {"as_of": "2026-12-24", "status": status, "eligible": True, "close": 98.0, "value_cr": 12.0, "score": 82.0, "points": {"checks": 63.6, "length": 18.4}, "level": 100.0, "to_level_pct": -2.0 if broke else 2.0, "passed": 10, "of": 11, "signs": 2,
                                    "checks": {"higher_lows": True, "tighter": False, "quieter": True}, "breakout": broke, "stop": 95.0, "risk_pct": 5.0, "base": {"move_pct": 45.0, "sessions": 29, "held": 0.6, "depth_pct": 9.0}, **kw}}
    return st


def _vcp(status="READY", **kw):
    st = _st(status, **kw)
    r = st["setups"].pop("qullamaggie")
    del r["signs"]
    st["setups"]["minervini"] = {**r, "rs": 90, "from_year_high_pct": -4.2, "dips": [{"depth_pct": 15.6}, {"depth_pct": 9.1}, {"depth_pct": 4.6}]}
    return st


READY, BROKE = (named.LISTS[k][1] for k in ("qm_ready", "qm_breakout"))


def test_a_ready_stock_is_listed_with_the_tabs_own_score():
    got = READY(_st(), DEFAULT)
    assert got["label"] == "Ready" and got["score"] == 82.0 and sum(got["parts"].values()) == 82.0 and BROKE(_st(), DEFAULT) is None
    assert "2.0% below the level of ₹100.00, the highest high of the rest" in got["why"] and "the rest got tighter: higher lows, quieter volume" in got["why"]


def test_a_breakout_names_its_day_and_its_volume():
    got = BROKE(_st("BREAKOUT"), DEFAULT)
    assert got["label"] == "Breaking out" and READY(_st("BREAKOUT"), DEFAULT) is None
    assert "closed above the level on 23 Dec 2026, volume 1.2 times its 50-day average" in got["why"] and got["pending"] == ["volume on the breakout day was not clearly higher"]


def test_the_second_method_has_its_own_lists_and_columns():
    ready, broke = (named.LISTS[k][1] for k in ("vcp_ready", "vcp_breakout"))
    got = ready(_vcp(), DEFAULT)
    assert got["cols"]["pullbacks"] == "16%, 9%, 5%" and got["cols"]["rs"] == 90 and sum(got["parts"].values()) == 82.0 and "signs" not in got["cols"]
    assert "2.0% below the level of ₹100.00, the high the last pullback began from" in got["why"] and "in 3 pullbacks, each smaller than the one before: 16%, 9%, 5%" in got["why"][0]
    assert broke(_vcp("BREAKOUT"), DEFAULT)["label"] == "Breaking out" and READY(_vcp(), DEFAULT) is None and ready(_st(), DEFAULT) is None


def test_a_recent_listing_without_a_rating_is_said():
    st = _vcp()
    st["setups"]["minervini"]["rs"] = None
    assert "without an RS Rating" in " ".join(named.LISTS["vcp_ready"][1](st, DEFAULT)["why"])


def test_the_price_is_the_setups_own_when_the_other_scans_are_a_day_behind():
    st = _st()
    st["bb"]["1D"]["metrics"] |= {"price": 91.0, "change_pct": 3.0}
    assert (READY(st, DEFAULT)["price"], READY(st, DEFAULT)["chg"]) == (98.0, None)
    st["bb"]["1D"]["metrics"]["price"] = 98.0
    assert (READY(st, DEFAULT)["price"], READY(st, DEFAULT)["chg"]) == (98.0, 3.0)


def test_other_statuses_quiet_stocks_and_no_scan_are_not_listed():
    for st in (_st("BUILDING"), _st("FAILED"), _st("NONE"), _st(eligible=False), _st(value_cr=0.5), _stock()):
        assert READY(st, DEFAULT) is None and BROKE(st, DEFAULT) is None


def test_the_setup_lists_feed_no_other_list_or_score():
    assert ("setups", "Named setups", list(named.LISTS)) in build.GROUPS and all(k in build.CATEGORIES and len(k) <= 16 for k in named.LISTS)
    assert not set(named.LISTS) & (set(top.FAMILY) | set(build.CONSTRUCTIVE_LISTS))
    item = {**READY(_st(), DEFAULT), "rank": 1}
    cats = {"qm_ready": {"title": "x", "qualifying": 1, "items": [item]}}
    assert top.build(cats, {}, 3) == [] and top.kinds(cats) == {}


def test_wording_is_research_only():
    words = " ".join(" ".join(x["why"] + x["pending"] + x["invalidation"]) for x in (READY(_st(), DEFAULT), BROKE(_st("BREAKOUT"), DEFAULT), named.LISTS["vcp_ready"][1](_vcp(), DEFAULT))).lower()
    assert not re.search(r"\b(buy|sell|entry|target)s?\b", words), words


def test_the_stock_view_reads_the_stored_setup(db):
    from app.glance import SECTIONS, _setups, resolve
    assert SECTIONS["setups"] is _setups
    if not db.execute(text("select to_regclass('setup_scan') is not null")).scalar():
        pytest.skip("migration 0091 not applied to this database")
    sid = db.execute(text("select stock_id from setup_scan where setup = 'qullamaggie' and status = 'READY' limit 1")).scalar()
    if sid is None:
        pytest.skip("no stored scan")
    got = _setups(db, resolve(db, sid))
    (mine,) = [x for x in got if x["setup"] == "qullamaggie"]
    assert mine["status"] == "READY" and mine["level"] and mine["sessions"] >= 5
