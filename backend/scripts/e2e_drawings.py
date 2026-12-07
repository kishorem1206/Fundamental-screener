"""Browser tests of the drawing tools (D1, E1–E10), on the bench only.

Starts a bench backend on 3012 (network guard on, PUBLIC_URL set for this process only) and the e2e dev server on
5184, signs in as a dedicated bench user, drives the real chart with Playwright, then removes that user's drawings
and stops both servers. Production (5174 → 3002) is never touched.

    cd backend && scripts/e2e_drawings.sh                 # all cases
    cd backend && scripts/e2e_drawings.sh E1 E2           # some cases

Writes a JSON report and screenshots of failures to $E2E_OUT (default: a temporary folder, printed at the end).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
BACKEND, FRONTEND = HERE.parent, HERE.parent.parent / "frontend"
sys.path.insert(0, str(HERE))
import e2e_guard  # noqa: E402

e2e_guard.install()                                   # exits unless bench env (bench DB, live prices off, groq)
sys.path.insert(0, str(BACKEND))

API, UI = 3012, 5184
SYMBOL = "TCS"
EMAIL = "e2e-drawings@example.invalid"
OUT = Path(os.environ.get("E2E_OUT") or tempfile.mkdtemp(prefix="e2e-drawings-"))
OUT.mkdir(parents=True, exist_ok=True)
WANT = set(a.upper() for a in sys.argv[1:])
report: dict = {"cases": {}, "errors": [], "out": str(OUT)}


def case(name: str):
    def wrap(fn):
        def run(*a):
            if WANT and name not in WANT:
                return
            t0 = time.time()
            try:
                detail = fn(*a)
                report["cases"][name] = {"ok": True, "s": round(time.time() - t0, 1), **({"detail": detail} if detail else {})}
            except Exception as exc:  # noqa: BLE001 — one case failing must not stop the others
                report["cases"][name] = {"ok": False, "s": round(time.time() - t0, 1), "error": f"{type(exc).__name__}: {exc}"[:600]}
                try:
                    a[0].screenshot(path=str(OUT / f"{name}_failed.png"))
                except Exception:  # noqa: BLE001
                    pass
            print(f"{name}: {'ok' if report['cases'][name]['ok'] else 'FAILED ' + report['cases'][name]['error']}", flush=True)
        return run
    return wrap


def wait_http(url: str, seconds: int = 120) -> None:
    for _ in range(seconds):
        try:
            urllib.request.urlopen(url, timeout=2)
            return
        except Exception as exc:  # noqa: BLE001
            if getattr(exc, "code", None):        # an HTTP answer (e.g. 401) means it is up
                return
            time.sleep(1)
    raise RuntimeError(f"{url} did not come up")


# ── helpers on the page ──────────────────────────────────────────────────────────────────────────────────────────
def hook(page, expr: str, *args):
    return page.evaluate(f"(a) => {{ const h = window.__drawingsTest; return {expr}; }}", list(args))


def drawings(page):
    return hook(page, "h.drawings().map(d => ({ id: d.id, kind: d.kind, points: d.points, version: d.version, tf_scope: d.tf_scope, locked: d.locked, style: d.style }))")


def settle(page, ms: int = 250):
    page.wait_for_timeout(ms)


def wait_saved(page, ids_before: set, timeout: float = 8.0):
    """The new drawing once the server has answered (version ≥ 1)."""
    end = time.time() + timeout
    while time.time() < end:
        new = [d for d in drawings(page) if d["id"] not in ids_before]
        if new and all(d["version"] >= 1 for d in new):
            return new
        page.wait_for_timeout(100)
    raise AssertionError(f"no saved drawing (new: {[d['kind'] for d in drawings(page) if d['id'] not in ids_before]})")


def frac(page, fx: float, fy: float):
    return hook(page, "h.fromFrac(a[0], a[1])", fx, fy)


SPOTS = [(0.30, 0.55), (0.42, 0.35), (0.52, 0.50), (0.62, 0.30), (0.70, 0.45), (0.78, 0.25), (0.86, 0.40)]


def place(page, kind: str, need: int, spots=None):
    """Place a tool the way a person does: clicks (or a drag for brushes, double-click to finish open-ended ones).
    Escape first: a selected drawing's floating toolbar stays open over the chart and would take the clicks."""
    press_escape(page)
    hook(page, "h.setTool(a[0])", kind)
    settle(page, 120)
    if need == 0:
        x, y = frac(page, *SPOTS[0])
        page.mouse.move(x, y); page.mouse.down()
        for i in range(1, 8):
            page.mouse.move(x + 18 * i, y - 6 * i, steps=3)
        page.mouse.up()
    elif need == -1:
        for fx, fy in SPOTS[:3]:
            x, y = frac(page, fx, fy); page.mouse.click(x, y); settle(page, 80)
        x, y = frac(page, *SPOTS[3]); page.mouse.dblclick(x, y)
    else:
        for fx, fy in (spots or SPOTS)[:need]:
            x, y = frac(page, fx, fy); page.mouse.click(x, y); settle(page, 80)
    settle(page, 150)


