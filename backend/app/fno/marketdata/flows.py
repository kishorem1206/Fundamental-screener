"""What foreign funds, domestic funds, brokers' own desks and clients hold and trade each day.

NSE publishes three things every evening: open interest by type of participant, the value foreign
funds traded in each group of contracts, and the cash market totals. The first two stay available
by date. The cash totals are only ever the latest day, so earlier days come from two openly
licensed archives (see `ARCHIVES`). All of it is kept in `data/flows.sqlite`.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sqlite3
import urllib.error
from collections import defaultdict
from collections.abc import Callable, Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path

from .. import DATA
from ..analysis.pricing import IST
from ..data.bhavcopy import NoDataForDate, _fetch
from .eod import _ONE_AT_A_TIME, PUBLISHED_BY

OI_URL = "https://nsearchives.nseindia.com/content/nsccl/fao_participant_oi_{:%d%m%Y}.csv"
TRADES_URL = "https://nsearchives.nseindia.com/content/fo/fii_stats_{:%d-%b-%Y}.xls"
CASH_URL = "https://www.nseindia.com/api/fiidiiTradeReact"

# MIT licence. One file that keeps the last 60 days; its older versions reach back to March 2026.
MIT_REPO = "lavaleshgupta-dev/fii-dii-data"
# CC BY 4.0, FinBizNet.
CC_BY_FILE = "https://raw.githubusercontent.com/FinBizNet-AI-Tech-Pvt-Ltd/india-market-data/HEAD/data/fii-dii-daily.csv"
ARCHIVES = (MIT_REPO, "FinBizNet-AI-Tech-Pvt-Ltd/india-market-data")

WHO = {"FII": "fii", "PRO": "pro", "CLIENT": "client", "DII": "dii"}
# Column pairs of the open interest file, matched without spaces or case.
SEGMENTS = {
    "index_futures": ("futureindexlong", "futureindexshort"),
    "stock_futures": ("futurestocklong", "futurestockshort"),
    "index_ce": ("optionindexcalllong", "optionindexcallshort"),
    "index_pe": ("optionindexputlong", "optionindexputshort"),
    "stock_ce": ("optionstockcalllong", "optionstockcallshort"),
    "stock_pe": ("optionstockputlong", "optionstockputshort"),
}
SCHEMA = """
create table if not exists files(day text primary key, found int) without rowid;
create table if not exists oi(day text, who text, segment text, long int, short int, primary key(day, who, segment)) without rowid;
create table if not exists trades(day text, name text, bought int, bought_cr real, sold int, sold_cr real, primary key(day, name)) without rowid;
create table if not exists cash(day text primary key, fii_buy real, fii_sell real, fii_net real,
  dii_buy real, dii_sell real, dii_net real, source text) without rowid;
