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
import re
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
import e2e_drawing_workflow  # noqa: E402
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



def open_panel(page, item: str) -> None:
    """A panel over the right column (Daylight): More ▾, then the panel or research tab by name."""
    page.get_by_role("button", name=re.compile(r"^More(?! (pages|chart))")).first.click()
    page.locator("[role=menu] [role^=menuitem]", has_text=re.compile(rf"^{re.escape(item)}$")).last.click()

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
            want = 4 if kind in ("long_position", "short_position") else 3 if kind == "bars_pattern" else (None if need in (0, -1) else need)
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
    page.mouse.dblclick(mx, my); settle(page, 400)
    dlg = page.get_by_role("dialog", name=re.compile("settings$")); dlg.get_by_role("tab", name="visibility").click()
    dlg.get_by_label("Only 1D").check(); dlg.get_by_role("button", name="Ok").click(); settle(page, 600)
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
    page.get_by_role("toolbar", name="Trendline toolbar").get_by_role("button", name="Lock", exact=True).click(); settle(page, 500)
    page.mouse.move(x, y); page.mouse.down(); page.mouse.move(x + 60, y, steps=5); page.mouse.up(); settle(page, 500)
    assert current(page, d["id"])["points"] == d["points"], "a locked drawing moved"
    page.get_by_role("toolbar", name="Drawing tools").get_by_role("button").first.click(button="right"); page.get_by_role("menuitemcheckbox", name="Eraser").click(); settle(page, 200)
    page.mouse.click(x, y); settle(page, 500)
    assert any(z["id"] == d["id"] for z in drawings(page)), "the eraser removed a locked drawing"
    e = fresh(page, "trendline", 2)                                          # the eraser stays on: it removes an unlocked one
    ex, ey = mid_page(page, e)
    page.mouse.click(ex, ey); settle(page, 600)
    assert all(z["id"] != e["id"] for z in drawings(page)), "the eraser did not remove an unlocked drawing"
    page.get_by_role("toolbar", name="Drawing tools").get_by_role("button").first.click(button="right"); page.get_by_role("menuitemcheckbox", name="Cross").click(); settle(page, 200)
    f = fresh(page, "trendline", 2)
    fx, fy = mid_page(page, f)
    page.mouse.click(fx, fy); settle(page, 300); page.keyboard.press("Delete"); settle(page, 600)
    assert all(z["id"] != f["id"] for z in drawings(page)), "Delete did not remove the selected drawing"
    g = fresh(page, "trendline", 2)
    gx, gy = mid_page(page, g)
    page.mouse.click(gx, gy); settle(page, 300)
    page.get_by_role("toolbar", name="Trendline toolbar").get_by_role("button", name="More").click(); page.get_by_role("menuitem", name="Hide", exact=True).click(); settle(page, 800)
    page.reload(); page.wait_for_function("() => window.__drawingsTest && window.__drawingsTest.drawings().length > 0", timeout=30000); settle(page, 800)
    assert current(page, g["id"])["style"].get("hidden") is True, "hidden did not survive reload"   # the renderer skips it
    return "lock, eraser, Delete and hide behave"


@case("E8")
def e8_strong_magnet_snaps_to_the_high(page):
    clear(page)
    page.get_by_label("Magnet", exact=True).click(button="right"); page.get_by_role("menuitemcheckbox", name="Strong magnet (always the nearest)").click(); settle(page, 200)
    try:
        c = hook(page, "(() => { const cs = h.candles(); const v = h.visibleTimes(); const inView = cs.filter(k => k.t >= v[0] && k.t <= v[1]); return inView[Math.floor(inView.length / 2)]; })()")
        hx, hy = hook(page, "h.toPage(a[0], a[1])", c["t"], c["h"])
        before = {d["id"] for d in drawings(page)}
        hook(page, "h.setTool('hline')"); settle(page, 100)
        page.mouse.click(hx, hy - 5); settle(page, 200)
        d = wait_saved(page, before)[0]
        assert abs(d["points"][0]["p"] - c["h"]) < 1e-9 and d["points"][0]["t"] == c["t"], (d["points"][0], c)
    finally:
        page.get_by_label("Magnet", exact=True).click(button="right"); page.get_by_role("menuitemcheckbox", name="Off").click(); settle(page, 200)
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
    x, y = frac(page, 0.9, 0.3); page.mouse.click(x, y); settle(page, 80)     # once started, the menu before drawing lets clicks through
    page.mouse.click(tx, ty); settle(page, 300)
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
    dlg.get_by_label("Always show stats (otherwise when selected or pointed at)").check()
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
    assert len(d["points"]) == 4, d["points"]
    page.screenshot(path=str(OUT / "E15_position_new.png"))
    # the width handle at the right end of the entry line widens the box
    wx, wy = hook(page, "h.toPage(a[0], a[1])", d["points"][3]["t"], d["points"][3]["p"])
    page.mouse.click(wx, wy); settle(page, 250)
    page.mouse.move(wx, wy); page.mouse.down(); page.mouse.move(wx + 90, wy, steps=6); page.mouse.up(); settle(page, 800)
    d2 = current(page, d["id"])
    assert d2["points"][3]["t"] > d["points"][3]["t"] and d2["points"][1]["t"] == d2["points"][3]["t"] and abs(d2["points"][1]["p"] - d["points"][1]["p"]) < 1e-9, d2["points"]
    d = d2
    ex, ey = hook(page, "h.toPage(a[0], a[1])", d["points"][0]["t"], d["points"][0]["p"])
    page.mouse.dblclick(ex + 2, ey); settle(page, 400)
    dlg = page.get_by_role("dialog", name="Long position settings")
    assert dlg.count() == 1, "double-click on the entry did not open the settings"
    dlg.get_by_label("Account size").fill("100000"); dlg.get_by_label("Risk", exact=True).fill("1")
    qty_text = dlg.get_by_text("Quantity").inner_text()
    page.keyboard.press("Escape"); settle(page, 300)                        # look at the full stats first
    page.screenshot(path=str(OUT / "E15_position_full.png"))
    page.mouse.dblclick(ex + 2, ey); settle(page, 400)
    dlg = page.get_by_role("dialog", name="Long position settings")
    dlg.get_by_label("Account size").fill("100000"); dlg.get_by_label("Risk", exact=True).fill("1")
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



