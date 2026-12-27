"""Opens the Trading views in a browser and keeps, for each: a picture, what it says (facts) and its layout faults.

    cd backend && source scripts/bench_env.sh
    .venv/bin/python scripts/trading_ui/run.py --side new --sizes 1440,400 --themes light [ids or prefixes ...]

Every API answer is recorded once (REC) and played back afterwards, with the clock fixed, so two versions of the interface are
compared on identical data and nothing is computed, sent or saved while testing. `--side base` is a frozen copy of the
interface from before the redesign, on port 5185; `new` is this folder's, on 5184. An answer that is not on record is read
from the bench API (port 3012); anything but a read is refused unless it is one of the read-like calls in ASK.
"""
import argparse, asyncio, hashlib, json, os, pathlib, re, sys, time

HERE = pathlib.Path(__file__).resolve().parent
BACK = HERE.parents[1]
sys.path[:0] = [str(HERE), str(BACK)]
assert os.environ.get("FA_BENCH") == "1" and "screener_bench" in os.environ["DATABASE_URL"], "source scripts/bench_env.sh first"
from views import VIEWS  # noqa: E402
from playwright.async_api import async_playwright  # noqa: E402

ROOT = BACK / "reports" / "ui-review"
REC = ROOT / "answers"
PORT = {"base": 5185, "new": 5184}
NOW = "2026-12-27T06:30:00Z"                       # noon in India, a Sunday: the market is shut
ASK = re.compile(r"/api/(insights|technical/(opportunities|chart|mtf|elliott|bollinger|tv|screener|scan|indicators)|stages|trendlines|market|setups|stocks)")
AXE = ""
PROBE = (HERE / "probe.js").read_text()
HEIGHT = {400: 844, 360: 780, 390: 844, 430: 932, 320: 640, 768: 1024, 1024: 768, 1280: 800, 1920: 1080, 844: 390}


def key(r):
    url = re.sub(r"^https?://[^/]+", "", r.url)
    url = re.sub(r"([?&])(_|t|ts|now)=\d+", r"\1", url)
    return hashlib.sha1(f"{r.method} {url} {r.post_data or ''}".encode()).hexdigest()[:20], url


class Tape:
    def __init__(self, strict=False):
        REC.mkdir(parents=True, exist_ok=True); self.strict = strict; self.fresh = set(); self.refused = set(); self.lock = {}

    async def play(self, route, log):
        r = route.request; k, url = key(r); f = REC / f"{k}.json"; log.append(f"{r.method} {url.split('?')[0]}")
        async with self.lock.setdefault(k, asyncio.Lock()):
            if f.exists():
                a = json.loads(f.read_text()); return await self.give(route, a)
            if r.method != "GET" and not ASK.search(url):
                self.refused.add(f"{r.method} {url[:90]}")
                return await route.fulfill(status=200, content_type="application/json", body="{}")
            try:
                x = await route.fetch(timeout=90000, headers={**r.headers, "origin": f"http://localhost:{PORT['new']}"})      # the bench API answers the page it was started for
            except Exception:
                return await route.abort()
            body = await x.text(); a = {"url": url, "method": r.method, "status": x.status, "type": x.headers.get("content-type", "application/json"), "body": body}
            self.fresh.add(f"{r.method} {url[:120]}")
            if x.status < 500:
                f.write_text(json.dumps(a))
        await self.give(route, a)

    async def give(self, route, a):
        try:
            await route.fulfill(status=a["status"], content_type=a["type"], body=a["body"])
        except Exception:
            pass


BUSY = r"""()=>[...document.querySelectorAll('p,span,div,td')].some(e=>e.children.length==0&&e.offsetParent&&/^(Loading|Building today|Reading|Drawing|Counting)\b.*(…|\.\.\.)$/.test(e.textContent.trim()))"""


async def settle(g, ms=350):
    try:
        await g.wait_for_load_state("networkidle", timeout=5000)
    except Exception:
        pass
    for _ in range(60):
        if not await g.evaluate(BUSY):
            break
        await g.wait_for_timeout(300)
    await g.wait_for_timeout(ms)


