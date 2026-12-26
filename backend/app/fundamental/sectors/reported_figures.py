"""Industry figures the app already holds, put where the industry framework looks for them (23 Dec 2026).

The Sector section said "not measured" for bad loans, capital, occupancy or volumes that stood elsewhere in the same report.
Four places are read, best first, and a figure is stored in the ledger only when nothing as recent is there yet:

  1. the company's own presentation tables, read each quarter (`company_kpis`): its whole-company rows, or failing those the
     rows for its standalone or Indian business, which is then said;
  2. measures quoted from its filings by the deep report (`bie_facts`, sector_kpi), with the quote verified there;
  3. the "Key Ratios" of Screener's company overview, which state their own year;
  4. for a lender, arithmetic on its filed statements: loan growth, credit cost and cost-to-income.

Every pattern names the measure at the start of the label, every value must be in a possible range, and guidance
("FY27 Guidance: NIM 12.8-13.2%") is never read as a result. Growth is worked out only from two figures of one table a year
apart. Nothing is estimated."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.fundamental.bie.latest import LATEST_FILED
from app.fundamental.calculations.financial_companies import LENDERS
from app.fundamental.calculations.period_labels import KINDS, quarter_before, when, year_before
from app.fundamental.consolidated import choose, read
from app.fundamental.sectors.plausibility import problem
from app.infrastructure.database import metric_store
from app.logger import logger

@dataclass(frozen=True)
class Level:
    name: str               # matches the start of the company's own label
    low: float
    high: float
    unit: str = "%"
    not_for: str = r"$^"    # labels that look alike and are not it


@dataclass(frozen=True)
class Growth:
    name: str
    years: int = 1
    flow: bool = True       # an amount over a period: one month is not compared, and the quarter comes before the half-year


_LOANS = r"(?:total |closing |gross |consolidated |overall )*(?:aum|assets under management|loan (?:book|portfolio)|gross loan portfolio|net advances|advances)\b"
LEVELS: dict[str, Level] = {
    "gross_npa": Level(r"gnpa|gross npas?|gross non[- ]?performing assets?|gross stage ?(?:3|iii)|gs ?3", 0, 40, not_for=r"amount|provision|₹|\bcr\b"),
    "net_npa": Level(r"nnpa|net npas?|net non[- ]?performing assets?|net stage ?(?:3|iii)|ns ?3", 0, 25, not_for=r"amount|provision|₹|\bcr\b"),
    "provision_coverage_ratio": Level(r"pcr|provision coverage", 15, 130),
    "capital_adequacy_ratio": Level(r"(?:total |overall )?(?:crar\b|car\b|capital adequacy)", 8, 120, not_for=r"tier"),
    "nim": Level(r"nims?\b|net interest margins?", 0.3, 25),
    "cost_to_income_ratio": Level(r"cost[ -]?(?:to|/)[ -]?income", 5, 150),
    "credit_cost": Level(r"(?:net |annuali[sz]ed )?credit costs?", -1, 20, not_for=r"₹|amount|\bcr\b|non[- ]?annuali|un-?annuali"),
    "collection_efficiency": Level(r"(?:overall |total )?collection efficiency", 50, 110),
    "cost_of_borrowing": Level(r"(?:weighted average |average |avg\.? )?cost of (?:borrowings?|funds)", 3, 16, not_for=r"incremental|marginal"),
    "solvency_ratio": Level(r"solvency", 0.5, 10, "x"),
    "vnb_margin": Level(r"(?:vnb|vonb|new business|value of new business)[^a-z]*margin", 0, 60),
    "persistency_13m": Level(r"13(?:th)?[ -]?month.*persisten|persisten.*13", 30, 100),
    "occupancy_rate": Level(r"(?:average |avg\.? |overall )?occupancy", 10, 100),
    "arr": Level(r"arr\b|adr\b|average (?:room|daily) rate|average room rent", 1000, 100_000, "₹"),
    "revpar": Level(r"revpar|revenue per available room", 500, 80_000, "₹"),
    "sssg": Level(r"sssg|same[- ]store sales|like[- ]for[- ]like|lfl", -40, 60, not_for=r"margin|ebitda|revpar|occupancy"),
    "grm": Level(r"(?:average |avg\.? )?(?:grm|gross refining margin)", -10, 50, "$/bbl"),
    "capacity_utilization": Level(r"(?:overall |average )?capacity utili[sz]ation", 5, 130),
    "utilization_pct": Level(r"(?:overall |average )?capacity utili[sz]ation", 5, 130),
    "rd_to_revenue_pct": Level(r"r&d (?:spend|expenses?|expenditure|investments?|cost)?.*(?:%|of (?:sales|revenue))", 0, 60),
    "market_share": Level(r"(?:domestic |overall |total )?market share$", 0.1, 100),
    "plf": Level(r"(?:coal |thermal |average )?(?:plf|plant load factor)", 5, 110),
    "ebitda_per_tonne": Level(r"(?:operating |blended )?ebitda\s*(?:/|per)\s*(?:mt|t|ton|tonne)\b", -5_000, 40_000, "₹"),
    "volume_growth_yoy": Level(r"(?:underlying |overall |sales |domestic |total )*volume growth", -60, 100),
}
GROWTHS: dict[str, Growth] = {
    "aum_growth_3y": Growth(_LOANS, 3, flow=False),
    "aum_growth_yoy": Growth(r"(?:mutual fund |total |closing )?(?:qaaum|quarterly average aum|average aum|aum)$", flow=False),
    "gwp_growth": Growth(r"gross written premium|gwp\b"),
    "volume_growth_yoy": Growth(r"(?:total |domestic |overall |consolidated )*(?:sales?|cement|clinker|paper|vehicle|tractor) ?(?:sales? )?volumes?"),
    "production_volume_growth": Growth(r"(?:total |crude steel |saleable steel |coal |hot metal )*(?:production|deliver(?:y|ies))"),
    "store_count_growth": Growth(r"(?:total |number of |no\.? of )*stores?(?: count)?$", flow=False),
    "collections_growth_yoy": Growth(r"(?:total |customer |gross )*collections?$"),
    "order_inflow_growth": Growth(r"(?:total |group )*order (?:inflows?|intake)"),
}
# measures the deep report quotes from filings -> the framework's name for them
_FILED = {"gross_bad_loans": "gross_npa", "net_bad_loans": "net_npa", "cost_of_funds": "cost_of_borrowing", "rd_share": "rd_to_revenue_pct",
          "capital_ratio": "capital_adequacy_ratio", "interest_margin": "nim", "volume_growth": "volume_growth_yoy", "sales_bookings": "pre_sales_value",
          "occupancy_hotel": "occupancy_rate", "room_rate": "arr", "revpar": "revpar", "refining_margin": "grm", "new_business_margin": "vnb_margin",
          "persistency_13m": "persistency_13m", "solvency": "solvency_ratio"}
_WHOLE_COMPANY = ("company", "consolidated", "overall", "total", "group")
_MAIN_BUSINESS = ("standalone", "india", "domestic", "india operations", "india business", "domestic business")
_PERCENT = re.compile(r"%|percent|per cent", re.I)
_FILED_WITH_YEAR_BEFORE = {"production": "production_volume_growth", "sales_volume": "volume_growth_yoy"}
_WHOLE_YEAR = {"pre_sales_value"}           # an amount judged against yearly levels: a quarter's bookings are not
_BY_BRAND = {"store_count_growth": 0.9}     # counted brand by brand: the brands must make up this share of the stated total


@dataclass(frozen=True)
class Figure:
    metric: str
    value: float
    period: date
    unit: str
    source: str             # ledger source tag
    document: str           # what the reader is told
    raw: str
    calculated: bool = False


def _label(name: str) -> str:
    """"Standalone RevPAR (₹)" -> "revpar": the segment column already says whose figure it is."""
    plain = re.sub(r"\s+", " ", re.sub(r"\([^)]*\)", " ", name or "")).strip().lower()
    return re.sub(r"^(?:standalone|consolidated|consol\.?|reported)\s+", "", plain)


def _fits(level: Level, name: str, unit: str | None, value: float) -> float | None:
    label = _label(name)
    if not re.match(level.name, label, re.I) or re.search(level.not_for, f"{name} {unit or ''}", re.I):
        return None
    if level.unit == "%" and unit and not _PERCENT.search(unit):
        return None
    if level.unit == "x" and (unit and _PERCENT.search(unit) or value > 20):
        value /= 100
    if level.unit == "₹" and abs(value) < 100:
        return None         # printed in thousands or crores, not in rupees
    return value if level.low <= value <= level.high else None


def _from_presentations(db: Session, stock_id: str) -> list[Figure]:
    rows = db.execute(text(
        "select k.metric, k.unit, k.period, k.value, k.section, k.page, lower(k.segment), lower(s.company_name), lower(s.symbol) from company_kpis k "
        "join stocks s on s.id = k.stock_id where k.stock_id = :s"), {"s": stock_id}).all()
    today, whole, main = date.today(), [], []
    company = re.sub(r"\b(?:ltd|limited)\b\.?|[^a-z0-9 ]", "", rows[0][7]).strip() if rows else ""
    brands: dict[tuple[str, str], dict[str, dict[date, float]]] = {}
    for metric, unit, period, value, section, page, segment, _, symbol in rows:
        at = when(period)
        if at is None or at[1] > today or value is None:
            continue
        row = (metric, unit, period, at, float(value), section, page, segment)
        if segment in _WHOLE_COMPANY or segment in (company, symbol):
            whole.append(row)
        elif segment in _MAIN_BUSINESS or segment == f"{company} india":
            main.append(row)
        brands.setdefault((_label(metric), (unit or "").strip().lower()), {}).setdefault(segment, {})[at[1]] = float(value)
    out = _figures(whole, "")
    have = {f.metric for f in out}
    out += [f for f in _figures(main, " (the {segment} business, not the whole company)") if f.metric not in have]
    out += _added_up(brands, {f.metric for f in out})
    return out


def _figures(rows: list[tuple], note: str) -> list[Figure]:
    out: list[Figure] = []
    tables: dict[tuple[str, str, str], dict[tuple[str, date], tuple[float, str]]] = {}
    for metric, unit, period, at, value, section, page, segment in rows:
        where = f"Company presentation: {section}, page {page}{note.format(segment=segment)}"
        for mid, level in LEVELS.items():
            if (v := _fits(level, metric, unit, value)) is not None:
                out.append(Figure(mid, v, at[1], level.unit, "NSE_INVESTOR_PRESENTATION", where, f"{metric}: {value:g} {unit or ''} ({period})"))
        tables.setdefault((_label(metric), (unit or "").strip().lower(), segment), {})[at] = (value, where)
    for (name, unit, _), points in tables.items():
        for mid, growth in GROWTHS.items():
            if not re.match(growth.name, name, re.I) or _PERCENT.search(unit):
                continue
            for (kind, end), (now, where) in sorted(points.items(), key=lambda p: KINDS.index(p[0][0])):
                if growth.flow and kind == "AT":
                    continue
                then = points.get((kind, year_before(end, growth.years)))
                pct = _growth(then[0] if then else None, now, growth.years)
                if pct is not None:
                    out.append(Figure(mid, pct, end, "%", "NSE_INVESTOR_PRESENTATION", where,
                                      f"{name}: {then[0]:g} to {now:g} {unit}, {growth.years} year(s)", calculated=True))
    # a presentation gives the occupancy and the revenue per available room, and leaves the room rate to the reader
    by = {(f.metric, f.period): f for f in out}
    for (metric, end), revpar in list(by.items()):
        filled = by.get(("occupancy_rate", end))
        if metric == "revpar" and filled and ("arr", end) not in by:
            rate = revpar.value / (filled.value / 100)
            if LEVELS["arr"].low <= rate <= LEVELS["arr"].high:
                out.append(Figure("arr", round(rate), end, "₹", revpar.source, revpar.document, f"{revpar.value:g} ÷ {filled.value:g}% occupancy", calculated=True))
    return out


def _growth(then: float | None, now: float, years: int = 1) -> float | None:
    if then is None or then <= 0 or now <= 0:
        return None
    pct = ((now / then) ** (1 / years) - 1) * 100
    return round(pct, 1) if -80 <= pct <= 300 else None


def _added_up(brands: dict[tuple[str, str], dict[str, dict[date, float]]], have: set[str]) -> list[Figure]:
    """Growth in a count the company gives brand by brand (Westside and Zudio), used only when the brands with both years make up
    nearly all of the total it states."""
    out: list[Figure] = []
    for mid, share in _BY_BRAND.items():
        for (name, unit), by_segment in brands.items():
            if mid in have or not re.match(GROWTHS[mid].name, name, re.I):
                continue
            total: dict[date, float] = {}
            for segment in _WHOLE_COMPANY:
                total |= by_segment.get(segment, {})
            for end, stated in total.items():
                parts = {s: p for s, p in by_segment.items() if s not in _WHOLE_COMPANY + _MAIN_BUSINESS and end in p and year_before(end) in p}
                now, then = sum(p[end] for p in parts.values()), sum(p[year_before(end)] for p in parts.values())
                pct = _growth(then, now)
                if pct is not None and stated * share <= now <= stated * 1.001:
                    out.append(Figure(mid, pct, end, "%", "NSE_INVESTOR_PRESENTATION", f"Company presentation: {', '.join(s.title() for s in parts)}",
                                      f"{name}: {then:g} to {now:g}", calculated=True))
    return out


def _from_filings(db: Session, stock_id: str) -> list[Figure]:
    """`period_end` of these facts is the day of the filing: they describe the quarter that ended before it, or the whole year
    where the sentence says so."""
    out: list[Figure] = []
    for key, value, unit, filed, kind, before in db.execute(text(
            "select distinct on (key, period_end) key, value_num, unit, period_end, attributes->>'period_kind', attributes->>'year_before' from bie_facts where company_id = :s "
            "and fact_type = 'sector_kpi' and value_num is not null and verification_status = 'VERIFIED' order by key, period_end desc, created_at desc"), {"s": stock_id}):
        mid = _FILED.get(key)
        if mid is None and before and (pct := _growth(float(before), float(value))) is not None:
            mid, value, unit = _FILED_WITH_YEAR_BEFORE.get(key), pct, "%"
        if mid is None or filed is None or mid in _WHOLE_YEAR and kind != "year":
            continue
        quarter, v, level = quarter_before(filed), float(value), LEVELS.get(mid)
        if (filed - quarter).days > 75 or level is not None and not level.low <= v <= level.high or mid in _WHOLE_YEAR and quarter.month != 3:
            continue
        out.append(Figure(mid, v, quarter, level.unit if level else unit or "", "NSE_COMPANY_DISCLOSURE", f"Company filing with NSE, {filed:%d %b %Y}", f"{key}: {v:g} {unit or ''}"))
    # "GNPA improved to 3.26%" is the company and "NNPA improved to 0.07%" two pages on is a subsidiary (Muthoot Finance)
    gross = {f.period: f.value for f in out if f.metric == "gross_npa"}
    return [f for f in out if not (f.metric == "net_npa" and f.value < 0.1 * gross.get(f.period, 0))]


_GUIDANCE = re.compile(r"guidance|outlook|focus|target|expect|\baims?\b|\bplans?\b", re.I)
def from_overview(key_points: str | None) -> list[Figure]:
    """The ratios stated in Screener's overview: "GNPA: 2.15% in FY26 vs 2.47% in FY25", or under a heading that gives the
    year ("Key Ratios - FY26: GNPA: 3.17%"). A ratio with no year, or under a guidance heading, is not read."""
    flat = re.sub(r"\[\d+\]|\*\*", " ", key_points or "").replace("Annualized", "annualised")
    out: list[Figure] = []
    for block in re.split(r"\n\s*\n", flat):
        head = block.strip().split("\n", 1)[0].strip()
        if _GUIDANCE.search(head[:60]):
            continue
        of_heading = when(m.group(0)) if len(head) < 60 and (m := re.search(r"(?:q[1-4]|h1|9m)?\s*fy\s*\d{2,4}", head, re.I)) else None
        body = re.sub(r"\s+", " ", block)
        for mid, level in LEVELS.items():
            if level.unit not in ("%", "x"):
                continue
            pattern = (r"(?:^|[\s:-])(?P<label>(?:" + level.name + r")(?:[ a-z]{0,12})?(?:\s*\([^)]{1,30}\))?)\s*:\s*(?P<num>-?\d[\d,]*(?:\.\d+)?)\s*(?P<sign>%|x)"
                       r"(?:\s*(?:in|as of|as on)\s+(?P<at>(?:[a-z0-9]+\s+)?fy\s*\d{2,4}))?")
            for m in re.finditer(pattern, body, re.I):
                at = when(m["at"]) if m["at"] else of_heading
                v = _fits(level, m["label"], m["sign"], float(m["num"].replace(",", "")))
                if at is None or v is None or at[1] > date.today():
                    continue
                out.append(Figure(mid, v, at[1], level.unit, "SCREENER", "Screener's company overview", m.group(0).strip(" :-")[:120]))
                break       # the first mention is the latest year; the "vs" figure after it is the year before
    return out


def _from_statements(db: Session, stock_id: str) -> list[Figure]:
    """A lender's loan growth, credit cost and cost-to-income from its results filed with NSE, latest full year."""
    rows = db.execute(text(
        "select distinct on (statement_type, key, period_end) statement_type, key, period_end, value_num from bie_facts where company_id = :s "
        "and fact_type = 'financial' and coalesce(dimension, '') = '' and value_num is not null and verification_status = 'VERIFIED' "
        "and ((key in ('Income', 'Expenses', 'FinanceCosts', 'ImpairmentOnFinancialInstruments') and period_type = 'FY') or (key = 'Loans' and period_type = 'INSTANT')) "
        f"order by statement_type, key, period_end, {LATEST_FILED}"), {"s": stock_id}).all()
    ends: dict[str, list[str]] = {}
    for st, key, end, _ in rows:
        if key == "Income":
            ends.setdefault(st, []).append(end.isoformat())
    basis = choose(ends)
    book: dict[str, dict[date, float]] = {}
    for st, key, end, value in rows:
        if st == basis:
            book.setdefault(key, {})[end] = float(value)
    years = sorted(set(book.get("Income", {})) & set(book.get("Expenses", {})) & set(book.get("FinanceCosts", {})))
    if not years:
        return []
    fy, out = years[-1], []
    loans, lost = book.get("Loans", {}), book.get("ImpairmentOnFinancialInstruments", {}).get(fy)
    filed = f"Results filed with NSE for the year to {fy:%d %b %Y} ({basis.lower()})"

    def add(mid: str, value: float, how: str) -> None:
        level = LEVELS.get(mid)
        if level is None or level.low <= value <= level.high:
            out.append(Figure(mid, round(value, 2), fy, "%", "CALCULATED", f"{filed}: {how}", how, calculated=True))

    before = {n: loans.get(year_before(fy, n)) for n in (1, 3)}
    if loans.get(fy) and before[3]:
        add("aum_growth_3y", ((loans[fy] / before[3]) ** (1 / 3) - 1) * 100, "growth a year in loans over three years")
    if lost is not None and loans.get(fy) and before[1]:
        add("credit_cost", lost / ((loans[fy] + before[1]) / 2) * 100, "impairment on loans ÷ average loans")
    net_income = book["Income"][fy] - book["FinanceCosts"][fy]
    if lost is not None and net_income > 0:
        add("cost_to_income_ratio", (book["Expenses"][fy] - book["FinanceCosts"][fy] - lost) / net_income * 100,
            "operating expenses, before impairment, ÷ income after finance costs")
    return out


