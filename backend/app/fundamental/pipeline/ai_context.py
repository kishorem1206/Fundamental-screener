"""Extra inputs for the AI analysis (remediation Phase 4, 6 Dec 2026).

The model was given scores, a handful of ratios and trend labels, so on TANLA it called cash conversion "strong" while
CFO fell 10.6% against operating profit +11.0%, called a margin at the 86th peer percentile "modest", and never saw
the latest quarter (+25.4% sales), the ValueFirst acquisition or the Karix Supreme Court ruling. Everything here is
read from data the app already stores before the AI stage; nothing is fetched or estimated, and a block with no data
is left out rather than filled with nulls. Customer concentration is not stored for TANLA (nor for most companies
outside the IT-services KPI ledger), so nothing is offered for it.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.fundamental.calculations.quarterly_intelligence.series import quarter_series
from app.fundamental.consolidated import basis_of
from app.fundamental.calculations.display import half_up, shown

_EVENT_LABELS = {"ACQUISITION": "Acquisition", "RESTRUCTURING": "Restructuring", "SCHEME_OF_ARRANGEMENT": "Scheme of arrangement",
                 "LITIGATION": "Litigation", "REGULATORY_ORDER": "Regulatory order"}
_EVENT_DAYS, _NEWS_DAYS, _MAX_ITEMS = 365, 90, 5
# Stock tips, price moves and dividend dates are not company developments, and tips would pull the model towards
# recommendations (never made in this app). TANLA, 6 Dec: "Buy, Sell Or Hold: ...", "Five Stocks To Buy Today ...".
_NOT_NEWS = re.compile(r"\b(buy|sell|hold|stocks? to|target price|share price today|record date)\b", re.I)
_PEER_KEYS = ("revenue_cagr_3y", "ebitda_margin", "pat_margin", "roce", "roe", "fcf_to_pat", "debt_to_equity",
              "pe_ratio", "ev_to_ebitda", "pb_ratio")


def _pct(new: float | None, old: float | None) -> float | None:
    if new is None or old is None or old == 0:
        return None
    return half_up((new - old) / abs(old) * 100, 1)


def _annual_pair(db: Session, company_id: str, key: str, basis: str = "CONSOLIDATED") -> tuple[str, float, float] | None:
    """(latest fiscal year end, latest, prior) from the annual rows of one basis (period ends 31 March)."""
    series = {p: v for p, v in quarter_series(db, company_id, key, basis).items() if p.endswith("-03-31")}
    periods = sorted(series)
    if len(periods) < 2:
        return None
    return periods[-1], series[periods[-1]], series[periods[-2]]


def cash_flow_block(db: Session, company_id: str) -> dict | None:
    """CFO and the cash-flow statement's own profit before working-capital changes (not the P&L's operating profit) for the last two fiscal years, from the same Screener
    cash-flow rows the report's Cash Flow Intelligence section uses."""
    basis = basis_of(db, company_id, "cf_operating_cash_flow")
    cfo = _annual_pair(db, company_id, "cf_operating_cash_flow", basis)
    op = _annual_pair(db, company_id, "cf_sched_op_profit_from_operations", basis)
    if not cfo or not op or cfo[0] != op[0]:
        return None
    period, cfo_now, cfo_prev = cfo
    _, op_now, op_prev = op
    out = {"fiscal_year_end": period, "basis": f"Screener cash-flow statement, {basis.lower()}, ₹ crore",
           "cfo": cfo_now, "cfo_prior_year": cfo_prev, "cfo_yoy_pct": _pct(cfo_now, cfo_prev),
           "profit_before_working_capital_changes": op_now, "profit_before_working_capital_changes_prior_year": op_prev, "profit_before_working_capital_changes_yoy_pct": _pct(op_now, op_prev)}
    if op_now and op_prev:
        out["cfo_to_profit_before_working_capital_changes_pct"] = half_up(cfo_now / op_now * 100, 1)
        out["cfo_to_profit_before_working_capital_changes_prior_year_pct"] = half_up(cfo_prev / op_prev * 100, 1)
    return out


def _year_ago(period: str) -> str | None:
    try:
        d = date.fromisoformat(period)
    except ValueError:
        return None
    return d.replace(year=d.year - 1).isoformat()