async def act(g, a):
    k, x = a[0], a[1] if len(a) > 1 else None
    if k == "btn" and x == "Quick search" and not await g.get_by_role("button", name=x, exact=True).first.is_visible():      # a phone keeps it with the other chart tools
        await g.get_by_role("button", name="More chart tools").click(); await g.get_by_role("menuitem", name=x).click(); return
    if k == "tab": await g.get_by_role("tab", name=x, exact=True).first.click()
    elif k == "btn": await g.get_by_role("button", name=x, exact=True).first.click()
    elif k == "like": await g.get_by_role("button", name=re.compile(x)).first.click()
    elif k == "css": await g.locator(x).first.click()
    elif k == "column":      # the right column: beside the page on a wide window, behind its button on a narrow one
        if g.viewport_size["width"] < 1280: await g.locator(".dl-rc-toggle").click(); await g.wait_for_timeout(200)
    elif k == "summary":
        if g.viewport_size["width"] < 1280: await g.locator(".dl-summary-go").click(); await g.wait_for_timeout(200)
    elif k == "key": await g.keyboard.press(x)
    elif k == "wait": await g.wait_for_timeout(x)
    elif k == "screen":
        t = g.get_by_role("tablist", name="Stock screens").get_by_role("tab", name=x, exact=True)
        if await t.count(): await t.first.click()
        else:
            await g.get_by_role("button", name=re.compile("^More(?! (pages|chart))")).first.click(); await g.locator("[role=menu] [role^=menuitem]", has_text=re.compile(f"^{re.escape(x)}$")).first.click()
    elif k == "more":
        await g.get_by_role("button", name=re.compile("^More(?! (pages|chart))")).first.click(); await g.locator("[role=menu] [role^=menuitem]", has_text=re.compile(f"^{re.escape(x)}$")).last.click()


async def page(b, side, w, theme, token, tape, log, errs, h=None, app_side="trading"):
    c = await b.new_context(viewport={"width": w, "height": h or HEIGHT.get(w, 900)}, device_scale_factor=1, color_scheme=theme, reduced_motion="reduce", has_touch=w < 768, timezone_id="Asia/Kolkata", locale="en-IN")
    from app.auth.core import COOKIE
    await c.add_cookies([{"name": COOKIE, "value": token, "domain": "localhost", "path": "/"}])
    await c.add_init_script(f"try{{if(!sessionStorage.seeded){{sessionStorage.seeded=1;localStorage.setItem('app-sides',JSON.stringify({{side:'{app_side}'}}));localStorage.setItem('screener-theme','{theme}')}}}}catch(e){{}}")
    await c.add_init_script(PROBE)
    await c.route("**/api/**", lambda route: tape.play(route, log))
    g = await c.new_page(); g.set_default_timeout(8000); g.set_default_navigation_timeout(30000); await g.clock.set_fixed_time(NOW)
    g.on("pageerror", lambda e: errs.append(str(e)[:200])); g.on("console", lambda m: errs.append("console: " + m.text[:200]) if m.type == "error" and "Failed to load resource" not in m.text else None)
    return c, g


