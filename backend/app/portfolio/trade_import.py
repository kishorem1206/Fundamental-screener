"""Kite tradebook import: the CSV exactly as Kite / Console exports it, checked, previewed, then added
to the trade ledger (pf_trades) once and only once.

  columns   symbol, isin, trade_date, exchange, segment, series, trade_type, auction, quantity, price,
            trade_id, order_id, order_execution_time (all required; order and extra columns do not matter)
  identity  a trade is (person, exchange, trade_id), enforced by the ledger's unique index. A trade ID
            already stored is skipped when its details match and flagged as a conflict when they do not;
            a stored trade is never overwritten by an import.
  atomic    one database transaction per import: it all goes in, or nothing does.
  history   every import is recorded (pf_imports) with its counts and per-stock report; its trades carry
            its id, so an import can be undone.
  report    per stock: buys and sells in the file, new and already stored, and whether the whole ledger
            for that stock now reconciles (no sale without a purchase to match, and the quantity left
            equal to what the broker holds). The matching is the portfolio's own FIFO (trade_engine.fifo).

Nothing here aggregates executions: each fill of an order stays its own trade.
"""
from __future__ import annotations

import csv
import io
import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.infrastructure.database.models import PortfolioHolding, PortfolioImport, PortfolioTrade, PortfolioTradeConflict, Stock
from app.portfolio import trade_engine as te
from app.portfolio.tradebook import match

IST = ZoneInfo("Asia/Kolkata")
SOURCE = "TRADEBOOK_CSV"
COLUMNS = ("symbol", "isin", "trade_date", "exchange", "segment", "series", "trade_type", "auction", "quantity", "price",
           "trade_id", "order_id", "order_execution_time")
_ISIN = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")
_EXCHANGES = ("NSE", "BSE")
_COMPARED = ("symbol", "isin", "trade_date", "trade_type", "quantity", "price", "order_id")


class ImportError_(Exception):
    """The file cannot be imported at all (wrong columns, empty, not a CSV)."""


@dataclass
class Parsed:
    rows: list[dict] = field(default_factory=list)          # valid trades, in file order
    rejected: list[dict] = field(default_factory=list)      # {line, reason, raw}
    same_in_file: int = 0                                   # exact repeats of a trade within the file


def _dec(v: str) -> Decimal | None:
    try:
        d = Decimal(v.strip())
    except (InvalidOperation, AttributeError):
        return None
    return d if d.is_finite() else None


