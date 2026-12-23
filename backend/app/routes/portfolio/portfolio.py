"""Portfolio, per person: holdings, analysis, Broker settings (their own Kite Connect app with
the day's session, Dhan / Upstox / Groww tokens, a Google Sheet tradebook, INDmoney's sign-in), tradebook CSV,
holdings CSV, manual entries, settings. Read only towards every broker."""
import secrets
from datetime import datetime, timezone

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from app.auth import CurrentUser, current_user
from app.auth.vault import VaultError
from app.config import config
from app.infrastructure.database.client import get_db
from app.infrastructure.database.models import PortfolioHolding, PortfolioPosition, PortfolioTrade
from app.portfolio import analysis, connections, importers, tradebook
from app.portfolio.brokers import BROKERS

router = APIRouter(prefix="/api/portfolio")

_KITE_STATE = "kss_kite_state"
_KITE_BACK = "kss_kite_back"   # the F&O page the login was started from
_INDMONEY_STATE = "kss_indmoney_state"


class KiteKeys(BaseModel):
    api_key: str | None = Field(None, max_length=100)
    api_secret: str | None = Field(None, max_length=200)


class Token(BaseModel):
    token: str = Field(..., min_length=8, max_length=4000)


class Sheet(BaseModel):
    url: str = Field(..., max_length=500)
    tab: str | None = Field(None, max_length=100)


def _fail(exc: Exception) -> HTTPException:
    if isinstance(exc, VaultError):
        return HTTPException(500, f"Saved keys cannot be read: {exc}")
    return HTTPException(400, str(exc))


@router.get("")
def get_portfolio(user: CurrentUser = Depends(current_user)):
    db = get_db()
    try:
        return analysis.analyse(db, user.id)
    finally:
        db.close()


# ── Broker settings ───────────────────────────────────────────────────────────

def kite_redirect_url() -> str:
    return f"{config.public_url.rstrip('/')}/api/portfolio/broker/kite/callback"


@router.get("/connections")
def get_connections(user: CurrentUser = Depends(current_user)):
    db = get_db()
    try:
        return {"connections": connections.overview(db, user.id), "kite_redirect_url": kite_redirect_url(),
                "brokers": {k: b for k, b in BROKERS.items()}}
    except VaultError as exc:
        raise _fail(exc)
    finally:
        db.close()


@router.put("/broker/kite/keys")
def save_kite_keys(body: KiteKeys, user: CurrentUser = Depends(current_user)):
    db = get_db()
    try:
        connections.save_kite_keys(db, user.id, (body.api_key or "").strip() or None, (body.api_secret or "").strip() or None)
        return connections.describe(connections.get(db, user.id, "KITE"), "KITE")
    except (connections.ConnectError, VaultError) as exc:
        raise _fail(exc)
    finally:
        db.close()


@router.get("/broker/kite/login")
def kite_login(back: str | None = Query(None, max_length=300), user: CurrentUser = Depends(current_user)):
    """Sends the browser to Zerodha's own login page for the person's app. `back`: the F&O page to return to, as its query."""
    state = secrets.token_urlsafe(24)
    db = get_db()
    try:
        url = connections.kite_login_url(db, user.id, state)
    except (connections.ConnectError, VaultError) as exc:
        return _back("kite_failed", str(exc))
    finally:
        db.close()
    response = RedirectResponse(url, status_code=303)
    response.set_cookie(_KITE_STATE, state, max_age=600, httponly=True, secure=config.public_url.startswith("https://"),
                        samesite="lax", path="/api/portfolio/broker/kite")
    if back and _fno_page(back):
        response.set_cookie(_KITE_BACK, _fno_page(back), max_age=600, httponly=True, secure=config.public_url.startswith("https://"),
                            samesite="lax", path="/api/portfolio/broker/kite")
    else:
        response.delete_cookie(_KITE_BACK, path="/api/portfolio/broker/kite")
    return response


