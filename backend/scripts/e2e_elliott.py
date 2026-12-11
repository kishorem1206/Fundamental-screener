"""Browser check of the Elliott Wave tab (E3), the chart panel (E4), the Opportunity lists (E5), past readings (E6)
and triangles / double threes (E7), on the bench only.

Starts a bench backend on 3012 (network guard on) and the e2e dev server on 5184, signs in as a dedicated bench user,
drives the Technical Screener's Elliott Wave tab and a stock's detail with Playwright in the dark and the light theme
at 1440 wide, saves screenshots, then removes the session and stops both servers. Production (5174 → 3002) is never
touched; the bench database needs a stored Elliott scan (`python -m app.technical.elliott.scan` under bench_env).

    cd backend && scripts/e2e_elliott.sh            # all cases
    cd backend && scripts/e2e_elliott.sh X1 X2      # some cases

Writes report.json and screenshots to $E2E_OUT (default: a temporary folder, printed at the end).
"""
from __future__ import annotations

import json
import os
import re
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
EMAIL = "e2e-elliott@example.invalid"
OUT = Path(os.environ.get("E2E_OUT") or tempfile.mkdtemp(prefix="e2e-elliott-"))
OUT.mkdir(parents=True, exist_ok=True)
WANT = set(a.upper() for a in sys.argv[1:])
report: dict = {"cases": {}, "errors": [], "out": str(OUT)}
# the research wording: these phrases say what a reading is not; anything else saying buy/sell/target/stop is a fault
ALLOWED = ("not buy or sell calls", "not a buy or sell call", "not targets or stops")
BANNED = re.compile(r"\b(buy|sell|entry|stop[- ]loss|target)s?\b", re.I)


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


def table(page):
    return page.locator('section[aria-label="Elliott Wave counts"]')


def wording(text: str) -> list[str]:
    t = text.lower()
    for a in ALLOWED:
        t = t.replace(a, "")
    return sorted(set(m.group(0) for m in BANNED.finditer(t)))


def open_tab(page, theme: str) -> None:
    page.goto(f"http://localhost:{UI}/?section=technical&tab=elliott")
    page.evaluate(f"() => localStorage.setItem('screener-theme', '{theme}')")
    page.reload()
    table(page).locator("tbody tr").first.wait_for(timeout=60000)
    page.wait_for_timeout(600)


@case("X1")
def x1_tab_loads_filters_and_views(page):
    """The tab: counters, the table, the timeframe switch, a direction filter and a preset."""
    open_tab(page, "dark")
    rows = table(page).locator("tbody tr")
    n = rows.count()
    assert n > 10, f"only {n} rows"
    assert page.get_by_role("group", name="Counters").count() or page.locator("text=Wave 3 setups").count()
    page.screenshot(path=str(OUT / "tab_dark.png"))
    # rising structures only: every count cell shows ↑
    page.get_by_label("Direction").select_option("up")
    page.wait_for_timeout(400)
    counts = table(page).locator("tbody tr td:nth-child(3)").all_inner_texts()[:40]
    assert counts and all("↑" in c for c in counts if c.strip() not in ("—", "No count")), counts[:5]
    page.get_by_label("Direction").select_option("")
    # the Wave 3 preset: every row's count is wave 3
    page.locator('div[aria-label="Presets"] button', has_text="Wave 3 setups").click()
    page.wait_for_timeout(400)
    w3 = table(page).locator("tbody tr td:nth-child(3)").all_inner_texts()[:40]
    assert w3 and all(c.startswith("Wave 3") for c in w3), w3[:5]
    page.locator('div[aria-label="Presets"] button', has_text="All counts").click()
    # the weekly timeframe
    page.get_by_role("group", name="Timeframe", exact=True).get_by_role("button", name="1W").click()
    page.wait_for_timeout(400)
    head = table(page).locator("thead").inner_text()
    assert "Count (1W)" in head, head
    page.get_by_role("group", name="Timeframe", exact=True).get_by_role("button", name="1D").click()
    bad = wording(page.locator("body").inner_text())
    assert not bad, f"wording: {bad}"
    return {"rows": n}


