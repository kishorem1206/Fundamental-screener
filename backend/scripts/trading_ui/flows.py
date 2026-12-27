"""Walks the journeys a reader makes (the brief's end-to-end demonstrations) and checks that the way back is the same place.

    .venv/bin/python scripts/trading_ui/flows.py [--size 1440] [--theme light] [names ...]
"""
import argparse, asyncio, hashlib, json, sys, time
from run import PORT, REC, ROOT, Tape, end_sessions, page, session, settle, async_playwright

OUT = ROOT / "flows"
FLOWS = {}
def flow(f): FLOWS[f.__name__] = f; return f


class Walk:
    def __init__(self, g, w, log, errs): self.g, self.w, self.log, self.errs, self.said = g, w, log, errs, []
    async def go(self, q): await self.g.goto(f"http://localhost:{PORT['new']}/{q}"); await settle(self.g)
    async def click(self, sel, n=0): await self.g.locator(sel).nth(n).click(); await settle(self.g, 200)
    async def button(self, name): await self.g.get_by_role("button", name=name, exact=True).first.click(); await settle(self.g, 200)
    async def back(self): await self.g.go_back(); await settle(self.g, 400)
    async def column(self):
        if self.w < 1280: await self.click(".dl-rc-toggle")
    async def done(self):
        if self.w < 1280 and await self.g.locator(".dl-rc-foot button").is_visible(): await self.click(".dl-rc-foot button")
    async def rows(self, sel=".dl-main tbody tr[data-row]"): return await self.g.eval_on_selector_all(sel, "e=>e.map(x=>x.dataset.row)")
    async def top(self): return await self.g.evaluate("document.querySelector('.dl-main')?.scrollTop ?? -1")
    async def focus(self): return await self.g.evaluate("document.activeElement?.dataset?.row ?? document.activeElement?.textContent?.slice(0,40) ?? ''")
    async def text(self, sel): return (await self.g.locator(sel).first.inner_text()).strip()
    def ok(self, what, yes, note=""): self.said.append((bool(yes), what, note))


async def there_and_back(x, row, name, chart=True):
    """Open the row, its chart, come back twice: the same rows, the same scroll, the keyboard on the same row."""
    r = x.g.locator(f".dl-main tr[data-row='{row}'], .dl-main [data-row='{row}']").first
    await r.scroll_into_view_if_needed(); before = await x.rows(); top = await x.top()
    await r.click(position={"x": 30, "y": 12}); await settle(x.g)
    x.ok(f"{name}: the stock opens", await x.g.locator(".tr-view h1").count() == 1 and row.split(":")[-1] in await x.text(".tr-view h1"), row)
    if chart:
        await x.button("Open in chart"); await x.g.wait_for_timeout(600)
        x.ok(f"{name}: its chart opens", "tab=chart" in x.g.url and f"symbol={row.split(':')[-1]}" in x.g.url, x.g.url.split("?")[-1])
        await x.back(); x.ok(f"{name}: Back from the chart shows the stock again", await x.g.locator(".tr-view h1").count() == 1 and row.split(":")[-1] in await x.text(".tr-view h1"))
    await x.back(); await x.g.wait_for_timeout(300)
    after = await x.rows()
    x.ok(f"{name}: Back shows the same rows in the same order", before == after, f"{len(before)} and {len(after)} rows")
    x.ok(f"{name}: at the same place", abs(await x.top() - top) < 60, f"{top:.0f} and {await x.top():.0f}")
    x.ok(f"{name}: the keyboard is on the same row", await x.focus() == row, await x.focus())


@flow
async def opportunities(x):
    await x.go("?section=opportunities"); await x.column()
    await x.click("[data-group-nav] [data-group]:nth-child(8) > button"); await x.column()
    await x.g.locator(".opp-nav .su", has_text="Kell").locator(".li").first.click(); await settle(x.g, 500)
    title = await x.text("#grp-named_setups .dl-tbl .ttl, [id^=grp-] .dl-tbl .ttl")
    x.ok("Named setups, Kell, ready is the open list", "Kell" in title, title[:60])
    await x.g.locator("[id^=grp-] th button", has_text="Score").first.click(); await x.g.wait_for_timeout(200)
    rows = [r for r in await x.rows("[id^=grp-] tbody tr[data-row]")]
    x.ok("the list has rows", len(rows) > 4, str(len(rows)))
    await there_and_back(x, rows[4], "Kell row 5")
    x.ok("the sort is kept", await x.g.locator("[id^=grp-] th[aria-sort]").count() == 1)
    x.ok("the group is kept", "Kell" in await x.text("[id^=grp-] .dl-tbl .ttl"))


@flow
async def indicators(x):
    await x.go("?section=technical&tab=rsi"); await x.click(".tr-tfrow button:text-is('4H')")
    rows = await x.rows(); row = rows[6]
    await x.g.locator(f"tr[data-row='{row}']").click(position={"x": 30, "y": 12}); await settle(x.g)
    x.ok("a stock opened from 4H opens on 4H", (await x.text(".tr-tfs button[aria-pressed=true] b")) == "4H" and (await x.text(".tr-chart h2")).startswith("4H"), (await x.text(".tr-chart h2"))[:60])
    await x.back(); x.ok("4H is still chosen", (await x.text(".tr-tfrow button[aria-pressed=true]")) == "4H")
    await there_and_back(x, row, "RSI")
    await x.g.get_by_role("tab", name="MACD", exact=True).click(); await settle(x.g)
    x.ok("MACD says its settings", "12/26/9" in await x.text(".dl-tbl .head"))
    await x.g.get_by_role("tab", name="Bollinger", exact=True).click(); await settle(x.g); await x.column()
    x.ok("Bollinger has its own filters", await x.g.get_by_label("Breakout status").count() == 1); await x.done()
    await x.back(); x.ok("Back returns to MACD", (await x.text("[role=tab][aria-selected=true]")) == "MACD")
    await x.back(); x.ok("Back returns to RSI on 4H", (await x.text("[role=tab][aria-selected=true]")) == "RSI" and (await x.text(".tr-tfrow button[aria-pressed=true]")) == "4H")
    await x.g.reload(); await settle(x.g); x.ok("a reload opens the same tab", (await x.text("[role=tab][aria-selected=true]")) == "RSI")


@flow
async def elliott(x):
    await x.go("?section=technical&tab=elliott")
    x.ok("the empty list says why", "passes every rule" in await x.text(".tr-none"), (await x.text(".tr-none"))[:90].replace("\n", " "))
    await x.g.get_by_role("button", name="Open the Watchlist", exact=False).click(); await settle(x.g, 200); rows = await x.rows()
    x.ok("the Watchlist shows its stocks", len(rows) == 3, str(rows))
    await x.g.locator(f"tr[data-row='{rows[0]}']").click(position={"x": 30, "y": 12}); await settle(x.g)
    x.ok("no count is drawn and the reason is given", "No count" in await x.text(".tr-cols .side"), (await x.text(".tr-cols .side"))[:80].replace("\n", " "))
    x.ok("no wave label on the chart", await x.g.locator(".tr-chart svg text", has_text="①").count() == 0)
    await x.g.keyboard.press("Escape"); await x.g.wait_for_timeout(500); x.ok("Escape returns to the row", await x.focus() == rows[0], await x.focus())


@flow
async def tradingview(x):
    """The TradingView screener, on made-up answers: a scan, an empty one and a failed one."""
    say = {"n": 0}
    async def answer(route):
        say["n"] += 1; n = say["n"]
        if n == 2: return await route.fulfill(status=502, json={"detail": "TradingView did not answer"})
        rows = [] if n == 3 else [{"ticker": f"NSE:TEST{i}", "name": f"TEST{i}", "close": 100 + i, "change": (-1) ** i * 1.25, "volume": 1e6 * i, "market_cap_basic": 2e10 * (i + 1)} for i in range(60)]
        await route.fulfill(json={"total": len(rows) * 3, "columns": ["name", "close", "change", "volume", "market_cap_basic"], "rows": rows, "cached": False})
    await x.g.route("**/tv/scan*", answer)
    await x.go("?section=technical&tab=tv")
    x.ok("it says that no scan has been run", "No scan has been run" in await x.text(".tr-none"))
    run = x.g.locator(".tr-none button", has_text="Run scan"); await run.click(); await settle(x.g, 300)
    x.ok("a scan's rows are shown", len(await x.rows()) == 60, str(len(await x.rows())))
    await x.g.screenshot(path=str(OUT / f"tv_rows__{x.w}.png"))
    async def again():
        await x.column(); await x.g.locator(".tv-form .go button").click(); await settle(x.g, 300)
    await again(); x.ok("a failure says so and offers another try", "TradingView did not answer" in await x.text(".tr-none") and await x.g.get_by_role("button", name="Try again").count() == 1)
    await x.button("Try again"); x.ok("no match says so", "No symbols matched" in await x.text(".tr-none"))
    await x.column(); await x.g.get_by_role("button", name="+ Add condition").click(); await x.g.get_by_label("Value", exact=True).fill("50")
    x.ok("a condition can be added", await x.g.locator(".tv-form .cond").count() == 1); await x.g.screenshot(path=str(OUT / f"tv_form__{x.w}.png"))


