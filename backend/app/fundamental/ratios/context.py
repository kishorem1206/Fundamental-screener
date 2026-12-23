"""A company's ratios beside comparable companies (roadmap I4). Display only: no score, gate or decision reads this.

Peers share the business model, the accounting basis and the fiscal year end, and come from the same provider.
A median needs 4 peers with a figure, quartiles 10, the 10th and 90th percentiles 20, counted per ratio and without the
company itself. A position (lower, middle or upper third) needs 10 peers and a business model a person approved. Context
ratios and valuation are never given a position. Companies under review get their own figures only."""
from __future__ import annotations

import statistics
from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.fundamental.ratios import classification as cl
from app.fundamental.ratios import frameworks as fw
from app.fundamental.ratios import registry
from app.fundamental.ratios.calculator import CONSOLIDATED, STANDALONE, Series, Value, compute, load
from app.fundamental.ratios.calculator import valuation as value_of

MEDIAN, QUARTILES, TAILS = 4, 10, 20
_REVIEW_RATIOS = ["roce_reported", "opm_reported", "ebit_margin", "ocf_to_operating_profit", "revenue_growth_yoy", "asset_turnover_avg",
                  "roe_avg", "debt_to_equity", "working_capital_days", "receivable_days", "cash_conversion_cycle"]
_REVIEW_INSURER = ["solvency_ratio", "combined_ratio", "claims_ratio", "premium_growth", "roe_avg", "pat_cagr_5y"]
_REVIEW_FINANCIAL = ["roe_avg", "revenue_growth_yoy", "pat_cagr_5y", "equity_to_assets", "debt_to_equity"]      # no margins or working capital


# ── statistics ────────────────────────────────────────────────────────────────
def peer_stats(values: list[float]) -> dict:
    """What `len(values)` comparable peers support, and nothing more."""
    n, out = len(values), {"n": len(values), "median": None, "p25": None, "p75": None, "p10": None, "p90": None}
    if n >= MEDIAN:
        out["median"] = statistics.median(values)
    if n >= QUARTILES:
        out["p25"], _, out["p75"] = statistics.quantiles(values, n=4, method="inclusive")
    if n >= TAILS:
        d = statistics.quantiles(values, n=10, method="inclusive")
        out["p10"], out["p90"] = d[0], d[8]
    return out


def position(value: float, values: list[float]) -> str:
    """Third of the peer group the figure falls in, by rank (ties count half): lower | middle | upper. Not good or bad."""
    share = (sum(v < value for v in values) + 0.5 * sum(v == value for v in values)) / len(values)
    return "lower" if share < 1 / 3 else "upper" if share > 2 / 3 else "middle"


def band_rating(value: float | None, good: dict | None, fair: dict | None) -> str | None:
    if value is None or not (good or fair):
        return None

    def meets(b: dict | None) -> bool:
        return b is not None and (value >= b["value"] if b["op"] == "min" else value <= b["value"])
    return "good" if meets(good) else "fair" if meets(fair) else "outside"


# ── the company's own basis and year ──────────────────────────────────────────
def own_basis(series: dict[str, Series]) -> tuple[str, str] | None:
    """(basis, latest fiscal year): consolidated, unless the standalone statements are for a later year."""
    fy = {b: s.latest_fy() for b, s in series.items()}
    c, a = fy.get(CONSOLIDATED), fy.get(STANDALONE)
    if c and (not a or c >= a):
        return CONSOLIDATED, c
    return (STANDALONE, a) if a else None


# ── figures that are not annual statements ────────────────────────────────────
def _market(db: Session) -> tuple[date | None, dict[str, dict]]:
    """(closing date, {company: {mcap, pe, ...}}): every stock on the same day, so valuations compare like with like."""
    from app.fundamental.framework import price_stats
    from app.fundamental.framework.valuation import universe

    end = price_stats.as_of(db)
    return end, universe(end) if end else {}


def _yields(db: Session, ids: list[str]) -> dict[str, tuple[float, str]]:
    return {cid: (float(v), p) for cid, v, p in db.execute(text(
        "select distinct on (company_id) company_id, value, period from fa_metric_data_points where company_id = any(:ids) "
        "and metric_key = 'sr_dividend_yield' and value is not null and period ~ '^[0-9]{4}-' order by company_id, period desc, retrieved_at desc"),
        {"ids": ids}).all()}


