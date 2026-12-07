"""Options and futures history from NSE's daily F&O files (read on demand, app/ingestion/nse_fo_files.py), and the
greeks the option chain lacks.

Greeks and implied volatility use Black-Scholes with r = 6.5% (about the 91-day Treasury bill yield) and no dividends,
on calendar days to expiry (expiry at 15:30 IST). NSE's stock options are American-style in name but settle like
European ones at expiry, which is what the model assumes. The daily IV history is worked out from each day's
settlement prices of the at-the-money call and put of the nearest expiry."""
from __future__ import annotations

import math
from datetime import date, timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.ingestion import nse_fo_files as fo

RATE = 0.065
MODEL_NOTE = "Black-Scholes, r = 6.5%, no dividends, calendar days to expiry."


# ── Black-Scholes ───────────────────────────────────────────────────────────────────────────────────────────────────
def _n(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def _pdf(x: float) -> float:
    return math.exp(-x * x / 2) / math.sqrt(2 * math.pi)


def bs_price(s: float, k: float, t: float, sigma: float, call: bool, r: float = RATE) -> float:
    if t <= 0 or sigma <= 0:
        return max(0.0, (s - k) if call else (k - s))
    d1 = (math.log(s / k) + (r + sigma * sigma / 2) * t) / (sigma * math.sqrt(t))
    d2 = d1 - sigma * math.sqrt(t)
    return s * _n(d1) - k * math.exp(-r * t) * _n(d2) if call else k * math.exp(-r * t) * _n(-d2) - s * _n(-d1)


def greeks(s: float, k: float, t: float, sigma: float, call: bool, r: float = RATE) -> dict | None:
    """delta, gamma, theta (₹ per calendar day), vega (₹ per 1 point of IV)."""
    if not (s > 0 and k > 0 and t > 0 and sigma > 0):
        return None
    sq = math.sqrt(t)
    d1 = (math.log(s / k) + (r + sigma * sigma / 2) * t) / (sigma * sq)
    d2 = d1 - sigma * sq
    gamma = _pdf(d1) / (s * sigma * sq)
    vega = s * _pdf(d1) * sq / 100
    if call:
        delta = _n(d1)
        theta = (-s * _pdf(d1) * sigma / (2 * sq) - r * k * math.exp(-r * t) * _n(d2)) / 365
    else:
        delta = _n(d1) - 1
        theta = (-s * _pdf(d1) * sigma / (2 * sq) + r * k * math.exp(-r * t) * _n(-d2)) / 365
    return {"delta": round(delta, 4), "gamma": round(gamma, 6), "theta": round(theta, 3), "vega": round(vega, 3)}


def implied_vol(price: float, s: float, k: float, t: float, call: bool, r: float = RATE) -> float | None:
    """The volatility (a fraction) at which Black-Scholes gives `price`; None when no volatility can (price below
    intrinsic value, or no time left)."""
    if not (price > 0 and s > 0 and k > 0 and t > 0):
        return None
    lo, hi = 1e-4, 5.0
    if price < bs_price(s, k, t, lo, call, r) - 1e-9 or price > bs_price(s, k, t, hi, call, r):
        return None
    for _ in range(80):
        mid = (lo + hi) / 2
        if bs_price(s, k, t, mid, call, r) < price:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def years_to(expiry: date, on: date) -> float:
    return max(0.0, ((expiry - on).days + 0.25) / 365)    # to 15:30 on expiry day, seen from the close of `on`


def chain_greeks(oc: dict) -> dict:
    """Adds greeks to the live chain's rows (from each leg's IV)."""
    from datetime import datetime
    exp = datetime.strptime(oc["expiry"], "%d-%b-%Y").date()
    t = years_to(exp, date.today())
    for r in oc["rows"]:
        for side, call in (("ce", True), ("pe", False)):
            leg = r.get(side)
            if leg and leg.get("iv"):
                leg["greeks"] = greeks(oc["spot"], r["strike"], t, leg["iv"] / 100, call)
    oc["model"] = MODEL_NOTE
    return oc


# ── history ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def trading_days(db: Session, n: int, until: date | None = None) -> list[date]:
    """NSE's last n trading days up to `until` (its own Nifty 50 file has a row for each)."""
    until = until or date.today()
    rows = db.execute(text("select bar_date from index_bars_daily where index_name = 'Nifty 50' and bar_date <= :u order by bar_date desc limit :n"),
                      {"u": until, "n": n}).all()
    return sorted(r[0] for r in rows)


def _closes(db: Session, stock, days: list[date]) -> dict[date, float]:
    if stock.id.startswith("IDX:"):
        q = "select bar_date, close from index_bars_daily where index_name = :s and bar_date = any(:d)"
        key = stock.id[4:]
    else:
        q = "select bar_date, close from price_bars_daily where stock_id = :s and bar_date = any(:d)"
        key = stock.id
    return {d: float(c) for d, c in db.execute(text(q), {"s": key, "d": days})}


def fo_symbol(stock) -> str:
    from app.ingestion.nse_live_pages import underlying
    u = underlying(stock)
    if u is None:
        raise ValueError("NSE has no options on this symbol")
    return u[1]


def _max_pain(opts: list[fo.Row]) -> float | None:
    strikes = sorted({o.strike for o in opts if o.strike})
    if not strikes:
        return None
    ce = {o.strike: o.oi for o in opts if o.opt == "CE"}
    pe = {o.strike: o.oi for o in opts if o.opt == "PE"}
    return min(strikes, key=lambda k: sum(ce.get(x, 0) * max(0, k - x) + pe.get(x, 0) * max(0, x - k) for x in strikes))


def summary(db: Session, stock, days: int = 60) -> dict:
    """Per trading day: call and put open interest (all expiries), PCR, the nearest expiry's PCR and max pain,
    near-month futures open interest, the futures premium over the underlying, option volume, and ATM implied
    volatility from settlement prices."""
    sym = fo_symbol(stock)
    ds = trading_days(db, min(max(5, days), fo.MAX_DAYS))
    got = fo.rows_for(sym, ds)
    closes = _closes(db, stock, list(got))
    out = []
    for d in sorted(got):
        rows = got[d]
        if not rows:
            continue
        opts = [r for r in rows if r.kind == "OPT"]
        futs = sorted([r for r in rows if r.kind == "FUT" and r.expiry >= d], key=lambda r: r.expiry)
        und = next((r.underlying for r in rows if r.underlying), None) or closes.get(d)
        call_oi, put_oi = sum(o.oi for o in opts if o.opt == "CE"), sum(o.oi for o in opts if o.opt == "PE")
        exps = sorted({o.expiry for o in opts if o.expiry >= d})
        near = [o for o in opts if exps and o.expiry == exps[0]]
        n_call, n_put = sum(o.oi for o in near if o.opt == "CE"), sum(o.oi for o in near if o.opt == "PE")
        atm_iv = None
        if near and und:
            k = min({o.strike for o in near}, key=lambda x: abs(x - und))
            t = years_to(exps[0], d)
            ivs = [implied_vol(o.settle, und, k, t, o.opt == "CE") for o in near if o.strike == k and o.settle > 0]
            ivs = [v for v in ivs if v]
            atm_iv = round(sum(ivs) / len(ivs) * 100, 2) if ivs else None
        fut = futs[0] if futs else None
        out.append({"date": d.isoformat(), "underlying": und, "call_oi": call_oi, "put_oi": put_oi, "pcr": round(put_oi / call_oi, 3) if call_oi else None,
                    "near_expiry": exps[0].isoformat() if exps else None, "near_pcr": round(n_put / n_call, 3) if n_call else None,
                    "max_pain": _max_pain(near), "fut_oi": sum(f.oi for f in futs), "fut_close": fut.close if fut else None,
                    "basis_pct": round((fut.close / und - 1) * 100, 3) if fut and und else None,
                    "option_volume": sum(o.volume for o in opts), "atm_iv": atm_iv})
    missed = fo.LAST_FAILED.get(sym, 0)
    return {"symbol": sym, "days": out, "source": "NSE daily F&O bhavcopy (read on demand, cached on this computer)", "model": MODEL_NOTE,
            "note": "Open interest in shares (stocks) or units (indices), as NSE reports it." + (f" {missed} day(s) could not be read from NSE this time." if missed else "")}


def contract(db: Session, stock, expiry: date, strike: float | None, opt: str | None, days: int = 60) -> dict:
    """One contract's daily close, settlement, open interest and volume (an option, or the future when strike is None)."""
    sym = fo_symbol(stock)
    ds = [d for d in trading_days(db, min(max(5, days), fo.MAX_DAYS)) if d <= expiry]
    got = fo.rows_for(sym, ds)
    pts = []
    for d in sorted(got):
        for r in got[d]:
            if r.expiry == expiry and ((strike is None and r.kind == "FUT") or (r.kind == "OPT" and r.strike == strike and r.opt == opt)):
                pts.append({"date": d.isoformat(), "close": r.close, "settle": r.settle, "oi": r.oi, "chg_oi": r.chg_oi, "volume": r.volume,
                            "underlying": r.underlying})
    return {"symbol": sym, "expiry": expiry.isoformat(), "strike": strike, "type": opt or "FUT", "days": pts, "source": "NSE daily F&O bhavcopy"}


PART_COLS = {"index_futures": ("Future Index Long", "Future Index Short"), "stock_futures": ("Future Stock Long", "Future Stock Short"),
             "index_calls": ("Option Index Call Long", "Option Index Call Short"), "index_puts": ("Option Index Put Long", "Option Index Put Short")}


def participants(db: Session, days: int = 30) -> dict:
    """Net long contracts (long minus short) for FIIs, DIIs, proprietary traders and clients, per day."""
    out = []
    ds = trading_days(db, min(max(5, days), fo.MAX_DAYS))
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=4) as pool:
        files = list(pool.map(fo.participant_oi, ds))
    for d, f in zip(ds, files):
        if not f:
            continue
        row = {"date": d.isoformat()}
        for who, cols in f.items():
            row[who] = {k: cols.get(a, 0) - cols.get(b, 0) for k, (a, b) in PART_COLS.items()}
        out.append(row)
    return {"days": out, "source": "NSE participant-wise open interest (read on demand)", "note": "Contracts, long minus short. Not a recommendation."}


