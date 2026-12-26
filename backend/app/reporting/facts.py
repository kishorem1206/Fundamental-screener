"""The report's facts, each with its direction worked out here and its sentence written here (user, 26 Dec 2026).

Krishna Defence, FA-2026-000149: "P/E is 45 versus peer aggregate 50.1 … indicating higher valuation than peers" with every multiple below
its benchmark, and "Borrowings fell to a current ratio of 2.0 from 10.0". A language model read the direction and joined the names. Now the
direction is a comparison of the two underlying values, made once; the sentence is written from it; and the model only chooses among the
sentences by their id (llm/narrative.py). Free text, old or new, is held to the same facts (llm/claims.py).

A fact is one measure, of one company, over one period, against one other value: the year before, the same quarter a year earlier, or the
peers. A comparison with peers and a score against fixed limits are two different facts and are never read as one."""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, field
from datetime import date

from app.fundamental.calculations.display import half_up
from app.fundamental.calculations.money import crore

VERSION = "2026-12-26.1"

LOWER, HIGHER, EQUAL, UNAVAILABLE = "LOWER", "HIGHER", "EQUAL", "UNAVAILABLE"
SAME_AS_PRINTED = "SAME_AS_PRINTED"     # the values differ, but not at the decimals the reader sees: no difference is claimed


@dataclass(frozen=True)
class Measure:
    key: str
    name: str           # inside a sentence: "the EBITDA margin"
    unit: str           # "cr" | "%" | "x" | "days" | "score"
    good: int = 0       # +1 more is better, -1 less is better, 0 neither
    digits: int = 1
    part: str | None = None     # the part of the score that judges it
    plural: bool = False


_M = [
    Measure("sales", "sales", "cr", 1, 0, "growth", True), Measure("operating_profit", "operating profit", "cr", 1, 0, "growth"),
    Measure("net_profit", "net profit", "cr", 1, 0, "growth"), Measure("cfo", "cash from operations", "cr", 1, 0, "cash_flow"),
    Measure("fcf", "free cash flow", "cr", 1, 0, "cash_flow"), Measure("borrowings", "borrowings", "cr", -1, 0, "balance_sheet", True),
    Measure("net_cash", "net cash", "cr", 1, 0, "balance_sheet"), Measure("net_debt", "net debt", "cr", -1, 0, "balance_sheet"),
    Measure("sales_growth", "sales growth", "%", 1, 1, "growth"), Measure("profit_growth", "net profit growth", "%", 1, 1, "growth"),
    Measure("ebitda_margin", "the EBITDA margin", "%", 1, 1, "profitability"), Measure("pat_margin", "the net margin", "%", 1, 1, "profitability"),
    Measure("roce", "ROCE", "%", 1, 1, "profitability"), Measure("roe", "ROE", "%", 1, 1, "profitability"), Measure("roa", "ROA", "%", 1, 1, "profitability"),
    Measure("fcf_to_pat", "free cash flow as a share of net profit", "%", 1, 1, "cash_flow"),
    Measure("cfo_conversion", "cash from operations as a share of profit before working-capital changes", "%", 1, 1, "cash_flow"),
    Measure("current_ratio", "the current ratio", "x", 0, 2, "balance_sheet"), Measure("debt_to_equity", "debt to equity", "x", -1, 2, "balance_sheet"),
    Measure("interest_coverage", "interest cover", "x", 1, 1, "balance_sheet"),
    Measure("receivable_days", "receivable days", "days", -1, 0, "efficiency", True), Measure("inventory_days", "inventory days", "days", -1, 0, "efficiency", True),
    Measure("cash_cycle", "the cash conversion cycle", "days", -1, 0, "efficiency"),
    Measure("pe_ratio", "P/E", "x", 0, 2, "valuation"), Measure("ev_to_ebitda", "EV/EBITDA", "x", 0, 2, "valuation"), Measure("pb_ratio", "P/B", "x", 0, 2, "valuation"),
    Measure("order_book", "the order book", "x", 1, 2), Measure("promoter_holding", "promoter holding", "%", 0, 2),
]
MEASURES = {m.key: m for m in _M}
SCORES = {"growth": "growth", "profitability": "profitability", "cash_flow": "cash flow", "balance_sheet": "balance sheet", "efficiency": "efficiency", "valuation": "valuation"}
# a lender's cash flow, margin on operations and borrowings are its raw material, not its results (user, 26 Dec 2026)
_NOT_OF_A_LENDER = {"cfo", "fcf", "fcf_to_pat", "cfo_conversion", "ebitda_margin", "operating_profit", "roce", "ev_to_ebitda", "borrowings", "net_cash", "net_debt", "debt_to_equity", "current_ratio",
                    "interest_coverage", "receivable_days", "inventory_days", "cash_cycle"}


