"""Start a person's tradebook again from Zerodha's own files: a backup first, then one transaction.

    uv run python -m app.portfolio.reset_trades --user 12 --dry-run     # counts only, nothing written
    uv run python -m app.portfolio.reset_trades --user 12 --confirm     # backup, then reset

Removed: trades from every source but the broker's own capture (KITE), every tradebook import record and
its conflicts, and the IPO and corporate-action opening lots (soft-deleted with an audit row, so they stay
readable and an earlier demerger split can still be shown as a hint). Kept: KITE trades, transfers out, every
other opening lot and every corporate event. The FIFO ledger is rebuilt at the end.
The backup holds every row of the person's portfolio tables as they were (JSON, backend/data/backups/portfolio);
nothing is removed if it cannot be written.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

from sqlalchemy import text

KEEP_SOURCES = ("KITE",)
LOT_TYPES_REMOVED = ("IPO", "CORPORATE_ACTION")
BACKUP_DIR = Path(__file__).resolve().parents[2] / "data" / "backups" / "portfolio"
TABLES = {   # table: how its rows belong to the person
    "pf_trades": "user_id = :u", "pf_imports": "user_id = :u", "pf_trade_conflicts": "user_id = :u",
    "pf_opening_lots": "user_id = :u", "pf_opening_lot_audit": "user_id = :u", "pf_fifo_allocations": "user_id = :u",
    "pf_fifo_rebuilds": "user_id = :u", "pf_corporate_events": "user_id = :u", "pf_event_audit": "user_id = :u",
}


def _json(v):
    if isinstance(v, (datetime, date)):
        return v.isoformat()
    if isinstance(v, Decimal):
        return str(v)
    return str(v)


def plan(db, user_id: int) -> dict:
    q = lambda sql: db.execute(text(sql), {"u": user_id, "keep": list(KEEP_SOURCES), "lots": list(LOT_TYPES_REMOVED)}).all()  # noqa: E731
    return {
        "trades_removed": dict(q("select source, count(*) from pf_trades where user_id = :u and source <> all(:keep) group by source order by source")),
        "trades_kept": dict(q("select source, count(*) from pf_trades where user_id = :u and source = any(:keep) group by source")),
        "imports_removed": q("select count(*) from pf_imports where user_id = :u")[0][0],
        "conflicts_removed": q("select count(*) from pf_trade_conflicts where user_id = :u")[0][0],
        "lots_removed": dict(q("select source_type, count(*) from pf_opening_lots where user_id = :u and deleted_at is null "
                               "and source_type = any(:lots) group by source_type")),
        "lots_kept": dict(q("select source_type, count(*) from pf_opening_lots where user_id = :u and deleted_at is null "
                            "and source_type <> all(:lots) group by source_type")),
        "allocations_now": q("select count(*) from pf_fifo_allocations where user_id = :u")[0][0],
        "events_kept": q("select count(*) from pf_corporate_events where user_id = :u")[0][0],
    }


def backup(db, user_id: int) -> Path:
    data = {"user_id": user_id, "taken_at": datetime.now(timezone.utc).isoformat(), "tables": {}}
    for table, where in TABLES.items():
        rows = db.execute(text(f"select * from {table} where {where} order by id"), {"u": user_id}).mappings().all()
        data["tables"][table] = [dict(r) for r in rows]
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    path = BACKUP_DIR / f"u{user_id}-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.json"
    path.write_text(json.dumps(data, default=_json, indent=1))
    check = json.loads(path.read_text())
    if len(check["tables"]["pf_trades"]) != len(data["tables"]["pf_trades"]):
        raise RuntimeError(f"backup {path} did not read back whole")
    return path


def reset(db, user_id: int) -> dict:
    """Backup, then one transaction; the FIFO ledger is rebuilt after it."""
    from app.portfolio import fifo_ledger

    path = backup(db, user_id)
    now = datetime.now(timezone.utc)
    p = {"u": user_id, "keep": list(KEEP_SOURCES), "lots": list(LOT_TYPES_REMOVED), "now": now}
    try:
        db.execute(text("delete from pf_fifo_allocations where user_id = :u"), p)
        db.execute(text("delete from pf_trade_conflicts where user_id = :u"), p)
        trades = db.execute(text("delete from pf_trades where user_id = :u and source <> all(:keep)"), p).rowcount
        imports = db.execute(text("delete from pf_imports where user_id = :u"), p).rowcount
        lots = db.execute(text("select id, symbol, source_type, quantity, price, acquired_on from pf_opening_lots where user_id = :u "
                               "and deleted_at is null and source_type = any(:lots)"), p).mappings().all()
        for lot in lots:
            db.execute(text("insert into pf_opening_lot_audit (lot_id, user_id, action, before, after, at) values (:id, :u, 'DELETE', "
                            "cast(:before as json), null, :now)"),
                       {"id": lot["id"], "u": user_id, "now": now, "before": json.dumps({**dict(lot), "reason": "tradebook reset"}, default=_json)})
        db.execute(text("update pf_opening_lots set deleted_at = :now, updated_at = :now where user_id = :u and deleted_at is null "
                        "and source_type = any(:lots)"), p)
        db.commit()
    except Exception:
        db.rollback()
        raise
    ledger = fifo_ledger.rebuild(db, user_id, "tradebook reset (backup " + path.name + ")")
    return {"backup": str(path), "trades_removed": trades, "imports_removed": imports, "lots_removed": len(lots),
            "allocations": ledger["allocations"]}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--user", type=int, required=True)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--confirm", action="store_true")
    args = ap.parse_args(argv)

    from app.infrastructure.database.client import get_db

    db = get_db()
    try:
        print("database:", db.execute(text("select current_database()")).scalar())
        print(json.dumps(plan(db, args.user), indent=1, default=_json))
        if args.dry_run:
            print("dry run: nothing changed")
            return 0
        print(json.dumps(reset(db, args.user), indent=1))
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
