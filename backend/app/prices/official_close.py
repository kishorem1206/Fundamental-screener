"""The price an end-of-day report goes by: NSE's official closing price of the last completed session (user, 26 Dec 2026).

NSE publishes two prices for the end of a day. The last trade is the one deal that happened to be last; the close is the average of
the last half hour's deals, and it is the price NSE uses for market value, the next day's change and its daily file. A report of
24 Dec 2026 showed Krishna Defence at ₹1,490.00 (last trade) on its cover beside a chart, a market value and a fair-value table on
₹1,496.50 (close). Live screens go on showing the last trade; nothing here is read by them.

  OFFICIAL_CLOSE   the close of the last session that was complete at that moment, unadjusted
  PRIOR_CLOSE      that session's close is not on file: the last close before it, with its own date
  UNOFFICIAL       no close of NSE's on file (not listed there, or not yet traded): the price the report was given, named as such
  UNAVAILABLE      no price at all"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.orm import Session

IST = ZoneInfo("Asia/Kolkata")
SESSION_OVER = time(16, 0)          # trading ends at 15:30 and NSE has the closing price by 16:00
FILE_SOURCE = "NSE official close (daily file)"
QUOTE_SOURCE = "NSE official close (quote)"
_SERIES = "case series when 'EQ' then 0 when 'BE' then 1 when 'BZ' then 2 when 'SM' then 3 when 'ST' then 4 else 5 end"
_MAIN = "('EQ','BE','BZ','SM','ST','RR','IV')"


def last_complete_day(at: datetime) -> date:
    """The latest calendar day whose session, if it had one, was over at that moment."""
    here = (at if at.tzinfo else at.replace(tzinfo=timezone.utc)).astimezone(IST)
    return here.date() if here.time() >= SESSION_OVER else here.date() - timedelta(days=1)


def quote_day(stamp) -> date | None:
    """"24-Dec-2026 16:00:00" -> 24 Dec 2026"""
    try:
        return datetime.strptime(str(stamp).strip()[:11], "%d-%b-%Y").date()
    except (TypeError, ValueError):
        return None


def _change(close: float, before: float | None, split: bool) -> float | None:
    return None if not before or split else (close / before - 1) * 100


def from_file(db: Session, stock_id: str, on: date) -> dict | None:
    """The newest close in NSE's daily files up to that day."""
    row = db.execute(text(
        f"select bar_date, close, prev_close, series from nse_bhavcopy_daily where stock_id = :s and bar_date <= :d and series in {_MAIN} "
        f"order by bar_date desc, {_SERIES} limit 1"), {"s": stock_id, "d": on}).first()
    if row is None:
        return None
    split = bool(db.execute(text("select 1 from nse_corporate_actions where stock_id = :s and ex_date = :d and action_type in ('SPLIT', 'BONUS') limit 1"),
                            {"s": stock_id, "d": row.bar_date}).first())
    before = float(row.prev_close) if row.prev_close is not None else None
    return {"price": float(row.close), "session": row.bar_date, "previous_close": before, "change_pct": _change(float(row.close), before, split),
            "change_note": "The shares were split or a bonus was given on this day, so the price is not compared with the day before." if split else None}


def last_session(db: Session, on: date) -> date | None:
    """The last day up to `on` for which NSE's daily file is on file."""
    return db.execute(text("select max(bar_date) from nse_bhavcopy_daily where bar_date <= :d"), {"d": on}).scalar()


def _last_trade(live: dict | None) -> dict | None:
    q = (live or {}).get("nse_quote") or {}
    price = q.get("last_price")
    if price is None and (live or {}).get("price_kind") is None:
        price = (live or {}).get("price")
    return None if price is None else {"price": float(price), "at": q.get("as_of") or (live or {}).get("as_of"), "source": (live or {}).get("source")}


def for_report(db: Session, stock_id: str, at: datetime, live: dict | None = None) -> dict | None:
    """What a report made at `at` prints as its price. `live`: the quote read for it (live_price.fetch_live_price), kept beside the close as
    the last trade and never put in its place."""
    day = last_complete_day(at)
    quote = (live or {}).get("nse_quote") or {}
    quoted = quote_day(quote.get("as_of"))
    session = last_session(db, day)
    if quoted and quoted <= day and (session is None or quoted > session):
        session = quoted            # the evening's file is not in yet, and the quote is of that finished session
    found = from_file(db, stock_id, day)
    common = {"currency": "INR", "adjusted": False, "last_trade": _last_trade(live)}
    if quote:
        common["nse_quote"] = quote
    if session and quoted == session and quote.get("close_price") and (found is None or found["session"] < session):
        close, before = float(quote["close_price"]), quote.get("previous_close")
        # NSE's own percentage is of the last trade, so it is worked out again on the close
        return {**common, "price": close, "price_kind": "OFFICIAL_CLOSE", "session": session.isoformat(), "as_of": session.isoformat(), "previous_close": before,
                "change_pct": _change(close, before, False), "change_note": None, "source": QUOTE_SOURCE}
    if found:
        kind = "OFFICIAL_CLOSE" if session is None or found["session"] >= session else "PRIOR_CLOSE"
        d = found.pop("session").isoformat()
        return {**common, **found, "price_kind": kind, "session": d, "as_of": d, "source": FILE_SOURCE,
                **({"wanted_session": session.isoformat()} if kind == "PRIOR_CLOSE" else {})}
    if live and live.get("price") is not None:
        return {**live, **common, "price_kind": "UNOFFICIAL"}
    return None