def _fno_page(query: str) -> str | None:
    """Only the names the F&O pages use, so the address cannot lead anywhere else."""
    from urllib.parse import parse_qsl, urlencode

    kept = {k: v for k, v in parse_qsl(query) if k == "fno" or k.startswith("fno_")}
    return urlencode({"section": "fno", **kept}) if kept else None


def _back(outcome: str, message: str | None = None, page: str | None = None) -> RedirectResponse:
    from urllib.parse import urlencode

    if page and (page := _fno_page(page)):
        return RedirectResponse(f"{config.public_url.rstrip('/')}/?{page}&{urlencode({'broker': outcome, **({'message': message[:200]} if message else {})})}", status_code=303)
    query = {"section": "portfolio", "broker": outcome, **({"message": message[:200]} if message else {})}
    return RedirectResponse(f"{config.public_url.rstrip('/')}/?{urlencode(query)}", status_code=303)


@router.get("/broker/kite/callback")
def kite_callback(request: Request, request_token: str | None = None, status: str | None = None, state: str | None = None,
                  user: CurrentUser = Depends(current_user)):
    """Zerodha sends the person back here after they log in: swap the one-time token for the day's session, then import."""
    expected, page = request.cookies.get(_KITE_STATE), request.cookies.get(_KITE_BACK)
    if status != "success" or not request_token:
        return _back("kite_failed", "Zerodha did not complete the login", page)
    if not state or not expected or not secrets.compare_digest(state, expected):
        return _back("kite_failed", "That login link expired; press Login with Kite again", page)
    db = get_db()
    try:
        summary = connections.finish_kite_login(db, user.id, request_token)
    except Exception as exc:  # noqa: BLE001 — every failure goes back to the page with its reason
        return _back("kite_failed", str(exc), page)
    finally:
        db.close()
    response = _back("kite_ok", f"Imported {summary['holdings']} holdings, {summary['funds']} funds, {summary['positions']} positions "
                                f"and {summary['trades_today']} of today's trades", page)
    response.delete_cookie(_KITE_STATE, path="/api/portfolio/broker/kite")
    response.delete_cookie(_KITE_BACK, path="/api/portfolio/broker/kite")
    return response


@router.post("/broker/kite/import")
def kite_import(user: CurrentUser = Depends(current_user)):
    db = get_db()
    try:
        return connections.import_kite(db, user.id)
    except (connections.ConnectError, VaultError) as exc:
        raise _fail(exc)
    finally:
        db.close()


@router.get("/broker/kite/live")
def kite_live_prices(user: CurrentUser = Depends(current_user)):
    """Kite's own last prices for the holdings and open positions (about every 30 seconds at Kite's end);
    source null when not logged in to Kite."""
    from app.portfolio import kite_live

    db = get_db()
    try:
        return kite_live.prices(db, user.id)
    finally:
        db.close()


@router.post("/broker/kite/refresh")
def kite_refresh(user: CurrentUser = Depends(current_user)):
    """While the portfolio is open: import again if logged in to Kite and the last import is over 30 minutes old."""
    db = get_db()
    try:
        return connections.keep_kite_fresh(db, user.id)
    except VaultError as exc:
        raise _fail(exc)
    finally:
        db.close()


@router.delete("/broker/kite/session")
def kite_logout(user: CurrentUser = Depends(current_user)):
    db = get_db()
    try:
        return {"ended": connections.end_kite_session(db, user.id)}
    finally:
        db.close()


@router.get("/broker/indmoney/login")
def indmoney_login(user: CurrentUser = Depends(current_user)):
    """Sends the browser to INDmoney's own sign-in page (read access to the person's portfolio only)."""
    from app.portfolio import indmoney

    db = get_db()
    try:
        url, state = indmoney.login_url(db, user.id)
    except (indmoney.IndmoneyError, VaultError) as exc:
        return _back("indmoney_failed", str(exc))
    finally:
        db.close()
    response = RedirectResponse(url, status_code=303)
    response.set_cookie(_INDMONEY_STATE, state, max_age=600, httponly=True, secure=config.public_url.startswith("https://"),
                        samesite="lax", path="/api/portfolio/broker/indmoney")
    return response


