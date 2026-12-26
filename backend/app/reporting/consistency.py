"""The report-wide cross-check (user, 26 Dec 2026): every figure the report prints in more than one place, compared before the PDF is made.

It is built from the list of what is printed: each place has its block on the page (the section's id), the raw figure and the text printed
there. `tests/reporting/test_printed_places.py` draws the page and looks each of them up, so the list is of the page and not of the data.
No model, nothing is changed.

A figure's identity is its period, its basis (consolidated or not) and its definition; a close and a last trade are two definitions of
"price". Only places with one identity are compared, and they agree when they are the same figure at the precision both are held at: a price
to the paisa, Screener's crores to the crore. There is no allowance in percent (one of 0.5% let a last trade of ₹1,490.00 pass as the close
of ₹1,496.50, FA-2026-000149).

  SAME             every place with one identity agrees
  DIFFERENT        one identity, two values: a fault; logged with its blocks
  NOT_COMPARABLE   no two places have the same identity; `why` names what differs
  ONE_PLACE        printed once

The counts are of identities, not of names: `repeated` = printed in two places or more, `matches` + `discrepancies` = `repeated`;
`incomparable` = names printed with more than one identity; `single` = printed once under a name of its own."""
from __future__ import annotations

import re
from datetime import date

from app.fundamental.calculations.display import half_up, shown
from app.logger import logger

VERSION = 2
CLOSE, LAST_TRADE = "NSE official close", "last trade"


def _num(v) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return float(v) if v == v else None


def _period(p) -> str | None:
    """"FY2026" and "2026-03-31" are one period. Left as it is when it is neither."""
    if not p:
        return None
    s = str(p)
    if s.upper().startswith("FY") and s[2:].strip().isdigit():
        n = int(s[2:].strip())
        return f"{n if n > 99 else 2000 + n}-03-31"
    return s[:10]


def _day(p) -> str | None:
    """NSE writes "24-Dec-2026 16:00:00", the price store "2026-12-24"."""
    from app.prices.official_close import quote_day
    d = quote_day(p)
    return d.isoformat() if d else (str(p)[:10] if p else None)


# the working capital card names its own payable days when Screener's are not used
_CYCLE = {"excludes_payables": "receivable + inventory days, payables not taken off", "filed_payables": "receivable + inventory days − payable days from the company's own filing"}


def _inr(v: float, digits: int = 0) -> str:
    """₹12,40,766 as the page writes it."""
    whole, _, part = f"{abs(half_up(v, digits)):.{digits}f}".partition(".")
    head, last = whole[:-3], whole[-3:]
    grouped = ",".join([*re.findall(r"\d{1,2}(?=(?:\d\d)*$)", head), last]) if head else last
    return ("−" if half_up(v, digits) < 0 else "") + "₹" + grouped + (f".{part}" if part else "")


# how each kind of figure is printed
_AS = {"x": lambda v: shown(v, 2, "x"), "%": lambda v: shown(v, 1, "%"), "cr": lambda v: _inr(v) + " Cr", "₹": _inr, "₹.00": lambda v: "₹" + shown(v, 2), "days": lambda v: shown(v, 0, " days") if v == int(v) else shown(v, 2, " days"),
       "score": lambda v: shown(v, 1), None: lambda v: None}


