"""The review queue: what the tradebook cannot show, proposed from NSE's records and the person's own trades,
and changed only when the person approves it (human in the loop).

  IPO        a sale (or a broker holding) with no purchase behind it, for a stock NSE listed in the year before:
             NSE's issue price, band and dates pre-filled (fa_ipo_issues); approving creates an IPO opening lot
  EXISTING   the same with no IPO on record: a holding from before the files, at a cost the person types
  RENAME     one company traded under an old symbol (TATAMOTORS is now TMPV, SETFGOLD is now SBIGOLD)
  DEMERGER   NSE recorded a demerger of a stock held on its ex-date; the new company is suggested from the sales
             or holdings that start after it, and the share of cost the parent keeps is left for the person to
             type from the company's notice (a hint from their earlier entries is shown, never assumed)
  MERGER     NSE recorded an amalgamation of a stock held: the company merged into and the ratio are typed
  DELISTING  a stock the trades still hold that the broker does not, in the stock list but inactive or without a close for
             45 days, and no rename explains (a symbol not in the stock list, such as a new listing, is never proposed)
  BUYBACK    NSE recorded a buyback of a stock held on its ex-date: did the person tender, and how many accepted

A proposal never changes P&L, FIFO or tax. Approving one writes an opening lot (reconcile.create_lot) or an
event (pf_corporate_events, APPROVED), audits it and rebuilds the FIFO ledger; rejecting one records that, so
it is not proposed again. Events the person enters by hand go through the same checks (create_event).
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.infrastructure.database.models import (IPOIssue, PortfolioCorporateEvent as Ev, PortfolioEventAudit, PortfolioHolding,
                                                PortfolioOpeningLot, Stock)
from app.portfolio import fifo_ledger, reconcile, trade_analytics as ta, trade_engine as te

EVENT_TYPES = ("RENAME", "DEMERGER", "MERGER", "DELISTING", "BUYBACK")
LOT_TYPES = ("IPO", "EXISTING")
LABELS = {"IPO": "IPO allotment", "EXISTING": "Holding from before the tradebook", "RENAME": "Symbol change", "DEMERGER": "Demerger",
          "MERGER": "Merger", "DELISTING": "Delisting", "BUYBACK": "Buyback"}
_NSE_EVENT = {"DEMERGER": "%demerg%", "BUYBACK": "%buy%back%", "MERGER": "%amalgam%"}
_LISTED_WITHIN = 365


class ReviewError(Exception):
    pass


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _weekday(d: date, step: int) -> date:
    """The next (step 1) or previous (step -1) weekday: NSE's holidays are not known here, so a date can be a day off."""
    d += timedelta(days=step)
    while d.weekday() >= 5:
        d += timedelta(days=step)
    return d


def _key(kind: str, symbol: str, day: date | None = None) -> str:
    return f"{kind}:{symbol}" + (f":{day.isoformat()}" if day else "")


def _parse_key(key: str) -> tuple[str, str, date | None]:
    parts = key.split(":")
    if len(parts) not in (2, 3) or parts[0] not in LOT_TYPES + EVENT_TYPES:
        raise ReviewError(f"'{key}' is not a proposal")
    return parts[0], parts[1], date.fromisoformat(parts[2]) if len(parts) == 3 else None


# ── What the trades show ──────────────────────────────────────────────────────

def _broker(db: Session, user_id: int) -> tuple[dict[str, float], dict[str, str]]:
    qty: dict[str, float] = defaultdict(float)
    isin: dict[str, str] = {}
    for sym, q, i in db.query(PortfolioHolding.symbol, PortfolioHolding.quantity, PortfolioHolding.isin).filter(
            PortfolioHolding.user_id == user_id, PortfolioHolding.source.in_(ta.BROKER_HOLDINGS), PortfolioHolding.symbol.isnot(None)):
        s = sym.upper().replace("-EQ", "").replace("-BE", "")
        qty[s] += float(q or 0)
        if i:
            isin[s] = i.upper()
    return dict(qty), isin