@case("E16")
def e16_gann(page):
    """D6: a new Gann box starts with TradingView's levels; angles and a time level changed in the Levels tab survive a
    reload; a Gann square starts with fans 2x1, 1x1, 1x2 on."""
    clear(page)
    d = fresh(page, "gann_box", 2, [(0.3, 0.7), (0.6, 0.3)])
    st = d["style"]
    assert [x["v"] for x in st["levels"]] == [0, 0.25, 0.382, 0.5, 0.618, 0.75, 1] and st.get("angles") is False, st
    x, y = mid_page(page, d)
    page.mouse.dblclick(x, y); settle(page, 400)
    dlg = page.get_by_role("dialog", name="Gann box settings")
    assert dlg.count() == 1, "double-click did not open the settings"
    dlg.get_by_role("tab", name="levels").click()
    dlg.get_by_label("Angles", exact=True).check()
    dlg.get_by_label("Time levels 2 on").uncheck()
    page.screenshot(path=str(OUT / "E16_gann_dialog.png"))
    dlg.get_by_role("button", name="Ok").click(); settle(page, 800)
    page.reload(); page.wait_for_function("() => window.__drawingsTest && window.__drawingsTest.drawings().length > 0", timeout=30000); settle(page, 800)
    st = current(page, d["id"])["style"]
    assert st.get("angles") is True and st["timeLevels"][1]["on"] is False and st["levels"][1]["on"] is True, st
    page.screenshot(path=str(OUT / "E16_gann_box.png"))
    clear(page)
    sq = fresh(page, "gann_square", 2, [(0.3, 0.75), (0.55, 0.3)])
    assert [f["name"] for f in sq["style"]["fans"] if f["on"]] == ["2x1", "1x1", "1x2"], sq["style"]["fans"]
    page.screenshot(path=str(OUT / "E16_gann_square.png"))
    return "box defaults; angles and a time level persist; square fans default"


@case("E17")
def e17_metric_rows(page):
    """R0 (trade-reference roadmap): the Peers percentile view uses the shared metric rows (definition under each
    ratio, figures in the number face) and the Scores tiles use the number face; in dark and light themes."""
    from app.infrastructure.database.client import get_db
    from sqlalchemy import text
    db = get_db()
    try:
        aid = db.execute(text("select id from fa_analyses where stock_id = 'NSE:INFY' and status = 'COMPLETED' order by created_at desc limit 1")).scalar()
    finally:
        db.close()
    assert aid, "no completed INFY analysis on the bench"
    page.goto(f"http://localhost:{UI}/?analysis={aid}")
    page.get_by_role("button", name="Scores", exact=True).first.click(); settle(page, 1200)
    page.screenshot(path=str(OUT / "E17_scores_dark.png"), full_page=False)
    assert page.locator(".num").count() > 0, "no figures in the number face on Scores"
    page.get_by_role("button", name="Peers", exact=True).first.click(); settle(page, 1200)
    page.get_by_role("button", name="Percentile Rank").click(); settle(page, 600)
    assert page.get_by_text("EBITDA ÷ revenue").count() == 1, "definition line missing under EBITDA Margin"
    page.get_by_text("EBITDA ÷ revenue").scroll_into_view_if_needed(); settle(page, 300)
    page.screenshot(path=str(OUT / "E17_peers_dark.png"))
    page.evaluate("() => document.documentElement.setAttribute('data-theme', 'light')"); settle(page, 500)
    page.screenshot(path=str(OUT / "E17_peers_light.png"))
    page.evaluate("() => document.documentElement.removeAttribute('data-theme')")
    return "Peers percentile rows with definitions; number face on Scores and Peers"


@case("E18")
def e18_research_panel(page):
    """R1: the Research panel opens from the right strip, shows key figures, the 52-week range, the Nifty table and
    every page's reading; switching the chart's stock updates it; an index shows prices only."""
    page.goto(f"http://localhost:{UI}/?section=technical&tab=chart&symbol={SYMBOL}&tf=1D")
    page.wait_for_function("() => window.__drawingsTest && window.__drawingsTest.candles().length > 50", timeout=60000); settle(page, 800)
    open_panel(page, "Snapshot"); settle(page, 1500)
    panel = page.locator("aside[aria-label=Research]")
    assert panel.count() == 1, "the Research panel did not open"
    panel.get_by_text("Against the Nifty 50").wait_for(timeout=20000)
    assert panel.locator(".cv-tile .k").get_by_text("P/E", exact=True).count() == 1 and panel.locator(".cv-tile .k").get_by_text("ROCE", exact=True).count() == 1, "key figure tiles missing"
    assert panel.get_by_text(re.compile("^52-week range")).count() == 1
    panel.get_by_text("Across the app").wait_for(timeout=20000)
    strip = panel.get_by_test_id("factor-strip")                         # R11
    strip.get_by_text("12-1 month momentum").wait_for(timeout=20000)
    assert "/100" in strip.inner_text(), strip.inner_text()
    page.screenshot(path=str(OUT / "E18_research.png"))
    # since the Trading redesign (27 Dec 2026) it opens beside the chart, and the drawer over the page is the other choice
    panel.get_by_role("button", name="Open as a drawer").click(); settle(page, 500)
    page.screenshot(path=str(OUT / "E18_research_wide.png"))
    panel.get_by_role("button", name="Dock in the right column").click(); settle(page, 300)
    assert panel.get_by_role("button", name="Open as a drawer").count() == 1, "docking it again did not work"
    return "panel opens; tiles, 52-week range, Nifty table and the across-the-app reading shown"


