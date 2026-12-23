"""Browser tests of the drawing workflow (23 Dec 2026, TradingView reference video): E30–E44. Run by e2e_drawings.py on
the bench only. E30 takes every registered tool through its whole life: draw, select, move, edit a point, restyle, settings,
undo, save, reload, delete, reload."""
from __future__ import annotations

import json
import re
import sys

MOD = "Meta" if sys.platform == "darwin" else "Control"
CHART = "section=technical&tab=chart"


def run(page, g):
    case, hook, drawings, settle, place, fresh, clear, frac = (g[k] for k in ("case", "hook", "drawings", "settle", "place", "fresh", "clear", "frac"))
    press_escape, current, mid_page, wait_saved, open_panel, set_tf = (g[k] for k in ("press_escape", "current", "mid_page", "wait_saved", "open_panel", "set_tf"))
    OUT, UI, SYMBOL, report, TOOLS_NEED = (g[k] for k in ("OUT", "UI", "SYMBOL", "report", "TOOLS_NEED"))
    ready = "() => window.__drawingsTest && window.__drawingsTest.candles().length > 50"

    def go(symbol=SYMBOL, tf="1D"):
        page.goto(f"http://localhost:{UI}/?{CHART}&symbol={symbol}&tf={tf}")
        page.wait_for_function(ready, timeout=60000); settle(page, 900)

    def reload():
        page.reload(); page.wait_for_function(ready, timeout=60000); settle(page, 700)

    def server(symbol=SYMBOL):
        return page.evaluate("async (s) => (await (await fetch(`/api/technical/chart/drawings?symbol=${s}`)).json()).drawings", symbol)

    def bar(label=None):
        return page.get_by_role("toolbar", name=f"{label} toolbar" if label else re.compile(" toolbar$"))

    def rail():
        return page.get_by_role("toolbar", name="Drawing tools")

    def grab(d):
        return hook(page, "h.grab(a[0])", d["id"])

    def select(d):
        at = grab(d); assert at, f"{d['kind']}: nowhere to take hold of it"
        page.mouse.click(*at); settle(page, 200)
        assert hook(page, "h.selected()") == d["id"], f"{d['kind']}: a click on it did not select it"
        return at

    def drag(a, dx, dy):
        page.mouse.move(*a); page.mouse.down(); page.mouse.move(a[0] + dx, a[1] + dy, steps=5); page.mouse.up(); settle(page, 250)

    def swatch(name, i=12):
        """The colour named by a button of the floating menu: opens it, picks the i-th colour, returns it."""
        bar().get_by_role("button", name=name, exact=True).click()
        s = page.locator(".dl-pop .dl-swatch").nth(i); c = s.get_attribute("aria-label"); s.click()
        page.keyboard.press("Escape"); settle(page, 120)
        return c

    def undo():
        page.keyboard.press(f"{MOD}+z"); settle(page, 300)

    def redo():
        page.keyboard.press(f"{MOD}+Shift+z"); settle(page, 300)

    @case("E30")
    def e30(page):
        """Brief, phase 5: every registered tool, one at a time."""
        labels = page.evaluate("async () => { const m = await import('/src/pages/technical/chart/drawings/tools.ts'); return Object.fromEntries(Object.values(m.TOOLS).map(t => [t.kind, t.label])); }")
        table, bad = {}, []
        for kind, need in TOOLS_NEED.items():
            step, row = "clear", {}
            try:
                clear(page)
                step = "draw"; place(page, kind, need); d = wait_saved(page, set())[0]
                assert d["kind"] == kind and len(drawings(page)) == 1
                on = hook(page, "h.pointsOnPage(a[0])", d["id"]); assert on and all(p and p[0] == p[0] for p in on if p), on
                row["draw"] = True
                step = "select"; press_escape(page); at = select(d); assert bar(labels[kind]).count() == 1, "no floating menu"; row["select"] = True
                step = "move"; before = current(page, d["id"])["points"]; drag(at, 45, 28); moved = current(page, d["id"])["points"]
                assert moved != before, "did not move"; row["move"] = True
                step = "edit point"
                if kind in ("anchored_text", "anchored_note"):
                    row["edit"] = "one point: moving is editing"
                else:
                    # a handle on screen that no menu covers: try them until one answers
                    ok = False
                    for i, p in enumerate(hook(page, "h.pointsOnPage(a[0])", d["id"])):
                        box = bar(labels[kind]).bounding_box()
                        if not p or (box and box["x"] - 6 < p[0] < box["x"] + box["width"] + 6 and box["y"] - 6 < p[1] < box["y"] + box["height"] + 6):
                            continue
                        drag(p, -32, 24)
                        if current(page, d["id"])["points"] != moved:
                            ok = True; row["edit"] = i; break
                    assert ok, "no point could be dragged"
                step = "restyle"; b = bar(labels[kind]); style0 = current(page, d["id"])["style"]
                name = next((n for n in ("Line colour", "Colour of every level", "Text colour", "Background colour") if b.get_by_role("button", name=n, exact=True).count()), None)
                if name:
                    swatch(name)
                elif b.get_by_role("button", name="Font size").count():
                    b.get_by_role("button", name="Font size").click(); page.get_by_role("menuitemradio", name="40", exact=True).click(); name = "Font size"; settle(page, 150)
                if name:
                    assert current(page, d["id"])["style"] != style0, f"{name} changed nothing"
                row["restyle"] = name or "nothing to restyle"
                step = "settings"; b.get_by_role("button", name="Settings", exact=True).click(); settle(page, 200)
                dlg = page.get_by_role("dialog", name=f"{labels[kind]} settings", exact=True); assert dlg.count() == 1, "no dialog"
                row["tabs"] = [t.inner_text() for t in dlg.get_by_role("tab").all()]
                for t in dlg.get_by_role("tab").all():
                    t.click()
                dlg.get_by_role("button", name="Rename").click(); dlg.get_by_label("Drawing name").fill(f"QA {kind}"); page.keyboard.press("Enter")
                dlg.get_by_role("button", name="Ok").click(); settle(page, 250)
                assert current(page, d["id"])["style"].get("name") == f"QA {kind}", "the dialog's change was not kept"; row["settings"] = True
                step = "undo"; undo(); assert "name" not in current(page, d["id"])["style"], "undo"; redo(); assert current(page, d["id"])["style"].get("name") == f"QA {kind}", "redo"; row["undo"] = True
                step = "reload"; settle(page, 400); want = current(page, d["id"]); reload(); got = drawings(page)
                assert len(got) == 1 and got[0]["points"] == want["points"] and got[0]["style"] == want["style"], "not the same after a reload"; row["reload"] = True
                step = "delete"; select(d); page.keyboard.press("Delete"); settle(page, 500); assert not drawings(page) and not server(), "still there"
                reload(); assert not drawings(page), "came back"; row["delete"] = True
            except Exception as exc:  # noqa: BLE001 — note it and go on with the next tool
                row["failed"] = f"{step}: {type(exc).__name__}: {str(exc)[:200]}"; bad.append(f"{kind} · {row['failed']}")
                page.screenshot(path=str(OUT / f"E30_{kind}.png"))
                page.keyboard.press("Escape")
            table[kind] = row
        (OUT / "tool_qa.json").write_text(json.dumps(table, indent=1))
        assert not bad, bad
        return f"{len(table)} tools through all steps"

    @case("E31")
    def e31(page):
        """A long brush stroke (more raw points than the server takes) is saved and comes back."""
        go(); clear(page)
        hook(page, "h.setTool('freehand')"); settle(page, 120)
        x, y = frac(page, 0.12, 0.5); page.mouse.move(x, y); page.mouse.down()
        import math
        for i in range(1, 1300):
            page.mouse.move(x + 380 + 380 * math.sin(i / 60 - math.pi / 2), y + 150 * math.sin(i / 23))
        page.mouse.up()
        d = wait_saved(page, set())[0]
        assert 20 < len(d["points"]) <= 400, len(d["points"])
        page.screenshot(path=str(OUT / "E31_brush.png"))
        reload(); assert current(page, d["id"])["points"] == d["points"]
        return f"1,299 pointer moves saved as {len(d['points'])} points and restored"

    @case("E32")
    def e32(page):
        """Last look, the menu before drawing, templates; they survive a reload and "Reset to defaults"."""
        go(); clear(page)
        d = fresh(page, "trendline", 2); select(d)
        red = swatch("Line colour", 10)
        bar().get_by_role("button", name="Line width").click(); page.get_by_role("menuitemradio", name="4px").click()
        bar().get_by_role("button", name="Line style").click(); page.get_by_role("menuitemradio", name="Dashed line").click(); settle(page, 200)
        bar().get_by_role("button", name="Template").click(); page.get_by_role("menuitem", name="Save drawing template as…").click()
        page.get_by_label("Template name").last.fill("Red dash"); page.keyboard.press("Enter"); settle(page, 1200)
        st = current(page, d["id"])["style"]; assert (st["color"], st["width"], st["lineStyle"]) == (red, 4, "dashed"), st
        reload()
        d2 = fresh(page, "trendline", 2, [(0.3, 0.75), (0.6, 0.65)])
        assert (d2["style"]["color"], d2["style"]["width"], d2["style"]["lineStyle"]) == (red, 4, "dashed"), ("last look not remembered", d2["style"])
        r = fresh(page, "ray", 2, [(0.3, 0.85), (0.6, 0.8)]); assert r["style"]["color"] != red, "another tool took the look"
        hook(page, "h.setTool('trendline')"); settle(page, 200)
        pre = page.get_by_role("toolbar", name="Trendline before drawing"); assert pre.count() == 1, "no menu before drawing"
        page.screenshot(path=str(OUT / "E32_before_drawing.png"))
        pre.get_by_role("button", name="Template").click(); page.get_by_role("menuitem", name="Apply default drawing template").click(); settle(page, 150)
        before = {x["id"] for x in drawings(page)}
        for f in ((0.2, 0.3), (0.35, 0.25)):
            page.mouse.click(*frac(page, *f)); settle(page, 80)
        d3 = wait_saved(page, before)[0]; assert d3["style"]["color"] != red and d3["style"].get("lineStyle") in (None, "solid"), d3["style"]
        bar().get_by_role("button", name="Template").click(); page.screenshot(path=str(OUT / "E32_templates.png"))
        page.get_by_role("menuitem", name="Red dash").click(); settle(page, 300)
        assert current(page, d3["id"])["style"]["color"] == red; undo(); assert current(page, d3["id"])["style"]["color"] != red
        page.wait_for_timeout(900)
        page.evaluate("async () => fetch('/api/technical/chart/settings', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ settings: {} }) })")
        reload(); kept = page.evaluate("async () => (await (await fetch('/api/technical/chart/settings')).json()).settings.drawing")
        assert "Red dash" in kept["templates"]["trendline"], kept
        return "style remembered per tool; template saved, applied, undone; menu before drawing; kept after a settings reset"

    @case("E33")
    def e33(page):
        """Clone, copy and paste (also to another stock), the right-click menu and visual order."""
        go(); clear(page)
        d = fresh(page, "rect", 2); select(d)
        page.keyboard.press(f"{MOD}+c"); page.keyboard.press(f"{MOD}+v"); settle(page, 600)
        assert len(drawings(page)) == 2 and len(server()) == 2; undo(); assert len(drawings(page)) == 1
        press_escape(page); at = grab(d); page.mouse.click(*at, button="right"); settle(page, 250)
        menu = page.get_by_role("menu", name="Drawing menu"); assert menu.count() == 1
        page.screenshot(path=str(OUT / "E33_menu.png"))
        menu.get_by_role("menuitem", name="Clone").click(); settle(page, 500)
        ds = drawings(page); assert len(ds) == 2; top = next(x for x in ds if x["id"] != d["id"])
        # the clone lies over the first one: a click where both are takes the one on top, until it is sent back
        a = hook(page, "h.pointsOnPage(a[0])", d["id"]); b = hook(page, "h.pointsOnPage(a[0])", top["id"])
        x, y = (max(a[0][0], b[0][0]) + min(a[1][0], b[1][0])) / 2, (max(min(p[1] for p in a), min(p[1] for p in b)) + min(max(p[1] for p in a), max(p[1] for p in b))) / 2
        press_escape(page); page.mouse.click(x, y); settle(page, 200); assert hook(page, "h.selected()") == top["id"], "not the top one"
        bar().get_by_role("button", name="More").click(); page.get_by_role("menuitem", name="Send to back").click(); settle(page, 400)
        press_escape(page); page.mouse.click(x, y); settle(page, 200); assert hook(page, "h.selected()") == d["id"], "send to back did not reorder"
        page.keyboard.press(f"{MOD}+c")
        go("INFY"); before = {z["id"] for z in drawings(page)}
        page.mouse.click(*frac(page, 0.05, 0.05)); page.keyboard.press(f"{MOD}+v"); n = wait_saved(page, before); assert len(n) == 1
        page.request.delete(f"http://localhost:{UI}/api/technical/chart/drawings/{n[0]['id']}", headers={"Origin": f"http://localhost:{UI}"})
        go(); return "copy, paste, undo, clone, right-click menu, order, paste on another stock"

    @case("E34")
    def e34(page):
        """Object tree: names, several picked, a group locked, hidden, renamed and deleted as one; dragging to reorder."""
        go(); clear(page)
        a = fresh(page, "hline", 1, [(0.5, 0.3)]); b = fresh(page, "trendline", 2, [(0.3, 0.8), (0.6, 0.6)]); c = fresh(page, "rect", 2, [(0.65, 0.5), (0.8, 0.7)])
        open_panel(page, "Object tree"); settle(page, 400)
        tree = page.get_by_role("complementary", name="Object tree"); rows = tree.get_by_label("Drawings").locator("li[draggable]")
        assert [rows.nth(i).inner_text().strip().split("\n")[0] for i in range(3)] == ["Rectangle", "Trendline", "Horizontal line"], rows.all_inner_texts()
        rows.nth(0).drag_to(rows.nth(2)); settle(page, 500)
        order = [rows.nth(i).inner_text().strip().split("\n")[0] for i in range(3)]; assert order == ["Trendline", "Rectangle", "Horizontal line"], order
        rows.nth(0).get_by_role("button").first.click(button="right"); tree.get_by_label("Drawing name").fill("My support"); page.keyboard.press("Enter"); settle(page, 300)
        assert current(page, b["id"])["style"]["name"] == "My support"
        rows.nth(0).get_by_role("button").first.click(); rows.nth(1).get_by_role("button").first.click(modifiers=["Shift"]); settle(page, 200)
        assert page.get_by_text("2 selected").count() == 1
        tree.get_by_role("button", name="Group the selected drawings").click(); settle(page, 500)
        grp = tree.locator("li[aria-label='Group 1']"); assert grp.count() == 1; head = grp.locator("> div")
        head.get_by_role("button", name="Lock", exact=True).click(); settle(page, 400)
        assert [current(page, z["id"])["locked"] for z in (a, b, c)] == [False, True, True]; undo(); assert not current(page, b["id"])["locked"] and not current(page, c["id"])["locked"], "one undo step"
        head.get_by_role("button", name="Hide", exact=True).click(); settle(page, 400); assert current(page, c["id"])["style"]["hidden"] is True and not current(page, a["id"])["style"].get("hidden")
        head.get_by_role("button", name="Show", exact=True).click(); settle(page, 300)
        head.get_by_role("button", name=re.compile("Group 1")).click(button="right"); tree.get_by_label("Group name").fill("Levels"); page.keyboard.press("Enter"); settle(page, 500)
        page.screenshot(path=str(OUT / "E34_tree.png"))
        reload(); assert {current(page, z["id"])["style"].get("groupName") for z in (b, c)} == {"Levels"}
        if not tree.count():
            open_panel(page, "Object tree"); settle(page, 300)
        tree.locator("li[aria-label='Levels'] > div").get_by_role("button", name="Delete").click(); settle(page, 600)
        assert [z["id"] for z in drawings(page)] == [a["id"]] and len(server()) == 1; undo(); settle(page, 500); assert len(server()) == 3, "undo brings the group back"
        open_panel(page, "Object tree"); return "order by drag, names, Shift selection, group lock / hide / rename / delete, one undo step each"

    @case("E35")
    def e35(page):
        """Visibility by interval, through the dialog, on 1D, 1W and 1H."""
        go(); clear(page)
        d = fresh(page, "trendline", 2); at = select(d); page.mouse.dblclick(*at); settle(page, 300)
        dlg = page.get_by_role("dialog", name="Trendline settings"); dlg.get_by_role("tab", name="visibility").click()
        assert dlg.get_by_label("Minutes from").get_attribute("min") == "5", "nothing shorter than five minutes"
        dlg.get_by_label("Weeks", exact=True).uncheck(); dlg.get_by_label("Hours to").fill("2"); page.screenshot(path=str(OUT / "E35_visibility.png"))
        dlg.get_by_role("button", name="Ok").click(); settle(page, 500)
        seen = {}
        for tf in ("1W", "1H", "4H", "1D"):
            go(tf=tf); seen[tf] = d["id"] in hook(page, "h.shown()")
        assert seen == {"1W": False, "1H": True, "4H": False, "1D": True}, seen
        return str(seen)

    @case("E36")
    def e36(page):
        """The ruler measures, leaves nothing behind; zoom in on a box, and zoom out returns to the same view."""
        go(); clear(page)
        page.keyboard.down("Shift"); page.mouse.click(*frac(page, 0.3, 0.6)); page.keyboard.up("Shift")
        page.mouse.move(*frac(page, 0.5, 0.4), steps=5); page.mouse.click(*frac(page, 0.5, 0.4)); settle(page, 200); page.screenshot(path=str(OUT / "E36_ruler.png"))
        page.mouse.move(*frac(page, 0.7, 0.7)); page.mouse.click(*frac(page, 0.7, 0.7)); settle(page, 200)
        assert not drawings(page) and not server(), "the ruler left a drawing"
        rail().get_by_role("button", name="Measure", exact=True).click(); page.mouse.click(*frac(page, 0.3, 0.6)); page.mouse.click(*frac(page, 0.5, 0.4)); settle(page, 150); press_escape(page); assert not drawings(page)
        v0 = hook(page, "h.logical()")
        rail().get_by_role("button", name="Zoom in", exact=True).click(); page.mouse.click(*frac(page, 0.4, 0.3)); page.mouse.move(*frac(page, 0.6, 0.6), steps=4); page.mouse.click(*frac(page, 0.6, 0.6)); settle(page, 500)
        v1 = hook(page, "h.logical()"); assert v1[1] - v1[0] < 0.5 * (v0[1] - v0[0]), (v0, v1)
        rail().get_by_role("button", name="Zoom: open the list").click(); page.get_by_role("menuitemcheckbox", name="Zoom out").click(); settle(page, 500)
        v2 = hook(page, "h.logical()"); assert abs(v2[0] - v0[0]) < 0.5 and abs(v2[1] - v0[1]) < 0.5, (v0, v2)
        return "ruler by Shift and by its button; zoom box and exact way back"

    @case("E37")
    def e37(page):
        """Favourites: starred tools on a bar that can be hidden, moved and used; kept after a reload."""
        go(); clear(page)
        for menu, tool in (("Trend line tools", "Trendline"), ("Gann and Fibonacci tools", "Fib retracement")):
            rail().get_by_role("button", name=f"{menu}: open the list").click(); page.get_by_role("button", name=f"Add {tool} to favourites").click()
            page.screenshot(path=str(OUT / f"E37_{tool[:3]}_menu.png")); page.keyboard.press("Escape")
        settle(page, 1200); reload()
        fav = page.get_by_role("toolbar", name="Favourite tools"); assert fav.get_by_role("button").count() == 2
        b0 = fav.bounding_box(); g0 = fav.locator(".grip").bounding_box(); drag((g0["x"] + 4, g0["y"] + 8), 120, -60); b1 = fav.bounding_box(); assert abs(b1["x"] - b0["x"] - 120) < 3 and abs(b1["y"] - b0["y"] + 60) < 3, (b0, b1)
        fav.get_by_role("button", name="Trendline").click(); before = set()
        for f in ((0.3, 0.3), (0.5, 0.45)):
            page.mouse.click(*frac(page, *f)); settle(page, 80)
        assert wait_saved(page, before)[0]["kind"] == "trendline"; page.screenshot(path=str(OUT / "E37_favourites.png"))
        rail().get_by_role("button", name="Favourites bar").click(); settle(page, 200); assert fav.count() == 0
        rail().get_by_role("button", name="Favourites bar").click(); assert fav.count() == 1
        return "starred, moved, used, hidden, shown, kept"

    @case("E38")
    def e38(page):
        """Text fixed to the window stays while the chart pans and zooms; a text label is edited in place by its dialog."""
        go(); clear(page)
        d = fresh(page, "anchored_text", 1, [(0.3, 0.3)]); p0 = hook(page, "h.pointsOnPage(a[0])", d["id"])[0]
        x, y = frac(page, 0.6, 0.7); page.mouse.move(x, y); page.mouse.wheel(0, -400); drag((x, y), -150, 0); p1 = hook(page, "h.pointsOnPage(a[0])", d["id"])[0]
        assert abs(p0[0] - p1[0]) < 1.5 and abs(p0[1] - p1[1]) < 1.5, (p0, p1)
        at = select(d); drag(at, 100, 60); p2 = hook(page, "h.pointsOnPage(a[0])", d["id"])[0]; assert abs(p2[0] - p1[0] - 100) < 3 and abs(p2[1] - p1[1] - 60) < 3, (p1, p2)
        page.screenshot(path=str(OUT / "E38_pinned.png")); return "does not move with the candles; moves when dragged"

    @case("E39")
    def e39(page):
        """Keyboard and master controls: Esc, Delete, stay in drawing mode, lock all, hide all (hidden cannot be clicked), remove."""
        go(); clear(page)
        hook(page, "h.setTool('trendline')"); page.mouse.click(*frac(page, 0.3, 0.5)); press_escape(page); settle(page, 100); assert not drawings(page), "Esc left a half-made drawing"
        rail().get_by_role("button", name="Stay in drawing mode").click(); hook(page, "h.setTool('hline')"); settle(page, 100)
        for fy in (0.3, 0.5, 0.7):
            page.mouse.click(*frac(page, 0.5, fy)); settle(page, 200)
        assert len(drawings(page)) == 3, "the tool did not stay"; press_escape(page); rail().get_by_role("button", name="Stay in drawing mode").click(); settle(page, 400)
        d = drawings(page)[1]; rail().get_by_role("button", name="Lock all drawings", exact=True).click(); at = select(d); before = current(page, d["id"])["points"]; drag(at, 0, 60)
        assert current(page, d["id"])["points"] == before; page.keyboard.press("Delete"); settle(page, 300); assert len(drawings(page)) == 3, "locked, yet deleted"
        rail().get_by_role("button", name="Lock all drawings", exact=True).click(); press_escape(page)
        rail().get_by_role("button", name="Hide all drawings", exact=True).click(); settle(page, 200); page.mouse.click(*at); settle(page, 150); assert hook(page, "h.selected()") is None, "a hidden drawing was picked"
        rail().get_by_role("button", name="Hide all drawings", exact=True).click(); settle(page, 200)
        rail().get_by_role("button", name="Remove drawings", exact=True).click(); page.get_by_role("menuitemcheckbox", name="Remove 3 drawings").click(); settle(page, 700); assert not server(); undo(); settle(page, 700); assert len(server()) == 3, "one undo restores all"
        return "Esc, stay, lock all, hide all, remove all, undo"

    @case("E40")
    def e40(page):
        """The opacity slider sends many edits: no version clash, one undo step, the last value saved."""
        go(); clear(page); bad = []
        page.on("response", lambda r: bad.append(r.status) if "/chart/drawings" in r.url and r.status >= 400 else None)
        d = fresh(page, "rect", 2); select(d); bar().get_by_role("button", name="Line colour").click()
        s = page.get_by_label("Opacity"); s.focus()
        for _ in range(45):
            page.keyboard.press("ArrowLeft")
        settle(page, 900); page.keyboard.press("Escape"); o = current(page, d["id"])["style"]["opacity"]; assert abs(o - 0.55) < 0.011, o
        assert abs(server()[0]["style"]["opacity"] - o) < 1e-9 and not bad, bad
        page.mouse.click(*frac(page, 0.05, 0.95)); undo(); assert "opacity" not in current(page, d["id"])["style"], "a drag of the slider is one undo step"
        return f"45 edits, opacity {o}, no refused save, one undo step"

    @case("E41")
    def e41(page):
        """Crosshair colour, opacity, width and style from the chart settings, kept after a reload."""
        go()
        def dialog():
            page.get_by_label("Chart type, intervals and settings").click(); page.get_by_role("menuitem", name="Chart settings…").click(); dlg = page.get_by_role("dialog").first
            dlg.get_by_role("tab", name=re.compile("canvas", re.I)).or_(dlg.get_by_role("button", name=re.compile("^canvas", re.I))).first.click(); return dlg
        dlg = dialog(); dlg.get_by_label("Crosshair width").select_option("3"); dlg.get_by_label("Crosshair style").select_option("solid"); dlg.get_by_label("Crosshair opacity").fill("50"); page.screenshot(path=str(OUT / "E41_dialog.png"))
        dlg.get_by_role("button", name="Save").click(); settle(page, 600); reload(); page.mouse.move(*frac(page, 0.5, 0.5)); settle(page, 200); page.screenshot(path=str(OUT / "E41_crosshair.png"))
        cv = page.evaluate("async () => (await (await fetch('/api/technical/chart/settings')).json()).settings.canvas"); assert (cv["crosshairWidth"], cv["crosshairStyle"], cv["crosshairOpacity"]) == (3, "solid", 0.5), cv
        page.evaluate("async () => fetch('/api/technical/chart/settings', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ settings: {} }) })"); return str(cv)

    @case("E42")
    def e42(page):
        """Speed with 300 drawings of mixed kinds, and no listeners left behind by switching tools, stocks and drawings."""
        go(); clear(page); times = hook(page, "h.candles().map(c => c.t)"); px = hook(page, "h.candles().map(c => c.c)"); kinds = ["trendline", "rect", "fib_retracement", "ray", "channel", "text"]
        for i in range(300):
            j = len(times) - 170 + (i * 7) % 150; k = kinds[i % 6]; q = [{"t": times[j], "p": px[j]}, {"t": times[j + 12], "p": px[j + 12] * 1.01}, {"t": times[j], "p": px[j] * 0.99}][: TOOLS_NEED[k]]
            r = page.request.put(f"http://localhost:{UI}/api/technical/chart/drawings", data=json.dumps({"id": f"e2e-mix-{i}", "stock_id": f"NSE:{SYMBOL}", "tf_scope": "all", "kind": k, "points": q, "style": {"color": "#2962ff", "width": 1.5}, "text": "x" if k == "text" else None, "locked": False, "version": 0}),
                                 headers={"Content-Type": "application/json", "Origin": f"http://localhost:{UI}"}); assert r.ok, r.text()
        reload(); assert len(drawings(page)) == 300
        def frames(moves):
            page.evaluate("() => { window.__f = []; let last = performance.now(); const f = (t) => { window.__f.push(t - last); last = t; if (window.__f) window.__raf = requestAnimationFrame(f); }; window.__raf = requestAnimationFrame(f); }")
            moves(); f = sorted(page.evaluate("() => { cancelAnimationFrame(window.__raf); return window.__f; }")); return round(f[len(f) // 2], 1), round(f[int(len(f) * 0.95)], 1)
        a, b = frac(page, 0.2, 0.2), frac(page, 0.8, 0.8)
        out = {"hover": frames(lambda: page.mouse.move(*b, steps=80)), "pan": frames(lambda: (page.mouse.move(*a), page.mouse.down(), page.mouse.move(a[0] + 260, a[1], steps=60), page.mouse.up()))}
        press_escape(page); hook(page, "h.setTool('freehand')"); page.mouse.move(*a); page.mouse.down(); out["brush"] = frames(lambda: page.mouse.move(*b, steps=120)); page.mouse.up(); settle(page, 500)
        cdp = page.context.new_cdp_session(page); cdp.send("Performance.enable")
        def listeners():
            cdp.send("HeapProfiler.collectGarbage"); return next(m["value"] for m in cdp.send("Performance.getMetrics")["metrics"] if m["name"] == "JSEventListeners")
        clear(page); d = fresh(page, "trendline", 2); press_escape(page); n0 = listeners()
        for _ in range(25):
            select(d); hook(page, "h.setTool('rect')"); settle(page, 40); press_escape(page)
        n1 = listeners(); out["listeners"] = (n0, n1); report["perf_300_mixed"] = out
        assert n1 - n0 <= 10, ("listeners pile up", n0, n1); assert out["pan"][0] < 34 and out["hover"][0] < 34 and out["brush"][0] < 34, out
        return str(out)

    @case("E43")
    def e43(page):
        """The menus fit a small window, in both themes; two charts at once: only the active one takes the keyboard."""
        go(); clear(page); d = fresh(page, "rect", 2)
        for theme in ("light", "dark"):
            page.evaluate("(t) => document.documentElement.setAttribute('data-theme', t)", theme)
            for w, h in ((1600, 1000), (1280, 720)):
                page.set_viewport_size({"width": w, "height": h}); settle(page, 500); press_escape(page); select(d); bar().get_by_role("button", name="Line colour").click(); settle(page, 150)
                for sel in (".dl-quick", ".dl-pop", ".dl-draw"):
                    q = page.locator(sel).first.bounding_box(); assert q["x"] >= 0 and q["y"] >= 0 and q["x"] + q["width"] <= w + 1 and q["y"] + q["height"] <= h + 1, (sel, w, h, q)
                page.screenshot(path=str(OUT / f"E43_{theme}_{w}.png")); page.keyboard.press("Escape")
        page.evaluate("() => document.documentElement.removeAttribute('data-theme')"); page.set_viewport_size({"width": 1600, "height": 1000}); settle(page, 400)
        press_escape(page); page.get_by_role("button", name=re.compile("^Layouts")).click(); page.get_by_role("button", name="Two").click(); settle(page, 2000); page.keyboard.press("Escape")
        assert bar().count() <= 1 and page.get_by_role("toolbar", name="Drawing tools").count() == 1; page.screenshot(path=str(OUT / "E43_two.png"))
        page.get_by_role("button", name=re.compile("^Layouts")).click(); page.get_by_role("button", name="One").click(); settle(page, 800); page.keyboard.press("Escape"); return "1600×1000 and 1280×720, light and dark; two charts"

    @case("E44")
    def e44(page):
        """Several drawings picked with ⌘ / Ctrl move together, as one undo step; a plain click leaves one selected; a filled
        shape: click inside selects it, a drag inside an unselected one pans the chart."""
        go(); clear(page)
        a = fresh(page, "trendline", 2, [(0.2, 0.75), (0.4, 0.65)]); b = fresh(page, "rect", 2, [(0.55, 0.6), (0.75, 0.8)]); select(a)
        page.keyboard.down(MOD); page.mouse.click(*grab(b)); page.keyboard.up(MOD); settle(page, 200); assert page.get_by_text("2 selected").count() == 1
        p = {z["id"]: current(page, z["id"])["points"] for z in (a, b)}; at = grab(a); drag(at, 60, -40); q = {z["id"]: current(page, z["id"])["points"] for z in (a, b)}
        d = {i: {(round(n["t"] - o["t"]), round(n["p"] - o["p"], 4)) for n, o in zip(q[i], p[i])} for i in p}
        assert q[a["id"]] != p[a["id"]] and q[b["id"]] != p[b["id"]] and all(abs(x[1] - y[1]) < 0.01 for x in d[a["id"]] for y in d[b["id"]]), d
        settle(page, 500); assert {z["id"]: z["points"] for z in server()} == q; undo(); assert {z["id"]: current(page, z["id"])["points"] for z in (a, b)} == p, "one undo puts both back"
        page.mouse.click(*grab(a)); settle(page, 200); assert page.get_by_text("2 selected").count() == 0 and hook(page, "h.selected()") == a["id"]
        press_escape(page); e = hook(page, "h.pointsOnPage(a[0])", b["id"]); mid = ((e[0][0] + e[1][0]) / 2, (e[0][1] + e[1][1]) / 2); v = hook(page, "h.logical()")
        drag(mid, 50, 0); assert current(page, b["id"])["points"] == p[b["id"]] and hook(page, "h.logical()") != v, "dragging inside an unselected shape should pan"
        drag((mid[0] + 50, mid[1]), -50, 0); page.mouse.click(*mid); settle(page, 200); assert hook(page, "h.selected()") == b["id"]
        drag(mid, 30, 20); assert current(page, b["id"])["points"] != p[b["id"]], "a selected shape is dragged from inside"
        return "together, one undo step; inside of shapes"

    @case("E45")
    def e45(page):
        """Every tool picked from the toolbar's own lists, drawn by hand, and seen: the picture changes when it is drawn, when
        it is restyled, and is the empty chart again once it is deleted. Keeps one picture of each tool."""
        go(); clear(page); folder = OUT / "tools"; folder.mkdir(exist_ok=True)
        menus = {"Trend line tools": ("lines", "channels", "pitchforks"), "Gann and Fibonacci tools": ("fib", "gann"), "Geometric shapes": ("brushes", "arrows", "shapes"), "Annotation tools": ("text", "content"),
                 "Patterns": ("patterns", "elliott", "cycles"), "Prediction and measurement tools": ("forecast", "volume", "measure"), "Icons": ("emoji",)}
        info = page.evaluate("async () => { const m = await import('/src/pages/technical/chart/drawings/tools.ts'); return Object.values(m.TOOLS).map(t => [t.kind, t.label, t.group, t.need]); }")
        x0, y0 = frac(page, 0.02, 0.17); x1, y1 = frac(page, 0.99, 0.97); clip = {"x": x0, "y": y0, "width": x1 - x0, "height": y1 - y0}; bad = []
        def look():
            page.mouse.move(700, 960); settle(page, 160); return page.screenshot(clip=clip)
        def spot(i):
            return frac(page, *g["SPOTS"][i])
        for kind, label, group, need in info:
            try:
                press_escape(page); empty = look()
                rail().get_by_role("button", name=f"{next(m for m, gs in menus.items() if group in gs)}: open the list").click()
                page.locator(".dl-flyout .row").get_by_role("menuitemcheckbox").filter(has=page.get_by_text(label, exact=True)).first.click(); settle(page, 120)
                assert page.get_by_role("toolbar", name=f"{label} before drawing", exact=True).count() == 1, "not picked"
                if need == 0:
                    x, y = spot(0); page.mouse.move(x, y); page.mouse.down()
                    for i in range(1, 12):
                        page.mouse.move(x + 22 * i, y - 60 * (i % 2), steps=3)
                    page.mouse.up()
                else:
                    n = 4 if need == -1 else need
                    for i in range(n):
                        page.mouse.click(*spot(i)) if not (need == -1 and i == 3) else page.mouse.dblclick(*spot(i)); settle(page, 70)
                settle(page, 700); ds = drawings(page); assert len(ds) == 1 and ds[0]["kind"] == kind, [z["kind"] for z in ds]
                d = ds[0]; press_escape(page); drawn = look(); (folder / f"{kind}.png").write_bytes(drawn); assert kind == "image" or drawn != empty, "drawing it changed nothing on screen"
                select(d); b = bar(label); name = next((n for n in ("Line colour", "Colour of every level", "Text colour") if b.get_by_role("button", name=n, exact=True).count())); swatch(name, 13)
                press_escape(page); assert kind in ("image", "emoji") or look() != drawn, f"{name}: no visible change"
                select(d); page.keyboard.press("Backspace"); settle(page, 500); assert not drawings(page) and look() == empty, "something is left on the chart"
            except Exception as exc:  # noqa: BLE001
                bad.append(f"{kind}: {type(exc).__name__}: {str(exc)[:160]}"); page.screenshot(path=str(OUT / f"E45_{kind}.png")); page.keyboard.press("Escape"); page.keyboard.press("Escape"); clear(page)
        assert not bad, bad
        return f"{len(info)} tools picked from the toolbar, seen, restyled, deleted"

    @case("E46")
    def e46(page):
        """Drawings, templates and favourites after changing stock, interval, layout, and logging out and in; another user sees
        and can change none of them."""
        from app.auth.core import COOKIE, start_session
        from app.infrastructure.database.client import get_db
        from app.infrastructure.database.models import AuthSession, AuthUser
        from sqlalchemy import text
        go(); clear(page); d = fresh(page, "trendline", 2); select(d); swatch("Line colour", 14)
        bar().get_by_role("button", name="Lock", exact=True).click(); settle(page, 1200); want = current(page, d["id"]); want.pop("version")
        def same(p2=page):
            z = next((x for x in drawings(p2) if x["id"] == d["id"]), None); assert z, "missing"; z.pop("version"); assert z == want, (z, want)
        go("INFY"); assert d["id"] not in {z["id"] for z in drawings(page)}, "shown on another stock"
        go(tf="1W"); same(); go(); same()
        page.get_by_role("button", name=re.compile("^Layouts")).click(); page.get_by_role("button", name="Two").click(); settle(page, 1500); page.get_by_role("button", name="One").click(); settle(page, 1200); page.keyboard.press("Escape"); same()
        prefs = page.evaluate("async () => (await (await fetch('/api/technical/chart/settings')).json()).settings.drawing"); assert prefs and "trendline" in prefs["last"], prefs
        db = get_db(); other = "e2e-drawings-2@example.invalid"; browser = page.context.browser; made = []
        def enter(user):
            token = start_session(db, user, "127.0.0.1", "e2e-drawings"); db.commit(); c = browser.new_context(viewport={"width": 1600, "height": 1000}); made.append(c)
            c.add_cookies([{"name": COOKIE, "value": token, "domain": "localhost", "path": "/"}]); c.route("**/*", lambda r: r.continue_() if r.request.url.startswith(("http://localhost", "data:", "blob:")) else r.abort())
            q = c.new_page(); q.goto(f"http://localhost:{UI}/?{CHART}&symbol={SYMBOL}&tf=1D"); q.wait_for_function(ready, timeout=60000); settle(q, 900); return q
        try:
            me = db.query(AuthUser).filter(AuthUser.email == g["EMAIL"]).first(); q = enter(me); same(q)               # a new login on a clean browser
            db.execute(text("insert into auth_users (email, name, role, status, can_use_ai, must_change_password, signup_method, created_at) values (:e, 'E2E two', 'user', 'active', false, false, 'admin', now()) on conflict do nothing"), {"e": other}); db.commit()
            two = db.query(AuthUser).filter(AuthUser.email == other).first(); q = enter(two); assert not drawings(q), "another user sees it"
            assert not q.evaluate("async () => (await (await fetch('/api/technical/chart/settings')).json()).settings.drawing"), "another user has its templates"
            h = {"Origin": f"http://localhost:{UI}", "Content-Type": "application/json"}; q.request.delete(f"http://localhost:{UI}/api/technical/chart/drawings/{d['id']}", headers=h)
            r = q.request.put(f"http://localhost:{UI}/api/technical/chart/drawings", data=json.dumps({**want, "stock_id": f"NSE:{SYMBOL}", "text": None, "version": 1, "points": [{"t": 1, "p": 1}, {"t": 2, "p": 2}]}), headers=h)
            reload(); same(); return f"kept over stock, interval, layout and a new login; another user sees nothing, and its delete and change ({r.status}) do nothing"
        finally:
            for c in made:
                c.close()
            two = db.query(AuthUser).filter(AuthUser.email == other).first()
            if two is not None:
                for tb in ("chart_drawings", "chart_user_settings"):
                    db.execute(text(f"delete from {tb} where user_id = :u"), {"u": two.id})
                db.query(AuthSession).filter(AuthSession.user_id == two.id).delete(); db.commit()
                try:
                    db.execute(text("delete from auth_users where id = :u"), {"u": two.id}); db.commit()
                except Exception:  # noqa: BLE001 — bench only: a page may have stored something else for this user
                    db.rollback()
            db.close()

    for f in (e46, e45, e44, e31, e32, e33, e34, e35, e36, e37, e38, e39, e40, e41, e42, e43, e30):
        f(page)