def latest_quarter_block(db: Session, company_id: str) -> dict | None:
    """Latest reported quarter against the same quarter a year earlier (Screener, the company's current basis)."""
    out: dict = {}
    basis = basis_of(db, company_id, "qtr_sales")
    for name, key in (("sales", "qtr_sales"), ("net_profit", "qtr_net_profit")):
        series = quarter_series(db, company_id, key, basis)
        if not series:
            continue
        latest = max(series)
        prior = _year_ago(latest)
        if prior not in series:
            continue
        if out.setdefault("quarter_end", latest) != latest:
            continue   # sales and profit must describe the same quarter
        out[name] = series[latest]
        out[f"{name}_year_ago"] = series[prior]
        out[f"{name}_yoy_pct"] = _pct(series[latest], series[prior])
    if "sales" not in out and "net_profit" not in out:
        return None
    end = date.fromisoformat(out["quarter_end"])
    out["quarter"] = f"Q{(end.month - 4) % 12 // 3 + 1} FY{(end.year + (end.month > 3)) % 100:02d}"      # the year runs April to March
    out["basis"] = f"Screener quarterly results, {basis.lower()}, ₹ crore"
    return out


def corporate_events(db: Session, company_id: str, today: date) -> list[dict]:
    """Exchange-filed corporate events (acquisitions, regulatory orders, ...) from the last year, newest first."""
    rows = db.execute(text(
        "select key, period_end, value_text from bie_facts where company_id = :c and fact_type = 'corporate_event' "
        "and key = any(:keys) and period_end >= :since order by period_end desc limit :n"),
        {"c": company_id, "keys": list(_EVENT_LABELS), "since": today - timedelta(days=_EVENT_DAYS), "n": _MAX_ITEMS}).all()
    return [{"date": str(r.period_end), "type": _EVENT_LABELS[r.key], "filing": (r.value_text or "")[:240]} for r in rows]


def recent_news(db: Session, company_id: str, now: datetime) -> list[dict]:
    """Stored headlines from the last 90 days, newest first, one per headline."""
    rows = db.execute(text(
        "select published_at, headline, provider, source from company_news where company_id = :c and published_at >= :since "
        "order by published_at desc limit 40"), {"c": company_id, "since": now - timedelta(days=_NEWS_DAYS)}).all()
    out, seen = [], set()
    for r in rows:
        key = (r.headline or "").strip().lower()
        if not key or key in seen or _NOT_NEWS.search(key):
            continue
        seen.add(key)
        out.append({"date": r.published_at.date().isoformat(), "headline": r.headline.strip(), "source": r.provider or r.source})
        if len(out) == _MAX_ITEMS:
            break
    return out


_PERCENTAGES = {"revenue_cagr_3y", "pat_cagr_3y", "ebitda_margin", "pat_margin", "roce", "roe", "roa", "fcf_to_pat"}


def printed(key: str, value, of_peers: bool = False):
    """A figure with as many decimals as the report prints, so that the commentary cannot say 99.58 beside the report's 99.6x (Lohia Corp,
    26 Dec 2026)."""
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return value
    return half_up(value, 1 if key in _PERCENTAGES or key == "interest_coverage" or key == "pe_ratio" and of_peers else 2)


def as_printed(ai: dict | None, peers: dict | None) -> dict | None:
    """A commentary written before `printed`: the peers' figures it quotes, rounded as the report prints them. No other change."""
    from app.llm.ai_schema import LIST_FIELDS, TEXT_FIELDS
    if not isinstance(ai, dict):
        return ai
    given = {k: v for k, v in ((peers or {}).get("sector_medians") or {}).items() if k in _PEER_KEYS}
    pairs = [(k, v) for k, v in given.items()] + [("pe_ratio", ((peers or {}).get("pe_benchmark") or {}).get("aggregate"))]
    swap = {f"{v:g}": f"{shown(printed(k, v, of_peers=True), 1)}" for k, v in pairs if isinstance(v, (int, float)) and f"{printed(k, v, of_peers=True):g}" != f"{v:g}"}
    if not swap:
        return ai
    rx = re.compile(r"(?<![\d.,₹])(" + "|".join(map(re.escape, swap)) + r")(?![\d]|\s*(?:cr\b|crore))", re.I)
    say = lambda t: rx.sub(lambda m: swap[m.group(1)], t) if isinstance(t, str) else t      # noqa: E731
    return {k: say(v) if k in TEXT_FIELDS else [say(x) for x in v] if k in LIST_FIELDS and isinstance(v, list) else v for k, v in ai.items()}