@router.get("/broker/indmoney/callback")
def indmoney_callback(request: Request, code: str | None = None, state: str | None = None, error: str | None = None,
                      error_description: str | None = None, user: CurrentUser = Depends(current_user)):
    """INDmoney sends the person back here: swap the code for tokens, then read their US shares and crypto."""
    from app.portfolio import indmoney

    expected = request.cookies.get(_INDMONEY_STATE)
    if error or not code:
        return _back("indmoney_failed", error_description or error or "INDmoney did not complete the sign-in")
    if not state or not expected or not secrets.compare_digest(state, expected):
        return _back("indmoney_failed", "That sign-in link expired; press Connect INDmoney again")
    db = get_db()
    try:
        s = indmoney.finish_login(db, user.id, state, code)
    except Exception as exc:  # noqa: BLE001 — every failure goes back to the page with its reason
        return _back("indmoney_failed", str(exc))
    finally:
        db.close()
    response = _back("indmoney_ok", f"Connected INDmoney: {s['us_shares']} US holdings and {s['crypto']} crypto lines, worth ₹{s['value']:,.0f}")
    response.delete_cookie(_INDMONEY_STATE, path="/api/portfolio/broker/indmoney")
    return response


@router.post("/broker/indmoney/import")
def indmoney_import(user: CurrentUser = Depends(current_user)):
    from app.portfolio import indmoney

    db = get_db()
    try:
        return indmoney.import_holdings(db, user.id)
    except (indmoney.IndmoneyError, VaultError) as exc:
        raise _fail(exc)
    finally:
        db.close()


@router.put("/broker/{kind}/token")
def save_broker_token(kind: str, body: Token, user: CurrentUser = Depends(current_user)):
    db = get_db()
    try:
        connections.save_token(db, user.id, kind.upper(), body.token)
        return connections.describe(connections.get(db, user.id, kind.upper()), kind.upper())
    except (connections.ConnectError, VaultError) as exc:
        raise _fail(exc)
    finally:
        db.close()


@router.put("/broker/gsheet")
def save_sheet(body: Sheet, user: CurrentUser = Depends(current_user)):
    db = get_db()
    try:
        connections.save_sheet(db, user.id, body.url, body.tab)
        return connections.describe(connections.get(db, user.id, "GSHEET"), "GSHEET")
    except tradebook.TradebookError as exc:
        raise HTTPException(400, str(exc))
    finally:
        db.close()


@router.post("/broker/{kind}/import")
def broker_import(kind: str, user: CurrentUser = Depends(current_user)):
    kind = kind.upper()
    db = get_db()
    try:
        if kind == "GSHEET":
            return connections.import_sheet(db, user.id)
        if kind in BROKERS:
            return connections.import_broker(db, user.id, kind)
        raise HTTPException(404, f"unknown source {kind}")
    except (connections.ConnectError, VaultError) as exc:
        raise _fail(exc)
    finally:
        db.close()


@router.delete("/broker/{kind}")
def remove_connection(kind: str, user: CurrentUser = Depends(current_user)):
    """Forgets the saved key, secret, token or sheet link (and ends a Kite session)."""
    db = get_db()
    try:
        return {"removed": connections.remove(db, user.id, kind.upper())}
    finally:
        db.close()


# ── Tradebook ─────────────────────────────────────────────────────────────────

class TradebookFile(BaseModel):
    name: str = Field(..., max_length=300)
    text: str = Field(..., max_length=20_000_000)


class TradebookFiles(BaseModel):
    files: list[TradebookFile] = Field(..., min_length=1, max_length=20)


def _files(body: TradebookFiles) -> list[tuple[str, bytes]]:
    return [(f.name, f.text.encode("utf-8")) for f in body.files]


