"""Industry quartiles and rank (R3, docs/analysis/trade-reference/IMPLEMENTATION_ROADMAP.md).

For a handful of ratios, this places a company among **every listed company in its NSE basic industry**: the
median, P25–P75 and the number of companies with a usable figure. If fewer than 8 companies in the basic industry
have a figure, it falls back to the industry. It never uses the broad sector (the app's peers rule). It also ranks
the company by the framework's stored quality score and by market cap within the same group.

Display only: nothing here feeds a score, and no existing figure is changed.

**Like with like (23 Dec 2026).** Statement ratios compare one accounting basis and one fiscal year: the company's own
basis (consolidated, unless its standalone statements are newer) and its latest fiscal year. A company without that
basis and year is left out of the group, never given its other basis or an older year, and trailing-12-month figures
are not used. The figures come from `app/fundamental/ratios/calculator.py`, over Screener's stored statements. P/E is
Screener's, moved to the same closing price for every company (framework/valuation.py).

**Ratios:**
  roce             Screener ROCE (the app's one ROCE source)                         higher ranks higher
  roe              net profit ÷ average equity                                       higher ranks higher
  opm              operating margin (Screener OPM)                                   higher ranks higher
  revenue_cagr_3y  sales growth a year over 3 years                                     higher ranks higher
  fcf_to_pat       free cash flow ÷ net profit, same fiscal year (profit > 0 only)   higher ranks higher
  debt_to_equity   borrowings ÷ (equity capital + reserves), same balance-sheet date lower ranks higher
  debtor_days      Screener debtor days                                              lower ranks higher
  pe               Screener's P/E at the last close (none for a loss)                lower ranks higher (cheaper)

Lenders (banks, NBFCs, insurers: the research context's lender test) get only ROE, revenue growth and P/E. ROCE,
operating margin, FCF / profit, debt / equity and debtor days do not describe a lender's economics, so they are not
shown for one.

Quartiles use linear interpolation between ranks (`statistics.quantiles`, inclusive). They are rank-based, so one
extreme value cannot move them much; nothing is trimmed and nothing is capped.
"""
from __future__ import annotations

import statistics
from datetime import date, timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.fundamental.calculations.statement_type_resolution import choose_basis
from app.infrastructure.database.models import Stock

MIN_PEERS = 8
LENDER_RATIOS = {"roe", "revenue_cagr_3y", "pe"}
CACHE_SECONDS = 24 * 3600
RATIOS: list[tuple[str, str, str, bool]] = [   # key, label, definition, higher ranks higher
    ("roce", "ROCE", "Screener ROCE (the app's one ROCE source)", True),
    ("roe", "ROE", "Net profit ÷ average of opening and closing equity", True),
    ("opm", "Operating margin", "Operating profit before depreciation ÷ revenue (Screener OPM)", True),
    ("revenue_cagr_3y", "Revenue CAGR (3Y)", "Sales growth a year over three fiscal years", True),
    ("fcf_to_pat", "FCF / net profit", "Free cash flow ÷ net profit, same fiscal year (profit-making companies only)", True),
    ("debt_to_equity", "Debt / equity", "Borrowings ÷ (equity capital + reserves), same balance-sheet date · lower ranks higher", False),
    ("debtor_days", "Debtor days", "Screener debtor days · lower ranks higher", False),
    ("pe", "P/E", "Screener's P/E at the last close; loss-makers left out · lower ranks higher (cheaper)", False),
]


def _fresh(period: str | None, today: date) -> bool:
    if period is None or period.upper() == "TTM":
        return True
    try:
        return date.fromisoformat(period[:10]) >= today - timedelta(days=730)
    except ValueError:
        return True


def _choose(rows: list[tuple]) -> dict[str, dict[str, list[tuple[str, float]]]]:
    """company → key → [(period, value)] on that company's basis (consolidated, unless its standalone figures for the key
    are more current), newest first (TTM first)."""
    by: dict[str, dict[str, dict[str, dict[str, tuple[str, float]]]]] = {}
    for row in rows:
        cid, key, period, st, value = row[:5]
        at = str(row[5]) if len(row) > 5 and row[5] is not None else ""
        if value is None:
            continue
        # one value per period: the most recently retrieved (a period can be stored more than once over time)
        slot = by.setdefault(cid, {}).setdefault(key, {}).setdefault(st or "", {})
        p = period or ""
        if p not in slot or at > slot[p][0]:
            slot[p] = (at, float(value))
    out: dict[str, dict[str, list[tuple[str, float]]]] = {}
    for cid, keys in by.items():
        for key, bases in keys.items():
            basis = choose_basis({b: [p for p in vals if p.upper() != "TTM"] for b, vals in bases.items()})
            basis = basis if basis in bases else next(iter(bases))
            vals = sorted(((p, v) for p, (_, v) in bases[basis].items()), key=lambda pv: ("9999" if pv[0].upper() == "TTM" else pv[0]), reverse=True)
            out.setdefault(cid, {})[key] = vals
            out[cid].setdefault("_basis", [])                       # type: ignore[arg-type]
            out[cid]["_basis"].append(basis)                        # type: ignore[union-attr]
    return out


