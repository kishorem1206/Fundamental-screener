"""Rules for a company's figures: growth, margins, returns, cash, debt, quarters, score, risks, owners and what was said. Pure functions over
the same dictionaries the Full analysis tabs draw. A figure that is missing is a gap, never a good sign."""
from __future__ import annotations

import re

from app.fundamental.calculations.money import crore, grouped

from .. import render as say
from ..contract import Finding, Gap, Reading, Row
from ..registry import RULES
from ..registry_fa import PART

LENDER = "for a lender or insurer it does not mean what it means elsewhere"


def add(r: Reading, key: str, cls: str, weight: str, values: dict | None = None, words: dict | None = None, rows: list[Row] | None = None, about: str = "") -> None:
    rule = RULES[f"FA_{key}_001"]
    r.findings.append(Finding(rule.id, cls, PART[key][0], weight, rule.grade, values or {}, words or {}, rows or [], about=about))


def gap(r: Reading, key: str, part: str, reason: str, missing: bool = True) -> None:
    r.gaps.append(Gap(f"FA_{key}_001", part, reason, missing))


def rate(v: float, d: int = 1) -> str:
    """A figure already in %, without its sign."""
    return say.pct(v / 100, d)


def signed_rate(v: float) -> str:
    return say.signed_pct(v / 100)


def level(v: float) -> str:
    """A margin or return, which can be negative."""
    return (say.MINUS if v < 0 and rate(v) != "0.0%" else "") + rate(v)


def times(v: float) -> str:
    return grouped(v, 2 if abs(v) < 10 else 1)


def fy(period: str) -> str:
    return period if period.startswith("FY") else f"FY{period[:4]}"


def year_words(n: int) -> str:
    return "one year" if n == 1 else f"{n} years"


def count(n: int, thing: str) -> str:
    return f"{n:g} {thing}" + ("" if n == 1 else "s")


def known(series: dict | None) -> list[tuple[str, float]]:
    """Years with a figure, oldest first."""
    return sorted((fy(k), v) for k, v in (series or {}).items() if v is not None and k != "TTM")


def cut(text: str, most: int = 260) -> str:
    """Whole sentences where they fit; a full stop at the end is left to the template."""
    text = plain(" ".join(text.split()))
    if len(text) > most:
        head = text[:most]
        text = head[:head.rfind(". ") + 1] if ". " in head[30:] else head[:head.rfind(" ")].rstrip(",;:") + " …"
    return text.rstrip(".")


def sentence(text: str, most: int = 260) -> str:
    text = cut(text, most)
    return text if text.endswith("…") or not text else text + "."


_PLAIN = ((r"\bCFO\b", "operating cash flow"), (r"\bFCF\b", "free cash flow"), (r"\bPAT\b", "net profit"), (r"\bPBT\b", "profit before tax"), (r"\bD/E\b", "debt to equity"), (r"\bQoQ\b", "quarter-on-quarter"),
          (r"(\d) pp\b", r"\1 points"), (r"\bCAGR\b", "yearly growth"), (r"(\d)x\b", r"\1 times"))


def plain(text: str) -> str:
    """The app's stored sentences without their abbreviations."""
    for short, long in _PLAIN:
        text = re.sub(short, long, text)
    text = re.sub(r"\b\d{4}-\d\d-\d\d\b", lambda m: say.day(m.group()), text)
    return text[:1].upper() + text[1:]


# ── growth, margins, returns ──────────────────────────────────────────────────

def own_rate(years: list[tuple[str, float]]) -> tuple[float | None, int]:
    """A yearly rate from up to four years that follow each other without a gap, and the years it covers."""
    window = years[-4:]
    span = len(window) - 1
    if span < 1 or int(window[-1][0][2:]) - int(window[0][0][2:]) != span or window[0][1] <= 0 or window[-1][1] <= 0:
        return None, span
    return 100 * ((window[-1][1] / window[0][1]) ** (1 / span) - 1), span


def revenue_growth(r: Reading, revenue: dict, theirs: float | None, lender: bool, cfg: dict, stored: dict | None = None, page_rate: float | None = None) -> None:
    """`revenue` in crore. `theirs` is Screener's own three-year rate; without it the rate is worked out from the years.
    `stored` and `page_rate` are what the page draws from the stored analysis: named in the evidence where they differ."""
    r.asked.append("revenue growth")
    years, income = known(revenue), "Income" if lender else "Revenue"
    if len(years) < 2:
        return gap(r, "REVENUE_GROWTH", "revenue growth", "fewer than two years are stored")
    if int(years[-1][0][2:]) - int(years[-2][0][2:]) != 1:
        return gap(r, "REVENUE_GROWTH", "revenue growth", "the year before the last is not stored")
    if years[-2][1] <= 0:
        return gap(r, "REVENUE_GROWTH", "revenue growth", "the year before had no revenue to compare with")
    latest = 100 * (years[-1][1] / years[-2][1] - 1)
    rows = [Row(name, crore(v)) for name, v in years[-4:]]
    yearly, span = (theirs, 3) if theirs is not None else own_rate(years)
    if yearly is None:
        return gap(r, "REVENUE_GROWTH", "revenue growth", "there is no yearly rate, because a year is missing or was negative")
    page = {fy(k): v for k, v in (stored or {}).items()}.get(years[-1][0])
    if page and abs(page / years[-1][1] - 1) > 0.02:
        rows.append(Row(f"{years[-1][0]} on this page", crore(page), "Yahoo Finance counts it differently" if lender else "from Yahoo Finance"))
    if span == 1:
        return add(r, "REVENUE_GROWTH", "ONE_YEAR", "medium", {"latest": signed_rate(latest)}, {"income": income}, rows)
    rows.append(Row("Yearly rate", signed_rate(yearly), f"over {span} years, {'Screener’s' if theirs is not None else 'the app’s'} own figure"))
    if page_rate is not None and abs(page_rate - yearly) > 1:
        rows.append(Row("The rate on this page", signed_rate(page_rate), "stored with the analysis; it does not follow from these years"))
    gone = round(latest - yearly, 6)
    cls = ("SHRINKING" if latest < 0 else "GREW_LAST") if yearly < 0 else "FELL_LAST" if latest < 0 else "FASTER" if gone >= cfg["fa_growth_gap"] else "SLOWER" if gone <= -cfg["fa_growth_gap"] else "STEADY"
    add(r, "REVENUE_GROWTH", cls, "high", {"rate": rate(yearly), "latest": rate(latest), "span": year_words(span)}, {"income": income}, rows)


