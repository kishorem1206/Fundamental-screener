"""Nightly step for the Daily Market Intelligence page: fetch NSE's bhavcopy for every session not
stored yet (the first run fills about a year), then drop the cached session tables.

    cd backend && uv run python -m app.markets.daily.runner              # new sessions only
    cd backend && uv run python -m app.markets.daily.runner --sessions 300
"""
from __future__ import annotations

import argparse

from app.markets.daily import bhavcopy
from app.infrastructure.database.client import get_db


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sessions", type=int, default=270)
    args = ap.parse_args()
    db = get_db()
    try:
        out = bhavcopy.update(db, sessions=args.sessions)
        print(f"NSE BHAVCOPY: {out}", flush=True)
        try:
            print(f"NSE ETF LIST: {bhavcopy.update_etfs(db)} ETFs", flush=True)
        except Exception as exc:  # noqa: BLE001 — the stored list stays
            db.rollback()
            print(f"NSE ETF LIST: not read ({exc})", flush=True)
        try:   # official index closes for any day the price job missed (Nifty 50 / 500 performance)
            from datetime import date, timedelta

            from app.prices import nse_indices

            print(f"NSE INDICES: {nse_indices.ingest(db, date.today() - timedelta(days=14))}", flush=True)
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            print(f"NSE INDICES: not read ({exc})", flush=True)
    finally:
        db.close()
    try:
        from app.markets.daily import session

        session.forget()
    except Exception:  # noqa: BLE001 — the cache simply expires
        pass


if __name__ == "__main__":
    main()
