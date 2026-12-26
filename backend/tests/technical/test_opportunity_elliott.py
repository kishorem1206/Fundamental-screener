"""E5: the Elliott Wave lists on the Opportunity dashboard (screens_elliott.py), their family in the Top list, and the
stock summary's Elliott section. The lists read the stored scan only; nothing is counted here."""
import pytest
from sqlalchemy import text

from app.technical.opportunities import screens_elliott as sew, top
from app.technical.opportunities.rules import DEFAULT
from tests.technical.test_opportunities import _stock

PARTS = {"parts": {"structure": 24.0, "confluence": 20.0, "confirmation": 12.0, "agreement": 9.0, "room": 10.0}, "total": 75.0}


def _ew(setup="W2", state="TESTING", implication="up", direction="up", zone_n=3, zone_pct=0.0, status="OK", **over):
    return {"status": status, "setup": setup, "pattern": "impulse", "direction": direction, "state": state, "implication": implication,
            "zone_low": 95.0, "zone_high": 98.0, "zone_n": zone_n, "zone_pct": zone_pct, "invalidation": 88.0, "invalidation_side": "below",
            "inval_pct": 12.0, "inval_atr": 3.0, "total": 75.0, "parts": PARTS, "close_call": False, "alt_setup": None, "alt_direction": None, **over}


def _st(cell=None, weekly=None, volume=1_000_000):
    st = _stock()
    st["bb"]["1D"]["metrics"]["volume"] = volume
    st["ew"] = {"1D": cell or _ew()}
    if weekly:
        st["ew"]["1W"] = weekly
    return st


def test_wave2_in_its_zone_is_listed_with_the_tabs_parts():
    got = sew.wave2(_st(), DEFAULT)
    assert got["label"] == "In the zone" and got["score"] == 75.0
    assert got["parts"] == {"count_fit": 24.0, "fib_confluence": 20.0, "ew_confirmation": 12.0, "tf_agreement": 9.0, "room": 10.0}
    assert any("Fibonacci zone ₹95.00–₹98.00 (3 independent relationships)" in w for w in got["why"])
    assert got["invalidation"][0].startswith("the count fails below ₹88.00")
    assert sew.wave2(_st(_ew(state="TURNING")), DEFAULT)["label"] == "Turning from the zone"
    assert sew.wave2(_st(_ew(state="FORMING")), DEFAULT) is None                        # not near the zone yet
    assert sew.wave4(_st(_ew(setup="W4")), DEFAULT)["label"] == "In the zone"


def test_falling_illiquid_and_broken_counts_are_never_listed():
    assert sew.wave2(_st(_ew(implication="down", direction="down")), DEFAULT) is None   # a falling structure
    assert sew.wave2(_st(volume=10), DEFAULT) is None                                   # below the traded-value floor
    assert sew.wave2(_st(_ew(state="INVALIDATED")), DEFAULT) is None                    # the count broke
    assert sew.wave2(_st(_ew(status="NO_COUNT")), DEFAULT) is None
    st = _st(); st.pop("ew")
    assert all(fn(st, DEFAULT) is None for _, fn in sew.LISTS.values())                 # no stored scan: nothing listed


def test_wave3_only_while_early():
    assert sew.wave3(_st(_ew(setup="W3", state="FORMING", zone_pct=6.0)), DEFAULT)["label"] == "Early wave 3"
    assert sew.wave3(_st(_ew(setup="W3", state="NEAR_PROJECTION")), DEFAULT) is None
    assert sew.wave3(_st(_ew(setup="W3", state="APPROACHING", zone_pct=-0.5)), DEFAULT) is None   # already into the zone


def test_abc_needs_a_falling_correction_completing():
    c = dict(setup="C", direction="down", implication="up")
    assert sew.abc(_st(_ew(state="TESTING", **c)), DEFAULT)["label"] == "C at its zone"
    assert sew.abc(_st(_ew(state="TURNING", **c)), DEFAULT)["label"] == "C turning from its zone"
    assert sew.abc(_st(_ew(state="FORMING", **c)), DEFAULT) is None
    assert sew.abc(_st(_ew(setup="ABC_DONE", direction="down", implication="up", state="FORMING")), DEFAULT)["label"] == "ABC complete"
    assert sew.abc(_st(_ew(setup="C", direction="up", implication="down", state="TESTING")), DEFAULT) is None   # a rising correction


