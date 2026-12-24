"""W11: the stock screens beside the chart: Technicals (counts, never buy or sell words), Seasonals, News and Filings.
All read from what the app stores; nothing new is stored."""
from __future__ import annotations

import math
from datetime import date, datetime

import numpy as np
from sqlalchemy import text
from sqlalchemy.orm import Session

TECH_TFS = ["15m", "1H", "4H", "1D", "1W", "1M"]


# ── technicals ──────────────────────────────────────────────────────────────────────────────────────────────────────
def rating_rows(b) -> dict:
    """Each moving average and oscillator of the technical ratings (studies_more._ratings), with its value and reading
    on the last candle. The counts equal that indicator's."""
    from app.technical.chart.studies import _adx, _macd, _rsi, _stoch, _stoch_rsi, ema, sma, wma
    from app.technical.chart.studies_more import _cci_of, _change, _div, _hh, _ll, _sum, _uo
    c = b.c
    i = len(c) - 1
    mas = [(f"SMA {n}", sma(c, n)) for n in (10, 20, 30, 50, 100, 200)] + [(f"EMA {n}", ema(c, n)) for n in (10, 20, 30, 50, 100, 200)]
    hh, ll = _hh(b.h, 26), _ll(b.l, 26)
    mas += [("Ichimoku base line (26)", (hh + ll) / 2), ("VWMA 20", _div(_sum(c * b.v, 20), _sum(b.v, 20))), ("Hull MA 9", wma(2 * wma(c, 4) - wma(c, 9), 3))]
    ma_rows = []
    for name, m in mas:
        v = m[i]
        reading = "—" if math.isnan(v) else "bullish" if c[i] > v else "bearish" if c[i] < v else "neutral"
        ma_rows.append({"name": name, "value": None if math.isnan(v) else round(float(v), 2), "reading": reading,
                        "note": "" if math.isnan(v) else ("below the close" if c[i] > v else "above the close" if c[i] < v else "at the close")})
    rsi = _rsi(b, {"length": 14})["lines"]["rsi"]
    st = _stoch(b, {"k_length": 14, "k_smooth": 3, "d_length": 3})["lines"]
    cci = _cci_of(b, 20)
    adx = _adx(b, {"length": 14})["lines"]
    ao = sma((b.h + b.l) / 2, 5) - sma((b.h + b.l) / 2, 34)
    mom = _change(c, 10)
    macd = _macd(b, {"fast": 12, "slow": 26, "signal": 9})["lines"]
    srsi = _stoch_rsi(b, {"rsi_length": 14, "stoch_length": 14, "k_smooth": 3, "d_length": 3})["lines"]
    wr = -100 * _div(_hh(b.h, 14) - c, _hh(b.h, 14) - _ll(b.l, 14))
    e13 = ema(c, 13); bbp = (b.h - e13) + (b.l - e13)
    uo = _uo(b, {"fast": 7, "middle": 14, "slow": 28})["lines"]["uo"]
    d = lambda x: _change(x)[i]
    k1, d1, sk, sd, m1, s1 = st["k"], st["d"], srsi["k"], srsi["d"], macd["macd"], macd["signal"]
    osc = [
        ("RSI (14)", rsi[i], rsi[i] < 30 and d(rsi) > 0, rsi[i] > 70 and d(rsi) < 0),
        ("Stochastic %K (14, 3, 3)", k1[i], k1[i] < 20 and k1[i] > d1[i], k1[i] > 80 and k1[i] < d1[i]),
        ("CCI (20)", cci[i], cci[i] < -100 and d(cci) > 0, cci[i] > 100 and d(cci) < 0),
        ("ADX (14)", adx["adx"][i], adx["adx"][i] > 20 and adx["plus_di"][i] > adx["minus_di"][i] and d(adx["plus_di"]) > 0,
         adx["adx"][i] > 20 and adx["plus_di"][i] < adx["minus_di"][i] and d(adx["minus_di"]) > 0),
        ("Awesome oscillator", ao[i], ao[i] > 0 and d(ao) > 0, ao[i] < 0 and d(ao) < 0),
        ("Momentum (10)", mom[i], d(mom) > 0, d(mom) < 0),
        ("MACD level (12, 26)", m1[i], m1[i] > s1[i], m1[i] < s1[i]),
        ("Stochastic RSI fast (3, 3, 14, 14)", sk[i], sk[i] < 20 and sk[i] > sd[i], sk[i] > 80 and sk[i] < sd[i]),
        ("Williams %R (14)", wr[i], wr[i] < -80 and d(wr) > 0, wr[i] > -20 and d(wr) < 0),
        ("Bull bear power", bbp[i], bbp[i] > 0 and d(bbp) > 0, bbp[i] < 0 and d(bbp) < 0),
        ("Ultimate oscillator (7, 14, 28)", uo[i], uo[i] > 70, uo[i] < 30),
    ]
    osc_rows = [{"name": n, "value": None if v is None or math.isnan(v) else round(float(v), 2),
                 "reading": "bullish" if bool(up) else "bearish" if bool(dn) else "neutral"} for n, v, up, dn in osc]
    cnt = lambda rows, r: sum(1 for x in rows if x["reading"] == r)
    mab, mabr = cnt(ma_rows, "bullish"), cnt(ma_rows, "bearish")
    ob, obr = cnt(osc_rows, "bullish"), cnt(osc_rows, "bearish")
    return {"mas": ma_rows, "oscillators": osc_rows,
            "counts": {"ma": {"bullish": mab, "bearish": mabr, "neutral": len(ma_rows) - mab - mabr},
                       "oscillators": {"bullish": ob, "bearish": obr, "neutral": len(osc_rows) - ob - obr},
                       "summary": {"bullish": mab + ob, "bearish": mabr + obr, "neutral": len(ma_rows) + len(osc_rows) - mab - mabr - ob - obr}}}