@case("X2")
def x2_detail(page):
    """A stock's detail: the timeframe strip, the chart with the count, where it fails, alternates and rejected."""
    open_tab(page, "dark")
    page.get_by_label("Symbol or name").fill("SBIN")
    page.wait_for_timeout(400)
    table(page).locator("tbody tr").first.click()
    dlg = page.get_by_role("dialog", name=re.compile("Elliott Wave"))
    dlg.wait_for(timeout=20000)
    chart = dlg.locator('svg[aria-label="Elliott count on the candles"]')
    chart.wait_for(timeout=30000)
    page.wait_for_timeout(500)
    text = dlg.inner_text()
    for s in ("Where the count fails", "Rules (any break drops the count)", "Fibonacci relationships", "Alternates", "Rejected", "Ranking: sum of parts"):
        assert s.lower() in text.lower(), s           # (section headings are set in capitals)
    assert dlg.locator('g[aria-label="Invalidation"]').count() == 1
    labels = chart.locator("text").all_text_contents()    # (SVG text has no innerText)
    assert any(t.strip("()? ") in ("1", "A", "2", "B", "3", "C") for t in labels), labels[:20]
    page.screenshot(path=str(OUT / "detail_dark.png"), full_page=False)
    # switch to the weekly count
    dlg.get_by_role("button", name="1W", exact=True).first.click()
    page.wait_for_timeout(1500)
    dlg.locator('svg[aria-label="Elliott count on the candles"]').wait_for(timeout=30000)
    bad = wording(text)
    assert not bad, f"wording: {bad}"
    page.keyboard.press("Escape")
    page.wait_for_timeout(300)
    assert page.get_by_role("dialog", name=re.compile("Elliott Wave")).count() == 0


@case("X3")
def x3_open_in_chart(page):
    """Open in chart: the chart tab opens on the stock."""
    open_tab(page, "dark")
    page.get_by_label("Symbol or name").fill("SBIN")
    page.wait_for_timeout(400)
    table(page).locator("tbody tr").first.click()
    dlg = page.get_by_role("dialog", name=re.compile("Elliott Wave"))
    dlg.wait_for(timeout=20000)
    dlg.get_by_role("button", name="Open in chart").click()
    page.wait_for_function("() => location.search.includes('tab=chart') && location.search.includes('symbol=SBIN')", timeout=20000)


@case("X5")
def x5_chart_panel_and_draw(page):
    """E4: Open in chart opens the Elliott panel with the count on the chart; Draw on chart places the wave and its
    Fibonacci tool as ordinary drawings (removed again by the run's cleanup)."""
    open_tab(page, "dark")
    page.get_by_label("Symbol or name").fill("SBIN")
    page.wait_for_timeout(400)
    table(page).locator("tbody tr").first.click()
    dlg = page.get_by_role("dialog", name=re.compile("Elliott Wave"))
    dlg.wait_for(timeout=20000)
    dlg.get_by_role("button", name="Open in chart").click()
    panel = page.locator('aside[aria-label="Elliott Wave"]')
    panel.wait_for(timeout=30000)
    panel.get_by_text("Where the count fails").wait_for(timeout=30000)
    text = panel.inner_text()
    assert "From the scan of" in text and "fibonacci relationships" in text.lower(), text[:400]
    bad = wording(text)
    assert not bad, f"wording: {bad}"
    page.wait_for_timeout(1200)
    page.screenshot(path=str(OUT / "chart_dark.png"))
    # the panel's timeframe strip switches the chart
    panel.get_by_role("button", name=re.compile("^1W")).click()
    page.wait_for_function("() => location.search.includes('tf=1W')", timeout=20000)
    panel.get_by_text("Where the count fails").wait_for(timeout=30000)
    before = page.evaluate("async () => (await (await fetch('/api/technical/chart/drawings?symbol=SBIN')).json()).drawings.length")
    panel.get_by_role("button", name="Draw on chart").click()
    panel.get_by_text(re.compile("^Drawn:")).wait_for(timeout=10000)
    page.wait_for_timeout(1500)
    kinds = page.evaluate("async () => (await (await fetch('/api/technical/chart/drawings?symbol=SBIN')).json()).drawings.map((d) => d.kind)")
    assert len(kinds) >= before + 1 and any(k.startswith("elliott_") for k in kinds), kinds
    page.screenshot(path=str(OUT / "chart_drawn_dark.png"))
    return {"drawings": kinds}