def profit_vs_revenue(r: Reading, revenue: dict, profit: dict, theirs: tuple[float | None, float | None], lender: bool, cfg: dict) -> None:
    """Both rates from one source: Screener's own when it prints both, otherwise the same years of its statements."""
    r.asked.append("profit growth")
    (sales, span), (gain, other) = own_rate(known(revenue)), own_rate(known(profit))
    if None not in theirs:
        (sales, gain), span = theirs, 3
    elif sales is None or gain is None or span != other:
        return gap(r, "PROFIT_VS_REVENUE", "profit growth beside revenue growth", "a loss or a missing year leaves no yearly rate")
    diff = round(gain - sales, 6)
    cls = "SAME" if abs(diff) < cfg["fa_profit_gap"] else "FASTER" if diff > 0 else "SLOWER"
    income = "income" if lender else "revenue"
    add(r, "PROFIT_VS_REVENUE", cls, "medium", {"profit": signed_rate(gain), "revenue": signed_rate(sales), "span": year_words(span)}, {"income": income},
        [Row("Net profit, a year", signed_rate(gain)), Row(f"{income.capitalize()}, a year", signed_rate(sales)), Row("Difference", f"{say.signed(diff, 1)} points")])


def margins(r: Reading, m: dict) -> None:
    r.asked.append("margins")
    before = len(r.findings)
    for name, cls, window, about in (("The operating margin", m.get("ebitda_margin_direction"), m.get("ebitda_margin_window"), "operating"), ("The net margin", m.get("margin_direction"), m.get("margin_window"), "net")):
        if not window or cls in (None, "INSUFFICIENT_DATA"):
            continue
        a, b = level(window["from_value"]), level(window["to_value"])
        rows = [Row(fy(window["from"]), a), Row(fy(window["to"]), b), Row("Change", f"{say.signed(window['to_value'] - window['from_value'], 1)} points")]
        add(r, "MARGIN_DIRECTION", cls, "high" if about == "operating" else "medium", {"from_value": a, "to_value": b, "from_year": fy(window["from"]), "to_year": fy(window["to"])}, {"margin": name}, rows, about)
    if len(r.findings) == before:
        gap(r, "MARGIN_DIRECTION", "direction of margins", "fewer than two years are stored")


def returns(r: Reading, roce: float | None, by_year: dict, lender: bool, cfg: dict) -> None:
    if lender:
        return gap(r, "RETURNS", "return on capital employed", LENDER, False)
    r.asked.append("return on capital")
    years = known(by_year)[-5:]
    if len(years) < 4:
        return gap(r, "RETURNS", "return on capital against its average", "fewer than four years are stored")
    now = roce if roce is not None else years[-1][1]
    average = sum(v for _, v in years) / len(years)
    diff = round(now - average, 6)
    cls = "NEAR" if abs(diff) < min(cfg["fa_roce_gap"], cfg["fa_roce_gap_pct"] / 100 * abs(average)) else "ABOVE" if diff > 0 else "BELOW"
    add(r, "RETURNS", cls, "high", {"roce": level(now), "average": level(average), "years": str(len(years))}, {}, [Row(y, level(v)) for y, v in years] + [Row("Source", "Screener")])


# ── cash ──────────────────────────────────────────────────────────────────────

def cash_conversion(r: Reading, cf: dict, financial: bool) -> None:
    if financial:
        return gap(r, "CASH_CONVERSION", "share of profit turned into cash", "a lender’s or insurer’s cash flow is its business passing through", False)
    r.asked.append("cash from profit")
    latest, long = (cf.get("conversion") or {}).get("latest") or {}, (cf.get("conversion") or {}).get("cumulative_3y") or {}
    profit = ((cf.get("reconciliation") or {}).get("cfo_bridge") or {}).get("operating_profit")
    share = latest.get("ratio_pct")
    if share is None or (profit is not None and profit <= 0):
        return gap(r, "CASH_CONVERSION", "share of profit turned into cash", "there was no profit to compare the cash with" if profit is not None and profit <= 0 else "the cash-flow statement is not stored")
    cls = "WEAK" if share < 50 else "ADEQUATE" if share < 90 else "STRONG"
    values = {"share": level(share), "year": fy(cf["period"])} | ({"limit": "50%"} if cls == "WEAK" else {})
    rows = [Row("Cash flow ÷ profit before working-capital changes", level(share), fy(cf["period"]))]
    if (cf["conversion"].get("prior_ratio_pct")) is not None:
        rows.append(Row("The year before", level(cf["conversion"]["prior_ratio_pct"])))
    summed, n = long.get("cumulative_cfo_to_pat_pct"), long.get("periods_used") or 0
    if summed is not None and n >= 2 and (long.get("cumulative_pat") or 0) > 0:
        rows += [Row(f"Cash flow, {n} years together", crore(long["cumulative_cfo"])), Row(f"Net profit, {n} years together", crore(long["cumulative_pat"]))]
        return add(r, "CASH_CONVERSION", cls, "high", values | {"span": year_words(n), "long": f"{summed / 100:.1f} times" if summed >= 200 else f"{level(summed)} of"}, {}, rows)
    add(r, "CASH_CONVERSION", cls + "_ONLY", "high", values, {}, rows)


def free_cash(r: Reading, cf: dict, financial: bool) -> None:
    if financial:
        return gap(r, "FCF_PATTERN", "free cash flow over the years", LENDER, False)
    r.asked.append("free cash flow")
    q = (cf.get("free_cash_flow") or {}).get("quality") or {}
    n, up = q.get("periods_available") or 0, q.get("positive_periods")
    if n < 2 or up is None:
        return gap(r, "FCF_PATTERN", "free cash flow over the years", "fewer than two years are stored")
    spent = ((cf.get("investing") or {}).get("breakdown") or {}).get("fixed_assets_purchased")
    earned = ((cf.get("reconciliation") or {}).get("cash_bridge") or {}).get("cfo")
    rows = [Row("Years with free cash flow", f"{up} of {n}")]
    if spent:
        rows.append(Row(f"Capital spending, {fy(cf['period'])}", crore(abs(spent)), f"{rate(100 * abs(spent) / earned, 0)} of operating cash flow" if earned and earned > 0 else ""))
    add(r, "FCF_PATTERN", "ALL" if up == n else "NONE" if up == 0 else "SOME", "medium", {"years": str(n)} | ({"positive": str(up)} if 0 < up < n else {}), {}, rows)


