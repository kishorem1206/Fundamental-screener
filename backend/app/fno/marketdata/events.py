"""Holidays, company events and economic figures, kept in `data/calendar.json`.

NSE lists its holidays, dividends, splits, bonuses and results dates. Economic figures come from
FRED (St. Louis Fed) and India's statistics ministry, and forecasts from Forex Factory's weekly
export. Each source is asked on its own schedule, and one that fails leaves the others alone.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import re
import threading
import urllib.error
import urllib.request
from collections.abc import Callable
from datetime import date, datetime, timedelta
from fractions import Fraction
from pathlib import Path

from .. import DATA
from ..analysis import economy
from ..analysis.pricing import IST
from ..data.bhavcopy import NoDataForDate, _fetch

NSE = "https://www.nseindia.com/api/"
SECTORS_URL = "https://nsearchives.nseindia.com/content/indices/ind_nifty500list.csv"
NIFTY50_URL = "https://nsearchives.nseindia.com/content/indices/ind_nifty50list.csv"
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}&cosd={}"
FORECASTS_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
MOSPI = "https://api.mospi.gov.in/api/"
BACK, AHEAD = 31, 120  # days of company events asked for
LIQUID = 10_000  # contracts traded in one session

FORECASTS = {
    ("USD", "New Home Sales"): "us_new_homes", ("USD", "Existing Home Sales"): "us_existing_homes",
    ("USD", "Unemployment Claims"): "us_claims", ("USD", "Non-Farm Employment Change"): "us_payrolls",
    ("USD", "CPI y/y"): "us_cpi", ("USD", "Federal Funds Rate"): "us_fed",
    ("CNY", "Manufacturing PMI"): "cn_pmi", ("CNY", "GDP q/y"): "cn_gdp",
}
# China's statistics office refuses programs. These two came from the user's saved Sensibull page;
# later ones come from the "previous" column of the forecasts.
CHINA_START = {"cn_pmi": {"2026-11": 49.4}, "cn_gdp": {"2026-Q3": 4.5}}
_FAILED = (urllib.error.URLError, TimeoutError, ConnectionError, NoDataForDate, ValueError, KeyError, TypeError, IndexError, AttributeError)


def _plain(url: str) -> bytes:
    """FRED leaves a browser's user agent hanging, so say plainly that this is a program."""
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "optionsbot"}), timeout=25) as r:
        return r.read()


# Reading ------------------------------------------------------------------------------------

def _day(text: str) -> date:
    return datetime.strptime(text.strip(), "%d-%b-%Y").date()


def read_holidays(blob: bytes) -> dict[str, str]:
    """Days the futures and options market is closed, weekends included."""
    rows = json.loads(blob)["FO"]
    return {_day(r["tradingDate"]).isoformat(): r["description"].rstrip("* ").strip() for r in rows}


def read_nifty50(blob: bytes) -> list[str]:
    names = [r["Symbol"] for r in csv.DictReader(io.StringIO(blob.decode("utf-8-sig")))]
    if not 45 <= len(names) <= 55:
        raise ValueError("not the NIFTY 50 list")
    return names


def read_sectors(blob: bytes) -> dict[str, list[str]]:
    rows = {r["Symbol"]: [r["Company Name"], r["Industry"]] for r in csv.DictReader(io.StringIO(blob.decode("utf-8-sig")))}
    if len(rows) < 100:
        raise ValueError("not the NIFTY 500 list")
    return rows


_AMOUNT = r"(?:Rs|Re)\.?\s*([\d.]+)"
_DIVIDEND = re.compile(r"((?:interim|final|special)\s+)?dividend\s*-?\s*" + _AMOUNT, re.I)
_SPLIT = re.compile(r"from\s+" + _AMOUNT + r".*?to\s+" + _AMOUNT, re.I)
_BONUS = re.compile(r"bonus\D*(\d+)\s*:\s*(\d+)", re.I)


def _plainly(x: Fraction) -> str:
    return str(x.numerator) if x.denominator == 1 else f"{x.numerator}/{x.denominator}"