@dataclass(frozen=True)
class Fact:
    id: str                     # "roce.year", "pe_ratio.peers", "call.2"
    kind: str                   # LEVEL | YEAR | QUARTER | PEERS | SCORE | RISK | CALL
    measure: str
    said: str                   # the approved sentence
    brief: str                  # the same in a list
    value: float | None = None
    other: float | None = None
    shown: str | None = None
    other_shown: str | None = None
    state: str = UNAVAILABLE
    unit: str = ""
    period: str | None = None
    other_period: str | None = None     # "FY25" | "peers' aggregate" | "peers' median"
    basis: str | None = None
    entity: str | None = None           # None: the company itself; else the company a figure belongs to
    source: str | None = None
    tone: int = 0               # +1 favourable, -1 not, 0 neither; never set for a price multiple
    also: tuple = field(default_factory=tuple)      # further figures of the same sentence: (measure, value, unit)


def compare(value: float | None, other: float | None, digits: int | None = None) -> str:
    """The direction of `value` against `other`, on the underlying values; SAME_AS_PRINTED where only hidden decimals differ."""
    if value is None or other is None:
        return UNAVAILABLE
    if value == other:
        return EQUAL
    if digits is not None and half_up(value, digits) == half_up(other, digits):
        return SAME_AS_PRINTED
    return LOWER if value < other else HIGHER


def text_of(value: float, unit: str, digits: int) -> str:
    """The figure as the report prints it."""
    if unit == "cr":
        return crore(value, digits)
    text = f"{half_up(value, digits):.{digits}f}"
    if text.startswith("-"):
        text = "−" + text[1:]
    return text + {"%": "%", "x": "x"}.get(unit, "")


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def _plain(name: str) -> str:
    return _cap(name.removeprefix("the "))


def fy(period: str) -> str:
    """"FY2026" and "2026-03-31" both read "FY26"."""
    m = re.fullmatch(r"FY(?:20)?(\d{2})", period)
    return f"FY{m.group(1)}" if m else f"FY{int(period[:4]) % 100:02d}"


def _day(iso: str) -> str:
    d = date.fromisoformat(iso[:10])
    return f"{d.day} {d:%b %Y}"


_BALANCE = {"borrowings", "current_ratio", "receivable_days", "inventory_days", "cash_cycle"}


def change(key: str, now: float, before: float, period: str, prior: str, kind: str = "YEAR", source: str | None = "Screener") -> Fact:
    """One measure against itself a year earlier."""
    m = MEASURES[key]
    state = compare(now, before, m.digits)
    a, b = (text_of(v, m.unit, m.digits) + (" days" if key == "cash_cycle" else "") for v in (now, before))
    at = f"at the end of {period}" if key in _BALANCE and kind == "YEAR" else f"in {period}"
    than = f"at the end of {prior}" if at.startswith("at") else f"in {prior}"
    be = "were" if m.plural else "was"
    name, short = _cap(m.name), _plain(m.name)
    pct = (now / before - 1) * 100 if before > 0 and now > 0 and m.unit == "cr" and key != "borrowings" else None
    move = text_of(abs(pct), "%", 1) if pct is not None else None
    also: tuple = ()
    if state in (EQUAL, SAME_AS_PRINTED):
        said, brief = f"{name} {be} {a} both {at} and {than}.", f"{short}: {a}, as {than}"
    elif now < 0 or before < 0:
        said, brief = f"{name} {be} {a} {at}, against {b} {than}.", f"{short}: {a} {at}, against {b} {than}"
    elif move and move != "0.0%" and abs(pct) <= 200:       # "up 18272.9%" from almost nothing says less than the two amounts
        verb = "rose" if state == HIGHER else "fell"
        said, brief = f"{name} {verb} {move} to {a} {at} from {b} {than}.", f"{short} {'up' if state == HIGHER else 'down'} {move} {at}, to {a}"
        also = (({"sales": "sales_growth", "net_profit": "profit_growth"}.get(key, key), half_up(abs(pct), 1), "%"),)
    else:
        verb = "rose" if state == HIGHER else "fell"
        said, brief = f"{name} {verb} to {a} {at} from {b} {than}.", f"{short} {verb} to {a} {at}, from {b}"
    tone = 0 if state in (EQUAL, SAME_AS_PRINTED) else m.good * (1 if state == HIGHER else -1)
    return Fact(f"{key}.{kind.lower()}", kind, key, said, brief, now, before, a, b, state, m.unit, period, prior, source=source, tone=tone, also=also)