class _Audit:
    def __init__(self) -> None:
        self.rows: list[dict] = []

    def add(self, figure: str, unit: str, places: list[tuple], *, digits: int) -> None:
        """`places`: (block, name of the place, value or the text printed, how it is printed, period, basis, source, definition). `digits`: the decimals the
        figure is held with in every source. A place without a value is left out: missing is never zero."""
        kept = []
        for block, name, raw, how, period, basis, source, definition in places:
            if isinstance(raw, str):        # a place that has only the printed text (the score's table)
                found = re.search(r"-?\d[\d,]*(?:\.(\d+))?", raw)
                value, held, text = (float(found[0].replace(",", "")), len(found[1] or ""), raw) if found else (None, 0, None)
            else:
                value, held = _num(raw), digits
                text = None if value is None else _AS[how](value)
            if value is not None:
                kept.append({"block": block, "place": name, "value": round(value, 4), "digits": min(held, digits), "shown": text, "unit": unit, "period": _period(period), "basis": basis, "source": source, "formula": definition})
        same: dict[tuple, list[dict]] = {}
        for place in kept:
            same.setdefault((place["period"], place["basis"], place["formula"]), []).append(place)
        groups = [{"period": k[0], "basis": k[1], "formula": k[2], "places": len(g), "agree": _agree(g) if len(g) > 1 else None} for k, g in same.items()]
        wrong = [p for g in same.values() if len(g) > 1 and not _agree(g) for p in g]
        why = None
        if len(same) > 1:
            why = "not the same thing: " + ", ".join(name for name, key in (("period", 0), ("basis", 1), ("formula", 2)) if len({k[key] for k in same}) > 1) + " differ"
        if wrong:
            status, why = "DIFFERENT", "same period, basis and formula, two values: " + "; ".join(f"{w['place']} {w['value']:g}" for w in wrong)
        elif len(kept) < 2:
            status = "ONE_PLACE"
        elif all(g["places"] == 1 for g in groups):
            status = "NOT_COMPARABLE"
        else:
            status = "SAME"
        self.rows.append({"figure": figure, "unit": unit, "places": kept, "groups": groups, "status": status, "why": why})


def _agree(places: list[dict]) -> bool:
    """One figure, once each is rounded to the coarser of the two precisions they are held at."""
    ref = max(places, key=lambda p: p["digits"])
    for p in places:
        d = min(p["digits"], ref["digits"])
        if abs(p["value"] - ref["value"]) > 0.5 * 10 ** -d + 1e-6:
            return False
    return True


def _part(bundle: dict, name: str) -> dict:
    """One engine's answer as the page opens it (no statement type chosen)."""
    found = next((v for k, v in bundle.items() if (k.startswith(f"/{name}/") or k.endswith(f"/{name}")) and "?" not in k), None)
    return found if isinstance(found, dict) else {}


def _definition(price: dict) -> str:
    """A report's price is NSE's close unless it says otherwise."""
    return f"{LAST_TRADE}, {price.get('source') or 'source not saved'}" if price.get("price_kind") == "UNOFFICIAL" else CLOSE


