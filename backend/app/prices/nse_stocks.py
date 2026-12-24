"""Daily stock prices from NSE, the source for every value NSE publishes (the user's rule, 15 Nov 2026).

Where each number comes from:

  * Raw prices: NSE's daily bhavcopy (`sec_bhavdata_full`), one file per session covering every listed
    share, stored by `app/markets/daily/bhavcopy.py` in `nse_bhavcopy_daily`. It includes the special weekend
    sessions (Muhurat trading), which NSE's MCP history leaves out.
  * Renamed symbols: NSE's symbol-change list (`symbolchange.csv`) joins a stock's trades under its old
    symbol to the stock.
  * Splits and bonuses: NSE's corporate actions with their adjustment factors (`nse_corporate_actions`,
    app/ingestion/nse_mcp/corporate_actions.py). NSE's PREV_CLOSE is NOT adjusted on an ex-date (checked: RELIANCE's
    1:1 bonus on 28 Oct 2024 shows prev close 2,655.70 and open 1,337), so the list is the only source.
  * Demergers: NSE runs a special pre-open session on the ex-date; its discovered price (the day's open)
    over the previous close is the factor (Tata Motors 14 Oct 2025: 400 / 660.75; RELIANCE 20 Jul 2023
    for Jio Financial: 2,580 / 2,841.85).
  * A day-to-day move beyond 25% with no listed action means the list is incomplete (HEG's 1:5 split of
    18 Oct 2024 is missing from NSE's own feed). The stock's actions are read again from NSE; if still
    unexplained: an overnight ratio (open over the previous close) within 5% of a halving or more (1:1 bonus,
    2:1, 3:1, 4:1, 5→2, 10→1 …) on a share of ₹2 or more is applied and reported as INFERRED (until 8 Dec 2026
    smaller ratios counted too, and invented bonuses on crash days and one-tick moves of penny shares); a reset from a token price (a relisting after suspension, ₹10 → ₹213) starts the
    history there; anything else is a genuine move and stays. Every inferred or reset case is listed.
  * Dividends are not adjusted: `adj_close` equals `close`, so returns are price only, as NSE and most
    research reports state them (the user's decision, 15 Nov 2026).
  * A stock the daily files don't reach is filled from NSE's MCP (`get_stock_history`, app/ingestion/nse_mcp/history.py).

Run:  cd backend && .venv/bin/python -m app.prices.runner             # daily: new sessions only
      cd backend && .venv/bin/python -m app.prices.runner --years 3   # rebuild every stock from NSE
"""
from __future__ import annotations

import csv
import io
import math
import re
from collections import defaultdict
from datetime import date, datetime, timedelta

import httpx
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.infrastructure.database.models import NseCorporateAction, PriceBar, Stock
from app.logger import logger
from app.prices import breaks, store

SOURCE = "NSE"
SERIES_ORDER = ("EQ", "BE", "BZ", "SM", "ST", "SZ")   # main board first; a stock moved between series stays one series
SYMBOL_CHANGES = "https://nsearchives.nseindia.com/content/equities/symbolchange.csv"
_HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "text/csv,*/*"}


# ── renamed symbols ─────────────────────────────────────────────────────────

def symbol_changes() -> list[tuple[str, str, date]]:
    """(old symbol, new symbol, effective date) from NSE's list."""
    r = httpx.get(SYMBOL_CHANGES, headers=_HEADERS, timeout=30, follow_redirects=True)
    r.raise_for_status()
    out = []
    for row in csv.reader(io.StringIO(r.text)):
        if len(row) < 4 or row[1].strip().upper() == "OLD SYMBOL":
            continue
        try:
            when = datetime.strptime(row[3].strip(), "%d-%b-%Y").date()
        except ValueError:
            continue
        out.append((row[1].strip().upper(), row[2].strip().upper(), when))
    return out


def map_renamed(db: Session) -> int:
    """Points bhavcopy rows traded under a stock's earlier symbol at the stock. Follows chains
    (A → B → C) to the current symbol. Returns the rows mapped."""
    try:
        changes = symbol_changes()
    except httpx.HTTPError as exc:
        logger.warning("nse prices: symbol-change list unavailable", error=str(exc))
        return 0
    current = {s: sid for s, sid in db.query(Stock.symbol, Stock.id)}
    newer = {old: (new, when) for old, new, when in changes}
    mapped = 0
    for old, (new, when) in newer.items():
        seen, target = {old}, new
        while target in newer and target not in seen and target not in current:
            seen.add(target)
            target = newer[target][0]
        sid = current.get(target)
        if not sid or old in current:
            continue
        res = db.execute(text("update nse_bhavcopy_daily set stock_id = :sid where symbol = :old and stock_id is null and bar_date < :when"),
                         {"sid": sid, "old": old, "when": when})
        mapped += res.rowcount or 0
    db.commit()
    return mapped