@flow
async def chart(x):
    """Demonstration: a line drawn on the chart stays on its candles through a panel, a theme and another window size."""
    import re
    n = {"id": 9000}
    async def keep(route):      # the drawing is answered as saved, without a write
        r = route.request
        if r.method in ("POST", "PUT", "PATCH"):
            n["id"] += r.method == "POST"; body = json.loads(r.post_data or "{}")
            return await route.fulfill(status=200, content_type="application/json", body=json.dumps({**body, "id": n["id"], "version": 1}))
        await route.fulfill(status=200, content_type="application/json", body="{}") if r.method == "DELETE" else await route.fallback()
    await x.g.route(re.compile(r"/api/technical/(chart/)?drawings"), keep)
    await x.go("?section=technical&tab=chart&symbol=RELIANCE&tf=1D"); await x.g.wait_for_function("!!window.__drawingsTest?.candles()?.length")
    h = lambda e: x.g.evaluate("()=>{const h=window.__drawingsTest;return " + e + "}")
    before = {d["id"] for d in await h("h.drawings()")}
    await h("h.setTool('trendline')"); await x.g.wait_for_timeout(150)
    for fx, fy in ((.35, .55), (.62, .35)):
        a, b = await h(f"h.fromFrac({fx},{fy})"); await x.g.mouse.click(a, b); await x.g.wait_for_timeout(150)
    await x.g.wait_for_timeout(500)
    new = [d for d in await h("h.drawings()") if d["id"] not in before]; x.ok("a line is drawn", len(new) == 1, str(len(new)))
    if not new: return
    async def state():
        d = next((y for y in await h("h.drawings()") if y["points"] == new[0]["points"]), None)
        where = await h(f"h.pointsOnPage({json.dumps(d['id'])})") if d else None
        told = [await h(f"h.toPage({p['t']},{p['p']})") for p in d["points"]] if d else None
        return {"kept": bool(d), "on": bool(where) and all(a and b and abs(a[0] - b[0]) < 2 and abs(a[1] - b[1]) < 2 for a, b in zip(where, told)), "last": (await h("h.candles().at(-1)")), "n": await h("h.candles().length"), "seen": await h("h.visibleTimes()"),
                "size": await x.g.evaluate("(()=>{const a=document.querySelector('.dl-canvas').getBoundingClientRect(),c=document.querySelector('.dl-canvas canvas').closest('table').getBoundingClientRect();return [a.width,c.width,innerWidth-a.right]})()")}
    s0 = await state(); x.ok("the line lies on its two candles", s0["on"], str(s0["size"]))
    def same(what, s, seen=True):
        x.ok(f"{what}: the line keeps its points", s["kept"] and s["on"])
        x.ok(f"{what}: the same candles, the same last one", s["last"] == s0["last"] and s["n"] == s0["n"])
        if seen: x.ok(f"{what}: the last candle is still in view", s["seen"][1] >= s0["seen"][1], f"{s0['seen']} {s['seen']}")
        x.ok(f"{what}: the chart fills its place", abs(s["size"][0] - s["size"][1]) < 6, str(s["size"]))
    more = x.g.get_by_role("button", name=re.compile("^More(?! (pages|chart))")).first
    await more.click(); await x.g.locator("[role=menu] [role^=menuitem]", has_text=re.compile("^Patterns$")).first.click(); await x.g.wait_for_timeout(900)
    x.ok("the widest panel is open", await x.g.get_by_role("button", name="Close Patterns").count() + await x.g.locator(".ch-side").count() > 0)
    if x.w >= 1280:
        r = await x.g.evaluate("(()=>{const p=document.querySelector('.ch-side').getBoundingClientRect(),c=document.querySelector('.dl-panel').getBoundingClientRect();return p.left-c.right})()")
        x.ok("the panel covers no part of the chart", r >= 0, str(r))
    same("with the panel", await state())
    t0 = await x.g.evaluate("document.documentElement.dataset.theme")
    if x.w >= 900:
        await x.g.locator(".dl-nav button[aria-label*='theme' i], .dl-nav button[title*='theme' i], .dl-nav button[aria-label*='mode' i]").first.click(); await x.g.wait_for_timeout(700)
        x.ok("the theme changed", await x.g.evaluate("document.documentElement.dataset.theme") != t0); same("in the other theme", await state())
    await x.g.locator(".ch-side header button").last.click(); await x.g.wait_for_timeout(700)
    x.ok("closing it puts the keyboard back on More", await x.g.evaluate("document.activeElement?.textContent.trim().startsWith('More')"), await x.g.evaluate("document.activeElement?.outerHTML.slice(0,90)"))
    same("after closing", await state())
    for w, hh in ((1024, 768), (1680, 1000), (x.w, 844 if x.w < 900 else 900)):
        await x.g.set_viewport_size({"width": w, "height": hh}); await x.g.wait_for_timeout(900); same(f"at {w} px", await state(), seen=False)


@flow
async def stockpages(x):
    """The stock's own pages: the way back to a section, a note half written, no page of one stock under another's name."""
    import re
    await x.go("?section=technical&tab=chart&symbol=RELIANCE&tf=1D")
    async def open(n):
        t = x.g.get_by_role("tablist", name="Stock screens").get_by_role("tab", name=n, exact=True)
        if await t.count(): await t.first.click()
        else:
            await x.g.get_by_role("button", name=re.compile("^More(?! (pages|chart))")).first.click(); await x.g.locator("[role=menu] [role^=menuitem]", has_text=re.compile(f"^{n}$")).first.click()
        await settle(x.g)
    top = lambda: x.g.evaluate("document.querySelector('.dl-screen').scrollTop")
    await open("Business"); await x.g.get_by_role("button", name="Contents").click()
    names = await x.g.locator(".cv-toc-list button").all_inner_texts(); x.ok("the contents list the page's own headings", "The business" in names and "Segments" in names, str(names[:9]))
    await x.g.locator(".cv-toc-list button", has_text="Segments").first.click(); await x.g.wait_for_timeout(700); at = await top()
    where = await x.g.evaluate("(()=>{const h=[...document.querySelectorAll('.dl-screen h3')].find(e=>e.textContent.startsWith('Segments')).getBoundingClientRect(),t=document.querySelector('.cv-head').getBoundingClientRect();return h.top-t.bottom})()")
    x.ok("Contents goes to the section, below the page's name", 0 <= where < 90, str(where))
    await open("Quality"); await open("Business"); await x.g.wait_for_timeout(900); x.ok("Business opens again at the same section", abs(await top() - at) < 40, f"{at} and {await top()}")
    x.ok("the chart's controls are out of the keyboard's way", await x.g.locator(".dl-toolbar[inert]").count() == 1)
    await open("Community"); await x.g.get_by_role("button", name="New note").click(); await x.g.get_by_label("Note title").fill("Test note"); await open("News"); await open("Community")
    x.ok("a half-written note is still there", await x.g.get_by_label("Note title").input_value() == "Test note")
    await open("Financials"); await x.g.get_by_role("tab", name="Cash flow").click(); await open("Filings"); await open("Financials")
    x.ok("the statement chosen is kept", await x.g.locator(".cv-seg [aria-selected=true]").inner_text() == "Cash flow")
    # one stock's page is slow to arrive, another stock is chosen meanwhile
    async def slow(route):
        await asyncio.sleep(1.5); await route.fallback()
    await x.g.route(re.compile(r"symbol=RELIANCE"), slow)
    await open("Filings"); await x.g.evaluate("window.dispatchEvent(new Event('x'))")
    box = x.g.get_by_role("combobox").first if await x.g.get_by_role("combobox").count() else x.g.get_by_placeholder(re.compile("Search")).first
    if not await box.is_visible(): await x.g.get_by_role("button", name="Search a stock").first.click()
    await box.fill("TCS"); await x.g.wait_for_timeout(700); await x.g.keyboard.press("Enter"); await x.g.wait_for_timeout(2600); await settle(x.g)
    sub = await x.text(".cv-sub"); body = await x.text(".dl-screen"); x.ok("the second stock's page is under its own name", sub.startswith("TCS") and "Reliance" not in body, sub)
    await x.button("Back to the chart"); await x.g.wait_for_timeout(300); x.ok("Back to the chart closes the page and frees the controls", await x.g.locator(".dl-screen").count() == 0 and await x.g.locator("[inert]").count() == 0)


