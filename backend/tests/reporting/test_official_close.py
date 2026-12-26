"""An end-of-day report goes by NSE's official close of the last session that was over when it was made (user, 26 Dec 2026)."""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

import pytest
from sqlalchemy import text

from app.infrastructure.database.models import NseBhavcopy, Stock
from app.prices import official_close as oc
from app.reporting import against_close, consistency, report_check

FRI, MON, TUE = date(2031, 1, 3), date(2031, 1, 6), date(2031, 1, 7)      # days no real file is on file for


def at(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=oc.IST).astimezone(timezone.utc)


@pytest.fixture
def listed(db):
    now = datetime.now(timezone.utc)
    ids = [f"TEST:{uuid.uuid4().hex[:10].upper()}" for _ in range(2)]
    for sid in ids:
        db.add(Stock(id=sid, symbol=sid[5:], exchange="TEST", company_name="Test Ltd", is_active=True, created_at=now, updated_at=now))
    db.flush()
    return ids


def close(db, sid, day, price, before=None, series="EQ"):
    db.add(NseBhavcopy(symbol=sid[5:], stock_id=sid, series=series, bar_date=day, close=price, prev_close=before, read_at=datetime.now(timezone.utc)))
    db.flush()


def quote(day: str, last: float, close_price=None, before=1543.3):
    return {"price": last, "as_of": f"{day} 16:00:00", "source": "NSE", "change_pct": -3.45, "currency": "INR",
            "nse_quote": {"last_price": last, "close_price": close_price, "previous_close": before, "as_of": f"{day} 16:00:00", "change_pct": -3.45}}


def test_the_close_is_used_and_the_last_trade_is_kept_beside_it(db, listed):
    a, _ = listed
    close(db, a, FRI, 1496.5, 1543.3)
    p = oc.for_report(db, a, at(FRI, 21, 30), quote("03-Jan-2031", 1490.0))
    assert (p["price"], p["price_kind"], p["session"], p["adjusted"]) == (1496.5, "OFFICIAL_CLOSE", "2031-01-03", False)
    assert p["change_pct"] == pytest.approx((1496.5 / 1543.3 - 1) * 100) and round(p["change_pct"], 2) == -3.03       # not NSE's own −3.45, which is of the last trade
    assert p["last_trade"] == {"price": 1490.0, "at": "03-Jan-2031 16:00:00", "source": "NSE"}


@pytest.mark.parametrize("when", [at(date(2031, 1, 4), 11), at(date(2031, 1, 5), 23), at(MON, 9), at(MON, 15, 40)])
def test_weekend_early_morning_and_open_market_go_by_the_session_before(db, listed, when):
    """Monday's candle and quote exist at 15:40, and neither is a close yet."""
    a, _ = listed
    close(db, a, FRI, 100.0, 99.0)
    close(db, a, MON, 120.0, 100.0)
    p = oc.for_report(db, a, when, quote("06-Jan-2031", 119.0, 120.0))
    assert (p["price"], p["session"], p["price_kind"]) == (100.0, "2031-01-03", "OFFICIAL_CLOSE")


def test_an_old_report_never_takes_a_later_days_close_or_todays_quote(db, listed):
    a, _ = listed
    close(db, a, FRI, 100.0)
    close(db, a, TUE, 150.0)
    p = oc.for_report(db, a, at(MON, 20), quote("07-Jan-2031", 151.0, 150.0))
    assert (p["price"], p["session"]) == (100.0, "2031-01-03")


def test_the_evening_before_the_file_is_in_the_quotes_own_close_is_used_never_its_last_trade(db, listed):
    a, _ = listed
    close(db, a, FRI, 100.0)
    p = oc.for_report(db, a, at(MON, 16, 20), quote("06-Jan-2031", 119.0, 120.0, before=100.0))
    assert (p["price"], p["session"], p["source"]) == (120.0, "2031-01-06", oc.QUOTE_SOURCE) and p["change_pct"] == pytest.approx(20)
    without = oc.for_report(db, a, at(MON, 16, 20), quote("06-Jan-2031", 119.0, None))
    assert (without["price"], without["price_kind"], without["wanted_session"]) == (100.0, "PRIOR_CLOSE", "2031-01-06")


