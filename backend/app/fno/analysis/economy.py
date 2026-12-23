"""The economic calendar: which figures come out when, and what they were last time.

Dates. The US ones are the published schedules for 2027 (White House budget office, the National
Association of Realtors, the Federal Reserve). India and China publish no year-long list that a
program may read, so those follow the day of the month they normally use and are marked `usual`.
Extend the tables below once a year; `LAST_DAY` tells the page how far they reach.
"""
from __future__ import annotations

import calendar
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from .pricing import IST

NEW_YORK = ZoneInfo("America/New_York")
FIRST_DAY, LAST_DAY = date(2026, 9, 1), date(2027, 12, 31)
RECENT = 8  # earlier figures shown with each event


@dataclass(frozen=True)
class Indicator:
    country: str  # US, IN or CN
    name: str
    impact: str
    at: str  # local time in New York, or in India for the other two
    unit: str  # %, K (thousands), M (millions)
    source: str
    url: str
    what: str
    why: str


_BLS, _CENSUS = "US Bureau of Labor Statistics", "US Census Bureau"
_FED, _MOSPI = "US Federal Reserve", "Ministry of Statistics, India"
_NBS = "National Bureau of Statistics, China"
_FRED = "https://fred.stlouisfed.org/series/"
INDICATORS: dict[str, Indicator] = {
    "us_new_homes": Indicator("US", "New Home Sales", "Medium", "10:00", "M", _CENSUS, _FRED + "HSN1F",
        "Newly built houses sold in the month, at a yearly rate.",
        "An early sign of how US interest rates are affecting spending. It rarely moves Indian indices on its own."),
    "us_existing_homes": Indicator("US", "Existing Home Sales", "Medium", "10:00", "M", "National Association of Realtors", _FRED + "EXHOSLUSM495S",
        "Houses resold in the month, at a yearly rate.",
        "Shows how US interest rates are affecting housing. It rarely moves Indian indices on its own."),
    "us_claims": Indicator("US", "Initial Jobless Claims", "Medium", "08:30", "K", "US Department of Labor", _FRED + "ICSA",
        "People who asked for unemployment benefit for the first time in the week.",
        "The most frequent reading of the US job market. A sudden rise can shift expectations for US interest rates."),
    "us_payrolls": Indicator("US", "Non-Farm Payrolls", "Medium", "08:30", "K", _BLS, _FRED + "PAYEMS",
        "Change in the number of people employed outside farming, compared with the month before.",
        "One of the biggest monthly movers of the dollar and US bond yields, which foreign funds watch when they buy or sell in India. It comes out after Indian markets close, so it shows up as a gap at the next open."),
    "us_cpi": Indicator("US", "Inflation Rate YoY", "Medium", "08:30", "%", _BLS, _FRED + "CPIAUCNS",
        "Consumer prices compared with the same month a year earlier.",
        "Drives expectations for US interest rates. It comes out after Indian markets close, so it shows up as a gap at the next open."),
    "us_retail": Indicator("US", "Retail Sales YoY", "Medium", "08:30", "%", _CENSUS, _FRED + "RSAFS",
        "Money spent in shops and restaurants compared with the same month a year earlier.",
        "Consumer spending is most of the US economy, so this feeds into interest rate expectations."),
    "us_ip": Indicator("US", "Industrial Production YoY", "Low", "09:15", "%", _FED, _FRED + "INDPRO",
        "Output of factories, mines and utilities compared with a year earlier.",
        "Moves slowly and is seldom a surprise."),
    "us_fed": Indicator("US", "Fed Interest Rate Decision", "High", "14:00", "%", _FED, "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm",
        "The upper end of the interest rate range set by the US Federal Reserve.",
        "The largest scheduled global event. It comes after Indian markets close, so option prices tend to hold extra premium until the next open and lose it soon after."),
    "us_minutes": Indicator("US", "FOMC Minutes", "High", "14:00", "", _FED, "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm",
        "The detailed record of the last Federal Reserve meeting, published three weeks later.",
        "It can change what traders expect from the next meeting. There is no figure to compare."),
    "in_cpi": Indicator("IN", "Inflation Rate YoY", "Medium", "16:00", "%", _MOSPI, "https://www.mospi.gov.in",
        "Consumer prices compared with the same month a year earlier.",
        "The number the Reserve Bank of India aims to keep near 4%. Banks and BANKNIFTY react most, normally at the next open because it comes out after the close."),
    "in_wpi": Indicator("IN", "WPI Inflation YoY", "Medium", "12:00", "%", "Office of the Economic Adviser, India", "https://eaindustry.nic.in",
        "Wholesale prices compared with the same month a year earlier.",
        "Comes out during market hours. It matters more for company costs than for interest rates."),
    "in_iip": Indicator("IN", "Industrial Production YoY", "Medium", "16:00", "%", _MOSPI, "https://www.mospi.gov.in",
        "Output of India’s factories, mines and power plants compared with a year earlier.",
        "A broad reading of activity, about a month old when it comes out."),
    "in_gdp_year": Indicator("IN", "Fiscal Year GDP Growth", "High", "16:00", "%", _MOSPI, "https://www.mospi.gov.in",
        "The first official estimate of growth for the whole financial year, after inflation.",
        "It sets the background for the Budget, which follows on 1 February."),
    "in_gdp": Indicator("IN", "GDP Growth Rate YoY", "High", "16:00", "%", _MOSPI, "https://www.mospi.gov.in",
        "Growth of the Indian economy in the quarter compared with a year earlier, after inflation.",
        "A large surprise shows up as a gap at the next open."),
    "in_rbi": Indicator("IN", "RBI Interest Rate Decision", "High", "10:00", "%", "Reserve Bank of India", "https://www.rbi.org.in",
        "The repo rate, at which the Reserve Bank of India lends to banks.",
        "It is announced while the market is open. BANKNIFTY option premiums tend to rise in the days before and fall within minutes of the statement."),
    "cn_pmi": Indicator("CN", "NBS Manufacturing PMI", "Low", "07:00", "", _NBS, "https://www.stats.gov.cn/english/",
        "A survey of factory managers. Above 50 means activity is growing, below 50 means it is shrinking.",
        "Matters mostly for metal shares."),
    "cn_gdp": Indicator("CN", "GDP Growth Rate YoY", "Medium", "07:30", "%", _NBS, "https://www.stats.gov.cn/english/",
        "Growth of the Chinese economy in the quarter compared with a year earlier.",
        "It comes out before Indian markets open, and matters mostly for metal and oil shares."),
}