@case("E19")
def e19_research_tabs(page):
    """R2: Business, Quality, Financials and Events open inside the Research panel and show their content; opening
    them starts no deep-report build (the research context is read with start=false)."""
    page.goto(f"http://localhost:{UI}/?section=technical&tab=chart&symbol={SYMBOL}&tf=1D")
    page.wait_for_function("() => window.__drawingsTest && window.__drawingsTest.candles().length > 50", timeout=60000); settle(page, 800)
    calls = []
    page.on("request", lambda r: calls.append(r.url) if "research-context" in r.url or "/bie/" in r.url else None)
    open_panel(page, "Snapshot"); settle(page, 1200)
    panel = page.locator("aside[aria-label=Research]")
    panel.get_by_text("Against the Nifty 50").wait_for(timeout=20000)
    seen = {}
    for tab, expect in (("Business", "Segments"), ("Quality", "Framework scores, part by part"), ("Financials", "Income statement"), ("Events", "Latest filings")):
        panel.get_by_role("tab", name=tab).click(); settle(page, 1500)
        panel.get_by_text(expect, exact=False).first.wait_for(timeout=30000)
        seen[tab] = True
        page.screenshot(path=str(OUT / f"E19_{tab.lower()}.png"))
    builds = [u for u in calls if "/build" in u or ("research-context" in u and "start=false" not in u)]
    assert not builds, f"a build or a starting read was requested: {builds}"
    assert any("research-context?start=false" in u for u in calls), calls
    return f"tabs shown: {', '.join(seen)}; research context read with start=false only"


@case("E20")
def e20_industry_quartiles(page):
    """R3: Peers shows the whole-industry block (median, P25–P75, n, percentile, rank) for an IT company; a bank gets
    only the lender ratios; the chart's Quality tab shows the same block."""
    from app.infrastructure.database.client import get_db
    from sqlalchemy import text
    db = get_db()
    try:
        ids = {s: db.execute(text("select id from fa_analyses where stock_id = :s and status = 'COMPLETED' order by created_at desc limit 1"), {"s": s}).scalar()
               for s in ("NSE:INFY", "NSE:HDFCBANK")}
    finally:
        db.close()
    out = []
    for sid, rows_expected in (("NSE:INFY", 8), ("NSE:HDFCBANK", 3)):
        assert ids[sid], f"no completed analysis for {sid} on the bench"
        page.goto(f"http://localhost:{UI}/?analysis={ids[sid]}")
        page.get_by_role("button", name="Peers", exact=True).first.click(); settle(page, 1200)
        block = page.get_by_test_id("industry-stats")
        block.wait_for(timeout=30000)
        block.get_by_text("Rank by the framework's quality score").wait_for(timeout=10000)
        n = block.locator(".metric-def").count() - 1        # one definition per ratio row, plus the footnote
        assert n == rows_expected, (sid, n)
        block.scroll_into_view_if_needed(); settle(page, 300)
        page.screenshot(path=str(OUT / f"E20_{sid.split(':')[1]}.png"))
        out.append(f"{sid.split(':')[1]} {n} rows")
    page.goto(f"http://localhost:{UI}/?section=technical&tab=chart&symbol={SYMBOL}&tf=1D")
    page.wait_for_function("() => window.__drawingsTest && window.__drawingsTest.candles().length > 50", timeout=60000); settle(page, 800)
    open_panel(page, "Snapshot"); settle(page, 1000)
    panel = page.locator("aside[aria-label=Research]")
    panel.get_by_text("Against the Nifty 50").wait_for(timeout=20000)
    panel.get_by_role("tab", name="Quality").click()
    panel.get_by_test_id("industry-stats").wait_for(timeout=30000); settle(page, 500)
    page.screenshot(path=str(OUT / "E20_panel_quality.png"))
    return "; ".join(out) + "; chart Quality tab shows it"


@case("E21")
def e21_valuation_views(page):
    """R4: Scores shows the valuation strip, the reverse DCF and the normalized-profit bridge; so does the chart's
    Quality tab."""
    from app.infrastructure.database.client import get_db
    from sqlalchemy import text
    db = get_db()
    try:
        aid = db.execute(text("select id from fa_analyses where stock_id = 'NSE:TCS' and status = 'COMPLETED' order by created_at desc limit 1")).scalar()
    finally:
        db.close()
    page.goto(f"http://localhost:{UI}/?analysis={aid}")
    page.get_by_role("button", name="Scores", exact=True).first.click(); settle(page, 1200)
    box = page.get_by_test_id("valuation-extras")
    box.wait_for(timeout=30000)
    for t in ("Every method against the price", "What the price implies (reverse DCF)", "Reported → normalized profit"):
        box.get_by_text(t).wait_for(timeout=20000)
    box.get_by_text("Growth today's price needs").wait_for(timeout=20000)
    box.scroll_into_view_if_needed(); settle(page, 400)
    page.screenshot(path=str(OUT / "E21_scores.png"))
    # R6: the own-history bands, P/E then P/B
    bands = box.get_by_test_id("valuation-bands")
    bands.get_by_text("P/E against its own history").wait_for(timeout=20000)
    assert bands.locator(".recharts-line").count() >= 6, "band lines missing"
    bands.scroll_into_view_if_needed(); settle(page, 400)
    page.screenshot(path=str(OUT / "E21_bands_pe.png"))
    bands.get_by_role("button", name="P/B").click(); settle(page, 500)
    bands.get_by_text("P/B against its own history").wait_for(timeout=10000)
    page.screenshot(path=str(OUT / "E21_bands_pb.png"))
    page.goto(f"http://localhost:{UI}/?section=technical&tab=chart&symbol={SYMBOL}&tf=1D")
    page.wait_for_function("() => window.__drawingsTest && window.__drawingsTest.candles().length > 50", timeout=60000); settle(page, 800)
    open_panel(page, "Snapshot"); settle(page, 1000)
    panel = page.locator("aside[aria-label=Research]")
    panel.get_by_text("Against the Nifty 50").wait_for(timeout=20000)
    panel.get_by_role("tab", name="Quality").click()
    panel.get_by_test_id("valuation-extras").wait_for(timeout=30000)
    panel.get_by_test_id("valuation-extras").scroll_into_view_if_needed(); settle(page, 500)
    page.screenshot(path=str(OUT / "E21_panel.png"))
    return "strip, reverse DCF and bridge on Scores and in the panel"