# Already told by the rules on conversion and free cash flow.
_TOLD = {"LOW_CFO_CONVERSION", "FCF_NEGATIVE_MULTIPLE_PERIODS"}
_CASH_NAMES = {"LOW_CFO_CONVERSION": "cash against profit", "UNALLOCATED_CAPITAL_DRAG": "unexplained investing items", "CFO_NEGATIVE_MULTIPLE_PERIODS": "years of negative cash flow", "FCF_NEGATIVE_MULTIPLE_PERIODS": "years of negative free cash flow",
               "CASH_RECONCILIATION_MISMATCH": "whether the cash balances add up"}
_ORDER = {"RED": 0, "AMBER": 1, "WATCH": 2}


def cash_patterns(r: Reading, cf: dict, financial: bool) -> None:
    if financial:
        return gap(r, "CASH_PATTERNS", "app’s set of cash checks", "it is made for industrial companies", False)
    flags = sorted(cf.get("risk_flags") or [], key=lambda f: _ORDER.get(f["severity"], 3))
    found = [f for f in flags if f["status"] == "TRIGGERED" and f["evidence"] and f["flag_id"] not in _TOLD]
    found += [p for p in cf.get("forensic_patterns") or [] if p["status"] in ("TRIGGERED", "OBSERVED") and p["evidence"]]
    untested = [_CASH_NAMES[f["flag_id"]] for f in flags if f["confidence"] == "UNAVAILABLE"]
    r.asked += [f"cash check: {_CASH_NAMES[f['flag_id']]}" for f in flags]
    for name in untested:
        gap(r, "CASH_PATTERNS", f"cash check: {name}", "the figures are missing")
    for f in found[:4]:
        rows = [Row("Also", plain(e)) for e in f["evidence"][1:]] + ([Row("The app’s limit", f"{f['threshold']:g}%")] if isinstance(f.get("threshold"), (int, float)) else [])
        add(r, "CASH_PATTERNS", "FOUND", "medium", {"evidence": cut(f["evidence"][0])}, {}, rows, f.get("flag_id") or f.get("pattern_id"))
    if not found:
        told = any(f["status"] == "TRIGGERED" for f in flags)
        if not told and flags:
            add(r, "CASH_PATTERNS", "NONE", "low", {}, {}, [Row(_CASH_NAMES[f["flag_id"]].capitalize(), "not checked" if f["confidence"] == "UNAVAILABLE" else "not met") for f in flags])


# ── debt ──────────────────────────────────────────────────────────────────────

GENERAL_LIMITS = (0.75, 3.0)


def leverage(r: Reading, bs: dict, limits: list[float], arm: str | None, financial: bool) -> None:
    """`limits`: the industry's own for debt ÷ equity, lowest first; empty when it has none."""
    if financial:
        return gap(r, "LEVERAGE", "debt against equity", "borrowings and deposits are what a lender or insurer works with", False)
    r.asked.append("debt")
    d, owed = bs.get("derived_metrics") or {}, (bs.get("liabilities") or {}).get("borrowings")
    ratio, equity = d.get("debt_to_equity"), d.get("total_equity")
    if not bs.get("period") or (ratio is None and not (equity is not None and equity <= 0)):
        return gap(r, "LEVERAGE", "debt against equity", "no balance sheet is stored")
    day = say.day(bs["period"])
    rows = [Row("Borrowings", crore(owed)), Row("Equity", crore(equity))] if owed is not None and equity is not None else []
    if d.get("net_debt") is not None:
        rows.append(Row("Net debt" if d["net_debt"] >= 0 else "Cash beyond borrowings", crore(abs(d["net_debt"]))))
    trend = (bs.get("historical_trends") or {}).get("borrowings") or {}
    rows += [Row(f"Borrowings over {words}", signed_rate(t["pct_change"]), "between year-ends") for key, words in (("1Y", "one year"), ("3Y", "three years")) if (t := trend.get(key)) and t.get("pct_change") is not None]
    if equity is not None and equity <= 0:
        return add(r, "LEVERAGE", "NEGATIVE_EQUITY", "high", {"date": day}, {}, rows)
    own = bool(limits)
    low, high = (limits[0], max(limits[-1], GENERAL_LIMITS[1])) if own else GENERAL_LIMITS
    values, words = {"ratio": times(ratio), "date": day}, {"whose": "this industry’s" if own else "the app’s general"}
    if owed == 0:
        add(r, "LEVERAGE", "NO_DEBT", "high", {"date": day}, {}, rows)
    elif d.get("net_cash_position"):
        add(r, "LEVERAGE", "NET_CASH", "high", values, {}, rows)
    else:
        cls = "FAR_ABOVE" if ratio > high else "ABOVE" if ratio > low else "WITHIN"
        if cls == "WITHIN" and own and ratio > GENERAL_LIMITS[0]:
            add(r, "LEVERAGE", "WITHIN_ITS_OWN", "high", values | {"limit": f"{low:g}", "general": f"{GENERAL_LIMITS[0]:g}"}, {}, rows)
        else:
            if cls == "FAR_ABOVE" and own and limits[-1] < high:  # the industry has no limit this high, so the general one is named
                words = {"whose": "the app’s general"}
                rows.append(Row("This industry’s limit", f"{limits[-1]:g}"))
            add(r, "LEVERAGE", cls, "high", values | {"limit": f"{high if cls == 'FAR_ABOVE' else low:g}"}, words, rows)
        if cls != "WITHIN" and arm:
            add(r, "LEVERAGE", "FINANCE_ARM", "medium", {"arm": arm}, {}, [], "arm")


def interest_cover(r: Reading, cover: float | None, owed: float | None, financial: bool, year: str = "") -> None:
    if financial:
        return gap(r, "INTEREST_COVER", "interest cover", "interest is a lender’s or insurer’s cost of doing business", False)
    if cover is None:
        if owed == 0:
            return gap(r, "INTEREST_COVER", "interest cover", "the company has no borrowings", False)
        r.asked.append("interest cover")
        return gap(r, "INTEREST_COVER", "interest cover", "no interest is stored")
    r.asked.append("interest cover")
    rows = [Row("(Profit before tax + interest) ÷ interest", times(cover), year)]
    if cover < 0:
        return add(r, "INTEREST_COVER", "LOSS", "high", {}, {}, rows)
    cls = "UNDER_ONE" if cover < 1 else "UNDER_TWO" if cover < 2 else "COVERED"
    add(r, "INTEREST_COVER", cls, "high" if cover < 2 else "medium", {"cover": times(cover)} | ({"limit": "2 times"} if cls == "UNDER_TWO" else {}), {}, rows)


