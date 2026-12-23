"""Per-user chart content: indicator templates (Phase 5), drawings (Phase 6), layouts (Phase 10). Only what the user
made is stored; never market values."""
from __future__ import annotations

import json

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infrastructure.database.models import ChartDrawing, ChartIndicatorTemplate, ChartLayout, ChartScript, ChartUserSettings, ChartWatchlist

MAX_NAME = 80


def _now() -> datetime:
    return datetime.now(timezone.utc)


def list_templates(db: Session, user_id: int) -> list[dict]:
    rows = db.execute(select(ChartIndicatorTemplate).where(ChartIndicatorTemplate.user_id == user_id).order_by(ChartIndicatorTemplate.name)).scalars()
    return [{"name": r.name, "specs": r.specs, "updated_at": r.updated_at.isoformat()} for r in rows]


def save_template(db: Session, user_id: int, name: str, specs: list) -> dict:
    name = (name or "").strip()[:MAX_NAME]
    if not name or not isinstance(specs, list):
        raise ValueError("a template needs a name and a list of indicators")
    row = db.execute(select(ChartIndicatorTemplate).where(ChartIndicatorTemplate.user_id == user_id, ChartIndicatorTemplate.name == name)).scalar_one_or_none()
    if row is None:
        row = ChartIndicatorTemplate(user_id=user_id, name=name, specs=specs, updated_at=_now())
        db.add(row)
    else:
        row.specs, row.updated_at = specs, _now()
    db.flush()
    return {"name": row.name, "specs": row.specs, "updated_at": row.updated_at.isoformat()}


def delete_template(db: Session, user_id: int, name: str) -> bool:
    row = db.execute(select(ChartIndicatorTemplate).where(ChartIndicatorTemplate.user_id == user_id, ChartIndicatorTemplate.name == name)).scalar_one_or_none()
    if row is None:
        return False
    db.delete(row)
    db.flush()
    return True


# ── drawings (Phase 6) ──────────────────────────────────────────────────────────────────────────────────────────────
KINDS = {
    # Phase 6
    "trendline", "ray", "hline", "vline", "channel", "rect", "fib_retracement", "fib_extension", "text", "arrow",
    "measure", "freehand", "regression",
    # W3: lines, channels, measurers, arrows, brushes, shapes, text and notes, content, emoji
    "info_line", "extended_line", "trend_angle", "horizontal_ray", "crossline", "flat_channel", "disjoint_channel",
    "price_range", "date_range", "arrow_marker", "arrow_up", "arrow_down", "highlighter", "rotated_rect", "path", "circle",
    "ellipse", "polyline", "triangle", "arc", "curve", "double_curve", "note", "price_note", "pin", "table", "callout",
    "comment", "price_label", "signpost", "flag_mark", "image", "idea", "emoji",
    # W4: pitchforks, Fibonacci, Gann, patterns, Elliott waves, cycles, forecasting, volume-based
    "pitchfork", "schiff_pitchfork", "modified_schiff_pitchfork", "inside_pitchfork",
    "fib_channel", "fib_time_zone", "fib_speed_fan", "trend_fib_time", "fib_circles", "fib_spiral", "fib_speed_arcs",
    "fib_wedge", "pitchfan", "gann_box", "gann_square_fixed", "gann_square", "gann_fan",
    "xabcd", "cypher", "abcd", "triangle_pattern", "three_drives", "head_shoulders",
    "elliott_impulse", "elliott_correction", "elliott_triangle", "elliott_double_combo", "elliott_triple_combo",
    "cyclic_lines", "time_cycles", "sine_line", "long_position", "short_position", "position_forecast",
    "bars_pattern", "ghost_feed", "sector", "anchored_vwap", "fixed_range_vp", "anchored_vp",
    # 23 Dec 2026: text fixed to the window; the point is a fraction of the pane (0-1 across, 0-1 down)
    "anchored_text", "anchored_note",
}
MAX_POINTS = 500
MAX_TEXT = 2000           # W3: a table drawing holds its cells as text
MAX_STYLE_BYTES = 16_000  # D2: a drawing's settings (style JSON) stay small; levels and visibility fit well within this


class VersionConflict(Exception):
    """The drawing changed elsewhere (another tab) since this copy was read."""


def _drawing(r: ChartDrawing) -> dict:
    return {"id": r.id, "stock_id": r.stock_id, "tf_scope": r.tf_scope, "kind": r.kind, "points": r.points, "style": r.style,
            "text": r.text, "locked": r.locked, "version": r.version, "updated_at": r.updated_at.isoformat()}


