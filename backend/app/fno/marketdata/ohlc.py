"""Daily open, high, low and close of every F&O symbol's cash price, from free exchange files.

The derivatives files in `eod.py` give only the cash close, so candles need these as well:
NSE's index file for NIFTY, BANKNIFTY and India VIX, NSE's cash market file for shares, BSE's index file for SENSEX.

    python -m app.fno.marketdata.ohlc

Checked on 23 Dec 2026: 30 NIFTY sessions matched Sensibull's candles to the paisa.
"""
from __future__ import annotations

import argparse
import csv
import io
import urllib.error
import zipfile
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path

from .. import DATA
from ..data.bhavcopy import NoDataForDate, _fetch
from . import legacy
from .eod import VIX, EodStore

Candle = tuple[str, float, float, float, float]  # symbol, open, high, low, close

BSE_INDEX_FILES = date(2025, 4, 15)  # SENSEX candles from before these files come from Yahoo Finance
SYMBOL_CHANGES = "https://nsearchives.nseindia.com/content/equities/symbolchange.csv"
VOLUME_SESSIONS = 260  # shares traded are compared with their past year, so older days are not needed
INDEX_NAMES = {"Nifty 50": "NIFTY", "Nifty Bank": "BANKNIFTY", "India VIX": VIX}
# source -> (exchange whose trading days it covers, address)
SOURCES = {
    "NSE indices": ("NSE", "https://nsearchives.nseindia.com/content/indices/ind_close_all_{:%d%m%Y}.csv"),
    "NSE shares": ("NSE", "https://nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_{:%Y%m%d}_F_0000.csv.zip"),
    "NSE volumes": ("NSE", "https://nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_{:%Y%m%d}_F_0000.csv.zip"),
    "BSE indices": ("BSE", "https://www.bseindia.com/bsedata/Index_Bhavcopy/INDEXSummary_{:%d%m%Y}.csv"),
}