def against_peers(key: str, value: float, other: float, which: str, place: str | None, digits: int) -> Fact:
    """`which`: "aggregate" or "median". A multiple under the peers' is not a good thing or a bad one here, so it has no tone."""
    m = MEASURES[key]
    state = compare(value, other, digits)
    a, b = text_of(value, m.unit, m.digits), text_of(other, m.unit, digits)
    way = {LOWER: "below", HIGHER: "above"}.get(state)
    name, bench = _cap(m.name), f"the peers' {which} of {b}"
    ranked = f" ({place})" if place and m.good else ""
    if key == "fcf_to_pat":
        name, a = "Free cash flow", f"{a} of net profit"
    said = f"{name} is {a}, {way} {bench}{ranked}." if way else f"{name} is {a} and {bench} is the same at the decimals shown{ranked}."
    short = name if key == "fcf_to_pat" else _plain(m.name)
    brief = f"{short} {way} the peers' {which}: {a} against {b}" if way else f"{short} level with the peers' {which}: {a}"
    basis = "last four quarters' earnings" if key == "pe_ratio" else None
    tone = m.good * {LOWER: -1, HIGHER: 1}.get(state, 0)
    if tone < 0 and (key == "debt_to_equity" and value < 0.5 or key == "interest_coverage" and value > 5):
        tone = 0        # 0.03x against 0.01x is a difference, not a weakness
    return Fact(f"{key}.peers", "PEERS", key, said, brief, value, other, a, b, state, m.unit, None, f"peers' {which}", basis=basis, tone=tone)