"""
OiRow = tuple[str, str, int, int]  # participant, segment, long, short
TradeRow = tuple[str, int, float, int, float]  # contracts, bought, in crore, sold, in crore
CashRow = tuple[float | None, float | None, float, float | None, float | None, float]


# Reading the files --------------------------------------------------------------------------

def read_oi(blob: bytes) -> list[OiRow]:
    lines = blob.decode("utf-8-sig", "replace").splitlines()
    head = next((i for i, x in enumerate(lines) if x.lower().startswith("client type")), None)
    if head is None:
        raise ValueError("not a participant open interest file")
    out = []
    for raw in csv.DictReader(lines[head:]):
        row = {"".join((k or "").lower().split()): v for k, v in raw.items()}
        who = WHO.get(row["clienttype"].strip().upper())
        if who:
            out += [(who, s, int(float(row[a])), int(float(row[b]))) for s, (a, b) in SEGMENTS.items()]
    if len(out) != len(WHO) * len(SEGMENTS):
        raise ValueError("a participant is missing from the open interest file")
    return out


def read_trades(blob: bytes) -> list[TradeRow]:
    import xlrd  # only this old Excel file needs it

    sheet = xlrd.open_workbook(file_contents=blob).sheet_by_index(0)
    out = []
    for r in range(sheet.nrows):
        name, *cells = sheet.row_values(r)[:5]
        name = " ".join(str(name).split()).upper()
        if name.endswith((" FUTURES", " OPTIONS")) and all(str(c).strip() for c in cells):
            bought, bought_cr, sold, sold_cr = (float(str(c).replace(",", "")) for c in cells)
            out.append((name, int(bought), bought_cr, int(sold), sold_cr))
    if not any(n == "INDEX FUTURES" for n, *_ in out):
        raise ValueError("no index futures in the FII trades file")
    return out


def read_cash(blob: bytes) -> tuple[date, CashRow]:
    rows = {r["category"].split("/")[0].strip().upper(): r for r in json.loads(blob)}
    fii, dii = rows["FII"], rows["DII"]
    if fii["date"] != dii["date"]:
        raise ValueError("the FII and DII cash figures are for different days")
    pick = lambda r: tuple(float(str(r[k]).replace(",", "")) for k in ("buyValue", "sellValue", "netValue"))
    return datetime.strptime(fii["date"], "%d-%b-%Y").date(), (*pick(fii), *pick(dii))


def read_mit_archive(blob: bytes) -> dict[date, CashRow]:
    keys = ("fii_buy", "fii_sell", "fii_net", "dii_buy", "dii_sell", "dii_net")
    return {datetime.strptime(r["date"], "%d-%b-%Y").date(): tuple(float(r[k]) for k in keys)
            for r in json.loads(blob) if all(r.get(k) is not None for k in keys) and r["fii_buy"] and r["dii_buy"]}


def read_cc_by_archive(blob: bytes) -> dict[date, CashRow]:
    keys = ("fii_buy_cr", "fii_sell_cr", "fii_net_cr", "dii_buy_cr", "dii_sell_cr", "dii_net_cr")
    return {date.fromisoformat(r["date"]): tuple(float(r[k]) for k in keys)
            for r in csv.DictReader(io.StringIO(blob.decode())) if all(r.get(k) for k in keys)}


# Downloading --------------------------------------------------------------------------------

_FAILED = (urllib.error.URLError, TimeoutError, ConnectionError)


def _get(url: str) -> bytes | None:
    """The file, or None if the exchange has none for that day. Raises if it did not answer."""
    for last in (False, True):
        try:
            return _fetch(url, timeout=30)
        except NoDataForDate:
            return None
        except _FAILED:
            if last:
                raise
    return None


def download(day: date) -> tuple[bool, list[OiRow], list[TradeRow]]:
    """(answered, open interest, foreign funds' trades). Answered but empty means no trading that day."""
    try:
        oi = _get(OI_URL.format(day))
        trades = _get(TRADES_URL.format(day)) if oi else None
        return True, read_oi(oi) if oi else [], read_trades(trades) if trades else []
    except (*_FAILED, ValueError, KeyError):
        return False, [], []


def archived_cash(deep: bool, log: Callable[[str], None] = lambda _: None) -> dict[date, tuple[CashRow, str]]:
    """Cash figures from the two archives. `deep` also reads every older version of the first."""
    raw = f"https://raw.githubusercontent.com/{MIT_REPO}"
    versions = ["HEAD"]
    if deep:
        for page in range(1, 11):
            found = json.loads(_fetch(f"https://api.github.com/repos/{MIT_REPO}/commits?path=data/history.json&per_page=100&page={page}", 30))
            versions += [c["sha"] for c in found]
            if len(found) < 100:
                break
    out: dict[date, tuple[CashRow, str]] = {}
    def one(sha: str) -> dict[date, CashRow]:
        try:
            return read_mit_archive(_fetch(f"{raw}/{sha}/data/history.json", 30))
        except (*_FAILED, NoDataForDate, ValueError, KeyError):
            return {}
    with ThreadPoolExecutor(6) as pool:
        for rows in pool.map(one, versions):  # newest first, so a later correction wins
            for day, row in rows.items():
                out.setdefault(day, (row, ARCHIVES[0]))
    for day, row in read_cc_by_archive(_fetch(CC_BY_FILE, 30)).items():
        out.setdefault(day, (row, ARCHIVES[1]))
    log(f"{len(versions)} archive files read, {len(out)} days of cash figures")
    return out


# Storing ------------------------------------------------------------------------------------

class FlowStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._tried_archives = False

    @contextmanager
    def _open(self) -> Iterator[sqlite3.Connection]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with _ONE_AT_A_TIME:
            db = sqlite3.connect(self.path, timeout=20)
            try:
                db.execute("pragma journal_mode=wal")
                db.executescript(SCHEMA)
                with db:
                    yield db
            finally:
                db.close()

    def missing(self, now: datetime, days: int) -> list[date]:
        """Days not asked for yet, newest first. Weekends count too, because NSE now and then trades
        on one and its change in open interest would otherwise land on Monday. Days found empty are
        asked for again for a week, in case the exchange was late."""
        now = now.astimezone(IST)
        last = now.date() if now.time() >= PUBLISHED_BY else now.date() - timedelta(days=1)
        with self._open() as db:
            held = dict(db.execute("select day, found from files"))
        out = []
        for back in range(days):
            day = last - timedelta(days=back)
            found = held.get(day.isoformat())
            if found is None or (not found and back < 7 and day.weekday() < 5):
                out.append(day)
        return out

    def add(self, day: date, oi: Iterable[OiRow], trades: Iterable[TradeRow]) -> None:
        oi, trades, d = list(oi), list(trades), day.isoformat()
        with self._open() as db:
            # Without the trades file the day is asked for again.
            db.execute("insert or replace into files values(?,?)", (d, int(bool(oi and trades))))
            db.executemany("insert or replace into oi values(?,?,?,?,?)", [(d, *r) for r in oi])
            db.executemany("insert or replace into trades values(?,?,?,?,?,?)", [(d, *r) for r in trades])

    def add_cash(self, rows: dict[date, tuple[CashRow, str]]) -> int:
        """NSE's own figures replace any others; others only fill days that are empty."""
        with self._open() as db:
            before = db.total_changes
            for day, (row, source) in rows.items():
                verb = "insert or replace" if source == "NSE" else "insert or ignore"
                db.execute(f"{verb} into cash values(?,?,?,?,?,?,?,?)", (day.isoformat(), *row, source))
            return db.total_changes - before

    def fill(self, now: datetime, days: int, log: Callable[[str], None] = lambda _: None) -> int:
        """Download what is missing, and the latest cash figures. Returns how many days held data."""
        jobs, got, failed = self.missing(now, days), 0, 0
        with ThreadPoolExecutor(4) as pool:
            for i, (day, (answered, oi, trades)) in enumerate(zip(jobs, pool.map(download, jobs)), 1):
                # An empty answer for today only means the file is not out yet.
                if oi or (answered and day < now.astimezone(IST).date()):
                    self.add(day, oi, trades)
                got += bool(oi)
                failed += not answered
                if failed >= 6:
                    log("NSE stopped answering. Run this again later to fetch the rest.")
                    pool.shutdown(cancel_futures=True)
                    break
                if i % 50 == 0 or i == len(jobs):
                    log(f"{i} of {len(jobs)} days, back to {day:%d %b %Y}")
        self.fill_cash()
        return got

    def fill_cash(self) -> None:
        """The latest day from NSE, then the archives if the last month still has a gap: NSE cannot be
        asked for a day that was missed while the dashboard was off."""
        def gaps() -> set[str]:
            with self._open() as db:
                days = [d for d, in db.execute("select distinct day from oi order by day desc limit 22")]
                return set(days) - {d for d, in db.execute("select day from cash")}
        with self._open() as db:
            held = db.execute("select max(day) from cash where source='NSE'").fetchone()[0]
            newest = db.execute("select max(day) from oi").fetchone()[0]
        if not held or not newest or held < newest:
            try:
                day, row = read_cash(_fetch(CASH_URL, timeout=30))
                self.add_cash({day: (row, "NSE")})
            except (*_FAILED, NoDataForDate, ValueError, KeyError):
                pass
        if not self._tried_archives and gaps():
            self._tried_archives = True  # once per run
            try:
                self.add_cash(archived_cash(deep=False))
            except (*_FAILED, NoDataForDate, ValueError, KeyError):
                pass

    # Reading ---------------------------------------------------------------------------

    def stamp(self) -> tuple:
        """Changes whenever the stored figures do."""
        with self._open() as db:
            return db.execute("select (select count(*) from files where found=1), (select count(*) from oi), (select count(*) from cash), "
                              "(select count(*) from cash where source='NSE'), (select max(day) from oi)").fetchone()

    def read(self) -> dict:
        """Everything by day: open interest, trades, cash, and the days NSE answered for."""
        oi: dict[str, dict] = defaultdict(lambda: defaultdict(dict))
        trades: dict[str, dict] = defaultdict(dict)
        with self._open() as db:
            for d, who, segment, long, short in db.execute("select * from oi order by day"):
                oi[d][who][segment] = (long, short)
            for d, name, *row in db.execute("select * from trades"):
                trades[d][name] = tuple(row)
            cash = {d: tuple(row) for d, *row in db.execute("select * from cash order by day")}
            asked = {d for d, in db.execute("select day from files")}
        return {"oi": {d: dict(v) for d, v in oi.items()}, "trades": dict(trades), "cash": cash, "asked": asked}


def main() -> None:
    p = argparse.ArgumentParser(prog="python -m app.fno.marketdata.flows", description="Download FII and DII figures from NSE.")
    p.add_argument("--days", type=int, default=366, help="how many calendar days back to go")
    p.add_argument("--cash-history", action="store_true", help="also load earlier cash figures from the two public archives")
    p.add_argument("--data", type=Path, default=DATA, help="folder with the F&O data files")
    args = p.parse_args()
    store = FlowStore(args.data / "flows.sqlite")
    if args.cash_history:
        print(f"{store.add_cash(archived_cash(True, print))} days added")
    store.fill(datetime.now(IST), args.days, print)
    held = store.read()
    print(f"{len(held['oi'])} days of open interest, {len(held['cash'])} days of cash figures")


if __name__ == "__main__":
    main()