def list_drawings(db: Session, user_id: int, stock_id: str) -> list[dict]:
    rows = db.execute(select(ChartDrawing).where(ChartDrawing.user_id == user_id, ChartDrawing.stock_id == stock_id)
                      .order_by(ChartDrawing.updated_at)).scalars()
    return [_drawing(r) for r in rows]


def save_drawing(db: Session, user_id: int, d: dict) -> dict:
    """Create, or update when the stored version equals the one sent (else VersionConflict). Points must be
    [{t, p}] numbers: candle time and price, never pixels."""
    kind, pts, did = d.get("kind"), d.get("points"), str(d.get("id") or "")
    if kind not in KINDS or not did or not isinstance(pts, list) or not (1 <= len(pts) <= MAX_POINTS) or \
            not all(isinstance(x, dict) and isinstance(x.get("t"), (int, float)) and isinstance(x.get("p"), (int, float)) for x in pts):
        raise ValueError("a drawing needs an id, a known kind and points [{t, p}]")
    style = d.get("style") or {}
    if not isinstance(style, dict) or len(json.dumps(style)) > MAX_STYLE_BYTES:
        raise ValueError(f"a drawing's style is an object of at most {MAX_STYLE_BYTES} bytes")
    row = db.get(ChartDrawing, did)
    if row is not None and row.user_id != user_id:
        raise ValueError("not your drawing")
    if row is None:
        row = ChartDrawing(id=did, user_id=user_id, stock_id=str(d.get("stock_id")), version=1)
        db.add(row)
    else:
        if int(d.get("version") or 0) != row.version:
            raise VersionConflict(_drawing(row))
        row.version += 1
    row.tf_scope = str(d.get("tf_scope") or "all")
    row.kind, row.points, row.style = kind, [{"t": float(x["t"]), "p": float(x["p"])} for x in pts], style
    row.text = (d.get("text") or None) and str(d["text"])[:MAX_TEXT]
    row.locked, row.updated_at = bool(d.get("locked")), _now()
    db.flush()
    return _drawing(row)


def delete_drawing(db: Session, user_id: int, drawing_id: str) -> bool:
    row = db.get(ChartDrawing, drawing_id)
    if row is None or row.user_id != user_id:
        return False
    db.delete(row)
    db.flush()
    return True


# ── layouts (Phase 10) ──────────────────────────────────────────────────────────────────────────────────────────────
GRIDS = (1, 2, 4)
CHART_TYPES = {"candles", "hollow", "heikin", "bars", "line", "area", "baseline",
               "volume_candles", "line_markers", "step", "hlc_area", "columns", "high_low",          # W2
               "renko", "line_break", "kagi", "pnf", "range", "tpo", "svp"}
MAX_LAYOUT_BYTES = 64_000


def check_layout(layout: dict) -> dict:
    """The shape the chart saves: {grid, sync: {symbol, tf, crosshair}, active, charts: [{symbol, tf, type, specs,
    compare}]}. Raises ValueError on anything else, so a saved layout always restores."""
    import json

    from app.technical.chart.candles import valid_tf
    if not isinstance(layout, dict):
        raise ValueError("a layout must be an object")
    grid = layout.get("grid")
    charts = layout.get("charts")
    if grid not in GRIDS:
        raise ValueError("grid must be 1, 2 or 4")
    if not isinstance(charts, list) or len(charts) != grid:
        raise ValueError("a layout needs one chart per grid cell")
    for c in charts:
        if not isinstance(c, dict) or not isinstance(c.get("symbol"), str) or not c["symbol"].strip() or len(c["symbol"]) > 120:
            raise ValueError("each chart needs a symbol")
        if not isinstance(c.get("tf"), str) or not valid_tf(c["tf"]):
            raise ValueError("unknown timeframe")
        if c.get("type", "candles") not in CHART_TYPES:
            raise ValueError("unknown chart type")
        if not isinstance(c.get("specs", []), list) or len(c.get("specs", [])) > 20:
            raise ValueError("at most 20 indicators per chart")
        if c.get("compare") is not None and not isinstance(c.get("compare"), str):
            raise ValueError("compare must be a symbol or index name")
        ov = c.get("overlays", [])
        if not isinstance(ov, list) or len(ov) > 5 or any(not isinstance(x, str) or not x.strip() or len(x) > 120 for x in ov):
            raise ValueError("at most 5 overlay symbols")
        if not isinstance(c.get("adj", False), bool):
            raise ValueError("adj must be true or false")
    sync = layout.get("sync") or {}
    if not isinstance(sync, dict) or any(not isinstance(sync.get(k, False), bool) for k in ("symbol", "tf", "crosshair")):
        raise ValueError("sync must be {symbol, tf, crosshair} true/false")
    active = layout.get("active", 0)
    if not isinstance(active, int) or not 0 <= active < grid:
        raise ValueError("active must be a chart in the grid")
    if len(json.dumps(layout)) > MAX_LAYOUT_BYTES:
        raise ValueError("layout too large")
    return layout