def _raw_symbols(db: Session, user_id: int) -> dict[str, dict]:
    """Each symbol as stored (before renames): its ISINs and first and last dates, over trades and live lots."""
    out: dict[str, dict] = {}
    rows = db.execute(text("select symbol, isin, min(trade_date), max(trade_date) from pf_trades where user_id = :u and coalesce(segment, 'EQ') in ('EQ', '') "
                           "group by symbol, isin union all select symbol, isin, min(acquired_on), max(acquired_on) from pf_opening_lots "
                           "where user_id = :u and deleted_at is null group by symbol, isin"), {"u": user_id})
    for sym, isin, first, last in rows:
        a = out.setdefault(sym, {"isins": set(), "first": first, "last": last})
        if isin:
            a["isins"].add(isin.upper())
        a["first"], a["last"] = min(a["first"], first), max(a["last"], last)
    return out


def _held_on(trades: list[te.Trade], symbol: str, day: date) -> float:
    """Shares of `symbol` held at the start of `day` (before its trades), from the trades and lots."""
    qty = 0.0
    for t in trades:
        if t.day >= day:
            break
        if t.symbol == symbol and t.side in ("BUY", "SELL"):
            qty += t.qty if t.side == "BUY" else -t.qty
    return max(qty, 0.0)


def upload_gap(db: Session, user_id: int) -> dict | None:
    """The trading days since the last uploaded tradebook that the app has no trades for (not read from Kite
    either), when there are any: {"first": date, "days": [iso, …]}. A purchase or sale on one of them explains
    a holding or a sale the trades cannot, so the review does not propose an allotment or older holding for it
    until the tradebook covering those days is uploaded."""
    from app.portfolio import connections

    gap = connections.missing_trade_days(db, user_id)
    return {"first": date.fromisoformat(gap["first"]), "days": gap["days"]} if gap["count"] else None


def waiting_note(gap: dict) -> str:
    days = gap["days"]
    shown = ", ".join(date.fromisoformat(d).strftime("%d %b") for d in days[:6]) + (f" and {len(days) - 6} more" if len(days) > 6 else "")
    return f"Probably a trade on a day not uploaded yet ({shown}): upload the tradebook covering those days first"


def _decided(db: Session, user_id: int) -> dict[tuple, Ev]:
    out = {}
    for e in db.query(Ev).filter(Ev.user_id == user_id):
        out[(e.event_type, e.symbol, e.effective_on)] = e
        out[(e.event_type, e.symbol)] = e        # renames and lots: one per symbol, whatever the date
    return out


# ── Proposals ─────────────────────────────────────────────────────────────────