# Already in the report from Screener or NSE, or not about the business: not repeated as "the company's own measures". Above all a
# company's own ROCE, which is not the one this app prints.
_ELSEWHERE = re.compile(r"revenue|turnover|income|sales value|ebit|\bpat\b|\bpbt\b|profit|margin|\beps\b|earnings|net worth|equity|capital employed|\bro[aceni]{1,3}\b|return on|"
                        r"borrowing|debt|cash|tax|dividend|depreciation|interest|expense|cost of|finance|working capital|receivable|payable|inventory|current ratio|"
                        r"ebidta|networth|gross block|cap ?ex|capital emp|sg&a|\bo[pc][mf]\b|gpm|ppop|segment result|% of nr|composition|sales mix|closing rate|average rate|exchange rate|"
                        r"contribution$|loans?$|asset turn|book value|^total$|^(?:north|south|east|west|central|others?)$|content cost|"
                        r"share price|market cap|valuation|\bcsr\b|women|gender|employee|emission|ghg|renewable|green|water|waste|energy|carbon|sapling|safety|training|beneficiar|"
                        r"\bindex\b|industry|gdp|population|patent|award|rating|guidance|target|outlook|holding", re.I)


def headline_measures(db: Session, stock_id: str, limit: int = 6) -> list[dict]:
    """The operating measures a company sets beside last year's in its latest presentation: {label, unit, period, value, year_ago,
    section, page}, in the order the company prints them."""
    rows = db.execute(text(
        "select k.metric, k.unit, k.period, k.value, k.section, k.page, lower(k.segment), lower(s.symbol) from company_kpis k join stocks s on s.id = k.stock_id "
        "where k.stock_id = :s and k.value is not null order by k.page, k.id"), {"s": stock_id}).all()
    tables: dict[tuple[str, str], dict] = {}
    for metric, unit, period, value, section, page, segment, symbol in rows:
        at = when(period)
        if at is None or at[1] > date.today() or segment not in _WHOLE_COMPANY + (symbol,) or _ELSEWHERE.search(f"{metric} {section or ''}"):
            continue
        t = tables.setdefault((_label(metric), (unit or "").lower()), {"label": metric, "unit": unit, "section": section, "page": page, "points": {}})
        t["points"].setdefault(at, float(value))
    out, seen = [], set()
    latest = max((end for t in tables.values() for _, end in t["points"]), default=None)
    for t in tables.values():
        (kind, end), value = max(t["points"].items(), key=lambda p: (p[0][1], -KINDS.index(p[0][0])))
        before = t["points"].get((kind, year_before(end)))
        if before is not None and latest and (latest - end).days < 100 and (value, before) not in seen:
            seen.add((value, before))       # "Combined ratio" and "CoR" on two pages
            out.append({"label": t["label"], "unit": t["unit"], "period": end.isoformat(), "value": value, "year_ago": before, "section": t["section"], "page": t["page"]})
    return out[:limit]