def parse(text: str) -> Parsed:
    """The Kite tradebook CSV as-is. Every column must be there; each row is checked and a row that
    fails is rejected with its line number and reason (the others still count)."""
    text = text.lstrip("﻿")
    if not text.strip():
        raise ImportError_("the file is empty")
    reader = csv.DictReader(io.StringIO(text))
    heads = {(h or "").strip().lower(): h for h in reader.fieldnames or []}
    missing = [c for c in COLUMNS if c not in heads]
    if missing:
        raise ImportError_("this is not a Kite tradebook: missing column(s) " + ", ".join(missing)
                           + ". Expected " + ", ".join(COLUMNS))
    out = Parsed()
    seen: dict[tuple, dict] = {}
    for line, raw in enumerate(reader, start=2):
        get = lambda c: (raw.get(heads[c]) or "").strip()  # noqa: E731
        problems = []
        symbol = get("symbol").upper()
        isin = get("isin").upper()
        exchange = get("exchange").upper()
        segment = get("segment").upper()
        side = get("trade_type").upper()
        auction = get("auction").lower()
        qty, price = _dec(get("quantity")), _dec(get("price"))
        trade_id, order_id = get("trade_id"), get("order_id")
        try:
            day = date.fromisoformat(get("trade_date"))
        except ValueError:
            day = None
            problems.append(f"trade_date '{get('trade_date')}' is not a date (YYYY-MM-DD)")
        try:
            at = datetime.fromisoformat(get("order_execution_time"))
            at = at.replace(tzinfo=IST) if at.tzinfo is None else at
        except ValueError:
            at = None
            problems.append(f"order_execution_time '{get('order_execution_time')}' is not a timestamp")
        if not symbol:
            problems.append("symbol is empty")
        if isin and not _ISIN.match(isin):
            problems.append(f"isin '{isin}' is not an ISIN")
        if exchange not in _EXCHANGES:
            problems.append(f"exchange '{exchange}' is not NSE or BSE")
        if segment != "EQ":
            problems.append(f"segment '{segment}' is not equity (EQ)")
        if side not in ("BUY", "SELL"):
            problems.append(f"trade_type '{get('trade_type')}' is not buy or sell")
        if auction not in ("true", "false"):
            problems.append(f"auction '{get('auction')}' is not true or false")
        if qty is None or qty <= 0:
            problems.append(f"quantity '{get('quantity')}' is not a positive number")
        if price is None or price <= 0:
            problems.append(f"price '{get('price')}' is not a positive number")
        if not trade_id:
            problems.append("trade_id is empty")
        if not order_id:
            problems.append("order_id is empty")
        if day and at and at.astimezone(IST).date() != day:
            problems.append(f"order_execution_time {at.date()} is not on trade_date {day}")
        if problems:
            out.rejected.append({"line": line, "reason": "; ".join(problems), "raw": {c: get(c) for c in COLUMNS}})
            continue
        row = {"symbol": symbol.replace("-EQ", "").replace("-BE", ""), "isin": isin or None, "exchange": exchange, "segment": segment,
               "series": get("series").upper() or None, "trade_date": day, "trade_type": side, "auction": auction == "true",
               "quantity": qty, "price": price, "trade_id": trade_id, "order_id": order_id, "executed_at": at, "line": line}
        key = (exchange, trade_id)
        if key in seen:
            if _differences(seen[key], row):
                out.rejected.append({"line": line, "reason": f"trade_id {trade_id} appears twice in the file with different details",
                                     "raw": {c: get(c) for c in COLUMNS}})
            else:
                out.same_in_file += 1
            continue
        seen[key] = row
        out.rows.append(row)
    return out


def _norm(field_: str, v):
    if v is None:
        return None
    if field_ in ("quantity", "price"):
        return Decimal(str(v)).quantize(Decimal("0.0001"))
    if field_ in ("symbol", "isin", "trade_type"):
        return str(v).upper()
    return str(v) if field_ == "order_id" else v


def _differences(stored, incoming: dict) -> dict:
    """Fields that differ, ignoring ones the stored copy does not have (older sources lack some)."""
    get = (lambda f: getattr(stored, f)) if not isinstance(stored, dict) else stored.get
    out = {}
    for f in _COMPARED:
        a, b = _norm(f, get(f)), _norm(f, incoming.get(f))
        if a is None or b is None:
            continue
        if a != b:
            out[f] = [str(a), str(b)]
    return out


def _classify(db: Session, user_id: int, rows: list[dict]) -> tuple[list[dict], list[dict], list[dict]]:
    """(new, duplicates, conflicts) against the ledger."""
    if not rows:
        return [], [], []
    stored = {(t.exchange, t.trade_id): t for t in db.query(PortfolioTrade).filter(
        PortfolioTrade.user_id == user_id, PortfolioTrade.trade_id.in_([r["trade_id"] for r in rows]))}
    new, same, conflicts = [], [], []
    for r in rows:
        t = stored.get((r["exchange"], r["trade_id"]))
        if t is None:
            new.append(r)
            continue
        diff = _differences(t, r)
        (conflicts if diff else same).append({**r, "stored_pk": t.id, "stored_source": t.source, "differences": diff})
    return new, same, conflicts