def read_action(subject: str) -> list[tuple[str, str, float]]:
    """[(kind, wording, how many shares one share becomes)]. Empty for things that are not events."""
    out: list[tuple[str, str, float]] = []
    text = " ".join(subject.split())
    if paid := _DIVIDEND.findall(text):
        words = [f"{(kind.strip() + ' dividend').strip().capitalize()} of ₹{amount.rstrip('.')} per share" for kind, amount in paid]
        out.append(("Dividend", ", ".join(words), 1))
    elif "dividend" in text.lower():
        out.append(("Dividend", text, 1))
    if (m := _BONUS.search(text)) and int(m[2]):
        new, held = int(m[1]), int(m[2])
        out.append(("Bonus", f"{new} new {'share' if new == 1 else 'shares'} for every {held} held", float(1 + Fraction(new, held))))
    if (m := _SPLIT.search(text)) and float(m[2]):
        ratio = Fraction(m[1].rstrip(".")) / Fraction(m[2].rstrip("."))
        words = f"Each share becomes {_plainly(ratio)}" if ratio > 1 else f"Every {_plainly(1 / ratio)} shares become 1"
        out.append(("Split", f"{words} (face value ₹{m[1]} to ₹{m[2]})", float(ratio)))
    if not out and re.search(r"rights|demerger|buy ?back|scheme|amalgamation|reduction", text, re.I):
        out.append(("Other", text, 1))
    return out


def read_actions(blob: bytes) -> list[dict]:
    return [{"day": _day(r["exDate"]).isoformat(), "symbol": r["symbol"], "name": r["comp"], "subject": r["subject"]}
            for r in json.loads(blob) if r.get("series") in ("EQ", "BE") and r.get("exDate", "-") != "-"]


def read_results(blob: bytes) -> list[dict]:
    return [{"day": _day(r["date"]).isoformat(), "symbol": r["symbol"], "name": r["company"]}
            for r in json.loads(blob) if "financial results" in r["purpose"].lower()]