async def one(b, side, v, w, theme, token, tape, res, out, shot):
    t0 = time.time(); errs, log = [], []; name = f"{v['id']}__{w}{'_dark' if theme == 'dark' else ''}"
    c, g = await page(b, side, w, theme, token, tape, log, errs, app_side=v.get("side", "trading"))
    try:
        await g.goto(f"http://localhost:{PORT[side]}/{v['url']}"); await settle(g)
        for a in v["new" if side == "new" else "do"]:
            await act(g, a); await settle(g, 250)
        await g.mouse.move(700 if w > 700 else 5, 2); await g.wait_for_timeout(120)
        facts = await g.evaluate("__facts()"); lay = await g.evaluate("__layout()"); axe = None
        if AXE:
            await g.evaluate(AXE); axe = await g.evaluate("axe.run(document,{resultTypes:['violations'],runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa','best-practice']}).then(r=>r.violations.map(v=>({id:v.id,impact:v.impact,nodes:v.nodes.map(n=>[n.target.join(' '),n.any.concat(n.all,n.none).map(x=>x.message).join(' ').slice(0,170),n.html.slice(0,140)])})))")
        if shot: await g.screenshot(path=str(out / f"{name}.png"))
        (out / f"{name}.json").write_text(json.dumps({"facts": facts, "layout": lay, "errors": errs, "requests": log, "axe": axe}, ensure_ascii=False))
        res[name] = {"ok": True, "errors": errs[:4], "overflow": lay["pageOverflow"], "clipped": len(lay["clipped"]), "covered": lay["covered"][:6], "nested": lay["nested"][:4], "tiny": len(lay["tiny"]), "requests": len(log), "s": round(time.time() - t0, 1)}
    except Exception as e:
        try: await g.screenshot(path=str(out / f"{name}.FAIL.png"))
        except Exception: pass
        res[name] = {"ok": False, "why": str(e)[:240], "errors": errs[:4]}
    await c.close()


def session():
    from app.auth.core import start_session
    from app.infrastructure.database.client import get_db
    from app.infrastructure.database.models import AuthUser
    db = get_db(); user = db.query(AuthUser).filter(AuthUser.name == "E2E drawings").first(); token = start_session(db, user, "127.0.0.1", "trading-ui"); db.commit(); db.close()
    return token


def end_sessions():
    from app.infrastructure.database.client import get_db
    from app.infrastructure.database.models import AuthSession
    db = get_db(); db.query(AuthSession).filter(AuthSession.user_agent == "trading-ui").delete(); db.commit(); db.close()


async def main():
    p = argparse.ArgumentParser(); p.add_argument("--side", default="new"); p.add_argument("--sizes", default="1440"); p.add_argument("--themes", default="light"); p.add_argument("--jobs", type=int, default=5)
    p.add_argument("--axe", help="path of axe.min.js: also list its accessibility faults"); p.add_argument("--no-shots", action="store_true"); p.add_argument("--tall", type=int, default=0, help="a window this high, to look at a whole long page (kept apart, never compared)"); p.add_argument("--quiet", action="store_true"); p.add_argument("ids", nargs="*"); a = p.parse_args()
    out = ROOT / (("before" if a.side == "base" else "after") if not a.tall else "tall");
    if a.axe: global AXE; AXE = pathlib.Path(a.axe).read_text()
    if a.tall: HEIGHT.update({int(w): a.tall for w in a.sizes.split(",")})
    out.mkdir(parents=True, exist_ok=True)
    todo = [v for v in VIEWS if not a.ids or any(v["id"] == i or (i.endswith("*") and v["id"].startswith(i[:-1])) for i in a.ids)]
    tape, res, token = Tape(), {}, session()
    try:
        async with async_playwright() as pw:
            b = await pw.chromium.launch(); sem = asyncio.Semaphore(a.jobs)

            async def go(v, w, t):
                async with sem: await one(b, a.side, v, w, t, token, tape, res, out, not a.no_shots)
            await asyncio.gather(*[go(v, int(w), t) for v in todo for w in a.sizes.split(",") for t in a.themes.split(",")]); await b.close()
    finally:
        end_sessions()
    bad = {k: r for k, r in res.items() if not r["ok"] or r["errors"]}
    if not a.quiet:
        for k, r in sorted(res.items()): print(k, json.dumps(r, ensure_ascii=False)[:420])
    print(f"{len(res)} views, {sum(not r['ok'] for r in res.values())} failed, {sum(bool(r.get('errors')) for r in res.values())} with console errors; {len(tape.fresh)} answers newly recorded; refused: {sorted(tape.refused)}")
    for k, r in bad.items(): print("  !", k, json.dumps(r)[:400])
if __name__ == "__main__":
    asyncio.run(main())
