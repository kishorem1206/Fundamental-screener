"""Which stocks get intraday candles (user decision, 19 Nov 2026): Nifty 500, plus stocks the daily Bollinger scan
flags and stocks the user opens (bb_intraday_watch). Monthly, weekly and daily cover every stock regardless."""
from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Session


def intraday_universe(db: Session) -> list[str]:
    rows = db.execute(text(
        "select stock_id from index_constituents where index_id = 'nifty-500' and effective_to is null "
        "union select stock_id from bb_intraday_watch")).all()
    return sorted({r[0] for r in rows if r[0] and r[0].startswith("NSE:")})


def watch(db: Session, stock_id: str, reason: str) -> None:
    db.execute(text("insert into bb_intraday_watch (stock_id, reason) values (:s, :r) on conflict (stock_id) do nothing"),
               {"s": stock_id, "r": reason})
    db.commit()


def nifty500(db: Session) -> set[str]:
    return {r[0] for r in db.execute(text("select stock_id from index_constituents where index_id = 'nifty-500' and effective_to is null")).all()}