def results_quarter(day: date) -> str:
    """Results are for the quarter that ended before the meeting."""
    ended = day.replace(day=1, month=(day.month - 1) // 3 * 3 + 1) - timedelta(days=1)
    return f"Q{(ended.month - 4) % 12 // 3 + 1} FY {economy.financial_year(ended)[2:]}"


def read_fred(blob: bytes) -> dict[str, float]:
    rows = list(csv.reader(io.StringIO(blob.decode())))
    if not rows or rows[0][0].lower() not in ("observation_date", "date"):
        raise ValueError("not a FRED file")
    return {d: float(v) for d, v in rows[1:] if v not in (".", "")}


def _monthly(blob: bytes) -> dict[str, float]:
    return {d[:7]: v for d, v in read_fred(blob).items()}


def _scaled(rows: dict[str, float], by: float) -> dict[str, float]:
    return {p: round(v * by) for p, v in rows.items()}


def read_mospi(blob: bytes, field: str) -> dict[str, float]:
    """Figures by period: 2026-11 for a month, "2026-27 Q2" for a quarter, 2026-27 for a year."""
    out: dict[str, float] = {}
    for r in json.loads(blob)["data"]:
        if r.get(field) in (None, ""):
            continue
        year = str(r["year"])
        period = f"{year}-{datetime.strptime(r['month'], '%B').month:02d}" if r.get("month") else f"{year} {r['quarter']}" if r.get("quarter") else year
        out.setdefault(period, float(r[field]))
    if not out:
        raise ValueError("no figures in the reply")
    return out


def _figures(now: date) -> dict[str, Callable[[], dict[str, float]]]:
    since, lately = now.replace(year=now.year - 2, month=1, day=1), now - timedelta(days=150)
    fred = lambda series, start=since: _plain(FRED_URL.format(series, start))  # noqa: E731
    mospi = lambda path, field: read_mospi(_plain(MOSPI + path), field)  # noqa: E731
    return {
        "us_new_homes": lambda: _scaled(_monthly(fred("HSN1F")), 1000),
        "us_existing_homes": lambda: _monthly(fred("EXHOSLUSM495S")),
        "us_claims": lambda: read_fred(fred("ICSA", lately)),
        "us_payrolls": lambda: _scaled(economy.monthly_change(_monthly(fred("PAYEMS"))), 1000),
        "us_cpi": lambda: economy.yearly_change(_monthly(fred("CPIAUCNS"))),
        "us_retail": lambda: economy.yearly_change(_monthly(fred("RSAFS"))),
        "us_ip": lambda: economy.yearly_change(_monthly(fred("INDPRO"))),
        "us_fed": lambda: read_fred(fred("DFEDTARU", lately)),
        "in_cpi": lambda: mospi("cpi/getCPIData?base_year=2024&state_code=1&sector_code=3&division_code=0&limit=24", "inflation"),
        "in_wpi": lambda: economy.yearly_change(mospi("wpi/getWpiRecords?base_year=2022-23&major_group_code=1000000000&limit=40", "index_value"), 2),
        "in_iip": lambda: mospi("iip/getIIPMonthly?base_year=2022-23&type=General&limit=24", "growth_rate"),
        "in_gdp_year": lambda: mospi("nas/getNASData?base_year=2022-23&series=Current&frequency_code=1&indicator_code=22&limit=10", "constant_price"),
        "in_gdp": lambda: mospi("nas/getNASData?base_year=2022-23&series=Current&frequency_code=2&indicator_code=22&limit=40", "constant_price"),
    }


def read_forecasts(blob: bytes) -> tuple[dict[str, str], dict[str, dict[str, float]]]:
    """(forecasts by "indicator|day in India", China's figures for the period before)."""
    periods = {(key, day): period for key, day, period, _ in economy.schedule(set()) if key.startswith("cn_")}
    expected: dict[str, str] = {}
    china: dict[str, dict[str, float]] = {}
    for r in json.loads(blob):
        key = FORECASTS.get((r["country"], r["title"]))
        if not key:
            continue
        day = datetime.fromisoformat(r["date"]).astimezone(IST).date()
        if r.get("forecast"):
            expected[f"{key}|{day}"] = r["forecast"]
        period, before = periods.get((key, day)), economy.parse(r.get("previous") or "")
        if period and before is not None:
            china.setdefault(key, {})[economy.period_before(period)] = before
    return expected, china


# Storing ------------------------------------------------------------------------------------

_LOCK = threading.Lock()


class CalendarStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def stamp(self) -> int:
        return self.path.stat().st_mtime_ns if self.path.exists() else 0

    def read(self) -> dict:
        try:
            return json.loads(self.path.read_text())
        except (FileNotFoundError, ValueError):
            return {}

    def _save(self, part: str, now: datetime, data: object) -> None:
        with _LOCK:
            doc = self.read()
            doc[part] = {"at": now.isoformat(), "data": data}
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fresh = self.path.with_suffix(".tmp")
            fresh.write_text(json.dumps(doc, ensure_ascii=False))
            os.replace(fresh, self.path)

    def _waiting(self, now: datetime) -> bool:
        """Whether a figure came out in the last two days and is not stored yet."""
        held = self.read().get("figures", {}).get("data", {})
        for key, day, period, _ in economy.schedule(set()):
            if period and key[:3] != "cn_" and key not in ("in_rbi", "us_fed") and timedelta() < now - economy.moment(key, day) < timedelta(days=2):
                if period not in held.get(key, {}):
                    return True
        return False

    def fill(self, now: datetime, log: Callable[[str], None] = print) -> None:
        """Ask each source that is due. Called every half hour."""
        now = now.astimezone(IST)
        doc = self.read()
        def due(part: str, hours: float) -> bool:
            at = doc.get(part, {}).get("at")
            return not at or now - datetime.fromisoformat(at) >= timedelta(hours=hours)
        window = f"index=equities&from_date={now - timedelta(days=BACK):%d-%m-%Y}&to_date={now + timedelta(days=AHEAD):%d-%m-%Y}"
        start = (now - timedelta(days=BACK)).date().isoformat()

        def listed(part: str, rows: list[dict]) -> list[dict]:
            if not rows:
                raise ValueError("an empty list")
            return [r for r in doc.get(part, {}).get("data", []) if r["day"] < start] + rows

        def figures() -> dict:
            held = {**CHINA_START, **doc.get("figures", {}).get("data", {})}
            for key, ask in _figures(now.date()).items():
                try:
                    held[key] = {**held.get(key, {}), **ask()}
                except _FAILED as e:
                    log(f"No new figures for {economy.INDICATORS[key].name} ({economy.INDICATORS[key].country}): {e!r}")
            return held

        def forecasts() -> dict:
            expected, china = read_forecasts(_plain(FORECASTS_URL))
            if china:
                held = self.read().get("figures", {}).get("data", {})
                self._save("figures", now if not doc.get("figures") else datetime.fromisoformat(self.read()["figures"]["at"]),
                           {**held, **{k: {**held.get(k, CHINA_START[k]), **v} for k, v in china.items()}})
            return {**doc.get("forecasts", {}).get("data", {}), **expected}

        parts: list[tuple[str, float, Callable[[], object]]] = [
            ("holidays", 24, lambda: {**doc.get("holidays", {}).get("data", {}), **read_holidays(_fetch(NSE + "holiday-master?type=trading", 30))}),
            ("sectors", 24 * 7, lambda: read_sectors(_fetch(SECTORS_URL, 30))),
            ("nifty50", 24 * 7, lambda: read_nifty50(_fetch(NIFTY50_URL, 30))),
            ("actions", 3, lambda: listed("actions", read_actions(_fetch(NSE + "corporates-corporateActions?" + window, 30)))),
            ("results", 3, lambda: listed("results", read_results(_fetch(NSE + "event-calendar?" + window, 30)))),
            ("figures", 0.4 if self._waiting(now) else 12, figures),
            ("forecasts", 6, forecasts),
        ]
        for part, hours, ask in parts:
            if due(part, hours):
                try:
                    self._save(part, now, ask())
                except _FAILED as e:
                    log(f"Could not update {part} for the calendar: {e!r}")


# Building -----------------------------------------------------------------------------------

def moved(price: float, before: float, factor: float) -> float:
    """Change since the day before. On the day a split or bonus takes effect the earlier price has to
    be divided by it, unless the source has already done that."""
    plain, adjusted = price / before - 1, price * factor / before - 1
    return adjusted if factor != 1 and abs(adjusted) < abs(plain) else plain


def stock_events(doc: dict, daily: dict[str, list[tuple]], by_expiry: dict[str, list[tuple]]) -> list[dict]:
    """Company events for shares that have options, by day."""
    part = lambda name, empty: doc.get(name, {}).get("data", empty)  # noqa: E731
    sectors, rows, seen = part("sectors", {}), [], set()
    def add(r: dict, kind: str, detail: str, factor: float = 1) -> None:
        if r["symbol"] in daily and (key := (r["day"], r["symbol"], kind, detail)) not in seen:
            seen.add(key)
            rows.append({"day": r["day"], "symbol": r["symbol"], "name": sectors.get(r["symbol"], [r["name"]])[0],
                         "sector": sectors.get(r["symbol"], ["", "Not listed"])[1], "kind": kind, "detail": detail, "factor": factor})
    for r in part("actions", []):
        for kind, detail, factor in read_action(r["subject"]):
            add(r, kind, detail, factor)
    for r in part("results", []):
        add(r, "Results", results_quarter(date.fromisoformat(r["day"])))
    factors: dict[tuple[str, str], float] = {}
    for r in rows:
        factors[r["symbol"], r["day"]] = factors.get((r["symbol"], r["day"]), 1) * r["factor"]
    for r in rows:
        closes, traded = daily[r["symbol"]], by_expiry.get(r["symbol"], [])
        day, price = closes[-1][:2]
        r["price"], r["price_day"] = price, day
        r["change"] = moved(price, closes[-2][1], factors.get((r["symbol"], day), 1)) if len(closes) > 1 and price and closes[-2][1] else None
        r["contracts"] = round(sum(x[8] / x[2] for x in traded if x[0] == traded[-1][0] and x[2]))
        r["liquid"] = r["contracts"] >= LIQUID
    return sorted(rows, key=lambda r: (r["day"], r["symbol"], r["kind"]))


def holiday_list(doc: dict, now: date) -> list[dict]:
    held = {d: ("IN", name) for d, name in doc.get("holidays", {}).get("data", {}).items()}
    rows = [{"day": d, "country": c, "name": n} for d, (c, n) in held.items()]
    years = {int(d[:4]) for d in held} | {now.year, now.year + 1}
    rows += [{"day": d.isoformat(), "country": "US", "name": n} for y in sorted(years) for d, n in economy.us_holidays(y).items()]
    return sorted(rows, key=lambda r: (r["day"], r["country"]))


def page(doc: dict, daily: dict, by_expiry: dict, now: datetime) -> dict:
    data = lambda name: doc.get(name, {}).get("data", {})  # noqa: E731
    closed = {date.fromisoformat(d): n for d, n in data("holidays").items()}
    return {
        "economy": economy.events(data("figures"), data("forecasts"), closed, now), "economy_until": economy.LAST_DAY.isoformat(),
        "stocks": stock_events(doc, daily, by_expiry), "liquid": LIQUID,
        "holidays": holiday_list(doc, now.date()), "updated": {k: v["at"] for k, v in doc.items()},
    }


def main() -> None:
    p = argparse.ArgumentParser(prog="python -m app.fno.marketdata.events", description="Download calendar data.")
    p.add_argument("--data", type=Path, default=DATA, help="folder with the F&O data files")
    store = CalendarStore(p.parse_args().data / "calendar.json")
    store.fill(datetime.now(IST))
    print({k: (v["at"][:16], len(v["data"])) for k, v in store.read().items()})


if __name__ == "__main__":
    main()