def proposals(db: Session, user_id: int) -> dict:
    """Everything waiting for the person's decision, with its evidence. Nothing here changes any figure."""
    trades = ta.load(db, user_id, pending=True)
    result = te.fifo(trades)
    broker, broker_isin = _broker(db, user_id)
    held = {s: sum(q for _, q in v) for s, v in result.held.items()}
    for s, q in ta.moved_to_secondary(db, user_id, result).items():   # transferred to the person's own secondary demat
        held[s] = held.get(s, 0.0) + q
    decided = _decided(db, user_id)
    stocks = {s.symbol: s for s in db.query(Stock)}
    by_isin = {s.isin.upper(): s for s in stocks.values() if s.isin and s.is_active}
    raw = _raw_symbols(db, user_id)
    renamed, events = ta.approved_events(db, user_id)
    items: list[dict] = []

    # shortfalls: sales with no lot behind them, and broker holdings beyond what the trades leave
    short: dict[str, dict] = {}
    for t, left in result.unmatched:
        if t.kind != "TRADE":
            continue
        s = short.setdefault(t.symbol, {"sold": 0.0, "held": 0.0, "first": t.day, "isin": t.isin, "first_price": t.price})
        s["sold"] += left
        if t.day < s["first"]:
            s["first"], s["first_price"] = t.day, t.price
    if broker:
        for sym, qty in broker.items():
            extra = round(qty - held.get(sym, 0.0), 4)
            if extra > 1e-4:
                s = short.setdefault(sym, {"sold": 0.0, "held": 0.0, "first": None, "isin": broker_isin.get(sym), "first_price": None})
                s["held"] += extra
    claimed: set[str] = set()

    # RENAME: an old symbol whose ISIN now trades (or is held) under another symbol
    for sym, a in sorted(raw.items()):
        if sym in renamed or (("RENAME", sym) in decided) or len(a["isins"]) != 1:
            continue
        isin = next(iter(a["isins"]))
        if sym in broker or (sym in stocks and stocks[sym].is_active and stocks[sym].isin and stocks[sym].isin.upper() == isin):
            continue                         # still listed (or held) under this symbol
        held_as = next((b for b, i in broker_isin.items() if i == isin and b != sym), None)
        listed_as = by_isin.get(isin)
        new = held_as or (listed_as.symbol if listed_as and listed_as.symbol != sym else None)
        if not new:
            continue
        evidence = {"isin": isin, "old_rows": f"{a['first']} to {a['last']}", "broker_holds": held_as,
                    "nse_lists": listed_as.symbol if listed_as else None, "old_listed": sym in stocks and bool(stocks[sym].is_active)}
        why = (f"{sym}'s ISIN {isin} is held at the broker as {new}" if held_as else f"NSE lists ISIN {isin} as {new}; {sym} is no longer listed")
        items.append({"id": _key("RENAME", sym), "kind": "RENAME", "symbol": sym, "new_symbol": new, "effective_on": (a["last"] + timedelta(days=1)).isoformat(),
                      "summary": f"{sym} is now {new}", "why": why, "evidence": evidence})
        claimed.add(new)

    # DEMERGER, BUYBACK, MERGER: NSE's records for a stock held on the ex-date
    current = {_follow_raw(renamed, s) for s in raw} | set(held)
    ids = {stocks[s].id: s for s in current if s in stocks}
    nse = []
    if ids:
        nse = db.execute(text("select stock_id, ex_date, purpose from nse_corporate_actions where stock_id = any(:ids) and action_type = 'OTHER' "
                              "and (purpose ilike '%demerg%' or purpose ilike '%buy%back%' or purpose ilike '%amalgam%' or "
                              "(purpose ilike '%merger%' and purpose not ilike '%demerg%')) and ex_date <= :t order by ex_date"),
                         {"ids": list(ids), "t": ta.today()}).all()
    hints = _demerger_hints(db, user_id)
    pending_renames = {i["symbol"]: i["new_symbol"] for i in items if i["kind"] == "RENAME"}
    for sid, ex, purpose in nse:
        sym = ids[sid]
        p = (purpose or "").lower()
        kind = "DEMERGER" if "demerg" in p else "BUYBACK" if "buy" in p else "MERGER"
        if (kind, sym, ex) in decided:
            continue
        olds = {o for o, n in pending_renames.items() if n == sym}      # held under a symbol a pending rename moves here
        qty = sum(_held_on(trades, s, ex) for s in {sym} | olds)
        if qty <= 1e-9:
            continue
        base = {"id": _key(kind, sym, ex), "kind": kind, "symbol": sym, "effective_on": ex.isoformat(), "held_on_date": qty,
                "evidence": {"nse_purpose": purpose, "ex_date": ex.isoformat(), "held_on_ex_date": qty,
                             "held_as": sorted(olds) or None}, "after": [_key("RENAME", o) for o in sorted(olds)] or None}
        if kind == "DEMERGER":
            cands = sorted(((c, s) for c, s in short.items() if c != sym and c not in claimed and (s["first"] is None or s["first"] >= ex)),
                           key=lambda cs: abs((cs[1]["sold"] + cs[1]["held"]) - qty))
            child, info = cands[0] if cands else (None, None)
            ratio = round((info["sold"] + info["held"]) / qty, 6) if info else 1.0
            hint = hints.get((sym, child)) if child else None
            if child:
                claimed.add(child)
            base.update(new_symbol=child, ratio=ratio, cost_share=None,
                        summary=f"{sym} demerged" + (f" {child} ({ratio:g} per share)" if child else " (new company not found in your trades)"),
                        why=f"NSE records a demerger of {sym} on {ex:%d %b %Y}; you held {qty:g}."
                            + (f" {child}: {info['sold'] + info['held']:g} shares sold or held with no purchase, from "
                               f"{info['first'] or 'the broker holdings'}." if child else ""),
                        cost_share_hint=hint, needs="the share of cost the parent keeps, from the company's notice (cost of acquisition)")
        elif kind == "BUYBACK":
            base.update(summary=f"{sym} buyback on {ex:%d %b %Y}: did you tender?", quantity=None, price=None,
                        why=f"NSE records a buyback by {sym}; you held {qty:g} on the ex-date. Approve with the shares accepted and the price if "
                            "you tendered; reject if you did not.",
                        needs="shares accepted and the buyback price")
        else:
            base.update(summary=f"{sym} amalgamation on {ex:%d %b %Y}", new_symbol=None, ratio=None,
                        why=f"NSE records an amalgamation involving {sym}; you held {qty:g}.", needs="the company merged into and the share ratio")
        items.append(base)

    # DELISTING: held by the trades, not at the broker, not listed, no rename or event explains it
    if broker:
        for sym, qty in sorted(held.items()):
            if qty <= 1e-4 or sym in broker or ("DELISTING", sym) in decided or sym in claimed or any(i["symbol"] == sym for i in items):
                continue
            st = stocks.get(sym)
            if st is None:
                continue                     # not in the stock list (a fund, a new listing): nothing says it stopped trading
            last_close = db.execute(text("select max(bar_date) from price_bars_daily where stock_id = :s"), {"s": st.id}).scalar()
            if st.is_active and last_close and (ta.today() - last_close).days <= 45:
                continue                     # still trading: a transfer or a missing sale, for the reconciliation page
            items.append({"id": _key("DELISTING", sym), "kind": "DELISTING", "symbol": sym, "quantity": round(qty, 4), "price": 0.0,
                          "effective_on": (last_close + timedelta(days=1)).isoformat() if last_close else ta.today().isoformat(),
                          "summary": f"{sym}: {qty:g} held by your trades, not at the broker and no longer listed",
                          "why": "Approve at ₹0 to write it off as a loss, or at the exit-offer price; reject if the shares are still held.",
                          "evidence": {"listed": bool(st and st.is_active), "last_close": last_close.isoformat() if last_close else None}})

    # IPO and EXISTING: whatever shortfall no rename or event explains. While trading days since the last
    # uploaded tradebook are missing, a shortfall that starts on or after the first of them (held beyond the
    # trades, or sold with nothing before it) is held back: a trade on one of those days probably explains it,
    # and approving it now would count that purchase twice once the file arrives
    gap = upload_gap(db, user_id)
    waiting: list[dict] = []
    for sym, s in sorted(short.items()):
        if sym in claimed or ("IPO", sym) in decided or ("EXISTING", sym) in decided:
            continue
        qty = round(s["sold"] + s["held"], 4)
        if gap and (not s["sold"] or s["first"] >= gap["first"]):
            waiting.append({"symbol": sym, "isin": s["isin"], "quantity": qty, "sold_without_purchase": s["sold"], "held_beyond_trades": s["held"],
                            "first_sale": s["first"] and s["first"].isoformat(), "why": waiting_note(gap)})
            continue
        ref = s["first"] or ta.today()
        issue = (db.query(IPOIssue).filter(IPOIssue.symbol == sym, IPOIssue.listing_date.isnot(None), IPOIssue.listing_date <= ref)
                 .order_by(IPOIssue.listing_date.desc()).first())
        st = stocks.get(sym)
        listing = issue.listing_date if issue else (st.ipo_listing_date if st else None)
        listed_from = "NSE past issues" if issue else "stocks.ipo_listing_date" if listing else None
        if listing is None and st is not None:      # no issue on record: the first close NSE has for it
            listing = db.execute(text("select min(bar_date) from price_bars_daily where stock_id = :s"), {"s": st.id}).scalar()
            listed_from = "the first NSE close in the price store" if listing else None
        if listing and listing <= ref and (ref - listing).days <= _LISTED_WITHIN:
            items.append(_ipo(sym, s, qty, issue, listing, listed_from))
        else:
            items.append({"id": _key("EXISTING", sym), "kind": "EXISTING", "symbol": sym, "isin": s["isin"], "quantity": qty, "price": None,
                          "acquired_on": (ref - timedelta(days=1)).isoformat(), "credited_on": None,
                          "summary": f"{sym}: {qty:g} sold or held with no purchase in the files",
                          "why": "No IPO in the year before and no corporate event explains it: a holding from before the tradebook, "
                                 "or shares transferred in. Enter the cost (or leave it not known: it stays pending, never zero).",
                          "evidence": {"sold_without_purchase": s["sold"], "held_beyond_trades": s["held"], "first_sale": s["first"] and s["first"].isoformat()},
                          "needs": "the acquisition price and date"})
    order = {k: i for i, k in enumerate(("RENAME", "DEMERGER", "MERGER", "IPO", "BUYBACK", "DELISTING", "EXISTING"))}
    items.sort(key=lambda i: (order[i["kind"]], i.get("effective_on") or i.get("acquired_on") or "", i["symbol"]))
    for i in items:
        i["label"] = LABELS[i["kind"]]
    counts: dict[str, int] = defaultdict(int)
    for i in items:
        counts[i["kind"]] += 1
    return {"items": items, "counts": dict(counts), "total": len(items), "events": events_view(db, user_id),
            "waiting": waiting, "missing_days": gap["days"] if gap else []}