_TO_CRORE = ((r"lakh\s*cr", 1e5), (r"\b(?:tn|trillion)\b", 1e5), (r"\b(?:bn|billion)\b", 100.0), (r"\bcr", 1.0), (r"\b(?:mn|million)\b", 0.1))


def _fee_yield(db: Session, stock_id: str) -> list[Figure]:
    """An asset manager's fees on what it manages: a quarter's sales, times four, on that quarter's average assets."""
    assets: dict[date, float] = {}
    for metric, unit, period, value, segment, symbol in db.execute(text(
            "select k.metric, k.unit, k.period, k.value, lower(k.segment), lower(s.symbol) from company_kpis k join stocks s on s.id = k.stock_id "
            "where k.stock_id = :s and k.metric ~* 'qaaum|average aum'"), {"s": stock_id}):
        at, scale = when(period), next((k for pattern, k in _TO_CRORE if re.search(pattern, unit or "", re.I)), None)
        if at and scale and at[0] in ("Q", "AT") and segment in _WHOLE_COMPANY + (symbol,) and re.match(GROWTHS["aum_growth_yoy"].name, _label(metric)):
            assets.setdefault(at[1], float(value) * scale)
    sales = read(db, stock_id, "qtr_sales").values.get("qtr_sales", {})
    out = []
    for end, managed in assets.items():
        if (fees := sales.get(end.isoformat())) and managed > 0 and 2 <= (bps := fees * 4 / managed * 1e4) <= 300:
            out.append(Figure("revenue_yield_bps", round(bps, 1), end, "bps", "CALCULATED", "Sales from Screener on average assets from the company's presentation",
                              f"sales of ₹{fees:g} Cr x 4 on ₹{managed:g} Cr", calculated=True))
    return out


