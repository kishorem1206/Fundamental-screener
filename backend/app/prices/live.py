"""Today's candle while the market is open, so every price-based screen reads it.

Sources, best first:
  Kite   when an admin has logged in to Kite in Broker settings that day (app/portfolio/connections):
         the open, high, low, last price and volume, 500 stocks a call, if their Kite plan includes quotes.
  NSE    otherwise: the website's list of every traded stock (last price, previous close, volume)
         each minute, with the open, high and low from NSE's live MCP feed (cm_get_equity_stocks)
         every five minutes; Yahoo's daily bar only for stocks that feed doesn't return.
Indices always come from NSE's list of every index (open, high, low, last).

The candle goes into the ordinary daily tables, marked by `source` (`source_url` for indices),
so charts and screens need no change. It is provisional: the nightly price job reads the final
bar and replaces it (`store` leaves live rows out of "what is stored"). A stock whose previous
close at NSE differs from the stored one by more than 2%, or whose price is more than 25% away from it,
gets no live candle: a split, bonus or large dividend went ex today and the stored history is not adjusted
for it yet.

After each update the price-based screens are recalculated in the background, at most every
`RECALC_SECONDS`. Nothing here runs outside the backend process (`main.py` starts `feed`).
"""
from __future__ import annotations

import threading
import time
from datetime import date, datetime, time as clock, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.logger import logger

from app.prices import catch_up_steps
from app.prices.store import LIVE
from app.jobs import catalogue, ledger, missed, steps as job_steps  # background steps run on the free models only (user, 2026-12-06) and at low priority


def _price_jobs_lock(job: str):
    """In NIGHTLY_RUNNER=chain mode, the cross-process price-jobs lock (app/jobs/lock.py), tried once: the nightly
    and weekly chains take it too, so a catch-up or recalculation never runs the same steps beside them. In
    "script" mode (default) nothing changes: always taken."""
    from contextlib import nullcontext

    from app.config import config

    if config.nightly_runner != "chain":
        return nullcontext(True)
    from app.jobs.lock import held

    return held(job)

LIVE_NSE, LIVE_KITE = LIVE
_GAP = 0.02
POLL_SECONDS = 60
CHECK_SECONDS = 10     # while open: how often NSE's minute reading is checked for a refresh (one small request)
IDLE_SECONDS = 300
OHLC_SECONDS = 300
RECALC_SECONDS = 300
_SETTLED = clock(16, 15)  # after the close NSE publishes official closing prices; keep updating until then
_YAHOO_BATCH = 200
# The nightly job's price-based steps, in its order (scripts/scheduled/daily.sh)
RECALCULATE = ("scripts.refresh_price_scores", "app.canslim.runner", "app.technical.stages.runner", "app.technical.trendlines.runner",
               "app.markets.structure.runner", "app.convergence.runner", "app.technical.bollinger.scan --live", "app.technical.mtf.scan --live", "app.technical.elliott.scan --live", "app.technical.setups.scan --live",
               "app.technical.opportunities.structure_job", "app.technical.opportunities.build --snapshot")   # the Bollinger scan spaces itself 10 min apart
# When NSE's evening file is missing (published, or missed while the app was off): fetch it, update the price store,
# then the price-based pages. The nightly job does the same at 20:30; this runs whenever the app is running. Steps that
# failed or were cut off are run again at a later check (catch_up_steps.py).
# Yahoo's 5-minute prices replace the approximate candles of the day (user, 25 Dec 2026), so the scans that read them go
# through every stock again here instead of only through new candles (--live).
_ON_5_MINUTES = ("app.technical.bollinger.scan", "app.technical.mtf.scan", "app.technical.elliott.scan")
CATCH_UP = ("app.markets.daily.runner --sessions 15", "app.prices.runner", "app.technical.bollinger.yahoo_bars",
            *(m.removesuffix(" --live") if m.startswith(_ON_5_MINUTES) else m for m in RECALCULATE))
CATCH_UP_SECONDS = 900


def _num(v) -> float | None:
    try:
        x = float(str(v).replace(",", ""))
    except (TypeError, ValueError):
        return None
    return x if x == x else None


