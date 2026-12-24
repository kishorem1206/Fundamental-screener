"""Rules that depend on the industry: its own checks with the actual figure, comparable companies, price against peers and lenders."""
from __future__ import annotations

import re

from app.fundamental.ratios import registry as ratios

from .. import render as say
from ..contract import Reading, Row
from .fundamental import add, count, cut, fy, gap, level, plain, rate, times, with_unit

_CONDITION = re.compile(r"^\s*(\w+)\s*(<=|>=|<|>)\s*([+-]?\d+(?:\.\d+)?)\s*$")
NOT_FOR_FINANCIAL = {"debt_to_equity", "net_debt_to_equity", "net_debt_to_ebitda", "interest_coverage", "fcf_to_pat", "ocf_to_ebitda", "receivable_days", "roce"}
_LABELS = {"debt_to_equity": "Debt ÷ equity", "net_debt_to_equity": "Net debt ÷ equity", "net_debt_to_ebitda": "Net debt ÷ operating profit", "interest_coverage": "Interest cover", "fcf_to_pat": "Free cash flow ÷ net profit",
           "ocf_to_ebitda": "Operating cash flow ÷ operating profit", "revenue_cagr_3y": "Yearly growth of revenue over three years", "pat_cagr_3y": "Yearly growth of profit over three years", "roce": "ROCE", "roe": "Return on equity", "roa": "Return on assets",
           "ebitda_margin": "The operating margin", "ebit_margin": "The margin after depreciation", "gross_margin": "The gross margin", "gross_npa": "Bad loans (gross NPA)", "net_npa": "Bad loans after provisions (net NPA)", "credit_cost": "Credit cost",
           "capex_to_revenue": "Capital spending ÷ revenue", "asset_turnover": "Revenue ÷ assets", "receivable_days": "Receivable days", "inventory_days": "Inventory days", "capital_adequacy_ratio": "The capital ratio",
           "casa_ratio": "The share of low-cost deposits (CASA)", "working_capital_days": "Working capital days", "order_book_to_revenue": "Order book ÷ revenue"}
_TIMES = {"debt_to_equity", "net_debt_to_equity", "net_debt_to_ebitda", "interest_coverage", "asset_turnover", "order_book_to_revenue"}
_COUNTS = {"receivable_days": "days", "inventory_days": "days", "working_capital_days": "days", "discom_receivables_days": "days", "unsold_inventory_months": "months"}
_PERCENT = re.compile(r"margin|cagr|ratio|pct|growth|yield|turnover_|^ro[cea]|npa|cost|utili[sz]ation|occupancy|penetration|losses|to_pat|to_ebitda|to_revenue|efficiency|persistency|rate$|factor|plf")


def condition(text: str) -> tuple[str, str, float] | None:
    m = _CONDITION.match(text)
    return (m.group(1), m.group(2), float(m.group(3))) if m else None


def debt_limits(rules: list) -> list[float]:
    """The industry's own limits for debt ÷ equity, lowest first."""
    return sorted(c[2] for x in rules if (c := condition(x.condition)) and c[0] == "debt_to_equity" and c[1] in (">", ">="))


def _shown(name: str, v: float, units: dict[str, str]) -> str:
    unit = units.get(name)
    if unit == "x" or (unit is None and name in _TIMES):
        return f"{times(v)} times"
    if name in _COUNTS:
        return f"{say.grouped(v)} {_COUNTS[name]}"
    if unit in ("%", "pp") or (unit is None and _PERCENT.search(name)):
        return level(v)
    text = say.grouped(v, 0 if float(v).is_integer() or abs(v) >= 100 else 2)
    return text if unit in (None, "count") else f"₹{text}" if unit == "INR" else f"{text} {unit}"


def _small(label: str) -> str:
    """A measure inside a list: "The operating margin" as "operating margin", but "ROCE" as it is."""
    return " ".join(w if any(c.isupper() for c in w[1:]) or w.startswith("(") else w.lower() for w in label.removeprefix("The ").split())