def peer_position(peers: dict | None, company_metrics: dict) -> dict | None:
    """{metric: {value, peer_median, place, peers_with_value}} from the peer comparison already computed, plus the peer aggregate P/E
    (Phase 2). `place` is the report's own ("3rd of 7"): given a percentile of 67 the model wrote "in the top percentile"."""
    if not peers:
        return None
    medians, ranks = peers.get("sector_medians") or {}, peers.get("company_ranks") or {}
    rows = peers.get("peers") or []
    out: dict = {}
    for key in _PEER_KEYS:
        value = company_metrics.get(key)
        if not isinstance(value, (int, float)) or medians.get(key) is None:
            continue
        place = (ranks.get(key) or {}).get("text") if (ranks.get(key) or {}).get("status") == "OK" else None
        out[key] = {"value": printed(key, value), "peer_median": printed(key, medians[key], of_peers=True), **({"place": place} if place else {}),
                    "peers_with_value": sum(1 for p in rows if p.get(key) is not None)}
    bench = peers.get("pe_benchmark")
    if bench and "pe_ratio" in out:
        out["pe_ratio"]["peer_aggregate"] = printed("pe_ratio", bench["aggregate"], of_peers=True)
    if not out:
        return None
    return {"metrics": out, "peers": [p.get("company_name") for p in rows],
            "place_meaning": "the company's place among itself and the named peers; 1st = highest for growth, margins and returns, lowest for "
                             "debt_to_equity. For P/E, EV/EBITDA and P/B it only says how high the multiple is, and a low multiple is not by "
                             "itself undervaluation"}


_MAX_STATEMENTS = 6
_SKIPPED_KINDS = {"GENERAL_COMMENTARY", "NOT_CLASSIFIABLE"}


def management_statements(db: Session, company_id: str) -> list[dict] | None:
    """What management said on the latest call, each with the type the app gave it by rule (guidance_sense.KINDS), so that inquiries,
    plant capacity and an own target cannot be read as orders, a forecast and guidance. Checked again afterwards (llm/ai_evidence.py)."""
    from app.fundamental.interpretation.concall_report_data import build_concall_report_data

    out = []
    for g in build_concall_report_data(db, company_id).get("guidance") or []:
        figures = [x for x in dict.fromkeys((g["target_low"], g["target_high"], g["target_value"])) if x is not None]
        if not figures or g["kind"] in _SKIPPED_KINDS or g["metric"] == "other" or not g["target"]:      # a figure nobody can name is no evidence
            continue
        out.append({"about": g["metric"].replace("_", " "), "figures": figures, "unit": g["unit"], "said": g["target"], "of": (g["entity"] or {}).get("name"), "period": g["period"], "type": g["kind"], "type_meaning": g["kind_label"],
                    "scope": g["scope"], "words": (g["excerpt"] or "")[:180]})
    return out[:_MAX_STATEMENTS] or None


def company_states(db: Session, company_id: str) -> dict | None:
    """Figures the company itself publishes (exports, largest customer), by name and period."""
    from app.fundamental.bie import stated_figures

    said = {}
    for row in (stated_figures.summary(db, company_id) or {}).get("rows") or []:
        at = row.get("latest") or row.get("year")
        if at and row["key"] != "ebitda_margin_quarter":
            said[row["label"]] = f"{at['value']:g}{'%' if row['unit'] == '%' else ' ' + str(row['unit'])} ({at['period']})"
    return said or None


# customers' deposits and loans run through a lender's cash flow, and borrowing is its raw material; an insurer's are premiums and claims
_NOT_OF_A_LENDER = {"fcf_to_pat", "debt_to_equity", "ebitda_margin", "roce", "ev_to_ebitda"}


def for_a_lender(blocks: dict) -> dict:
    """The packet's blocks for a bank, an NBFC or an insurer, without the figures the checks would strike out again (HDFC Bank, 26 Dec 2026:
    14 sentences written about its cash flow and debt/equity, all removed)."""
    out = {k: v for k, v in blocks.items() if k != "cash_flow"}
    if position := out.get("peer_position"):
        metrics = {k: v for k, v in (position.get("metrics") or {}).items() if k not in _NOT_OF_A_LENDER}
        out["peer_position"] = {**position, "metrics": metrics}
        if not metrics:
            del out["peer_position"]
    return out


def build(db: Session, company_id: str, peers: dict | None, now: datetime | None = None) -> tuple[dict, list[str]]:
    """(blocks with data, names of blocks that failed). Reads only. Each block runs in its own savepoint, so a failed
    read neither stops the analysis nor rolls back the pipeline's own transaction."""
    now = now or datetime.now(timezone.utc)
    company_metrics = (peers or {}).get("company_metrics") or {}   # the values the percentiles were ranked on
    out: dict = {}
    failed: list[str] = []
    for name, fn in (("cash_flow", lambda: cash_flow_block(db, company_id)),
                     ("latest_quarter", lambda: latest_quarter_block(db, company_id)),
                     ("corporate_events", lambda: corporate_events(db, company_id, now.date())),
                     ("recent_news", lambda: recent_news(db, company_id, now)),
                     ("management_statements", lambda: management_statements(db, company_id)),
                     ("company_states", lambda: company_states(db, company_id)),
                     ("peer_position", lambda: peer_position(peers, company_metrics))):
        try:
            with db.begin_nested():
                value = fn()
        except Exception:  # noqa: BLE001 — a missing block must not stop the analysis
            failed.append(name)
            value = None
        if value:
            out[name] = value
    return out, failed
