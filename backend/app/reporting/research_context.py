"""Summary cards for the Editorial report (plan: `docs/specs/editorial_report_audit_and_plan.md`, Part C).

Nothing here is a new engine; each card reads what another part of the app already computed, and says where from:

  valuation    the deep report's lenses (app/fundamental/bie/valuation.value_company: DCF, sum of the parts, peer P/E, blend),
               priced on NSE's last close. Assumptions are the deep report's ANALYST_ASSUMPTION facts.
  segments     the deep report's segment table (NSE results XBRL, Ind-AS 108 segment note).
  goodwill     Goodwill and other intangible assets from NSE results XBRL (consolidated), against equity and assets.
  deals        acquisition / scheme-of-arrangement announcements from NSE's corporate filings feed.
  ownership    promoter / FII / DII by quarter (shareholding_screener, from the exchange filings) and NSE's pledge.
  risks, triggers  the deep report's rule-based risk register and monitoring triggers (no model).
  technical, market  the one-stock view (app/glance.py): stage, trendlines, RSI/MACD/Bollinger/volume, sector rotation.
  relative     the stock against Nifty 50 and its sector index over 1/3/6/12 months, from NSE prices (price only),
               and its one-year beta against Nifty 50 (daily returns; replaces Yahoo's beta).
  index_pe     Nifty 50 P/E today and its percentile over the last 5 years, as NSE publishes it.
  macro        only the Market & Macro series that bear on the company's sector (a fixed map, `SECTOR_MACRO`),
               each with its latest value and the value a year earlier, plus FPI flows into the sector (NSDL).
               Facts only; the one line saying why a series is listed is part of the map, not a model's view.
  results      last and next results board meetings (NSE event calendar) and the regulatory due date.

Cyclicality is computed in the report from the 10–12 year Screener series it already charts.
"""
from __future__ import annotations

import time
from datetime import date, timedelta
from app.fundamental.calculations.display import half_up

from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.fundamental.bie.latest import LATEST_FILED
from app.fundamental.calculations.plain_text import plain
from app.infrastructure.database.models import Stock
from app.logger import logger

VERSION = 12


def scored_at(db: Session, stock_id: str) -> str:
    """When the readings the cards show were last worked out. Part of the kept copy's name, so a new analysis is never printed with the
    cards from before it (they are kept six hours)."""
    found = db.execute(text("select max(t) from (select max(computed_at) t from fw_scores where stock_id = :s union all select computed_at from convergence_scores where stock_id = :s "
                            "union all select computed_at from canslim_scores where stock_id = :s) x"), {"s": stock_id}).scalar()
    return f"{found:%m%d%H%M%S}" if found else "0"


def _f(v, d: int = 2):
    return None if v is None else round(float(v), d)