def _follow_raw(renamed: dict[str, str], symbol: str) -> str:
    return ta._follow(renamed, symbol)


def _ipo(sym: str, s: dict, qty: float, issue: IPOIssue | None, listing: date, listed_from: str | None) -> dict:
    price = float(issue.issue_price) if issue and issue.issue_price is not None else None
    allot = _weekday(issue.issue_end_date, 1) if issue and issue.issue_end_date else _weekday(listing, -2)
    band = [float(issue.price_range_low), float(issue.price_range_high)] if issue and issue.price_range_low is not None and issue.price_range_high is not None else None
    if price is not None:
        src = f"NSE issue price ₹{price:,.2f}" + (f", band {band[0]:,.0f}–{band[1]:,.0f}" if band else "") + f", listed {listing:%d %b %Y}"
    else:
        src = f"listed {listing:%d %b %Y} ({listed_from}); NSE's issue price is not stored: fetch it from NSE or type it in"
    return {"id": _key("IPO", sym), "kind": "IPO", "symbol": sym, "isin": s["isin"], "quantity": qty, "price": price,
            "acquired_on": allot.isoformat(), "credited_on": _weekday(listing, -1).isoformat(),
            "summary": f"{sym}: IPO allotment of {qty:g}", "why": src + ". Edit the price for an employee or shareholder discount.",
            "evidence": {"issue_price": price, "band": band, "issue_start": issue.issue_start_date.isoformat() if issue and issue.issue_start_date else None,
                         "issue_end": issue.issue_end_date.isoformat() if issue and issue.issue_end_date else None, "listing_date": listing.isoformat(),
                         "source": "NSE past issues (fa_ipo_issues)" if issue else listed_from,
                         "sold_without_purchase": s["sold"], "held_beyond_trades": s["held"], "first_sale": s["first"] and s["first"].isoformat()},
            "needs": None if price is not None else "the issue price"}