def session(status: dict) -> tuple[date | None, bool]:
    """(the capital market's trading date, is it open) from NSE's market status."""
    for m in status.get("marketState", []):
        if m.get("market") == "Capital Market":
            try:
                day = datetime.strptime(str(m.get("tradeDate", ""))[:11], "%d-%b-%Y").date()
            except ValueError:
                return None, False
            return day, m.get("marketStatus") == "Open"
    return None, False


def agrees(previous_close: float | None, stored_close: float | None) -> bool:
    """Does the source's previous close match the last stored close? If not, the stock went ex a
    split, bonus or big dividend today, or a stored day is missing."""
    return bool(previous_close and stored_close) and abs(previous_close - stored_close) <= _GAP * stored_close


def candle(last: float, volume: int | None, day: dict | None = None, before: dict | None = None) -> dict:
    """`day`: the source's open, high and low for today (Yahoo's lag a little); `before`: the live
    candle stored at the previous update. Without either, the open is the first price seen."""
    day, before = day or {}, before or {}
    highs = [x for x in (last, day.get("high"), before.get("high")) if x]
    lows = [x for x in (last, day.get("low"), before.get("low")) if x]
    return {"open": day.get("open") or before.get("open") or last, "high": max(highs), "low": min(lows), "close": last, "volume": volume}


def nse_snapshot(client=None) -> dict:
    from app.ingestion.nse_filings import NseFilings

    n = client or NseFilings(pace=0.3)
    day, is_open = session(n._json("marketStatus"))
    stocks: dict[str, dict] = {}
    for r in n._json("live-analysis-stocksTraded")["total"]["data"]:
        if r.get("symbol") in stocks and r.get("series") != "EQ":
            continue
        stocks[r["symbol"]] = {"last": _num(r.get("lastPrice")), "previous": _num(r.get("previousClose")),
                               "volume": int(_num(r.get("totalTradedVolumecsv")) or 0) or None,
                               "value": _num(r.get("totalTradedValuecsv")), "series": r.get("series") or "EQ"}
    indices = {str(r["index"]).upper(): {"open": _num(r.get("open")), "high": _num(r.get("high")), "low": _num(r.get("low")),
                                         "last": _num(r.get("last")), "previous": _num(r.get("previousClose"))}
               for r in n._json("allIndices")["data"]}
    return {"day": day, "open": is_open, "stocks": stocks, "indices": indices}


def nse_day(symbols: list[str]) -> dict[str, dict]:
    """{symbol: open, high, low} from NSE's live MCP feed, read by symbol prefix (500 stocks a call at most;
    a prefix that fills the call is split into longer prefixes)."""
    from app.ingestion.nse_mcp.client import market

    wanted, out = set(symbols), {}

    def read(prefix: str, depth: int = 0) -> None:
        try:
            got = market.call("cm_get_equity_stocks", limit=500, symbolFilter=prefix)
        except Exception as exc:  # noqa: BLE001
            logger.warning("live: nse equity feed failed", prefix=prefix, error=str(exc))
            return
        if isinstance(got, dict):
            rows = got.get("data") or got.get("stocks") or got.get("results") or []
        else:
            rows = got or []
        if len(rows) >= 500 and depth < 2:
            for ch in sorted({s[len(prefix)] for s in wanted if s.startswith(prefix) and len(s) > len(prefix)}):
                read(prefix + ch, depth + 1)
            return
        for r in rows:
            sym = r.get("symbol")
            if sym in wanted and r.get("open"):
                out[sym] = {"open": _num(r.get("open")), "high": _num(r.get("high") or r.get("dayHigh")),
                            "low": _num(r.get("low") or r.get("dayLow"))}

    for first in sorted({s[0] for s in wanted if s}):
        read(first)
    return out


def yahoo_day(symbols: list[str], day: date) -> dict[str, dict]:
    """{symbol: open, high, low} of Yahoo's bar for `day`."""
    import yfinance as yf

    names = {f"{s}.NS": s for s in symbols}
    keys, out = list(names), {}
    for i in range(0, len(keys), _YAHOO_BATCH):
        batch = keys[i:i + _YAHOO_BATCH]
        try:
            data = yf.download(batch, period="1d", interval="1d", group_by="ticker", threads=True, progress=False, auto_adjust=False)
        except Exception as exc:  # noqa: BLE001
            logger.warning("live: yahoo batch failed", error=str(exc))
            continue
        for key in batch:
            try:
                frame = data[key].dropna(subset=["Close"])
            except (KeyError, TypeError):
                continue
            if len(frame) and frame.index[-1].date() == day:
                r = frame.iloc[-1]
                out[names[key]] = {"open": _num(r["Open"]), "high": _num(r["High"]), "low": _num(r["Low"])}
    return out