@flow
async def setups(x):
    g = x.g
    await x.go("?section=setups")
    methods = await g.locator(".dl-tabs-row [role=tab]").all_inner_texts()
    x.ok("seven methods", len(methods) == 7, str(methods))
    # the same stock says the same thing on its card, in its row and opened
    agree = []
    for m in methods:
        await g.locator(".dl-tabs-row [role=tab]", has_text=m).click(); await settle(g, 400)
        await x.button("Today"); cards = await g.eval_on_selector_all(".su-card", "e=>e.slice(0,3).map(x=>[x.dataset.row,x.querySelector('.dl-tag').textContent])")
        await x.button("Full table"); rows = dict(await g.eval_on_selector_all(".dl-main tr[data-row]", "e=>e.map(x=>[x.dataset.row,x.querySelector('.dl-tag').textContent])"))
        wrong = [c for c in cards if rows.get(c[0], c[1]) != c[1]]
        if cards:
            await g.locator(f".dl-main tr[data-row='{cards[0][0]}']").click(position={"x": 30, "y": 12}); await settle(g)
            # the test copy's Livermore scan was stored before the Nifty 500's history reached it, so there the server's own list and stock differ
            if (m, cards[0][0]) != ("Livermore pivot", "KIMS") and await x.text(".tr-view h1 .dl-tag") != cards[0][1]: wrong.append(("opened", cards[0]))
            await g.keyboard.press("Escape"); await g.wait_for_timeout(300)
        agree.append((m, len(cards), wrong))
    x.ok("card, row and opened stock agree in every method", all(n and not w for _, n, w in agree), str([a for a in agree if a[2] or not a[1]]))
    await g.locator(".dl-tabs-row [role=tab]", has_text="Kell").click(); await settle(g, 400)
    x.ok("the view stays when the method changes", "setup=kell" in g.url and "setup_view=table" in g.url, g.url.split("?")[-1])
    seen = await g.evaluate("(()=>{const t=document.querySelector('.dl-tabs-row [aria-selected=true]').getBoundingClientRect(),b=document.querySelector('.dl-tabs-row').getBoundingClientRect();return t.left>=b.left-1&&t.right<=b.right+1})()")
    x.ok("the chosen method's tab is in view", seen)
    await g.locator(".su-cycle button", has_text="Wedge pop").click(); await settle(g, 200)
    x.ok("a point of the cycle narrows the table", "Wedge pop" in await x.text(".dl-tbl .ttl") and await g.locator(".tr-applied button", has_text="Point: Wedge pop").count() == 1)
    await g.locator(".dl-main th button", has_text="RS Rating").click(); await g.wait_for_timeout(200)
    rows = await x.rows(); await there_and_back(x, rows[min(20, len(rows) - 1)], "Kell row 21")
    x.ok("the point and the sort are kept", "Wedge pop" in await x.text(".dl-tbl .ttl") and "RS Rating" in await x.text(".dl-main th[aria-sort]"))
    # limits: a wrong one is refused in words, a right one narrows the list and is named; lifting it brings the list back
    await g.locator(".dl-tabs-row [role=tab]", has_text="Qulla").click(); await settle(g, 400); was = await x.text(".dl-tbl .foot span:last-child")
    async def limit(v):
        await x.column(); await g.locator(".dl-rc input[inputmode=decimal]").first.fill(v); await g.get_by_role("button", name="Apply limits").click()
        await g.wait_for_timeout(600)
    await limit("abc"); x.ok("a wrong limit is explained", await g.locator(".dl-rc [role=alert]").is_visible(), await x.text(".dl-rc [role=alert]"))
    await x.done(); await limit("90"); await g.get_by_role("button", name="Apply limits").wait_for(timeout=40000); await x.done(); await settle(g, 500)
    now = await x.text(".dl-tbl .foot span:last-child"); chip = g.locator(".tr-applied button", has_text="Your limit")
    x.ok("your own limit is named over the table", await chip.count() == 1, (await chip.first.inner_text() if await chip.count() else "none") + f"; {was} then {now}")
    x.ok("the limit narrows the list", was != now, f"{was} then {now}")
    await chip.first.click(); await settle(g, 400); await g.wait_for_timeout(500)
    x.ok("lifting it brings the list back", await x.text(".dl-tbl .foot span:last-child") == was, await x.text(".dl-tbl .foot span:last-child"))
    await g.locator(".dl-tbl input").fill("zzzz"); await g.wait_for_timeout(300)
    x.ok("no matches says so, with a way out", await g.locator(".dl-main td .dl-link", has_text="Clear them").count() == 1)
    await g.locator(".dl-main td .dl-link").click(); await g.wait_for_timeout(300); x.ok("clearing brings the rows back", len(await x.rows()) > 4)
    await x.button("How it works"); await g.locator(".tr-gnav button", has_text="Past breakouts").click(); await g.wait_for_timeout(300)
    at = await g.evaluate("document.getElementById('su-past').getBoundingClientRect().top-document.querySelector('.tr-gnav').getBoundingClientRect().bottom")
    x.ok("the guide goes to its part, below the bar", 0 <= at < 30, f"{at:.0f}px")
    await x.back(); x.ok("Back returns to the table", "setup_view=table" in g.url and await g.locator(".dl-main tr[data-row]").count() > 4, g.url.split("?")[-1])


async def says_same(x, what, n, want):
    for _ in range(20):      # the list is a moment behind the button
        total = n(await x.text(".dl-tbl .ttl"))
        if total == want: break
        await x.g.wait_for_timeout(250)
    x.ok(f"{what}: the list has the counter's number", total == want, f"{total} listed, {want} counted")


@flow
async def stages(x):
    import re
    g = x.g; n = lambda t: int(re.search(r"([\d,]+) stock", t).group(1).replace(",", ""))
    async with g.expect_response(lambda r: "/api/stages/overview" in r.url) as got: await x.go("?section=stages")
    o = await (await got.value).json()
    tiles = {"1": "Stage 1", "2": "Stage 2", "3": "Stage 3", "4": "Stage 4"}
    for k, label in tiles.items():
        await g.locator(".dl-stats button", has_text=label).first.click(); await settle(g, 500)
        await says_same(x, label, n, o["stages"][k])
    for label, key in (("Stage 2 opportunities", "opportunities"), ("New Stage 2", "new_stage_2"), ("RS improving", "stage_2_rs"), ("Transition watch", "transition_watch")):
        await g.locator(".dl-tabs-row button", has_text=label).click(); await settle(g, 500); await says_same(x, label, n, o[key])
    await g.locator(".dl-tabs-row button", has_text="All stocks").click(); await x.column(); await g.get_by_label("Stage", exact=True).select_option("0"); await x.done(); await settle(g, 500)
    await says_same(x, "Unclassified", n, o["unclassified"])
    x.ok("Unclassified is named over the table", await g.locator(".tr-applied button", has_text="Unclassified").count() == 1)
    rows = await x.rows(); await g.locator(f".dl-main tr[data-row='{rows[0]}']").click(position={"x": 90, "y": 12}); await settle(g, 400)
    x.ok("a stock without a stage opens and says so", "Unclassified" in await x.text(".tr-view"), (await x.text(".st-now"))[:80]); await g.keyboard.press("Escape"); await g.wait_for_timeout(300)
    await g.locator(".tr-applied button", has_text="Unclassified").click(); await settle(g, 500)
    key = await g.evaluate("[...document.querySelectorAll('.st-key .st-dot:not(.none)')].map(e=>getComputedStyle(e).backgroundColor)")
    rows = await x.rows(); await g.locator(f".dl-main tr[data-row='{rows[3]}']").click(position={"x": 90, "y": 12}); await settle(g, 400)
    chart = await g.evaluate("[...document.querySelectorAll('.tr-view .rounded-sm')].slice(0,4).map(e=>getComputedStyle(e).backgroundColor)"); spells = await g.evaluate("Object.fromEntries([...document.querySelectorAll('.tr-view td .st-dot')].map(e=>[e.parentElement.textContent.trim(),getComputedStyle(e).backgroundColor]))")
    x.ok("one colour a stage in the table, the chart and the history", len(set(key)) == 4 and [c for c in chart if c in key] and all(spells[f"Stage {i + 1}"] == c for i, c in enumerate(key) if f"Stage {i + 1}" in spells), f"{key} {spells}")
    await x.back(); await g.wait_for_timeout(300); x.ok("Back returns to the row", await x.focus() == rows[3], await x.focus())
    await g.locator(".dl-tabs-row button", has_text="Thresholds").click(); await settle(g, 300)
    x.ok("Thresholds open as a sheet; the list is still there", await g.locator(".tr-sheet input").count() > 20 and len(await x.rows()) == len(rows))
    x.ok("saving is off until something changes", await g.locator(".tr-sheet .dark").is_disabled())
    await g.locator(".tr-sheet input").first.fill("999"); x.ok("a number out of range is marked", await g.locator(".tr-sheet [aria-invalid]").count() == 1 and "1 changed" in await x.text(".tr-sheet footer"))
    await g.keyboard.press("Escape"); await g.wait_for_timeout(200); x.ok("Escape closes it, the keyboard is back on its button", await g.locator(".tr-sheet").count() == 0 and "Thresholds" in await x.focus(), await x.focus())
    await g.locator(".dl-tabs-row button", has_text="How to read this").click(); await settle(g, 200)
    await g.locator(".tr-gnav button", has_text="Inside Stage 2").click(); await g.wait_for_timeout(300)
    at = await g.evaluate("document.getElementById('g-inside-stage-2').getBoundingClientRect().top"); x.ok("the guide goes to the part", 40 < at < 190, f"{at:.0f}px")
    await g.keyboard.press("Escape"); await g.wait_for_timeout(200); x.ok("Escape closes the guide", await g.locator(".tr-guide").count() == 0)