def _reported(db: Session, ids: list[str], ratio_ids: list[str]) -> dict[str, dict[str, tuple[float, str]]]:
    """{company: {ratio: (value, period)}} of figures companies report themselves, impossible ones left out."""
    from app.fundamental.sectors.plausibility import problem
    from app.infrastructure.database import metric_store

    out: dict[str, dict[str, tuple[float, str]]] = {}
    wanted = {registry.get(r).key: r for r in ratio_ids if registry.get(r).kind == "reported"}
    if not wanted:
        return out
    have = db.execute(text("select distinct company_id, metric_key from fa_metric_data_points where company_id = any(:ids) and metric_key = any(:k)"),
                      {"ids": ids, "k": list(wanted)}).all()
    for cid, key in have:
        row = metric_store.get_latest_period_value(db, cid, key)
        name = "order_book_to_revenue" if wanted[key] == "order_book_to_revenue" else key
        if row is not None and row.confidence in {"HIGH", "MEDIUM"} and problem(db, name, row) is None:
            out.setdefault(cid, {})[wanted[key]] = (float(row.value), row.period)
    return out


# ── the answer for one company ────────────────────────────────────────────────
def _describe(rid: str) -> dict:
    r = registry.get(rid)
    return {"id": rid, "label": r.label, "unit": r.unit, "direction": r.direction, "formula": r.formula, "source_class": r.source_class,
            "provider": r.provider}


def _round(x: float | None) -> float | None:
    return None if x is None else round(x, 2)


def build(db: Session, stock_id: str, basic_industry: str | None, classes: dict[str, cl.Classification] | None = None) -> dict:
    c = cl.classify(db, stock_id, basic_industry)
    industry, sector = db.execute(text("select industry, sector from stocks where id = :i"), {"i": stock_id}).first() or (None, None)
    framework = fw.get(c.framework) if c.framework else None
    is_model = framework is not None and framework["type"] == "business_model"
    if framework:
        tiers = {t: framework[t] for t in ("first_level", "supporting")}
    else:
        own_list = _REVIEW_INSURER if industry == "Insurance" else _REVIEW_FINANCIAL if sector == "Financial Services" else _REVIEW_RATIOS
        tiers = {"first_level": [{"ratio": r} for r in own_list], "supporting": []}
    ids = [i["ratio"] for t in tiers.values() for i in t]
    valuation = list(dict.fromkeys(framework["valuation"])) if framework else ["pe", "pb"]

    peers: list[str] = []
    if is_model:
        classes = classes or cl.classify_all(db)
        peers = sorted(s for s, x in classes.items() if x.framework == c.framework and s != stock_id)
    everyone = [stock_id, *peers]
    data = load(db, everyone)
    own = own_basis(data.get(stock_id, {}))
    reported = _reported(db, everyone, ids)
    needs = {registry.get(i).kind == "current" and i for i in [*ids, *valuation]}
    closing, market = _market(db) if needs & {"pe", "pb", "ev_to_ebitda"} else (None, {})
    yields = _yields(db, [stock_id]) if "dividend_yield" in needs else {}

    def comparable(basis: str, fy: str) -> list[str]:
        return [p for p in peers if (s := data.get(p, {}).get(basis)) is not None and s.at("pnl_sales", fy) is not None]

    basis, fy, group, switched = None, None, [], False
    if own:
        basis, fy = own
        group = comparable(basis, fy)
        other = STANDALONE if basis == CONSOLIDATED else CONSOLIDATED
        s = data[stock_id].get(other)
        if is_model and len(group) < MEDIAN and s is not None and s.at("pnl_sales", fy) is not None and len(comparable(other, fy)) >= MEDIAN:
            basis, group, switched = other, comparable(other, fy), True      # the company and its peers move together

    def row(item: dict) -> dict:
        rid = item["ratio"]
        r = registry.get(rid)
        out = _describe(rid) | {"value": None, "reason": None, "period": fy, "peers": None, "position": None, "note": item.get("note")}
        values: list[float] = []
        if r.kind == "missing":
            out["reason"] = r.why
        elif r.kind == "reported":
            if (own_value := reported.get(stock_id, {}).get(rid)) is None:
                out["reason"] = "Not reported, or not read from the company's filings yet"
            else:
                out["value"], out["period"] = own_value
                values = [v[0] for p in peers if (v := reported.get(p, {}).get(rid)) and v[1] == own_value[1]]
        elif r.kind == "current":
            _fill_current(out, rid, values)
        elif own is None:
            out["reason"] = "No annual statements are stored"
        elif r.kind == "entity":      # a regulatory figure of the company itself: standalone for everyone
            mine = data[stock_id].get(STANDALONE)
            v = compute(rid, mine, fy) if mine else Value(None, "No standalone filing is stored")
            out["value"], out["reason"] = v.value, v.reason
            values = [x.value for p in peers if (s := data.get(p, {}).get(STANDALONE)) and (x := compute(rid, s, fy)).value is not None]
        else:
            v = compute(rid, data[stock_id][basis], fy)
            out["value"], out["reason"] = v.value, v.reason
            values = [x.value for p in group if (x := compute(rid, data[p][basis], fy)).value is not None]
        if is_model and out["value"] is not None:
            out["peers"] = {k: _round(v) if k != "n" else v for k, v in peer_stats(values).items()}
            if c.status == cl.CURATED and r.direction != "context" and len(values) >= QUARTILES:
                out["position"] = position(out["value"], values)
        if not is_model and (item.get("good") or item.get("fair")):
            out |= {"good": item.get("good"), "fair": item.get("fair"), "band": band_rating(out["value"], item.get("good"), item.get("fair"))}
        out["value"] = _round(out["value"])
        return out

    def _fill_current(out: dict, rid: str, values: list[float]) -> None:
        if rid == "dividend_yield":      # read company by company on different days: shown, not compared
            if stock_id in yields:
                out["value"], out["period"] = yields[stock_id]
            else:
                out["reason"] = "No recent figure from Screener"
            return
        if own is None:
            out["reason"] = "No annual statements are stored"
            return
        v = value_of(rid, data[stock_id][basis], fy, market.get(stock_id))
        out["value"], out["reason"], out["period"] = v.value, v.reason, closing.isoformat() if closing else None
        values += [x.value for p in group if (x := value_of(rid, data[p][basis], fy, market.get(p))).value is not None]

    names = {i: n for i, n in db.execute(text("select id, company_name from stocks where id = any(:ids)"), {"ids": group}).all()} if group else {}
    approved = sum(1 for p in group if classes and classes[p].status == cl.CURATED) if group else 0
    return {
        "stock_id": stock_id, "classification": c.dict(),
        "framework": {k: framework[k] for k in ("id", "type", "name", "economics", "misleading")} if framework else None,
        "secondary": fw.models().get(c.secondary) if c.secondary else None,
        "candidates": [{"id": m, "name": fw.models()[m]} for m in c.candidates],
        "turnover": cl.turnover_split(db, [stock_id]).get(stock_id, []),
        "basis": basis, "basis_switched": switched, "fiscal_year": fy, "ranked": is_model and c.status == cl.CURATED,
        "first_level": [row(i) for i in tiers["first_level"]], "supporting": [row(i) for i in tiers["supporting"]],
        "valuation": [row({"ratio": v}) for v in valuation],
        "peers": {"count": len(group), "same_model": len(peers), "approved": approved,
                  "names": sorted(({"id": p, "name": names.get(p, p)} for p in group), key=lambda x: x["name"])},
        "rules": {"median": MEDIAN, "quartiles": QUARTILES, "tails": TAILS},
        "versions": {"ratios": registry.version(), "frameworks": fw.version()}, "source": fw.source(),
    }