def press_escape(page):
    page.keyboard.press("Escape"); settle(page, 100)


# ── the cases ────────────────────────────────────────────────────────────────────────────────────────────────────
TOOLS_NEED: dict[str, int] = {}


@case("E1")
def e1_place_every_tool(page):
    placed, problems = {}, []
    for kind, need in TOOLS_NEED.items():
        before = {d["id"] for d in drawings(page)}
        place(page, kind, need)
        try:
            new = wait_saved(page, before)
            d = new[0]
            want = 3 if kind in ("long_position", "short_position", "bars_pattern") else (None if need in (0, -1) else need)
            if len(new) != 1 or d["kind"] != kind or (want is not None and len(d["points"]) != want) or (want is None and len(d["points"]) < 2):
                problems.append(f"{kind}: {len(new)} new, kind {d['kind']}, {len(d['points'])} points")
            placed[kind] = d["id"]
        except AssertionError as exc:
            problems.append(f"{kind}: {exc}")
        press_escape(page)
    report["placed"] = placed
    assert not problems, problems
    return f"{len(placed)} of {len(TOOLS_NEED)} placed and saved"


@case("E2")
def e2_reload_keeps_every_drawing(page):
    before = {d["id"]: d["points"] for d in drawings(page)}
    page.reload(); page.wait_for_function("() => window.__drawingsTest && window.__drawingsTest.drawings().length > 0", timeout=30000)
    settle(page, 800)
    after = {d["id"]: d["points"] for d in drawings(page)}
    assert set(after) == set(before), (len(before), len(after))
    bad = [i for i in before if any(abs(a["t"] - b["t"]) > 0 or abs(a["p"] - b["p"]) > 1e-6 for a, b in zip(before[i], after[i]))]
    assert not bad, bad[:5]
    return f"{len(after)} drawings identical after reload"


def clear(page):
    """Each case after E2 starts from an empty chart: every drawing the test user has is deleted, then the page reloads."""
    for d in drawings(page):
        page.request.delete(f"http://localhost:{UI}/api/technical/chart/drawings/{d['id']}", headers={"Origin": f"http://localhost:{UI}"})
    page.reload(); page.wait_for_function("() => window.__drawingsTest && window.__drawingsTest.candles().length > 50", timeout=60000)
    settle(page, 1000)
    assert not drawings(page), "drawings left after clearing"


def fresh(page, kind: str, need: int, spots=None):
    before = {d["id"] for d in drawings(page)}
    place(page, kind, need, spots)
    d = wait_saved(page, before)[0]
    press_escape(page)
    return d