def _report(db: Session, user_id: int, rows: list[dict], new: list[dict], simulate: bool = True) -> list[dict]:
    """Per stock in the file: its buys and sells there, and whether the whole ledger for it (with the new
    trades added) reconciles: every sale matched to a purchase (FIFO), and the quantity left equal to the
    broker's holding."""
    from app.portfolio.trade_analytics import BROKER_HOLDINGS, load, moved_to_secondary

    by_isin = {s.isin: s.id for s in db.query(Stock.isin, Stock.id).filter(Stock.isin.isnot(None))}
    by_symbol = {s.symbol: s.id for s in db.query(Stock.symbol, Stock.id).filter(Stock.is_active.is_(True))}
    extra = [SimpleNamespace(id=-(2_000_000_000 + i), symbol=r["symbol"], trade_date=r["trade_date"], trade_type=r["trade_type"], quantity=r["quantity"],
                             price=r["price"], isin=r["isin"], stock_id=match(r["symbol"], r["isin"], by_symbol, by_isin), segment="EQ",
                             executed_at=r["executed_at"], trade_id=r["trade_id"]) for i, r in enumerate(new)]
    trades = load(db, user_id, extra=extra if simulate else None, pending=True)   # after a commit the ledger already holds them
    result = te.fifo(trades)
    unmatched: dict[str, float] = defaultdict(float)
    for t, q in result.unmatched:
        unmatched[t.symbol] += q
    held_by_trades = {s: sum(q for _, q in lots) for s, lots in result.held.items()}
    for s, q in moved_to_secondary(db, user_id, result).items():   # transferred to the person's own secondary demat
        held_by_trades[s] = held_by_trades.get(s, 0.0) + q
    opening = defaultdict(int)
    for t in trades:
        if t.kind == "OPENING":
            opening[t.symbol] += 1
    pending = {lot.symbol for lot in result.lots if lot.pending and not lot.transfer} | {s for s, held in result.held.items() if any(b.pending for b, _ in held)}
    broker: dict[str, float] = defaultdict(float)
    for sym, qty in db.query(PortfolioHolding.symbol, PortfolioHolding.quantity).filter(
            PortfolioHolding.user_id == user_id, PortfolioHolding.source.in_(BROKER_HOLDINGS), PortfolioHolding.symbol.isnot(None)):
        broker[sym.upper()] += float(qty or 0)
    stocks: dict[str, dict] = {}
    for r in rows:
        s = stocks.setdefault(r["symbol"], {"symbol": r["symbol"], "isin": r["isin"], "buy_qty": 0.0, "sell_qty": 0.0, "records": 0, "new": 0,
                                            "already_stored": 0})
        s["records"] += 1
        s["buy_qty" if r["trade_type"] == "BUY" else "sell_qty"] += float(r["quantity"])
    new_keys = {(r["exchange"], r["trade_id"]) for r in new}
    for r in rows:
        stocks[r["symbol"]]["new" if (r["exchange"], r["trade_id"]) in new_keys else "already_stored"] += 1
    out = []
    for sym, s in sorted(stocks.items()):
        left = round(held_by_trades.get(sym, 0.0), 4)
        at_broker = round(broker[sym], 4) if sym in broker else None
        miss = round(unmatched.get(sym, 0.0), 4)
        if miss > 0:
            status = "UNMATCHED_SELLS"
        elif sym in pending:
            status = "PENDING_COST"
        elif at_broker is not None and abs(at_broker - left) > 1e-4:
            status = "DIFFERS_FROM_BROKER"
        elif broker and at_broker is None and left > 1e-4:   # only against a broker's holdings, when there are any
            status = "NOT_AT_BROKER"
        else:
            status = "RECONCILED"
        out.append({**s, "opening_lots": opening.get(sym, 0), "unmatched_sell_qty": miss, "held_by_trades": left, "held_at_broker": at_broker, "status": status})
    return out


