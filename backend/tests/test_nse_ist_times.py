"""NSE's filing times are on the Indian clock: the parser tags them IST (until 7 Dec 2026 it tagged them UTC, which
put every stored time 5½ hours late). Dates read back from the database (UTC) are taken on the Indian calendar."""
from datetime import date, datetime, timedelta, timezone

from app.ingestion.nse_filings import IST, _parse_datetime, ist_date


def test_parser_tags_the_indian_clock():
    t = _parse_datetime("08-Oct-2026 22:07:30")
    assert t.utcoffset() == timedelta(hours=5, minutes=30)
    assert t.astimezone(timezone.utc) == datetime(2026, 10, 8, 16, 37, 30, tzinfo=timezone.utc)
    assert _parse_datetime("14-May-2026").astimezone(IST).date() == date(2026, 5, 14)
    assert _parse_datetime("") is None


def test_dates_are_indian_calendar_dates():
    after_midnight = datetime(2026, 7, 9, 18, 36, tzinfo=timezone.utc)        # 00:06 IST on 10 Jul
    assert ist_date(after_midnight) == date(2026, 7, 10) and after_midnight.date() == date(2026, 7, 9)
    assert ist_date(None) is None