@router.post("/tradebook/import/preview")
def tradebook_preview(body: TradebookFiles, user: CurrentUser = Depends(current_user)):
    """What importing these Kite tradebook CSVs would do: new, already stored, rejected, conflicts, and the
    per-stock reconciliation report. Writes nothing."""
    from app.portfolio import trade_import

    db = get_db()
    try:
        return trade_import.preview(db, user.id, _files(body))
    except trade_import.ImportError_ as exc:
        raise HTTPException(400, str(exc))
    finally:
        db.close()


@router.post("/tradebook/import")
def tradebook_import(body: TradebookFiles, user: CurrentUser = Depends(current_user)):
    """Import the Kite tradebook CSVs: only trades not already stored are added, all in one transaction."""
    from app.portfolio import trade_import

    db = get_db()
    try:
        return trade_import.commit(db, user.id, _files(body))
    except trade_import.ImportError_ as exc:
        raise HTTPException(400, str(exc))
    finally:
        db.close()


# ── Reconciliation: opening lots and the FIFO ledger ─────────────────────────

class OpeningLot(BaseModel):
    symbol: str = Field(..., max_length=40)
    isin: str | None = Field(None, max_length=20)
    source_type: str = Field(..., max_length=30)
    quantity: float
    price: float | None = None
    cost_unknown: bool = False
    acquired_on: str = Field(..., max_length=10)
    credited_on: str | None = Field(None, max_length=10)
    notes: str | None = Field(None, max_length=1000)


@router.get("/reconciliation")
def reconciliation(user: CurrentUser = Depends(current_user)):
    """Exceptions (sales with no purchase, shares held but never bought, lots of unknown cost), the
    opening lots, and their audit trail."""
    from app.infrastructure.database.models import PortfolioFifoRebuild
    from app.portfolio import fifo_ledger, reconcile

    db = get_db()
    try:
        if not db.query(PortfolioFifoRebuild.id).filter(PortfolioFifoRebuild.user_id == user.id).first():
            fifo_ledger.rebuild(db, user.id, "first look")
        return reconcile.overview(db, user.id)
    finally:
        db.close()


@router.post("/opening-lots")
def opening_lot_add(body: OpeningLot, user: CurrentUser = Depends(current_user)):
    from app.portfolio import reconcile

    db = get_db()
    try:
        return reconcile.create_lot(db, user.id, body.model_dump())
    except reconcile.ReconcileError as exc:
        raise HTTPException(400, str(exc))
    finally:
        db.close()


@router.put("/opening-lots/{lot_id}")
def opening_lot_edit(lot_id: int, body: OpeningLot, user: CurrentUser = Depends(current_user)):
    from app.portfolio import reconcile

    db = get_db()
    try:
        return reconcile.update_lot(db, user.id, lot_id, body.model_dump())
    except reconcile.ReconcileError as exc:
        raise HTTPException(400, str(exc))
    finally:
        db.close()


@router.delete("/opening-lots/{lot_id}")
def opening_lot_remove(lot_id: int, user: CurrentUser = Depends(current_user)):
    from app.portfolio import reconcile

    db = get_db()
    try:
        return reconcile.delete_lot(db, user.id, lot_id)
    except reconcile.ReconcileError as exc:
        raise HTTPException(404, str(exc))
    finally:
        db.close()


# ── Review queue: IPOs and corporate events, approved by the person (app/portfolio/review.py) ──

class ReviewDecision(BaseModel):
    """Values the person edited on a proposal (any left out keep the proposal's)."""
    quantity: float | None = None
    price: float | None = None
    acquired_on: str | None = Field(None, max_length=10)
    credited_on: str | None = Field(None, max_length=10)
    effective_on: str | None = Field(None, max_length=10)
    new_symbol: str | None = Field(None, max_length=40)
    new_isin: str | None = Field(None, max_length=20)
    ratio: float | None = None
    cost_share: float | None = None          # the parent's share of cost: 0-1, or a percentage
    notes: str | None = Field(None, max_length=1000)


class ReviewReject(BaseModel):
    notes: str | None = Field(None, max_length=1000)