def _summary(parsed: Parsed, new: list[dict], same: list[dict], conflicts: list[dict], report: list[dict], files: list[dict]) -> dict:
    rows = parsed.rows
    days = [r["trade_date"] for r in rows]
    exceptions = [s for s in report if s["status"] != "RECONCILED"]
    return {
        "files": files, "total_records": len(rows) + len(parsed.rejected) + parsed.same_in_file,
        "valid_records": len(rows), "new_records": len(new), "duplicate_records": len(same) + parsed.same_in_file,
        "repeated_in_file": parsed.same_in_file, "rejected_records": len(parsed.rejected), "conflict_records": len(conflicts),
        "buy_records": sum(1 for r in rows if r["trade_type"] == "BUY"), "sell_records": sum(1 for r in rows if r["trade_type"] == "SELL"),
        "buy_qty": float(sum(r["quantity"] for r in rows if r["trade_type"] == "BUY")),
        "sell_qty": float(sum(r["quantity"] for r in rows if r["trade_type"] == "SELL")),
        "first_trade_date": min(days).isoformat() if days else None, "last_trade_date": max(days).isoformat() if days else None,
        "symbols": len({r["symbol"] for r in rows}), "affected_stocks": len({r["symbol"] for r in new}),
        "exception_count": len(exceptions), "stocks": report,
        "rejected": parsed.rejected[:200],
        "conflicts": [{"line": c["line"], "symbol": c["symbol"], "exchange": c["exchange"], "trade_id": c["trade_id"], "stored_source": c["stored_source"],
                       "differences": c["differences"]} for c in conflicts][:200],
    }


def _read(files: list[tuple[str, bytes]]) -> tuple[Parsed, list[dict]]:
    merged, meta = Parsed(), []
    keys: dict[tuple, dict] = {}
    for name, raw in files:
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ImportError_(f"{name} is not a text CSV file") from None
        p = parse(text)
        meta.append({"name": name, "size": len(raw), "records": len(p.rows) + len(p.rejected) + p.same_in_file})
        merged.rejected += [{**r, "file": name} for r in p.rejected]
        merged.same_in_file += p.same_in_file
        for r in p.rows:   # the same trade in two files (overlapping downloads) counts once
            k = (r["exchange"], r["trade_id"])
            if k in keys:
                if _differences(keys[k], r):
                    merged.rejected.append({"line": r["line"], "file": name, "reason": f"trade_id {r['trade_id']} differs between the files", "raw": {}})
                else:
                    merged.same_in_file += 1
                continue
            keys[k] = r
            merged.rows.append({**r, "file": name})
    return merged, meta


def preview(db: Session, user_id: int, files: list[tuple[str, bytes]]) -> dict:
    """What an import would do. Writes nothing."""
    parsed, meta = _read(files)
    new, same, conflicts = _classify(db, user_id, parsed.rows)
    return _summary(parsed, new, same, conflicts, _report(db, user_id, parsed.rows, new), meta)


def commit(db: Session, user_id: int, files: list[tuple[str, bytes]]) -> dict:
    """Add the new trades, record the conflicts and the import, in one transaction."""
    parsed, meta = _read(files)
    now = datetime.now(timezone.utc)
    name = ", ".join(m["name"] for m in meta)
    try:
        new, same, conflicts = _classify(db, user_id, parsed.rows)
        imp = PortfolioImport(user_id=user_id, filename=name[:500], file_size=sum(m["size"] for m in meta), uploaded_at=now, status="COMPLETED")
        db.add(imp)
        db.flush()
        by_isin = {s.isin: s.id for s in db.query(Stock.isin, Stock.id).filter(Stock.isin.isnot(None))}
        by_symbol = {s.symbol: s.id for s in db.query(Stock.symbol, Stock.id).filter(Stock.is_active.is_(True))}
        inserted = 0
        for r in new:
            values = {k: r[k] for k in ("symbol", "isin", "exchange", "segment", "series", "trade_date", "trade_type", "auction", "trade_id",
                                        "order_id", "executed_at")}
            values.update(quantity=r["quantity"], price=r["price"], user_id=user_id, source=SOURCE, imported_at=now, import_id=imp.id,
                          stock_id=match(r["symbol"], r["isin"], by_symbol, by_isin))
            res = db.execute(insert(PortfolioTrade).values(**values).on_conflict_do_nothing(
                index_elements=["user_id", "exchange", "trade_id"], index_where=PortfolioTrade.trade_id.isnot(None)))
            inserted += res.rowcount or 0
        for c in conflicts:
            db.add(PortfolioTradeConflict(user_id=user_id, import_id=imp.id, trade_pk=c["stored_pk"], exchange=c["exchange"], trade_id=c["trade_id"],
                                          symbol=c["symbol"], differences=c["differences"], detected_at=now))
        db.flush()
        summary = _summary(parsed, new, same, conflicts, _report(db, user_id, parsed.rows, new, simulate=False), meta)
        summary["new_records"] = inserted
        imp.total_records, imp.new_records = summary["total_records"], inserted
        imp.duplicate_records, imp.rejected_records = summary["duplicate_records"] + (len(new) - inserted), summary["rejected_records"]
        imp.conflict_records, imp.exception_count = len(conflicts), summary["exception_count"]
        imp.first_trade_date = date.fromisoformat(summary["first_trade_date"]) if summary["first_trade_date"] else None
        imp.last_trade_date = date.fromisoformat(summary["last_trade_date"]) if summary["last_trade_date"] else None
        imp.summary = summary
        db.commit()
    except Exception as exc:
        db.rollback()   # nothing of this import stays; only a record that it failed
        db.add(PortfolioImport(user_id=user_id, filename=name[:500], file_size=sum(m["size"] for m in meta), uploaded_at=now, status="FAILED",
                               total_records=len(parsed.rows) + len(parsed.rejected), error=str(exc)[:500]))
        db.commit()
        raise
    from app.portfolio import fifo_ledger

    fifo_ledger.rebuild_quietly(db, user_id, f"tradebook import {imp.id}")
    return {"import_id": imp.id, **summary, "latest_stored_trade_date": latest(db, user_id)}