def working_capital(r: Reading, bs: dict, financial: bool, cfg: dict) -> None:
    if financial:
        return gap(r, "WORKING_CAPITAL", "cash cycle", "a lender or insurer has none", False)
    r.asked.append("cash cycle")
    w = bs.get("working_capital") or {}
    cycle = dict(known(w.get("ccc_series")))
    if len(cycle) < 2:
        return gap(r, "WORKING_CAPITAL", "cash cycle", "fewer than two years are stored")
    to = max(cycle)
    before = f"FY{int(to[2:]) - 1}"
    if before not in cycle:
        return gap(r, "WORKING_CAPITAL", "cash cycle", f"the year before {to} is missing")
    a, b = cycle[before], cycle[to]
    parts = []
    for name, key, sign in (("Receivable", "dso_series", 1), ("Inventory", "dio_series", 1), ("Payable", "dpo_series", -1)):
        s = dict(known(w.get(key)))
        if before in s and to in s:
            parts.append((sign * (s[to] - s[before]), name, s[before], s[to]))
    if parts and abs(sum(p[0] for p in parts) - (b - a)) > 3:  # the three items do not make up the change, so they come from two sources
        parts = []
    rows = [Row("Cash cycle", f"{say.grouped(a)} to {say.grouped(b)} days")] + [Row(f"{n} days", f"{say.grouped(x)} to {say.grouped(y)}") for _, n, x, y in parts]
    stock = next((p[3] for p in parts if p[1] == "Inventory"), None)
    if stock is not None and abs(sum(p[3] if p[1] != "Payable" else -p[3] for p in parts) - stock - b) <= 1 < stock:
        rows.append(Row("Left out of the cycle", "inventory", "Screener counts none for this company"))
    values = {"from_days": say.grouped(a), "to_days": say.grouped(b), "from_year": before, "to_year": to}
    longer = b > a
    if abs(b - a) < max(cfg["fa_cycle_pct"] / 100 * abs(a), cfg["fa_cycle_days"]) or not parts:
        if abs(b - a) >= max(cfg["fa_cycle_pct"] / 100 * abs(a), cfg["fa_cycle_days"]):
            return gap(r, "WORKING_CAPITAL", "cash cycle", "its parts for the two years come from different sources")
        return add(r, "WORKING_CAPITAL", "SAME", "low", values, {}, rows)
    top = (max if longer else min)(parts, key=lambda p: p[0])
    add(r, "WORKING_CAPITAL", "LONGER" if longer else "SHORTER", "medium", values, {"item": top[1]}, rows)


_BALANCE_NAMES = {"ACCOUNTING_IMBALANCE": "whether assets equal liabilities", "HIGH_LEVERAGE": "debt against equity", "HIGH_LEVERAGE_INVESTIGATION": "very high debt", "LOW_CASH_EARNINGS_CONVERSION": "three years of cash against profit",
                  "WORKING_CAPITAL_DRAG": "receivables and inventory growing faster than revenue", "EXTERNAL_FUNDING_DEPENDENCE": "new shares while cash flow is weak", "RELATED_PARTY_EXPOSURE": "loans to related parties",
                  "CONTINGENT_LIABILITY_RISK": "contingent liabilities", "UNPRODUCTIVE_CAPEX_INVESTIGATION": "new assets while cash flow is negative", "WORKING_CAPITAL_STRESS": "a longer cash cycle with less cash",
                  "LIQUIDITY_PRESSURE": "short-term cash", "MATURITY_LIQUIDITY_RISK": "debt due within a year"}
NEVER_SPEAK = {"WORKING_CAPITAL_DRAG", "LIQUIDITY_PRESSURE", "RELATED_PARTY_EXPOSURE", "CONTINGENT_LIABILITY_RISK", "MATURITY_LIQUIDITY_RISK"}


def balance_flags(r: Reading, bs: dict, financial: bool) -> None:
    flags = bs.get("risk_flags") or []
    if not flags:
        r.asked.append("balance-sheet checks")
        return gap(r, "BALANCE_FLAGS", "app’s balance-sheet checks", "no balance sheet is stored")
    out = {f["flag_id"] for f in flags if f["status"] == "SOURCE_REQUIRED" or f["confidence"] == "UNAVAILABLE" or f["flag_id"] in NEVER_SPEAK and f["status"] != "TRIGGERED"}
    found = [f for f in flags if f["status"] == "TRIGGERED" and f["evidence"]]
    for f in sorted(found, key=lambda f: _ORDER.get(f["severity"], 3)):
        if not f["flag_id"].startswith("HIGH_LEVERAGE"):  # told by the rule on debt, with the industry's own limit
            add(r, "BALANCE_FLAGS", "FOUND", "medium", {"evidence": cut(f["evidence"][0])}, {}, [Row("Also", plain(e)) for e in f["evidence"][1:]], f["flag_id"])
    rows = [Row(_BALANCE_NAMES.get(f["flag_id"], f["metric"]).capitalize(), "not checked" if f["flag_id"] in out else "met" if f in found else "not met") for f in flags]
    if financial and len(flags) == 1:
        return add(r, "BALANCE_FLAGS", "ONE_TEST", "low", {}, {}, rows) if not found else None
    if not found:
        add(r, "BALANCE_FLAGS", "NONE", "medium", {"tested": count(len(flags) - len(out), "check")}, {}, rows)
    elif all(f["flag_id"].startswith("HIGH_LEVERAGE") for f in found):
        add(r, "BALANCE_FLAGS", "ONLY_DEBT", "medium", {"tested": count(sum(not f["flag_id"].startswith("HIGH_LEVERAGE") for f in flags) - len(out), "check")}, {}, rows)
    if out:
        add(r, "BALANCE_FLAGS", "NOT_TESTED", "low", {"names": say.listed([_BALANCE_NAMES[f["flag_id"]] for f in flags if f["flag_id"] in out])}, {}, rows, "untested")


# ── the quarter ───────────────────────────────────────────────────────────────