def test_double_threes_and_triangles_complete_a_correction_too():
    down = {"direction": "down", "implication": "up"}
    assert sew.abc(_st(_ew(setup="Y", state="NEAR_PROJECTION", **down)), DEFAULT)["label"] == "Y at its zone"
    assert sew.abc(_st(_ew(setup="TRI_E", state="TURNING", direction="up", implication="up")), DEFAULT)["label"] == "E turning from its zone"
    assert sew.abc(_st(_ew(setup="WXY_DONE", state="FORMING", **down)), DEFAULT)["label"] == "Double three complete"
    assert sew.abc(_st(_ew(setup="TRI_DONE", state="PAST_ZONE", **down)), DEFAULT) is None
    item = sew.abc(_st(_ew(setup="Y", state="TESTING", **down)), DEFAULT)
    assert item["cols"]["setup"] == "Wave Y developing" and "Y can extend" in item["pending"][0]


def test_fib_confluence_needs_three_independent_relationships():
    assert sew.fib(_st(_ew(zone_n=3)), DEFAULT)["label"] == "3 relationships meet"
    assert sew.fib(_st(_ew(zone_n=2)), DEFAULT) is None
    assert sew.fib(_st(_ew(zone_n=4, state="APPROACHING")), DEFAULT) is None             # testing the zone, not nearing it


def test_the_weekly_count_and_a_close_call_are_named():
    got = sew.wave2(_st(_ew(close_call=True), weekly=_ew(setup="W3")), DEFAULT)
    assert "weekly count: Wave 3 developing ↑" in got["why"]
    assert any(w.startswith("close call") for w in got["why"])


def test_wording_is_research_only():
    import re
    st = _st(_ew(close_call=True), weekly=_ew(setup="W3"))
    words = " ".join(" ".join(x["why"] + x["pending"] + x["invalidation"] + [x["label"]])
                     for x in (fn(st, DEFAULT) for _, fn in sew.LISTS.values()) if x).lower()
    assert not re.search(r"\b(buy|sell|entry|target|stop[- ]loss)s?\b", words), words


def test_keys_fit_the_snapshot_table_and_the_lists_form_one_family():
    from app.technical.opportunities import build
    assert all(len(k) <= 16 for k in sew.LISTS)
    assert all(k in build.CATEGORIES and k in build.CONSTRUCTIVE_LISTS for k in sew.LISTS)
    assert ("elliott", "Elliott & Fibonacci", list(sew.LISTS)) in build.GROUPS
    assert {top.FAMILY[k] for k in sew.LISTS} == {"elliott"}
    item = lambda key, rank: {"id": "NSE:A", "sym": "A", "name": "A", "sector": None, "idx": [], "price": 1.0, "chg": 0.0, "value_cr": 5.0,
                              "rank": rank, "label": "x", "why": ["w"], "readiness": None}
    cats = {k: {"title": k, "qualifying": 1, "items": [item(k, 1)]} for k in ("ew_wave2", "ew_fib")}
    got = top.build(cats, {}, 3)[0]
    assert got["n_families"] == 1 and got["n_categories"] == 2                           # two Elliott lists count once


def test_glance_has_the_elliott_section():
    from app.glance import SECTIONS, _elliott, resolve
    from app.infrastructure.database.client import get_db
    assert SECTIONS["elliott"] is _elliott
    db = get_db()
    try:
        if not db.execute(text("select to_regclass('elliott_summary') is not null")).scalar():
            pytest.skip("migration 0086 not applied to this database")
        sid = db.execute(text("select stock_id from elliott_summary where best_tf is not null limit 1")).scalar()
        if sid is None:
            pytest.skip("no stock with a verified count in the stored scan")
        st = resolve(db, sid)
        g = _elliott(db, st)
        assert g and g["timeframes"] is not None and all(r["timeframe"] in ("1M", "1W", "1D", "4H", "1H") for r in g["timeframes"])
    finally:
        db.close()