class CorporateEventIn(BaseModel):
    event_type: str = Field(..., max_length=20)
    symbol: str = Field(..., max_length=40)
    isin: str | None = Field(None, max_length=20)
    effective_on: str = Field(..., max_length=10)
    new_symbol: str | None = Field(None, max_length=40)
    new_isin: str | None = Field(None, max_length=20)
    ratio: float | None = None
    cost_share: float | None = None
    price: float | None = None
    quantity: float | None = None
    notes: str | None = Field(None, max_length=1000)


class CorporateEventEdit(BaseModel):
    status: str | None = Field(None, max_length=12)
    effective_on: str | None = Field(None, max_length=10)
    new_symbol: str | None = Field(None, max_length=40)
    new_isin: str | None = Field(None, max_length=20)
    ratio: float | None = None
    cost_share: float | None = None
    price: float | None = None
    quantity: float | None = None
    notes: str | None = Field(None, max_length=1000)


def _review(fn, *args, missing: int = 400):
    from app.portfolio import reconcile, review

    db = get_db()
    try:
        return fn(db, *args)
    except (review.ReviewError, reconcile.ReconcileError) as exc:
        raise HTTPException(missing if "no such" in str(exc) else 400, str(exc))
    finally:
        db.close()


@router.get("/reconcile/review")
def review_queue(user: CurrentUser = Depends(current_user)):
    """Proposals waiting for a decision (IPO allotments, renames, demergers, mergers, delistings, buybacks) with
    their evidence, and the events already decided. Nothing here changes any figure until approved."""
    from app.portfolio import review

    return _review(review.proposals, user.id)


@router.post("/reconcile/review/{key}/approve")
def review_approve(key: str, body: ReviewDecision, user: CurrentUser = Depends(current_user)):
    from app.portfolio import review

    return _review(review.approve, user.id, key, body.model_dump(exclude_unset=True))


@router.post("/reconcile/review/{key}/reject")
def review_reject(key: str, body: ReviewReject, user: CurrentUser = Depends(current_user)):
    from app.portfolio import review

    return _review(review.reject, user.id, key, body.notes)


@router.post("/reconcile/review/ipo/{symbol}/fetch")
def review_fetch_ipo(symbol: str, user: CurrentUser = Depends(current_user)):
    """Re-read NSE's past issues (NSE's website, no login) for an IPO whose issue price is not stored."""
    from app.portfolio import review

    return _review(review.fetch_ipo, user.id, symbol)


@router.post("/reconcile/events")
def corporate_event_add(body: CorporateEventIn, user: CurrentUser = Depends(current_user)):
    from app.portfolio import review

    return _review(review.create_event, user.id, body.model_dump())


@router.patch("/reconcile/events/{event_id}")
def corporate_event_edit(event_id: int, body: CorporateEventEdit, user: CurrentUser = Depends(current_user)):
    from app.portfolio import review

    return _review(review.update_event, user.id, event_id, body.model_dump(exclude_unset=True), missing=404)


@router.delete("/reconcile/events/{event_id}")
def corporate_event_remove(event_id: int, user: CurrentUser = Depends(current_user)):
    from app.portfolio import review

    return _review(review.delete_event, user.id, event_id, missing=404)


@router.post("/reconcile/events/{event_id}/reopen")
def corporate_event_reopen(event_id: int, user: CurrentUser = Depends(current_user)):
    """Offer a rejected automatic proposal again."""
    from app.portfolio import review

    return _review(review.reopen, user.id, event_id, missing=404)


@router.get("/fifo/{symbol}")
def fifo_for_stock(symbol: str, user: CurrentUser = Depends(current_user)):
    """How each sale of this stock was matched, first in, first out (the stored ledger)."""
    from app.portfolio import fifo_ledger

    db = get_db()
    try:
        return {"symbol": symbol.upper(), "allocations": fifo_ledger.for_stock(db, user.id, symbol)}
    finally:
        db.close()


@router.post("/fifo/rebuild")
def fifo_rebuild(user: CurrentUser = Depends(current_user)):
    from app.portfolio import fifo_ledger

    db = get_db()
    try:
        return fifo_ledger.rebuild(db, user.id, "asked for")
    finally:
        db.close()