def _way(change: float) -> str:
    return "SAME" if rate(change) == "0.0%" or abs(change) < 0.05 else "UP" if change > 0 else "DOWN"


def quarter(r: Reading, q: dict, cfg: dict) -> None:
    r.asked.append("the latest quarter")
    s, end = q.get("series") or {}, q.get("period")
    sales, profit = s.get("sales") or {}, s.get("net_profit") or {}
    old = f"{int(end[:4]) - 1}{end[4:]}" if end else ""
    if not end or end not in sales or not sales.get(old) or sales[old] <= 0:
        return gap(r, "QUARTER", "latest quarter against a year ago", "the same quarter a year earlier is not stored")
    income = "income" if q.get("financial_company") else "sales"
    now, then = profit.get(end), profit.get(old)
    change = 100 * (sales[end] / sales[old] - 1)
    a, values = _way(change), {"quarter": say.day(end)}
    if a != "SAME":
        values["sales"] = rate(change)
    rows = [Row(income.capitalize(), crore(sales[end]), f"{crore(sales[old])} a year earlier")]
    if now is not None and then is not None:
        rows.append(Row("Net profit", crore(now), f"{crore(then)} a year earlier"))
        if now <= 0 or then <= 0:
            add(r, "QUARTER", f"SALES_{a}_PROFIT_LOSS", "high", values | {"now": crore(now), "then": crore(then)}, {"income": income}, rows)
        else:
            b = _way(100 * (now / then - 1))
            add(r, "QUARTER", f"SALES_{a}_PROFIT_{b}", "high", values | ({"profit": rate(100 * (now / then - 1))} if b != "SAME" else {}), {"income": income}, rows)
    else:
        gap(r, "QUARTER", "latest quarter against a year ago", "its net profit is not stored")
    m = s.get("opm") or {}
    if m.get(end) is not None and m.get(old) is not None:
        d = m[end] - m[old]
        cls = "MARGIN_SAME" if abs(d) < cfg["fa_margin_same"] else "MARGIN_UP" if d > 0 else "MARGIN_DOWN"
        add(r, "QUARTER", cls, "medium", {"now": level(m[end]), "then": level(m[old])}, {}, [Row("Operating margin", level(m[end]), f"{level(m[old])} a year earlier")], "operating")
    eight = sorted(set(sales) & set(profit))[-8:]
    if len(eight) == 8 and _in_a_row(eight):
        new, before = (sum(sales[p] for p in eight[i:i + 4]) for i in (4, 0))
        earned, earned_before = (sum(profit[p] for p in eight[i:i + 4]) for i in (4, 0))
        if before > 0 and earned > 0 and earned_before > 0:
            move, gain = 100 * (new / before - 1), 100 * (earned / earned_before - 1)
            add(r, "QUARTER", "FOUR", "medium", {"sales": signed_rate(move), "profit": signed_rate(gain)}, {"income": income},
                [Row(income.capitalize(), crore(new), f"{crore(before)} in the four before"), Row("Net profit", crore(earned), f"{crore(earned_before)} in the four before")], "four")


def _in_a_row(ends: list[str]) -> bool:
    months = [int(e[:4]) * 12 + int(e[5:7]) for e in ends]
    return all(b - a == 3 for a, b in zip(months, months[1:]))


def quarter_flags(r: Reading, q: dict) -> None:
    end, flags = q.get("period"), q.get("flags") or []
    if not end:
        return
    r.asked.append("quarterly checks")
    now, earlier = [f for f in flags if f["period"] == end], [f for f in flags if f["period"] != end]
    for f in now:
        add(r, "QUARTER_FLAGS", "FOUND", "medium", {"evidence": cut(f["detail"])}, {}, [Row("Quarter to", say.day(end))], f["flag"])
    if not now:
        add(r, "QUARTER_FLAGS", "NONE", "low", {"quarter": say.day(end)})
    if earlier:
        add(r, "QUARTER_FLAGS", "EARLIER", "low", {"count": str(len(earlier))}, {}, [Row(say.day(f["period"]), cut(f["detail"])) for f in earlier[:6]], "earlier")


def earnings_mix(r: Reading, pl: dict, financial: bool) -> None:
    r.asked.append("where profit comes from")
    year = pl.get("period")
    row = (pl.get("cascade") or {}).get(year) or {}
    before_tax, other = row.get("pbt"), row.get("other_income")
    if financial:
        r.asked.pop()
        gap(r, "EARNINGS_MIX", "share of other income", "for a lender or insurer it is part of the business", False)
    elif before_tax is None or other is None or before_tax <= 0:
        gap(r, "EARNINGS_MIX", "share of other income", "there was no profit before tax" if before_tax is not None and before_tax <= 0 else "the figures are missing", not (before_tax is not None and before_tax <= 0))
    elif other >= 0:
        share = 100 * other / before_tax
        rows = [Row("Other income", crore(other)), Row("Profit before tax", crore(before_tax))]
        values = {"share": rate(share), "year": fy(year)}
        add(r, "EARNINGS_MIX", "LEANS" if share >= 25 else "MOSTLY_CORE", "high" if share >= 25 else "medium", values | ({"limit": "25%"} if share >= 25 else {}), {}, rows)
    s = pl.get("structure") or {}
    if s.get("consolidated_ever_reported") is False:
        add(r, "EARNINGS_MIX", "STANDALONE", "low", about="group")
    elif s.get("csr") is not None and 0 < s["csr"] <= 1:
        add(r, "EARNINGS_MIX", "PARENT_SHARE", "low", {"share": rate(100 * s["csr"])}, {}, [Row("Parent company", crore(s["standalone_revenue"])), Row("Group", crore(s["consolidated_revenue"]))], "group")


# ── the score ─────────────────────────────────────────────────────────────────

PARTS = {"growth": "growth", "profitability": "profitability", "cash_flow": "cash flow", "balance_sheet": "the balance sheet", "efficiency": "efficiency", "valuation": "valuation"}
NEUTRAL = 50


# Older analyses say "in one quarter" for a fall over several; the two dates in the sentence tell it.
_DROP = re.compile(r",? (?:a )?[\d.]+ percentage[- ]points?(?: drop)? in one quarter")