def _layout_json(r: ChartLayout) -> dict:
    return {"name": r.name, "layout": r.layout, "updated_at": r.updated_at.isoformat()}


def list_layouts(db: Session, user_id: int) -> list[dict]:
    rows = db.execute(select(ChartLayout).where(ChartLayout.user_id == user_id).order_by(ChartLayout.name)).scalars()
    return [_layout_json(r) for r in rows]


def save_layout(db: Session, user_id: int, name: str, layout: dict) -> dict:
    name = (name or "").strip()[:MAX_NAME]
    if not name:
        raise ValueError("a layout needs a name")
    check_layout(layout)
    row = db.execute(select(ChartLayout).where(ChartLayout.user_id == user_id, ChartLayout.name == name)).scalar_one_or_none()
    if row is None:
        row = ChartLayout(user_id=user_id, name=name, layout=layout, updated_at=_now())
        db.add(row)
    else:
        row.layout, row.updated_at = layout, _now()
    db.flush()
    return _layout_json(row)


def delete_layout(db: Session, user_id: int, name: str) -> bool:
    row = db.execute(select(ChartLayout).where(ChartLayout.user_id == user_id, ChartLayout.name == name)).scalar_one_or_none()
    if row is None:
        return False
    db.delete(row)
    db.flush()
    return True


# ── settings (W1) ───────────────────────────────────────────────────────────────────────────────────────────────────
SETTINGS_SECTIONS = {"symbol", "status", "scales", "canvas", "events", "trading", "shortcuts", "misc", "ratios"}   # ratios: R10, name → formula
MAX_SETTINGS_BYTES = 32_000
# drawing templates, the last look of each tool and the favourite tools (23 Dec 2026): kept in the same row, saved on their
# own, and never lost when the chart settings are saved or reset
DRAWING_PREFS, DRAWING_KEYS = "drawing", {"templates", "last", "favorites", "favBar"}
MAX_DRAWING_PREFS_BYTES = 100_000


def get_settings(db: Session, user_id: int) -> dict:
    row = db.get(ChartUserSettings, user_id)
    return {"settings": row.settings if row else {}, "updated_at": row.updated_at.isoformat() if row else None}


def save_settings(db: Session, user_id: int, settings: dict) -> dict:
    """Sections of plain values only (colours, switches, numbers); anything else is refused."""
    import json
    if isinstance(settings, dict):
        settings = {k: v for k, v in settings.items() if k != DRAWING_PREFS}
    if not isinstance(settings, dict) or set(settings) - SETTINGS_SECTIONS:
        raise ValueError(f"settings sections are {', '.join(sorted(SETTINGS_SECTIONS))}")
    for sec in settings.values():
        if not isinstance(sec, dict) or any(not isinstance(v, (str, int, float, bool)) or (isinstance(v, str) and len(v) > 200) for v in sec.values()):
            raise ValueError("each section holds plain values only")
    if len(json.dumps(settings)) > MAX_SETTINGS_BYTES:
        raise ValueError("settings too large")
    row = db.get(ChartUserSettings, user_id)
    if row is None:
        row = ChartUserSettings(user_id=user_id, settings=settings, updated_at=_now())
        db.add(row)
    else:
        # the user's ratios too: resetting the chart's settings used to drop them
        kept = {k: v for k, v in (row.settings or {}).items() if k == DRAWING_PREFS or (k == "ratios" and k not in settings)}
        row.settings, row.updated_at = {**settings, **kept}, _now()
    db.flush()
    return {"settings": row.settings, "updated_at": row.updated_at.isoformat()}


