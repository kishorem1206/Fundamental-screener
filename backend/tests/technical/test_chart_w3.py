"""W3: the drawing registry's kinds are all accepted by the store, long texts (tables) fit, and images are kept per
user. MinIO is stubbed: nothing is written. Rolled-back transactions only."""
import base64
import re
from pathlib import Path

import pytest

from app.technical.chart import store

TOOLS_TS = Path(__file__).resolve().parents[3] / "frontend/src/pages/technical/chart/drawings/tools.ts"


def _registry_kinds() -> set[str]:
    """Every tool kind in the registry: plain entries, the pattern() / position() factories and the pitchfork list."""
    src = TOOLS_TS.read_text()
    kinds = set(re.findall(r'\{ kind: "([a-z_]+)"', src)) | set(re.findall(r'(?:pattern|position)\("([a-z_]+)"', src))
    forks = re.search(r'\.\.\.\(\[([^\]]+)\] as const\)', src)
    if forks:
        kinds |= set(re.findall(r'"([a-z_]+)"', forks.group(1)))
    return kinds


def _d(**kw):
    d = {"id": "d-w3-1", "stock_id": "NSE:RELIANCE", "tf_scope": "all", "kind": "trendline",
         "points": [{"t": 1764633600, "p": 1300}, {"t": 1765238400, "p": 1350.5}], "style": {"color": "#f5b942"}, "locked": False, "version": 0}
    d.update(kw)
    return d


def test_every_registry_tool_is_a_known_kind():
    kinds = _registry_kinds()
    assert len(kinds) >= 85, len(kinds)
    assert kinds <= store.KINDS, kinds - store.KINDS


def test_each_kind_saves_and_reloads(db):
    from tests.technical.test_chart_store import _two_users
    a, _ = _two_users(db)
    for i, k in enumerate(sorted(_registry_kinds())):
        pts = [{"t": 1764633600 + 86400 * j, "p": 1300 + j} for j in range(4)]
        saved = store.save_drawing(db, a, _d(id=f"d-w3-{i}", kind=k, points=pts, style={"color": "#22c55e", "fill": False, "z": 2, "hidden": True},
                                             text="🚀" if k == "emoji" else None))
        assert saved["kind"] == k and saved["points"] == [{"t": float(p["t"]), "p": float(p["p"])} for p in pts]
        assert saved["style"]["hidden"] is True and saved["style"]["z"] == 2
    ids = {x["id"] for x in store.list_drawings(db, a, "NSE:RELIANCE")}
    assert {f"d-w3-{i}" for i in range(len(_registry_kinds()))} <= ids


def test_table_text_keeps_2000_characters(db):
    from tests.technical.test_chart_store import _two_users
    a, _ = _two_users(db)
    long = "Level | Price\n" + "row | 1\n" * 400
    saved = store.save_drawing(db, a, _d(kind="table", points=[{"t": 1764633600, "p": 1300}], text=long))
    assert len(saved["text"]) == store.MAX_TEXT == 2000


@pytest.fixture
def fake_minio(monkeypatch):
    from app.infrastructure.storage import minio_client
    kept: dict[str, bytes] = {}
    monkeypatch.setattr(minio_client, "put_document", lambda key, content, ctype="": kept.setdefault(key, content) and "sha")
    monkeypatch.setattr(minio_client, "get_document", lambda key: kept.get(key))
    return kept


PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")


def test_images_are_per_user(fake_minio):
    name = store.save_image(7, "image/png", PNG)
    assert re.fullmatch(r"[0-9a-f]{32}\.png", name) and f"chart-images/7/{name}" in fake_minio
    assert store.read_image(7, name) == (PNG, "image/png")
    assert store.read_image(8, name) is None                      # another user's key does not exist
    assert store.read_image(7, "../7/" + name) is None            # only plain names
    with pytest.raises(ValueError):
        store.save_image(7, "image/svg+xml", b"<svg/>")           # SVG can carry script: refused
    with pytest.raises(ValueError):
        store.save_image(7, "image/png", b"x" * (store.MAX_IMAGE + 1))


def test_image_endpoints(fake_minio):
    from fastapi.testclient import TestClient

    from app.main import app
    c = TestClient(app)
    r = c.post("/api/technical/chart/images", json={"content_type": "image/png", "data": base64.b64encode(PNG).decode()})
    assert r.status_code == 200, r.text
    url = r.json()["url"]
    g = c.get(url)
    assert g.status_code == 200 and g.content == PNG and g.headers["content-type"] == "image/png"
    assert c.post("/api/technical/chart/images", json={"content_type": "image/png", "data": "not base64!"}).status_code == 400
    assert c.post("/api/technical/chart/images", json={"content_type": "text/html", "data": base64.b64encode(b"<b>").decode()}).status_code == 400
    assert c.get("/api/technical/chart/images/0123.png").status_code == 404