def score_parts(r: Reading, s: dict) -> None:
    r.asked.append("the score")
    notes, weights = s.get("component_notes") or {}, s.get("weights") or {}
    names = {k: (notes[k]["label"].lower() if k in notes and notes[k].get("label") else v) for k, v in PARTS.items()}
    have = {k: float(s[k]) for k in PARTS if s.get(k) is not None}
    used = sum(weights.get(k) or 0 for k in have) or 1     # a part left out gives its weight to the others
    if s.get("overall") is None or len(have) < 2:
        return gap(r, "SCORE_PARTS", "score", "it is not stored")
    empty = [k for k, v in have.items() if v == NEUTRAL]
    real = {k: v for k, v in have.items() if k not in empty}
    rows = [Row(names[k].capitalize(), f"{v:.0f}", f"weight {weights[k] / used * 100:.0f}%" if weights.get(k) else "") for k, v in sorted(have.items(), key=lambda kv: -kv[1])]
    if len(real) >= 2:
        best, weak = max(real, key=real.get), min(real, key=real.get)
        add(r, "SCORE_PARTS", "PARTS", "high", {"score": f"{s['overall']:.0f}", "most": "100", "best_score": f"{real[best]:.0f}", "weak_score": f"{real[weak]:.0f}"}, {"best": names[best], "weak": names[weak]}, rows)
    if empty:
        add(r, "SCORE_PARTS", "NO_DATA", "medium", {"neutral": str(NEUTRAL)}, {"names": say.listed([names[k] for k in empty]).capitalize()}, rows, "empty")
    taken = ((s.get("refinement") or {}).get("governance") or {})
    if taken.get("penalty"):
        said = [plain(_DROP.sub("", f if isinstance(f, str) else f.get("description") or "").strip().rstrip(".")) for f in taken.get("flags") or []]
        said = [x[:1].lower() + x[1:] for x in said if x] or ["a governance flag"]
        add(r, "SCORE_PARTS", "DEDUCTED", "high", {"points": count(abs(taken["penalty"]), "point"), "reasons": "; ".join(said[:2])}, {}, [Row(f"Reason {i}", x[:1].upper() + x[1:]) for i, x in enumerate(said, 1)], "deducted")


_NINE = {"positive_net_income": "a profit", "positive_cfo": "positive operating cash flow", "increasing_roa": "a higher return on assets", "earnings_quality": "more cash than profit", "decreasing_leverage": "less debt for the assets",
         "increasing_current_ratio": "a higher current ratio", "no_dilution": "no new shares", "increasing_gross_margin": "a higher gross margin", "increasing_asset_turnover": "more revenue for the assets"}


def piotroski(r: Reading, p: dict | None, financial: bool) -> None:
    if financial:
        return gap(r, "PIOTROSKI", "set of nine checks", "it is made for industrial companies", False)
    r.asked.append("nine checks")
    tests = (p or {}).get("components") or []
    made = [t for t in tests if t["passed"] is not None]
    if len(made) < 5:
        return gap(r, "PIOTROSKI", "set of nine checks", "fewer than five of them could be made")
    failed = [_NINE.get(t["key"], t["label"]) for t in made if not t["passed"]]
    rows = [Row(_NINE.get(t["key"], t["label"]).capitalize(), "not checked" if t["passed"] is None else "yes" if t["passed"] else "no") for t in tests]
    if not failed:
        return add(r, "PIOTROSKI", "ALL", "medium", {"available": str(len(made))}, {}, rows)
    add(r, "PIOTROSKI", "SOME", "medium", {"passed": str(len(made) - len(failed)), "available": str(len(made)), "failed": say.listed(failed)}, {}, rows)


def moat(r: Reading, quality: dict, financial: bool) -> None:
    m = quality.get("moat")
    if financial or quality.get("lender"):
        return gap(r, "MOAT", "test for a lasting advantage", "it is made for industrial companies", False)
    r.asked.append("a lasting advantage")
    if not m or not m.get("reading"):
        return gap(r, "MOAT", "test for a lasting advantage", "too few of its parts could be tested")
    tests = [t for t in m["tests"] if t["passed"] is not None]
    cls = {"wide": "WIDE", "some": "SOME", "little": "LITTLE"}[m["reading"].split()[0]]
    add(r, "MOAT", cls, "medium", {"passed": str(sum(t["passed"] for t in tests)), "tested": str(len(tests))}, {}, [Row(t["label"], "yes" if t["passed"] else "no" if t["passed"] is False else "not tested", t["evidence"]) for t in m["tests"]])


# ── risks, changes, calls, owners, news ───────────────────────────────────────

_SEVERITY = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
_NOT_FOR_LENDERS = ("debt-to-equity", "interest coverage", "roce", "free cash flow", "cash conversion", "leverage")


def risks(r: Reading, listed: list[dict], gains: list[dict], financial: bool) -> None:
    r.asked.append("risks")
    seen, kept, dropped = set(), [], 0
    for x in sorted(listed, key=lambda x: _SEVERITY.get(str(x.get("severity")).upper(), 3)):
        name = " ".join(str(x.get("title") or x.get("kind") or "").lower().split())
        if financial and any(w in name for w in _NOT_FOR_LENDERS):
            dropped += 1
        elif name not in seen:
            seen.add(name)
            kept.append(x)
    for x in kept[:6]:
        severity = str(x.get("severity") or "").lower()
        add(r, "RISKS", "RISK", "high" if severity == "high" else "medium", {"title": plain(str(x.get("title") or x.get("kind")).strip()), "text": sentence(str(x.get("description") or x.get("text") or ""))}, {}, [Row("Severity", severity)] if severity else [], "risk")
    if len(kept) > 6:
        gap(r, "RISKS", "rest of the list", f"{count(len(kept) - 6, 'more risk')} {'is' if len(kept) == 7 else 'are'} on the page", False)
    if dropped:
        gap(r, "RISKS", "stored flag on debt, interest or cash", "it is a test for industrial companies and does not fit a lender or insurer", False)
    if not kept:
        add(r, "RISKS", "NONE", "medium", about="risk")
    for x in gains[:3]:
        add(r, "RISKS", "IMPROVED", "low", {"title": plain(x["title"]), "text": sentence(x["description"])}, {}, [], "gain")


def _arrow(text: str) -> str:
    """"Growth score declined 62 → 55" as words."""
    text = re.sub(r":? (\S+) → (\S+)$", r" from \1 to \2", text)
    text = re.sub(r": (.+?) → (.+)$", r" from \1 to \2", text)
    return re.sub(r"(\d)x\b", r"\1 times", text)