@case("X6")
def x6_opportunity_lists(page):
    """E5: the Elliott & Fibonacci group on the Opportunity dashboard, a list's columns and a stock's parts."""
    page.goto(f"http://localhost:{UI}/?section=technical&tab=dashboard")
    page.get_by_role("button", name=re.compile(r"^Wave 2 in zone · 1D")).first.wait_for(timeout=90000)
    page.get_by_role("button", name=re.compile(r"^Wave 2 in zone · 1D")).first.click()
    grp = page.get_by_role("group", name="Elliott & Fibonacci lists")
    grp.wait_for(timeout=20000)
    for short in ("Wave 2 in zone", "Wave 4 in zone", "Early wave 3", "Correction completing", "Fib confluence 3+"):
        assert grp.get_by_role("button", name=re.compile(re.escape(short))).count() == 1, short
    grp.get_by_role("button", name=re.compile("Early wave 3")).click()
    page.get_by_role("columnheader", name=re.compile("Fails at")).first.wait_for(timeout=20000)
    page.wait_for_timeout(600)
    page.screenshot(path=str(OUT / "opportunities_dark.png"))
    page.locator("#grp-elliott table tbody tr").first.click()
    page.get_by_text("Count fit (structure)").first.wait_for(timeout=20000)
    text = page.locator("body").inner_text()
    low = text.lower()                    # the Elliott card only (the shared reward:risk card beside it is every list's)
    bad = wording(text[low.find("why it is on early wave 3"):low.find("setup quality")])
    page.screenshot(path=str(OUT / "opportunity_detail_dark.png"))
    assert not bad, f"wording: {bad}"


@case("X7")
def x7_past_readings(page):
    """E6: the tab's "How past readings went" card, both timeframes, and the line in a stock's detail."""
    open_tab(page, "dark")
    card = page.locator('section[aria-label="How past readings went"]')
    card.scroll_into_view_if_needed(timeout=20000)
    card.locator("tbody tr").first.wait_for(timeout=20000)
    text = card.inner_text()
    assert "not used to set any rule" in text.lower() and "Chance %" in text and "Wave 2 at its zone" in text, text[:300]
    n1 = card.locator("tbody tr").count()
    card.get_by_role("button", name="1W", exact=True).click()
    page.wait_for_timeout(300)
    assert card.locator("tbody tr").count() >= 1
    card.get_by_label("History group").select_option("zone:3+")
    page.wait_for_timeout(300)
    bad = wording(card.inner_text())
    assert not bad, f"wording: {bad}"
    card.scroll_into_view_if_needed()
    page.screenshot(path=str(OUT / "past_readings_dark.png"))
    return {"rows_1d_all": n1}