def audit(full: dict, bundle: dict) -> dict:
    """`full`: the analysis as the page gets it. `bundle`: the engines' answers."""
    from app.fundamental.calculations.financial_companies import FINANCIAL

    m, scores, peers = full.get("metrics") or {}, full.get("scores") or {}, full.get("peers") or {}
    ci, info = full.get("company_info") or {}, (full.get("company_info") or {}).get("current_price") or {}
    if not isinstance(info, dict):
        info = {}
    sector = full.get("sector_analysis") or {}
    lender = sector.get("sector_name") in FINANCIAL
    key = {k.get("name"): k.get("value") for k in sector.get("key_metrics") or []}
    pli, bsi, cfi = _part(bundle, "pl-intelligence"), _part(bundle, "balance-sheet-intelligence"), _part(bundle, "cash-flow-intelligence")
    qi, charts, ctx, premium = _part(bundle, "quarterly-intelligence"), _part(bundle, "history-charts"), _part(bundle, "research-context"), _part(bundle, "premium")
    fy = _period(m.get("latest_fy"))
    basis = pli.get("statement_type") or m.get("roce_basis")
    roce_basis = m.get("roce_basis") or basis
    parts = full.get("score_breakdown") or {}
    in_table = {x.get("key"): x.get("value") for r in parts.get("rows") or [] for x in r.get("parts") or []}      # the score's table prints each measure as text
    a = _Audit()

    def cr(v):
        return None if _num(v) is None else v / 1e7

    def by(metric: str, screeners: str) -> str:
        """The definition behind a scored metric: Screener's statement line, or Yahoo's own version of it (reports made before 15 Nov 2026)."""
        return screeners if str((m.get("_metric_sources") or {}).get(metric) or "").upper().startswith("SCREENER") else f"{screeners}, by Yahoo Finance's lines"

    # ── the market's figures
    day, price_is = _day(info.get("session") or info.get("as_of")), _definition(info)
    rel, fair, deep = ctx.get("relative") or {}, ctx.get("fair_values") or {}, (ctx.get("deep") or {}).get("valuation") or {}
    line = ((premium.get("price_chart") or {}).get("1y") if isinstance(premium.get("price_chart"), dict) else None) or []
    a.add("Share price", "₹", [("er-summary", "Cover", info.get("price"), "₹.00", day, None, info.get("source"), price_is), ("er-summary", "Price chart, last day", (line[-1] if line else {}).get("close"), None, (line[-1] if line else {}).get("date"), None, "NSE daily file", CLOSE),
                               ("er-lenses", "Price against each method", deep.get("price"), "₹", deep.get("price_date"), None, "NSE", CLOSE), ("er-lenses", "Fair values", fair.get("price"), "₹", rel.get("as_of"), None, "NSE daily file", CLOSE),
                               ("er-position", "Technical position", rel.get("close") if ((ctx.get("technical") or {}).get("withheld") is None) else None, "₹", rel.get("as_of"), None, "NSE daily file", CLOSE)], digits=2)
    a.add("Market value", "₹ Cr", [("er-summary", "Cover", cr(ci.get("market_cap")), "cr", day, None, "NSE", "price × issued shares"), ("er-peer", "Peer table", cr(ci.get("market_cap")) if peers.get("peers") else None, "cr", day, None, "NSE", "price × issued shares"),
                                   ("er-valuation", "Behind the multiples", cr((ci.get("multiples_at") or {}).get("market_cap")), "cr", _day((ci.get("multiples_at") or {}).get("at")), None, "NSE", "price on the day the report was made × issued shares")], digits=0)
    a.add("P/E", "x", [("er-summary", "Cover", m.get("pe_ratio"), "x", "now", basis, "Screener", None), ("er-business", "Sector key metrics", key.get("pe_ratio"), "x", "now", basis, "Screener", None), ("er-score", "How the score is made", in_table.get("pe_ratio"), None, "now", basis, "Screener", None),
                       ("er-valuation", "Multiples", m.get("pe_ratio"), "x", "now", basis, "Screener", None), ("er-peer", "Peer table", m.get("pe_ratio") if peers.get("peers") else None, "x", "now", basis, "Screener", None)], digits=2)
    a.add("P/B", "x", [("er-valuation", "Multiples", m.get("pb_ratio"), "x", fy, basis, None, None), ("er-business", "Sector key metrics", key.get("pb_ratio"), "x", fy, basis, None, None), ("er-score", "How the score is made", in_table.get("pb_ratio"), None, fy, basis, None, None)], digits=2)
    a.add("EV / EBITDA", "x", [("er-valuation", "Multiples", m.get("ev_to_ebitda"), "x", fy, basis, None, None), ("er-business", "Sector key metrics", key.get("ev_to_ebitda"), "x", fy, basis, None, None), ("er-score", "How the score is made", in_table.get("ev_to_ebitda"), None, fy, basis, None, None)], digits=2)
    a.add("ROE", "%", [("er-financials", "Return cards", m.get("roe") if lender else None, "%", fy, basis, "Screener", None), ("er-business", "Sector key metrics", key.get("roe"), "%", fy, basis, "Screener", None), ("er-score", "How the score is made", in_table.get("roe"), None, fy, basis, "Screener", None)], digits=1)

    # ── the year's accounts
    year, side = pli.get("period"), pli.get("statement_type")
    cascade = (pli.get("cascade") or {}).get(year) or {}
    lines = {str(r.get("period_end") or r.get("period")): r for r in charts.get("sales_and_margins") or [] if isinstance(r, dict)}
    last_year = max((k for k, r in lines.items() if r.get("sales")), default=None)
    drawn = lines.get(last_year) or {}
    opm = drawn["operating_profit"] / drawn["sales"] * 100 if not lender and drawn.get("sales") and drawn.get("operating_profit") is not None else None
    structure, has_pl = pli.get("structure") or {}, bool(cascade or pli.get("margins"))
    a.add("Revenue, latest year", "₹ Cr", [("er-summary", "Cover", drawn.get("sales") if drawn.get("sales") else cr((m.get("revenue_series") or {}).get(m.get("latest_fy"))), "cr", last_year or fy, side or basis, "Screener", None), ("er-financials", "Sales and margin chart", drawn.get("sales"), None, last_year, side, "Screener", None),
                                           ("er-pl", "Corporate structure", structure.get("consolidated_revenue"), "cr", year, "CONSOLIDATED", "Screener", None)], digits=0)
    margins = pli.get("margins") or {}
    is_opm, is_npm = "operating profit ÷ sales", "net profit ÷ sales"
    peer_rows = bool(peers.get("peers"))
    a.add("EBITDA margin, latest year", "%", [("er-financials", "Return cards", opm, "%", last_year, side, None, is_opm), ("er-pl", "Margin quality", margins.get("ebitda_margin"), "%", year, side, None, is_opm), ("er-business", "Sector key metrics", key.get("ebitda_margin"), "%", fy, basis, None, by("ebitda_margin", is_opm)),
                                              ("er-score", "How the score is made", in_table.get("ebitda_margin"), None, fy, basis, None, by("ebitda_margin", is_opm)), ("er-peer", "Peer table", opm if peer_rows else None, "%", last_year, side, None, is_opm)], digits=1)
    a.add("Net margin, latest year", "%", [("er-pl", "Margin quality", margins.get("pat_margin"), "%", year, side, None, is_npm), ("er-financials", "Return cards", m.get("pat_margin") if lender else None, "%", fy, basis, None, by("pat_margin", is_npm)), ("er-business", "Sector key metrics", key.get("pat_margin"), "%", fy, basis, None, by("pat_margin", is_npm)),
                                           ("er-score", "How the score is made", in_table.get("pat_margin"), None, fy, basis, None, by("pat_margin", is_npm)), ("er-peer", "Peer table", m.get("pat_margin") if lender and peer_rows else None, "%", fy, basis, None, by("pat_margin", is_npm))], digits=1)

    # ── return on capital: Screener's one figure, and the split beside it
    # a lender's balance sheet has its own page, without returns on capital or debt against equity
    dm = {} if (bsi.get("archetype") or {}).get("classification") == "NOT_APPLICABLE" else bsi.get("derived_metrics") or {}
    bridge = dm.get("roce_bridge") or {}
    printed = "Screener's: (profit before tax + interest) ÷ average (net worth + borrowings)"
    peers_have = any(p.get("roce") is not None for p in peers.get("peers") or [])
    a.add("ROCE", "%", [("er-financials", "Return cards", m.get("roce"), "%", fy, roce_basis, "Screener", printed), ("er-bs", "Leverage and capital efficiency", m.get("roce") if dm else None, "%", fy, roce_basis, "Screener", printed), ("er-business", "Sector key metrics", key.get("roce"), "%", fy, roce_basis, "Screener", printed),
                        ("er-score", "How the score is made", in_table.get("roce"), None, fy, roce_basis, "Screener", printed), ("er-peer", "Peer table", m.get("roce") if peers_have and not lender else None, "%", fy, roce_basis, "Screener", printed),
                        ("er-bs", "EBIT margin × capital turnover", bridge.get("split"), "%", bridge.get("split_sheet"), bsi.get("statement_type"), "worked out", bridge.get("split_formula"))], digits=1)

    # ── cash
    fcf, ratios = (cfi.get("free_cash_flow") or {}).get("reconciliation") or {}, (cfi.get("free_cash_flow") or {}).get("ratios") or {}
    cash_side, cash_year = cfi.get("statement_type"), cfi.get("period")
    bridge_cfo = ((cfi.get("reconciliation") or {}).get("cash_bridge") or {}).get("cfo")
    a.add("Cash from operations", "₹ Cr", [("er-cf", "Cash from operations, checked", bridge_cfo, "cr", cash_year, cash_side, "Screener", None), ("er-cf", "Free cash flow card", fcf.get("cfo"), "cr", cash_year, cash_side, "Screener", None)], digits=0)
    a.add("Free cash flow", "₹ Cr", [("er-cf", "Free cash flow card", fcf.get("reported_fcf"), "cr", cash_year, cash_side, "Screener", fcf.get("definition") or "as Screener reports it"), ("er-cf", "Free cash flow card, without assets sold", fcf.get("computed_fcf"), "cr", cash_year, cash_side, "worked out", fcf.get("simple_definition") or "cash from operations − fixed assets bought")], digits=0)
    a.add("Free cash flow / profit", "%", [("er-financials", "Return cards", None if lender else m.get("fcf_to_pat"), "%", fy, basis, None, "free cash flow ÷ net profit"), ("er-cf", "Free cash flow card", (ratios.get("fcf_to_pat") or {}).get("value_pct"), "%", cash_year, cash_side, None, "free cash flow ÷ net profit"),
                                           ("er-business", "Sector key metrics", key.get("fcf_to_pat"), "%", fy, basis, None, "free cash flow ÷ net profit"), ("er-score", "How the score is made", in_table.get("fcf_to_pat"), None, fy, basis, None, "free cash flow ÷ net profit")], digits=1)
    a.add("Operating cash / profit", "%", [("er-financials", "Return cards", None if lender else m.get("cfo_to_pat"), "%", fy, basis, None, "cash from operations ÷ net profit"), ("er-cf", "Free cash flow card", (ratios.get("cfo_to_pat") or {}).get("value_pct"), "%", cash_year, cash_side, None, "cash from operations ÷ net profit"),
                                           ("er-score", "How the score is made", in_table.get("cfo_to_pat"), None, fy, basis, None, "cash from operations ÷ net profit")], digits=1)

    # ── the balance sheet: the year's end and September's sheet are two periods
    wc = bsi.get("working_capital") or {}
    measures = wc.get("measures") or {}
    sheet, sheet_side = bsi.get("period"), bsi.get("statement_type")
    cycle, wcd = _CYCLE.get(wc.get("ccc_payables_basis"), "receivable + inventory − payable days"), "all current items without cash, in days of sales"
    both = measures.get("cash_conversion_cycle") is not None and measures.get("working_capital_days") is not None
    a.add("Cash conversion cycle", "days", [("er-bs", "Working capital card", wc.get("ccc_latest"), "days", wc.get("latest_period"), sheet_side, "Screener", cycle), ("er-bs", "Two measures explained", measures.get("cash_conversion_cycle") if both else None, "days", measures.get("period"), sheet_side, "Screener", cycle),
                                            ("er-business", "Sector key metrics", key.get("cash_conversion_cycle"), "days", fy, basis, "Screener", cycle)], digits=0)
    a.add("Working capital days", "days", [("er-bs", "Two measures explained", measures.get("working_capital_days") if both else None, "days", measures.get("period"), sheet_side, "Screener", wcd), ("er-business", "Sector key metrics", key.get("working_capital_days"), "days", fy, basis, "Screener", wcd)], digits=0)
    a.add("Debt / equity", "x", [("er-business", "Sector key metrics", key.get("debt_to_equity"), "x", fy, basis, None, None), ("er-score", "How the score is made", in_table.get("debt_to_equity"), None, fy, basis, None, None), ("er-bs", "Leverage and capital efficiency", dm.get("debt_to_equity"), "x", sheet, sheet_side, None, None)], digits=2)
    ratio = (wc.get("current_ratio_series") or {}).get(wc.get("latest_period"))
    a.add("Current ratio", "x", [("er-bs", "Working capital card", ratio, "x", wc.get("latest_period"), sheet_side, None, None), ("er-score", "How the score is made", in_table.get("current_ratio"), None, fy, basis, None, None), ("er-business", "Sector key metrics", key.get("current_ratio"), "x", fy, basis, None, None)], digits=2)

    # ── the quarter
    now = qi.get("latest_quarter") or {}
    said = {r.get("key"): r for r in ((ctx.get("stated") or {}).get("rows") or [])}
    margin = (said.get("ebitda_margin_quarter") or {}).get("latest") or {}
    if now.get("sales"):
        # the page prints Screener's own rounded margin of the quarter (20.0), not the one worked out from its rounded crores (20.4)
        printed_opm = None if lender else ((qi.get("series") or {}).get("opm") or {}).get(qi.get("period"), now.get("opm"))
        a.add("Operating margin, latest quarter", "%", [("er-quarterly", "Margin trend", printed_opm, "%", qi.get("period"), qi.get("statement_type"), "Screener", "operating profit ÷ sales"), ("er-ownership", "As the company states it", f"{margin['value']}%" if margin.get("value") is not None else None, None, qi.get("period"), qi.get("statement_type"), "press release", "the company's own EBITDA margin")], digits=1)

    # ── the score, everywhere it is printed
    a.add("Overall score", "of 100", [("er-summary", "Cover", full.get("overall_score"), "score", None, None, None, None), ("er-score", "How the score is made", parts.get("overall"), "score", None, None, None, None), ("er-valuation", "Scoring section", scores.get("overall"), "score", None, None, None, None)], digits=1)
    for r in parts.get("rows") or []:
        a.add(f"{r.get('label')} score", "of 100", [("er-valuation", "Scoring section", scores.get(r.get("key")), "score", None, None, None, None), ("er-score", "How the score is made", r.get("score"), "score", None, None, None, None)], digits=1)

    different = [r for r in a.rows if r["status"] == "DIFFERENT"]
    for r in different:
        logger.error("cross-check: one figure, two values", analysis_id=full.get("id"), figure=r["figure"], blocks=[(p["block"], p["place"], p["value"]) for p in r["places"]])
    pairs = [g for r in a.rows for g in r["groups"] if g["places"] > 1]
    return {"version": VERSION, "status": "DIFFERENT" if different else "OK", "repeated": len(pairs), "matches": sum(g["agree"] for g in pairs), "discrepancies": sum(not g["agree"] for g in pairs), "different": [r["figure"] for r in different],
            "incomparable": [r["figure"] for r in a.rows if len(r["groups"]) > 1], "single": [r["figure"] for r in a.rows if r["status"] == "ONE_PLACE" and r["places"]], "rows": a.rows, "checked_on": date.today().isoformat()}