def test_a_stock_not_traded_that_day_gives_the_dated_close_before(db, listed):
    a, other = listed
    close(db, a, FRI, 100.0)
    close(db, other, MON, 5.0)
    p = oc.for_report(db, a, at(MON, 20), None)
    assert (p["price"], p["price_kind"], p["session"], p["wanted_session"]) == (100.0, "PRIOR_CLOSE", "2031-01-03", "2031-01-06")


def test_no_close_of_nses_is_named_as_such_and_no_price_is_none(db, listed):
    a, _ = listed
    p = oc.for_report(db, a, at(MON, 20), {"price": 42.0, "source": "Yahoo Finance", "as_of": "2031-01-06T15:30:00+05:30"})
    assert (p["price"], p["price_kind"], p["source"]) == (42.0, "UNOFFICIAL", "Yahoo Finance")
    assert oc.for_report(db, a, at(MON, 20), None) is None


def test_a_split_day_is_not_compared_with_the_day_before(db, listed):
    a, _ = listed
    close(db, a, FRI, 1000.0)
    close(db, a, MON, 101.0, 1000.0)
    db.execute(text("insert into nse_corporate_actions (stock_id, ex_date, purpose, action_type, retrieved_at) values (:s, :d, 'test', 'SPLIT', now())"), {"s": a, "d": MON})
    p = oc.for_report(db, a, at(MON, 20), None)
    assert p["price"] == 101.0 and p["change_pct"] is None and "split" in p["change_note"]


def test_the_main_series_is_read_not_a_block_deal(db, listed):
    a, _ = listed
    close(db, a, FRI, 90.0, series="BL")
    close(db, a, FRI, 100.0)
    assert oc.from_file(db, a, FRI)["price"] == 100.0


# ── what is worked out from it ────────────────────────────────────────────────
def test_everything_is_worked_out_on_the_unrounded_close():
    row, = against_close.methods([{"method": "x", "value": 1815.73}], 1496.5)
    assert (row["upside_pct"], row["margin_of_safety_pct"], row["price_above_value_pct"]) == (21.3, 17.6, None)
    above, none = against_close.methods([{"value": 100.0}, {"value": None, "upside_pct": 5}], 156.25)
    assert (above["price_above_value_pct"], above["margin_of_safety_pct"]) == (56.3, None) and "upside_pct" not in none
    t = against_close.consensus({"target_price_mean": 1772.0, "price_at_capture": 1490.0, "implied_upside_pct": 18.93}, {"price": 1496.5, "session": "2026-12-24", "price_kind": "OFFICIAL_CLOSE"})
    assert round(t["implied_upside_pct"], 2) == 18.41 and t["price_at_capture"] == 1490.0


def test_a_saved_report_opens_on_the_close_and_its_scores_and_multiples_stay():
    full = {"overall_score": 80.7, "metrics": {"market_cap": 2.3e9, "pe_ratio": 45.0}, "company_info": {"market_cap": 9.9, "current_price": {"price": 153.0, "as_of": "2026-09-25T06:27:10"}}}
    p = {"price": 150.0, "price_kind": "OFFICIAL_CLOSE", "session": "2026-09-24"}
    out = against_close.put_in(full, p, {"shares_outstanding": 1.5e7})
    assert out["company_info"]["market_cap"] == 150.0 * 1.5e7 and out["company_info"]["multiples_at"] == {"market_cap": 2.3e9, "price": 153.0, "at": "2026-09-25T06:27:10"}
    assert out["metrics"] is full["metrics"] and out["overall_score"] == 80.7 and full["company_info"]["current_price"]["price"] == 153.0
    assert against_close.put_in(out, {"price": 1.0}, {}) is out      # once only
    assert "multiples_at" not in against_close.put_in({**full, "metrics": {"market_cap": 2.25e9}}, p, {"shares_outstanding": 1.5e7})["company_info"]


def test_a_last_trade_does_not_pass_as_the_close():
    assert report_check._compare("Share price", {"cover": 1490.0, "market data": 1496.5}, abs_=0.005)["status"] == "MISMATCH"
    full = {"company_info": {"current_price": {"price": 469.80, "as_of": "2026-12-24"}}}
    out = consistency.audit(full, {"/bie/X/research-context": {"relative": {"close": 469.85, "as_of": "2026-12-24"}, "fair_values": {"price": 469.85}}})
    assert next(r for r in out["rows"] if r["figure"] == "Share price")["status"] == "DIFFERENT"      # five paise apart is two prices