def _valuation_and_segments(db: Session, stock: Stock, start_deep: bool = True) -> dict:
    from app.routes.analysis.bie import _built_at

    if _built_at(db, stock.id) is None:
        if not start_deep:   # R2: the chart's Research panel only reads; it never starts a build by being opened
            return {"deep_report": False, "deep_report_status": "not built"}
        try:   # segments, valuation lenses and the risk register come from the deep report: start one
            from app.fundamental.bie.jobs import start_in_background
            status = start_in_background(stock.symbol, if_older_than=timedelta(days=7))
        except Exception as exc:  # noqa: BLE001
            logger.warning("research context: deep report not started", stock_id=stock.id, error=str(exc))
            status = None
        return {"deep_report": False, "deep_report_status": status}
    from app.fundamental.bie.report.builder import build_report

    for attempt in range(3):
        try:
            r = build_report(db, stock.id, narrative=False)
            break
        except OperationalError as exc:      # a deadlock with the background build: it is over as soon as that step commits
            db.rollback()
            if attempt == 2:
                raise
            logger.warning("research context: deep report busy, trying again", stock_id=stock.id, error=str(exc)[:200])
            time.sleep(3 * (attempt + 1))
    out: dict = {"deep_report": True, "deep_report_generated": r["generated"].isoformat()}
    v = r.get("valuation") or {}
    if v and "skipped" not in v:
        sc = v["scenarios"]
        v = {**v, "price": _close_on(db, stock.id, v["price_date"]) or v["price"]}      # NSE's close of that day; a deep report built before 27 Dec 2026 holds the last trade
        out["valuation"] = {
            "price": v["price"], "price_date": v["price_date"].isoformat() if hasattr(v["price_date"], "isoformat") else v["price_date"],
            "weights": sc["Base"].get("weights"), "left_out": sc["Base"].get("left_out") or {}, "is_lender": v.get("is_lender"),
            "base": {k: sc["Base"].get(k) for k in ("dcf", "sotp", "relative", "average", "gap")},
            "range": {name: sc[name].get("average") for name in ("Bear", "Base", "Bull") if name in sc},
            "assumptions": [a for a in (v.get("assumptions") or [])][:12],
            "peer_multiple": v.get("peer_multiple"),
        }
        out["epv_inputs"] = {"cost_of_capital": {"wacc": (v.get("cost_of_capital") or {}).get("wacc")}, "shares": v.get("shares"),
                             "net_liquid": v.get("net_liquid"), "tax_rate": v.get("tax_rate")}
    elif v.get("skipped"):
        out["valuation_skipped"] = v["skipped"]
    if r.get("segments"):
        out["segments"] = [{k: s.get(k) for k in ("name", "revenue", "result", "margin", "revenue_share", "result_share", "growth", "assets", "return_on_assets")}
                           for s in r["segments"][0]["rows"]]
        out["segments_period"] = r["segments"][0].get("period")
    a = r.get("assessment") or {}
    out["risks"] = [{k: x.get(k) for k in ("kind", "severity", "text")} for x in a.get("risks") or []]
    out["triggers"] = a.get("triggers")
    return out


def _close_on(db: Session, stock_id: str, day) -> float | None:
    from app.prices import official_close
    found = official_close.from_file(db, stock_id, day) if day else None
    return found["price"] if found and str(found["session"]) == str(day)[:10] else None


def _goodwill(db: Session, stock_id: str) -> list[dict]:
    rows = db.execute(text(
        "select distinct on (period_end, key) key, period_end, value_num from bie_facts where company_id = :c and statement_type = 'CONSOLIDATED' "
        "and key in ('Goodwill', 'OtherIntangibleAssets', 'Assets', 'Equity', 'EquityAttributableToOwnersOfParent') and value_num is not null "
        f"and extract(month from period_end) in (3, 9) order by period_end, key, {LATEST_FILED}"), {"c": stock_id}).all()
    by: dict[date, dict] = {}
    for key, end, val in rows:
        by.setdefault(end, {})[key] = float(val)
    out = []
    for end in sorted(by)[-8:]:
        p = by[end]
        gw, other = p.get("Goodwill"), p.get("OtherIntangibleAssets")
        equity = p.get("Equity") or p.get("EquityAttributableToOwnersOfParent")
        if gw is None:
            continue
        both = gw + (other or 0)
        out.append({"period": end.isoformat(), "goodwill_cr": round(gw / 1e7, 0), "intangibles_cr": round((other or 0) / 1e7, 0),
                    "pct_of_equity": half_up(both / equity * 100, 1) if equity else None,
                    "goodwill_pct_of_assets": half_up(gw / p["Assets"] * 100, 1) if p.get("Assets") else None})
    return out


def deal_text(filed: str | None) -> str:
    """A filing line as the report prints it, whole."""
    return plain((filed or "").replace("has informed the Exchange", "informed NSE"))


def _deals(db: Session, stock_id: str, years: int = 5) -> list[dict]:
    rows = db.execute(text(
        "select key, period_end, value_text from bie_facts where company_id = :c and fact_type = 'corporate_event' "
        "and key in ('ACQUISITION', 'SCHEME_OF_ARRANGEMENT', 'AMALGAMATION', 'MERGER', 'DEMERGER', 'DISINVESTMENT') and period_end >= :s "
        "order by period_end desc limit 12"), {"c": stock_id, "s": date.today() - timedelta(days=365 * years)}).all()
    seen, out = set(), []
    for key, end, txt in rows:
        t = deal_text(txt)
        if (end, t[:60].lower()) in seen:
            continue
        seen.add((end, t[:60].lower()))
        out.append({"date": end.isoformat(), "kind": key.replace("_", " ").title(), "text": t})      # the whole filing line: a cut at 240 letters lost what Krishna Defence asked readers to do (26 Mar 2025)
    return out


