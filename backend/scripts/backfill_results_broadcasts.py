"""Backfill NSE results broadcast times for every company (R13). About 70 NSE calls for five years; no model.

    cd backend && uv run python scripts/backfill_results_broadcasts.py --dry-run
    cd backend && uv run python scripts/backfill_results_broadcasts.py --years 5

Re-running is safe: rows are upserted and the earlier broadcast is kept.
"""
from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--years", type=int, default=5)
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    from sqlalchemy import text

    from app.fundamental.results.broadcasts import backfill
    from app.infrastructure.database.client import get_db
    db = get_db()
    print("database:", db.execute(text("select current_database()")).scalar())
    today = date.today()
    print(backfill(db, date(today.year - a.years, today.month, 1), today, dry_run=a.dry_run))
    if not a.dry_run:
        print(db.execute(text("select count(*), count(distinct stock_id), min(quarter_end), max(quarter_end) from results_broadcasts")).one())
    db.close()


if __name__ == "__main__":
    main()