_kite_refused: str | None = None   # the login (as sealed) that Kite gives no quotes: not asked again until the next one


def kite_quotes(symbols: list[str]) -> dict[str, dict] | None:
    """{symbol: last, previous, volume, open, high, low} through an admin's Kite session for the day,
    or None when no admin is logged in to Kite (or this login gets no quotes)."""
    global _kite_refused
    from app.infrastructure.database.client import get_db
    from app.infrastructure.database.models import AuthUser, PortfolioConnection
    from app.portfolio import connections, kite_connect

    db = get_db()
    try:
        row = db.query(PortfolioConnection).join(AuthUser, AuthUser.id == PortfolioConnection.user_id).filter(
            PortfolioConnection.kind == "KITE", AuthUser.role == "admin", AuthUser.status == "active",
            PortfolioConnection.token_expires_at > datetime.now(ZoneInfo("UTC"))).first()
        login = row.token if row else None
        client = connections.kite_client(db, row.user_id) if row and login != _kite_refused else None
    finally:
        db.close()
    if client is None:
        return None
    try:
        got = client.quotes([f"NSE:{s}" for s in symbols])
    except kite_connect.KiteError as exc:
        if exc.refused or exc.expired:   # anything else (busy, unreachable) says nothing about the next minute
            _kite_refused = login
        raise
    out: dict[str, dict] = {}
    for key, q in got.items():
        ohlc = q.get("ohlc") or {}
        out[key.split(":", 1)[-1]] = {"last": _num(q.get("last_price")), "previous": _num(ohlc.get("close")), "volume": int(_num(q.get("volume")) or 0) or None,
                                      "open": _num(ohlc.get("open")), "high": _num(ohlc.get("high")), "low": _num(ohlc.get("low"))}
    return out


_WIDER_THAN_ANY_BAND = 0.25      # NSE's widest daily band is 20%


def _stored(db: Session, day: date) -> tuple[dict[str, tuple[str, float]], dict[str, float]]:
    """({stock_id: (symbol, close)}, {index: close}): the last bar before `day`, live or final, for
    everything without a final bar on `day` yet. A missed nightly run leaves yesterday's live candle,
    and NSE's previous close is checked against that."""
    p = {"d": day, "live": list(LIVE)}
    # one index lookup per stock for its last bar (not a sort of the whole table, which holds 30 years since the NSE
    # archive backfill of Dec 2026); same rows as the earlier `distinct on` form
    stocks = {sid: (sym, float(c)) for sid, sym, c in db.execute(text(
        "select s.id, s.symbol, p.close from stocks s cross join lateral (select close from price_bars_daily b where b.stock_id = s.id "
        "and b.bar_date < :d order by b.bar_date desc limit 1) p where coalesce(s.exchange, 'NSE') <> 'BSE' and not exists "
        "(select 1 from price_bars_daily f where f.stock_id = s.id and f.bar_date >= :d and f.source <> all(:live))"), p)}
    indices = {n: float(c) for n, c in db.execute(text(
        "select distinct on (i.index_name) i.index_name, i.close from index_bars_daily i where i.bar_date < :d and not exists "
        "(select 1 from index_bars_daily f where f.index_name = i.index_name and f.bar_date >= :d and f.source_url <> all(:live)) "
        "order by i.index_name, i.bar_date desc"), p)}
    return stocks, indices