def ratios_for(series: dict[str, list[tuple[str, float]]], today: date | None = None) -> dict[str, float | None]:
    """One company's eight ratios from its chosen series (see `_choose`)."""
    today = today or date.today()

    def latest(key: str, ttm_ok: bool = True) -> float | None:
        for period, v in series.get(key, []):
            if (ttm_ok or period.upper() != "TTM") and _fresh(period, today):
                return v
        return None

    def same_period(a: str, b: str, ttm_ok: bool = False) -> tuple[float, float] | None:
        bv = {p: v for p, v in series.get(b, [])}
        for period, v in series.get(a, []):
            if (ttm_ok or period.upper() != "TTM") and period in bv and _fresh(period, today):
                return v, bv[period]
        return None

    out: dict[str, float | None] = {k: None for k, *_ in RATIOS}
    out["roce"], out["roe"] = latest("sr_roce_percent"), latest("sr_roe_percent")
    out["opm"] = latest("pnl_opm")
    out["revenue_cagr_3y"] = latest("screener_revenue_cagr_3y")
    fp = same_period("cf_free_cash_flow", "pnl_net_profit")
    out["fcf_to_pat"] = round(fp[0] / fp[1], 4) if fp and fp[1] > 0 else None
    bs = {p: v for p, v in series.get("borrowings", [])}
    eq = {p: v for p, v in series.get("equity_capital", [])}
    for period, res in series.get("reserves", []):
        if period in bs and period in eq and _fresh(period, today) and eq[period] + res > 0:
            out["debt_to_equity"] = round(bs[period] / (eq[period] + res), 4)
            break
    out["debtor_days"] = latest("bs_ratio_debtor_days", ttm_ok=False)
    # Screener prints no P/E for a loss: an older P/E beside a newer market cap means the company now makes one
    pe, cap = series.get("sr_pe_ratio") or [], series.get("sr_market_cap") or []
    if pe and _fresh(pe[0][0], today) and pe[0][1] > 0 and not (cap and cap[0][0] > pe[0][0]):
        out["pe"] = pe[0][1]
    return out


_LENDER_WORDS = ("bank", "finance", "nbfc", "insurance", "financial institution", "housing finance", "microfinance")


def is_lender(db: Session, stock: Stock) -> bool:
    """The research context's lender test (the framework sector of the latest completed analysis). Where no analysis
    has run, the NSE industry name decides (banks, finance companies, NBFCs, insurers)."""
    from app.reporting.research_more import LENDERS, _framework_sector
    sector = _framework_sector(db, stock.id)
    if sector is not None:
        return sector in LENDERS
    names = " ".join(filter(None, (getattr(stock, "basic_industry", None), getattr(stock, "industry", None)))).lower()
    return any(w in names for w in _LENDER_WORDS)


def quartiles(values: list[float]) -> tuple[float, float, float] | None:
    if len(values) < 2:
        return None
    q = statistics.quantiles(values, n=4, method="inclusive")
    return q[0], q[1], q[2]


def percentile(value: float | None, values: list[float], higher_better: bool) -> int | None:
    """Share of the group at or below the company's value (at or above, where lower is better), 0–100."""
    if value is None or not values:
        return None
    share = sum(1 for v in values if (v <= value if higher_better else v >= value)) / len(values)
    return round(share * 100)


def _group(db: Session, stock: Stock) -> tuple[str, str | None, list[str]]:
    """The basic industry when it has enough companies with figures, else the industry. Never the broad sector."""
    for level in ("basic_industry", "industry"):
        name = getattr(stock, level, None)
        if not name:
            continue
        ids = [r[0] for r in db.execute(text(f"select id from stocks where {level} = :n and id like 'NSE:%'"), {"n": name})]
        if len(ids) >= MIN_PEERS or level == "industry":
            return level, name, ids
    return "none", None, [stock.id]