@case("X8")
def x8_triangle_and_double_three(page, found):
    """E7: a stock whose daily count lists a contracting triangle or a double three among its alternates (found in the
    bench scan): the detail names the pattern and the chart labels its waves."""
    assert found, "no stock on the bench has a triangle or double-three alternate on 1D"
    sym, pattern = found
    name = {"triangle": "contracting triangle", "double_three": "double three"}[pattern]
    open_tab(page, "dark")
    page.get_by_label("Stock universe").select_option("ALL")          # the stock may sit outside the Nifty 500
    page.get_by_label("Symbol or name").fill(sym)
    page.wait_for_timeout(400)
    table(page).locator("tbody tr").first.click()
    dlg = page.get_by_role("dialog", name=re.compile("Elliott Wave"))
    chart = dlg.locator('svg[aria-label="Elliott count on the candles"]')
    chart.wait_for(timeout=30000)
    page.wait_for_timeout(500)
    text = dlg.inner_text()
    assert name in text, f"{name} not named in {sym}'s detail"
    labels = [t.strip("()? ") for t in chart.locator("text").all_text_contents()]
    want = {"D", "E"} if pattern == "triangle" else {"W", "X", "Y"}
    assert want & set(labels), labels[:30]
    bad = wording(text)
    assert not bad, f"wording: {bad}"
    page.screenshot(path=str(OUT / f"{pattern}_dark.png"))
    page.keyboard.press("Escape")
    return {"symbol": sym, "pattern": pattern}


@case("X4")
def x4_light_theme(page):
    """The light theme: the tab and the detail."""
    open_tab(page, "light")
    assert page.evaluate("() => document.documentElement.dataset.theme") == "light"
    page.screenshot(path=str(OUT / "tab_light.png"))
    table(page).locator("tbody tr").first.click()
    dlg = page.get_by_role("dialog", name=re.compile("Elliott Wave"))
    dlg.locator('svg[aria-label="Elliott count on the candles"]').wait_for(timeout=30000)
    page.wait_for_timeout(500)
    page.screenshot(path=str(OUT / "detail_light.png"))
    page.evaluate("() => localStorage.setItem('screener-theme', 'dark')")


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
        if not db.execute(text("select 1 from elliott_scan limit 1")).first():
            raise SystemExit("no Elliott scan on the bench: run `python -m app.technical.elliott.scan` under bench_env first")
        user = db.query(AuthUser).filter(AuthUser.email == EMAIL).first()
        if user is None:
            db.execute(text("insert into auth_users (email, name, role, status, can_use_ai, must_change_password, signup_method, created_at) "
                            "values (:e, 'E2E Elliott', 'admin', 'active', false, false, 'admin', now())"), {"e": EMAIL})
            db.commit()
            user = db.query(AuthUser).filter(AuthUser.email == EMAIL).first()
        token = start_session(db, user, "127.0.0.1", "e2e-elliott"); db.commit()
        # X8's stock: a liquid name whose daily count has a triangle (else a double three) among its alternates
        found = None
        for pattern in ("triangle", "double_three"):
            row = db.execute(text("select s.symbol from elliott_scan e join stocks s on s.id = e.stock_id "
                                  "where e.timeframe = '1D' and e.status = 'OK' and e.reading::jsonb -> 'alternates' @> cast(:p as jsonb) "
                                  "order by e.total desc nulls last limit 1"), {"p": json.dumps([{"pattern": pattern}])}).first()
            if row:
                found = (row[0], pattern)
                break

        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch()
            ctx = b.new_context(viewport={"width": 1440, "height": 950})
            ctx.add_cookies([{"name": COOKIE, "value": token, "domain": "localhost", "path": "/"}])
            ctx.route("**/*", lambda r: r.continue_() if r.request.url.startswith(("http://localhost", "http://127.0.0.1", "data:", "blob:")) else r.abort())
            page = ctx.new_page()
            page.on("pageerror", lambda e: report["errors"].append(f"pageerror: {str(e)[:300]}"))
            x1_tab_loads_filters_and_views(page)
            x2_detail(page)
            x3_open_in_chart(page)
            x4_light_theme(page)
            x5_chart_panel_and_draw(page)
            x6_opportunity_lists(page)
            x7_past_readings(page)
            x8_triangle_and_double_three(page, found)
            b.close()
    finally:
        if user is not None:
            db.execute(text("delete from chart_drawings where user_id = :u"), {"u": user.id})   # X5's drawings
            db.query(AuthSession).filter(AuthSession.user_agent == "e2e-elliott").delete()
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
    print(json.dumps(report, indent=1))
    return 0 if ok and not report["errors"] else 1


if __name__ == "__main__":
    sys.exit(main())