@router.get("/tradebook/imports")
def tradebook_imports(user: CurrentUser = Depends(current_user)):
    from app.portfolio import trade_import

    db = get_db()
    try:
        return {"imports": trade_import.history(db, user.id), "latest_trade_date": trade_import.latest(db, user.id)}
    finally:
        db.close()


@router.get("/tradebook/imports/{import_id}")
def tradebook_import_detail(import_id: int, user: CurrentUser = Depends(current_user)):
    from app.portfolio import trade_import

    db = get_db()
    try:
        out = trade_import.detail(db, user.id, import_id)
        if out is None:
            raise HTTPException(404, "no such import")
        return out
    finally:
        db.close()


@router.post("/tradebook/imports/{import_id}/undo")
def tradebook_import_undo(import_id: int, user: CurrentUser = Depends(current_user)):
    """Remove the trades this import added (and only those)."""
    from app.portfolio import trade_import

    db = get_db()
    try:
        return trade_import.undo(db, user.id, import_id)
    except trade_import.ImportError_ as exc:
        raise HTTPException(404, str(exc))
    finally:
        db.close()


@router.get("/tradebook")
def tradebook_summary(user: CurrentUser = Depends(current_user)):
    from sqlalchemy import func

    db = get_db()
    try:
        n, first, last, symbols = db.query(func.count(), func.min(PortfolioTrade.trade_date), func.max(PortfolioTrade.trade_date),
                                           func.count(func.distinct(PortfolioTrade.symbol))).filter(PortfolioTrade.user_id == user.id).one()
        by_source = dict(db.query(PortfolioTrade.source, func.count()).filter(PortfolioTrade.user_id == user.id).group_by(PortfolioTrade.source).all())
        return {"trades": n, "symbols": symbols, "first": first.isoformat() if first else None, "last": last.isoformat() if last else None,
                "by_source": by_source, "missing": connections.missing_trade_days(db, user.id)}
    finally:
        db.close()


@router.delete("/tradebook")
def tradebook_clear(user: CurrentUser = Depends(current_user)):
    db = get_db()
    try:
        n = db.query(PortfolioTrade).filter(PortfolioTrade.user_id == user.id).delete()
        db.commit()
        return {"deleted": n}
    finally:
        db.close()


@router.get("/funds")
def funds(user: CurrentUser = Depends(current_user)):
    """Mutual funds held (Kite's Coin holdings and any fund from another broker or a CSV), valued at the latest price."""
    db = get_db()
    try:
        rows = db.query(PortfolioHolding).filter(PortfolioHolding.user_id == user.id, PortfolioHolding.stock_id.is_(None),
                                                 PortfolioHolding.source.in_(("KITE_MF", "DHAN", "UPSTOX", "GROWW", "CSV", "DHAN_CSV", "ZERODHA_CSV"))).all()
        out = []
        for h in rows:
            if h.source != "KITE_MF" and h.asset_class == "EQUITY":
                continue
            qty, avg, last = (float(v) if v is not None else None for v in (h.quantity, h.avg_price, h.last_price))
            invested = qty * avg if qty and avg else None
            out.append({"name": h.name, "isin": h.isin, "source": h.source, "asset_class": h.asset_class, "quantity": qty, "avg_price": avg,
                        "last_price": last, "invested": invested, "value": float(h.value),
                        "pnl": float(h.value) - invested if invested else None, "as_of": h.as_of.isoformat(),
                        "nav_date": (h.raw or {}).get("last_price_date")})
        out.sort(key=lambda r: -r["value"])
        invested = sum(r["invested"] or 0 for r in out)
        value = sum(r["value"] for r in out)
        return {"funds": out, "invested": invested, "value": value, "pnl": value - invested if invested else None}
    finally:
        db.close()