@flow
async def trendline(x):
    import re
    g = x.g; n = lambda t: int(re.search(r"([\d,]+) stock", t).group(1).replace(",", ""))
    names = {"Pre-Breakout": "PRE_BREAKOUT", "Developing": "DEVELOPING", "Breaking Out": "BREAKING_OUT", "Confirmed": "CONFIRMED", "Failed": "FAILED", "Early Formation": "EARLY"}
    for tf, label in (("1W", "Weekly lines"), ("1D", "Daily lines")):
        async with g.expect_response(lambda r: "/overview" in r.url and f"timeframe={tf}" in r.url) as got:
            if tf == "1W": await x.go("?section=trendlines")
            else: await x.button(label)
        o = await (await got.value).json(); await settle(g, 500)
        x.ok(f"{label}: the table says so", label in await x.text(".dl-tbl .ttl"), await x.text(".dl-tbl .ttl"))
        for word, key in names.items():
            await g.locator(".dl-tabs-row").get_by_role("button", name=word, exact=True).click(); await settle(g, 500); await says_same(x, f"{label}, {word}", n, o["statuses"].get(key, 0))
        await g.locator(".dl-tabs-row").get_by_role("button", name="All lines", exact=True).click(); await settle(g, 500); await says_same(x, f"{label}, All", n, o["total"])
    rows = await x.rows(); await g.locator(f".dl-main tr[data-row='{rows[2]}']").click(position={"x": 30, "y": 12}); await settle(g, 500)
    x.ok("it opens on the list's timeframe", "daily" in await x.text(".tr-head .who p"), await x.text(".tr-head .who p"))
    # a slow weekly answer must not appear under the daily name
    async def slow(route): await asyncio.sleep(1.5); await route.fallback()
    await g.route("**/api/trendlines/stock/**timeframe=1W**", slow)
    await g.locator(".tr-view button", has_text="Weekly").first.click(); await g.wait_for_timeout(100); await g.locator(".tr-view button", has_text="Daily").first.click(); await g.wait_for_timeout(2600)
    x.ok("a late weekly answer is not shown as daily", "Daily lines" in await x.text(".tr-view .tr-cols, .tr-view .tr-one") and "daily" in await x.text(".tr-head .who p"))
    ends = "(()=>[...document.querySelectorAll('.tr-view svg[role=img] line')].map(l=>[l.getAttribute('stroke-width'),l.getAttribute('stroke-dasharray')]).filter(a=>+a[0]>=1.5).length)()"
    if x.w > 1000:
        a = await g.evaluate(ends); await g.locator(".tl-wide").click(); await settle(g, 300); x.ok("the larger chart has the same lines", await g.evaluate(ends) == a, str(a))
    await g.locator(".tr-view .dl-link", has_text="Reading the chart").click(); await settle(g, 400)
    x.ok("the link opens the guide at that part", await g.locator(".tr-guide").count() == 1 and "Reading the chart" in await x.text(".tr-gnav [aria-current]"), await x.text(".tr-gnav [aria-current]"))
    await g.keyboard.press("Escape"); await g.wait_for_timeout(200); x.ok("Escape closes the guide only", await g.locator(".tr-guide").count() == 0 and await g.locator(".tr-view").count() == 1)
    await g.keyboard.press("Escape"); await g.wait_for_timeout(400); x.ok("then the stock, back on its row", await x.focus() == rows[2], await x.focus())
    await g.locator(".tl-says .dl-link").click(); await settle(g, 500)
    t = await x.text(".tl-test"); x.ok("the test shows its cases, benchmark and limits", all(w in t for w in ("An ordinary stock", "Cases", "Delisted stocks are missing", "one market period")))


@flow
async def daily(x):
    g = x.g; await x.go("?section=daily"); day = g.get_by_label("Session", exact=True)
    opts = await day.evaluate("e=>[...e.options].map(o=>o.value)"); a, b = opts[4], opts[9]
    said = lambda: g.locator(".da-ctx p").inner_text()
    # two days chosen one after the other, the first answering last
    async def late(route): await asyncio.sleep(1.6); await route.fallback()
    await g.route(f"**/api/daily/session?on={a}", late)
    await day.select_option(a); await g.wait_for_timeout(80); await day.select_option(b); await g.locator(".da-ctx p").wait_for(timeout=60000); await g.wait_for_timeout(2600); await settle(g)      # the first reading of an old day is worked out on the bench
    pretty = lambda d: f"{int(d[8:])} "
    x.ok("a late answer for the first day is not shown", "An earlier session" in await said() and pretty(b) in await said(), await said())
    x.ok("the address keeps the day", f"daily_on={b}" in g.url, g.url)
    await x.button("Unusual volume") if await g.get_by_role("button", name="Unusual volume", exact=True).count() else await g.get_by_role("tab", name="Unusual volume", exact=True).click()
    await settle(g, 400); rows = await x.rows(); x.ok("the list of that day has rows", len(rows) > 5, str(len(rows)))
    name = rows[3]; await g.locator(f".dl-main tr[data-row='{name}']").scroll_into_view_if_needed(); top = await x.top()
    want = await g.evaluate("r=>[...document.querySelectorAll('.dl-main tr[data-row]')].find(e=>e.dataset.row===r).innerText.split(/\\s+/).filter(t=>/^[+−-]?[\\d.]+%$/.test(t))[0]", name)
    await g.locator(f".dl-main tr[data-row='{name}'] td:nth-child(3)").click(); await settle(g, 400)
    head = await x.text(".gl-hd"); x.ok("the drawer opens with symbol, close, change and that day", name in head and "₹" in head and want.lstrip("+") in head.replace("+", "") and str(int(b[8:])) in head, f"{want}: {head[:120]}")
    x.ok("the list stays in place under it", await x.rows() == rows and abs(await x.top() - top) < 4)
    for _ in range(14): await g.keyboard.press("Tab")
    x.ok("Tab stays in the drawer", await g.evaluate("!!document.activeElement.closest('.gl-drawer')"))
    await g.keyboard.press("Escape"); await g.wait_for_timeout(300)
    x.ok("Escape closes it, the keyboard is on the same row", await g.locator(".gl-drawer").count() == 0 and await x.focus() == name, await x.focus())
    x.ok("the same day and list", "Unusual" in await x.text("[role=tab][aria-selected=true]") and pretty(b) in await said() and abs(await x.top() - top) < 60)
    await g.locator(f".dl-main tr[data-row='{name}'] td:nth-child(3)").click(); await settle(g, 300); await g.locator(".gl-go button", has_text="Open Stage chart").click(); await settle(g, 700)
    x.ok("its stage page opens", "section=stages" in g.url, g.url); await x.back(); await g.wait_for_timeout(900)
    x.ok("Back shows the drawer again, over the same list", "section=daily" in g.url and await g.locator(".gl-hd h2").count() == 1 and name in await x.text(".gl-hd h2") and f"daily_on={b}" in g.url, g.url)
    await x.back(); await g.wait_for_timeout(300); x.ok("Back again closes it", await g.locator(".gl-drawer").count() == 0 and "section=daily" in g.url)
    # nothing left after a search
    await g.get_by_label("Search symbol or company").fill("zzzz"); await settle(g, 300)
    x.ok("no result is said, with a way out", await g.locator(".tr-none").count() >= 1 and await g.locator(".tr-none button, .tr-applied button").count() >= 1)
    await g.locator(".tr-applied button").last.click(); await settle(g, 300); x.ok("clearing brings the rows back", await x.rows() == rows)
    # a day whose file cannot be read
    async def broken(route): await route.fulfill(status=503, content_type="application/json", body='{"error":"UNAVAILABLE","message":"NSE\'s file for this day could not be read"}')
    await g.route(f"**/api/daily/session?on={opts[12]}", broken); await day.select_option(opts[12]); await settle(g, 400)
    bad = await x.text(".dl-main [role=alert]"); x.ok("a day that cannot be read says so and shows no other day's rows", "could not be read" in bad and not await x.rows(), bad[:120])
    await g.locator("[role=alert] .dl-link", has_text="Open the latest").click(); await settle(g, 400); x.ok("the latest day opens from there", "earlier" not in await said() and "daily_on" not in g.url, await said())
    # rotation, a sector, its stocks, one stock, and back
    await g.get_by_role("tab", name="Sector rotation", exact=True).click(); await settle(g, 500)
    r = g.locator(".dl-main tr[data-row]").nth(2); await r.click(position={"x": 40, "y": 12}); await settle(g, 400); sector = await x.text(".tr-applied button")
    x.ok("a sector opens its stocks with the filter named", "daily_view" not in g.url or "sectors" not in g.url, f"{sector} {g.url}")
    rows = await x.rows(); await g.locator(f".dl-main tr[data-row='{rows[1]}'] td:nth-child(3)").click(); await settle(g, 300); await g.locator(".gl-x").click(); await g.wait_for_timeout(300)
    x.ok("closing the stock leaves the sector's list as it was", await x.rows() == rows and await x.focus() == rows[1] and sector == await x.text(".tr-applied button"), await x.focus())
    await x.back(); x.ok("Back returns to the rotation", await x.text("[role=tab][aria-selected=true]") == "Sector rotation")