_QUARTER_ENDS = ("03-31", "06-30", "09-30", "12-31")


def _quarters(rows: list, first: str | None) -> tuple[list[dict], dict | None]:
    """The filings, newest first, and the change over a year. A company also files between two quarter ends: on the day it lists (its
    first one, Lohia Corp 2026-07-31) and after a large change in its shares (129 such rows on 26 Dec 2026, Adani Enterprises among
    them), so the filing of a year ago is looked up by its date and is not the fifth row."""
    out = [{"period": str(p), "at_listing": str(p)[5:10] not in _QUARTER_ENDS and str(p) == str(first), "between_quarters": str(p)[5:10] not in _QUARTER_ENDS and str(p) != str(first),
            "promoter": _f(pr), "fii": _f(fi), "dii": _f(di), "public": _f(100 - sum(float(x or 0) for x in (pr, fi, di)))} for p, pr, fi, di in rows]
    if not out:
        return out, None
    now = out[0]
    ago = date.fromisoformat(now["period"][:10]) - timedelta(days=365)
    then = min(out[1:], key=lambda q: abs((date.fromisoformat(q["period"][:10]) - ago).days), default=None)
    if then is None or abs((date.fromisoformat(then["period"][:10]) - ago).days) > 35:
        return out, None
    change = {k: _f((now[k] or 0) - (then[k] or 0)) for k in ("promoter", "fii", "dii") if now[k] is not None and then[k] is not None}
    return out, {**change, "from": then["period"]}


def _ownership(db: Session, stock_id: str) -> dict:
    # Screener's quarterly table: the app's promoter holding (the yearly table repeats some of the same quarters)
    rows = db.execute(text(
        "select period_end, promoter_pct, fii_pct, dii_pct from shareholding_screener where company_id = :c "
        "and frequency = 'quarterly' order by period_end desc limit 8"), {"c": stock_id}).all()
    pledge = db.execute(text("select period_end, pledge_pct from shareholding where company_id = :c and pledge_pct is not null "
                             "order by period_end desc limit 1"), {"c": stock_id}).first()
    first = db.execute(text("select min(period_end) from shareholding_screener where company_id = :c and frequency = 'quarterly'"), {"c": stock_id}).scalar()
    quarters, change = _quarters(rows, first)
    return {"quarters": quarters, "one_year_change": change,
            "pledge": {"period": str(pledge[0]), "pct": _f(pledge[1])} if pledge else None}


def _returns(db: Session, stock_id: str, index_name: str | None) -> dict:
    """Price-only returns of the stock (NSE prices) and the benchmarks (NSE index files) over the same days."""
    # a live candle is the last trade of a day whose close is not in yet: the report's prices are closes
    stock = dict(db.execute(text("select bar_date, close from price_bars_daily where stock_id = :s and bar_date >= :d and source not like 'live%' order by bar_date"),
                            {"s": stock_id, "d": date.today() - timedelta(days=400)}).all())
    if not stock:
        return {}
    last = max(stock)

    def series(name: str) -> dict:
        return dict(db.execute(text("select bar_date, close from index_bars_daily where index_name = :n and bar_date >= :d order by bar_date"),
                               {"n": name, "d": date.today() - timedelta(days=400)}).all())

    benches = {"Nifty 50": series("Nifty 50")}
    if index_name:
        benches[index_name] = series(index_name)

    def ret(s: dict, months: int) -> float | None:
        days = sorted(d for d in s if d <= last)
        if not days:
            return None
        start = last - timedelta(days=round(months * 30.44))
        base = max((d for d in days if d <= start), default=None)
        return half_up((float(s[days[-1]]) / float(s[base]) - 1) * 100, 1) if base else None

    rows = []
    for m in (1, 3, 6, 12):
        r = {"months": m, "stock": ret(stock, m)}
        for name, s in benches.items():
            r[name] = ret(s, m)
        rows.append(r)
    closes = [float(stock[d]) for d in sorted(stock)]
    sma = {n: round(sum(closes[-n:]) / n, 2) if len(closes) >= n else None for n in (50, 200)}
    return {"as_of": last.isoformat(), "close": closes[-1], "sma50": sma[50], "sma200": sma[200], "benchmarks": list(benches), "rows": rows,
            "beta": _beta(stock, benches["Nifty 50"])}


