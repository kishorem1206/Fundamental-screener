"""F&O closing files from before the exchanges changed their layout in 2024.

The old files leave out two things every page needs: the price of the share or index, and the
lot size. The price comes from NSE's cash and index files of the same day. The lot size is worked
out from the file itself, twice over:

  - turnover divided by contracts and by (strike + premium) is the lot, give or take the day's
    price range;
  - open interest is counted in shares, so the lot divides every one of its figures.

Rows are returned under the new layout's column names, so `eod.read_session` reads both alike.
"""
from __future__ import annotations

import csv
import io
import json
import math
import urllib.request
import zipfile
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache

from ..data.bhavcopy import NoDataForDate, _fetch

NEW_LAYOUT = {"NSE": date(2024, 1, 1), "BSE": date(2024, 1, 1)}
OLD_LAYOUT_ENDS = date(2024, 7, 5)
SENSEX_RELAUNCH = date(2023, 5, 15)  # before this almost nothing traded in SENSEX options

_NSE = "https://nsearchives.nseindia.com/content/"
FO, CASH = _NSE + "historical/DERIVATIVES/{y}/{m}/fo{d}{m}{y}bhav.csv.zip", _NSE + "historical/EQUITIES/{y}/{m}/cm{d}{m}{y}bhav.csv.zip"
INDICES_FILE = _NSE + "indices/ind_close_all_{:%d%m%Y}.csv"
BSE_FO = "https://www.bseindia.com/download/Bhavcopy/Derivative/bhavcopy{:%d-%m-%y}.zip"
SENSEX_CANDLES = "https://query1.finance.yahoo.com/v8/finance/chart/%5EBSESN?period1={}&period2={}&interval=1d"

KINDS = {"OPTIDX": "IDO", "OPTSTK": "STO", "FUTIDX": "IDF", "FUTSTK": "STF"}
Candle = tuple[float, float, float, float]


def _old(url: str, day: date) -> str:
    return url.format(y=day.year, m=f"{day:%b}".upper(), d=f"{day:%d}")