def technicals(db: Session, stock, tfs: list[str] | None = None) -> dict:
    from app.technical.bollinger.sessions import IST
    from app.technical.chart import candles as ch
    from app.technical.chart.studies import Bars
    out = {}
    for tf in tfs or TECH_TFS:
        if stock.is_index and ch.is_intraday(tf):
            continue
        full = ch.series(db, stock.id, tf, datetime.now(IST))[-600:]
        if len(full) < 30:
            out[tf] = {"error": "too few candles"}
            continue
        b = Bars(np.array([ch.epoch(c.start) for c in full], float), np.array([c.open for c in full]), np.array([c.high for c in full]),
                 np.array([c.low for c in full]), np.array([c.close for c in full]), np.array([math.nan if c.volume is None else c.volume for c in full], float),
                 ch.is_intraday(tf))
        out[tf] = {"as_of": ch.to_json(full[-1])["t"], "close": full[-1].close, **rating_rows(b)}
    return {"timeframes": out, "note": "Counts of readings, not a recommendation: a moving average below the close counts as bullish, above as bearish; "
                                       "each oscillator's rule is the one of the chart's Technical ratings indicator."}


# ── seasonals ───────────────────────────────────────────────────────────────────────────────────────────────────────
def seasonals(db: Session, stock, years: int = 10) -> dict:
    """Month-by-month returns for each year (close to close), each year's return, and each year's path from its first
    trading day as a % (for seasonal lines)."""
    from app.technical.bollinger.sessions import IST
    from app.technical.chart import candles as ch
    rows = ch.series(db, stock.id, "1D", datetime.now(IST))
    if not rows:
        return {"years": []}
    by_year: dict[int, list] = {}
    for c in rows:
        d = c.start if isinstance(c.start, date) and not isinstance(c.start, datetime) else c.start.date()
        by_year.setdefault(d.year, []).append((d, c.close))
    ys = sorted(by_year)[-years:]
    month_end: dict[tuple[int, int], float] = {}
    for c in rows:
        d = c.start if isinstance(c.start, date) and not isinstance(c.start, datetime) else c.start.date()
        month_end[(d.year, d.month)] = c.close
    keys = sorted(month_end)
    month_ret = {k: (month_end[k] / month_end[p] - 1) * 100 for p, k in zip(keys, keys[1:])}
    out_years = []
    for y in ys:
        pts = by_year[y]
        prev = by_year.get(y - 1)
        base = prev[-1][1] if prev else pts[0][1]
        out_years.append({"year": y, "return": round((pts[-1][1] / base - 1) * 100, 2), "partial": y == date.today().year or not prev,
                          "months": [round(month_ret[(y, m)], 2) if (y, m) in month_ret else None for m in range(1, 13)],
                          "path": [[(d - date(y, 1, 1)).days, round((v / base - 1) * 100, 2)] for d, v in pts[::2] + [pts[-1]]]})
    avg = []
    for m in range(1, 13):
        vals = [y["months"][m - 1] for y in out_years if y["months"][m - 1] is not None]
        avg.append({"month": m, "average": round(float(np.mean(vals)), 2) if vals else None, "up": sum(v > 0 for v in vals), "of": len(vals)})
    return {"years": out_years, "average": avg, "note": "Close-to-close returns from NSE daily candles (adjusted for splits and bonuses). History, not a forecast."}