def _beta(stock: dict, index: dict, sessions: int = 250) -> dict | None:
    """Beta and correlation of daily price-only returns against Nifty 50 over the last year (~250 sessions),
    both series from NSE's own files. Needs 120 common sessions."""
    days = sorted(d for d in stock if d in index)[-(sessions + 1):]
    if len(days) < 121:
        return None
    rs = [float(stock[b]) / float(stock[a]) - 1 for a, b in zip(days, days[1:])]
    ri = [float(index[b]) / float(index[a]) - 1 for a, b in zip(days, days[1:])]
    n = len(rs)
    ms, mi = sum(rs) / n, sum(ri) / n
    cov = sum((x - ms) * (y - mi) for x, y in zip(rs, ri)) / (n - 1)
    var_i = sum((y - mi) ** 2 for y in ri) / (n - 1)
    var_s = sum((x - ms) ** 2 for x in rs) / (n - 1)
    if not var_i or not var_s:
        return None
    return {"beta": round(cov / var_i, 2), "correlation": round(cov / (var_i * var_s) ** 0.5, 2), "sessions": n,
            "from": days[0].isoformat(), "to": days[-1].isoformat(), "index": "Nifty 50"}


def _index_pe(db: Session, name: str = "Nifty 50") -> dict | None:
    rows = db.execute(text("select bar_date, pe from index_bars_daily where index_name = :n and pe is not null and bar_date >= :d order by bar_date"),
                      {"n": name, "d": date.today() - timedelta(days=365 * 5)}).all()
    if len(rows) < 60:
        return None
    now = float(rows[-1][1])
    lower = sum(1 for _, pe in rows if float(pe) < now)
    return {"index": name, "pe": round(now, 2), "as_of": rows[-1][0].isoformat(), "percentile": round(lower / len(rows) * 100),
            "window_from": rows[0][0].isoformat(), "median": round(sorted(float(p) for _, p in rows)[len(rows) // 2], 2)}


# NSE sector → (why these series, series ids from app/markets/macro/catalogue.py)
_RATES = ("repo", "gsec_10y")
SECTOR_MACRO: dict[str, tuple[str, tuple[str, ...]]] = {
    "Financial Services": ("Lenders' margins and credit costs move with policy rates, bond yields, liquidity and inflation.",
                           ("repo", "gsec_10y", "call_rate", "crr", "cpi_inflation")),
    "Information Technology": ("Revenue is earned mostly in dollars; US rates drive client budgets.", ("usd_inr", "us_10y", "dollar_index")),
    "Oil, Gas & Consumable Fuels": ("Crude prices and the rupee set both input costs and realisations.", ("brent", "usd_inr", "wpi_inflation")),
    "Metals & Mining": ("Realisations follow global commodity prices and industrial demand.", ("wpi_inflation", "iip_growth", "dollar_index", "usd_inr")),
    "Fast Moving Consumer Goods": ("Volumes follow household spending; input costs follow inflation.", ("cpi_inflation", "wpi_inflation", "gdp_growth_q")),
    "Automobile and Auto Components": ("Demand follows financing costs and income; fuel prices matter.", ("repo", "cpi_inflation", "iip_growth", "brent")),
    "Capital Goods": ("Orders follow the investment cycle and industrial output.", ("iip_growth", "gdp_growth_q", "gsec_10y", "wpi_inflation")),
    "Construction": ("Execution follows public capex and borrowing costs.", ("gdp_growth_q", "iip_growth", "gsec_10y", "wpi_inflation")),
    "Construction Materials": ("Demand follows construction activity; fuel is the main cost.", ("iip_growth", "gdp_growth_q", "brent", "wpi_inflation")),
    "Power": ("Demand follows industrial output; projects are financed long-term.", ("iip_growth", "gsec_10y", "repo")),
    "Utilities": ("Demand follows industrial output; projects are financed long-term.", ("iip_growth", "gsec_10y", "repo")),
    "Services": ("Volumes follow trade and industrial activity; fuel and the rupee affect costs and revenue.", ("iip_growth", "gdp_growth_q", "usd_inr", "brent")),
    "Healthcare": ("Exports are priced in dollars; domestic demand follows household income.", ("usd_inr", "cpi_inflation", "dollar_index")),
    "Chemicals": ("Feedstocks follow crude; a large share is exported.", ("brent", "usd_inr", "wpi_inflation")),
    "Realty": ("Home demand follows mortgage rates and inflation.", ("repo", "gsec_10y", "cpi_inflation")),
    "Consumer Durables": ("Purchases follow income, inflation and financing costs.", ("cpi_inflation", "repo", "gdp_growth_q")),
    "Consumer Services": ("Discretionary spending follows income and inflation.", ("cpi_inflation", "gdp_growth_q", "repo")),
    "Textiles": ("Exports are priced in dollars; cotton and fibre costs follow wholesale prices.", ("usd_inr", "wpi_inflation", "cpi_inflation")),
    "Telecommunication": ("A capital-heavy business financed long-term.", ("gsec_10y", "repo", "cpi_inflation")),
    "Media, Entertainment & Publication": ("Advertising follows the economy; newsprint is imported.", ("gdp_growth_q", "cpi_inflation", "usd_inr")),
    "Forest Materials": ("Pulp and paper prices follow wholesale prices and the rupee.", ("wpi_inflation", "usd_inr", "iip_growth")),
}
_DEFAULT_MACRO = ("General economic conditions.", ("gdp_growth_q", "cpi_inflation", *_RATES))


def _macro(db: Session, sector: str | None) -> dict:
    from app.infrastructure.database.models import MacroPoint
    from app.markets.macro.catalogue import SERIES
    from app.markets.macro.fpi import flow_for_sector

    why, ids = SECTOR_MACRO.get(sector or "", _DEFAULT_MACRO)
    rows = []
    for sid in ids:
        pts = db.query(MacroPoint).filter(MacroPoint.series == sid).order_by(MacroPoint.on_date.desc()).limit(400).all()
        if not pts:
            continue
        last = pts[0]
        year_ago = next((p for p in pts if (last.on_date - p.on_date).days >= 360), None)
        label, unit, _group, source, _freq = SERIES[sid]
        rows.append({"id": sid, "label": label, "unit": unit, "source": source, "value": float(last.value), "date": last.on_date.isoformat(),
                     "year_ago": float(year_ago.value) if year_ago else None, "year_ago_date": year_ago.on_date.isoformat() if year_ago else None})
    flow = flow_for_sector(db, sector)
    if flow:
        flow = {k: v for k, v in flow.items() if k != "history"}
    return {"sector": sector, "why": why, "series": rows, "fpi_flow": flow}


def _results_dates(db: Session, stock_id: str) -> dict:
    """The last and next board meetings for results (NSE's event calendar, `results_calendar`), and the latest
    date the next quarter's results are due by SEBI's LODR Reg. 33: 45 days after a quarter, 60 after March."""
    rows = db.execute(text("select board_date, purpose from results_calendar where stock_id = :s order by board_date"), {"s": stock_id}).all()
    today = date.today()
    last = max((r for r in rows if r[0] < today), default=None, key=lambda r: r[0])
    nxt = min((r for r in rows if r[0] >= today), default=None, key=lambda r: r[0])
    # the quarter the next results cover: the first quarter end after the last meeting's quarter
    ref = last[0] if last else today
    q_ends = [date(y, m, d) for y in (ref.year - 1, ref.year, ref.year + 1) for m, d in ((3, 31), (6, 30), (9, 30), (12, 31))]
    reported = max(q for q in q_ends if q < ref) if last else max(q for q in q_ends if q < today)
    coming = min(q for q in q_ends if q > reported)
    due = coming + timedelta(days=60 if coming.month == 3 else 45)
    return {"last": {"date": last[0].isoformat(), "purpose": last[1]} if last else None,
            "next": {"date": nxt[0].isoformat(), "purpose": nxt[1]} if nxt else None,
            "next_quarter_end": coming.isoformat(), "due_by": due.isoformat()}


def _deep_again(db: Session, stock: Stock, start_deep: bool) -> dict:
    """A second try at the deep report, which other jobs may be writing at the same time. Three PDFs of 26 Dec 2026 said "No deep report has
    been built" of reports on file; if it fails twice the page says it could not be read."""
    time.sleep(1)
    try:
        return _valuation_and_segments(db, stock, start_deep)
    except Exception as exc:  # noqa: BLE001 — one card failing never blocks the rest
        db.rollback()
        logger.error("research context: deep report could not be read", stock_id=stock.id, error=str(exc))
        return {"deep_report": False, "deep_report_status": "failed"}


def build(db: Session, stock: Stock, start_deep: bool = True) -> dict:
    from app import glance

    out: dict = {"stock_id": stock.id, "symbol": stock.symbol}
    for name, fn in (("deep", lambda: _valuation_and_segments(db, stock, start_deep)), ("goodwill", lambda: _goodwill(db, stock.id)),
                     ("deals", lambda: _deals(db, stock.id)), ("ownership", lambda: _ownership(db, stock.id)),
                     ("index_pe", lambda: _index_pe(db)), ("macro", lambda: _macro(db, stock.sector)),
                     ("results", lambda: _results_dates(db, stock.id))):
        try:
            out[name] = fn()
        except Exception as exc:  # noqa: BLE001 — one card failing never blocks the rest
            db.rollback()
            logger.warning("research context: part failed", part=name, stock_id=stock.id, error=str(exc))
            out[name] = _deep_again(db, stock, start_deep) if name == "deep" else None
    try:
        g = glance.glance(db, stock)
        out["technical"] = {k: g.get(k) for k in ("combined", "stages", "trendlines", "technical")}
        out["market"] = g.get("market")
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.warning("research context: one-stock view failed", stock_id=stock.id, error=str(exc))
        out["technical"], out["market"] = None, None
    from app.prices import basis
    withheld = basis.on_old_share_count(db, stock.id)
    if withheld:   # Bosch, 23 Dec 2026: "-93.7% in a month, below its ₹49,846 average, RSI 9" on the day of its 20-for-1
        out["technical"] = {"withheld": basis.REASON}
    try:
        out["relative"] = _returns(db, stock.id, (out.get("market") or {}).get("index_name"))
        if withheld:   # the index's returns stand; the close stays for the cards that need today's price
            out["relative"] = {**out["relative"], "withheld": basis.REASON, "sma50": None, "sma200": None, "beta": None,
                               "rows": [{**r, "stock": None} for r in out["relative"].get("rows", [])]}
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.warning("research context: returns failed", stock_id=stock.id, error=str(exc))
        out["relative"] = None

    # the cards added for the remaining Mindful gaps (research_more.py, governance.py)
    from app.reporting import governance, research_more as more

    lender = more._framework_sector(db, stock.id) in more.LENDERS
    out["lender"] = lender
    price = (out.get("relative") or {}).get("close")
    sales: dict = {}
    try:
        sales = more._sales(db, stock.id)
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.warning("research context: sales history failed", stock_id=stock.id, error=str(exc))
    parts = (("governance", lambda: governance.build(db, stock)), ("value_chain", lambda: more.value_chain(db, stock.id)),
             ("stated", lambda: more.stated_figures(db, stock.id)),
             ("industry", lambda: more.industry(db, stock)), ("growth_mix", lambda: more.growth_mix(db, stock.id, sales)),
             ("cycle", lambda: more.cycle(db, stock.id, sales)),
             ("fair_values", lambda: more.fair_values(db, stock, price, (out.get("deep") or {}).get("epv_inputs"), lender)),
             ("trend_table", lambda: more.trend_table(stock, {**(out.get("technical") or {}), "canslim": _canslim(db, stock)})))
    for name, fn in parts:
        try:
            out[name] = fn()
        except Exception as exc:  # noqa: BLE001 — one card failing never blocks the rest
            db.rollback()
            logger.warning("research context: part failed", part=name, stock_id=stock.id, error=str(exc))
            out[name] = None
    return out


def _canslim(db: Session, stock: Stock) -> dict | None:
    from app.glance import _canslim as read

    try:
        return read(db, stock)
    except Exception:  # noqa: BLE001
        db.rollback()
        return None
