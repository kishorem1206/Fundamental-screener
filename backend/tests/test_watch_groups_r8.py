"""R8: read-only watchlist groups. Read-only checks against the stored index files; a user's portfolio group
returns only that user's listed equity holdings (no user, nothing)."""
from app.infrastructure.database.client import get_db
from app.technical.chart.panels import watch_group, watch_groups


def test_groups_catalogue_and_index_members():
    db = get_db()
    try:
        g = watch_groups(db, None)
        assert g["portfolio"] == 0 and g["indices"] >= 0
        assert all({"code", "name", "members"} <= set(x) for x in g["index_lists"])
        nifty = next((x for x in g["index_lists"] if x["code"] == "nifty-50"), None)
        if nifty:
            members = watch_group(db, None, "index", "nifty-50")["items"]
            assert len(members) == nifty["members"] == len(set(members))
    finally:
        db.close()


def test_portfolio_needs_a_user_and_unknown_groups_are_empty():
    db = get_db()
    try:
        assert watch_group(db, None, "portfolio")["items"] == []
        assert watch_group(db, None, "nonsense")["items"] == []
        assert watch_group(db, None, "index")["items"] == []           # no index code
    finally:
        db.close()