@router.get("/positions")
def positions(user: CurrentUser = Depends(current_user)):
    db = get_db()
    try:
        rows = db.query(PortfolioPosition).filter(PortfolioPosition.user_id == user.id).order_by(PortfolioPosition.symbol).all()
        num = lambda v: float(v) if v is not None else None  # noqa: E731
        day = lambda p: (float(p.last_price) - float(p.close_price)) / float(p.close_price) * 100 if p.last_price and p.close_price else None  # noqa: E731
        return {"positions": [{"symbol": p.symbol, "exchange": p.exchange, "product": p.product, "quantity": num(p.quantity),
                               "average_price": num(p.average_price), "last_price": num(p.last_price), "close_price": num(p.close_price),
                               "day_change_pct": day(p), "pnl": num(p.pnl), "realised": num(p.realised), "unrealised": num(p.unrealised),
                               "day_buy_quantity": num(p.day_buy_quantity), "day_sell_quantity": num(p.day_sell_quantity),
                               "as_of": p.as_of.isoformat()} for p in rows]}
    finally:
        db.close()


# ── Holdings by hand or CSV ───────────────────────────────────────────────────

@router.post("/amfi/refresh")
def amfi_refresh():
    """Download AMFI's NAV file now (also done by every import when older than a day). Admins only (shared data)."""
    from app.portfolio import amfi

    db = get_db()
    try:
        return amfi.refresh(db)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(502, f"AMFI did not answer: {exc}")
    finally:
        db.close()


@router.get("/secondary")
def secondary_summary(user: CurrentUser = Depends(current_user)):
    """The Zerodha secondary demat's holdings as last uploaded from Console (Kite's API does not show them)."""
    db = get_db()
    try:
        rows = db.query(PortfolioHolding).filter(PortfolioHolding.user_id == user.id, PortfolioHolding.source == importers.SECONDARY).all()
        return {"holdings": len(rows), "value": round(sum(float(h.value) for h in rows), 2),
                "uploaded_at": max((h.as_of for h in rows), default=None), "symbols": sorted(h.symbol or h.name for h in rows)}
    finally:
        db.close()


@router.post("/secondary")
async def secondary_upload(request: Request, user: CurrentUser = Depends(current_user)):
    """Body: Console's holdings download for the secondary demat (.xlsx or .csv). Replaces the earlier upload."""
    db = get_db()
    try:
        return importers.from_csv(db, user.id, importers.table_text(await request.body()), source=importers.SECONDARY)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    finally:
        db.close()


@router.delete("/secondary")
def secondary_remove(user: CurrentUser = Depends(current_user)):
    db = get_db()
    try:
        n = db.query(PortfolioHolding).filter(PortfolioHolding.user_id == user.id, PortfolioHolding.source == importers.SECONDARY).delete()
        db.commit()
        return {"removed": n}
    finally:
        db.close()


@router.post("/import/csv")
async def import_csv(request: Request, source: str = "CSV", user: CurrentUser = Depends(current_user)):
    """Body: a holdings CSV (or an .xlsx). `source` names the broker (e.g. DHAN_CSV) so a later upload replaces only that broker's rows."""
    text = importers.table_text(await request.body())
    db = get_db()
    try:
        return importers.from_csv(db, user.id, text, source=source.upper())
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    finally:
        db.close()


@router.post("/manual")
def add_manual(name: str = Body(...), asset_class: str = Body(...), value: float = Body(...), symbol: str | None = Body(None),
               user: CurrentUser = Depends(current_user)):
    db = get_db()
    try:
        row = importers.add_manual(db, user.id, name, asset_class.upper(), value, symbol)
        return {"id": row.id}
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    finally:
        db.close()


@router.get("/global")
def global_holdings(user: CurrentUser = Depends(current_user)):
    """US-listed shares and crypto, priced from Yahoo in dollars and rupees."""
    from app.portfolio import global_assets

    db = get_db()
    try:
        return global_assets.view(db, user.id)
    finally:
        db.close()