def save_drawing_prefs(db: Session, user_id: int, prefs: dict) -> dict:
    """Templates {tool: {name: look}}, last looks {tool: look}, favourite tools [tool]. Replaces that section only."""
    import json
    if not isinstance(prefs, dict) or set(prefs) - DRAWING_KEYS:
        raise ValueError(f"drawing preferences are {', '.join(sorted(DRAWING_KEYS))}")
    templates, last, favorites = prefs.get("templates") or {}, prefs.get("last") or {}, prefs.get("favorites") or []
    if not all(isinstance(x, dict) for x in (templates, last)) or not isinstance(favorites, list) or \
            (set(templates) | set(last) | {str(f) for f in favorites}) - KINDS:
        raise ValueError("templates, last looks and favourites are for known drawing tools")
    if not all(isinstance(t, dict) and all(0 < len(n.strip()) <= MAX_NAME and isinstance(v, dict) for n, v in t.items()) for t in templates.values()) \
            or not all(isinstance(v, dict) for v in last.values()):
        raise ValueError(f"a template needs a name of at most {MAX_NAME} characters and a look")
    clean = {"templates": templates, "last": last, "favorites": list(dict.fromkeys(favorites)), "favBar": bool(prefs.get("favBar", True))}
    if len(json.dumps(clean)) > MAX_DRAWING_PREFS_BYTES:
        raise ValueError("too many drawing templates")
    row = db.get(ChartUserSettings, user_id)
    if row is None:
        row = ChartUserSettings(user_id=user_id, settings={DRAWING_PREFS: clean}, updated_at=_now())
        db.add(row)
    else:
        row.settings = {**(row.settings or {}), DRAWING_PREFS: clean}
    db.flush()
    return clean


# ── images for the Image drawing (W3): the user's own uploads, in MinIO under their user id ─────────────────────────
IMAGE_TYPES = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp", "image/gif": "gif"}
MAX_IMAGE = 2 * 1024 * 1024


def save_image(user_id: int, content_type: str, data: bytes) -> str:
    """Store an uploaded image; return its name (uuid.ext). The key carries the user id, so only they can read it."""
    import uuid

    from app.infrastructure.storage.minio_client import put_document
    ext = IMAGE_TYPES.get(content_type)
    if ext is None:
        raise ValueError("PNG, JPEG, WebP or GIF only")
    if not data or len(data) > MAX_IMAGE:
        raise ValueError("an image must be at most 2 MB")
    name = f"{uuid.uuid4().hex}.{ext}"
    if put_document(f"chart-images/{user_id}/{name}", data, content_type) is None:
        raise RuntimeError("the image store is unreachable")
    return name


def read_image(user_id: int, name: str) -> tuple[bytes, str] | None:
    import re

    from app.infrastructure.storage.minio_client import get_document
    if not re.fullmatch(r"[0-9a-f]{32}\.(png|jpg|webp|gif)", name):
        return None
    data = get_document(f"chart-images/{user_id}/{name}")
    if data is None:
        return None
    ctype = {v: k for k, v in IMAGE_TYPES.items()}[name.rsplit(".", 1)[1]]
    return data, ctype


# ── my scripts (W6) ─────────────────────────────────────────────────────────────────────────────────────────────────
def check_script(code: str) -> list[str]:
    """Run the formula on a short synthetic series to catch errors; returns the names it plots."""
    import numpy as np

    from app.technical.chart.studies import Bars
    from app.technical.chart.studies_w6 import run_script
    n = 300
    c = 100 + np.cumsum(np.sin(np.arange(n) / 7.0))
    b = Bars(np.arange(n) * 86400.0, c, c + 1, c - 1, c, np.full(n, 1000.0), False)
    return list(run_script(code, b))


def list_scripts(db: Session, user_id: int) -> list[dict]:
    rows = db.execute(select(ChartScript).where(ChartScript.user_id == user_id).order_by(ChartScript.name)).scalars()
    return [{"name": r.name, "code": r.code, "pane": r.pane, "updated_at": r.updated_at.isoformat()} for r in rows]


def save_script(db: Session, user_id: int, name: str, code: str, pane: str) -> dict:
    name = (name or "").strip()[:MAX_NAME]
    if not name:
        raise ValueError("a script needs a name")
    plots = check_script(code or "")            # raises ScriptError (a ValueError) with the line and the problem
    pane = "price" if pane == "price" else "own"
    row = db.execute(select(ChartScript).where(ChartScript.user_id == user_id, ChartScript.name == name)).scalar_one_or_none()
    if row is None:
        row = ChartScript(user_id=user_id, name=name, code=code, pane=pane, updated_at=_now())
        db.add(row)
    else:
        row.code, row.pane, row.updated_at = code, pane, _now()
    db.flush()
    return {"name": row.name, "code": row.code, "pane": row.pane, "plots": plots, "updated_at": row.updated_at.isoformat()}