@flow
async def structure(x):
    g = x.g; await x.go("?section=market")
    f = g.get_by_label("Follow one index"); names = await f.evaluate("e=>[...e.options].map(o=>o.value).filter(Boolean)"); pick = names[3]
    await f.select_option(pick); await settle(g, 300)
    x.ok("one index is followed in the tables", await g.locator("tr[aria-current]").count() >= 1)
    faint = "[...document.querySelectorAll('.ms-plot [data-index] polyline')].filter(e=>+e.getAttribute('opacity')<.2).length"
    x.ok("the others fade on the plot", await g.evaluate(faint) == await g.locator(".ms-plot [data-index]").count() - 1, str(await g.evaluate(faint)))
    count = await g.locator(".ms-plot [data-index]").count(); quads = g.get_by_role("group", name="Quadrants shown").get_by_role("button")
    await quads.first.click(); await settle(g, 200); fewer = await g.locator(".ms-plot [data-index]").count(); x.ok("a quadrant can be hidden", fewer < count, f"{count} to {fewer}")
    for i in range(1, 4): await quads.nth(i).click()
    await settle(g, 200); x.ok("with all four hidden the page says so", await g.locator(".ms-plot [data-index]").count() == 0 and await g.locator("#ms-rotation .tr-none, .tr-none").count() >= 1)
    for i in range(4): await quads.nth(i).click()
    await settle(g, 200); x.ok("all are back, the one followed too", await g.locator(".ms-plot [data-index]").count() == count and await f.input_value() == pick)
    await x.button("Heatmap"); x.ok("the heatmap keeps the followed index", await f.input_value() == pick); await x.button("Quadrant") if await g.get_by_role("button", name="Quadrant", exact=True).count() else await g.get_by_role("group", name="Sector Rotation").get_by_role("button").first.click(); await settle(g, 300)
    await g.locator(".ms-plot [data-index]").first.focus(); await g.keyboard.press("Tab"); await g.wait_for_timeout(100)
    at = await g.evaluate("document.activeElement.dataset.index ?? ''"); x.ok("the plot is walked with Tab", bool(at), at); await g.keyboard.press("Enter"); await settle(g, 500)
    x.ok("Enter opens the index", await g.locator(".tr-view h1").count() == 1, at)
    rows = await g.eval_on_selector_all(".tr-view tr[data-row]", "e=>e.map(x=>x.dataset.row)"); await g.locator(".tr-view tr[data-row]").first.click(position={"x": 30, "y": 12}); await settle(g, 400)
    x.ok("a member opens in the drawer over the index", await g.locator(".gl-hd h2").count() == 1 and rows[0].split(":")[-1] in await x.text(".gl-hd h2"), rows[0]); await g.keyboard.press("Escape"); await g.wait_for_timeout(300)
    x.ok("Escape closes only the drawer", await g.locator(".gl-drawer").count() == 0 and await g.locator(".tr-view h1").count() == 1 and await x.focus() == rows[0], await x.focus())
    await x.back(); x.ok("Back returns to the page", await g.locator(".tr-view").count() == 0 and await f.input_value() == pick)
    # a slow answer for the other benchmark
    before = await x.text(".ms-condition")
    async def late(route): await asyncio.sleep(1.6); await route.fallback()
    await g.route("**/api/market/**Nifty*500**", late); q = g.get_by_role("group", name="Benchmark").get_by_role("button")
    if await q.count(): await q.nth(1).click(); await g.wait_for_timeout(80); await q.nth(0).click()
    else: b = g.get_by_label("Benchmark", exact=True); await b.select_option("Nifty 500"); await g.wait_for_timeout(80); await b.select_option("Nifty 50")
    await g.wait_for_timeout(2600); t = await x.text(".ms-condition"); x.ok("a late Nifty 500 answer is not shown under Nifty 50", t == before and "against Nifty 50," in await x.text("#ms-rotation .ms-basket"), t[:160])
    await x.button("Method"); await settle(g, 400); await g.get_by_label("Find an index").fill("bank"); await g.wait_for_timeout(150)
    n = await g.locator(".ms-basket-list .tick").count(); x.ok("the list of indices can be searched", 0 < n < 12, str(n)); x.ok("searching saves nothing", not x.log or not [l for l in x.log if l.startswith("PUT") or "rebuild" in l])
    await g.keyboard.press("Escape"); await g.wait_for_timeout(200)
    for tab in ("Basket and breadth analysis", "History"): await x.button(tab); await settle(g, 500)
    x.ok("the tab is in the address", "market_tab=history" in g.url); await x.back(); x.ok("Back returns to the tab before", "market_tab=breadth" in g.url and await g.locator("[aria-label='Lines shown']").count() == 1, g.url)


def kept(r):
    """The answer already on record for this address (recorded by run.py), to be changed by a flow's own test double."""
    u = "/" + r.url.split("/", 3)[3]
    return json.loads(json.loads((REC / f"{hashlib.sha1(f'GET {u} '.encode()).hexdigest()[:20]}.json").read_text())["body"])


CARD = {"type": "stock_card", "stock_id": "NSE:PETRONET", "symbol": "PETRONET", "company": "Petronet LNG Ltd.", "sector": "Energy", "price": 300.5, "chg": 1.5, "chg_pct": 0.5, "price_date": "2026-12-24", "combined": 61.2, "research_class": "Watchlist", "action": None,
        "combined_as_of": "2026-12-23", "market_cap_cr": 45000, "vs_nifty": [{"period": "1M", "pts": 2.1}, {"period": "3M", "pts": -1.4}]}
READ = {"type": "readings", "symbol": "PETRONET", "rows": [{"label": "Combined score", "value": "61.2", "note": "Watchlist", "as_of": "2026-12-23"}, {"label": "Stage", "value": "Stage 2", "note": "4 weeks", "as_of": "2026-12-23"}]}
SOURCES = {"type": "sources", "items": [{"section": "combined", "page": "Combined Score", "as_of": "2026-12-23", "symbol": "PETRONET"}, {"section": "stages", "page": "Stage Screener", "as_of": "2026-12-23", "symbol": "PETRONET"}]}


@flow
async def assistant(x):
    """A made-up assistant: no request leaves the browser."""
    g = x.g; sent, chats = [], []
    say = lambda evs: "".join(f"data: {json.dumps(e)}\n\n" for e in evs)
    mode = {"now": "ok"}
    async def chat(route):
        r = route.request; u = r.url
        if u.endswith("/stream"):
            sent.append(json.loads(r.post_data)); m = mode["now"]
            if m == "down": return await route.fulfill(status=503, content_type="application/json", body='{"message":"The free models have reached their daily limit"}')
            steps = [{"type": "step_done", "tool": "stock", "label": "Read PETRONET", "ms": 0 if m == "kept" else 420, "ok": True}]
            return await route.fulfill(status=200, content_type="text/event-stream", body=say(steps + [{"type": "done", "message": {"role": "assistant", "session_id": "s1", "content": "**Petronet** stands in Stage 2.\n- Every reading is dated.", "steps": steps, "ms": 12 if m == "kept" else 900, "blocks": [CARD, READ, SOURCES], "actions": []}}]))
        if r.method == "POST": chats.append({"id": "s1", "title": "How does Petronet look?", "created_at": "2026-12-27T06:00:00Z", "last_active_at": "2026-12-27T06:00:00Z"}); return await route.fulfill(json=chats[-1])
        if r.method == "DELETE": chats.clear(); return await route.fulfill(json={})
        if "/messages" in u: return await route.fulfill(json={"messages": []})
        await route.fulfill(json={"sessions": chats})
    await g.route("**/api/technical/chat/**", chat); await x.go("?section=assistant")
    if x.w < 1280: x.ok("the chats wait behind their button", not await g.locator(".ai-chats").is_visible() and "Chats" in await x.text(".dl-rc-toggle"))
    await x.column(); x.ok("no saved chat is said", "No chats yet" in await x.text(".ai-chats")); await x.done()
    t = await x.text(".ai-scope"); x.ok("scope and date stand before the first question", "All stocks" in t and "2026" in t and "only when you send" in t, t)
    box = g.get_by_label("Message", exact=True); await box.fill("How does Petronet look?"); await g.wait_for_timeout(150); x.ok("typing asks nothing", not sent)
    await x.button("Switch to dark theme") if await g.get_by_role("button", name="Switch to dark theme").count() else await g.evaluate("0")
    x.ok("changing the theme asks nothing and keeps the words", not sent and await box.input_value() == "How does Petronet look?")
    await g.get_by_label("Send (Enter)").click(); await settle(g, 600)
    x.ok("one question, one request", len(sent) == 1, str(len(sent))); x.ok("the answer and its evidence are apart", await g.locator(".ai-ev").count() == 1 and await g.locator(".ai-block").count() == 2 and await g.locator(".ai-src").count() == 2)
    x.ok("the next question's stock is named", "PETRONET" in await x.text(".ai-scope")); await g.screenshot(path=str(OUT / f"assistant__{x.w}.png"))
    if x.w > 1000: await g.locator(".dl-nav .it", has_text="Jobs").click()
    else: await g.locator(".dl-nav .it", has_text="Stage").click()
    await settle(g, 500); await x.back(); await settle(g, 500)
    x.ok("another page and Back: the chat is there, nothing was sent again", len(sent) == 1 and await g.locator(".ai-answer").count() == 1, f"{len(sent)} {await g.locator('.ai-answer').count()}")
    await g.clock.set_fixed_time("2026-12-27T06:31:00Z"); mode["now"] = "kept"; await box.fill("And now?"); await g.keyboard.press("Enter"); await settle(g, 500); x.ok("an answer kept from before is shown the same way", len(sent) == 2 and await g.locator(".ai-answer").count() == 2)
    await g.clock.set_fixed_time("2026-12-27T06:32:00Z"); mode["now"] = "down"; await box.fill("Once more"); await g.keyboard.press("Enter"); await settle(g, 500)
    x.ok("a model that cannot answer is said, with a way to ask again", "daily limit" in await x.text(".ai-scroll [role=alert]") and len(sent) == 3); await g.wait_for_timeout(800); x.ok("it does not ask again by itself", len(sent) == 3)
    await g.clock.set_fixed_time("2026-12-27T06:33:00Z"); mode["now"] = "ok"; await g.locator(".ai-scroll [role=alert] .dl-link").click(); await settle(g, 500); x.ok("Ask again asks once", len(sent) == 4 and await g.locator(".ai-scroll [role=alert]").count() == 0)
    await x.column(); d = g.locator(".ai-h .del").first; await g.locator(".ai-h").first.hover(); x.ok("Delete can be seen", float(await d.evaluate("e=>getComputedStyle(e).opacity")) == 1); await d.click()
    x.ok("deleting asks first", len(chats) == 1 and await g.locator(".ai-h .sure").count() == 1); await g.locator(".ai-h .sure").click(); await settle(g, 400); x.ok("then deletes, and the page is ready for a new chat", not chats and await g.locator(".ai-h1").count() == 1)