@router.post("/global")
def add_global(kind: str = Body(...), ticker: str = Body(...), quantity: float = Body(...), avg_cost: float = Body(...),
               cost_currency: str | None = Body(None), name: str | None = Body(None), user: CurrentUser = Depends(current_user)):
    from app.portfolio import global_assets

    db = get_db()
    try:
        h = global_assets.add(db, user.id, kind, ticker, quantity, avg_cost, cost_currency, name)
        return {"id": h.id, "symbol": h.symbol}
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    finally:
        db.close()


@router.post("/global/csv")
async def global_csv(request: Request, user: CurrentUser = Depends(current_user)):
    """Body: a CSV with kind, ticker, quantity, avg_cost and optionally cost_currency and name."""
    from app.portfolio import global_assets

    text = (await request.body()).decode("utf-8", "replace")
    db = get_db()
    try:
        return global_assets.from_csv(db, user.id, text)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    finally:
        db.close()


@router.delete("/holdings/{holding_id}")
def delete_holding(holding_id: str, user: CurrentUser = Depends(current_user)):
    db = get_db()
    try:
        n = db.query(PortfolioHolding).filter(PortfolioHolding.id == holding_id, PortfolioHolding.user_id == user.id).delete()
        db.commit()
        return {"deleted": n}
    finally:
        db.close()


@router.get("/settings")
def get_settings(user: CurrentUser = Depends(current_user)):
    db = get_db()
    try:
        return analysis.settings(db, user.id)
    finally:
        db.close()


@router.put("/settings")
def put_settings(body: dict = Body(...), user: CurrentUser = Depends(current_user)):
    db = get_db()
    try:
        return analysis.save_settings(db, user.id, body)
    finally:
        db.close()


@router.post("/reprice")
def reprice(user: CurrentUser = Depends(current_user)):
    """Latest NSE close for every listed stock the person holds, from NSE's bhavcopy server, and the latest
    AMFI NAV for every fund they hold by ISIN: for holdings from a CSV, a broker without a price feed, or entered by hand."""
    from app.infrastructure.database.models import Stock
    from app.ingestion.nse_mcp.client import NseMcpError, bhavcopy

    db = get_db()
    try:
        mine = db.query(PortfolioHolding).filter(PortfolioHolding.user_id == user.id).all()
        rows = [h for h in mine if h.stock_id and h.quantity]
        symbols = sorted({db.get(Stock, h.stock_id).symbol for h in rows})
        prices = {}
        try:
            for i in range(0, len(symbols), 50):
                data = bhavcopy.call("get_bulk_quote", symbols=symbols[i:i + 50])
                prices.update({q["symbol"]: q for q in (data.get("quotes", []) if isinstance(data, dict) else [])})
        except NseMcpError as exc:
            raise HTTPException(502, f"NSE did not answer: {exc}")
        updated = 0
        for h in rows:
            q = prices.get(db.get(Stock, h.stock_id).symbol)
            if q and q.get("close"):
                h.last_price, h.value = q["close"], round(float(h.quantity) * q["close"], 2)
                h.as_of = datetime.now(timezone.utc)
                updated += 1
        from app.portfolio import amfi

        nav_date = None
        try:
            amfi.ensure_fresh(db)
            funds = [h for h in mine if not h.stock_id and h.isin and h.quantity]
            for h in funds:
                f = amfi.lookup(db, h.isin)
                if f and f.nav is not None and not amfi.stale(f.nav_date):
                    h.last_price, h.value = f.nav, round(float(h.quantity) * float(f.nav), 2)
                    h.as_of = datetime.now(timezone.utc)
                    nav_date = max(nav_date or f.nav_date, f.nav_date)
                    updated += 1
        except Exception:  # noqa: BLE001 — stocks are still repriced
            db.rollback()
            funds = []
        db.commit()
        from app.portfolio import global_assets

        try:
            abroad = global_assets.refresh(db, user.id)
        except Exception:  # noqa: BLE001 — Indian holdings are already repriced
            db.rollback()
            abroad = 0
        updated += abroad
        return {"updated": updated, "of": len(rows) + len(funds) + abroad, "price_date": next((q.get("date") for q in prices.values()), None),
                "nav_date": nav_date.isoformat() if nav_date else None}
    finally:
        db.close()