# ── building the adjusted series ────────────────────────────────────────────

def _raw(db: Session, stock_ids: list[str] | None, since: date) -> dict[str, list[dict]]:
    """{stock_id: one row per session, oldest first}, the main-board series preferred."""
    sql = ("select stock_id, bar_date, series, prev_close, open, high, low, close, volume from nse_bhavcopy_daily "
           "where stock_id is not null and bar_date >= :s" + (" and stock_id = any(:ids)" if stock_ids else "") + " order by stock_id, bar_date")
    rank = {s: i for i, s in enumerate(SERIES_ORDER)}
    best: dict[tuple[str, date], tuple] = {}
    # no parallel workers for this read: over 30 years of files their shared memory overflows Docker's 64 MB /dev/shm
    # ("could not resize shared memory segment", 7 Dec 2026); for this transaction only
    db.execute(text("set local max_parallel_workers_per_gather = 0"))
    for r in db.execute(text(sql), {"s": since, "ids": stock_ids}):
        key = (r.stock_id, r.bar_date)
        if key not in best or rank.get(r.series, 99) < rank.get(best[key].series, 99):
            best[key] = r
    out: dict[str, list[dict]] = defaultdict(list)
    for (sid, _), r in sorted(best.items(), key=lambda kv: kv[0]):
        out[sid].append({"date": r.bar_date, "prev_close": r.prev_close and float(r.prev_close), "open": r.open and float(r.open),
                         "high": r.high and float(r.high), "low": r.low and float(r.low), "close": float(r.close), "volume": r.volume})
    return out


_DEMERGER = re.compile(r"demerg|arrangement|spin", re.I)
_JUMP = 0.25   # NSE's widest price band is 20%; a bigger move on an ordinary day needs an explanation


def _actions(db: Session, stock_ids: list[str] | None = None) -> dict[str, list[NseCorporateAction]]:
    q = db.query(NseCorporateAction)
    if stock_ids:
        q = q.filter(NseCorporateAction.stock_id.in_(stock_ids))
    out: dict[str, list[NseCorporateAction]] = defaultdict(list)
    for a in q:
        out[a.stock_id].append(a)
    return out


def factors(raw: list[dict], actions: list[NseCorporateAction] | None = None) -> dict[date, float]:
    """{ex-date: factor}: NSE's listed splits and bonuses (several on one day multiply, as Bajaj Finance's
    split and bonus on 16 Jun 2025), and demergers from the special-session price over the previous close."""
    from app.ingestion.nse_mcp.corporate_actions import classify, not_share_bonus, premium_only, rights_terms
    from app.prices import face_value
    out: dict[date, float] = {}
    seen: set[tuple] = set()
    for a in actions or []:
        # the factor is read again from NSE's own text (a combined "Bonus 1:1/Face Value Split" line was stored with
        # the bonus part only, 7 Dec 2026; the short 2006–2015 wording "Fv Spl-Rs10tore1/Bon-1:1" was not read at all
        # until 8 Dec 2026); the stored factor stays the fallback, except for a bonus of debentures or preference
        # shares, which changes no share count (Britannia 2010 "Bonus Deb1:1" had been stored as a 1:1 bonus)
        if a.purpose and not_share_bonus(a.purpose):
            continue
        kind, f = classify(a.purpose or "") if a.purpose else (a.action_type, float(a.adjustment_factor or 1))
        if kind not in ("SPLIT", "BONUS"):
            kind, f = a.action_type, float(a.adjustment_factor or 1)
        if kind in ("SPLIT", "BONUS") and abs(f - 1) > 1e-9 and (a.ex_date, kind, round(f, 6)) not in seen:
            seen.add((a.ex_date, kind, round(f, 6)))      # the same action stored twice (website and MCP wording) counts once
            out[a.ex_date] = out.get(a.ex_date, 1.0) * f
    by_day = {r["date"]: r for r in raw}
    # rights issues (user, 7 Dec 2026: adjust as Yahoo does): theoretical ex-rights price over the last close before
    # the ex-date, (held × close + new × subscription) ÷ ((held + new) × close); nothing when subscribing costs more
    days = sorted(by_day)
    for a in actions or []:
        t = rights_terms(a.purpose or "")
        if not t:
            continue
        new, held, price = t
        before = [d for d in days if d < a.ex_date]
        if not before:
            continue
        if premium_only(a.purpose or ""):
            # NSE gave the premium only: the subscription price is face value + premium (8 Dec 2026); with no known
            # face value the issue is left unadjusted rather than guessed
            sid = getattr(a, "stock_id", None)
            fv = face_value.at(sid.split(":", 1)[-1], a.ex_date, actions or []) if sid else None
            if fv is None:
                continue
            price += fv
        close = by_day[before[-1]]["close"]
        if close and price < close and (a.ex_date, "RIGHTS", new, held, price) not in seen:
            seen.add((a.ex_date, "RIGHTS", new, held, price))
            f = (held * close + new * price) / ((held + new) * close)
            if 0.2 < f < 0.999:
                out[a.ex_date] = out.get(a.ex_date, 1.0) * f
    for a in actions or []:
        if a.action_type == "OTHER" and _DEMERGER.search(a.purpose or "") and a.ex_date not in out:
            r = by_day.get(a.ex_date)
            if r and r["open"] and r["prev_close"]:
                f = r["open"] / r["prev_close"]
                # the file's open can be on the old basis (Adani Enterprises, 3 Jun 2015: open 573, close 110 on a
                # 637 previous close). A close more than 20% from the previous one (NSE's widest band) on the ex-date
                # is the demerger itself, so the close sizes it (8 Dec 2026), unless the open already moved (Tata
                # Motors, 14 Oct 2025: special-session open 400 on 660.75 is right)
                if r["close"] / r["prev_close"] < 0.8 and f >= 0.8:
                    f = r["close"] / r["prev_close"]
                if 0.05 < f < 0.995:
                    out[a.ex_date] = f
    return out


