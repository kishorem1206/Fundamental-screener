"""The report check (plan B, 15 Nov 2026): every figure the report prints in more than one place is read from
each place and compared. Runs as the last step before the PDF; a disagreement fails the stage loudly and the
report shows it at the top, instead of a reader finding two numbers for one thing (ADANIPORTS, FA-2026-000115:
EBITDA ₹24,117 Cr in the bridge vs ₹22,868 Cr in the cascade; market cap ₹3.95 vs ₹4.39 lakh Cr).

Each check: a figure, the value in each place it appears, and a tolerance. Places with no value are skipped
(missing is never zero); a check needs two values to run.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.fundamental.pipeline.analysis_in_hand import reporting_on
from app.logger import logger


def _num(v) -> float | None:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if f == f else None


def _compare(name: str, places: dict[str, float | None], *, rel: float | None = None, abs_: float | None = None) -> dict:
    vals = {k: _num(v) for k, v in places.items() if _num(v) is not None}
    out = {"figure": name, "values": vals}
    if len(vals) < 2:
        return {**out, "status": "SKIPPED"}
    lo, hi = min(vals.values()), max(vals.values())
    spread = hi - lo
    ok = (abs_ is not None and spread <= abs_) or (rel is not None and spread <= rel * max(abs(hi), abs(lo), 1e-9))
    return {**out, "status": "OK" if ok else "MISMATCH", "spread": round(spread, 4)}


def _screener_latest(db: Session, company_id: str, sector_name: str | None) -> dict:
    from app.fundamental.calculations import screener_roce
    from app.fundamental.calculations.pnl_engine import compute_pnl_analysis

    pnl = compute_pnl_analysis(db, company_id)
    t, years = pnl.get("table") or {}, pnl.get("fiscal_years") or []
    y = next((y for y in reversed(years) if (t.get("sales") or {}).get(y) and (t.get("operating_profit") or {}).get(y) is not None), None)
    pli_pct = None
    try:
        from app.fundamental.calculations.pl_intelligence import compute_pl_intelligence
        pli_pct = (((compute_pl_intelligence(db, company_id, sector_name=sector_name) or {}).get("peer_percentiles") or {})
                   .get("pat_margin") or {}).get("percentile")
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.warning("report check: P&L percentile unavailable", company_id=company_id, error=str(exc))
    return {
        "pat_percentile": pli_pct,
        "opm": round(t["operating_profit"][y] / t["sales"][y] * 100, 2) if y else None,
        "roce": screener_roce.latest(db, company_id),
    }


def _screener_pe(db: Session, company_id: str, market_cap: float | None) -> float | None:
    """Screener's P/E at the market value this report was drawn at (user, 23 Dec 2026: the P/E is Screener's everywhere)."""
    from app.fundamental.calculations import screener_pe

    try:
        snapshot = screener_pe.snapshots(db, [company_id]).get(company_id)
        return screener_pe.current(db, company_id, market_cap / 1e7, snapshot).get("pe") if snapshot and market_cap else None
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.warning("report check: Screener P/E unavailable", company_id=company_id, error=str(exc))
        return None


def run(db: Session, analysis) -> dict:
    """Checks one finished analysis. Returns {"status": "OK" | "MISMATCH", "checks": [...]}."""
    ci = analysis.company_info or {}
    m = analysis.metrics or {}
    market = (analysis.financial_data or {}).get("market") or {}
    cp = ci.get("current_price") if isinstance(ci.get("current_price"), dict) else {}
    pc = (analysis.peers or {}).get("company_metrics") or {}
    scores = analysis.scores or {}
    try:
        # This run is not marked complete yet, so without this the P&L engine would rank against the previous run's peers.
        with reporting_on(analysis.id):
            scr = _screener_latest(db, analysis.stock_id, (analysis.sector_analysis or {}).get("sector_name"))
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.warning("report check: Screener figures unavailable", analysis_id=analysis.id, error=str(exc))
        scr = {}

    checks = [
        _compare("Share price", {"cover": cp.get("price"), "market data": market.get("current_price")}, abs_=0.005),
        _compare("Market cap", {"cover": ci.get("market_cap"), "quote": cp.get("market_cap"), "metrics": m.get("market_cap"),
                                "market data": market.get("market_cap"), "peer table": pc.get("market_cap")}, rel=0.005),
        _compare("P/E", {"Screener": _screener_pe(db, analysis.stock_id, _num(m.get("market_cap"))), "metrics": m.get("pe_ratio"),
                         "market data": market.get("trailing_pe"), "peer table": pc.get("pe_ratio")}, rel=0.01),
        _compare("EBITDA margin %", {"metrics": m.get("ebitda_margin"), "income cascade (Screener)": scr.get("opm"),
                                     "peer table": pc.get("ebitda_margin")}, abs_=0.1),
        _compare("ROCE %", {"metrics": m.get("roce"), "Screener": scr.get("roce"), "peer table": pc.get("roce")}, abs_=0.1),
        _compare("Net debt / EBITDA", {"metrics": m.get("net_debt_to_ebitda"), "peer table": pc.get("net_debt_to_ebitda")}, abs_=0.01),
        _compare("PAT margin peer percentile", {"sector key metrics": ((analysis.peers or {}).get("company_percentiles") or {}).get("pat_margin"),
                                                "P&L engine (M1)": scr.get("pat_percentile")}, abs_=10),
        _compare("Overall score", {"header": analysis.overall_score, "score breakdown": scores.get("overall")}, abs_=0.05),
    ]
    status = "MISMATCH" if any(c["status"] == "MISMATCH" for c in checks) else "OK"
    if status == "MISMATCH":
        logger.error("report check: figures disagree", analysis_id=analysis.id,
                     figures=[c["figure"] for c in checks if c["status"] == "MISMATCH"])
    return {"status": status, "checks": checks}