# Day of the month for each release, January first. Reports cover the month before.
_US_2027 = {
    "us_payrolls": (8, 5, 5, 2, 7, 4, 2, 6, 3, 8, 5, 3),
    "us_cpi": (13, 11, 10, 13, 12, 10, 14, 11, 14, 14, 10, 10),
    "us_retail": (15, 17, 16, 16, 14, 16, 16, 16, 16, 15, 16, 15),
    "us_new_homes": (27, 24, 23, 23, 25, 24, 26, 24, 24, 26, 24, 22),
    "us_existing_homes": (12, 10, 9, 12, 11, 8, 12, 10, 9, 12, 9, 9),
    "us_ip": (15, 17, 15, 15, 17, 16, 16, 17, 16, 18, 17, 16),
}
_US_2026 = {  # September to December
    "us_payrolls": (4, 2, 6, 4), "us_cpi": (11, 14, 10, 10), "us_retail": (16, 15, 17, 16),
    "us_new_homes": (24, 27, 25, 23), "us_existing_homes": (10, 13, 12, 9), "us_ip": (18, 16, 17, 16),
}
_FED_DAYS = [date(2026, 7, 29), date(2026, 9, 16), date(2026, 10, 28), date(2026, 12, 9), date(2027, 1, 27), date(2027, 3, 17), date(2027, 4, 28),
             date(2027, 6, 9), date(2027, 7, 28), date(2027, 9, 15), date(2027, 10, 27), date(2027, 11, 17)]
_RBI_DAYS = [date(2026, 8, 5), date(2026, 10, 7), date(2026, 12, 4), date(2027, 2, 5)]  # later ones are not announced yet
_CHINA_GDP = {date(2027, 1, 18): "2026-Q4", date(2027, 4, 16): "2027-Q1", date(2027, 7, 15): "2027-Q2", date(2027, 10, 18): "2027-Q3"}


