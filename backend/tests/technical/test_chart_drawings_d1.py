"""D1 (drawing parity safety net): storage rules the drawing settings work (D2 onward) will rely on, on top of
test_chart_store.py and test_chart_w3.py. Rolled-back transactions only."""
import pytest

from app.technical.chart import store
from tests.technical.test_chart_store import _d, _two_users


def test_b2_style_json_round_trips_unchanged(db):
    """D2 will add settings to `style`; whatever JSON is saved comes back exactly."""
    a, _ = _two_users(db)
    style = {"color": "#2962ff", "width": 2, "unknown_key": "kept", "levels": [{"v": 0.618, "on": True, "color": "#089981"}],
             "visibility": {"m": [5, 240], "W": True}, "nested": {"a": {"b": [1, 2.5, None, False]}}}
    saved = store.save_drawing(db, a, _d(id="d-d1-style", style=style))
    assert saved["style"] == style
    again = [x for x in store.list_drawings(db, a, "NSE:RELIANCE") if x["id"] == "d-d1-style"][0]
    assert again["style"] == style


def test_b3_point_count_and_type_limits(db):
    a, _ = _two_users(db)
    pt = lambda i: {"t": 1764892800 + 300 * i, "p": 100.0 + i}  # noqa: E731
    assert len(store.save_drawing(db, a, _d(id="d-d1-max", kind="freehand", points=[pt(i) for i in range(store.MAX_POINTS)]))["points"]) == store.MAX_POINTS
    for bad in ([], [pt(i) for i in range(store.MAX_POINTS + 1)], [{"t": "x", "p": 1}], [{"t": 1, "p": None}], "not a list"):
        with pytest.raises(ValueError):
            store.save_drawing(db, a, _d(id="d-d1-bad", points=bad))


def test_b5_timeframe_scope_round_trips(db):
    a, _ = _two_users(db)
    assert store.save_drawing(db, a, _d(id="d-d1-tf", tf_scope="1D"))["tf_scope"] == "1D"
    assert store.save_drawing(db, a, _d(id="d-d1-all", tf_scope=None))["tf_scope"] == "all"


def test_b5_empty_text_is_stored_as_null_and_long_text_is_cut(db):
    """An emptied text box arrives as "" and is stored as null (the client's level parsing depends on this)."""
    a, _ = _two_users(db)
    assert store.save_drawing(db, a, _d(id="d-d1-txt", kind="fib_time_zone", text=""))["text"] is None
    assert len(store.save_drawing(db, a, _d(id="d-d1-long", kind="table", text="x" * 5000))["text"]) == store.MAX_TEXT


def test_b6_b7_another_user_cannot_touch_it_and_deleting_twice_is_harmless(db):
    a, b = _two_users(db)
    store.save_drawing(db, a, _d(id="d-d1-own"))
    assert all(x["id"] != "d-d1-own" for x in store.list_drawings(db, b, "NSE:RELIANCE"))
    assert not store.delete_drawing(db, b, "d-d1-own")
    assert store.delete_drawing(db, a, "d-d1-own")
    assert not store.delete_drawing(db, a, "d-d1-own")
    assert all(x["id"] != "d-d1-own" for x in store.list_drawings(db, a, "NSE:RELIANCE"))


def test_d2_style_must_be_an_object_and_small(db):
    """D2: the settings dialog writes into `style`; it stays an object of at most 16 KB."""
    a, _ = _two_users(db)
    ok = {"color": "#2962ff", "lineStyle": "dotted", "opacity": 0.5, "extendRight": True, "bg": "#9c27b0", "bgOpacity": 0.2,
          "textColor": "#ffffff", "bold": True, "italic": False, "textAlign": "left", "priceLabels": True, "middlePoint": True}
    assert store.save_drawing(db, a, _d(id="d-d2-ok", style=ok))["style"] == ok
    for bad in (["not", "an", "object"], "red", {"blob": "x" * (store.MAX_STYLE_BYTES + 10)}):
        with pytest.raises(ValueError):
            store.save_drawing(db, a, _d(id="d-d2-bad", style=bad))
