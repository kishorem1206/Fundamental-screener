"""The report-wide consistency audit (user, 26 Dec 2026): every figure the report prints in more than one place, with where it stands,
its unit, period, basis, source and formula, compared before the PDF is made.

`report_check.py` compares eight figures inside the analysis itself; this one reads the finished parts of the report, the same ones the
page is drawn from (`html_export_service.build_export_bundle`), so what is compared is what is printed. No model, nothing is changed.

Two figures are compared only when they are the same thing: same unit, period, basis and formula. Otherwise the audit says why they may
differ (NOT_COMPARABLE) and never calls it an error, and never makes them equal.

  SAME             every place that shows it agrees, within what rounding explains
  DIFFERENT        two places show the same thing with two values: a fault
  NOT_COMPARABLE   the places differ in period, basis or formula; `why` names which
  ONE_PLACE        shown once, or on file in one place only"""
from __future__ import annotations

from datetime import date

from app.logger import logger

_FY_END = (3, 31)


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


# the working capital card names its own payable days when Screener's are not used
_CYCLE = {"excludes_payables": "receivable + inventory days, payables not taken off", "filed_payables": "receivable + inventory days − payable days from the company's own filing"}


class _Audit:
    def __init__(self) -> None:
        self.rows: list[dict] = []

    def add(self, figure: str, unit: str, places: list[tuple], *, rel: float = 0.0, abs_: float = 0.0) -> None:
        """`places`: (where, value, period, basis, source, formula). A place without a value is left out: missing is never zero."""
        kept = [{"place": w, "value": round(v, 4), "unit": unit, "period": _period(p), "basis": b, "source": s, "formula": f}
                for w, raw, p, b, s, f in places if (v := _num(raw)) is not None]
        row = {"figure": figure, "unit": unit, "places": kept, "why": None}
        if len(kept) < 2:
            self.rows.append({**row, "status": "ONE_PLACE"})
            return
        same: dict[tuple, list[dict]] = {}
        for place in kept:
            same.setdefault((place["period"], place["basis"], place["formula"]), []).append(place)
        wrong = []
        for group in same.values():
            values = [g["value"] for g in group]
            if max(values) - min(values) > max(abs_, rel * max(abs(v) for v in values)) + 1e-9:
                wrong += group
        if wrong:
            status, why = "DIFFERENT", "same period, basis and formula, two values: " + "; ".join(f"{w['place']} {w['value']:g}" for w in wrong)
        elif len(same) > 1:
            status = "NOT_COMPARABLE"
            why = "not the same thing: " + ", ".join(name for name, key in (("period", 0), ("basis", 1), ("formula", 2)) if len({k[key] for k in same}) > 1) + " differ"
        else:
            status, why = "SAME", None
        self.rows.append({**row, "status": status, "why": why})


def _part(bundle: dict, name: str) -> dict:
    """One engine's answer as the page opens it (no statement type chosen)."""
    found = next((v for k, v in bundle.items() if (k.startswith(f"/{name}/") or k.endswith(f"/{name}")) and "?" not in k), None)
    return found if isinstance(found, dict) else {}


