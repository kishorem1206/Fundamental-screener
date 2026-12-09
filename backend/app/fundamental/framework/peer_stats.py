"""Industry quartiles and rank (R3, docs/analysis/trade-reference/IMPLEMENTATION_ROADMAP.md).

For a handful of ratios, this places a company among **every listed company in its NSE basic industry**: the
median, P25–P75 and the number of companies with a usable figure. If fewer than 8 companies in the basic industry
have a figure, it falls back to the industry. It never uses the broad sector (the app's peers rule). It also ranks
the company by the framework's stored quality score and by market cap within the same group.

Display only: nothing here feeds a score, and no existing figure is changed.

**Sources.** Each figure comes from the stored Screener values in `fa_metric_data_points`. Each company uses its own
basis, consolidated first (the app's rule for general reads). The output counts how many companies of each basis
went in.

**Staleness.** A dated figure older than two years is left out. Trailing-12-month figures ("TTM") count as current.

**Ratios:**
  roce             Screener ROCE (the app's one ROCE source)                         higher ranks higher
  roe              Screener ROE                                                      higher ranks higher
  opm              operating margin, trailing 12 months (Screener OPM)               higher ranks higher
  revenue_cagr_3y  Screener 3-year revenue CAGR                                      higher ranks higher
  fcf_to_pat       free cash flow ÷ net profit, same fiscal year (profit > 0 only)   higher ranks higher
  debt_to_equity   borrowings ÷ (equity capital + reserves), same balance-sheet date lower ranks higher
  debtor_days      Screener debtor days                                              lower ranks higher
  pe               Screener P/E (loss-makers, P/E ≤ 0, left out)                     lower ranks higher (cheaper)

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

from app.infrastructure.database.models import Stock

MIN_PEERS = 8
LENDER_RATIOS = {"roe", "revenue_cagr_3y", "pe"}
CACHE_SECONDS = 24 * 3600
KEYS = ["sr_roce_percent", "sr_roe_percent", "pnl_opm", "screener_revenue_cagr_3y", "cf_free_cash_flow", "pnl_net_profit",
        "borrowings", "equity_capital", "reserves", "bs_ratio_debtor_days", "sr_pe_ratio", "sr_market_cap"]
RATIOS: list[tuple[str, str, str, bool]] = [   # key, label, definition, higher ranks higher
    ("roce", "ROCE", "Screener ROCE (the app's one ROCE source)", True),
    ("roe", "ROE", "Screener return on equity", True),
    ("opm", "Operating margin (TTM)", "Operating profit ÷ revenue, trailing 12 months (Screener OPM)", True),
    ("revenue_cagr_3y", "Revenue CAGR (3Y)", "Screener three-year revenue growth rate", True),
    ("fcf_to_pat", "FCF / net profit", "Free cash flow ÷ net profit, same fiscal year (profit-making companies only)", True),
    ("debt_to_equity", "Debt / equity", "Borrowings ÷ (equity capital + reserves), same balance-sheet date · lower ranks higher", False),
    ("debtor_days", "Debtor days", "Screener debtor days · lower ranks higher", False),
    ("pe", "P/E", "Screener P/E; loss-makers left out · lower ranks higher (cheaper)", False),
]


def _fresh(period: str | None, today: date) -> bool:
    if period is None or period.upper() == "TTM":
        return True
    try:
        return date.fromisoformat(period[:10]) >= today - timedelta(days=730)
    except ValueError:
        return True


def _choose(rows: list[tuple]) -> dict[str, dict[str, list[tuple[str, float]]]]:
    """company → key → [(period, value)] on that company's basis (consolidated when it has any consolidated figure
    for the key), newest first (TTM first)."""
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
            basis = "CONSOLIDATED" if "CONSOLIDATED" in bases else next(iter(bases))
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
    pe = latest("sr_pe_ratio")
    out["pe"] = pe if pe is not None and pe > 0 else None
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


def industry_stats(db: Session, stock: Stock, today: date | None = None) -> dict:
    from app.infrastructure.redis.client import cache_get_json, cache_set_json

    key = f"peer_stats:v2:{stock.id}:{(today or date.today()).isoformat()}"
    hit = cache_get_json(key)
    if hit:
        return hit
    level, name, ids = _group(db, stock)
    rows = db.execute(text("select company_id, metric_key, period, statement_type, value, retrieved_at from fa_metric_data_points "
                           "where company_id = any(:ids) and metric_key = any(:k)"), {"ids": ids, "k": KEYS}).all()
    chosen = _choose(rows)
    per = {cid: ratios_for(s, today) for cid, s in chosen.items()}
    bases = {cid: ("CONSOLIDATED" if "CONSOLIDATED" in s.get("_basis", []) else "STANDALONE") for cid, s in chosen.items()}  # type: ignore[operator]
    mine = per.get(stock.id, {})
    lender = is_lender(db, stock)
    out_ratios = []
    for k, label, definition, higher in RATIOS:
        if lender and k not in LENDER_RATIOS:
            continue
        vals = [r[k] for r in per.values() if r.get(k) is not None]
        q = quartiles(vals) if len(vals) >= MIN_PEERS else None
        out_ratios.append({"key": k, "label": label, "definition": definition, "higher_is_better": higher, "value": mine.get(k),
                           "p25": q[0] if q else None, "median": q[1] if q else None, "p75": q[2] if q else None, "n": len(vals),
                           "percentile": percentile(mine.get(k), vals, higher) if len(vals) >= MIN_PEERS else None,
                           "too_few": len(vals) < MIN_PEERS})
    out = {"symbol": stock.id, "lender": lender, "level": level, "group": name, "companies": len(ids), "with_figures": len(per),
           "consolidated": sum(1 for b in bases.values() if b == "CONSOLIDATED"), "ratios": out_ratios,
           "rank": rank(db, stock, ids, chosen),
           "source": "Stored Screener figures for every listed company in the group; each on its own basis, consolidated first"}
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