def _largest_segment(db: Session, stock_id: str) -> list[Figure]:
    """The share of the largest business in the segment table of the year's results."""
    from app.fundamental.calculations.business_segments import NSE, yearly

    found = yearly(db, stock_id)
    if found["source"] != NSE or not found["years"]:
        return []
    end, rows = list(found["years"].items())[-1]
    total = sum(r["revenue"] for r in rows)
    how = f"{rows[0]['name']} ÷ the sum of {len(rows)} segments"
    return [Figure("segment_revenue_concentration_pct", round(rows[0]["revenue"] / total * 100, 1), date.fromisoformat(end), "%", "CALCULATED",
                   f"Segment table in the results filed with NSE for the year to {end}: {how}", how, calculated=True)] if len(rows) > 1 else []


def collect(db: Session, stock_id: str, sector_name: str) -> dict[str, Figure]:
    """The best figure per framework measure: the most recent, and for one period the first source in the module's list."""
    key_points = db.execute(text("select key_points from company_summary where company_id = :s"), {"s": stock_id}).scalar()
    sources = [_from_presentations(db, stock_id), _from_filings(db, stock_id), from_overview(key_points)]
    if sector_name in LENDERS and sector_name != "Banks":
        sources.append(_from_statements(db, stock_id))
    if sector_name == "Diversified":
        sources.append(_largest_segment(db, stock_id))
    if sector_name == "Asset Management":
        sources.append(_fee_yield(db, stock_id))
    best: dict[str, Figure] = {}
    for rank, figures in enumerate(sources):
        for f in figures:
            held = best.get(f.metric)
            # a company's own figure is not displaced by our arithmetic for a slightly later date
            if held is None or (f.period > held.period and not (f.calculated and f.source == "CALCULATED" and (f.period - held.period).days < 200)):
                best[f.metric] = f
    return best