def industry_rules(r: Reading, rules: list, sector: dict, metrics: dict, financial: bool) -> None:
    """`rules`: those of the framework for this company. The stored flag says whether each was met; the figure is looked up again."""
    if not sector or sector.get("sector_name") in (None, "Generic") or not sector.get("sector_matched", True):
        return gap(r, "INDUSTRY_RULES", "set of industry checks", "the app has no rules of its own for this industry", False)
    stored = {f["name"]: f for f in sector.get("red_flags") or []}
    key = sector.get("key_metrics") or []
    units = {m["name"]: m["unit"] for m in key}
    labels = {m["name"]: m["label"] for m in key} | _LABELS
    have = {**metrics, **{m["name"]: m["value"] for m in key if m.get("value") is not None}}
    met, tested, missing, left_out = [], 0, [], 0
    for rule in rules:
        c, flag = condition(rule.condition), stored.get(rule.title)
        if financial and c and c[0] in NOT_FOR_FINANCIAL:
            left_out += 1
            continue
        v = have.get(c[0]) if c else None
        if c is None or not isinstance(v, (int, float)):
            if flag and flag["triggered"]:
                tested += 1
                met.append((rule, None, None))
            else:
                missing.append(labels.get(c[0], c[0].replace("_", " ")) if c else rule.title)
            continue
        tested += 1
        holds = {"<": v < c[2], "<=": v <= c[2], ">": v > c[2], ">=": v >= c[2]}[c[1]]
        if (flag["triggered"] if flag else holds) and holds:
            met.append((rule, c, v))
    r.asked += [f"industry check {i}" for i in range(tested)]
    worst: dict[str, tuple] = {}  # one finding per measure: the more serious limit
    for x in sorted(met, key=lambda x: {"HIGH": 0, "MEDIUM": 1}.get(x[0].severity, 2)):
        worst.setdefault(x[1][0] if x[1] else x[0].title, x)
    for rule, c, v in list(worst.values())[:6]:
        rows = [Row("The app’s note", plain(rule.title), rule.severity.lower() + " severity")]
        weight = "high" if rule.severity == "HIGH" else "medium"
        if c is None:
            add(r, "INDUSTRY_RULES", "NAMED", weight, {"title": plain(rule.title)}, {}, [Row("Severity", rule.severity.lower()), Row("The app’s note", cut(rule.description))], rule.title)
        else:
            add(r, "INDUSTRY_RULES", "UNDER" if c[1].startswith("<") else "OVER", weight, {"measure": labels.get(c[0], c[0].replace("_", " ").capitalize()), "actual": _shown(c[0], v, units), "limit": _shown(c[0], c[2], units)}, {}, rows, c[0])
    if not met and tested:
        add(r, "INDUSTRY_RULES", "NONE", "medium", {"tested": count(tested, "check")})
    if missing:
        names = [_small(m) for m in dict.fromkeys(missing)]
        said = say.listed(names if len(names) <= 5 else [*names[:4], f"{len(names) - 4} more"])
        add(r, "INDUSTRY_RULES", "NOT_TESTED", "low", {"count": str(len(names)), "names": said}, {}, [Row(n[:1].upper() + n[1:], "no figure") for n in names], "untested")
    if left_out:
        gap(r, "INDUSTRY_RULES", "industry’s limit on debt, interest or cash", "it does not fit a lender or insurer", False)


def _ratio(v: float, unit: str) -> str:
    return level(v) if unit == "%" else f"{times(v)} times" if unit == "x" else with_unit(v, unit, 0) if unit else say.grouped(v, 2)


_PLACES = {"lower": "LOWER", "middle": "MIDDLE", "upper": "UPPER"}


def _basis(ratio: str, basis: str | None) -> str:
    """Which accounts are compared. A figure from the company's own filings has no basis of its own."""
    kind = known[ratio].kind if ratio in (known := ratios.ratios()) else "reported"
    basis = "STANDALONE" if kind == "entity" else basis
    return f", {basis.lower()} figures" if basis and kind != "reported" else ""


def peer_position(r: Reading, context: dict, financial: bool, most: int = 4) -> None:
    f = context.get("framework") or {}
    if f.get("type") != "business_model":
        return gap(r, "PEER_POSITION", "comparison with companies of the same business model", "the app has not settled which model this company follows", False)
    r.asked.append("comparable companies")
    rows = [x for x in (*context.get("first_level", []), *context.get("supporting", [])) if x.get("value") is not None and x.get("peers") and not (financial and x["id"] == "debt_to_equity")]
    ready = [x for x in rows if x["peers"].get("median") is not None]
    if not ready:
        n = max((x["peers"]["n"] for x in rows), default=0)
        return add(r, "PEER_POSITION", "TOO_FEW", "medium", {"peers": str(n)})
    for x in ready[:most]:
        p, unit = x["peers"], x.get("unit") or ""
        shown = [Row("This company", _ratio(x["value"], unit), say.month(x["period"]) if re.match(r"\d{4}-\d\d-\d\d", str(x.get("period"))) else ""), Row("Median", _ratio(p["median"], unit), f"{p['n']} companies{_basis(x['id'], context.get('basis'))}")]
        if p.get("p25") is not None:
            shown.append(Row("Middle half", f"{_ratio(p['p25'], unit)} to {_ratio(p['p75'], unit)}"))
        shown.append(Row("How it is worked out", cut(x["formula"], 160)))
        add(r, "PEER_POSITION", _PLACES.get(x.get("position") or "", "MEDIAN_ONLY"), "medium", {"ratio": x["label"], "value": _ratio(x["value"], unit), "median": _ratio(p["median"], unit), "peers": str(p["n"])}, {}, shown, x["id"])


def _compare(value: float, peer: float, cfg: dict) -> str:
    diff = round(100 * (value / peer - 1), 6)
    return "IN_LINE" if abs(diff) < cfg["fa_pe_gap_pct"] else "ABOVE" if diff > 0 else "BELOW"