def _demerger_hints(db: Session, user_id: int) -> dict[tuple[str, str], dict]:
    """{(parent, child): hint} from the person's earlier CORPORATE_ACTION lots (deleted ones too): the cost
    each side was given on the same date. Shown as their earlier entry, never applied by itself."""
    lots = db.query(PortfolioOpeningLot).filter(PortfolioOpeningLot.user_id == user_id, PortfolioOpeningLot.source_type == "CORPORATE_ACTION",
                                                PortfolioOpeningLot.price.isnot(None)).all()
    by_day: dict[date, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for lot in lots:
        by_day[lot.acquired_on][lot.symbol].append((float(lot.quantity), float(lot.price)))
    totals: dict[tuple[str, str], list[float]] = defaultdict(lambda: [0.0, 0.0])
    for day, syms in by_day.items():
        if len(syms) != 2:
            continue
        (a, la), (b, lb) = sorted(syms.items())
        va, vb = sum(q * p for q, p in la), sum(q * p for q, p in lb)
        for parent, child, vp, vc in ((a, b, va, vb), (b, a, vb, va)):
            totals[(parent, child)][0] += vp
            totals[(parent, child)][1] += vc
    return {k: {"cost_share": round(vp / (vp + vc), 6), "source": "your earlier corporate-action lots"} for k, (vp, vc) in totals.items() if vp + vc > 0}


# ── Decisions ─────────────────────────────────────────────────────────────────

def _num(v, name: str, low: float | None = None, high: float | None = None, allow_none: bool = False) -> float | None:
    if v in (None, ""):
        if allow_none:
            return None
        raise ReviewError(f"{name} is required")
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise ReviewError(f"{name} must be a number") from None
    if (low is not None and x < low) or (high is not None and x > high):
        raise ReviewError(f"{name} must be between {low:g} and {high:g}" if high is not None else f"{name} must be at least {low:g}")
    return x


def _event_values(kind: str, v: dict) -> dict:
    """The checked fields of an event of this kind."""
    out = {"new_symbol": (str(v.get("new_symbol") or "").strip().upper() or None), "new_isin": (str(v.get("new_isin") or "").strip().upper() or None),
           "ratio": None, "cost_share": None, "price": None, "quantity": None}
    try:
        out["effective_on"] = date.fromisoformat(str(v.get("effective_on")))
    except ValueError:
        raise ReviewError("the effective date is required, as YYYY-MM-DD") from None
    if kind in ("RENAME", "DEMERGER", "MERGER") and not out["new_symbol"]:
        raise ReviewError({"RENAME": "the new symbol is required", "DEMERGER": "the new company's symbol is required",
                           "MERGER": "the symbol of the company merged into is required"}[kind])
    if kind in ("DEMERGER", "MERGER"):
        out["ratio"] = _num(v.get("ratio"), "the ratio (new shares per share held)", 1e-6)
    if kind == "DEMERGER":
        share = _num(v.get("cost_share"), "the share of cost the parent keeps")
        share = share / 100 if share > 1 else share          # 68.85 or 0.6885
        if not 0 < share < 1:
            raise ReviewError("the share of cost the parent keeps must be between 0 and 100%")
        out["cost_share"] = share
    if kind == "BUYBACK":
        out["quantity"] = _num(v.get("quantity"), "the shares accepted", 1e-6)
        out["price"] = _num(v.get("price"), "the buyback price", 1e-6)
    if kind == "DELISTING":
        out["price"] = _num(v.get("price"), "the exit price (0 to write off)", 0)
        out["quantity"] = _num(v.get("quantity"), "the quantity", 1e-6, allow_none=True)
    return out


def _view(e: Ev) -> dict:
    num = lambda x: None if x is None else float(x)  # noqa: E731
    return {"id": e.id, "event_type": e.event_type, "label": LABELS.get(e.event_type, e.event_type), "symbol": e.symbol, "isin": e.isin,
            "new_symbol": e.new_symbol, "new_isin": e.new_isin, "effective_on": e.effective_on.isoformat(), "ratio": num(e.ratio),
            "cost_share": num(e.cost_share), "price": num(e.price), "quantity": num(e.quantity), "status": e.status, "source": e.source,
            "evidence": e.evidence, "notes": e.notes, "decided_at": e.decided_at.isoformat() if e.decided_at else None}


def events_view(db: Session, user_id: int) -> list[dict]:
    return [_view(e) for e in db.query(Ev).filter(Ev.user_id == user_id).order_by(Ev.effective_on.desc(), Ev.id.desc())]


def _audit(db: Session, e: Ev, action: str, before: dict | None) -> None:
    db.flush()
    db.add(PortfolioEventAudit(event_id=e.id, user_id=e.user_id, action=action, before=before, after=_view(e), at=_now()))


def _record(db: Session, user_id: int, kind: str, symbol: str, values: dict, status: str, source: str, evidence: dict | None, notes: str | None,
            isin: str | None = None) -> Ev:
    """Write the event (one per person, type, stock and date), audited."""
    e = db.query(Ev).filter(Ev.user_id == user_id, Ev.event_type == kind, Ev.symbol == symbol, Ev.effective_on == values["effective_on"]).first()
    before = _view(e) if e else None
    now = _now()
    if e is None:
        e = Ev(user_id=user_id, event_type=kind, symbol=symbol, created_at=now, effective_on=values["effective_on"])
        db.add(e)
    for k, v in values.items():
        setattr(e, k, v)
    e.isin = isin or e.isin
    e.status, e.source, e.evidence, e.notes = status, source, evidence if evidence is not None else e.evidence, notes or e.notes
    e.decided_at = e.updated_at = now
    action = "CREATE" if source == "USER" and before is None else {"APPROVED": "APPROVE", "REJECTED": "REJECT"}.get(status, "UPDATE")
    _audit(db, e, action, before)
    return e


def approve(db: Session, user_id: int, key: str, values: dict | None = None) -> dict:
    """Approve a proposal, with any values the person edited. Writes the lot or event and rebuilds the ledger."""
    kind, symbol, _ = _parse_key(key)
    current = next((i for i in proposals(db, user_id)["items"] if i["id"] == key), None)
    if current is None:
        raise ReviewError("that proposal is no longer open (already decided, or the trades no longer call for it)")
    v = {**current, **{k: val for k, val in (values or {}).items() if val is not None or k in ("price",)}}
    notes = (str(v.get("notes") or "").strip() or None)
    evidence = {**(current.get("evidence") or {}), "proposed": {k: current.get(k) for k in ("quantity", "price", "acquired_on", "credited_on", "new_symbol",
                                                                                              "ratio", "cost_share", "effective_on") if k in current}}
    if kind in LOT_TYPES:
        lot = reconcile.create_lot(db, user_id, {"symbol": symbol, "isin": v.get("isin"), "source_type": kind, "quantity": v.get("quantity"),
                                                 "price": v.get("price"), "cost_unknown": v.get("price") in (None, "") and kind == "EXISTING",
                                                 "acquired_on": v.get("acquired_on"), "credited_on": v.get("credited_on"),
                                                 "notes": notes or f"{LABELS[kind]} approved from the review ({current['why'][:300]})"})
        row = db.get(PortfolioOpeningLot, lot["lot"]["id"])
        row.proposal = evidence
        db.commit()
        return {"approved": key, "lot": lot["lot"], "changed_symbols": lot["changed_symbols"]}
    vals = _event_values(kind, v)
    e = _record(db, user_id, kind, symbol, vals, "APPROVED", "AUTO", evidence, notes, v.get("isin"))
    db.commit()
    ledger = fifo_ledger.rebuild(db, user_id, f"{LABELS[kind].lower()} of {symbol} approved")
    return {"approved": key, "event": _view(e), "changed_symbols": ledger["changed_symbols"]}


def reject(db: Session, user_id: int, key: str, note: str | None = None) -> dict:
    """Reject a proposal: recorded, so it is not proposed again (a buyback not tendered, a rename that is wrong)."""
    kind, symbol, day = _parse_key(key)
    current = next((i for i in proposals(db, user_id)["items"] if i["id"] == key), None)
    if current is None:
        raise ReviewError("that proposal is no longer open")
    eff = day or date.fromisoformat(current.get("effective_on") or current.get("acquired_on") or ta.today().isoformat())
    e = _record(db, user_id, kind, symbol, {"effective_on": eff}, "REJECTED", "AUTO", current.get("evidence"), note)
    db.commit()
    return {"rejected": key, "event": _view(e)}


def create_event(db: Session, user_id: int, data: dict) -> dict:
    """An event the person enters by hand (approved as entered)."""
    kind = str(data.get("event_type") or "").upper()
    if kind not in EVENT_TYPES:
        raise ReviewError(f"event type must be one of {', '.join(EVENT_TYPES)}")
    symbol = str(data.get("symbol") or "").strip().upper()
    if not symbol:
        raise ReviewError("symbol is required")
    vals = _event_values(kind, data)
    if db.query(Ev).filter(Ev.user_id == user_id, Ev.event_type == kind, Ev.symbol == symbol, Ev.effective_on == vals["effective_on"]).first():
        raise ReviewError("that event is already recorded: edit it instead")
    try:
        e = _record(db, user_id, kind, symbol, vals, "APPROVED", "USER", None, str(data.get("notes") or "").strip() or None,
                    str(data.get("isin") or "").strip().upper() or None)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ReviewError("that event is already recorded") from None
    ledger = fifo_ledger.rebuild(db, user_id, f"{LABELS[kind].lower()} of {symbol} entered")
    return {"event": _view(e), "changed_symbols": ledger["changed_symbols"]}


def update_event(db: Session, user_id: int, event_id: int, data: dict) -> dict:
    e = db.query(Ev).filter(Ev.id == event_id, Ev.user_id == user_id).first()
    if e is None:
        raise ReviewError("no such event")
    before = _view(e)
    status = str(data.get("status") or e.status).upper()
    if status not in ("APPROVED", "REJECTED", "PROPOSED"):
        raise ReviewError("status must be APPROVED or REJECTED")
    if status == "APPROVED" and e.event_type in EVENT_TYPES:
        vals = _event_values(e.event_type, {**before, **data})
        for k, val in vals.items():
            setattr(e, k, val)
    if "notes" in data:
        e.notes = str(data.get("notes") or "").strip() or None
    e.status, e.updated_at, e.decided_at = status, _now(), _now()
    try:
        _audit(db, e, "UPDATE", before)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ReviewError("an event of that type, stock and date is already recorded") from None
    ledger = fifo_ledger.rebuild(db, user_id, f"{LABELS.get(e.event_type, e.event_type).lower()} of {e.symbol} edited")
    return {"event": _view(e), "changed_symbols": ledger["changed_symbols"]}


def delete_event(db: Session, user_id: int, event_id: int) -> dict:
    """Withdraw an event: kept as REJECTED with its history, so its proposal does not come back by itself."""
    e = db.query(Ev).filter(Ev.id == event_id, Ev.user_id == user_id).first()
    if e is None:
        raise ReviewError("no such event")
    before = _view(e)
    e.status, e.updated_at = "REJECTED", _now()
    _audit(db, e, "DELETE", before)
    db.commit()
    ledger = fifo_ledger.rebuild(db, user_id, f"{LABELS.get(e.event_type, e.event_type).lower()} of {e.symbol} withdrawn")
    return {"removed": event_id, "changed_symbols": ledger["changed_symbols"]}


def reopen(db: Session, user_id: int, event_id: int) -> dict:
    """Undo a rejection of an automatic proposal: the row goes, and the proposal is offered again."""
    e = db.query(Ev).filter(Ev.id == event_id, Ev.user_id == user_id, Ev.status == "REJECTED").first()
    if e is None:
        raise ReviewError("no such rejected item")
    db.delete(e)
    db.commit()
    return {"reopened": event_id}


def fetch_ipo(db: Session, user_id: int, symbol: str) -> dict:
    """Re-read NSE's past issues (no login, NSE's own site) and return the symbol's IPO proposal as it now stands."""
    from app.ingestion import nse_ipo_client

    stats = nse_ipo_client.ingest_ipo_issues(db)
    db.commit()
    item = next((i for i in proposals(db, user_id)["items"] if i["kind"] in LOT_TYPES and i["symbol"] == symbol.upper()), None)
    return {"fetched": stats, "proposal": item}