@flow
async def explain(x):
    g = x.g; await x.go("?section=opportunities"); x.log.clear()
    b = g.locator(".dl-page .ex-btn"); await b.click(); await settle(g, 500)
    x.ok("Explain opens with the page's own choices", "Opportunities" in await x.text(".ex-panel") and "Data:" in await x.text(".ex-panel"))
    x.ok("it asks no AI", not [l for l in x.log if any(w in l for w in ("chat", "assistant", "/ai", "narrative", "summary"))], str([l for l in x.log][:4]))
    await g.keyboard.press("Escape"); await g.wait_for_timeout(250); x.ok("Escape closes it, the keyboard is back on its button", await g.locator(".ex-panel").count() == 0 and "Explain" in await g.evaluate("document.activeElement.textContent + (document.activeElement.ariaLabel ?? '')"))
    n = len(x.log); await b.click(); await settle(g, 300); x.ok("opened again within a minute it shows the same text without asking", len([l for l in x.log[n:] if "insights" in l]) == 0)


@flow
async def assumptions(x):
    """Saving and resetting are answered here, so nothing is written."""
    g = x.g; own, wrote = [], []
    async def change(route):
        r = route.request
        if r.method == "GET":
            d = kept(r)
            if "overrides" in d and own: d["overrides"] = own; d["analyst_overrides"] = 1; c = d["units"][0]["revenue_growth"][0]; c["active"] = own[0]["value"]; c["override_id"] = "o1"
            return await route.fulfill(json=d)
        wrote.append((r.method, r.post_data))
        if r.method == "DELETE" or r.url.endswith("reset"): own.clear()
        else: b = json.loads(r.post_data); own.append({"id": "o1", "metric": b["metric"], "unit": b["unit"], "scenario": b["scenario"], "year": b["fiscal_year"], "system": .737, "value": b["value"], "reason": b["reason"]})
        await route.fulfill(json={"ok": True, "id": "o1"})
    await g.route("**/api/bie/**/assumptions**", change); await g.route("**/api/bie/**/overrides**", change)
    await x.go("?section=assumptions"); c = g.locator(".as-cell").first; was = await c.inner_text(); await c.scroll_into_view_if_needed(); top = await x.top(); await c.click(); await g.wait_for_timeout(200)
    f = g.locator(".as-form"); says = await f.inner_text(); x.ok("a figure opens beside its table, with its unit, year and case", all(w in says for w in ("FY27", "Base case", "%", "Model estimate")) and abs(await x.top() - top) < 4)
    save = f.get_by_role("button", name="Save override"); x.ok("saving is off without a reason", await save.is_disabled())
    await f.locator("input").first.fill("abc"); x.ok("words in place of a number are marked", await f.locator("[aria-invalid=true]").count() == 1 and await save.is_disabled())
    await f.locator("input").first.fill("50"); await f.locator("textarea").fill("Volume growth is slowing"); x.ok("with both it can be saved", await save.is_enabled())
    await g.keyboard.press("Escape"); x.ok("Escape does not lose what was written", "not saved" in await f.inner_text()); await f.get_by_role("button", name="Keep editing").click(); x.ok("Keep editing keeps it", await f.locator("textarea").input_value() == "Volume growth is slowing")
    await f.get_by_role("button", name="Cancel").click(); await f.get_by_role("button", name="Discard it").click(); await g.wait_for_timeout(200); x.ok("Discard writes nothing", not wrote and await f.count() == 0 and await c.inner_text() == was)
    x.ok("the keyboard is back on the figure", await g.evaluate("document.activeElement.classList.contains('as-cell')"))
    await c.click(); await f.locator("input").first.fill("50"); await f.locator("textarea").fill("Volume growth is slowing"); await save.click(); await settle(g, 500)
    x.ok("a saved figure is marked, the model's stays beside it", await c.inner_text() == "50.0%" and "model" in await x.text(".as-own:has-text('model')") and len(wrote) == 1, f"{wrote} {await c.inner_text()}")
    x.ok("it is listed with its reason", "slowing" in await x.text("#as-own")); await g.locator("#as-own button", has_text="Reset to model").click(); await settle(g, 500); x.ok("reset returns to the model", await c.inner_text() == was and len(wrote) == 2, str(wrote))
    await g.get_by_role("tab", name="Ratios by industry").click(); await settle(g, 400)
    reg = await g.evaluate("fetch('/api/ratios/frameworks').then(r=>r.json()).then(d=>d.frameworks.map(f=>f.name))"); cards = await g.eval_on_selector_all(".rf > button > b", "e=>e.map(x=>x.textContent)")
    x.ok("every framework of the registry, in its order", cards == reg, f"{len(cards)} of {len(reg)}")
    await x.column(); jump = await g.eval_on_selector_all(".rf-list button", "e=>e.map(x=>x.textContent)"); x.ok("the list of names has every one", sorted(jump) == sorted(reg)); await g.locator(".rf-list button", has_text=reg[40]).first.click(); await settle(g, 400)
    x.ok("choosing one goes to it, open", await g.evaluate("n=>{const e=[...document.querySelectorAll('.rf')].find(x=>x.ariaLabel.startsWith(n+', '));const t=e.getBoundingClientRect().top;return t>0&&t<300&&!!e.querySelector('.in')}", reg[40]), reg[40])
    await x.column(); await g.get_by_label("Search frameworks").fill("zzz"); await g.wait_for_timeout(200); await x.done(); x.ok("no match is said with a way out", await g.locator(".dl-main .tr-none .dl-link").count() >= 1); await g.locator(".dl-main .tr-none .dl-link").first.click(); await g.wait_for_timeout(200); x.ok("clearing brings all back", await g.locator(".rf").count() == len(reg))
    await g.get_by_role("tab", name="Business models").click(); await settle(g, 500); first = await g.locator(".bm-t .dl-sym").first.inner_text()
    await g.locator(".foot button", has_text="2").first.click() if await g.locator(".foot button", has_text="2").count() else await g.locator(".foot button").last.click(); await settle(g, 500); x.ok("the next page shows other companies", await g.locator(".bm-t .dl-sym").first.inner_text() != first)
    last = g.locator(".bm-t tbody tr .dl-btn").last; await last.scroll_into_view_if_needed(); await last.click(); await g.wait_for_timeout(300); b = await g.locator(".bm-form .do .dl-btn").first.bounding_box(); await g.locator(".bm-form .do .dl-btn").first.scroll_into_view_if_needed(); b = await g.locator(".bm-form .do .dl-btn").first.bounding_box()
    x.ok("the last row's actions can be reached", b and b["y"] + b["height"] < g.viewport_size["height"] + 1 and b["x"] >= 0, str(b)); await x.back(); x.ok("Back returns to the tab before", "view=ratios" in g.url, g.url)


@flow
async def jobs(x):
    """A running job, a failed one and an ended one, made up here."""
    g = x.g; state = {"p": 10}
    async def feed(route):
        d = kept(route.request); js = d.get("jobs"); src = state.get("src") or next((j for j in js or [] if j["key"] == "evening"), None)
        if src: state["src"] = src
        if src is None: return await route.fulfill(json=d)
        step = lambda s, st, **k: {**{"done": None, "total": None, "unit": "stocks", "stocks": None, "seconds": None, "left": None, "error": None, "work": None}, "step": s["step"], "name": s["name"], "does": s["does"], "status": st, "usual": s["usual"], **k}
        ss = src["steps"]; run = {"id": 990, "job": "evening", "name": src["name"], "trigger": "new prices", "status": "running", "started": "2026-12-27T11:50:00", "session": "2026-12-24", "steps_total": len(ss), "steps_done": 1, "failed": 0, "seconds": 300, "left": 200, "expected_end": "2026-12-27T12:03:00", "not_timed": 0, "stocks": None,
               "percent": state["p"], "steps": [step(ss[0], "ok", seconds=20), step(ss[1], "running", done=1200, total=2624, seconds=30, left=60), step(ss[2], "failed", error="A_very_long_address/that/does/not/break/" * 6)] + [step(s, "waiting") for s in ss[3:]]}
        if js: d["jobs"] = [{**j, "running": run if state["p"] < 100 else None} if j["key"] == "evening" else j for j in js]
        else: d["running"] = [run] if state["p"] < 100 else []
        await route.fulfill(json=d)
    await g.route("**/api/admin/jobs**", feed); await g.route("**/api/admin/jobs/now**", feed); await x.go("?section=jobs"); await settle(g, 600)
    t = await x.text(".jb-t"); x.ok("a running job is named with how far it is", "Running, 10%" in t, t[:200]); body = await x.text(".dl-main"); x.ok("its step under way and the time left are shown", "Step 2 of" in body and "1,200 of 2,624" in body)
    x.ok("a long error stays inside the page", await g.evaluate("(()=>{const e=document.querySelector('.jb-err'), b=e.getBoundingClientRect();return e.textContent.length>200&&document.querySelector('.dl-main').scrollWidth<=document.querySelector('.dl-main').clientWidth+1})()"))
    await g.locator(".jb-t tr.pick").nth(2).click(position={"x": 60, "y": 12}); await settle(g, 400); x.ok("a job opens its steps and earlier runs", "What it does, in order" in await x.text(".jb-more") and "Earlier runs" in await x.text(".jb-more"))
    await g.screenshot(path=str(OUT / f"jobs__{x.w}.png")); state["p"] = 100; await g.clock.run_for(31000) if False else None
    x.ok("nothing here starts a job", not [l for l in x.log if not l.startswith("GET")], str([l for l in x.log if not l.startswith("GET")][:3]))