def change_log(r: Reading, log: dict | None) -> None:
    r.asked.append("changes since the analysis before")
    if log is None:
        return add(r, "CHANGE_LOG", "FIRST", "low")
    day = say.day(log["previous_completed_at"])
    method = [c for c in log["changes"] if c.startswith("How the figures")]
    rest = [_arrow(c) for c in log["changes"] if c not in method]
    if method:
        add(r, "CHANGE_LOG", "METHOD", "high", {"date": day}, about="method")
    if rest:
        add(r, "CHANGE_LOG", "CHANGED", "medium", {"date": day, "changes": say.listed(rest[:4])}, {}, [Row(f"Change {i}", c) for i, c in enumerate(rest, 1)])
    for key, cls in (("new_risks", "NEW_RISK"), ("resolved_risks", "GONE_RISK")):
        if log[key]:
            add(r, "CHANGE_LOG", cls, "medium", {"names": say.listed([plain(x) for x in log[key][:4]])}, {}, [Row(f"Risk {i}", plain(x)) for i, x in enumerate(log[key], 1)], key)
    if not log["has_material_change"]:
        add(r, "CHANGE_LOG", "UNCHANGED", "medium", {"date": day})


_UNIT = {"percent": "%", "%": "%", "pct": "%", "bps": " basis points", "x": " times"}
_STATUS = {"UPGRADED": "RAISED", "DOWNGRADED": "LOWERED", "REITERATED": "REPEATED"}


def _figure(g: dict) -> str | None:
    if "target" in g:       # as the words give it (said_amounts.py); None when they do not say the unit
        return g["target"].replace("–", " to ") if g["target"] else None
    unit = str(g.get("unit") or "")
    tail = _UNIT.get(unit.lower(), f" {unit.replace('_', ' ')}" if unit else "")
    one = lambda v: f"{v:,.2f}".rstrip("0").rstrip(".")  # noqa: E731
    low, high, at = g.get("target_low"), g.get("target_high"), g.get("target_value")
    if low is not None and high is not None and low != high:
        return f"{one(low)} to {one(high)}{tail}"
    v = next((x for x in (at, low, high) if x is not None), None)
    return None if v is None else ("at least " if at is None and low is not None and high is None else "up to " if at is None and low is None else "") + one(v) + tail


_SUBJECT = {"ebitda_margin": "the operating margin", "ebit_margin": "the margin after depreciation", "pat_margin": "the net margin", "nim": "the net interest margin", "ebitda": "operating profit", "pat": "net profit", "capex": "capital spending",
            "roa": "return on assets", "roe": "return on equity", "roce": "ROCE", "fcf": "free cash flow", "gnpa": "bad loans", "nnpa": "bad loans after provisions"}
_NO_SUBJECT = {"other", "segments", "business", ""}


def _spoken(g: dict) -> bool:
    """The figure stands in the words spoken. The list is made by a model, so a figure it worked out itself is not repeated."""
    said = {float(x) for x in re.findall(r"\d+(?:\.\d+)?", str(g.get("excerpt") or g.get("statement") or "").replace(",", ""))}
    return all(float(v) in said for v in (g.get("target_low"), g.get("target_high"), g.get("target_value")) if v is not None)


def guidance(r: Reading, d: dict) -> None:
    if not d.get("latest_transcript"):
        return add(r, "GUIDANCE", "NO_TRANSCRIPT", "medium")
    r.asked.append("targets given on the call")
    every = [(g, f) for g in d.get("guidance") or [] if (f := _figure(g))]
    with_figure = [(g, f) for g, f in every if str(g.get("metric") or "").lower() not in _NO_SUBJECT and _spoken(g)]
    if left := len(every) - len(with_figure):
        gap(r, "GUIDANCE", "rest of the list", f"{count(left, 'stored figure')} {'has' if left == 1 else 'have'} no clear subject, or {'is' if left == 1 else 'are'} not in the words spoken", False)
    order = {"UPGRADED": 0, "DOWNGRADED": 0, "REITERATED": 1}
    for g, figure in sorted(with_figure, key=lambda x: order.get(x[0].get("status"), 2))[:5]:
        cls = _STATUS.get(g.get("status"), "NEW") + ("" if g.get("period") else "_UNDATED")
        topic = _SUBJECT.get(str(g["metric"]).lower(), str(g["metric"]).replace("_", " ")) + (f" ({g['scope']})" if g.get("scope") else "")
        rows = [Row("Said", cut(g.get("excerpt") or g.get("statement") or "", 400))] + ([Row("Condition", "management made it depend on something")] if g.get("conditional") else [])
        add(r, "GUIDANCE", cls, "high", {"topic": topic[:1].lower() + topic[1:], "figure": figure} | ({"period": str(g["period"])} if g.get("period") else {}), {}, rows, str(g.get("metric")))
    if not with_figure:
        add(r, "GUIDANCE", "NO_FIGURE", "medium")
    if d.get("what_changed"):
        moved = [_arrow(c) for c in d["what_changed"] if "guidance" not in c.lower() or "→" in c]
        if moved:
            add(r, "GUIDANCE", "TONE", "low", {"changes": say.listed([c[:1].lower() + c[1:] for c in moved[:3]])}, {}, [Row(f"Change {i}", c) for i, c in enumerate(moved, 1)], "tone")


def ownership(r: Reading, quarters: list[dict], cfg: dict) -> None:
    r.asked.append("who holds the shares")
    rows = sorted(quarters, key=lambda q: q["period_end"])
    if len(rows) < 2:
        return gap(r, "OWNERSHIP", "holding by quarter", "fewer than two quarters are stored")
    now, then = rows[-1], next((q for q in reversed(rows[:-1]) if int(rows[-1]["period_end"][:4]) * 12 + int(rows[-1]["period_end"][5:7]) - int(q["period_end"][:4]) * 12 - int(q["period_end"][5:7]) >= 12), rows[0])
    seen = rows[rows.index(then):]
    for who, key in (("Promoters’ holding", "promoter_pct"), ("Foreign institutions’ holding", "fii_pct"), ("Domestic institutions’ holding", "dii_pct")):
        if now.get(key) is None or then.get(key) is None:
            continue
        d = now[key] - then[key]
        cls = "SAME" if abs(d) < cfg["fa_holding_pts"] else "ROSE" if d > 0 else "FELL"
        if cls == "SAME" and key != "promoter_pct":
            continue
        values = {"to_share": rate(now[key], 2), "from_quarter": say.month(then["period_end"])} | ({} if cls == "SAME" else {"from_share": rate(then[key], 2), "to_quarter": say.month(now["period_end"])})
        name = "Promoters" if cls == "SAME" else who
        add(r, "OWNERSHIP", cls, "medium", values, {"holder": name}, [Row(say.month(q["period_end"]), rate(q[key], 2)) for q in seen if q.get(key) is not None], key)


