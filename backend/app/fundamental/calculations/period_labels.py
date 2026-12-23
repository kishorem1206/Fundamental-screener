"""One reader for the period labels Indian companies print (23 Dec 2026).

Until now each reader had its own pattern. The quarterly one knew "quarter ended 30th June 2026" but not "quarter and half year
ended 30th September 2026", so every September filing was skipped as "quarter unparseable" and the operating figures stayed at June.

`when("Q2 FY27")`, `when("2QFY27")`, `when("Q2'FY26-27")` and `when("quarter ended September 30, 2026")` all give
("Q", 2026-09-30). Fiscal years end in March."""
from __future__ import annotations

import calendar
import re
from datetime import date

_MONTHS = {m.lower(): i for i, m in enumerate(calendar.month_abbr) if m}
_MONTH = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
_YEAR = r"(?:20)?(\d{2})(?:\s*[-–/]\s*(?:20)?(\d{2}))?(?![\d%]|[.,]\d)"                    # "27", "2027", "26-27", "2026-27"
_FY_MARKED = r"fy?\s*[-'’`]?\s*" + _YEAR                                                   # "FY27", "FY 2026-27", "FY-27", "F27"
_GAP = r"\s*(?:[-,'’`&]|of)?\s*(?:h1|h2|1h|2h|9m)?\s*"                                     # "Q2-FY27", "Q2'FY27", "Q2 & H1 FY27"
_QUARTER_END = {1: 6, 2: 9, 3: 12, 4: 3}

KINDS = ("Q", "H1", "9M", "FY", "AT")


def month_end(year: int, month: int) -> date:
    return date(year, month, calendar.monthrange(year, month)[1])


def year_before(end: date, years: int = 1) -> date:
    return month_end(end.year - years, end.month)


def quarter_before(day: date) -> date:
    """The quarter a results filing or call of this day is about: the last one that had ended."""
    month, year = (day.month - 1, day.year) if day.month > 1 else (12, day.year - 1)
    while month % 3:
        month, year = (month - 1, year) if month > 1 else (12, year - 1)
    return month_end(year, month)


def _fiscal(year: str, second: str | None) -> int:
    """"27" or "26-27" -> 2027."""
    return 2000 + int(second or year)


def _quarter(quarter: int, fiscal: int) -> date:
    return month_end(fiscal if quarter == 4 else fiscal - 1, _QUARTER_END[quarter])


# (pattern, what to make of a match), tried in this order; each gives (kind, period end) or None
def _of_quarter(m: re.Match) -> tuple[str, date] | None:
    return "Q", _quarter(int(m.group(1)), _fiscal(m.group(2), m.group(3)))


def _of_year_then_quarter(m: re.Match) -> tuple[str, date] | None:
    return "Q", _quarter(int(m.group(3)), _fiscal(m.group(1), m.group(2)))


def _of_calendar_quarter(m: re.Match) -> tuple[str, date] | None:
    return "Q", month_end(2000 + int(m.group(2)), int(m.group(1)) * 3)


def _of_half(m: re.Match) -> tuple[str, date] | None:
    return "H1", month_end(_fiscal(m.group(1), m.group(2)) - 1, 9)


def _of_nine(m: re.Match) -> tuple[str, date] | None:
    return "9M", month_end(_fiscal(m.group(1), m.group(2)) - 1, 12)


def _of_date(m: re.Match) -> tuple[str, date] | None:
    words = m.group("span") or ""
    day, month, year = m.group("d1") or m.group("d2"), m.group("m1") or m.group("m2"), int(m.group("y1") or m.group("y2"))
    del day
    end = month_end(year if year > 99 else 2000 + year, _MONTHS[month[:3].lower()])
    kind = ("Q" if re.search(r"quarter|three\s+months", words, re.I) else "H1" if re.search(r"half|six\s+months", words, re.I)
            else "9M" if re.search(r"nine\s+months", words, re.I) else "FY" if re.search(r"year", words, re.I) else "AT")
    return kind, end


_SPAN = (r"(?P<span>(?:quarter(?:\s*-\s*[1-4])?|three\s+months|half[- ]?year(?:ly)?|six\s+months|nine\s+months|(?:financial\s+|fiscal\s+)?year)"
         r"(?:\s*(?:and|&|,|/)\s*(?:the\s+)?(?:quarter|half[- ]?year(?:ly)?|six\s+months|nine\s+months|(?:financial\s+|fiscal\s+)?year))*\s+(?:period\s+)?(?:ended|ending)\s+(?:on\s+)?)")
_DATE = (r"(?:(?P<d1>\d{1,2})\s*(?:st|nd|rd|th)?\s*(?:of\s+)?[-\s]?(?P<m1>" + _MONTH[1:-len(")[a-z]*")] + r")[a-z]*\.?[-,\s]*(?P<y1>20\d{2}|\d{2})\b"
         r"|(?P<m2>" + _MONTH[1:-len(")[a-z]*")] + r")[a-z]*\.?\s*(?P<d2>\d{1,2})?(?:st|nd|rd|th)?[-',’\s]+(?P<y2>20\d{2}|\d{2})\b)")