def write(db: Session, snap: dict, day_ohlc: dict[str, dict] | None = None, kite: dict[str, dict] | None = None) -> dict:
    """Store today's live candles. Returns counts."""
    from app.prices import store

    day = snap["day"]
    stocks, indices = _stored(db, day)
    before = {sid: {"open": _num(o), "high": _num(h), "low": _num(lo)} for sid, o, h, lo in db.execute(text(
        "select stock_id, open, high, low from price_bars_daily where bar_date = :d and source = any(:live)"), {"d": day, "live": list(LIVE)})}
    rows, mismatched = [], []
    for sid, (symbol, last_close) in stocks.items():
        q = (kite or {}).get(symbol) or snap["stocks"].get(symbol)
        if not q or not q["last"]:
            continue
        # NSE can still quote yesterday's unadjusted close on the ex-date itself (Bosch, 23 Dec 2026: 54,735, then 3,060 after
        # its 20-for-1): a move wider than any daily band is that, not a fall, and waits for tonight's adjusted history
        if not agrees(q["previous"], last_close) or abs(q["last"] / last_close - 1) > _WIDER_THAN_ANY_BAND:
            mismatched.append(symbol)
            continue
        own = {"open": q.get("open"), "high": q.get("high"), "low": q.get("low")} if q.get("open") else None
        c = candle(q["last"], q["volume"], own or (day_ohlc or {}).get(symbol), before.get(sid))
        rows.append({"stock_id": sid, "bar_date": day, **c, "adj_close": c["close"], "source": LIVE_KITE if kite and symbol in kite else LIVE_NSE})
    store.upsert_price_bars(db, rows)
    index_rows = []
    for name, last_close in indices.items():
        q = snap["indices"].get(name.upper())
        if not q or not q["last"] or not agrees(q["previous"], last_close):
            continue
        index_rows.append({"index_name": name, "bar_date": day, "open": q["open"] or q["last"], "high": max(x for x in (q["high"], q["last"]) if x),
                           "low": min(x for x in (q["low"], q["last"]) if x), "close": q["last"], "source_url": LIVE_NSE})
    store.upsert_index_bars(db, index_rows)
    db.commit()
    return {"stocks": len(rows), "indices": len(index_rows), "mismatched": len(mismatched), "mismatched_symbols": mismatched[:30]}