def _listed(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def multiples(rows: list[Fact]) -> Fact | None:
    """What the multiples say together against the peers: all one way, or a mixed picture named one by one. No view of the price follows."""
    if len(rows) < 2:
        return None
    by: dict[str, list[str]] = {}
    for f in rows:
        by.setdefault(EQUAL if f.state == SAME_AS_PRINTED else f.state, []).append(MEASURES[f.measure].name)
    count = {2: "Both", 3: "All three"}[len(rows)]
    if len(by) == 1:
        state = next(iter(by))
        said = {LOWER: f"{count} displayed multiples are below their respective peer benchmarks.", HIGHER: f"{count} displayed multiples are above their respective peer benchmarks.",
                EQUAL: f"{count} displayed multiples are the same as their peer benchmarks at the decimals shown."}[state]
    else:
        state = "MIXED"
        words = {LOWER: "below", HIGHER: "above", EQUAL: "level with"}
        said = _cap("; ".join(f"{_listed(names)} {'is' if len(names) == 1 else 'are'} {words[s]} {'its' if len(names) == 1 else 'their'} peer benchmark{'' if len(names) == 1 else 's'}" for s, names in by.items())) + "."
    return Fact("multiples.peers", "PEERS", "multiples", said, said.rstrip("."), state=state, other_period="peers' benchmarks", basis="P/E against the peers' aggregate, the others against their median")


def _two_years(metrics: dict, key: str, latest: str | None) -> tuple[str, str, float, float] | None:
    series = {p: v for p, v in (metrics.get(key) or {}).items() if isinstance(v, (int, float)) and re.fullmatch(r"FY\d{4}", p)}
    if not latest or latest not in series or (before := f"FY{int(latest[2:]) - 1}") not in series:
        return None
    return latest, before, series[latest], series[before]


# measure -> (series in the metrics, the headline figure the last year must equal at the decimals shown, what to divide by)
_YEARLY = {"sales": ("revenue_series", None, 1e7), "operating_profit": ("ebitda_series", None, 1e7), "net_profit": ("pat_series", None, 1e7), "cfo": ("cfo_series", None, 1e7), "fcf": ("fcf_series", None, 1e7),
           "ebitda_margin": ("ebitda_margin_series", "ebitda_margin", 1), "pat_margin": ("pat_margin_series", "pat_margin", 1), "roce": ("roce_series", "roce", 1), "roe": ("roe_series", "roe", 1),
           "roa": ("roa_series", "roa", 1), "current_ratio": ("curr_ratio_series", "current_ratio", 1), "receivable_days": ("receivable_days_series", "receivable_days", 1),
           "inventory_days": ("inventory_days_series", "inventory_days", 1), "cash_cycle": ("ccc_series", "cash_conversion_cycle", 1)}
_AGAINST_PEERS = ("pe_ratio", "ev_to_ebitda", "pb_ratio", "roce", "roe", "ebitda_margin", "pat_margin", "debt_to_equity", "interest_coverage", "fcf_to_pat")
_CAGR = {"sales_growth": ("revenue_cagr_3y", "Sales"), "profit_growth": ("pat_cagr_3y", "Net profit")}


def build(metrics: dict | None, scores: dict | None, peers: dict | None, risks: list | None = None, *, lender: bool = False, quarter: dict | None = None,
          borrowings: dict | None = None, balance: dict | None = None, conversion: dict | None = None, call: list | None = None) -> list[Fact]:
    """`quarter`: ai_context.latest_quarter_block. `borrowings`: {"period", "prior", "now", "before"} at two year ends, ₹ Cr. `balance`: the
    latest balance sheet's {"date", "borrowings", "leases", "cash", "current_investments", "net_debt"}. `conversion`: ai_context.cash_flow_block.
    `call`: concall_report_data's guidance rows. Every one may be missing: the fact is then not there, and nothing says otherwise."""
    metrics, scores, peers = metrics or {}, scores or {}, peers or {}
    out: list[Fact] = []
    skip = _NOT_OF_A_LENDER if lender else set()
    ok = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)      # noqa: E731
    latest = metrics.get("latest_fy")

    # growth over three years, as Screener prints it
    for key, (name, label) in _CAGR.items():
        if ok(v := metrics.get(name)):
            shown, way = text_of(abs(v), "%", 1), "grew" if v > 0 else "fell" if v < 0 else "did not grow"
            said = f"{label} {way} {shown} a year over three years." if v else f"{label} did not grow over three years."
            out.append(Fact(f"{key}.level", "LEVEL", key, said, f"{label} {'up' if v > 0 else 'down'} {shown} a year over three years" if v else said.rstrip("."), v, 0.0, shown, None, compare(v, 0.0, 1), "%", "three years",
                            source="Screener", tone=1 if v >= 10 else -1 if v < 0 else 0))
    # this year against last
    for key, (series, headline, unit) in _YEARLY.items():
        if key in skip or not (pair := _two_years(metrics, series, latest)):
            continue
        year, before, now, then = pair
        m, head = MEASURES[key], metrics.get(headline) if headline else None
        if headline and (not ok(head) or half_up(head, m.digits) != half_up(now, m.digits)):
            continue        # the page prints another definition of it (ROE from Screener beside a calculated series)
        out.append(change(key, now / unit, then / unit, fy(year), fy(before)))
    if borrowings and "borrowings" not in skip:
        out.append(change("borrowings", borrowings["now"], borrowings["before"], fy(borrowings["period"]), fy(borrowings["prior"])))
    # the latest quarter against the same one a year earlier
    if quarter and quarter.get("quarter"):
        name = quarter["quarter"]
        year_ago = re.sub(r"\d{2}$", lambda m: f"{(int(m.group(0)) - 1) % 100:02d}", name)
        for key in ("sales", "net_profit"):
            if ok(quarter.get(key)) and ok(quarter.get(f"{key}_year_ago")):
                out.append(change(key, quarter[key], quarter[f"{key}_year_ago"], name, year_ago, "QUARTER"))
    # where the balance sheet stands
    if balance and not lender and ok(balance.get("net_debt")):
        out.append(_position(balance))
    if not lender:
        if ok(v := metrics.get("fcf_to_pat")) and latest and ok((metrics.get("pat_series") or {}).get(latest)) and metrics["pat_series"][latest] > 0:
            shown = text_of(v, "%", 1)
            out.append(Fact("fcf_to_pat.level", "LEVEL", "fcf_to_pat", f"Free cash flow was {shown} of net profit in {fy(latest)}.", f"Free cash flow at {shown} of net profit in {fy(latest)}", v, None, shown, unit="%", period=fy(latest),
                            source="Screener", tone=1 if v >= 80 else -1 if v < 40 else 0))
        if conversion and ok(v := conversion.get("cfo_to_profit_before_working_capital_changes_pct")) and (conversion.get("profit_before_working_capital_changes") or 0) > 0:
            shown, year = text_of(v, "%", 1), fy(conversion["fiscal_year_end"])
            out.append(Fact("cfo_conversion.level", "LEVEL", "cfo_conversion", f"Cash from operations was {shown} of the cash-flow statement's profit before working-capital changes in {year}.",
                            f"Cash from operations at {shown} of profit before working-capital changes in {year}", v, None, shown, unit="%", period=year, source="Screener", tone=1 if v >= 80 else -1 if v < 50 else 0))
        for key in ("debt_to_equity", "interest_coverage"):
            if ok(v := metrics.get(key)) and v >= 0:
                m = MEASURES[key]
                out.append(Fact(f"{key}.level", "LEVEL", key, f"{_cap(m.name)} is {text_of(v, 'x', m.digits)}.", f"{_cap(m.name)} of {text_of(v, 'x', m.digits)}", v, None, text_of(v, "x", m.digits), unit="x"))
    # against the peers
    medians, ranks, bench = peers.get("sector_medians") or {}, peers.get("company_ranks") or {}, peers.get("pe_benchmark") or {}
    own = {**(peers.get("company_metrics") or {}), **{k: metrics.get(k) for k in _AGAINST_PEERS if ok(metrics.get(k))}}
    compared: list[Fact] = []
    for key in _AGAINST_PEERS:
        which = "aggregate" if key == "pe_ratio" and ok(bench.get("aggregate")) else "median"
        v, other = own.get(key), bench.get("aggregate") if which == "aggregate" else medians.get(key)
        if key in skip or not ok(v) or not ok(other) or MEASURES[key].part == "valuation" and v <= 0:
            continue
        rank = ranks.get(key) or {}
        f = against_peers(key, v, other, which, rank.get("text") if rank.get("status") == "OK" else None, 1 if key == "pe_ratio" else MEASURES[key].digits)
        out.append(f)
        if MEASURES[key].part == "valuation":
            compared.append(f)
    if together := multiples(compared):
        out.append(together)
    # the score: fixed limits, not peers
    if ok(scores.get("overall")):
        parts = {k: scores[k] for k in SCORES if ok(scores.get(k)) and not (lender and k == "cash_flow") and k not in (scores.get("component_notes") or {})}
        if len(parts) >= 2:
            top, low = max(parts, key=parts.get), min(parts, key=parts.get)
            said = f"The score is {scores['overall']:.1f} of 100: {SCORES[top]} ({parts[top]:.1f}) is its highest part and {SCORES[low]} ({parts[low]:.1f}) its lowest."
            out.append(Fact("overall.score", "SCORE", "overall_score", said, said.rstrip("."), scores["overall"], None, f"{scores['overall']:.1f}", unit="score", also=((f"score.{top}", parts[top], "score"), (f"score.{low}", parts[low], "score"))))
        if "valuation" in parts and compared:
            v = f"{parts['valuation']:.1f}"
            out.append(Fact("valuation.score", "SCORE", "valuation_score", f"The valuation score of {v} of 100 sets the multiples against the app's fixed ranges, not against these peers.", f"Valuation score {v} of 100, on fixed ranges",
                            parts["valuation"], None, v, unit="score"))
    for i, r in enumerate(risks or [], 1):
        # the finding, without the guess an older rule added to it ("poor visibility and likely revenue deceleration ahead")
        text = _GUESS.split((r.get("description") or "").strip())[0].strip(" ,;")
        if text and not (lender and _BORROWING_TALK.search(text)) and not _PRICE_TALK.search(f"{r.get('title')} {text}"):
            first = re.split(r"[.:;]\s", text)[0].rstrip(".")
            out.append(Fact(f"risk.{i}", "RISK", "risk", text if text.endswith((".", "!", "?")) else f"{text}.", f"{r['title']}: {first}" if r.get("title") else first, tone=-1))
    out += _call(call or [])
    return out