def audit(full: dict, bundle: dict) -> dict:
    """`full`: the analysis as the page gets it. `bundle`: the engines' answers. Returns {"status", "compared", "same", "different", "rows"}."""
    m, scores, peers = full.get("metrics") or {}, full.get("scores") or {}, full.get("peers") or {}
    ci, info = full.get("company_info") or {}, (full.get("company_info") or {}).get("current_price") or {}
    if not isinstance(info, dict):
        info = {}
    key = {k.get("name"): k.get("value") for k in (full.get("sector_analysis") or {}).get("key_metrics") or []}
    own = peers.get("company_metrics") or {}
    pli, bsi, cfi = _part(bundle, "pl-intelligence"), _part(bundle, "balance-sheet-intelligence"), _part(bundle, "cash-flow-intelligence")
    qi, charts, ctx = _part(bundle, "quarterly-intelligence"), _part(bundle, "history-charts"), _part(bundle, "research-context")
    fy = _period(m.get("latest_fy"))
    basis = pli.get("statement_type") or m.get("roce_basis")
    roce_basis = m.get("roce_basis") or basis
    a = _Audit()

    def cr(v):
        return None if _num(v) is None else v / 1e7

    # ── the market's figures
    a.add("Share price", "₹", [("Cover", info.get("price"), "now", "NSE", "NSE", None),
                               ("Relative returns", (ctx.get("relative") or {}).get("close"), "now" if _same_day(info.get("as_of"), (ctx.get("relative") or {}).get("as_of")) else (ctx.get("relative") or {}).get("as_of"), "NSE", "NSE bhavcopy", None),
                               ("Fair values", (ctx.get("fair_values") or {}).get("price"), "now" if _same_day(info.get("as_of"), (ctx.get("relative") or {}).get("as_of")) else (ctx.get("relative") or {}).get("as_of"), "NSE", "NSE bhavcopy", None)], rel=0.005)
    a.add("Market value", "₹ Cr", [("Cover", cr(ci.get("market_cap")), "now", "NSE", "NSE", None), ("Multiples", cr(m.get("market_cap")), "now", "NSE", "NSE", None)], rel=0.005)
    a.add("P/E", "x", [("Multiples", m.get("pe_ratio"), "now", basis, "Screener", None), ("Sector key metrics", key.get("pe_ratio"), "now", basis, "Screener", None),
                       ("Peer table", own.get("pe_ratio"), "now", basis, "Screener", None)], abs_=0.05)
    for name, k, unit in (("P/B", "pb_ratio", "x"), ("EV / EBITDA", "ev_to_ebitda", "x"), ("ROE", "roe", "%"), ("Net debt / EBITDA", "net_debt_to_ebitda", "x")):
        a.add(name, unit, [("Metrics", m.get(k), fy, basis, None, None), ("Sector key metrics", key.get(k), fy, basis, None, None), ("Peer table", own.get(k), fy, basis, None, None)], abs_=0.05)

    # ── the year's accounts
    year = pli.get("period")
    cascade = (pli.get("cascade") or {}).get(year) or {}
    side = pli.get("statement_type")
    lines = {str(r.get("period_end") or r.get("period")): r for r in charts.get("sales_and_margins") or [] if isinstance(r, dict)}
    chart = lines.get(str(year)) or {}
    growth = ctx.get("growth_mix") or {}
    a.add("Revenue, latest year", "₹ Cr", [("Summary card", cr((m.get("revenue_series") or {}).get(m.get("latest_fy"))), fy, basis, "Screener", None), ("Income cascade", cascade.get("revenue"), year, side, "Screener", None),
                                           ("Sales and margin chart", chart.get("sales"), year, side, "Screener", None), ("Growth bought and own", growth.get("revenue_cr"), growth.get("year") if str(growth.get("year") or "").upper().startswith("FY") else year, side, "Screener", None)], abs_=1.0)
    a.add("Net profit, latest year", "₹ Cr", [("Income cascade", cascade.get("pat"), year, side, "Screener", None), ("Metrics", cr((m.get("pat_series") or {}).get(m.get("latest_fy"))), fy, basis, "Screener", None),
                                              ("Cash ratios' denominator", (((cfi.get("free_cash_flow") or {}).get("ratios") or {}).get("fcf_to_pat") or {}).get("denominator"), cfi.get("period"), cfi.get("statement_type"), "Screener", None)], abs_=1.0)
    margins = pli.get("margins") or {}
    a.add("EBITDA margin, latest year", "%", [("Metrics", m.get("ebitda_margin"), fy, basis, None, "operating profit ÷ sales"), ("P&L section", margins.get("ebitda_margin"), year, side, None, "operating profit ÷ sales"),
                                              ("Sector key metrics", key.get("ebitda_margin"), fy, basis, None, "operating profit ÷ sales"), ("Peer table", own.get("ebitda_margin"), fy, basis, None, "operating profit ÷ sales")], abs_=0.1)
    a.add("PAT margin, latest year", "%", [("Metrics", m.get("pat_margin"), fy, basis, None, "net profit ÷ sales"), ("P&L section", margins.get("pat_margin"), year, side, None, "net profit ÷ sales"),
                                           ("Sector key metrics", key.get("pat_margin"), fy, basis, None, "net profit ÷ sales"), ("Peer table", own.get("pat_margin"), fy, basis, None, "net profit ÷ sales")], abs_=0.1)

    # ── return on capital: Screener's one figure, and the split beside it
    dm = bsi.get("derived_metrics") or {}
    bridge = dm.get("roce_bridge") or {}
    printed = "Screener's: (profit before tax + interest) ÷ average (net worth + borrowings)"
    last_roce = (charts.get("roce_history") or [{}])[-1] if charts.get("roce_history") else {}
    a.add("ROCE", "%", [("Metrics", m.get("roce"), fy, roce_basis, "Screener", printed), ("Balance sheet section", dm.get("roce"), fy, roce_basis, "Screener", printed), ("Sector key metrics", key.get("roce"), fy, roce_basis, "Screener", printed),
                        ("Peer table", own.get("roce"), fy, roce_basis, "Screener", printed), ("ROCE history", last_roce.get("roce") or last_roce.get("roce_pct"), last_roce.get("period_end") or last_roce.get("period") or fy, roce_basis, "Screener", printed),
                        ("EBIT margin × capital turnover", bridge.get("split"), bridge.get("split_sheet"), bsi.get("statement_type"), "worked out", bridge.get("split_formula"))], abs_=0.1)

    # ── cash
    fcf, ratios = (cfi.get("free_cash_flow") or {}).get("reconciliation") or {}, (cfi.get("free_cash_flow") or {}).get("ratios") or {}
    cash_side, cash_year = cfi.get("statement_type"), cfi.get("period")
    bridge_cfo = ((cfi.get("reconciliation") or {}).get("cash_bridge") or {}).get("cfo")
    a.add("Cash from operations", "₹ Cr", [("Metrics", cr(m.get("cfo_latest")), fy, basis, "Screener", None), ("Cash bridge", bridge_cfo, cash_year, cash_side, "Screener", None), ("Free cash flow card", fcf.get("cfo"), cash_year, cash_side, "Screener", None)], abs_=1.0)
    a.add("Free cash flow", "₹ Cr", [("Metrics", cr(m.get("fcf_latest")), fy, basis, "Screener", fcf.get("definition")), ("Free cash flow card", fcf.get("reported_fcf"), cash_year, cash_side, "Screener", fcf.get("definition")),
                                     ("Free cash flow card, without assets sold", fcf.get("computed_fcf"), cash_year, cash_side, "worked out", fcf.get("simple_definition"))], abs_=1.0)
    a.add("Free cash flow / profit", "%", [("Metrics", m.get("fcf_to_pat"), fy, basis, None, "free cash flow ÷ net profit"), ("Free cash flow card", (ratios.get("fcf_to_pat") or {}).get("value_pct"), cash_year, cash_side, None, "free cash flow ÷ net profit"),
                                           ("Sector key metrics", key.get("fcf_to_pat"), fy, basis, None, "free cash flow ÷ net profit"), ("Peer table", own.get("fcf_to_pat"), fy, basis, None, "free cash flow ÷ net profit")], abs_=0.6)
    a.add("Operating cash / profit", "%", [("Metrics", m.get("cfo_to_pat"), fy, basis, None, "cash from operations ÷ net profit"), ("Free cash flow card", (ratios.get("cfo_to_pat") or {}).get("value_pct"), cash_year, cash_side, None, "cash from operations ÷ net profit"),
                                           ("Peer table", own.get("cfo_to_pat"), fy, basis, None, "cash from operations ÷ net profit")], abs_=0.6)

    # ── the balance sheet: the year's end and September's sheet are two periods
    wc = bsi.get("working_capital") or {}
    measures = wc.get("measures") or {}
    sheet, sheet_side = bsi.get("period"), bsi.get("statement_type")
    a.add("Cash conversion cycle", "days", [("Metrics", m.get("cash_conversion_cycle"), fy, basis, "Screener", _CYCLE.get(wc.get("ccc_payables_basis"), "receivable + inventory − payable days")), ("Working capital card", wc.get("ccc_latest"), wc.get("latest_period"), sheet_side, "Screener", _CYCLE.get(wc.get("ccc_payables_basis"), "receivable + inventory − payable days")),
                                            ("Two measures explained", measures.get("cash_conversion_cycle"), measures.get("period"), sheet_side, "Screener", _CYCLE.get(wc.get("ccc_payables_basis"), "receivable + inventory − payable days"))], abs_=1.0)
    a.add("Working capital days", "days", [("Metrics", m.get("working_capital_days"), fy, basis, "Screener", "all current items without cash, in days of sales"), ("Two measures explained", measures.get("working_capital_days"), measures.get("period"), sheet_side, "Screener", "all current items without cash, in days of sales"),
                                           ("Sector key metrics", key.get("working_capital_days"), fy, basis, "Screener", "all current items without cash, in days of sales")], abs_=1.0)
    a.add("Debt / equity", "x", [("Metrics", m.get("debt_to_equity"), fy, basis, None, None), ("Sector key metrics", key.get("debt_to_equity"), fy, basis, None, None), ("Peer table", own.get("debt_to_equity"), fy, basis, None, None),
                                 ("Balance sheet section", dm.get("debt_to_equity"), sheet, sheet_side, None, None)], abs_=0.02)

    # ── the quarter
    now = qi.get("latest_quarter") or {}
    said = {r.get("key"): r for r in ((ctx.get("stated") or {}).get("rows") or [])}
    margin = (said.get("ebitda_margin_quarter") or {}).get("latest") or {}
    if now.get("sales"):
        worked = None if now.get("operating_profit") is None else now["operating_profit"] / now["sales"] * 100
        a.add("EBITDA margin, latest quarter", "%", [("Quarterly section", worked, qi.get("period"), qi.get("statement_type"), "Screener", None), ("As the company states it", margin.get("value"), qi.get("period"), qi.get("statement_type"), "press release", None)], abs_=1.5)

    # ── the score, everywhere it is printed
    parts = full.get("score_breakdown") or {}
    a.add("Overall score", "of 100", [("Cover and summary", full.get("overall_score"), None, None, None, None), ("Scoring section", scores.get("overall"), None, None, None, None),
                                      ("How the score is made", parts.get("overall"), None, None, None, None), ("Its parts added up", parts.get("total") if parts.get("adds_up") else None, None, None, None, None)], abs_=0.1)
    for r in parts.get("rows") or []:
        a.add(f"{r.get('label')} score", "of 100", [("Scoring section", scores.get(r.get("key")), None, None, None, None), ("How the score is made", r.get("score"), None, None, None, None)], abs_=0.05)

    different = [r["figure"] for r in a.rows if r["status"] == "DIFFERENT"]
    if different:
        logger.error("consistency audit: figures disagree", analysis_id=full.get("id"), figures=different)
    compared = [r for r in a.rows if r["status"] != "ONE_PLACE"]
    return {"status": "DIFFERENT" if different else "OK", "compared": len(compared), "same": sum(r["status"] == "SAME" for r in compared), "different": different,
            "not_comparable": [r["figure"] for r in compared if r["status"] == "NOT_COMPARABLE"], "rows": a.rows, "checked_on": date.today().isoformat()}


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


_MONTHS = {n: i for i, n in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}


def _same_day(quoted, other) -> bool:
    """NSE writes "24-Dec-2026 16:00:00", the price store "2026-12-24"."""
    try:
        d, mon, y = str(quoted).split(" ")[0].split("-")
        return f"{int(y):04d}-{_MONTHS[mon[:3].lower()]:02d}-{int(d):02d}" == str(other)[:10]
    except (ValueError, KeyError):
        return str(quoted)[:10] == str(other)[:10] and other is not None