MAIN = {"Opportunities": "?section=opportunities", "RSI": "?section=technical&tab=rsi", "Elliott": "?section=technical&tab=elliott", "Chart": "?section=technical&tab=chart&symbol=RELIANCE&tf=1D",
        "Setups": "?section=setups&setup=kell&setup_view=table", "Stage": "?section=stages", "Trendline": "?section=trendlines", "Daily": "?section=daily", "Structure": "?section=market",
        "AI": "?section=assistant", "Assumptions": "?section=assumptions", "Jobs": "?section=jobs"}
FLIP = "()=>[...document.querySelectorAll('.dl-nav button')].find(b=>/theme/i.test(b.getAttribute('aria-label')||b.textContent)).click()"
LIGHT = """()=>{const lum=c=>{let m=c.match(/[\\d.]+/g).map(Number);if(/^color\\(/.test(c))m=m.map((v,i)=>i<3?v*255:v);return m.length>3&&m[3]<.5?null:(.2126*m[0]+.7152*m[1]+.0722*m[2])/255};
  return [...document.querySelectorAll('body, .dl-main, .dl-card, .dl-tbl, .dl-nav, .dl-pop, .dl-menu, .dl-panel, .dl-seg-card, .dl-field, .ch-side, td.dl-id, th')].filter(e=>e.offsetParent||e===document.body).map(e=>[e.className||e.tagName,lum(getComputedStyle(e).backgroundColor)]).filter(x=>x[1]!==null)}"""


@flow
async def theme(x):
    """The theme is changed with a menu open, a table moved sideways, a stock open; nothing is lost, nothing is asked again, no light surface stays."""
    g = x.g; asked = []; g.on("request", lambda r: asked.append(r.url) if "/api/" in r.url and "/jobs" not in r.url and "active" not in r.url and "/prices/live" not in r.url else None)      # those three come by the clock, whatever the reader does
    async def flip(what, keep):
        was, n = await g.evaluate(keep), len(asked); old = await g.evaluate("document.documentElement.dataset.theme||'dark'")
        if x.w < 768 and not await g.evaluate("[...document.querySelectorAll('.dl-nav button')].some(b=>/theme/i.test(b.getAttribute('aria-label')||b.textContent))"): await g.locator(".dl-nav button[aria-haspopup], .dl-nav button[aria-expanded]").first.click() if True else await g.locator(".dl-nav button", has_text="More").click(); await g.wait_for_timeout(150)
        await g.evaluate(FLIP); await g.wait_for_timeout(60); now = await g.evaluate("document.documentElement.dataset.theme||'dark'"); lights = await g.evaluate(LIGHT)
        if x.w < 768: await g.evaluate("document.querySelector('.dl-more [aria-label^=Close], .dl-more-shade')?.click()")
        await g.wait_for_timeout(350); x.ok(f"{what}: the theme changes", old != now, now)
        wrong = [c for c, v in lights if (v > .5) == (now == "dark") and not any(k in str(c) for k in ("dark", "dl-hero"))]; x.ok(f"{what}: every surface follows at once", not wrong, str(wrong[:5]))
        x.ok(f"{what}: the same place, selection and focus", await g.evaluate(keep) == was, f"{was} {await g.evaluate(keep)}"[:300]); x.ok(f"{what}: nothing is asked again", len(asked) == n, str(asked[n:][:3]))
    for name in ("Opportunities", "RSI", "Setups", "Stage", "Trendline", "Daily", "Structure"):
        await x.go(MAIN[name])
        await g.evaluate("()=>{const t=[...document.querySelectorAll('[data-sideways]')].find(e=>e.scrollWidth>e.clientWidth+20);if(t)t.scrollLeft=60;document.querySelector('.dl-main').scrollTop=140;const r=document.querySelector('.dl-main [data-row]');r&&r.focus({preventScroll:true})}"); await g.wait_for_timeout(150)
        await flip(name, "()=>[document.querySelector('.dl-main').scrollTop,[...document.querySelectorAll('[data-sideways]')].map(e=>e.scrollLeft).join(),document.activeElement?.dataset.row??'',document.querySelectorAll('[data-row]').length]" if x.w >= 768 else
                   "()=>[document.querySelector('.dl-main').scrollTop,[...document.querySelectorAll('[data-sideways]')].map(e=>e.scrollLeft).join(),document.querySelectorAll('[data-row]').length]")
    await x.go(MAIN["Trendline"])
    if await g.get_by_role("button", name="Columns", exact=True).count():
        await x.button("Columns"); await flip("the columns menu", "()=>[!!document.querySelector('.dl-main .dl-pop, .dl-pop:not([hidden])')]" if x.w >= 768 else "()=>[1]")
    was = await g.evaluate("document.documentElement.dataset.theme||'dark'"); await g.reload(); await settle(g); x.ok("a reload keeps the theme", await g.evaluate("document.documentElement.dataset.theme||'dark'") == was)


@flow
async def widths(x):
    """Every main screen at ten window sizes: nothing wider than the window, the last row and the last control can be reached, the bar stays clear."""
    g = x.g; sizes = [(320, 640), (360, 780), (390, 844), (430, 932), (844, 390), (768, 1024), (1024, 768), (1280, 800), (1920, 1080), (720, 450)]      # the last is 1440 × 900 at 200 % zoom
    mine = sizes[:5] if x.w < 768 else sizes[5:]
    for name, url in MAIN.items():
        for w, h in mine:
            await g.set_viewport_size({"width": w, "height": h}); await (x.go(url) if (w, h) == mine[0] else g.wait_for_timeout(420)); lay = await g.evaluate("__layout()")
            if (w, h) in ((320, 640), (844, 390), (720, 450), (1024, 768), (1920, 1080)): await g.screenshot(path=str(OUT / f"w_{name}_{w}.png"))
            bad = [c for c in lay["covered"]]; x.ok(f"{name} {w}: fits, and nothing lies over a control", lay["pageOverflow"] <= 0 and not bad, f"{lay['pageOverflow']} {bad[:4]}")
            if name == "Chart":
                r = await g.evaluate("(()=>{const p=document.querySelector('.dl-canvas').getBoundingClientRect();return [Math.round(p.width),Math.round(p.height)]})()"); x.ok(f"Chart {w}: the plot has room", r[0] > 200 and r[1] > (90 if h < 500 else 220), str(r)); continue
            end = await g.evaluate("""async()=>{const m=document.querySelector('.dl-main');m.scrollTop=m.scrollHeight;await new Promise(r=>setTimeout(r,120));const n=document.querySelector('.dl-nav').getBoundingClientRect(),all=[...m.querySelectorAll('button,tbody tr,a[href]')].filter(e=>e.offsetParent&&!e.closest('[data-sideways] [data-sideways]')&&e.getBoundingClientRect().height>4);
              const l=all.reduce((a,e)=>!a||e.getBoundingClientRect().bottom>a.getBoundingClientRect().bottom?e:a,null);const b=(l?.scrollIntoView({block:'end'}),l?.getBoundingClientRect()),floor=n.width>innerWidth*.6?n.top:innerHeight;m.scrollTop=0;return b?[Math.round(b.bottom),Math.round(floor),l.textContent.slice(0,30)]:null}""")
            x.ok(f"{name} {w}: the last control is above the bar", not end or end[0] <= end[1] + 1, str(end))