_GUESS = re.compile(r"\s+[—–]\s+|\s+(?:suggest|indicat|impl)\w*\b|\s+is concerning\b", re.I)
_PRICE_TALK = re.compile(r"\bvaluation\b|\bp/e\b|ev/ebitda|\bmultiple", re.I)       # a multiple is compared with the peers' above, and judged nowhere
_BORROWING_TALK = re.compile(r"interest cover|debt|leverage|fcf|free cash flow|cash conversion|ebitda", re.I)


def _position(b: dict) -> Fact:
    """Net cash or net debt on its own date, with what was counted."""
    on, net = _day(b["date"]), b["net_debt"]
    key, amount = ("net_cash", -net) if net < 0 else ("net_debt", net)
    shown, owed, cash = crore(amount), crore(b["borrowings"]), crore((b.get("cash") or 0) + (b.get("current_investments") or 0))
    counted = "cash and current investments" if b.get("current_investments") else "cash"
    leases = f"; leases of {crore(b['leases'])} are not counted as borrowings" if b.get("leases") else ""
    if net < 0:
        said = f"On {on} {counted} of {cash} stood against borrowings of {owed}: net cash of {shown}{leases}."
    else:
        said = f"On {on} borrowings of {owed} stood against {counted} of {cash}: net debt of {shown}{leases}."
    also = (("borrowings", b["borrowings"], "cr"), ("cash", (b.get("cash") or 0) + (b.get("current_investments") or 0), "cr"), *((("leases", b["leases"], "cr"),) if b.get("leases") else ()))
    return Fact("net_position.level", "LEVEL", key, said, f"{_cap(MEASURES[key].name)} of {shown} on {on}", amount, 0.0, shown, None, compare(amount, 0.0), "cr", on, basis="borrowings without leases", tone=1 if net < 0 else 0, also=also)


