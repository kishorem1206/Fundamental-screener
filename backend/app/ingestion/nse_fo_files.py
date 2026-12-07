"""NSE's daily F&O files, read on demand (user, 2026-12-07: "read on demand"). Nothing goes into the database: each
file NSE publishes is downloaded the first time a chart or page needs that day and kept in a local file cache
(cache/nse_fo/), so the next look is instant.

Files (nsearchives.nseindia.com):
  F&O bhavcopy, every contract     content/fo/BhavCopy_NSE_FO_0_0_0_YYYYMMDD_F_0000.csv.zip   (from 8 Jul 2024)
                                   content/historical/DERIVATIVES/YYYY/MON/foDDMONYYYYbhav.csv.zip   (before; no
                                   underlying price in it: the app's own NSE daily close is used instead)
  Participant-wise open interest   content/nsccl/fao_participant_oi_DDMMYYYY.csv
  Daily volatility                 archives/nsccl/volt/FOVOLT_DDMMYYYY.csv
A day NSE has no file for (a holiday, or a file not yet published) is remembered as missing only once it is more than
three days old, so a late file is picked up when it appears.
"""
from __future__ import annotations

import csv
import io
import threading
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path

import requests

from app.config import config
from app.logger import logger

ARCHIVE = "https://nsearchives.nseindia.com"
NEW_FORMAT_FROM = date(2024, 7, 8)
CACHE = Path(config.reports_dir).parent / "cache" / "nse_fo"
_HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.3",
            "Accept": "*/*", "Accept-Language": "en-US,en;q=0.9"}
_lock = threading.Lock()
_session: requests.Session | None = None
_session_at = 0.0
MAX_DAYS = 250


class FoUnavailable(Exception):
    pass


@dataclass(frozen=True)
class Row:
    kind: str            # "OPT" | "FUT"
    index: bool          # index derivative
    symbol: str
    expiry: date
    strike: float | None
    opt: str | None      # "CE" | "PE"
    open: float
    high: float
    low: float
    close: float
    settle: float
    oi: float            # shares (stocks) or units (indices), as NSE reports
    chg_oi: float
    volume: float        # contracts
    value: float         # rupees
    underlying: float | None


def _http() -> requests.Session:
    global _session, _session_at
    with _lock:
        if _session is None or time.monotonic() - _session_at > 600:
            s = requests.Session()
            s.headers.update(_HEADERS)
            try:
                s.get("https://www.nseindia.com/all-reports-derivatives", timeout=15)
            except requests.RequestException:
                pass                                   # the archive host often answers without the cookie
            _session, _session_at = s, time.monotonic()
        return _session


def _fetch(path: str, local: Path, day: date) -> bytes | None:
    """The file's bytes from the cache, or from NSE (then cached). None when NSE has no such file."""
    missing = local.with_suffix(local.suffix + ".missing")
    if local.exists():
        return local.read_bytes()
    if missing.exists():
        return None
    try:
        r = _http().get(f"{ARCHIVE}/{path}", timeout=30)
    except requests.RequestException as exc:
        raise FoUnavailable(f"NSE's archive could not be reached: {str(exc)[:120]}") from None
    if r.status_code == 404 or (r.ok and r.content[:15].lower().startswith(b"<!doctype html")):
        if day < date.today() - timedelta(days=3):
            missing.parent.mkdir(parents=True, exist_ok=True)
            missing.write_text("")
        return None
    if not r.ok:
        raise FoUnavailable(f"NSE's archive answered {r.status_code} for {path}")
    local.parent.mkdir(parents=True, exist_ok=True)
    tmp = local.with_suffix(".part")
    tmp.write_bytes(r.content)
    tmp.replace(local)
    return r.content


def _f(x: str) -> float:
    try:
        return float(x.strip()) if x and x.strip() else 0.0
    except ValueError:
        return 0.0


def _d(x: str) -> date:
    x = x.strip()
    for fmt in ("%Y-%m-%d", "%d-%b-%Y", "%d-%b-%y"):
        try:
            return datetime.strptime(x, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"unknown date {x}")