def fill(db: Session, stock_id: str, sector_name: str, metric_ids: list[str]) -> list[str]:
    """Store what `metric_ids` still lacks. A usable ledger figure for the same or a later period is left alone. Returns the ids stored."""
    stored = []
    for mid, f in collect(db, stock_id, sector_name).items():
        if mid not in metric_ids:
            continue
        on_file = metric_store.get_latest_period_value(db, stock_id, mid)      # what the framework would read today
        usable = on_file is not None and on_file.confidence in ("HIGH", "MEDIUM") and problem(db, mid, on_file) is None
        if usable and on_file.period >= f.period.isoformat():
            continue
        row = metric_store.insert_metric_value(
            db, company_id=stock_id, metric_key=mid, period=f.period.isoformat(), value=f.value, unit=f.unit,
            statement_type=on_file.statement_type if on_file is not None else "CONSOLIDATED",       # the side its readers look at
            source=f.source, source_tier=2 if f.source in ("SCREENER", "CALCULATED") else 1,
            reported_or_calculated="CALCULATED" if f.calculated else "REPORTED", confidence="MEDIUM",
            calculation_formula=f.raw[:240] if f.calculated else None, source_document=f.document[:240], raw_reported_value=f.raw[:240])
        if row is not None:
            stored.append(mid)
    if stored:
        logger.info("industry figures filled from what is on file", stock_id=stock_id, metrics=stored)
    return stored