def valuation_peers(r: Reading, metrics: dict, peers: dict, financial: bool, cfg: dict) -> None:
    r.asked.append("price against earnings")
    n = peers.get("peer_count") or 0
    pb, book = metrics.get("pb_ratio"), (peers.get("sector_medians") or {}).get("pb_ratio")
    if financial and pb and book and n >= cfg["fa_pe_peers"]:
        add(r, "VALUATION_PEERS", _compare(pb, book, cfg) + "_BOOK", "high", {"pe": times(pb), "peer": times(book)}, {}, [Row("Price ÷ book value", times(pb)), Row("Peers’ median", times(book), f"{n} companies")], "book")
    pe, b = metrics.get("pe_ratio"), peers.get("pe_benchmark") or {}
    if pe is None or pe <= 0:
        reason = (metrics.get("pe_note") or "No profit over the last four quarters is stored").rstrip(".")
        return add(r, "VALUATION_PEERS", "NOT_MEANINGFUL", "high", {"reason": reason})
    rows = [Row("P/E", times(pe), "Screener")]
    if b.get("aggregate") and (b.get("n_used") or 0) >= cfg["fa_pe_peers"]:
        rows += [Row("Peers together", times(b["aggregate"]), "their market value ÷ their earnings"), Row("Peers’ median", times(b["median"])), Row("Lowest and highest peer", f"{times(b['low'])} and {times(b['high'])}")]
        return add(r, "VALUATION_PEERS", _compare(pe, b["aggregate"], cfg), "medium" if financial else "high", {"pe": times(pe), "peer": times(b["aggregate"]), "count": str(b["n_used"])}, {}, rows)
    add(r, "VALUATION_PEERS", "FEW_PEERS", "medium", {"pe": times(pe)}, {}, rows)


def pe_history(r: Reading, bands: dict) -> None:
    r.asked.append("P/E against its own past")
    pe = bands.get("pe") or {}
    s, weeks = pe.get("summary"), bands.get("window_weeks") or 156
    past = [x["value"] for x in pe.get("series") or [] if x.get("value")][-weeks:]
    if not s or s.get("value") is None or len(past) < (bands.get("min_prior_weeks") or 104):
        return gap(r, "PE_HISTORY", "P/E against its own past", "fewer than two years of weekly readings with a profit are stored")
    if pe["series"][-1]["week"] != s["week"]:
        return gap(r, "PE_HISTORY", "P/E against its own past", f"the last one is of {say.day(s['week'])}, because the latest year shows no profit", False)
    now = s["value"]
    place = sum(v < now for v in past) / len(past)
    cls = "LOW" if place < 0.25 else "HIGH" if place > 0.75 else "USUAL"
    rows = [Row("Lowest", times(min(past))), Row("Highest", times(max(past))), Row("Readings", f"{len(past)} weeks", f"last one {say.day(s['week'])}")]
    add(r, "PE_HISTORY", cls, "medium", {"pe": times(now), "place": say.pct(place, 0), "years": f"{len(past) / 52:.0f}"}, {}, rows, "history")


def lender_quality(r: Reading, roe: dict | None, sector: dict, metrics: dict, lender: bool) -> None:
    if not lender:
        return
    r.asked.append("figures of a lender")
    stored = {m["name"]: m["value"] for m in sector.get("key_metrics") or [] if m.get("value") is not None}
    roa, gnpa = stored.get("roa", metrics.get("roa")), stored.get("gross_npa")
    rows = [Row(label, rate(stored[k], 2)) for k, label in (("roe", "Return on equity"), ("roa", "Return on assets"), ("nim", "Net interest margin"), ("gross_npa", "Gross NPA"), ("net_npa", "Net NPA"), ("credit_cost", "Credit cost"),
                                                            ("capital_adequacy_ratio", "Capital ratio"), ("casa_ratio", "Low-cost deposits")) if k in stored]
    if roa is not None:
        add(r, "LENDER_QUALITY", "ROA" if gnpa is None else "BOTH", "high", {"roa": ("−" if roa < 0 else "") + rate(roa, 2)} | ({} if gnpa is None else {"gnpa": rate(gnpa, 2)}), {}, rows, "quality")
    else:
        gap(r, "LENDER_QUALITY", "return on assets", "it is not stored")
    if not roe or not roe.get("available"):
        return gap(r, "LENDER_QUALITY", "growth that profit can pay for", "the figures are missing")
    s, start = roe.get("sustainability") or {}, roe["start"]
    own, grew = s.get("self_funded_growth"), s.get("balance_sheet_growth")
    if own is None or grew is None:
        return gap(r, "LENDER_QUALITY", "growth that profit can pay for", "the figures are missing")
    shown = [Row("Return on equity, latest quarter × four", level(start["run_rate_roe"])), Row("Share of profit paid out", rate(start["payout_pct"]) if start.get("payout_pct") is not None else "not stored")]
    shown += [Row(f"Return on equity, {fy(d['fy'])}", level(d["roe"]), f"return on assets {rate(d['roa'], 2)}, assets {d['leverage']:.1f} times equity") for d in (roe.get("dupont") or [])[-1:] if None not in (d.get("roe"), d.get("roa"), d.get("leverage"))]
    add(r, "LENDER_QUALITY", "NEEDS_CAPITAL" if grew > own else "FUNDED", "high", {"self": level(own), "growth": level(grew)}, {}, shown, "growth")