_HOW = {"FORMAL_GUIDANCE": "given as guidance", "MANAGEMENT_EXPECTATION": "an expectation", "INTERNAL_TARGET": "its own target, not guidance", "CONDITIONAL_OUTLOOK": "an outlook with a condition",
        "CAPACITY_POTENTIAL": "what the plants could make, not a forecast", "INQUIRY_PIPELINE": "inquiries, not orders", "ORDER_BOOK": "orders in hand", "HISTORICAL_FACT": "already happened"}
AHEAD = {"FORMAL_GUIDANCE", "MANAGEMENT_EXPECTATION", "INTERNAL_TARGET", "CONDITIONAL_OUTLOOK"}      # what may still come true or not


def _call(rows: list[dict]) -> list[Fact]:
    """What management said, with whose figure it is, how firm it was and that no period was given where none was."""
    out = []
    for i, g in enumerate(rows, 1):
        kind, target = g.get("kind"), g.get("target")
        figures = [x for x in (g.get("target_low"), g.get("target_high"), g.get("target_value")) if x is not None]
        if not target or not figures or kind not in _HOW or g.get("metric") in (None, "other"):
            continue
        about, who = re.sub(r"\bebitda\b", "EBITDA", re.sub(r"\bpat\b", "net profit", g["metric"].replace("_", " "))), g.get("entity") or {}
        whose = f" of {who['name']}, {_article(who.get('relation') or 'other company')} (that company on its own, not this one or its group)" if who.get("name") else f" ({g['scope']})" if g.get("scope") else ""
        period = f" for {g['period']}" if g.get("period") else ""
        if kind == "HISTORICAL_FACT":
            said = f"On the earnings call management reported {target} for {about}{period}{whose}{'' if period else '; no period was named'}."
        else:
            said = f"On the earnings call management gave {target}{period} for {about}{whose}: {_HOW[kind]}{'' if period else '; no period was named'}."
        unit = "%" if "%" in target else "cr" if "₹" in target else ""
        out.append(Fact(f"call.{i}", "CALL", f"call:{about}", said, f"Whether {about}{' at ' + who['name'] if who.get('name') else ''} comes to the {target} management gave{period}", figures[0], None, target, unit=unit,
                        period=g.get("period"), basis=kind, entity=who.get("name"), source="earnings call", also=tuple((f"call:{about}", x, unit) for x in figures[1:])))
    return out


def _article(noun: str) -> str:
    return f"{'an' if noun[:1].lower() in 'aeiou' else 'a'} {noun}"


def digest(facts: list[Fact]) -> str:
    """One mark for the evidence: a commentary checked against other evidence, or by another version of the rules, is checked again."""
    return hashlib.sha256(json.dumps([VERSION, [asdict(f) for f in facts]], sort_keys=True, default=str, ensure_ascii=False).encode()).hexdigest()[:16]