def delete_script(db: Session, user_id: int, name: str) -> bool:
    row = db.execute(select(ChartScript).where(ChartScript.user_id == user_id, ChartScript.name == name)).scalar_one_or_none()
    if row is None:
        return False
    db.delete(row)
    return True


# ── watchlists (W9) ─────────────────────────────────────────────────────────────────────────────────────────────────
FLAGS = {"", "red", "orange", "yellow", "green", "blue", "purple"}
MAX_ITEMS = 500


def list_watchlists(db: Session, user_id: int) -> list[dict]:
    rows = db.execute(select(ChartWatchlist).where(ChartWatchlist.user_id == user_id).order_by(ChartWatchlist.id)).scalars()
    return [{"id": r.id, "name": r.name, "items": r.items, "updated_at": r.updated_at.isoformat()} for r in rows]


def save_watchlist(db: Session, user_id: int, name: str, items: list, wid: int | None = None) -> dict:
    name = (name or "").strip()[:MAX_NAME]
    if not name or not isinstance(items, list) or len(items) > MAX_ITEMS:
        raise ValueError(f"a watchlist needs a name and at most {MAX_ITEMS} symbols")
    clean, seen = [], set()
    for x in items:
        sym = str((x or {}).get("symbol") or "").strip().upper() if isinstance(x, dict) else str(x).strip().upper()
        if sym.startswith("IDX:"):
            sym = "IDX:" + str(x.get("symbol") if isinstance(x, dict) else x)[4:].strip()
        flag = str(x.get("flag") or "") if isinstance(x, dict) else ""
        if not sym or sym in seen or flag not in FLAGS:
            continue
        seen.add(sym)
        clean.append({"symbol": sym, "flag": flag})
    row = db.get(ChartWatchlist, wid) if wid else None
    if row is not None and row.user_id != user_id:
        raise ValueError("not your watchlist")
    if row is None:
        row = ChartWatchlist(user_id=user_id, name=name, items=clean, updated_at=_now())
        db.add(row)
    else:
        row.name, row.items, row.updated_at = name, clean, _now()
    db.flush()
    return {"id": row.id, "name": row.name, "items": row.items, "updated_at": row.updated_at.isoformat()}


def delete_watchlist(db: Session, user_id: int, wid: int) -> bool:
    row = db.get(ChartWatchlist, wid)
    if row is None or row.user_id != user_id:
        return False
    db.delete(row)
    return True


# ── your ratios (R10): name → formula, kept in the user's chart settings (section "ratios") ─────────────────────────
def list_ratios(db: Session, user_id: int) -> dict[str, str]:
    row = db.get(ChartUserSettings, user_id)
    return dict(((row.settings or {}).get("ratios") or {})) if row else {}


def save_ratio(db: Session, user_id: int, name: str, formula: str, old_name: str | None = None) -> dict[str, str]:
    from app.fundamental.calculations import user_ratios
    name, formula = (name or "").strip(), (formula or "").strip()
    if not name or len(name) > user_ratios.MAX_NAME:
        raise ValueError(f"a ratio needs a name of at most {user_ratios.MAX_NAME} characters")
    user_ratios.check(formula)                       # raises with the line and the problem
    row = db.get(ChartUserSettings, user_id)
    settings = dict(row.settings or {}) if row else {}
    ratios = dict(settings.get("ratios") or {})
    if old_name and old_name != name:
        ratios.pop(old_name, None)
    if name not in ratios and len(ratios) >= user_ratios.MAX_RATIOS:
        raise ValueError(f"at most {user_ratios.MAX_RATIOS} ratios")
    ratios[name] = formula
    settings["ratios"] = ratios
    save_settings(db, user_id, settings)
    return ratios


def delete_ratio(db: Session, user_id: int, name: str) -> dict[str, str]:
    row = db.get(ChartUserSettings, user_id)
    if row is None:
        return {}
    settings = dict(row.settings or {})
    ratios = dict(settings.get("ratios") or {})
    ratios.pop(name, None)
    settings["ratios"] = ratios
    save_settings(db, user_id, settings)
    return ratios