@case("E22")
def e22_capital_quality(page):
    """R5: Overview shows the moat card (TCS 8/8, as the reference page) and the margin position; Cash Flow shows ROIIC,
    capex ÷ depreciation and the profit-versus-cash gap; a bank gets the lender message; the panel's Business tab shows
    the moat."""
    from app.infrastructure.database.client import get_db
    from sqlalchemy import text
    db = get_db()
    try:
        ids = {s: db.execute(text("select id from fa_analyses where stock_id = :s and status = 'COMPLETED' order by created_at desc limit 1"), {"s": s}).scalar()
               for s in ("NSE:TCS", "NSE:HDFCBANK")}
    finally:
        db.close()
    page.goto(f"http://localhost:{UI}/?analysis={ids['NSE:TCS']}")
    page.get_by_role("button", name="Overview", exact=True).first.click(); settle(page, 1000)
    moat = page.get_by_test_id("capital-quality-moat-margin")
    moat.wait_for(timeout=30000)
    moat.get_by_text("8/8 · wide moat evidence").wait_for(timeout=10000)
    moat.get_by_text("Operating margin in its own history").wait_for(timeout=10000)
    moat.scroll_into_view_if_needed(); settle(page, 300)
    page.screenshot(path=str(OUT / "E22_overview.png"))
    page.get_by_role("button", name="Cash Flow", exact=True).first.click(); settle(page, 1200)
    cap = page.get_by_test_id("capital-quality-roiic-capex-gap")
    cap.wait_for(timeout=30000)
    for t in ("Return on incremental capital (rolling 3 years)", "Capex against depreciation", "Profit against cash (5 years)"):
        cap.get_by_text(t).wait_for(timeout=10000)
    cap.scroll_into_view_if_needed(); settle(page, 300)
    page.screenshot(path=str(OUT / "E22_cashflow.png"))
    page.goto(f"http://localhost:{UI}/?analysis={ids['NSE:HDFCBANK']}")
    page.get_by_role("button", name="Overview", exact=True).first.click(); settle(page, 1000)
    page.get_by_text("Not built for a lender").first.wait_for(timeout=30000)
    page.goto(f"http://localhost:{UI}/?section=technical&tab=chart&symbol={SYMBOL}&tf=1D")
    page.wait_for_function("() => window.__drawingsTest && window.__drawingsTest.candles().length > 50", timeout=60000); settle(page, 800)
    open_panel(page, "Snapshot"); settle(page, 1000)
    panel = page.locator("aside[aria-label=Research]")
    panel.get_by_text("Against the Nifty 50").wait_for(timeout=20000)
    panel.get_by_role("tab", name="Business").click()
    panel.get_by_test_id("capital-quality-moat-margin").wait_for(timeout=30000); settle(page, 500)
    page.screenshot(path=str(OUT / "E22_panel_business.png"))
    return "TCS moat 8/8; capital tables on Cash Flow; bank gets the lender message; panel Business shows the moat"


@case("E23")
def e23_results_moves(page):
    """R7: Full Analysis ▸ Calendar and the chart's Events tab show the moves on past results days. The bench
    backend blocks outside calls, so TCS's NSE results list must already be cached (a bench run of
    reaction.broadcasts('TCS') does that; it is cached for 7 days)."""
    from app.infrastructure.redis.client import cache_get_json
    assert cache_get_json("results:broadcasts:v1:TCS") is not None, "TCS's results list is not cached on the bench; read it once first"
    from app.infrastructure.database.client import get_db
    from sqlalchemy import text
    db = get_db()
    try:
        aid = db.execute(text("select id from fa_analyses where stock_id = 'NSE:TCS' and status = 'COMPLETED' order by created_at desc limit 1")).scalar()
    finally:
        db.close()
    page.goto(f"http://localhost:{UI}/?analysis={aid}")
    page.get_by_role("button", name="Calendar", exact=True).first.click(); settle(page, 1000)
    box = page.get_by_test_id("results-moves")
    box.wait_for(timeout=30000)
    box.get_by_text("Typical move against the Nifty").wait_for(timeout=10000)
    assert box.locator("tbody tr").count() == 12, box.locator("tbody tr").count()
    page.screenshot(path=str(OUT / "E23_calendar.png"))
    page.goto(f"http://localhost:{UI}/?section=technical&tab=chart&symbol={SYMBOL}&tf=1D")
    page.wait_for_function("() => window.__drawingsTest && window.__drawingsTest.candles().length > 50", timeout=60000); settle(page, 800)
    open_panel(page, "Snapshot"); settle(page, 1000)
    panel = page.locator("aside[aria-label=Research]")
    panel.get_by_text("Against the Nifty 50").wait_for(timeout=20000)
    panel.get_by_role("tab", name="Events").click()
    panel.get_by_test_id("results-moves").get_by_text("Typical move against the Nifty").wait_for(timeout=30000); settle(page, 400)
    page.screenshot(path=str(OUT / "E23_panel_events.png"))
    return "12 results with relative moves on Calendar and in the panel's Events tab"