# ── filings ─────────────────────────────────────────────────────────────────────────────────────────────────────────
SKIP = {"NSE_SYMBOL_META", "NSE_SYMBOL_DATA", "NSE_SCHEMES", "NSE_ANNOUNCEMENTS"}


def _kind(dt: str, title: str) -> tuple[str, str]:
    t = (title or "").lower()
    if dt == "INVESTOR_PRESENTATION" or (dt == "COMPANY_FILING" and "presentation" in t):
        return "slides", "earnings"
    if dt in ("CONCALL_TRANSCRIPT", "EARNINGS_CALL_TRANSCRIPT") or "transcript" in t:
        return "transcript", "earnings"
    if dt == "COMPANY_FILING" and ("audio" in t or "recording" in t or "webcast" in t):
        return "recording", "earnings"
    if dt in ("RESULTS_XBRL", "QUARTERLY_FILING") or (dt == "COMPANY_FILING" and "financial result" in t):
        return "interim", "earnings"
    if dt in ("ANNUAL_REPORT", "BRSR_XBRL"):
        return "annual", "reports"
    return "event", "events"


def _fq(d: date) -> str:
    """Indian financial year quarter: Apr–Jun is Q1 of FY(year+1)."""
    fy = d.year + 1 if d.month >= 4 else d.year
    q = (d.month - 4) % 12 // 3 + 1
    return f"FY{fy % 100:02d} Q{q}"


def filings(db: Session, stock) -> dict:
    if not stock.id.startswith("NSE:"):
        return {"items": [], "note": "Filings are kept for stocks, not indices."}
    rows = db.execute(text("select document_type, title, period_end, published_at, coalesce(human_url, url) from documents where company_id = :s "
                           "order by coalesce((published_at at time zone 'Asia/Kolkata')::date, period_end) desc nulls last limit 600"), {"s": stock.id}).all()
    items = []
    for dt, title, pe, pub, url in rows:
        if dt in SKIP:
            continue
        kind, cat = _kind(dt, title or "")
        from app.ingestion.nse_filings import ist_date
        when = ist_date(pub) if pub else pe
        period = pe or when
        if cat == "earnings" and dt == "COMPANY_FILING" and when:     # filed after the quarter it reports on
            from datetime import timedelta
            period = when - timedelta(days=50)
        items.append({"type": dt, "kind": kind, "category": cat, "title": title or dt.replace("_", " ").title(), "date": when.isoformat() if when else None,
                      "period": _fq(period) if period and kind != "annual" else (f"FY{(period.year + (1 if period.month >= 4 else 0)) % 100:02d}" if period else None),
                      "url": url})
    return {"items": items, "note": "Filings the app has read from NSE and company sources; links open the original."}


# ── W12: options, bonds, ETFs, community ─────────────────────────────────────────────────────────────────────────────
def options(stock, expiry: str | None = None) -> dict:
    from app.ingestion.nse_live_pages import NseUnavailable, option_chain
    from app.technical.chart.fo_history import chain_greeks
    try:
        return chain_greeks(option_chain(stock, expiry))
    except NseUnavailable as exc:
        return {"error": f"{exc}. The option chain is read from NSE when the page opens; try again in a minute."}
    except ValueError as exc:
        return {"error": str(exc)}


def volatility(db: Session, stock, expiry: str | None = None) -> dict:
    """The implied-volatility smile of one expiry (calls and puts by strike), the at-the-money IV, and the stock's
    historical volatility (20 and 60 days, a year is 252 trading days, as on the F&O pages) for comparison."""
    from app.technical.bollinger.sessions import IST
    from app.technical.chart import candles as ch
    oc = options(stock, expiry)
    if "error" in oc:
        return oc
    rows = [{"strike": r["strike"], "ce_iv": (r["ce"] or {}).get("iv"), "pe_iv": (r["pe"] or {}).get("iv")} for r in oc["rows"]]
    atm = next((r for r in rows if r["strike"] == oc["atm"]), None)
    closes = np.array([c.close for c in ch.series(db, stock.id, "1D", datetime.now(IST))[-80:]], float)
    rets = np.diff(np.log(closes))
    hv = {n: round(float(np.std(rets[-n:]) * math.sqrt(252) * 100), 2) for n in (20, 60) if len(rets) >= n}
    return {"expiry": oc["expiry"], "expiries": oc["expiries"], "spot": oc["spot"], "smile": rows,
            "atm_iv": {"ce": atm and atm["ce_iv"], "pe": atm and atm["pe_iv"]}, "hv": hv, "source": oc["source"]}