def _comparable(series, fy: str) -> dict[str, float | None]:
    """The statement ratios for one company, one basis and one fiscal year (P/E is added by the caller)."""
    from app.fundamental.ratios.calculator import _growth, compute

    fcf, pat = series.at("cf_free_cash_flow", fy), series.at("pnl_net_profit", fy)
    cagr = _growth("pnl_sales", 3)(series, fy).value
    return {"roce": compute("roce_reported", series, fy).value, "roe": compute("roe_avg", series, fy).value,
            "opm": compute("opm_reported", series, fy).value, "revenue_cagr_3y": cagr,
            "fcf_to_pat": fcf / pat if fcf is not None and pat is not None and pat > 0 else None,
            "debt_to_equity": compute("debt_to_equity", series, fy).value, "debtor_days": compute("receivable_days", series, fy).value}


def industry_stats(db: Session, stock: Stock, today: date | None = None) -> dict:
    from app.fundamental.ratios.calculator import load
    from app.fundamental.ratios.context import _market, own_basis
    from app.infrastructure.redis.client import cache_get_json, cache_set_json

    key = f"peer_stats:v4:{stock.id}:{(today or date.today()).isoformat()}"
    hit = cache_get_json(key)
    if hit:
        return hit
    level, name, ids = _group(db, stock)
    ids = list(dict.fromkeys([*ids, stock.id]))
    data = load(db, ids)
    own = own_basis(data.get(stock.id, {}))
    basis, fy = own or (None, None)
    per: dict[str, dict[str, float | None]] = {}
    if own:
        for cid, bases in data.items():
            s = bases.get(basis)
            if s is not None and s.at("pnl_sales", fy) is not None:
                per[cid] = _comparable(s, fy)
    _, market = _market(db)
    pes = {cid: market[cid]["pe"] for cid in ids if cid in market and market[cid].get("pe")}
    lender = is_lender(db, stock)
    out_ratios = []
    for k, label, definition, higher in RATIOS:
        if lender and k not in LENDER_RATIOS:
            continue
        table = pes if k == "pe" else {cid: r[k] for cid, r in per.items() if r.get(k) is not None}
        vals, me = list(table.values()), table.get(stock.id)
        q = quartiles(vals) if len(vals) >= MIN_PEERS else None
        out_ratios.append({"key": k, "label": label, "definition": definition, "higher_is_better": higher,
                           "value": round(me, 4) if me is not None else None,
                           "p25": q[0] if q else None, "median": q[1] if q else None, "p75": q[2] if q else None, "n": len(vals),
                           "percentile": percentile(me, vals, higher) if len(vals) >= MIN_PEERS else None,
                           "too_few": len(vals) < MIN_PEERS})
    caps = _choose(db.execute(text("select company_id, metric_key, period, statement_type, value, retrieved_at from fa_metric_data_points "
                                   "where company_id = any(:ids) and metric_key = 'sr_market_cap'"), {"ids": ids}).all())
    out = {"symbol": stock.id, "lender": lender, "level": level, "group": name, "companies": len(ids), "with_figures": len(per),
           "basis": basis, "fiscal_year": fy, "ratios": out_ratios, "rank": rank(db, stock, ids, caps),
           "source": "Screener's annual statements, for the companies in the group that report on the same basis for the same year"}
    cache_set_json(key, out, CACHE_SECONDS)
    return out


def rank(db: Session, stock: Stock, ids: list[str], chosen: dict) -> dict:
    """Rank by the framework's stored quality score, and by market cap, within the same group."""
    from app.fundamental.framework import store

    quality = {r.stock_id: float(r.quality) for r in store.latest_for_all(db) if r.stock_id in set(ids) and r.quality is not None}
    caps = {cid: s["sr_market_cap"][0][1] for cid, s in chosen.items() if s.get("sr_market_cap")}
    out: dict = {}
    for name, table in (("quality", quality), ("market_cap", caps)):
        order = sorted(table, key=lambda c: -table[c])
        leader = order[0] if order else None
        out[name] = {"rank": order.index(stock.id) + 1 if stock.id in table else None, "of": len(order), "leader": leader,
                     "leader_name": (db.get(Stock, leader).company_name if leader and db.get(Stock, leader) else None),
                     "leader_value": round(table[leader], 1) if leader else None}
    return out
