"""Face value per share, for the rights-issue adjustment (app/prices/nse_stocks.factors).

NSE's rights text often gives only the premium ("Rights 3:2 @ Premium Rs 5/-", "Rights 1:1 At Par"); the subscription
price is face value + premium. Until 8 Dec 2026 the face value was left out, which for low-priced shares overstated
the adjustment badly (Adroit Infotech: a ₹15 issue read as ₹5 on a ₹20 share, a false +40% jump on the ex-date).

Today's face value comes from NSE's equity lists (main board EQUITY_L.csv and SME_EQUITY_L.csv), cached in
backend/cache/nse_equity_list for 30 days. The face value on an earlier day is today's undone by every later split or
consolidation in NSE's own corporate-action text ("From Rs 10 To Rs 2": ×5 before it). A symbol not on the lists
(delisted) has no face value; the caller then leaves the rights issue unadjusted rather than guess.
"""
from __future__ import annotations

import csv
import io
import time
from datetime import date
from pathlib import Path

CACHE = Path(__file__).resolve().parents[2] / "cache" / "nse_equity_list"
URLS = {"EQUITY_L.csv": "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv",
        "SME_EQUITY_L.csv": "https://nsearchives.nseindia.com/emerge/corporates/content/SME_EQUITY_L.csv"}
MAX_AGE = 30 * 24 * 3600
_loaded: dict[str, float] | None = None


def parse(text_: str) -> dict[str, float]:
    out: dict[str, float] = {}
    reader = csv.reader(io.StringIO(text_))
    head = [h.strip().upper() for h in next(reader, [])]
    if "SYMBOL" not in head or "FACE VALUE" not in head:
        return out
    s, f = head.index("SYMBOL"), head.index("FACE VALUE")
    for row in reader:
        try:
            out[row[s].strip()] = float(row[f])
        except (IndexError, ValueError):
            continue
    return out


def _read(name: str) -> str:
    path = CACHE / name
    if path.exists() and time.time() - path.stat().st_mtime < MAX_AGE:
        return path.read_text()
    try:
        import httpx

        from app.markets.daily.bhavcopy import _HEADERS
        r = httpx.get(URLS[name], headers=_HEADERS, timeout=60, follow_redirects=True)
        if r.status_code == 200 and "SYMBOL" in r.text[:200].upper():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(r.text)
            return r.text
    except Exception:  # noqa: BLE001 — an old copy, or none, is better than failing the price build
        pass
    return path.read_text() if path.exists() else ""


def current() -> dict[str, float]:
    global _loaded
    if _loaded is None:
        _loaded = {}
        for name in URLS:
            _loaded.update(parse(_read(name)))
    return _loaded


def at(symbol: str, day: date, actions: list, today_fv: float | None = None) -> float | None:
    """The face value on `day`: today's, undone by every split or consolidation with an ex-date after `day`."""
    from app.ingestion.nse_mcp.corporate_actions import split_ratio
    fv = today_fv if today_fv is not None else current().get(symbol)
    if fv is None:
        return None
    seen = set()
    for a in actions:
        r = split_ratio(a.purpose or "")
        if r and a.ex_date > day and (a.ex_date, round(r, 6)) not in seen:
            seen.add((a.ex_date, round(r, 6)))       # the same split stored twice (website and MCP wording) once
            fv /= r
    return fv