@flow
async def keys(x):
    """Without a mouse: Tab shows where it is and never gets stuck; arrows move along tabs; Escape closes and gives the place back."""
    g = x.g
    mark = """()=>{const e=document.activeElement;if(!e||e===document.body)return null;const s=getComputedStyle(e),b=e.getBoundingClientRect(),f=e.closest('label,.dl-field,.ai-compose'),t=f&&getComputedStyle(f);const ring=(s)=>s&&(s.outlineStyle!=='none'&&parseFloat(s.outlineWidth)>0||/rgb/.test(s.boxShadow)&&s.boxShadow!=='none');
      return {id:e.tagName+'|'+(e.getAttribute('aria-label')||e.textContent.trim()).slice(0,30)+'|'+Math.round(b.left)+','+Math.round(b.top+(document.querySelector('.dl-main')?.scrollTop??0)),ring:!!(ring(s)||ring(t)),named:!!(e.getAttribute('aria-label')||e.textContent.trim()||e.title||e.getAttribute('aria-labelledby')||e.labels?.length),seen:b.width>0&&b.bottom>0&&b.top<innerHeight&&b.right>0&&b.left<innerWidth}}"""
    for name, url in MAIN.items():
        await x.go(url); got = []
        for _ in range(45):
            await g.keyboard.press("Tab"); m = await g.evaluate(mark)
            if m: got.append(m)
        ids = {m["id"] for m in got}; x.ok(f"{name}: Tab moves on", len(ids) >= min(20, len(got) * .6), f"{len(ids)} of {len(got)}")
        x.ok(f"{name}: the place is shown", not [m for m in got if not m["ring"]], str([m["id"] for m in got if not m["ring"]][:4]))
        x.ok(f"{name}: every stop has a name and can be seen", not [m for m in got if not m["named"] or not m["seen"]], str([m["id"] for m in got if not m["named"] or not m["seen"]][:4]))
    await x.go(MAIN["Setups"]); t = g.locator("[role=tablist] [role=tab]"); await t.first.focus(); await g.keyboard.press("ArrowRight"); second = (await t.nth(1).inner_text()).strip()
    x.ok("the right arrow goes to the next tab", await g.evaluate("document.activeElement.textContent.trim()") == second); await g.keyboard.press("End"); x.ok("End goes to the last", await g.evaluate("document.activeElement.textContent.trim()") == (await t.last.inner_text()).strip())
    await g.keyboard.press("Home"); await g.keyboard.press("ArrowRight"); await g.keyboard.press("Enter"); await settle(g); x.ok("Enter opens it", (await x.text("[role=tab][aria-selected=true]")) == second)
    await x.go(MAIN["Trendline"]); row = (await x.rows())[1]; await g.locator(f"[data-row='{row}']").first.focus(); await g.keyboard.press("Enter"); await settle(g); x.ok("Enter opens a row", await g.locator(".tr-view h1").count() == 1)
    x.ok("the view takes the keyboard", await g.evaluate("!!document.activeElement.closest('.tr-view')")); await g.keyboard.press("Escape"); await settle(g); x.ok("Escape closes it, back on the row", await g.locator(".tr-view h1").count() == 0 and await x.focus() == row, await x.focus())
    b = g.get_by_role("button", name="Columns", exact=True).first; await b.focus(); await g.keyboard.press("Enter"); await g.wait_for_timeout(150); await g.keyboard.press("Escape"); await g.wait_for_timeout(150)
    x.ok("Escape closes a menu and returns to its button", await x.focus() == "Columns" and await b.get_attribute("aria-expanded") != "true", await x.focus())
    await x.go(MAIN["Chart"]); m = g.get_by_role("button", name="More chart tools") if x.w < 768 else g.get_by_role("button", name=__import__("re").compile("^More(?! (pages|chart))")).first; await m.focus(); await g.keyboard.press("Enter"); await g.wait_for_timeout(150); await g.keyboard.press("Escape"); await g.wait_for_timeout(150)
    x.ok("the chart's menu too", await g.locator(".dl-menu[role=menu]").count() == 0 and "More" in await x.focus() or "More chart" in (await g.evaluate("document.activeElement.getAttribute('aria-label')||''")), await x.focus())


DATA = {"Opportunities": "**/api/technical/opportunities**", "RSI": "**/api/technical/mtf/**", "Elliott": "**/api/technical/elliott**", "Setups": "**/api/technical/setups/**", "Stage": "**/api/stages**", "Trendline": "**/api/trendlines**",
        "Daily": "**/api/daily/**", "Structure": "**/api/market/**", "Jobs": "**/api/admin/jobs**"}


@flow
async def states(x):
    """Slow, failed and refused answers: the page says so in words, keeps its frame, and never shows a number it does not have."""
    g = x.g; mode = {"m": "wait"}; gate = asyncio.Event()
    async def odd(route):
        if mode["m"] == "wait": await gate.wait(); return await route.fallback()
        if mode["m"] == "fail": return await route.fulfill(status=500, content_type="application/json", body='{"error":"INTERNAL","message":"The scan could not be read","detail":"The scan could not be read"}')
        await route.fallback()
    for name, pat in DATA.items():
        gate.clear(); mode["m"] = "wait"; await g.route(pat, odd); await g.goto(f"http://localhost:{PORT['new']}/{MAIN[name]}"); await g.wait_for_timeout(1500)
        t = await x.text(".dl-main"); x.ok(f"{name}: waiting is said", any(w in t for w in ("Loading", "Reading", "…")) or await g.locator(".dl-main [aria-busy=true], .dl-main [class*=skel]").count() > 0, t[:120])
        x.ok(f"{name}: the frame is there meanwhile", await g.locator(".dl-nav").is_visible() and await g.locator(".dl-page .nm").count() > 0)
        gate.set(); mode["m"] = "ok"; await settle(g, 500); x.ok(f"{name}: then the page comes", len(await x.text(".dl-main")) > len(t))
        mode["m"] = "fail"; await g.goto(f"http://localhost:{PORT['new']}/{MAIN[name]}"); await settle(g, 900); t = await x.text(".dl-main"); await g.screenshot(path=str(OUT / f"fail_{name}_{x.w}.png"))
        x.ok(f"{name}: a failure is said in words", any(w in t.lower() for w in ("could not", "couldn't", "failed", "not be read", "error", "try again", "no data", "not available")), t[:200].replace("\n", " ")); x.ok(f"{name}: no broken values", not __import__("re").search(r"\b(NaN|undefined|null|Infinity)\b", t), t[:100])
        await g.unroute(pat, odd)
    x.errs[:] = [e for e in x.errs if "500" not in e and "could not be read" not in e]


@flow
async def ten(x):
    """A chart panel opened and closed ten times leaves no listeners, canvases or requests behind."""
    import re
    g = x.g; await x.go(MAIN["Chart"]); await g.wait_for_timeout(600); cdp = await g.context.new_cdp_session(g); await cdp.send("Performance.enable")
    async def count():
        await cdp.send("HeapProfiler.collectGarbage"); await g.wait_for_timeout(150); await cdp.send("HeapProfiler.collectGarbage"); m = {y["name"]: y["value"] for y in (await cdp.send("Performance.getMetrics"))["metrics"]}
        return m["JSEventListeners"], m["Nodes"], await g.evaluate("document.querySelectorAll('canvas').length")
    async def turn():
        await g.get_by_role("button", name=re.compile("^More(?! (pages|chart))")).first.click(); await g.locator("[role=menu] [role^=menuitem]", has_text=re.compile("^Watchlist$")).first.click(); await g.wait_for_timeout(250)
        await g.locator(".ch-side header button").last.click(); await g.wait_for_timeout(200)
    for _ in range(2): await turn()
    a = await count()
    for _ in range(10): await turn()
    b = await count(); x.ok("no listeners are left behind", b[0] - a[0] <= 10, f"{a} {b}"); x.ok("no canvases are left behind", a[2] == b[2], f"{a} {b}"); x.ok("no elements pile up", b[1] - a[1] < 400, f"{a} {b}")


@flow
async def lists(x):
    """Every Opportunities list opens, under its own name, with the number of stocks its button says."""
    import re
    g = x.g; await x.go(MAIN["Opportunities"]); n = 0; groups = await g.locator("[data-group-nav] [data-group]").count() if x.w >= 1280 else 0
    if x.w < 1280: await x.column(); groups = await g.locator("[data-group-nav] [data-group]").count(); await g.keyboard.press("Escape")
    wrong, empty, seen = [], [], set()
    for i in range(1, groups + 1):
        await x.column(); b = g.locator(f"[data-group-nav] [data-group]:nth-child({i}) > button").first
        if await b.get_attribute("aria-expanded") != "true": await b.click(); await settle(g, 150); await x.column() if x.w < 1280 and not await g.locator("[data-group-nav]").is_visible() else None
        k = await g.locator(f"[data-group-nav] [data-group]:nth-child({i}) .li").count()
        for j in range(k):
            if x.w < 1280 and not await g.locator("[data-group-nav]").is_visible(): await x.column()
            li = g.locator(f"[data-group-nav] [data-group]:nth-child({i}) .li").nth(j); said = " ".join((await li.inner_text()).split()); await li.click(); await settle(g, 120)
            m = re.search(r"([\d,]+)$", said); want = int(m[1].replace(",", "")) if m else None; ttl = " ".join((await x.text("[id^=grp-] .dl-tbl .ttl")).split()); rows = len(await x.rows("[id^=grp-] tbody tr[data-row]")); n += 1; seen.add(ttl)
            if want == 0: empty.append(said) if len(await x.text("[id^=grp-] .dl-tbl")) > 40 else wrong.append(f"{said}: empty and says nothing")
            elif want is None or rows != min(want, 20): wrong.append(f"{said} | {ttl} | {rows}")
    x.said.append((n >= 46, f"{n} lists opened in {groups} groups ({len(seen)} names, {len(empty)} empty)", "")); x.ok("each has the stocks its button says", not wrong, str(wrong[:6]))


async def main():
    p = argparse.ArgumentParser(); p.add_argument("--size", type=int, default=1440); p.add_argument("--theme", default="light"); p.add_argument("names", nargs="*"); a = p.parse_args()
    OUT.mkdir(parents=True, exist_ok=True); tape, token, res = Tape(), session(), {}
    try:
        async with async_playwright() as pw:
            b = await pw.chromium.launch(); sem = asyncio.Semaphore(4)
            async def one(n):
                async with sem:
                    log, errs = [], []; c, g = await page(b, "new", a.size, a.theme, token, tape, log, errs); x = Walk(g, a.size, log, errs)
                    try: await FLOWS[n](x)
                    except Exception as e: x.ok("finished", False, str(e)[:260].replace("\n", " ")); await g.screenshot(path=str(OUT / f"{n}__{a.size}.FAIL.png"))
                    if x.errs: x.ok("no console errors", False, str(errs[:3]))
                    res[n] = x.said; await c.close()
            await asyncio.gather(*[one(n) for n in (a.names or FLOWS)]); await b.close()
    finally: end_sessions()
    bad = 0
    for n, said in sorted(res.items()):
        print(f"{n} · {a.size}")
        for yes, what, note in said: bad += not yes; print(f"  {'✓' if yes else '✗'} {what}" + (f"  [{note}]" if note and not yes else ""))
    (OUT / f"flows__{a.size}_{a.theme}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print(f"{sum(len(v) for v in res.values())} checks, {bad} failed; refused writes: {sorted(tape.refused)}")
if __name__ == "__main__":
    asyncio.run(main())