def latest(db: Session, user_id: int) -> str | None:
    d = db.query(func.max(PortfolioTrade.trade_date)).filter(PortfolioTrade.user_id == user_id).scalar()
    return d.isoformat() if d else None


def history(db: Session, user_id: int) -> list[dict]:
    rows = db.query(PortfolioImport).filter(PortfolioImport.user_id == user_id).order_by(PortfolioImport.uploaded_at.desc()).limit(100).all()
    return [{"id": r.id, "filename": r.filename, "file_size": r.file_size, "uploaded_at": r.uploaded_at.isoformat(), "status": r.status,
             "total_records": r.total_records, "new_records": r.new_records, "duplicate_records": r.duplicate_records,
             "rejected_records": r.rejected_records, "conflict_records": r.conflict_records, "exception_count": r.exception_count,
             "first_trade_date": r.first_trade_date.isoformat() if r.first_trade_date else None,
             "last_trade_date": r.last_trade_date.isoformat() if r.last_trade_date else None,
             "undone_at": r.undone_at.isoformat() if r.undone_at else None} for r in rows]


def detail(db: Session, user_id: int, import_id: int) -> dict | None:
    r = db.query(PortfolioImport).filter(PortfolioImport.id == import_id, PortfolioImport.user_id == user_id).first()
    return None if r is None else {**next(h for h in history(db, user_id) if h["id"] == r.id), "summary": r.summary}


def undo(db: Session, user_id: int, import_id: int) -> dict:
    """Remove the trades an import added (nothing else), and mark it undone."""
    r = db.query(PortfolioImport).filter(PortfolioImport.id == import_id, PortfolioImport.user_id == user_id).first()
    if r is None:
        raise ImportError_("no such import")
    if r.status == "UNDONE":
        return {"removed": 0, "status": "UNDONE"}
    try:
        n = db.query(PortfolioTrade).filter(PortfolioTrade.user_id == user_id, PortfolioTrade.import_id == import_id).delete(synchronize_session=False)
        db.query(PortfolioTradeConflict).filter(PortfolioTradeConflict.import_id == import_id).delete(synchronize_session=False)
        r.status, r.undone_at = "UNDONE", datetime.now(timezone.utc)
        db.commit()
    except Exception:
        db.rollback()
        raise
    from app.portfolio import fifo_ledger

    fifo_ledger.rebuild_quietly(db, user_id, f"tradebook import {import_id} undone")
    return {"removed": n, "status": "UNDONE"}