def _rows(blob: bytes, column: str) -> list[dict]:
    if blob[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            blob = z.read(z.namelist()[0])
    rows = list(csv.DictReader(io.StringIO(blob.decode("utf-8-sig", errors="replace"))))
    # BSE answers a missing date with a web page and status 200, so only the contents can be trusted.
    if not rows or column not in rows[0]:
        raise NoDataForDate("not a price file")
    return rows


def _candle(symbol: str, *prices: str) -> Candle | None:
    try:
        o, h, l, c = (float(p) for p in prices)
    except (TypeError, ValueError):
        return None
    return (symbol, o, h, l, c) if 0 < l <= min(o, c) and max(o, c) <= h else None


def read_nse_indices(blob: bytes, day: date) -> list[Candle]:
    found = [_candle(INDEX_NAMES[r["Index Name"]], r["Open Index Value"], r["High Index Value"], r["Low Index Value"],
                     r["Closing Index Value"])
             for r in _rows(blob, "Index Name") if r["Index Name"] in INDEX_NAMES and r["Index Date"] == f"{day:%d-%m-%Y}"]
    return [c for c in found if c]


def read_nse_shares(blob: bytes, day: date) -> list[Candle]:
    """Ordinary shares, plus any that NSE has moved to its delivery-only series for a while."""
    return _shares(_rows(blob, "TckrSymb"), day)


def read_nse_shares_old(blob: bytes, day: date) -> list[Candle]:
    """The same from the layout NSE used before 2024."""
    return _shares(legacy.cash_rows(blob, day), day)


def _shares(rows: list[dict], day: date) -> list[Candle]:
    out: dict[str, Candle] = {}
    for r in rows:
        if r["TradDt"] != day.isoformat() or r["SctySrs"] not in ("EQ", "BE"):
            continue
        candle = _candle(r["TckrSymb"], r["OpnPric"], r["HghPric"], r["LwPric"], r["ClsPric"])
        if candle and (r["SctySrs"] == "EQ" or r["TckrSymb"] not in out):
            out[r["TckrSymb"]] = candle
    return list(out.values())


def read_bse_indices(blob: bytes, day: date) -> list[Candle]:
    found = [_candle("SENSEX", r["OpenPrice"], r["HighPrice"], r["LowPrice"], r["ClosePrice"])
             for r in _rows(blob, "IndexID") if r["IndexID"] == "SENSEX"]
    return [c for c in found if c]


def read_nse_volumes(blob: bytes, day: date) -> list[tuple[str, int]]:
    """Shares traded, from the same file as the share candles."""
    out: dict[str, int] = {}
    for r in _rows(blob, "TckrSymb"):
        if r["TradDt"] == day.isoformat() and r["SctySrs"] in ("EQ", "BE"):
            out[r["TckrSymb"]] = out.get(r["TckrSymb"], 0) + int(float(r["TtlTradgVol"] or 0))
    return list(out.items())


READERS: dict[str, Callable[[bytes, date], list[Candle]]] = {
    "NSE indices": read_nse_indices, "NSE shares": read_nse_shares, "NSE volumes": read_nse_volumes, "BSE indices": read_bse_indices}


def _price_file(source: str, day: date) -> list[Candle]:
    if source == "BSE indices" and day < BSE_INDEX_FILES:
        candle = legacy.sensex_candles().get(day.isoformat())
        return [("SENSEX", *candle)] if candle else []
    if source != "NSE shares" or day > legacy.OLD_LAYOUT_ENDS:
        return READERS[source](_fetch(SOURCES[source][1].format(day), timeout=40), day)
    return read_nse_shares_old(legacy.cash_file(day), day)


def download(job: tuple[str, date]) -> tuple[bool, list[Candle]]:
    """(answered, candles). No candles in an answer means the file is not there."""
    source, day = job
    for _ in range(2):
        try:
            return True, _price_file(source, day)
        except NoDataForDate:
            return True, []
        except (urllib.error.URLError, TimeoutError, ConnectionError, zipfile.BadZipFile):
            continue
    return False, []


def missing(store: EodStore) -> list[tuple[str, date]]:
    """Files not stored yet for days known to have traded, newest first. A day whose file was not
    there is asked for again for a week, in case the exchange was late."""
    held, out = store.candle_files(), []
    for source, (exchange, _) in SOURCES.items():
        days = [date.fromisoformat(d) for d in store.traded(exchange)[:VOLUME_SESSIONS if source == "NSE volumes" else None]]
        recent = max(days, default=date.min) - timedelta(days=7) if days else date.min
        for day in days:
            found = held.get((source, day.isoformat()))
            if found is None or (not found and day > recent):
                out.append((source, day))
    return sorted(out, key=lambda job: job[1], reverse=True)


def fill(store: EodStore, log: Callable[[str], None] = lambda _: None,
         get: Callable[[tuple[str, date]], tuple[bool, list[Candle]]] = download) -> int:
    """Download what is missing. Returns how many files held prices. Several failures stop the run
    rather than press the exchanges, and what is left is fetched next time."""
    jobs: Iterable[tuple[str, date]] = missing(store)
    total, got, failed = len(jobs), 0, 0
    with ThreadPoolExecutor(4) as pool:
        for i, (job, (answered, candles)) in enumerate(zip(jobs, pool.map(get, jobs)), 1):
            if answered:
                (store.add_volumes if job[0] == "NSE volumes" else store.add_candles)(*job, candles)
            got += bool(candles)
            failed += not answered
            if failed >= 6:
                log("The exchanges stopped answering. Run this again later to fetch the rest.")
                pool.shutdown(cancel_futures=True)
                break
            if i % 100 == 0 or i == total:
                log(f"{i} of {total} files, back to {job[1]:%d %b %Y}")
    return got


def symbol_changes(blob: bytes) -> list[tuple[str, str, str]]:
    """(old symbol, new symbol, first day of the new one) from NSE's list of renamed shares."""
    out = []
    for r in _rows(blob, "OLD SYMBOL"):
        try:
            day = datetime.strptime(r["EFFECTIVE DATE"].strip().title(), "%d-%b-%Y").date()
        except (AttributeError, ValueError):
            continue
        out.append((r["OLD SYMBOL"].strip(), r["NEW SYMBOL"].strip(), day.isoformat()))
    return out


def update(store: EodStore, log: Callable[[str], None] = lambda _: None) -> int:
    """Candles first: the old files use the old symbols, so history is renamed only once they are in."""
    got = fill(store, log)
    if got:
        store.rename(symbol_changes(_fetch(SYMBOL_CHANGES, timeout=40)))
    return got


def main() -> None:
    p = argparse.ArgumentParser(prog="python -m app.fno.marketdata.ohlc", description="Download daily candles for the days already stored by app.fno.marketdata.eod.")
    p.add_argument("--data", type=Path, default=DATA, help="folder with the F&O data files")
    store = EodStore(p.parse_args().data / "eod.sqlite")
    started = datetime.now()
    print(f"{update(store, print)} files stored in {(datetime.now() - started).seconds} seconds")


if __name__ == "__main__":
    main()