def _norm(s: str) -> str:
    return " ".join("".join(ch.lower() if ch.isalnum() else " " for ch in s).replace(" index", " ").replace(" tri", " ").split())


def etfs_for(db: Session, stock) -> dict:
    """NSE-listed ETFs that track an index this stock is a current member of (an index ETF holds its index's
    members). AMFI's monthly portfolios would give exact holdings, but there is no single free official file of them."""
    from app.ingestion.nse_live_pages import NseUnavailable, etfs
    if not stock.id.startswith("NSE:"):
        return {"items": [], "note": "For stocks only."}
    idx = [r[0] for r in db.execute(text("select n.index_name from index_constituents m join nifty_indices n on n.id = m.index_id "
                                         "where m.stock_id = :s and m.effective_to is null"), {"s": stock.id})]
    try:
        rows = etfs()
    except NseUnavailable as exc:
        return {"error": str(exc), "indices": idx}
    want = {_norm(i): i for i in idx}
    out = []
    for e in rows:
        a = _norm(e.get("assets") or "")
        hit = want.get(a)
        if hit:
            out.append({"symbol": e.get("symbol"), "tracks": hit, "assets": e.get("assets"), "last": e.get("ltP"), "nav": e.get("nav"),
                        "chg_pct": e.get("per"), "one_year_pct": e.get("perChange365d"), "value": e.get("trdVal")})
    return {"indices": idx, "items": sorted(out, key=lambda x: x["tracks"]), "source": "NSE ETF list (read now, not stored); index membership from the app's NSE index files",
            "note": "These ETFs track an index that includes this stock, so they hold it in that index's weight. Exact holdings of other funds are not available from a free official source."}


def bonds_for(db: Session, stock) -> dict:
    """The company's bonds traded on NSE's cash market, matched by the ISIN issuer code (its first seven characters
    are the same as the share's). Credit ratings are not shown here (they appear only in the Editorial Report)."""
    from app.ingestion.nse_live_pages import NseUnavailable, bonds
    isin = db.execute(text("select isin from stocks where id = :s"), {"s": stock.id}).scalar()
    if not isin:
        return {"items": [], "note": "No ISIN on file for this symbol."}
    try:
        rows = bonds()
    except NseUnavailable as exc:
        return {"error": str(exc)}
    issuer = isin[:7]
    items = [{"symbol": b.get("symbol"), "series": b.get("series"), "isin": b.get("isin"), "coupon": b.get("coupr"), "maturity": b.get("maturity_date"),
              "face_value": b.get("face_value"), "last": b.get("ltP"), "chg_pct": b.get("per"), "volume": b.get("qty"), "value": b.get("trdVal")}
             for b in rows if str(b.get("isin") or "").startswith(issuer) and b.get("isin") != isin]
    return {"issuer_code": issuer, "items": items, "source": "NSE bonds traded on the cash market (read now, not stored)",
            "note": "Only bonds that trade on NSE's cash market; privately placed and unlisted debt is not here."}


def notes(db: Session, user_id: int, stock) -> dict:
    from app.infrastructure.database.models import ChartDrawing, ChartNote
    from sqlalchemy import select
    ns = db.execute(select(ChartNote).where(ChartNote.user_id == user_id, ChartNote.stock_id == stock.id).order_by(ChartNote.updated_at.desc())).scalars()
    ideas = db.execute(select(ChartDrawing).where(ChartDrawing.user_id == user_id, ChartDrawing.stock_id == stock.id, ChartDrawing.kind == "idea")).scalars()
    return {"notes": [{"id": n.id, "title": n.title, "body": n.body, "kind": n.kind, "updated_at": n.updated_at.isoformat()} for n in ns],
            "chart_ideas": [{"id": d.id, "text": d.text, "at": d.points[0]["t"] if d.points else None} for d in ideas],
            "note": "Private to you. The app has no public community; nothing here is shared or published."}