def said(c: dict) -> str:
    """One line for the reliability table, from the same count as the cross-check below it."""
    return f"{c['matches']} of {c['repeated']} figures printed more than once agree; {len(c['incomparable'])} names stand for more than one measure and are not counted" if c.get("version") == VERSION else ""


def put_in(full: dict, bundle: dict) -> dict:
    """The analysis with the cross-check of what is printed, and the reliability table's line made from the same count."""
    c = audit(full, bundle)
    quality = full.get("data_quality")
    if isinstance(quality, dict):
        rows = [p for p in quality.get("parts") or [] if p.get("key") != "formulas"]
        if c["repeated"]:
            rows.append({"key": "formulas", "label": "Repeated figures", "said": said(c), "level": "GOOD" if not c["discrepancies"] else "LOW"})
        quality = {**quality, "parts": rows}
    return {**full, "consistency": c, "data_quality": quality}


def for_analysis(db, analysis_id: str) -> dict | None:
    """The same audit for the pipeline's "Report check" step, on the engines alone (no news, calls or peers' prices)."""
    from app.fundamental.pipeline.analysis_in_hand import reporting_on
    from app.fundamental.pipeline.full_analysis_service import get_full_analysis_dict
    from app.routes.analysis.balance_sheet_intelligence import get_balance_sheet_intelligence
    from app.routes.analysis.cash_flow_intelligence import get_cash_flow_intelligence
    from app.routes.analysis.history_charts import get_history_charts
    from app.routes.analysis.pl_intelligence import get_pl_intelligence
    from app.routes.analysis.quarterly_intelligence import get_quarterly_intelligence

    full = get_full_analysis_dict(analysis_id, db)
    if not full:
        return None
    sid, bundle = full["stock_id"], {}
    with reporting_on(analysis_id):
        for name, fn, args in (("history-charts", get_history_charts, (sid,)), ("pl-intelligence", get_pl_intelligence, (sid, None)), ("balance-sheet-intelligence", get_balance_sheet_intelligence, (sid, None)),
                               ("cash-flow-intelligence", get_cash_flow_intelligence, (sid, None)), ("quarterly-intelligence", get_quarterly_intelligence, (sid, None))):
            try:
                bundle[f"/{name}/{sid}"] = fn(*args)
            except Exception as exc:  # noqa: BLE001 — a missing engine leaves its places out
                logger.warning("consistency audit: part unavailable", part=name, stock_id=sid, error=f"{type(exc).__name__}: {exc}"[:200])
    return audit(full, bundle)