# ── chart indicators (tab Options; daily candles and up) ─────────────────────────────────────────────────────────────
def _to_candles(times, by_day: dict[date, float]) -> "list[float]":
    """Each candle takes the last day's value inside it (a daily candle its own day; a weekly one its last day)."""
    import numpy as np
    from datetime import datetime, timezone
    days = sorted(by_day)
    out = np.full(len(times), np.nan)
    j = 0
    for i in range(len(times)):
        # the last candle ends one usual candle length after it starts (never "everything after it": replay)
        nxt = float(times[i + 1]) if i + 1 < len(times) else float(times[i]) + (float(times[i]) - float(times[i - 1]) if i else 86400.0)
        end = datetime.fromtimestamp(nxt, tz=timezone.utc).date()
        while j < len(days) and days[j] < end:
            j += 1
        if j and days[j - 1] >= datetime.fromtimestamp(float(times[i]), tz=timezone.utc).date():
            out[i] = by_day[days[j - 1]]
    return out


def _study(fields: dict[str, str]):
    def fn(b, p):
        ctx = b.ctx or {}
        if ctx.get("stock") is None:
            raise ValueError("needs the chart's symbol")
        try:
            s = summary(ctx["db"], ctx["stock"], int(p["days"]))
        except fo.FoUnavailable as exc:
            raise ValueError(str(exc)) from None
        rows = s["days"]
        out = {name: _to_candles(b.t, {date.fromisoformat(r["date"]): r[f] for r in rows if r.get(f) is not None}) for name, f in fields.items()}
        return {"lines": out}
    return fn