def us_holidays(year: int) -> dict[date, str]:
    """New York Stock Exchange holidays, by the exchange's own rules."""
    def nth(month: int, weekday: int, n: int) -> date:
        first = date(year, month, 1)
        return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))
    def observed(d: date) -> date:
        return d + timedelta(days={5: -1, 6: 1}.get(d.weekday(), 0))
    a, b, c = year % 19, year // 100, year % 100
    d = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    e = (32 + 2 * (b % 4) + 2 * (c // 4) - d - c % 4) % 7
    f = d + e - 7 * ((a + 11 * d + 22 * e) // 451) + 114
    easter = date(year, f // 31, f % 31 + 1)
    last_may = date(year, 5, 31)
    out = {
        nth(1, 0, 3): "Martin Luther King Jr. Day", nth(2, 0, 3): "Washington’s Birthday", easter - timedelta(days=2): "Good Friday",
        last_may - timedelta(days=last_may.weekday()): "Memorial Day", observed(date(year, 6, 19)): "Juneteenth",
        observed(date(year, 7, 4)): "Independence Day", nth(9, 0, 1): "Labor Day", nth(11, 3, 4): "Thanksgiving Day",
        observed(date(year, 12, 25)): "Christmas",
    }
    new_year = date(year, 1, 1)
    if new_year.weekday() != 5:  # on a Saturday it is not moved into the old year
        out[observed(new_year)] = "New Year’s Day"
    return dict(sorted(out.items()))


def _months() -> Iterator[date]:
    d = FIRST_DAY
    while d <= LAST_DAY:
        yield d
        d = (d + timedelta(days=32)).replace(day=1)


def _month_before(d: date) -> str:
    return (d.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")


def financial_year(d: date) -> str:
    start = d.year - (d.month < 4)
    return f"{start}-{(start + 1) % 100:02d}"


def schedule(closed: set[date]) -> list[tuple[str, date, str | None, bool]]:
    """(indicator, local release day, period it covers, usual). `closed` holds NSE holidays."""
    def working(d: date, step: int = 1) -> date:
        while d.weekday() >= 5 or d in closed:
            d += timedelta(days=step)
        return d
    out: list[tuple[str, date, str | None, bool]] = []
    for table, year, first in ((_US_2026, 2026, 9), (_US_2027, 2027, 1)):
        for key, days in table.items():
            out += [(key, d := date(year, first + i, n), _month_before(d), False) for i, n in enumerate(days)]
    off = {**us_holidays(2026), **us_holidays(2027)}
    d = FIRST_DAY + timedelta(days=(3 - FIRST_DAY.weekday()) % 7)
    while d <= LAST_DAY:
        out.append(("us_claims", d - timedelta(days=1) if d in off else d, (d - timedelta(days=5)).isoformat(), False))
        d += timedelta(days=7)
    out += [("us_fed", x, x.isoformat(), False) for x in _FED_DAYS]
    out += [("us_minutes", x + timedelta(days=21), None, False) for x in _FED_DAYS]
    out += [("in_rbi", x, x.isoformat(), False) for x in _RBI_DAYS]
    out += [("cn_gdp", x, period, True) for x, period in _CHINA_GDP.items()]
    for m in _months():
        end = m.replace(day=calendar.monthrange(m.year, m.month)[1])
        out += [("in_cpi", working(m.replace(day=12)), _month_before(m), True),
                ("in_wpi", working(m.replace(day=14)), _month_before(m), True),
                ("in_iip", working(m.replace(day=28)), _month_before(m), True),
                ("cn_pmi", end, m.strftime("%Y-%m"), True)]
        if m.month == 1:
            out.append(("in_gdp_year", working(m.replace(day=7)), financial_year(m), True))
        if m.month in (2, 5, 8, 11):
            quarter = m - timedelta(days=60)  # a day in the quarter being reported
            out.append(("in_gdp", working(end, -1), f"{financial_year(quarter)} Q{(quarter.month - 4) % 12 // 3 + 1}", True))
    return [x for x in out if FIRST_DAY <= x[1] <= LAST_DAY]


def moment(key: str, day: date) -> datetime:
    i = INDICATORS[key]
    return datetime.combine(day, time.fromisoformat(i.at), NEW_YORK if i.country == "US" else IST).astimezone(IST)


def period_before(period: str) -> str:
    if "-Q" in period:
        y, q = int(period[:4]), int(period[-1])
        return f"{y}-Q{q - 1}" if q > 1 else f"{y - 1}-Q4"
    if " Q" in period:
        y, q = int(period[:4]), int(period[-1])
        return f"{period[:7]} Q{q - 1}" if q > 1 else f"{y - 1}-{y % 100:02d} Q4"
    if len(period) == 10:
        return (date.fromisoformat(period) - timedelta(days=7)).isoformat()
    y, m = int(period[:4]), int(period[5:7])
    return _month_before(date(y, m, 1)) if period not in _YEARS else f"{y - 1}-{y % 100:02d}"


# "2026-27" is a financial year and "2026-07" a month; years this century never clash with months after 2012.
_YEARS = {f"{y}-{(y + 1) % 100:02d}" for y in range(2012, 2060)}


def period_label(period: str | None) -> str:
    if not period:
        return ""
    if "-Q" in period:
        return f"Q{period[-1]} {period[:4]}"
    if " Q" in period:
        return f"Q{period[-1]} FY {period[2:7]}"
    if period in _YEARS:
        return f"FY {period[2:]}"
    if len(period) == 10:
        d = date.fromisoformat(period)
        return f"week to {d.day} {d:%b}"
    return f"{date.fromisoformat(period + '-01'):%b %Y}"


def show(v: float | None, unit: str) -> str | None:
    if v is None:
        return None
    n, digits = {"M": (v / 1e6, 3), "K": (v / 1e3, 0)}.get(unit, (v, 2))
    text = f"{n:.{digits}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return ("0" if text == "-0" else text).replace("-", "−") + unit


def parse(text: str) -> float | None:
    """A figure such as 655K, 3.0% or -6K."""
    text = text.strip().replace(",", "")
    scale = {"K": 1e3, "M": 1e6, "B": 1e9, "%": 1}.get(text[-1:], None)
    try:
        return float(text[:-1]) * scale if scale else float(text)
    except ValueError:
        return None


def events(values: dict[str, dict[str, float]], expected: dict[str, str], holidays: dict[date, str], now: datetime) -> list[dict]:
    """Every row of the calendar, oldest first. `expected` is keyed "indicator|day in India"."""
    out = []
    next_fed = min((d for d in _FED_DAYS if moment("us_fed", d) > now), default=None)
    for key, day, period, usual in schedule(set(holidays)):
        i, at, held = INDICATORS[key], moment(key, day), values.get(key, {})
        out_already = at <= now
        # A Fed decision applies from the next day, and the one before it is whatever stood until then.
        earlier = sorted(p for p in held if period and p < period)
        if key == "us_fed":
            actual = held.get((day + timedelta(days=1)).isoformat()) if out_already else None
            previous = held.get(day.isoformat()) if out_already else held[max(held)] if held and day == next_fed else None
            earlier = []
        else:
            actual = held.get(period) if period and out_already else None
            previous = held.get(period_before(period)) if period and key != "in_rbi" else None
        forecast = expected.get(f"{key}|{at.date()}")
        label = period_label(period) if key not in ("us_fed", "in_rbi") else ""
        out.append({
            "id": f"{key}|{day}", "at": at.isoformat(), "all_day": False, "country": i.country, "name": i.name, "period": label,
            "impact": i.impact, "usual": usual, "expected": show(parse(forecast), i.unit) if forecast else None,
            "actual": show(actual, i.unit), "previous": show(previous, i.unit),
            "what": i.what, "why": i.why, "source": i.source, "url": i.url,
            "recent": [{"period": period_label(p), "value": show(held[p], i.unit)} for p in reversed(earlier[-RECENT:])],
        })
    for day, name in holidays.items():
        if day.weekday() < 5:
            out.append({
                "id": f"holiday|{day}", "at": datetime.combine(day, time(), IST).isoformat(), "all_day": True, "country": "IN",
                "name": f"Market Holiday: {name}", "period": "", "impact": "Low", "usual": False, "expected": None, "actual": None, "previous": None,
                "what": "NSE and BSE are closed for trading.",
                "why": "Options keep losing time value over the holiday. An expiry that falls on it moves to the trading day before.",
                "source": "NSE", "url": "https://www.nseindia.com/resources/exchange-communication-holidays", "recent": []})
    return sorted(out, key=lambda e: (e["at"], e["country"], e["name"]))


Convert = Callable[[dict[str, float]], dict[str, float]]


def yearly_change(levels: dict[str, float], digits: int = 1) -> dict[str, float]:
    """Percent change from the same month a year earlier."""
    before = lambda p: f"{int(p[:4]) - 1}{p[4:]}"  # noqa: E731
    return {p: round((v / levels[before(p)] - 1) * 100, digits) for p, v in levels.items() if levels.get(before(p))}


def monthly_change(levels: dict[str, float]) -> dict[str, float]:
    return {p: v - levels[period_before(p)] for p, v in levels.items() if period_before(p) in levels}