@case("E24")
def e24_watch_groups(page):
    """R8: the Watchlist panel's groups. Nifty 50 members (50 rows, quotes filled), a filter, a click opens the stock in
    the chart; the indices group lists the indices; back to My lists. Read-only groups have no add, flag or remove."""
    page.goto(f"http://localhost:{UI}/?section=technical&tab=chart&symbol={SYMBOL}&tf=1D")
    page.wait_for_function("() => window.__drawingsTest && window.__drawingsTest.candles().length > 50", timeout=60000); settle(page, 800)
    open_panel(page, "Watchlist"); settle(page, 800)
    panel = page.get_by_role("complementary", name="Watchlist")
    pick = panel.get_by_label("Watchlist group")
    pick.select_option("index:nifty-50"); settle(page, 1500)
    rows = panel.get_by_role("table", name="Group rows").locator("tbody tr")
    rows.first.wait_for(timeout=20000)
    assert rows.count() == 50, rows.count()
    page.wait_for_function("() => [...document.querySelectorAll('[aria-label=\"Group rows\"] tbody tr td:nth-child(2)')].some(td => td.textContent.trim() !== '—')", timeout=20000)
    assert panel.get_by_label(re.compile("^Flag ")).count() == 0 and panel.get_by_label(re.compile("^Remove ")).count() == 0
    panel.get_by_label("Filter symbols").fill("INFY"); settle(page, 300)
    assert rows.count() == 1
    page.screenshot(path=str(OUT / "E24_nifty50.png"))
    rows.first.get_by_role("button").click(); settle(page, 2000)
    page.wait_for_function("() => document.body.innerText.includes('Infosys')", timeout=20000)
    pick.select_option("indices"); settle(page, 1500)
    assert panel.get_by_role("table", name="Group rows").locator("tbody tr").count() > 20
    page.screenshot(path=str(OUT / "E24_indices.png"))
    pick.select_option("mine"); settle(page, 500)
    assert panel.get_by_label("Watchlist", exact=True).count() == 1
    return "Nifty 50 group (50 rows, quotes, filter, open in chart); indices group; back to my lists"


@case("E25")
def e25_plan_panel(page):
    """R9: the Plan panel. Capital ₹1,00,000 at 1% with a 2×ATR stop gives a quantity; "Draw on chart" adds a long
    position carrying the plan's capital and risk; "Save the plan" keeps a private note; no Buy/Sell or order controls."""
    page.goto(f"http://localhost:{UI}/?section=technical&tab=chart&symbol={SYMBOL}&tf=1D")
    page.wait_for_function("() => window.__drawingsTest && window.__drawingsTest.candles().length > 50", timeout=60000); settle(page, 800)
    clear(page)
    open_panel(page, "Plan a trade"); settle(page, 1200)
    panel = page.get_by_role("complementary", name="Plan")
    panel.get_by_label("Entry (₹)").wait_for(timeout=20000)
    page.wait_for_function("() => document.querySelector('[aria-label=\"Entry (₹)\"]').value !== ''", timeout=20000)
    panel.get_by_label("Capital (₹)").fill("100000")
    panel.get_by_role("button", name="1%", exact=True).click()
    panel.get_by_role("button", name="2×ATR").click(); settle(page, 300)
    figures = panel.get_by_role("table", name="Plan figures")
    qty = figures.locator("tr").first.locator("td").nth(1).inner_text()
    assert qty not in ("—", "0"), qty
    panel.get_by_role("button", name="1.5R").click(); settle(page, 300)
    assert figures.locator("tr").nth(4).locator("td").nth(1).inner_text() == "1.50"
    for word in ("Buy", "Sell", "Order", "Place"):
        assert panel.get_by_role("button", name=re.compile(word, re.I)).count() == 0, f"an order-like control: {word}"
    page.screenshot(path=str(OUT / "E25_plan.png"))
    before = {d["id"] for d in drawings(page)}
    panel.get_by_role("button", name="Draw on chart").click()
    d = wait_saved(page, before)[0]
    assert d["kind"] == "long_position" and len(d["points"]) == 4 and d["style"].get("accountSize") == 100000 and d["style"].get("risk") == 1, d
    settle(page, 600)
    page.screenshot(path=str(OUT / "E25_drawn.png"))
    panel.get_by_role("button", name="Save the plan").click()
    panel.get_by_text("Saved as a private note").wait_for(timeout=10000)
    notes = page.evaluate(f"async () => (await (await fetch('/api/technical/chart/notes?symbol={SYMBOL}')).json()).notes")
    plan = [n for n in notes if n["title"].startswith("Plan · long")]
    assert plan and "quantity" in plan[0]["body"], notes
    for n in plan:
        page.evaluate("async (id) => fetch(`/api/technical/chart/notes/${id}`, { method: 'DELETE' })", n["id"])
    return f"quantity {qty}; long position drawn with the plan's capital and risk; plan saved as a note (cleaned up)"