def parse_bhavcopy(raw: bytes, day: date, symbol: str | None = None) -> list[Row]:
    """Both NSE layouts, from the zip's bytes; with `symbol`, only lines naming it are parsed (fast)."""
    z = zipfile.ZipFile(io.BytesIO(raw))
    text = z.read(z.namelist()[0]).decode("utf-8", "replace")
    if symbol:
        head, _, body = text.partition("\n")
        token = f",{symbol},"
        text = head + "\n" + "\n".join(ln for ln in body.splitlines() if token in ln)
    rd = csv.DictReader(io.StringIO(text))
    out: list[Row] = []
    if day >= NEW_FORMAT_FROM and "FinInstrmTp" in (rd.fieldnames or []):
        for r in rd:
            tp = r["FinInstrmTp"]
            if tp not in ("STO", "IDO", "STF", "IDF"):
                continue
            opt = tp.endswith("O")
            out.append(Row("OPT" if opt else "FUT", tp.startswith("ID"), r["TckrSymb"].strip(), _d(r["XpryDt"]), _f(r["StrkPric"]) if opt else None,
                           r["OptnTp"].strip() if opt else None, _f(r["OpnPric"]), _f(r["HghPric"]), _f(r["LwPric"]), _f(r["ClsPric"]), _f(r["SttlmPric"]),
                           _f(r["OpnIntrst"]), _f(r["ChngInOpnIntrst"]), _f(r["TtlTradgVol"]), _f(r["TtlTrfVal"]), _f(r["UndrlygPric"]) or None))
    else:
        for r in rd:
            tp = (r.get("INSTRUMENT") or "").strip()
            if tp not in ("OPTSTK", "OPTIDX", "FUTSTK", "FUTIDX"):
                continue
            opt = tp.startswith("OPT")
            out.append(Row("OPT" if opt else "FUT", tp.endswith("IDX"), r["SYMBOL"].strip(), _d(r["EXPIRY_DT"]), _f(r["STRIKE_PR"]) if opt else None,
                           r["OPTION_TYP"].strip() if opt else None, _f(r["OPEN"]), _f(r["HIGH"]), _f(r["LOW"]), _f(r["CLOSE"]), _f(r["SETTLE_PR"]),
                           _f(r["OPEN_INT"]), _f(r["CHG_IN_OI"]), _f(r["CONTRACTS"]), _f(r["VAL_INLAKH"]) * 1e5, None))
    return out


def bhav_path(day: date) -> str:
    if day >= NEW_FORMAT_FROM:
        return f"content/fo/BhavCopy_NSE_FO_0_0_0_{day:%Y%m%d}_F_0000.csv.zip"
    return f"content/historical/DERIVATIVES/{day:%Y}/{day.strftime('%b').upper()}/fo{day:%d}{day.strftime('%b').upper()}{day:%Y}bhav.csv.zip"


@lru_cache(maxsize=4096)
def _day_symbol(day: date, symbol: str) -> tuple[Row, ...] | None:
    raw = _fetch(bhav_path(day), CACHE / "bhav" / f"{day:%Y%m%d}.zip", day)
    if raw is None:
        return None
    return tuple(r for r in parse_bhavcopy(raw, day, symbol) if r.symbol == symbol)


def rows_for(symbol: str, days: list[date]) -> dict[date, tuple[Row, ...]]:
    """Each day's contracts for one underlying (NSE's F&O symbol: RELIANCE, NIFTY, BANKNIFTY…). Days NSE has no file
    for are left out. Downloads run four at a time, politely."""
    days = sorted(set(days))[-MAX_DAYS:]
    out: dict[date, tuple[Row, ...]] = {}
    failed: list[date] = []

    def one(d):
        try:
            return _day_symbol(d, symbol)
        except FoUnavailable:
            failed.append(d)                  # this day only; the rest still count
            return None
    with ThreadPoolExecutor(max_workers=4) as pool:
        for d, got in zip(days, pool.map(one, days)):
            if got is not None:
                out[d] = got
    if failed and not out:
        raise FoUnavailable("NSE's archive could not be reached")
    LAST_FAILED[symbol] = len(failed)
    return out


LAST_FAILED: dict[str, int] = {}             # days that could not be read on the last request, per symbol


def participant_oi(day: date) -> dict[str, dict[str, float]] | None:
    """None when NSE has no file for the day, or it could not be reached this time."""
    try:
        raw = _fetch(f"content/nsccl/fao_participant_oi_{day:%d%m%Y}.csv", CACHE / "participant" / f"{day:%Y%m%d}.csv", day)
    except FoUnavailable:
        return None
    return _participants(raw)


def _participants(raw: bytes | None) -> dict[str, dict[str, float]] | None:
    """Rows Client, DII, FII, Pro: {column: contracts}."""
    if raw is None:
        return None
    lines = raw.decode("utf-8", "replace").splitlines()[1:]
    rd = csv.reader(lines)
    head = [h.strip() for h in next(rd)]
    out = {}
    for r in rd:
        if r and r[0].strip() in ("Client", "DII", "FII", "Pro"):
            out[r[0].strip()] = {h: _f(v) for h, v in zip(head[1:], r[1:])}
    return out


def volatility(day: date) -> dict[str, dict[str, float]] | None:
    raw = _fetch(f"archives/nsccl/volt/FOVOLT_{day:%d%m%Y}.csv", CACHE / "volt" / f"{day:%Y%m%d}.csv", day)
    if raw is None:
        return None
    out = {}
    for r in list(csv.reader(raw.decode("utf-8", "replace").splitlines()))[1:]:
        if len(r) >= 16:
            out[r[1].strip()] = {"underlying_vol": _f(r[7]), "futures_vol": _f(r[13]), "applicable_vol": _f(r[15])}
    return out


def clear_memory() -> None:
    _day_symbol.cache_clear()
    logger.info("nse_fo: in-memory day cache cleared")
