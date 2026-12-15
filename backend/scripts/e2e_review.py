"""Browser check of the review queue on Portfolio → Reconciliation (T2) and its banner on the Tradebook page, on the
bench only.

Starts a bench backend on 3012 (network guard on) and the e2e dev server on 5184, signs in as the bench copy of the
person given (--user, default 12), shows the review in the dark and the light theme at 1440 wide, then approves the
renames, the demerger (at the cost share typed into its field), the IPO allotments (prices typed where NSE has
none) and rejects the buybacks, through the page, and checks the page then reconciles. Saves screenshots, removes
the session and stops both servers. Production (5174 → 3002) is never touched. The bench person must have
proposals waiting (an import with nothing approved).

    cd backend && scripts/e2e_review.sh --user 12 --cost-share 68.8503 --ipo TATACAP=326

Writes report.json and screenshots to $E2E_OUT (default: a temporary folder, printed at the end).
"""
from __future__ import annotations

import argparse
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
OUT = Path(os.environ.get("E2E_OUT") or tempfile.mkdtemp(prefix="e2e-review-"))
OUT.mkdir(parents=True, exist_ok=True)
report: dict = {"cases": {}, "errors": [], "out": str(OUT)}


def case(name: str):
    def wrap(fn):
        def run(*a):
            t0 = time.time()
            try:
                detail = fn(*a)
                report["cases"][name] = {"ok": True, "s": round(time.time() - t0, 1), **({"detail": detail} if detail else {})}
            except Exception as exc:  # noqa: BLE001 — one case failing must not stop the others
                report["cases"][name] = {"ok": False, "s": round(time.time() - t0, 1), "error": f"{type(exc).__name__}: {exc}"[:600]}
                try:
                    a[0].screenshot(path=str(OUT / f"{name}_failed.png"), full_page=True)
                except Exception:  # noqa: BLE001
                    pass
            print(f"{name}: {'ok' if report['cases'][name]['ok'] else 'FAILED ' + report['cases'][name]['error']}", flush=True)
        return run
    return wrap


def wait_http(url: str, seconds: int = 120) -> None:
    end = time.time() + seconds
    while time.time() < end:
        try:
            urllib.request.urlopen(url, timeout=3)
            return
        except Exception as exc:  # noqa: BLE001
            if getattr(exc, "code", None):
                return                                   # any HTTP answer means it is up
            time.sleep(1)
    raise RuntimeError(f"{url} did not answer")


def open_page(page, pf_page: str, theme: str) -> None:
    page.goto(f"http://localhost:{UI}/?section=portfolio")
    page.evaluate(f"() => {{ localStorage.setItem('screener-theme', '{theme}'); localStorage.setItem('pf-page', '{pf_page}'); }}")
    page.reload()
    page.wait_for_timeout(800)


TITLE = re.compile(r"^To review · \d+", re.I)


def review(page):
    return page.locator("div.pf-card", has=page.get_by_text(TITLE)).first


def message(page, expect: str) -> str:
    """The page's message once it says `expect` (an earlier action's message stays until replaced)."""
    box = page.locator('[role="status"], [role="alert"]').filter(has_text=re.compile(expect, re.I)).first
    box.wait_for(timeout=60000)
    return box.inner_text()


@case("R1")
def r1_dark(page, expected: int):
    open_page(page, "reconciliation", "dark")
    card = review(page)
    card.wait_for(timeout=90000)
    title = card.get_by_text(TITLE).inner_text()
    assert title.lower() == f"to review · {expected}", title
    assert card.get_by_text("Nothing here changes P&L, FIFO or tax until you approve it", exact=False).count() == 1
    page.screenshot(path=str(OUT / "R1_review_dark.png"), full_page=True)
    for kind in ("DEMERGER", "IPO", "BUYBACK"):              # each kind of card, close up
        el = page.locator(f"[id^='review-{kind}']").first
        if el.count():
            el.scroll_into_view_if_needed()
            el.screenshot(path=str(OUT / f"R1_card_{kind.lower()}.png"))
    return title


@case("R2")
def r2_light(page, expected: int):
    open_page(page, "reconciliation", "light")
    review(page).wait_for(timeout=90000)
    page.screenshot(path=str(OUT / "R2_review_light.png"), full_page=True)
    bg = page.evaluate("() => getComputedStyle(document.body).backgroundColor")
    return {"body": bg}


@case("R3")
def r3_tradebook_banner(page, expected: int):
    open_page(page, "tradebook", "dark")
    banner = page.get_by_text(re.compile(rf"^{expected} items? to review$")).first
    banner.wait_for(timeout=60000)
    page.screenshot(path=str(OUT / "R3_tradebook_banner.png"))
    page.get_by_role("button", name="Open the review").click()
    review(page).wait_for(timeout=90000)


@case("R4")
def r4_exception_links_to_proposal(page, _expected: int):
    link = page.get_by_role("button", name="proposed in the review above").first
    link.wait_for(timeout=30000)
    link.click()
    page.wait_for_timeout(800)


@case("R5")
def r5_approve_renames(page, _expected: int):
    btn = page.get_by_role("button", name=re.compile(r"^Approve all \d+ renames$"))
    btn.click()
    text = message(page, r"renames approved")
    return text