@case("E26")
def e26_your_ratios(page):
    """R10: on Financials, a new ratio (cfo / pat) is checked, saved and shown by fiscal year; a price formula is
    refused; the chart's Research ▸ Financials tab shows the same ratio; the test ratio is deleted at the end."""
    from app.infrastructure.database.client import get_db
    from sqlalchemy import text
    db = get_db()
    try:
        aid = db.execute(text("select id from fa_analyses where stock_id = 'NSE:TCS' and status = 'COMPLETED' order by created_at desc limit 1")).scalar()
    finally:
        db.close()
    page.goto(f"http://localhost:{UI}/?analysis={aid}")
    page.get_by_role("button", name="Financials", exact=True).first.click(); settle(page, 1200)
    box = page.get_by_test_id("your-ratios")
    box.wait_for(timeout=30000)
    box.get_by_role("button", name="New ratio").click()
    box.get_by_label("Ratio name").fill("E2E cash conversion")
    box.get_by_label("Ratio formula").fill("close / pat")
    box.get_by_role("button", name="Check").click()
    box.get_by_text("price series").wait_for(timeout=10000)
    box.get_by_label("Ratio formula").fill("cfo / pat")
    box.get_by_role("button", name="Check").click()
    box.get_by_text("Looks right.").wait_for(timeout=10000)
    box.get_by_role("button", name="Save").click(); settle(page, 1200)
    table = box.get_by_role("table", name="Your ratios by year")
    table.get_by_text("E2E cash conversion").wait_for(timeout=15000)
    cells = table.locator("tbody tr").filter(has_text="E2E cash conversion").locator("td")
    vals = [cells.nth(i).inner_text() for i in range(1, cells.count() - 1)]
    assert any(v not in ("—", "") for v in vals), vals
    box.scroll_into_view_if_needed(); settle(page, 300)
    page.screenshot(path=str(OUT / "E26_financials.png"))
    page.goto(f"http://localhost:{UI}/?section=technical&tab=chart&symbol={SYMBOL}&tf=1D")
    page.wait_for_function("() => window.__drawingsTest && window.__drawingsTest.candles().length > 50", timeout=60000); settle(page, 800)
    open_panel(page, "Snapshot"); settle(page, 1000)
    panel = page.locator("aside[aria-label=Research]")
    panel.get_by_text("Against the Nifty 50").wait_for(timeout=20000)
    panel.get_by_role("tab", name="Financials").click()
    panel.get_by_test_id("your-ratios").get_by_text("E2E cash conversion").wait_for(timeout=20000)
    page.screenshot(path=str(OUT / "E26_panel.png"))
    page.evaluate("async () => fetch('/api/technical/chart/ratios/' + encodeURIComponent('E2E cash conversion'), { method: 'DELETE' })")
    return f"ratio saved and shown ({', '.join(vals[-3:])}); price formula refused; shown in the panel; deleted"


@case("E27")
def e27_score_history(page):
    """R12: the History tab (chart panel) and Scores show the month-by-month replay: score lines, valuation Z lines and
    a Stage strip, with 1Y / 3Y / All."""
    page.goto(f"http://localhost:{UI}/?section=technical&tab=chart&symbol={SYMBOL}&tf=1D")
    page.wait_for_function("() => window.__drawingsTest && window.__drawingsTest.candles().length > 50", timeout=60000); settle(page, 800)
    open_panel(page, "Snapshot"); settle(page, 1000)
    panel = page.locator("aside[aria-label=Research]")
    panel.get_by_text("Against the Nifty 50").wait_for(timeout=20000)
    panel.get_by_role("tab", name="History").click()
    hist = panel.get_by_test_id("score-history")
    hist.wait_for(timeout=40000)
    hist.get_by_role("tab", name="All").click(); settle(page, 400)
    assert hist.get_by_role("tab", name="All").get_attribute("aria-selected") == "true" and hist.locator("svg path, svg polyline").count() >= 5
    hist.get_by_text("Weinstein stage at each month-end").wait_for(timeout=5000)
    page.screenshot(path=str(OUT / "E27_history_panel.png"))
    from app.infrastructure.database.client import get_db
    from sqlalchemy import text
    db = get_db()
    try:
        aid = db.execute(text("select id from fa_analyses where stock_id = 'NSE:TCS' and status = 'COMPLETED' order by created_at desc limit 1")).scalar()
    finally:
        db.close()
    page.goto(f"http://localhost:{UI}/?analysis={aid}")
    page.get_by_role("button", name="Scores", exact=True).first.click(); settle(page, 1200)
    h2 = page.get_by_test_id("score-history")
    h2.wait_for(timeout=40000); h2.scroll_into_view_if_needed(); settle(page, 400)
    page.screenshot(path=str(OUT / "E27_history_scores.png"))
    cells = h2.get_by_label("Stage by month").locator("div"); n3 = cells.count(); h2.get_by_role("button", name="All").click(); settle(page, 400)
    assert cells.count() > n3 >= 30, (n3, cells.count())
    return f"{n3} months on 3Y, {cells.count()} on All; score and valuation lines, Stage strip"


@case("E28")
def e28_results_odds(page):
    """R13: the Events tab (chart panel) and Full Analysis ▸ Calendar show the results-day odds: the stock's fifth against
    the base rate, with the out-of-sample test table (five fifths plus all results days) always visible. Needs the
    bench's results_broadcasts backfill."""
    page.goto(f"http://localhost:{UI}/?section=technical&tab=chart&symbol={SYMBOL}&tf=1D")
    page.wait_for_function("() => window.__drawingsTest && window.__drawingsTest.candles().length > 50", timeout=60000); settle(page, 800)
    open_panel(page, "Snapshot"); settle(page, 1000)
    panel = page.locator("aside[aria-label=Research]")
    panel.get_by_text("Against the Nifty 50").wait_for(timeout=20000)
    panel.get_by_role("tab", name="Events").click()
    box = panel.get_by_test_id("results-odds")
    box.wait_for(timeout=60000)
    table = box.get_by_label("Out-of-sample test")
    assert table.locator("tbody tr").count() == 6, table.locator("tbody tr").count()
    assert box.get_by_text("◂ this stock").count() == 1
    box.get_by_text("for all results days").wait_for(timeout=5000)
    assert not box.get_by_role("button", name=re.compile("buy|sell|order", re.I)).count()
    box.scroll_into_view_if_needed(); settle(page, 400)
    page.screenshot(path=str(OUT / "E28_odds_panel.png"))
    from app.infrastructure.database.client import get_db
    from sqlalchemy import text
    db = get_db()
    try:
        aid = db.execute(text("select id from fa_analyses where stock_id = 'NSE:TCS' and status = 'COMPLETED' order by created_at desc limit 1")).scalar()
    finally:
        db.close()
    page.goto(f"http://localhost:{UI}/?analysis={aid}")
    page.get_by_role("button", name="Calendar", exact=True).first.click(); settle(page, 1000)
    b2 = page.get_by_test_id("results-odds")
    b2.wait_for(timeout=30000); b2.scroll_into_view_if_needed(); settle(page, 400)
    page.screenshot(path=str(OUT / "E28_odds_calendar.png"))
    return "the stock's fifth against the base rate, with the 5-fifth test table, in the panel and on Calendar"

