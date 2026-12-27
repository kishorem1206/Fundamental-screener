"""The files a reader can take away, and how fast the pages come: the interface from before the redesign against this one.

    .venv/bin/python scripts/trading_ui/exports.py            # both; needs the two interfaces on 5185 and 5184
"""
import asyncio, re, statistics as st, sys
from run import PORT, Tape, end_sessions, page, session, settle, async_playwright

PAGES = {"Opportunities": "?section=opportunities", "RSI": "?section=technical&tab=rsi", "Elliott": "?section=technical&tab=elliott", "Chart": "?section=technical&tab=chart&symbol=RELIANCE&tf=1D",
         "Setups": "?section=setups", "Stage": "?section=stages", "Trendline": "?section=trendlines", "Daily": "?section=daily", "Structure": "?section=market"}
DAILY = ["Unusual volume", "Price & volume expansion", "Highs & lows", "Closing strength", "Accumulation", "Delivery activity"]
bad = 0
def say(ok, what, note=""):
    global bad; bad += not ok; print(f"  {'✓' if ok else '✗'} {what}" + (f"  [{note}]" if note else ""))


async def main():
    tape, token = Tape(), session()
    try:
        async with async_playwright() as pw:
            b = await pw.chromium.launch()
            async def take(side):
                out = {}; log = []; c, g = await page(b, side, 1440, "light", token, tape, log, [])
                async def file(sel, name):
                    async with g.expect_download() as d: await g.locator(sel).first.click()
                    out[name] = open(await (await d.value).path(), encoding="utf-8").read()
                await g.goto(f"http://localhost:{PORT[side]}/{PAGES['Daily']}"); await settle(g, 600); await file("button[title^='Download these rows']", "Daily movers")
                for n in DAILY:
                    r = g.get_by_role("tab", name=n, exact=True); r = r if await r.count() else g.get_by_role("button", name=n, exact=True)
                    await r.first.click(); await settle(g, 600); k = await g.locator("button[title^='Download these rows']").count()
                    for i in range(k):
                        async with g.expect_download() as d: await g.locator("button[title^='Download these rows']").nth(i).click()
                        out[f"{n} {i + 1}"] = open(await (await d.value).path(), encoding="utf-8").read()
                for n in ("Stage", "Trendline"):       # these files are made by the server: the address they ask for is the whole choice
                    await g.goto(f"http://localhost:{PORT[side]}/{PAGES[n]}"); await settle(g, 500)
                    out[f"{n} addresses"] = "\n".join(await g.eval_on_selector_all("a[href*=export]", "e=>e.map(x=>x.getAttribute('href'))"))
                await c.close(); return out
            async def fast(side, name):
                ts, ns = [], []
                for _ in range(5):
                    log = []; c, g = await page(b, side, 1440, "light", token, tape, log, []); 
                    await g.goto(f"http://localhost:{PORT[side]}/{PAGES[name]}"); await g.wait_for_function("document.querySelector('.dl-main tbody tr, .dl-canvas canvas, .su-card, .dl-main svg')", timeout=20000)
                    ts.append(await g.evaluate("performance.now()")); await settle(g, 200); ns.append(len(log)); await c.close()
                return st.median(ts), max(ns)
            old, new = await asyncio.gather(take("base"), take("new")); print("files")
            say(set(old) == set(new), "the same files are offered", f"{len(old)} and {len(new)}")
            for k in sorted(set(old) & set(new)): say(old[k] == new[k] and len(old[k]) > 10, k, f"{len(new[k].splitlines())} lines")
            say(old["Daily movers"].replace("1", "2", 1) != new["Daily movers"], "a changed digit is noticed")
            print("first rows or chart on the screen (median of 5, dev server, recorded answers) and requests")
            for n in PAGES:      # one side at a time, so they do not slow each other
                o, w = await fast("base", n), await fast("new", n); say(w[0] < o[0] * 1.35 + 150 and w[1] <= o[1] + 1, n, f"before {o[0]:.0f} ms, {o[1]} requests; now {w[0]:.0f} ms, {w[1]} requests")
            await b.close()
    finally: end_sessions()
    print(f"{bad} failed"); sys.exit(bool(bad))
asyncio.run(main())