@case("R6")
def r6_demerger(page, _expected: int, cost_share: str):
    card = page.locator("[id^='review-DEMERGER']").first
    card.wait_for(timeout=60000)
    field = card.locator("label", has_text=re.compile(r"^Cost \w+ keeps %")).locator("input")
    field.fill(cost_share)
    card.get_by_text("buy dates stay the original ones", exact=False).wait_for(timeout=5000)
    card.get_by_role("button", name="Approve").click()
    text = message(page, r"Demerger for \w+ approved")
    return text


@case("R7")
def r7_ipos(page, _expected: int, prices: dict[str, str]):
    done = []
    for _ in range(12):
        card = page.locator("[id^='review-IPO']").first
        if not card.count():
            break
        sym = card.get_attribute("id").split("-")[-1]
        price = card.locator("label", has_text="Allotment price").locator("input")
        if sym in prices:
            price.fill(prices[sym])
        if not price.input_value():
            raise AssertionError(f"{sym}: no price from NSE and none given (--ipo {sym}=…)")
        card.get_by_role("button", name="Approve").click()
        value = price.input_value()
        message(page, rf"IPO allotment for {sym} approved")
        done.append(f"{sym}@{value}")
        page.wait_for_timeout(1200)
    return done


@case("R8")
def r8_buybacks_not_tendered(page, _expected: int):
    done = []
    for _ in range(6):
        card = page.locator("[id^='review-BUYBACK']").first
        if not card.count():
            break
        sym = card.get_attribute("id").split("-")[2]
        card.get_by_role("button", name="I did not tender").click()
        message(page, rf"Buyback for {sym} rejected")
        done.append(sym)
        page.wait_for_timeout(1200)
    return done


@case("R9")
def r9_reconciles(page, _expected: int):
    page.reload()
    page.wait_for_timeout(800)
    card = review(page)
    card.wait_for(timeout=90000)
    card.get_by_text("Nothing waiting for a decision.").wait_for(timeout=30000)
    page.get_by_text("Everything reconciles", exact=False).wait_for(timeout=30000)
    card.get_by_role("button", name=re.compile(r"Show decided events")).click()
    page.wait_for_timeout(400)
    page.screenshot(path=str(OUT / "R9_reconciled_dark.png"), full_page=True)
    open_page(page, "reconciliation", "light")
    review(page).get_by_role("button", name=re.compile(r"Show decided events")).click()
    page.wait_for_timeout(400)
    page.screenshot(path=str(OUT / "R9_reconciled_light.png"), full_page=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--user", type=int, default=12)
    ap.add_argument("--cost-share", default="68.8503", help="the demerger's cost share typed into the page (%)")
    ap.add_argument("--ipo", action="append", default=[], help="SYMBOL=PRICE for an IPO NSE has no price for")
    args = ap.parse_args()
    prices = dict(x.split("=", 1) for x in args.ipo)

    env = {**os.environ, "PUBLIC_URL": f"http://localhost:{UI}"}
    logs = open(OUT / "backend.log", "w"), open(OUT / "vite.log", "w")
    api = subprocess.Popen([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(HERE)!r}); import e2e_guard; e2e_guard.install(); "
                            f"import uvicorn; uvicorn.run('app.main:app', host='127.0.0.1', port={API}, log_level='warning')"],
                           cwd=BACKEND, env=env, stdout=logs[0], stderr=subprocess.STDOUT)
    ui = subprocess.Popen(["npx", "vite", "--config", "vite.e2e.config.ts", "--mode", "e2e"], cwd=FRONTEND, stdout=logs[1], stderr=subprocess.STDOUT)
    from app.auth.core import COOKIE, start_session
    from app.infrastructure.database.client import get_db
    from app.infrastructure.database.models import AuthSession, AuthUser
    from app.portfolio import review as rv
    db = get_db()
    try:
        wait_http(f"http://127.0.0.1:{API}/api/auth/me"); wait_http(f"http://localhost:{UI}/")
        user = db.get(AuthUser, args.user)
        if user is None:
            raise SystemExit(f"no user {args.user} on the bench")
        expected = rv.proposals(db, args.user)["total"]
        if not expected:
            raise SystemExit("nothing to review on the bench: import a tradebook with nothing approved first")
        token = start_session(db, user, "127.0.0.1", "e2e-review"); db.commit()

        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch()
            ctx = b.new_context(viewport={"width": 1440, "height": 950})
            ctx.add_cookies([{"name": COOKIE, "value": token, "domain": "localhost", "path": "/"}])
            ctx.route("**/*", lambda r: r.continue_() if r.request.url.startswith(("http://localhost", "http://127.0.0.1", "data:", "blob:")) else r.abort())
            page = ctx.new_page()
            page.on("pageerror", lambda e: report["errors"].append(f"pageerror: {str(e)[:300]}"))
            r1_dark(page, expected)
            r2_light(page, expected)
            r3_tradebook_banner(page, expected)
            r4_exception_links_to_proposal(page, expected)
            r5_approve_renames(page, expected)
            r6_demerger(page, expected, args.cost_share)
            r7_ipos(page, expected, prices)
            r8_buybacks_not_tendered(page, expected)
            r9_reconciles(page, expected)
            b.close()
    finally:
        db.query(AuthSession).filter(AuthSession.user_agent == "e2e-review").delete()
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