def _participants_fn(b, p):
    ctx = b.ctx or {}
    got = participants(ctx["db"], int(p["days"]))
    who, what = p["who"], p["what"]
    by = {date.fromisoformat(r["date"]): r[who][what] for r in got["days"] if who in r}
    return {"histogram": {f"{who}_{what}": _to_candles(b.t, by)}}


def studies() -> list:
    from app.technical.chart.studies import Study
    note = "From NSE's daily F&O bhavcopy, read when drawn and cached on this computer (not in the database)."
    days = {"days": 120}
    mk = lambda sid, label, fields, pane="own", levels=None, extra="": Study(sid, label, "Options", pane, dict(days), _study(fields), (extra + " " + note).strip(),
                                                                         levels=levels or [], daily_only=True, tab="options")
    return [
        mk("fo_oi", "Option open interest (calls and puts)", {"call_oi": "call_oi", "put_oi": "put_oi"}, extra="All expiries."),
        mk("fo_pcr", "Put-call ratio (open interest)", {"pcr": "pcr", "near_pcr": "near_pcr"}, levels=[1], extra="All expiries and the nearest."),
        mk("fo_max_pain", "Max pain (nearest expiry)", {"max_pain": "max_pain"}, pane="price"),
        mk("fo_futures_oi", "Futures open interest", {"fut_oi": "fut_oi"}),
        mk("fo_basis", "Futures premium over the underlying %", {"basis_pct": "basis_pct"}, levels=[0], extra="Near-month future's close against the underlying's."),
        mk("fo_atm_iv", "ATM implied volatility (history)", {"atm_iv": "atm_iv"}, extra="From each day's settlement prices of the nearest expiry's at-the-money call and put. " + MODEL_NOTE),
        Study("fo_participants", "Participant positions (net contracts)", "Options", "own", {"days": 120, "who": "FII", "what": "index_futures"}, _participants_fn,
              "who: FII, DII, Pro or Client; what: index_futures, stock_futures, index_calls or index_puts. Long minus short, from NSE's participant-wise open "
              "interest (read on demand). Market-wide, the same on every chart.", levels=[0], daily_only=True, tab="options"),
    ]