# ── the inputs of `build`, from the database or from a report's own saved answers ──
def balance_on_file(db, stock_id: str) -> dict | None:
    from app.fundamental.calculations import screener_statements

    stmts = screener_statements.load(db, stock_id)
    parts = screener_statements.net_debt_parts(stmts["rows"].get(stmts["balance_date"]) or {}) if stmts and stmts["balance_date"] else None
    return {**parts, "date": stmts["balance_date"]} if parts else None


def borrowings_on_file(db, stock_id: str, latest_fy: str | None) -> dict | None:
    """Borrowings at the report's own last year end and the one before, as Screener prints them."""
    from app.fundamental.calculations import screener_statements

    stmts = screener_statements.load(db, stock_id)
    if not stmts or not latest_fy:
        return None
    at = {f"FY{y[:4]}": stmts["rows"][y].get("borrowings") for y in stmts["years"]}
    prior = f"FY{int(latest_fy[2:]) - 1}"
    now, before = at.get(latest_fy), at.get(prior)
    return {"period": latest_fy, "prior": prior, "now": now, "before": before} if now is not None and before is not None else None


def _saved(bundle: dict, name: str) -> dict:
    return next((v for k, v in bundle.items() if k.startswith(f"/{name}/") and "?" not in k and isinstance(v, dict)), {})


def _iso(period) -> bool:
    return bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(period or "")))


def of_report(db, full: dict, bundle: dict) -> list[Fact]:
    """The facts of a report already made, from what it saved. Only the two year-end borrowings are read from the statements on file, for
    the report's own years, because the report did not save the amounts."""
    from app.fundamental.calculations.financial_companies import FINANCIAL

    sheet, cash, quarters, talk = (_saved(bundle, n) for n in ("balance-sheet-intelligence", "cash-flow-intelligence", "quarterly-intelligence", "concall"))
    m, lender = full.get("metrics") or {}, (full.get("sector_analysis") or {}).get("sector_name") in FINANCIAL
    parts = (sheet.get("derived_metrics") or {}).get("net_debt_parts")
    ratio, bridge = (cash.get("conversion") or {}).get("latest") or {}, (cash.get("reconciliation") or {}).get("cfo_bridge") or {}
    quarter, end = None, quarters.get("period")
    if _iso(end):
        ago, d = f"{int(end[:4]) - 1}{end[4:]}", date.fromisoformat(end)
        series = quarters.get("series") or {}
        quarter = {"quarter": f"Q{(d.month - 4) % 12 // 3 + 1} FY{(d.year + (d.month > 3)) % 100:02d}"}
        for key in ("sales", "net_profit"):
            quarter[key], quarter[f"{key}_year_ago"] = (series.get(key) or {}).get(end), (series.get(key) or {}).get(ago)
    return build(m, full.get("scores"), full.get("peers"), full.get("risks"), lender=lender, quarter=quarter, borrowings=None if lender else borrowings_on_file(db, full["stock_id"], m.get("latest_fy")),
                 balance={**parts, "date": sheet["period"]} if parts and _iso(sheet.get("period")) else None,
                 conversion={"cfo_to_profit_before_working_capital_changes_pct": ratio.get("ratio_pct"), "profit_before_working_capital_changes": bridge.get("operating_profit"), "fiscal_year_end": cash["period"]} if ratio.get("ratio_pct") is not None and _iso(cash.get("period")) else None,
                 call=talk.get("guidance"))


def on_file(db, stock_id: str, metrics: dict | None, scores: dict | None, peers: dict | None, risks: list | None, sector: str | None, extra: dict | None = None) -> list[Fact]:
    """The facts of a run in progress, or of a report opened in the app, from the database."""
    from app.fundamental.calculations.financial_companies import FINANCIAL
    from app.fundamental.interpretation.concall_report_data import build_concall_report_data
    from app.fundamental.pipeline import ai_context

    extra, lender = extra or {}, sector in FINANCIAL
    return build(metrics, scores, peers, risks, lender=lender, quarter=extra.get("latest_quarter") or ai_context.latest_quarter_block(db, stock_id),
                 borrowings=None if lender else borrowings_on_file(db, stock_id, (metrics or {}).get("latest_fy")), balance=None if lender else balance_on_file(db, stock_id),
                 conversion=None if lender else extra.get("cash_flow") or ai_context.cash_flow_block(db, stock_id), call=build_concall_report_data(db, stock_id).get("guidance"))