@case("E29")
def e29_daylight_controls(page):
    """The Daylight page (8 Dec 2026): every control of the new frame works, the old header and rail are gone, panels
    slide over the right column and give the cards back, and the layout holds at 1440 x 900."""
    page.set_viewport_size({"width": 1600, "height": 1000})
    page.goto(f"http://localhost:{UI}/?section=technical&tab=chart&symbol={SYMBOL}&tf=1D")
    page.wait_for_function("() => window.__drawingsTest && window.__drawingsTest.candles().length > 50", timeout=60000); settle(page, 1000)
    done = []
    assert page.locator("header").count() == 0, "the app's old header is still on the page"
    assert page.get_by_role("toolbar", name="Panels").count() == 0, "the old right icon rail is still on the page"
    assert page.evaluate("document.documentElement.classList.contains('daylight')")
    # left menu: Markets opens its three pages
    page.get_by_role("button", name="Markets").click()
    assert page.get_by_role("menu", name="Markets").get_by_role("menuitem").count() == 3
    page.keyboard.press("Escape"); done.append("menu")
    # the stock pill's note
    page.locator(".dl-stock").click()
    note = page.get_by_role("dialog", name="About this page")
    note.get_by_text("not buy or sell calls").wait_for(timeout=5000); note.get_by_text("TradingView").wait_for(timeout=5000)
    page.keyboard.press("Escape"); done.append("note")
    # search changes the stock; ⌘K opens quick search
    box = page.get_by_label("Search any stock by name or symbol")
    box.fill("INFY"); page.get_by_role("option").first.wait_for(timeout=10000); page.get_by_role("option").first.click(); settle(page, 1500)
    page.locator(".dl-stock .sub").get_by_text(re.compile("^INFY on NSE")).wait_for(timeout=15000)
    box.fill("TCS"); page.get_by_role("option").first.wait_for(timeout=10000); page.get_by_role("option").first.click(); settle(page, 1500)
    page.locator(".dl-stock .sub").get_by_text(re.compile("^TCS on NSE")).wait_for(timeout=15000); done.append("search")
    page.get_by_role("button", name="Quick search").click(); page.get_by_role("dialog").first.wait_for(timeout=5000); page.keyboard.press("Escape"); settle(page, 300)
    done.append("⌘K")
    # the bell slides notifications over the cards; again closes it and the cards are back
    page.get_by_role("button", name="Notifications").click(); settle(page, 600)
    assert page.locator(".dl-side > *").count() > 0
    page.get_by_role("button", name="Notifications").click(); settle(page, 400)
    assert page.locator(".dl-side > *").count() == 0 and page.get_by_label("Key figures").is_visible(); done.append("bell")
    # a stock tab, and back
    page.get_by_role("tab", name="Technicals").click(); page.get_by_role("button", name="Back to the chart").click(); settle(page, 400); done.append("tabs")
    # More: a hidden stock page, a research tab, a panel
    open_panel(page, "ETFs"); page.get_by_role("tabpanel", name="ETFs").wait_for(timeout=5000); page.get_by_role("button", name="Back to the chart").click()
    open_panel(page, "Events"); page.locator("aside[aria-label=Research]").wait_for(timeout=15000); page.locator("aside[aria-label=Research]").get_by_role("button", name="Close").click()
    open_panel(page, "Timeframes"); settle(page, 600); assert page.locator("aside[aria-label=Research]").count() == 0
    open_panel(page, "Timeframes"); settle(page, 400); assert page.locator(".dl-side > *").count() == 0; done.append("More")
    # timeframe pill, Candles (types, intervals, settings), Indicators, Compare with the sector index offered, Alert
    tfg = page.get_by_role("group", name="Timeframe")
    tfg.get_by_role("button", name="1W", exact=True).click(); settle(page, 1200)
    assert tfg.get_by_role("button", name="1W", exact=True).get_attribute("aria-pressed") == "true"
    tfg.get_by_role("button", name="1D", exact=True).click(); settle(page, 1200)
    page.get_by_label("Chart type, intervals and settings").click()
    page.get_by_role("menuitem", name="Chart settings…").click(); page.get_by_role("dialog").first.wait_for(timeout=5000); page.keyboard.press("Escape"); settle(page, 300)
    page.locator("[data-indicators-button]").click(); settle(page, 500); page.keyboard.press("Escape"); settle(page, 300)
    page.get_by_role("button", name="Compare").click(); dlg = page.get_by_role("dialog", name="Compare symbols"); dlg.wait_for(timeout=5000)
    sector = dlg.get_by_role("button", name=re.compile("sector index"))
    has_sector = sector.count() > 0
    page.keyboard.press("Escape"); settle(page, 300)
    if page.get_by_role("dialog", name="Compare symbols").count(): page.get_by_role("dialog", name="Compare symbols").get_by_role("button", name="Close").click()
    page.get_by_role("button", name="Alert", exact=True).click(); page.get_by_role("dialog").first.wait_for(timeout=5000)
    page.get_by_role("dialog").first.get_by_role("button", name=re.compile("Cancel|Close")).first.click(); settle(page, 300); done.append("toolbar")
    # the drawing bar: right-click and a long press open the menus with every other tool
    bar = page.get_by_role("toolbar", name="Drawing tools")
    bar.get_by_role("button", name="Gann and Fibonacci tools: open the list").click()                  # the arrow on the button
    fly = page.get_by_role("menu", name="Gann and Fibonacci tools"); fly.wait_for(timeout=3000)
    assert fly.get_by_role("menuitemcheckbox", name="Gann box").count() == 1
    page.keyboard.press("Escape"); assert fly.count() == 0
    b = bar.locator(".dl-tool").nth(1).locator(".dl-ic").bounding_box()                               # a long press
    page.mouse.move(b["x"] + 12, b["y"] + 14); page.mouse.down(); page.wait_for_timeout(700); page.mouse.up()
    page.get_by_role("menu", name="Trend line tools").wait_for(timeout=3000); page.keyboard.press("Escape")
    bar.locator(".dl-tool").nth(3).locator(".dl-ic").click(button="right")                            # a right-click
    page.get_by_role("menu", name="Geometric shapes").wait_for(timeout=3000); page.keyboard.press("Escape"); done.append("drawing bar")
    # bottom row: range, go to date, layouts (two charts, back to one), replay, scale toggles
    rg = page.get_by_role("group", name="Date range")
    rg.get_by_role("button", name="6M").click(); settle(page, 1200); assert rg.get_by_role("button", name="6M").get_attribute("aria-pressed") == "true"
    page.get_by_role("button", name="Go to date").click(); page.get_by_label("Date to go to").wait_for(timeout=3000); page.keyboard.press("Escape")
    page.get_by_role("button", name=re.compile("^Layouts")).click(); page.get_by_role("button", name="Two").click(); settle(page, 1500)
    assert page.get_by_label(re.compile(r"^Chart \d$")).count() == 2
    page.get_by_role("button", name="One").click(); settle(page, 1000); page.keyboard.press("Escape")
    page.get_by_role("button", name="Replay", exact=True).click(); page.get_by_role("button", name="Exit replay").click(); settle(page, 500)
    for name in ("%", "Log", "Adjusted"):
        bt = page.get_by_role("toolbar", name="Range and scale").get_by_role("button", name=name, exact=True)
        bt.click(); settle(page, 600); assert bt.get_attribute("aria-pressed") == "true", name
        bt.click(); settle(page, 600)
    page.get_by_role("toolbar", name="Range and scale").get_by_role("button", name="Auto", exact=True).click(); done.append("bottom row")
    # account menu
    page.get_by_role("button", name="Account").click(); page.get_by_role("menuitem", name=re.compile("Sign out")).wait_for(timeout=3000); page.keyboard.press("Escape")
    page.mouse.click(5, 990); done.append("account")
    # the theme switch keeps every box where it was (phase 1: both themes draw the light design)
    boxes = lambda: page.evaluate("['.dl-nav','.dl-top','.dl-tabs','.dl-panel','.dl-right'].map(s => JSON.stringify(document.querySelector(s).getBoundingClientRect()))")
    before = boxes()
    theme = page.locator(".dl-nav .theme")
    theme.click(); settle(page, 400); assert boxes() == before; theme.click(); settle(page, 400); done.append("theme")
    page.screenshot(path=str(OUT / "E29_daylight_1600.png"))
    # 1440 x 900: nothing overlaps, the toolbar fits its panel
    page.set_viewport_size({"width": 1440, "height": 900}); settle(page, 800)
    m = page.evaluate("""() => { const r = (s) => document.querySelector(s).getBoundingClientRect();
      const tb = document.querySelector('.dl-toolbar');
      return { tabsEnd: r('.dl-tabs').right, rightStart: r('.dl-right').left, panelEnd: r('.dl-panel').right,
               toolsEnd: r('.dl-toolbar .right').right, overflow: tb.scrollWidth - tb.clientWidth, searchStart: r('.dl-search').left, priceEnd: r('.dl-price').right }; }""")
    assert m["tabsEnd"] < m["rightStart"] and m["panelEnd"] < m["rightStart"] and m["toolsEnd"] <= m["panelEnd"] and m["overflow"] <= 0 and m["priceEnd"] < m["searchStart"], m
    page.screenshot(path=str(OUT / "E29_daylight_1440.png"))
    page.set_viewport_size({"width": 1600, "height": 1000}); settle(page, 500)
    # last: the left menu leaves the page for another page in the app's Daylight frame
    page.get_by_role("button", name="Score").click(); settle(page, 1200)
    assert page.locator(".dl-app .dl-main").count() == 1 and page.evaluate("document.documentElement.classList.contains('daylight')")
    page.goto(f"http://localhost:{UI}/?section=technical&tab=chart&symbol={SYMBOL}&tf=1D")
    page.wait_for_function("() => window.__drawingsTest && window.__drawingsTest.candles().length > 50", timeout=60000)
    return f"{', '.join(done)} · sector index offered in Compare: {has_sector}"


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
        db.execute(text("delete from chart_drawings where user_id = :u"), {"u": user.id})
        db.execute(text("delete from chart_user_settings where user_id = :u"), {"u": user.id}); db.commit()   # no last look or template from an earlier run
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
            e16_gann(page)
            e17_metric_rows(page)
            e18_research_panel(page)
            e19_research_tabs(page)
            e20_industry_quartiles(page)
            e21_valuation_views(page)
            e22_capital_quality(page)
            e23_results_moves(page)
            e24_watch_groups(page)
            e25_plan_panel(page)
            e26_your_ratios(page)
            e27_score_history(page)
            e28_results_odds(page)
            e29_daylight_controls(page)
            e2e_drawing_workflow.run(page, globals())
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