_RULES: tuple[tuple[re.Pattern, object], ...] = (
    (re.compile(r"\bq\s?([1-4])" + _GAP + _FY_MARKED, re.I), _of_quarter),
    (re.compile(r"\b([1-4])\s?q" + _GAP + _FY_MARKED, re.I), _of_quarter),
    (re.compile(r"\bq\s?([1-4])\s*[-/,'’` ]?\s*['’`]?\s*(?=20\d{2}|\d{2}\s*[-–/]\s*\d{2}|\d{2}(?!\d))" + _YEAR, re.I), _of_quarter),  # "Q2 2026-27", "Q1-2027", "Q2'27"
    (re.compile(r"\b" + _FY_MARKED + r"\s*[-,]?\s*q([1-4])\b", re.I), _of_year_then_quarter),                                        # "FY27 Q2"
    (re.compile(r"\bq\s?([1-4])\s*[-,'’` ]*cy\s*['’]?\s*(?:20)?(\d{2})(?!\d)", re.I), _of_calendar_quarter),                         # a calendar-year company
    (re.compile(r"\b(?:hy?1|1h|hye|6m|half[- ]year)\s*[-,'’`]?\s*(?:ended\s*)?" + _FY_MARKED, re.I), _of_half),
    (re.compile(r"\bh1\s*[-/,'’` ]?\s*['’`]?\s*(?=20\d{2}|\d{2}\s*[-–/]\s*\d{2}|\d{2}(?!\d))" + _YEAR, re.I), _of_half),
    (re.compile(r"\b9m\s*[-,'’`]?\s*" + _FY_MARKED, re.I), _of_nine),
    (re.compile(_SPAN + _DATE, re.I), _of_date),
)
# the September inside the fiscal year "Sep FY26" (Screener's overview)
_MONTH_IN_YEAR = re.compile(r"\b" + _MONTH + r"\s+" + _FY_MARKED, re.I)
_NUMERIC_DATE = re.compile(r"\b\d{1,2}[./-](\d{1,2})[./-](20\d{2})\b")
_MONTH_YEAR = re.compile(r"\b" + _MONTH + r"\.?\s*(?:\d{1,2}(?:st|nd|rd|th)?\s*,\s*|[-'’, ]+)(20\d{2}|\d{2})\b", re.I)
_YEAR_ALONE = re.compile(r"(?:^|\b(?:ye|year ended|full year|in|as of|as at)\s*)(?:" + _FY_MARKED + r"|(?:20)?(\d{2})\s*[-–]\s*(?:20)?(\d{2}))\s*$", re.I)


def when(label: str | None) -> tuple[str, date] | None:
    """(kind, period end) of one label, or None when it names no period. Kinds: Q, H1, 9M, FY, or AT for a date."""
    s = re.sub(r"\s+", " ", (label or "").replace("Sept ", "Sep ").replace("sept ", "sep ")).strip()
    if not s:
        return None
    for pattern, make in _RULES:
        if m := pattern.search(s):
            return make(m)  # type: ignore[operator]
    if m := _MONTH_IN_YEAR.search(s):
        month, fy = _MONTHS[m.group(1).lower()], _fiscal(m.group(2), m.group(3))
        return "AT", month_end(fy - 1 if month >= 4 else fy, month)
    if "fy" not in s.lower() and (m := _MONTH_YEAR.search(s)):
        year = int(m.group(2))
        low = s.lower()
        kind = "Q" if "quarter" in low else "H1" if "six months" in low or "half" in low else "FY" if "year ended" in low else "AT"
        return kind, month_end(year if year > 99 else 2000 + year, _MONTHS[m.group(1).lower()])
    if (m := _NUMERIC_DATE.search(s)) and 1 <= int(m.group(1)) <= 12:
        return "AT", month_end(int(m.group(2)), int(m.group(1)))
    if m := _YEAR_ALONE.search(s):
        if m.group(3) and int(m.group(4)) != (int(m.group(3)) + 1) % 100:
            return None         # "20-30" is a range, not a fiscal year
        return "FY", month_end(_fiscal(m.group(1), m.group(2)) if m.group(1) else 2000 + int(m.group(4)), 3)
    return None


def quarter_end(text: str, today: date | None = None) -> date | None:
    """The quarter a results filing is about. The covering words come first ("for the quarter and half year ended 30th September
    2026"); failing those, the latest "Q2 FY27" on the page that has already ended, because a table of ratios runs from the oldest
    column to the newest and an outlook names quarters still to come."""
    s = re.sub(r"\s+", " ", text or "")
    today = today or date.today()
    for m in _RULES[-1][0].finditer(s):
        kind, end = _of_date(m)
        if kind != "FY" and end.month in (3, 6, 9, 12):
            return end
    labels = [make(m)[1] for pattern, make in _RULES if make in (_of_quarter, _of_year_then_quarter) for m in pattern.finditer(s)]  # type: ignore[operator,index]
    labels = [end for end in labels if end <= today]
    if labels:
        return max(labels)
    for m in _RULES[-1][0].finditer(s):
        return _of_date(m)[1]
    return None