class LiveFeed:
    """One background thread: an update every minute while NSE is open, one more after the close,
    and the screens recalculated behind it."""

    def __init__(self) -> None:
        self.state: dict = {"running": False, "market_open": False, "day": None, "updated_at": None, "source": None, "stocks": 0, "indices": 0,
                            "mismatched": 0, "recalculated_at": None, "recalculating": False, "error": None}
        self._stop = threading.Event()
        self._ohlc_at = 0.0
        self._ohlc: dict[str, dict] = {}
        self._final_for: date | None = None
        self.snap: dict | None = None          # the latest NSE minute reading, for the live Daily Market Intelligence session
        self.snap_at: datetime | None = None
        self._sig: tuple | None = None         # the last prices stored, to skip a reading NSE has not refreshed yet
        self._opened_on: date | None = None   # the day the feed saw the market open (a holiday or pre-open never sets it)
        self._catch_up_at = 0.0
        self._weekly_at = 0.0
        self._catch_up_lock = threading.Lock()
        self._recalc_at = 0.0
        self._recalc_lock = threading.Lock()

    def start(self) -> None:
        if not self.state["running"]:
            self.state["running"] = True
            threading.Thread(target=self._run, name="live-prices", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()
        self.state["running"] = False

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                wait = self.step()
                self.state["error"] = None
            except Exception as exc:  # noqa: BLE001
                logger.warning("live prices: update failed", error=str(exc))
                self.state["error"] = str(exc)[:200]
                wait = POLL_SECONDS
            self._stop.wait(wait)

    def step(self) -> int:
        """One update; returns seconds until the next."""
        from app.infrastructure.database.client import get_db

        snap = nse_snapshot()
        day, is_open = snap["day"], snap["open"]
        self.snap, self.snap_at = snap, datetime.now(ZoneInfo("Asia/Kolkata"))
        if is_open and day:
            self._opened_on = day
        self.state.update(market_open=is_open, day=day.isoformat() if day else None)
        if not is_open and not self.catch_up() and time.monotonic() - self._weekly_at > CATCH_UP_SECONDS and not self._catch_up_lock.locked():
            self._weekly_at = time.monotonic()
            for job in missed.JOBS:
                missed.start(job)
        if day is None or (not is_open and self._final_for == day):
            return IDLE_SECONDS
        # NSE refreshes this reading about once a minute: look every few seconds so a new minute is stored soon after
        # NSE publishes it, but store (and run the minute's recorders) only when the prices changed
        sig = (day, tuple(sorted((s, q["last"]) for s, q in snap["stocks"].items())))
        if is_open and sig == self._sig:
            return CHECK_SECONDS
        db = get_db()
        try:
            final = db.execute(text("select max(bar_date) from index_bars_daily where index_name = 'Nifty 50' and source_url <> all(:live)"),
                               {"live": list(LIVE)}).scalar()
            if final and final >= day:  # the nightly job already stored today's final bars
                self._final_for = day
                return IDLE_SECONDS
            symbols = [s for s, _ in _stored(db, day)[0].values()]
            kite = None
            try:
                kite = kite_quotes(symbols)
            except Exception as exc:  # noqa: BLE001
                logger.warning("live prices: kite failed, using NSE", error=str(exc))
            if kite is None and (time.monotonic() - self._ohlc_at > OHLC_SECONDS or not is_open):
                ohlc = nse_day(symbols)
                missing = [s for s in symbols if s not in ohlc]
                if missing:  # last resort, for what NSE's feed didn't return
                    ohlc.update(yahoo_day(missing, day))
                self._ohlc, self._ohlc_at = ohlc, time.monotonic()
            got = write(db, snap, None if kite else self._ohlc, kite)
            if is_open:   # the Bollinger screener's own 5-minute candles from this same NSE reading (app/technical/bollinger/recorder.py)
                from app.technical.bollinger.recorder import record_safely
                record_safely(db, snap["stocks"], self._ohlc)
                from app.technical.chart.alerts import check_safely      # W7: the user's chart alerts, on this minute's candles
                check_safely(db)
        finally:
            db.close()
        self._sig = sig
        now = datetime.now(ZoneInfo("Asia/Kolkata"))
        self.state.update(updated_at=now.isoformat(timespec="seconds"), source="Kite" if kite else "NSE", stocks=got["stocks"],
                          indices=got["indices"], mismatched=got["mismatched"])
        settled = not is_open and now.time() >= _SETTLED
        if settled:
            self._final_for = day
        self.recalculate(force=settled)
        return CHECK_SECONDS if is_open else IDLE_SECONDS

    def live_session(self) -> dict | None:
        """Today's provisional rows for the Daily Market Intelligence page, from the latest NSE minute reading:
        last price as the close, NSE's previous close, the day's volume and traded value so far, and open/high/low
        from NSE's MCP feed (read every 5 minutes; blank where not read). No delivery figures: NSE publishes those
        only in the evening file."""
        snap = self.snap
        # only a day the feed saw open: before 09:15 and on holidays NSE's status already names the new date while
        # its feed still carries the previous session's prices
        if not snap or not snap.get("day") or not snap.get("stocks") or self._opened_on != snap["day"]:
            return None
        ohlc = self._ohlc or {}
        rows = []
        for sym, q in snap["stocks"].items():
            last = q.get("last")
            if not last:
                continue
            o = ohlc.get(sym) or {}
            hi = max(x for x in (o.get("high"), last) if x) if o.get("high") else None
            lo = min(x for x in (o.get("low"), last) if x) if o.get("low") else None
            rows.append({"bar_date": snap["day"], "symbol": sym, "series": q.get("series") or "EQ", "stock_id": None,
                         "prev_close": q.get("previous"), "open": o.get("open"), "high": hi, "low": lo, "close": last,
                         "volume": q.get("volume"), "turnover_lacs": (q["value"] / 1e5) if q.get("value") else None,
                         "trades": None, "deliv_qty": None, "deliv_pct": None})
        return {"day": snap["day"], "open": snap.get("open"), "as_of": self.snap_at.isoformat(timespec="seconds") if self.snap_at else None, "rows": rows}

    def catch_up(self) -> bool:
        """Outside market hours: if NSE's file for the latest due session is not stored (published after 18:00 IST,
        or missed while the Mac or the app was off), fetch every missing session; then run the steps not finished for
        the newest stored session (all of them for a new one), in the background. Checked at most every 15 minutes; no
        fixed schedule needed. On a holiday there is no file, so only the fetch is tried again."""
        if time.monotonic() - self._catch_up_at < CATCH_UP_SECONDS or not self._catch_up_lock.acquire(blocking=False):
            return False
        self._catch_up_at = time.monotonic()
        try:
            from app.markets.daily.bhavcopy import latest_due

            stored = self._stored_session()
            due = latest_due()
            while due.weekday() >= 5:   # a weekend has no session (special sessions are picked up on the next fetch)
                due -= timedelta(days=1)
            if stored is not None and stored >= due and not catch_up_steps.Steps(stored, CATCH_UP[1:]).missing():
                self._catch_up_lock.release()
                return False
        except Exception as exc:  # noqa: BLE001
            logger.warning("live prices: catch-up check failed", error=str(exc))
            self._catch_up_lock.release()
            return False
        threading.Thread(target=self._catch_up, args=(stored, due), name="catch-up", daemon=True).start()
        return True

    @staticmethod
    def _stored_session() -> date | None:
        """The newest session whose NSE file is stored."""
        from app.infrastructure.database.client import get_db

        db = get_db()
        try:
            return db.execute(text("select max(bar_date) from nse_bhavcopy_daily")).scalar()
        finally:
            db.close()

    def _catch_up(self, stored: date | None, due: date) -> None:
        self.state["catching_up"] = f"NSE files after {stored} (due {due})"
        try:
            with _price_jobs_lock("live catch-up") as got, catch_up_steps.alone() as held:
                if not got or held is None:   # a job chain, or a step from before a restart, is still running; checked again in 15 minutes
                    logger.info("live prices: catch-up skipped, a job chain or an earlier step is still running")
                    return
                file = None
                if stored is None or stored < due:
                    before, began = stored, time.time()
                    _, said = job_steps.run(None, CATCH_UP[0], 3600, (held.fileno(),))
                    stored = self._stored_session()
                    file = (began, said) if stored != before else None
                if stored is None:
                    return
                steps = catch_up_steps.Steps(stored, CATCH_UP[1:])
                todo = steps.missing()
                if not todo:
                    return
                self.state["catching_up"] = f"{len(todo)} steps for {stored}"
                steps.start(todo)
                run = ledger.begin("evening", [*CATCH_UP[:1 if file else 0], *todo], "new prices" if file else "missed steps", stored.isoformat())
                if file:      # asked for before the run began: a holiday, or a file not out yet, is no run
                    ledger.step_end(ledger.step_begin(run, CATCH_UP[0], file[0]), "ok", *catalogue.result(CATCH_UP[0], file[1]))
                for module in todo:
                    steps.record(module, self._step(run, module, 3600, (held.fileno(),)))
                ledger.end(run)
            self.state["caught_up_at"] = datetime.now(ZoneInfo("Asia/Kolkata")).isoformat(timespec="seconds")
        except Exception as exc:  # noqa: BLE001
            logger.warning("live prices: catch-up failed", error=str(exc))
        finally:
            self.state["catching_up"] = None
            self._catch_up_lock.release()

    @staticmethod
    def _step(run: int | None, module: str, timeout: float, held: tuple[int, ...] = ()) -> bool:
        """Runs one step; whether it finished. `held`: the lock it keeps while it runs."""
        outcome, said = job_steps.run(run, module, timeout, held)
        if outcome != "ok":
            logger.warning("live prices: step did not finish", module=module, outcome=outcome, error=said[-300:])
        return outcome == "ok"

    def recalculate(self, force: bool = False) -> bool:
        """Re-run the price-based screens in the background unless a run is going or one started lately."""
        if not force and time.monotonic() - self._recalc_at < RECALC_SECONDS:
            return False
        if not self._recalc_lock.acquire(blocking=False):
            return False
        self._recalc_at = time.monotonic()
        threading.Thread(target=self._recalculate, name="live-recalc", daemon=True).start()
        return True

    def _recalculate(self) -> None:
        self.state["recalculating"] = True
        try:
            with _price_jobs_lock("live recalculation") as got:
                if not got:   # a job chain or the catch-up is running these steps; the next update tries again
                    logger.info("live prices: recalculation skipped, the price-jobs lock is held")
                    self._recalc_at = 0.0
                    return
                run = ledger.begin("live", list(RECALCULATE), "new prices")
                for module in RECALCULATE:
                    self._step(run, module, 1800)
                ledger.end(run)
            self.state["recalculated_at"] = datetime.now(ZoneInfo("Asia/Kolkata")).isoformat(timespec="seconds")
        except Exception as exc:  # noqa: BLE001
            logger.warning("live prices: recalculation failed", error=str(exc))
        finally:
            self.state["recalculating"] = False
            self._recalc_lock.release()


feed = LiveFeed()