def table(blob: bytes, column: str) -> list[dict]:
    if blob[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            blob = z.read(z.namelist()[0])
    rows = list(csv.DictReader(io.StringIO(blob.decode("utf-8-sig", errors="replace"))))
    if not rows or column not in rows[0]:  # both exchanges sometimes answer a missing date with a web page
        raise NoDataForDate("not a price file")
    return rows


def lot_size(rows: list[tuple[float, float, float, float, int]]) -> int | None:
    """From (turnover in rupees, contracts, lowest value per share, highest value per share, open interest)
    of one expiry. None when nothing traded and too little is open to tell."""
    lo, hi, common = 0.0, math.inf, 0
    for turnover, contracts, low, high, oi in rows:
        common = math.gcd(common, oi)
        if contracts and low > 0:
            slack = 1000 / contracts  # turnover is rounded to 0.01 lakh
            lo, hi = max(lo, (turnover / contracts - slack) / (high + 0.05)), min(hi, (turnover / contracts + slack) / (low - 0.05))
    if hi == math.inf:
        return None
    fits = [n for n in range(max(1, math.ceil(lo - 1e-9)), math.floor(hi + 1e-9) + 1) if common % n == 0]
    return min(fits, key=lambda n: abs(n - (lo + hi) / 2)) if fits else None


def _with_lots(rows: list[dict], evidence: dict[tuple[str, str], list[tuple]], volume_in_shares: bool) -> list[dict]:
    lots = {k: n for k, v in evidence.items() if (n := lot_size(v))}
    usual: dict[str, dict[str, int]] = defaultdict(dict)
    for (symbol, expiry), n in lots.items():
        usual[symbol][expiry] = n
    out = []
    for r in rows:
        symbol, expiry = r["TckrSymb"], r["XpryDt"]
        lot = lots.get((symbol, expiry)) or (usual[symbol] and usual[symbol][min(usual[symbol], key=lambda e: abs(date.fromisoformat(e) - date.fromisoformat(expiry)))])
        if lot:
            r["NewBrdLotQty"] = str(lot)
            r["TtlTradgVol"] = str(int(float(r["TtlTradgVol"])) * (lot if volume_in_shares else 1))
            out.append(r)
    return out


def read_nse(blob: bytes, day: date, spot: dict[str, float]) -> list[dict]:
    rows, evidence = [], defaultdict(list)
    for r in table(blob, "INSTRUMENT"):
        symbol, kind = r["SYMBOL"].strip(), KINDS.get(r["INSTRUMENT"].strip())
        if not kind or symbol not in spot or r["TIMESTAMP"].strip().title() != f"{day:%d-%b-%Y}":
            continue
        expiry = datetime.strptime(r["EXPIRY_DT"].strip().title(), "%d-%b-%Y").date().isoformat()
        strike, oi = float(r["STRIKE_PR"]) if kind.endswith("O") else 0.0, int(float(r["OPEN_INT"]))
        evidence[symbol, expiry].append((float(r["VAL_INLAKH"]) * 1e5, int(float(r["CONTRACTS"])), strike + float(r["LOW"]), strike + float(r["HIGH"]), oi))
        rows.append({"TckrSymb": symbol, "FinInstrmTp": kind, "XpryDt": expiry, "StrkPric": r["STRIKE_PR"], "OptnTp": r["OPTION_TYP"].strip(),
                     "ClsPric": r["CLOSE"], "SttlmPric": r["SETTLE_PR"], "HghPric": r["HIGH"], "LwPric": r["LOW"], "OpnIntrst": str(oi),
                     "TtlTradgVol": r["CONTRACTS"], "UndrlygPric": str(spot[symbol])})
    return _with_lots(rows, evidence, False)


def read_bse(blob: bytes, day: date, spot: float) -> list[dict]:
    rows, evidence = [], defaultdict(list)
    for r in table(blob, "Contract Type"):
        contract, kind = r["Symbol"].strip(), {"IO": "IDO", "IF": "IDF"}.get(r["Contract Type"].strip())
        if not kind or not contract.startswith("SENSEX") or not contract[6:8].isdigit() or contract.startswith("SENSEX50"):
            continue
        written = r["Expiry"].strip()  # 28 Jul 2023 on most days, 28-Jul-23 on some
        expiry = datetime.strptime(written, "%d-%b-%y" if "-" in written else "%d %b %Y").date().isoformat()
        strike, oi = float(r["Strike"] or 0) if kind == "IDO" else 0.0, int(float(r["Open Interest"]))
        traded = int(float(r["Contracts Traded"]))
        evidence["SENSEX", expiry].append((float(r["Turnover(Rs Lakhs)"]) * 1e5, traded, strike + float(r["Low"]), strike + float(r["High"]), oi))
        rows.append({"TckrSymb": "SENSEX", "FinInstrmTp": kind, "XpryDt": expiry, "StrkPric": str(strike), "OptnTp": contract[-2:],
                     "ClsPric": r["Close"], "SttlmPric": r["Close"], "HghPric": r["High"], "LwPric": r["Low"], "OpnIntrst": str(oi),
                     "TtlTradgVol": str(traded), "UndrlygPric": str(spot)})
    return _with_lots(rows, evidence, True)  # the new BSE files count volume in shares


def cash_rows(blob: bytes, day: date) -> list[dict]:
    """NSE's old share file under the new column names."""
    rows = table(blob, "SERIES")
    return [{"TradDt": day.isoformat(), "TckrSymb": r["SYMBOL"].strip(), "SctySrs": r["SERIES"].strip(), "OpnPric": r["OPEN"], "HghPric": r["HIGH"],
             "LwPric": r["LOW"], "ClsPric": r["CLOSE"]} for r in rows if r["TIMESTAMP"].strip().title() == f"{day:%d-%b-%Y}"]


def cash_file(day: date) -> bytes:
    return _fetch(_old(CASH, day), timeout=40)


def _spots(day: date) -> dict[str, float]:
    """Closing price of every share and of the NSE indices."""
    try:
        cash, indices = cash_rows(cash_file(day), day), table(_fetch(INDICES_FILE.format(day), timeout=40), "Index Name")
    except NoDataForDate as e:  # the options traded, so this is a failure and not a holiday
        raise ConnectionError(f"no share prices for {day}") from e
    out: dict[str, float] = {}
    for r in cash:
        if r["SctySrs"] == "EQ" or (r["SctySrs"] == "BE" and r["TckrSymb"] not in out):
            out[r["TckrSymb"]] = float(r["ClsPric"])
    for r in indices:
        name = {"Nifty 50": "NIFTY", "Nifty Bank": "BANKNIFTY"}.get(r["Index Name"].strip())
        if name and r["Index Date"].strip() == f"{day:%d-%m-%Y}":
            out[name] = float(r["Closing Index Value"])
    return out


@lru_cache(maxsize=1)
def sensex_candles() -> dict[str, Candle]:
    """day -> SENSEX open, high, low, close from Yahoo Finance. BSE's own daily index files only
    begin in mid-2025; where both exist they agree."""
    now = datetime.now(timezone.utc)
    url = SENSEX_CANDLES.format(int(datetime(2021, 12, 1, tzinfo=timezone.utc).timestamp()), int(now.timestamp()))
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=40) as r:
        d = json.load(r)["chart"]["result"][0]
    q, ist, out = d["indicators"]["quote"][0], timezone(timedelta(hours=5, minutes=30)), {}
    for t, *prices in zip(d["timestamp"], q["open"], q["high"], q["low"], q["close"]):
        if all(prices) and prices[2] <= min(prices[0], prices[3]) and prices[1] >= max(prices[0], prices[3]):
            out[datetime.fromtimestamp(t, ist).date().isoformat()] = tuple(round(p, 2) for p in prices)
    return out


def rows(exchange: str, day: date) -> list[dict]:
    """Every contract of one day in the new layout. NoDataForDate when the exchange was closed."""
    if exchange == "NSE":
        blob = _fetch(_old(FO, day), timeout=60)  # first, so a holiday costs one request
        return read_nse(blob, day, _spots(day))
    if day < SENSEX_RELAUNCH:
        raise NoDataForDate("SENSEX options barely traded before May 2023")
    blob = _fetch(BSE_FO.format(day), timeout=40)
    close, traded = sensex_candles().get(day.isoformat()), blob[:2] == b"PK"
    if not close and not traded:  # BSE answers a holiday with a web page
        raise NoDataForDate(f"BSE was closed on {day}")
    if not close or not traded:
        raise ConnectionError(f"{day} has a SENSEX close or a BSE file, but not both")
    return read_bse(blob, day, close[3])