def results_days(r: Reading, d: dict, estimated: str | None, need: int = 4) -> None:
    r.asked.append("past results days")
    s = d.get("summary")
    if s:
        rows = [Row("Largest rise against the Nifty", say.signed_pct(s["largest_up"])), Row("Largest fall against the Nifty", say.signed_pct(s["largest_down"])), Row("Typical move of the share itself", say.pct(s["typical_move"]))]
        add(r, "RESULTS_HISTORY", "COUNT", "medium", {"count": str(s["events"]), "ahead": str(s["beat"]), "typical": say.pct(s["typical_relative"])}, {}, rows)
    else:
        add(r, "RESULTS_HISTORY", "TOO_FEW", "medium", {"need": str(need)})
    if d.get("next_results"):
        add(r, "RESULTS_HISTORY", "NEXT", "medium", {"date": say.day(d["next_results"]["date"])}, {}, [Row("Purpose", str(d["next_results"].get("purpose") or "results"))], "next")
    elif estimated:
        add(r, "RESULTS_HISTORY", "NEXT_ESTIMATE", "medium", {"date": say.day(estimated)}, {}, [Row("Source", "Yahoo Finance")], "next")


_PERIOD = re.compile(r"^(.*?)(FY)?\s?'?(\d{2}|\d{4})$")


def _year_before(period: str) -> str | None:
    """"2QFY27" -> "2QFY26", "FY2026" -> "FY2025"."""
    m = _PERIOD.match(period.strip())
    if not m:
        return None
    y = m.group(3)
    return f"{period.strip()[:-len(y)]}{int(y) - 1:0{len(y)}d}"


def company_kpis(r: Reading, view: dict) -> None:
    sections = view.get("sections") or []
    if not sections:
        return add(r, "COMPANY_KPI", "NOT_READ", "medium")
    r.asked.append("the company’s measures")
    pairs, total = [], 0
    for s in sections:
        for row in s["rows"]:
            total += 1
            for p in s["periods"]:  # newest first
                old = _year_before(p)
                if p in row["values"] and old in row["values"]:
                    pairs.append((s["name"], row, p, old))
                    break
    if not pairs:
        return add(r, "COMPANY_KPI", "SINGLE", "medium", {"count": count(total, "measure")})
    chosen, used = [], set()
    for x in pairs:  # one of each section first, in the filing's order
        if x[0] not in used:
            used.add(x[0])
            chosen.append(x)
    chosen += [x for x in pairs if x not in chosen]
    for section, row, p, old in chosen[:6]:
        now, then = row["values"][p], row["values"][old]
        a, b = (with_unit(v["value"], row["unit"] or "") for v in (now, then))
        name = " · ".join(x for x in (row["segment"], row["metric"]) if x)
        rows = [Row(p, a, f"page {now['page']} of the filing"), Row(old, b, f"page {then['page']} of the filing")]
        add(r, "COMPANY_KPI", "SAME" if a == b else "CHANGED", "medium", {"measure": name, "value": a, "period": p} | ({} if a == b else {"earlier": b}), {}, rows, name)


def with_unit(v: float, unit: str, digits: int | None = None) -> str:
    """The currency sign stands in front of the figure: "₹ Cr" as ₹35,620 Cr."""
    figure = say.grouped(v, _digits(v) if digits is None else digits)
    if unit[:1] in ("₹", "$"):
        return " ".join(x for x in (unit[0] + figure, unit[1:].strip()) if x)
    return figure + ("%" if unit == "%" else f" {unit}" if unit else "")


def _digits(v: float) -> int:
    return 0 if float(v).is_integer() else 2


def deep_values(r: Reading, v: dict | None, built: bool) -> None:
    if not built:
        return add(r, "DEEP_VALUES", "NOT_BUILT", "medium")
    r.asked.append("valuation methods")
    if not v:
        return gap(r, "DEEP_VALUES", "spread between valuation methods", "the report has no valuation for this company")
    names = {"dcf": "Future cash flows, discounted", "sotp": "Sum of the parts", "relative": "Against similar companies"}
    base, weights = v["scenarios"].get("Base") or {}, v.get("weights") or {}
    have = {k: base[k] for k in names if base.get(k) is not None}
    rows = [Row(names[k], f"₹{say.grouped(have[k])}" if k in have else "left out", f"weight {weights[k] * 100:.0f}%" if weights.get(k) else "") for k in names]
    if len(have) < 2:
        return add(r, "DEEP_VALUES", "ONE_METHOD", "medium", {}, {}, rows)
    low, high = min(have.values()), max(have.values())
    values = {"low": ("−" if low < 0 else "") + f"₹{say.grouped(abs(low))}", "high": f"₹{say.grouped(high)}"}
    if low <= 0:
        add(r, "DEEP_VALUES", "NEGATIVE", "high", values, {}, rows)
    else:
        spread = high / low
        cls = "CLOSE" if spread < 1.5 else "WIDE" if spread < 2 else "VERY_WIDE"
        add(r, "DEEP_VALUES", cls, "high", values | {"count": str(len(have))} | ({} if cls == "CLOSE" else {"spread": f"{spread:.1f}"}), {}, rows)
    if v.get("overrides"):
        add(r, "DEEP_VALUES", "CHANGED_INPUTS", "medium", {"changed": str(v["overrides"])}, about="inputs")


def news_count(r: Reading, dates: list[str], today: str, days: int = 30) -> None:
    from datetime import date, timedelta
    if not dates:
        return add(r, "NEWS_COUNT", "NONE", "medium")
    since = (date.fromisoformat(today) - timedelta(days=days)).isoformat()
    ds = sorted(d[:10] for d in dates)
    add(r, "NEWS_COUNT", "COUNT", "medium", {"count": str(len(ds)), "since": say.day(ds[0]), "latest": say.day(ds[-1]), "recent": str(sum(d >= since for d in ds)), "days": str(days)})