def cached(db: Session, stock_id: str, basic_industry: str | None) -> dict:
    """`build`, kept for the day; a changed classification or definition gives a new key."""
    from app.infrastructure.redis.client import cache_get_json, cache_set_json

    stamp = db.execute(text("select coalesce(max(id), 0) from company_business_model_audit")).scalar()
    key = f"ratio_context:{registry.version()}:{fw.version()}:{stamp}:{date.today().isoformat()}:{stock_id}"
    hit = cache_get_json(key)
    if hit:
        return hit
    out = build(db, stock_id, basic_industry)
    cache_set_json(key, out, 24 * 3600)
    return out


def catalogue() -> dict:
    """The reference page: every framework with its ratios spelled out. No company names."""
    def items(f: dict, tier: str) -> list[dict]:
        return [_describe(i["ratio"]) | {"kind": registry.get(i["ratio"]).kind, "why": registry.get(i["ratio"]).why, "note": i.get("note"),
                                         "good": i.get("good"), "fair": i.get("fair")} for i in f[tier]]
    return {"source": fw.source(), "versions": {"ratios": registry.version(), "frameworks": fw.version()},
            "frameworks": [{k: f[k] for k in ("id", "type", "name", "economics", "misleading")} |
                           {"first_level": items(f, "first_level"), "supporting": items(f, "supporting"),
                            "valuation": [_describe(v) for v in dict.fromkeys(f["valuation"])]} for f in fw.all_frameworks()]}