def mid_page(page, d):
    a, b = d["points"][0], d["points"][1]
    pa, pb = hook(page, "h.toPage(a[0], a[1])", a["t"], a["p"]), hook(page, "h.toPage(a[0], a[1])", b["t"], b["p"])
    return (pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2


def current(page, did):
    return next(d for d in drawings(page) if d["id"] == did)


@case("E3")
def e3_move_whole_then_undo_redo(page):
    clear(page)
    out = []
    for kind, need in (("trendline", 2), ("fib_retracement", 2), ("rect", 2)):
        clear(page)
        d = fresh(page, kind, need)
        x, y = mid_page(page, d) if kind != "rect" else hook(page, "h.toPage(a[0], a[1])", d["points"][0]["t"], (d["points"][0]["p"] + d["points"][1]["p"]) / 2)
        if kind == "fib_retracement":                       # its geometry is the level lines: grab the 0.5 level
            x, y = mid_page(page, d)                        # (between the two points' candles, not at a mid time: see U22)
        page.mouse.move(x, y); page.mouse.down(); page.mouse.move(x + 40, y - 30, steps=6); page.mouse.up(); settle(page, 600)
        moved = current(page, d["id"])
        dts = {round(m["t"] - o["t"]) for m, o in zip(moved["points"], d["points"])}
        dps = {round(m["p"] - o["p"], 6) for m, o in zip(moved["points"], d["points"])}
        assert len(dts) == 1 and len(dps) == 1 and dts != {0}, (kind, dts, dps)
        page.keyboard.press("Meta+z" if sys.platform == "darwin" else "Control+z"); settle(page, 600)
        assert current(page, d["id"])["points"] == d["points"], f"{kind}: undo did not restore"
        page.keyboard.press("Meta+Shift+z" if sys.platform == "darwin" else "Control+Shift+z"); settle(page, 600)
        assert current(page, d["id"])["points"] == moved["points"], f"{kind}: redo did not re-apply"
        out.append(kind)
    return f"moved, undone and redone: {', '.join(out)}"


@case("E4")
def e4_drag_one_handle(page):
    clear(page)
    d = fresh(page, "trendline", 2)
    x, y = mid_page(page, d)
    page.mouse.click(x, y); settle(page, 300)                                 # select it: its handles show
    hx, hy = hook(page, "h.toPage(a[0], a[1])", d["points"][0]["t"], d["points"][0]["p"])
    page.mouse.move(hx, hy); page.mouse.down(); page.mouse.move(hx - 50, hy + 40, steps=6); page.mouse.up(); settle(page, 600)
    after = current(page, d["id"])
    assert after["points"][1] == d["points"][1], "the other end moved"
    assert after["points"][0] != d["points"][0], "the dragged end did not move"
    return "only the dragged point changed"


@case("E5")
def e5_zoom_and_pan_keep_drawings_on_their_candles(page):
    clear(page)
    d = fresh(page, "trendline", 2)
    x, y = frac(page, 0.5, 0.5)
    page.mouse.move(x, y); page.mouse.wheel(0, -300); settle(page, 400)       # zoom in
    page.mouse.move(x, y); page.mouse.down(); page.mouse.move(x - 120, y, steps=8); page.mouse.up(); settle(page, 400)   # pan
    mx, my = mid_page(page, d)
    page.mouse.click(mx, my); settle(page, 300)
    assert hook(page, "h.selected()") == d["id"], "clicking where the drawing should be did not select it"
    assert current(page, d["id"])["points"] == d["points"], "zoom/pan changed stored points"
    return "selected at its projected position after zoom and pan"


def set_tf(page, tf: str):
    page.evaluate("""(tf) => { const b = [...document.querySelectorAll('button')].filter(e => e.textContent.trim() === tf)
                                          .sort((p, q) => p.getBoundingClientRect().top - q.getBoundingClientRect().top)[0]; b.click(); }""", tf)
    page.wait_for_function("(tf) => window.__drawingsTest && window.__drawingsTest.tf === tf", arg=tf, timeout=20000)
    settle(page, 800)


@case("E6")
def e6_timeframe_change(page):
    clear(page)
    everywhere = fresh(page, "trendline", 2)
    only = fresh(page, "hline", 1, [(0.6, 0.8)])                             # away from the trendline
    mx, my = hook(page, "h.toPage(a[0], a[1])", only["points"][0]["t"], only["points"][0]["p"])
    page.mouse.click(mx, my); settle(page, 300)
    page.get_by_label("Shown on").select_option("tf"); settle(page, 600)
    assert current(page, only["id"])["tf_scope"] == "1D", ("scope", current(page, only["id"])["tf_scope"], hook(page, "h.selected()"), only["id"])
    set_tf(page, "1W")
    shown = hook(page, "h.shown()")
    assert everywhere["id"] in shown and only["id"] not in shown, "1W shows the wrong drawings"
    assert current(page, everywhere["id"])["points"] == everywhere["points"]
    # F1: its daily dates fall between weekly candles; they must be drawn there, not at the chart's left edge
    left = hook(page, "h.fromFrac(0, 0)")[0]
    xs = [hook(page, "h.toPage(a[0], a[1])", q["t"], q["p"])[0] for q in everywhere["points"]]
    assert all(x > left + 20 for x in xs) and xs[1] > xs[0] + 5, ("on 1W the 1D trendline is drawn at", xs, "left edge", left)
    set_tf(page, "1D")
    shown = hook(page, "h.shown()")
    assert everywhere["id"] in shown and only["id"] in shown, "1D lost a drawing"
    return "all-timeframe drawing kept its points; a 1D-only drawing hid on 1W and came back"


@case("E7")
def e7_lock_eraser_delete_hide(page):
    clear(page)
    d = fresh(page, "trendline", 2)
    x, y = mid_page(page, d)
    page.mouse.click(x, y); settle(page, 300)
    page.get_by_role("group", name="Selected drawing").get_by_label("Lock").check(); settle(page, 500)
    page.mouse.move(x, y); page.mouse.down(); page.mouse.move(x + 60, y, steps=5); page.mouse.up(); settle(page, 500)
    assert current(page, d["id"])["points"] == d["points"], "a locked drawing moved"
    page.get_by_label("Pointer: more").click(); page.get_by_role("menuitem", name="Eraser").click(); settle(page, 200)
    page.mouse.click(x, y); settle(page, 500)
    assert any(z["id"] == d["id"] for z in drawings(page)), "the eraser removed a locked drawing"
    e = fresh(page, "trendline", 2)                                          # the eraser stays on: it removes an unlocked one
    ex, ey = mid_page(page, e)
    page.mouse.click(ex, ey); settle(page, 600)
    assert all(z["id"] != e["id"] for z in drawings(page)), "the eraser did not remove an unlocked drawing"
    page.get_by_label("Pointer: more").click(); page.get_by_role("menuitem", name="Cross").click(); settle(page, 200)
    f = fresh(page, "trendline", 2)
    fx, fy = mid_page(page, f)
    page.mouse.click(fx, fy); settle(page, 300); page.keyboard.press("Delete"); settle(page, 600)
    assert all(z["id"] != f["id"] for z in drawings(page)), "Delete did not remove the selected drawing"
    g = fresh(page, "trendline", 2)
    gx, gy = mid_page(page, g)
    page.mouse.click(gx, gy); settle(page, 300)
    page.get_by_role("group", name="Selected drawing").get_by_role("button", name="Hide").click(); settle(page, 800)
    page.reload(); page.wait_for_function("() => window.__drawingsTest && window.__drawingsTest.drawings().length > 0", timeout=30000); settle(page, 800)
    assert current(page, g["id"])["style"].get("hidden") is True, "hidden did not survive reload"   # the renderer skips it
    return "lock, eraser, Delete and hide behave"


@case("E8")
def e8_strong_magnet_snaps_to_the_high(page):
    clear(page)
    page.get_by_label("Magnet: more").click(); page.get_by_role("menuitem", name="Strong magnet (always the nearest)").click(); settle(page, 200)
    try:
        c = hook(page, "(() => { const cs = h.candles(); const v = h.visibleTimes(); const inView = cs.filter(k => k.t >= v[0] && k.t <= v[1]); return inView[Math.floor(inView.length / 2)]; })()")
        hx, hy = hook(page, "h.toPage(a[0], a[1])", c["t"], c["h"])
        before = {d["id"] for d in drawings(page)}
        hook(page, "h.setTool('hline')"); settle(page, 100)
        page.mouse.click(hx, hy - 5); settle(page, 200)
        d = wait_saved(page, before)[0]
        assert abs(d["points"][0]["p"] - c["h"]) < 1e-9 and d["points"][0]["t"] == c["t"], (d["points"][0], c)
    finally:
        page.get_by_label("Magnet: more").click(); page.get_by_role("menuitem", name="Off").click(); settle(page, 200)
    return f"snapped to the candle's high {c['h']}"


@case("E9")
def e9_replay_hides_later_drawings(page):
    clear(page)
    d = fresh(page, "trendline", 2, [(0.93, 0.45), (0.98, 0.35)])              # at the right edge: after the replay point
    page.get_by_role("button", name="Replay", exact=True).click(); settle(page, 1200)
    shown = hook(page, "h.shown()")
    later = min(p["t"] for p in d["points"]) > hook(page, "(() => { const c = h.candles(); return c[c.length - 1].t; })()")
    assert d["id"] not in shown or later, "a drawing after the replay point is shown"
    page.keyboard.press("Escape")
    exit_btn = page.get_by_role("button", name="Exit replay")
    if exit_btn.count():
        exit_btn.first.click()
    settle(page, 800)
    return "hidden during replay"


@case("E10")
def e10_two_hundred_drawings_baseline(page, token_cookie):
    clear(page)
    stock = hook(page, "h.drawings()[0] ? h.drawings()[0].stock_id : null") or f"NSE:{SYMBOL}"
    times = hook(page, "h.candles().map(c => c.t)")
    body = []
    for i in range(200):
        a, b = times[-150 + (i % 100)], times[-140 + (i % 100)]
        body.append({"id": f"e2e-perf-{i}", "stock_id": stock, "tf_scope": "all", "kind": "trendline", "points": [{"t": a, "p": 100 + i}, {"t": b, "p": 120 + i}],
                     "style": {"color": "#2962ff", "width": 1.5}, "text": None, "locked": False, "version": 0})
    for d in body:
        r = page.request.put(f"http://localhost:{UI}/api/technical/chart/drawings", data=json.dumps(d), headers={"Content-Type": "application/json", "Origin": f"http://localhost:{UI}"})
        assert r.ok, r.status
    page.reload(); page.wait_for_function("() => window.__drawingsTest && window.__drawingsTest.drawings().length >= 200", timeout=30000); settle(page, 1000)
    x, y = frac(page, 0.5, 0.5)
    ms = page.evaluate("""async ([x, y]) => {
        const times = []; let last = performance.now(); let n = 0;
        await new Promise(res => { const f = (t) => { times.push(t - last); last = t; if (++n < 90) requestAnimationFrame(f); else res(); }; requestAnimationFrame(f); });
        return times; }""", [x, y])
    page.mouse.move(x, y); page.mouse.down()
    frames = page.evaluate("""async () => { const out = []; let last = performance.now();
        await new Promise(res => { let n = 0; const f = (t) => { out.push(t - last); last = t; if (++n < 60) requestAnimationFrame(f); else res(); }; requestAnimationFrame(f); }); return out; }""")
    for i in range(30):
        page.mouse.move(x - 6 * i, y)
    page.mouse.up()
    idle = sorted(ms)[len(ms) // 2]
    busy = sorted(frames)[len(frames) // 2]
    report["perf_200"] = {"median_frame_ms_idle": round(idle, 1), "median_frame_ms_panning": round(busy, 1)}
    return f"200 drawings: median frame {round(busy, 1)} ms while panning (baseline, not a gate)"


@case("E11")
def e11_settings_dialog(page):
    """D2: double-click opens the settings; Ok saves (and survives a reload); Cancel discards; coordinates can be typed."""
    clear(page)
    d = fresh(page, "trendline", 2)
    assert d["style"]["color"].lower() == "#2962ff", f"new drawing colour {d['style']['color']}"
    x, y = mid_page(page, d)
    page.mouse.dblclick(x, y); settle(page, 400)
    dlg = page.get_by_role("dialog", name="Trendline settings")
    assert dlg.count() == 1, "double-click did not open the settings"
    dlg.get_by_label("Line style").select_option("dotted")
    dlg.get_by_label("Extend right").check()
    dlg.get_by_label("Middle point").check()
    dlg.get_by_label("Price labels on the price axis").check()
    dlg.get_by_label("Right end").select_option("arrow")
    page.screenshot(path=str(OUT / "E11_dialog_style.png"))
    dlg.get_by_role("tab", name="text").click(); dlg.get_by_label("Text", exact=True).fill("Breakout")
    dlg.get_by_role("button", name="Ok").click(); settle(page, 800)
    page.screenshot(path=str(OUT / "E11_applied.png"))
    page.reload(); page.wait_for_function("() => window.__drawingsTest && window.__drawingsTest.drawings().length > 0", timeout=30000); settle(page, 800)
    after = current(page, d["id"])
    st = after["style"]
    assert st.get("lineStyle") == "dotted" and st.get("extendRight") is True and st.get("middlePoint") is True, st
    text = page.evaluate("(id) => window.__drawingsTest.drawings().find(d => d.id === id).text", d["id"])
    assert text == "Breakout", text
    # Cancel puts it back
    x, y = mid_page(page, after)
    page.mouse.dblclick(x, y); settle(page, 400)
    dlg = page.get_by_role("dialog", name="Trendline settings")
    dlg.get_by_label("Line style").select_option("dashed"); dlg.get_by_role("button", name="Cancel").click(); settle(page, 600)
    assert current(page, d["id"])["style"].get("lineStyle") == "dotted", "Cancel did not discard"
    # coordinates: type a new price for point 1
    page.mouse.dblclick(x, y); settle(page, 400)
    dlg = page.get_by_role("dialog", name="Trendline settings")
    dlg.get_by_role("tab", name="coordinates").click()
    want = round(after["points"][0]["p"] + 25.5, 2)
    dlg.get_by_label("Point 1 price").fill(str(want)); dlg.get_by_role("button", name="Ok").click(); settle(page, 800)
    got = current(page, d["id"])["points"][0]["p"]
    assert abs(got - want) < 1e-6, (got, want)
    # the floating toolbar's Settings opens it too
    page.mouse.click(x, y + 0.0); settle(page, 300)
    tb = page.get_by_role("toolbar", name="Trendline toolbar")
    if tb.count():
        tb.get_by_role("button", name="Settings").click(); settle(page, 300)
        assert page.get_by_role("dialog", name="Trendline settings").count() == 1, "toolbar Settings did not open the dialog"
        page.keyboard.press("Escape"); settle(page, 300)
    return "double-click opens; Ok saves and survives reload; Cancel discards; coordinates typed"


@case("E12")
def e12_d3_interactions(page):
    """D3: a polyline closes on its first point and finishes open otherwise; Esc finishes a path; picking a tool while
    a drawing is selected doesn't let its toolbar take the new clicks (F6)."""
    clear(page)
    before = {d["id"] for d in drawings(page)}
    press_escape(page); hook(page, "h.setTool('polyline')"); settle(page, 120)
    for fx, fy in [(0.30, 0.55), (0.42, 0.35), (0.55, 0.50)]:
        x, y = frac(page, fx, fy); page.mouse.click(x, y); settle(page, 80)
    x, y = frac(page, 0.30, 0.55); page.mouse.click(x, y); settle(page, 300)
    closed = wait_saved(page, before)[0]
    assert closed["style"].get("closed") is True and len(closed["points"]) == 3, closed
    before = {d["id"] for d in drawings(page)}
    press_escape(page); hook(page, "h.setTool('path')"); settle(page, 120)
    for fx, fy in [(0.62, 0.30), (0.70, 0.45), (0.78, 0.25)]:
        x, y = frac(page, fx, fy); page.mouse.click(x, y); settle(page, 80)
    page.keyboard.press("Escape"); settle(page, 300)
    path = wait_saved(page, before)[0]
    assert path["kind"] == "path" and len(path["points"]) == 3, path
    # F6: select the polyline (its toolbar opens), then draw a trendline whose clicks land where that toolbar sits
    pts = closed["points"]
    sx, sy = hook(page, "h.toPage(a[0], a[1])", pts[0]["t"], pts[0]["p"])
    page.mouse.click(sx + 1, sy); settle(page, 300)
    tb = page.get_by_role("toolbar", name="Polyline toolbar")
    box = tb.bounding_box() if tb.count() else None
    before = {d["id"] for d in drawings(page)}
    hook(page, "h.setTool('trendline')"); settle(page, 200)                # no Esc first: the toolbar must close itself
    assert page.get_by_role("toolbar", name="Polyline toolbar").count() == 0, "the toolbar stayed open after picking a tool"
    tx, ty = (box["x"] + box["width"] / 2, box["y"] + box["height"] / 2) if box else frac(page, 0.5, 0.5)
    page.mouse.click(tx, ty); settle(page, 80)
    x, y = frac(page, 0.9, 0.3); page.mouse.click(x, y); settle(page, 300)
    t = wait_saved(page, before)[0]
    assert t["kind"] == "trendline" and len(t["points"]) == 2
    return "polyline closes on its first point; Esc finishes a path; toolbar closes when a tool is picked"


@case("E13")
def e13_line_parity(page):
    """D4: stats chosen in the dialog persist; a vertical line runs through the lower panes and follows a scroll;
    Shift keeps a line level; a typed trend angle is the angle on screen."""
    clear(page)
    d = fresh(page, "trendline", 2)
    x, y = mid_page(page, d)
    page.mouse.dblclick(x, y); settle(page, 400)
    dlg = page.get_by_role("dialog", name="Trendline settings")
    dlg.get_by_label("Price range").check(); dlg.get_by_label("Bars range").check()
    dlg.get_by_label("Always show stats (otherwise only when selected)").check()
    dlg.get_by_role("button", name="Ok").click(); settle(page, 800)
    page.reload(); page.wait_for_function("() => window.__drawingsTest && window.__drawingsTest.drawings().length > 0", timeout=30000); settle(page, 800)
    st = current(page, d["id"])["style"]
    assert st.get("stats", {}).get("priceRange") and st.get("stats", {}).get("bars") and st.get("alwaysStats") is True, st
    # vertical line through the lower panes
    v = fresh(page, "vline", 1, [(0.6, 0.5)])
    page.wait_for_timeout(700)
    lines = page.locator("[data-pane-vline]")
    assert lines.count() >= 1, "no vertical line in the lower panes"
    x0 = lines.first.bounding_box()["x"]
    page.screenshot(path=str(OUT / "E13_vline_stats.png"))
    cx, cy = frac(page, 0.5, 0.5)
    page.mouse.move(cx, cy); page.mouse.down(); page.mouse.move(cx - 150, cy, steps=6); page.mouse.up(); page.wait_for_timeout(800)
    bb = lines.first.bounding_box()
    vx = hook(page, "h.toPage(a[0], a[1])", v["points"][0]["t"], v["points"][0]["p"])[0]   # where the price pane draws it
    assert x0 - bb["x"] > 20 and abs(bb["x"] + bb["width"] / 2 - vx) < 2.5, ("the pane line didn't follow the scroll", x0, bb, vx)
    # Shift keeps a nearly level line level
    before = {q["id"] for q in drawings(page)}
    press_escape(page); hook(page, "h.setTool('trendline')"); settle(page, 120)
    ax, ay = frac(page, 0.35, 0.6); page.mouse.click(ax, ay); settle(page, 80)
    page.keyboard.down("Shift"); bx, by = frac(page, 0.7, 0.62); page.mouse.move(bx, by); page.mouse.click(bx, by); page.keyboard.up("Shift"); settle(page, 300)
    lv = wait_saved(page, before)[0]
    assert abs(lv["points"][0]["p"] - lv["points"][1]["p"]) < 1e-6, lv["points"]
    # trend angle typed in degrees (on a clear chart: the level line above would take the double-click)
    clear(page)
    ta = fresh(page, "trend_angle", 2, [(0.3, 0.7), (0.5, 0.5)])
    tx, ty = mid_page(page, ta)
    page.mouse.dblclick(tx, ty); settle(page, 400)
    dlg = page.get_by_role("dialog", name="Trend angle settings")
    dlg.get_by_role("tab", name="coordinates").click(); dlg.get_by_label("Angle").fill("30"); dlg.get_by_role("button", name="Ok").click(); settle(page, 800)
    t2 = current(page, ta["id"])
    a = hook(page, "h.toPage(a[0], a[1])", t2["points"][0]["t"], t2["points"][0]["p"]); b = hook(page, "h.toPage(a[0], a[1])", t2["points"][1]["t"], t2["points"][1]["p"])
    import math
    ang = math.degrees(math.atan2(-(b[1] - a[1]), b[0] - a[0]))
    assert abs(ang - 30) < 0.6, ang
    return f"stats persist; pane line follows the scroll; Shift level; typed angle {ang:.1f}°"


@case("E14")
def e14_level_editor(page):
    """D5: a new Fib retracement starts with TradingView's levels; a level turned on, one added, background and
    reverse set in the Levels tab survive a reload; a pitchfork's style switches variant."""
    clear(page)
    d = fresh(page, "fib_retracement", 2, [(0.3, 0.7), (0.6, 0.3)])
    lv = d["style"].get("levels") or []
    assert len(lv) == 24 and [x["v"] for x in lv if x["on"]] == [0, 0.382, 0.5, 0.618, 1], [x["v"] for x in lv if x["on"]]
    assert d.get("text") in (None, ""), d.get("text")
    x, y = mid_page(page, d)
    page.mouse.dblclick(x, y); settle(page, 400)
    dlg = page.get_by_role("dialog", name="Fib retracement settings")
    assert dlg.count() == 1, "double-click did not open the settings"
    dlg.get_by_role("tab", name="levels").click()
    dlg.get_by_label("Level 2 on").check()                                  # 0.236
    dlg.get_by_role("button", name="+ Add level").click()
    dlg.get_by_label("Level 25 value").fill("5.5")
    dlg.get_by_label("Level background", exact=True).check()
    dlg.get_by_label("Reverse", exact=True).check()
    page.screenshot(path=str(OUT / "E14_levels_tab.png"))
    dlg.get_by_role("button", name="Ok").click(); settle(page, 800)
    page.screenshot(path=str(OUT / "E14_applied.png"))
    page.reload(); page.wait_for_function("() => window.__drawingsTest && window.__drawingsTest.drawings().length > 0", timeout=30000); settle(page, 800)
    st = current(page, d["id"])["style"]
    on = [x["v"] for x in st["levels"] if x["on"]]
    assert 0.236 in on and 5.5 in on and st.get("fill") is True and st.get("reverse") is True, (on, st.get("fill"), st.get("reverse"))
    # pitchfork variant
    clear(page)
    pf = fresh(page, "pitchfork", 3, [(0.3, 0.6), (0.45, 0.35), (0.55, 0.65)])
    assert [x["v"] for x in pf["style"]["levels"] if x["on"]] == [0.5, 1], pf["style"]["levels"]
    page.screenshot(path=str(OUT / "E14_pitchfork.png"))
    px, py = hook(page, "h.toPage(a[0], a[1])", pf["points"][0]["t"], pf["points"][0]["p"])
    page.mouse.dblclick(px, py); settle(page, 400)
    dlg = page.get_by_role("dialog", name="Pitchfork settings")
    assert dlg.count() == 1, "double-click on the pitchfork did not open the settings"
    dlg.get_by_role("tab", name="levels").click(); dlg.get_by_label("Pitchfork style").select_option("schiff_pitchfork")
    dlg.get_by_role("button", name="Ok").click(); settle(page, 800)
    assert current(page, pf["id"])["kind"] == "schiff_pitchfork", current(page, pf["id"])["kind"]
    return "default levels; on/add/background/reverse persist; pitchfork variant switched"


@case("E15")
def e15_positions_and_regression(page):
    """D7: a long position's account, risk and compact settings survive a reload and its quantity shows in the dialog;
    a regression trend's deviation and Pearson's R switch persist."""
    clear(page)
    d = fresh(page, "long_position", 1, [(0.45, 0.5)])
    assert len(d["points"]) == 3, d["points"]
    ex, ey = hook(page, "h.toPage(a[0], a[1])", d["points"][0]["t"], d["points"][0]["p"])
    page.mouse.dblclick(ex + 2, ey); settle(page, 400)
    dlg = page.get_by_role("dialog", name="Long position settings")
    assert dlg.count() == 1, "double-click on the entry did not open the settings"
    dlg.get_by_label("Account size").fill("100000"); dlg.get_by_label("Risk", exact=True).fill("1")
    qty_text = dlg.get_by_text("Quantity").inner_text()
    dlg.get_by_label("Compact stats").check()
    page.screenshot(path=str(OUT / "E15_position_dialog.png"))
    dlg.get_by_role("button", name="Ok").click(); settle(page, 800)
    page.reload(); page.wait_for_function("() => window.__drawingsTest && window.__drawingsTest.drawings().length > 0", timeout=30000); settle(page, 800)
    st = current(page, d["id"])["style"]
    assert st.get("accountSize") == 100000 and st.get("risk") == 1 and st.get("compact") is True, st
    page.screenshot(path=str(OUT / "E15_position.png"))
    clear(page)
    r = fresh(page, "regression", 2, [(0.25, 0.5), (0.6, 0.5)])
    mid = hook(page, "h.toPage(a[0], a[1])", r["points"][0]["t"], r["points"][0]["p"])
    segs = page.evaluate("(id) => window.__drawingsTest.geom ? window.__drawingsTest.geom(id) : null", r["id"])
    x, y = mid_page(page, r)
    opened = False
    for dy in (0, -30, 30, -60, 60):
        page.mouse.dblclick(x, y + dy); settle(page, 350)
        if page.get_by_role("dialog", name="Regression trend settings").count():
            opened = True; break
    assert opened, ("could not open the regression settings", mid, segs)
    dlg = page.get_by_role("dialog", name="Regression trend settings")
    dlg.get_by_label("Upper deviation", exact=True).fill("1"); dlg.get_by_label("Pearson's R").uncheck()
    dlg.get_by_role("button", name="Ok").click(); settle(page, 800)
    st = current(page, r["id"])["style"]
    assert st.get("upperDev") == 1 and st.get("pearson") is False, st
    page.screenshot(path=str(OUT / "E15_regression.png"))
    return f"position inputs persist ({qty_text.strip()[:60]}); regression deviation and R switch persist"


# ── run ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def main() -> int:
    env = {**os.environ, "PUBLIC_URL": f"http://localhost:{UI}"}
    logs = open(OUT / "backend.log", "w"), open(OUT / "vite.log", "w")
    api = subprocess.Popen([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(HERE)!r}); import e2e_guard; e2e_guard.install(); "
                            f"import uvicorn; uvicorn.run('app.main:app', host='127.0.0.1', port={API}, log_level='warning')"],
                           cwd=BACKEND, env=env, stdout=logs[0], stderr=subprocess.STDOUT)
    ui = subprocess.Popen(["npx", "vite", "--config", "vite.e2e.config.ts", "--mode", "e2e"], cwd=FRONTEND, stdout=logs[1], stderr=subprocess.STDOUT)
    from app.auth.core import COOKIE, start_session
    from app.infrastructure.database.client import get_db
    from app.infrastructure.database.models import AuthSession, AuthUser
    from sqlalchemy import text
    db = get_db()
    user = None
    try:
        wait_http(f"http://127.0.0.1:{API}/api/auth/me"); wait_http(f"http://localhost:{UI}/")
        user = db.query(AuthUser).filter(AuthUser.email == EMAIL).first()
        if user is None:
            db.execute(text("insert into auth_users (email, name, role, status, can_use_ai, must_change_password, signup_method, created_at) "
                            "values (:e, 'E2E drawings', 'admin', 'active', false, false, 'admin', now())"), {"e": EMAIL})
            db.commit()
            user = db.query(AuthUser).filter(AuthUser.email == EMAIL).first()
        db.execute(text("delete from chart_drawings where user_id = :u"), {"u": user.id}); db.commit()
        token = start_session(db, user, "127.0.0.1", "e2e-drawings"); db.commit()

        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch()
            ctx = b.new_context(viewport={"width": 1600, "height": 1000})
            ctx.add_cookies([{"name": COOKIE, "value": token, "domain": "localhost", "path": "/"}])
            ctx.route("**/*", lambda r: r.continue_() if r.request.url.startswith(("http://localhost", "http://127.0.0.1", "data:", "blob:")) else r.abort())
            page = ctx.new_page()
            page.on("pageerror", lambda e: report["errors"].append(f"pageerror: {str(e)[:300]}"))
            page.goto(f"http://localhost:{UI}/?section=technical&tab=chart&symbol={SYMBOL}&tf=1D")
            page.wait_for_function("() => window.__drawingsTest && window.__drawingsTest.candles().length > 50", timeout=60000)
            settle(page, 1500)
            # the registry's kinds and points needed, read from the app itself
            TOOLS_NEED.update(page.evaluate("""async () => { const m = await import('/src/pages/technical/chart/drawings/tools.ts');
                                                  return Object.fromEntries(Object.values(m.TOOLS).map(t => [t.kind, t.need])); }"""))
            e1_place_every_tool(page)
            e2_reload_keeps_every_drawing(page)
            e3_move_whole_then_undo_redo(page)
            e4_drag_one_handle(page)
            e5_zoom_and_pan_keep_drawings_on_their_candles(page)
            e6_timeframe_change(page)
            e7_lock_eraser_delete_hide(page)
            e8_strong_magnet_snaps_to_the_high(page)
            e9_replay_hides_later_drawings(page)
            e10_two_hundred_drawings_baseline(page, token)
            e11_settings_dialog(page)
            e12_d3_interactions(page)
            e13_line_parity(page)
            e14_level_editor(page)
            e15_positions_and_regression(page)
            b.close()
    finally:
        if user is not None:
            db.execute(text("delete from chart_drawings where user_id = :u"), {"u": user.id})
            db.query(AuthSession).filter(AuthSession.user_agent == "e2e-drawings").delete()
            db.commit()
        db.close()
        for proc in (ui, api):
            proc.terminate()
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
    (OUT / "report.json").write_text(json.dumps(report, indent=1))
    ok = all(c["ok"] for c in report["cases"].values())
    print(json.dumps({k: v for k, v in report.items() if k != "placed"}, indent=1))
    return 0 if ok and not report["errors"] else 1


if __name__ == "__main__":
    sys.exit(main())
