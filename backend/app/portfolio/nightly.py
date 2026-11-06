"""Nightly: import again for everyone logged in to Kite today and every saved broker token
(scripts/scheduled/daily.sh). Kite's API keeps only the day's trades, so this is what builds the
Zerodha trade history without anyone pressing a button. Then everyone's INDmoney US shares and crypto, and today's price for US shares and crypto.

    cd backend && uv run python -m app.portfolio.nightly
"""
from app.infrastructure.database.client import get_db
from app.portfolio import global_assets, indmoney
from app.portfolio.connections import import_every_live_session


def main() -> None:
    db = get_db()
    try:
        print(f"BROKER IMPORTS: {import_every_live_session(db)}", flush=True)
        try:
            print(f"INDMONEY IMPORTS: {indmoney.import_everyone(db)}", flush=True)
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            print(f"INDMONEY: not imported ({exc})", flush=True)
        try:
            print(f"US SHARES AND CRYPTO REPRICED: {global_assets.refresh(db)}", flush=True)
        except Exception as exc:  # noqa: BLE001 — broker imports above are already saved
            db.rollback()
            print(f"US SHARES AND CRYPTO: not repriced ({exc})", flush=True)
    finally:
        db.close()


if __name__ == "__main__":
    main()