def adjusted(stock_id: str, raw: list[dict], actions: list[NseCorporateAction] | None = None) -> list[dict]:
    """Rows for `price_bars_daily`: every price before an ex-date scaled by the factors on or after it."""
    fs = sorted(factors(raw, actions).items(), reverse=True)   # newest ex-date first
    rows, factor, k = [], 1.0, 0
    for r in reversed(raw):
        # every ex-date after this bar's day applies to it (the ex-date's own bar is already on the new basis);
        # by date, so an ex-date that isn't a session in the data still applies
        while k < len(fs) and fs[k][0] > r["date"]:
            factor *= fs[k][1]
            k += 1
        rows.append({"stock_id": stock_id, "bar_date": r["date"],
                     "open": r["open"] and r["open"] * factor, "high": r["high"] and r["high"] * factor, "low": r["low"] and r["low"] * factor,
                     "close": r["close"] * factor, "adj_close": r["close"] * factor,
                     "volume": int(r["volume"] / factor) if r["volume"] else None, "source": SOURCE})
    return list(reversed(rows))


def unexplained_jumps(rows: list[dict]) -> list[dict]:
    """Days the adjusted close moved more than 25% from the previous session: a corporate action the list
    lacks (or, rarely, a genuine move in a stock without a price band)."""
    out = []
    for prev, cur in zip(rows, rows[1:]):
        if prev["close"] and abs(cur["close"] / prev["close"] - 1) > _JUMP:
            out.append({"stock_id": cur["stock_id"], "date": cur["bar_date"].isoformat(), "move_pct": round((cur["close"] / prev["close"] - 1) * 100, 1)})
    return out


def _replace(db: Session, stock_id: str, rows: list[dict]) -> None:
    """Swaps the stock's stored history for NSE's; a provisional live candle after NSE's last day stays."""
    last = rows[-1]["bar_date"]
    db.query(PriceBar).filter(PriceBar.stock_id == stock_id,
                              (PriceBar.source.notin_(store.LIVE)) | (PriceBar.bar_date <= last)).delete(synchronize_session=False)
    store.upsert_price_bars(db, rows)


def compare_with_stored(db: Session, stock_id: str, rows: list[dict]) -> float | None:
    """Median gap, in %, between NSE's adjusted close and the stored (Yahoo) close on the same days."""
    stored = dict(db.query(PriceBar.bar_date, PriceBar.close).filter(PriceBar.stock_id == stock_id, PriceBar.source == "YAHOO"))
    gaps = sorted(abs(r["close"] / float(stored[r["bar_date"]]) - 1) * 100 for r in rows if r["bar_date"] in stored and float(stored[r["bar_date"]]) > 0)
    return round(gaps[len(gaps) // 2], 3) if gaps else None


_INFER = (0.5, 1 / 3, 0.25, 0.2, 0.1, 0.4)   # the ratios inferred from an unexplained overnight gap: halving or more
_MIN_PRICE = 2.0                              # below ₹2 a 5-paise tick is a move of 2.5% or more


def _resolve(stock_id: str, raw: list[dict], acts: list, jumps: list[dict]) -> tuple[list[dict], list, list[dict]]:
    """Jumps NSE's list doesn't explain: a standard split/bonus ratio overnight is applied (INFERRED); a reset
    from a token price starts the history there (HISTORY_RESET); anything else stays (a genuine move)."""
    from types import SimpleNamespace

    notes, acts = [], list(acts)
    by_day = {r["date"]: i for i, r in enumerate(raw)}
    # the jump left after NSE's listed actions are applied (not the raw jump, which counted a listed split twice:
    # Bajaj Finance, 8 Sep 2016)
    adj = adjusted(stock_id, raw, acts)
    start = 0
    for j in jumps:
        i = by_day.get(date.fromisoformat(j["date"]))
        if not i:
            continue
        prev, cur = raw[i - 1], raw[i]
        ap, ac = adj[i - 1], adj[i]
        ratio = (ac["open"] or ac["close"]) / ap["close"] if ap["close"] else None
        if not ratio:
            continue
        near = min(_INFER, key=lambda f: abs(ratio / f - 1))
        # only an overnight gap that can hardly be a market move (8 Dec 2026). Before, any gap within 12% of 0.75 or
        # 2/3 counted, so crash days (21 Jan 2008, 23 Mar 2020) and one-tick moves of shares under ₹2 (₹0.15 → ₹0.10)
        # were stored as invented bonuses
        if prev["close"] >= _MIN_PRICE and abs(ratio / near - 1) <= 0.05:
            acts.append(SimpleNamespace(ex_date=cur["date"], action_type="SPLIT", adjustment_factor=near, purpose="inferred from NSE prices"))
            notes.append({"stock_id": stock_id, "date": j["date"], "kind": "INFERRED", "factor": round(near, 4), "overnight_ratio": round(ratio, 4)})
        elif ratio > 4 or ratio < 0.05:
            start = max(start, i)
            notes.append({"stock_id": stock_id, "date": j["date"], "kind": "HISTORY_RESET", "overnight_ratio": round(ratio, 2)})
    return raw[start:], acts, notes


def _build_one(db: Session, stock: Stock, raw: list[dict], acts: list[NseCorporateAction], refreshed: set[str]) -> tuple[list[dict], list[dict]]:
    """Adjusted rows and any unexplained jumps; on a jump the stock's actions are read again from NSE once,
    then what is still unexplained goes through `_resolve`."""
    rows = adjusted(stock.id, raw, acts)
    jumps = unexplained_jumps(rows)
    if jumps and stock.id not in refreshed:
        from app.ingestion.nse_mcp import corporate_actions
        refreshed.add(stock.id)
        try:
            # the whole history's actions: an unexplained jump may be a split from before the stored five years
            corporate_actions.ingest(db, stock, years=max(5, date.today().year - FULL_HISTORY_FROM.year + 1))
            acts = corporate_actions.for_stock(db, stock.id)
            rows = adjusted(stock.id, raw, acts)
            jumps = unexplained_jumps(rows)
        except Exception as exc:  # noqa: BLE001
            logger.warning("nse prices: corporate actions re-read failed", stock_id=stock.id, error=str(exc))
    if jumps:
        raw2, acts2, notes = _resolve(stock.id, raw, acts, jumps)
        if notes:
            rows = adjusted(stock.id, raw2, acts2)
            remaining = unexplained_jumps(rows)
            return rows, notes + [{**j, "kind": "GENUINE_OR_UNEXPLAINED"} for j in remaining]
        return rows, [{**j, "kind": "GENUINE_OR_UNEXPLAINED"} for j in jumps]
    return rows, []


# Stored history starts here (user, 7 Dec 2026): NSE's corporate-action list, which the adjustment needs, begins in
# 2006; the archive files reach back to Nov 1994 but earlier prices can't be adjusted from NSE alone
FULL_HISTORY_FROM = date(2006, 1, 1)
_BATCH = 50


def rebuild(db: Session, stocks: list[Stock], years: int = 3, on_batch=None) -> dict:
    """Every given stock's history, rebuilt from NSE's files. Stocks the files don't reach are filled from
    NSE's MCP (`years` of it); those it doesn't have keep what is stored.

    The whole stored history is always rebuilt (2026-12-07): a stock's rows are replaced whole, and a new split
    re-adjusts every earlier price, so reading fewer years would cut off or mis-adjust the older ones. Stocks are
    read 50 at a time to keep memory bounded."""
    renamed = map_renamed(db)
    raw_all: dict[str, list[dict]] = {}
    acts_all: dict[str, list[NseCorporateAction]] = {}
    built, mcp, kept, jumps_all, refreshed = 0, [], [], [], set()
    for i, s in enumerate(stocks, 1):
        if (i - 1) % _BATCH == 0:
            ids = [x.id for x in stocks[i - 1:i - 1 + _BATCH]]
            raw_all, acts_all = _raw(db, ids, FULL_HISTORY_FROM), _actions(db, ids)
        raw = raw_all.get(s.id)
        if raw:
            rows, jumps = _build_one(db, s, raw, acts_all.get(s.id, []), refreshed)
            jumps_all.extend(jumps)
            _replace(db, s.id, rows)
            built += 1
        else:
            from app.ingestion.nse_mcp.history import fill
            res = fill(db, s, years)
            (mcp if res.get("bars") else kept).append(s.id)
        if i % 100 == 0:
            db.commit()
            if on_batch:
                on_batch(i, len(stocks))
    db.commit()
    return {"stocks_from_nse_files": built, "renamed_rows_mapped": renamed, "from_nse_mcp": len(mcp), "not_on_nse": kept[:50],
            "not_on_nse_count": len(kept), "actions_reread": len(refreshed),
            "unexplained_jumps": jumps_all[:80], "unexplained_jump_count": len(jumps_all),
            "stocks_with_unexplained_jumps": len({j["stock_id"] for j in jumps_all})}


_RECHECK_DAYS = 120


def _now_explained(db: Session, stocks: list[Stock]) -> list[str]:
    """Stocks with a recent price break (breaks.py) that NSE has since listed an action for: their history is rebuilt.
    NSE can list a demerger or an SME bonus days after the price moved. A handful of stocks, one request each."""
    from app.ingestion.nse_mcp import corporate_actions

    breaks.forget()
    out, since, found = [], date.today() - timedelta(days=_RECHECK_DAYS), breaks.latest(db)
    for s in stocks:
        b = found.get(s.id)
        if b is None or b.day < since:
            continue
        try:
            corporate_actions.ingest(db, s, years=1)
            listed = factors(_raw(db, [s.id], b.last_day - timedelta(days=30)).get(s.id, []), corporate_actions.for_stock(db, s.id))
            f = math.prod(v for d, v in listed.items() if b.last_day < d <= b.day)
            if f != 1 and abs(b.open / (b.last_close * f) - 1) <= breaks.GAP:      # it closes the gap; one already applied does not
                out.append(s.id)
        except Exception as exc:  # noqa: BLE001
            logger.warning("nse prices: price break re-check failed", stock_id=s.id, error=str(exc))
    db.commit()
    return out


def update(db: Session, stocks: list[Stock]) -> dict:
    """New sessions only: fetches NSE's files for them, then appends each stock's new bars. A stock with a
    listed ex-date among its new sessions, or a jump the list doesn't explain, is rebuilt whole, since
    every earlier price changes."""
    from app.markets.daily import bhavcopy

    fetched = bhavcopy.update(db, sessions=10)
    last = store.last_price_dates(db)
    since = min((d for d in last.values()), default=date.today() - timedelta(days=30)) - timedelta(days=7)
    ids = [s.id for s in stocks]
    raw_all, acts_all = _raw(db, ids, since), _actions(db, ids)
    appended, rebuild_ids = 0, []
    for s in stocks:
        raw = raw_all.get(s.id)
        if not raw:
            continue
        have = last.get(s.id)
        new = [r for r in raw if have is None or r["date"] > have]
        if not new:
            continue
        rows = adjusted(s.id, raw, acts_all.get(s.id, []))
        ex = [d for d in factors(raw, acts_all.get(s.id, [])) if have is None or d > have]
        if have is None or ex or unexplained_jumps(rows[-len(new) - 1:]):
            rebuild_ids.append(s.id)
            continue
        store.upsert_price_bars(db, [r for r in rows if r["bar_date"] > have])
        appended += len(new)
    db.commit()
    explained = _now_explained(db, [s for s in stocks if s.id not in rebuild_ids])
    rebuild_ids += explained
    rebuilt = rebuild(db, [s for s in stocks if s.id in rebuild_ids], years=5) if rebuild_ids else None
    return {"nse_files": fetched, "bars_appended": appended, "rebuilt_for_adjustment": rebuild_ids, "breaks_now_explained": explained,
            "unexplained_jumps": (rebuilt or {}).get("unexplained_jumps", [])}
