"""The single source of truth for the full-analysis JSON shape returned by
`GET /api/fundamental/analyses/{id}` — extracted so the standalone HTML
export (`app/reporting/html_export_service.py`) can build the exact same
payload it embeds without duplicating (and risking drift from) this logic.
"""
from __future__ import annotations

from pathlib import Path

from app.fundamental.calculations import peer_rank
from app.infrastructure.database.models import FundamentalAnalysis
from app.llm.ai_schema import check_claims, claim_facts
from app.logger import logger


def analysis_to_dict(a: FundamentalAnalysis) -> dict:
    return {
        "id": a.id,
        "stock_id": a.stock_id,
        "status": a.status,
        "current_stage": a.current_stage,
        "stage_progress": a.stage_progress,
        "overall_progress": a.overall_progress,
        "overall_score": float(a.overall_score) if a.overall_score is not None else None,
        "confidence_score": float(a.confidence_score) if a.confidence_score is not None else None,
        "data_quality_score": float(a.data_quality_score) if a.data_quality_score is not None else None,
        "ai_rating": a.ai_rating,
        "valuation_rating": a.valuation_rating,
        "company_info": a.company_info,
        "error_message": a.error_message,
        "report_available": a.report_path is not None and Path(a.report_path).exists(),
        "started_at": a.started_at.isoformat() if a.started_at else None,
        "completed_at": a.completed_at.isoformat() if a.completed_at else None,
        "created_at": a.created_at.isoformat(),
    }


def _full_windows_only(metrics: dict | None) -> dict | None:
    """Reports stored before 26 Dec 2026 hold "3-year" and "5-year" averages of fewer years and trends of two. They are left blank when
    such a report is opened, as a new one leaves them (engine.average_of_last, engine.trend_direction). The stored row is not changed."""
    if not metrics:
        return metrics
    out, years_on_file = dict(metrics), metrics.get("data_years")

    # where the series goes by another name than the average or the trend
    named = {"debt_to_equity": "d_e", "debt": "d_e", "net_debt_to_ebitda": "net_debt_ebitda", "interest_coverage": "int_cov", "current_ratio": "curr_ratio"}

    def years(name: str) -> int | None:
        series = metrics.get(f"{named.get(name, name)}_series")
        return sum(1 for v in series.values() if v is not None) if isinstance(series, dict) and series else years_on_file

    for key, value in metrics.items():
        if value is None:
            continue
        for end, need, blank in (("_3y_avg", 3, None), ("_5y_avg", 5, None), ("_trend", 3, "INSUFFICIENT_DATA")):
            if key.endswith(end) and (n := years(key[: -len(end)])) is not None and n < need:
                out[key] = blank
    return out


def _score_breakdown(db, analysis) -> dict | None:
    """How the score comes about, part by part. A report opens without it when it cannot be worked out."""
    from app.fundamental.calculations import score_breakdown
    try:
        return score_breakdown.for_analysis(db, analysis)
    except Exception as e:  # noqa: BLE001
        logger.warning("Score breakdown unavailable", analysis_id=analysis.id, error=str(e))
        return None


def _data_quality(analysis, db) -> dict | None:
    """The separate answers behind "Data quality" and "Confidence"."""
    from app.fundamental import consolidated
    from app.reporting import data_quality
    try:
        on_file = consolidated.stored_periods(db, analysis.stock_id, "pnl_sales")
        return data_quality.detail(analysis, len(on_file.get(consolidated.choose(on_file)) or []))
    except Exception as e:  # noqa: BLE001
        logger.warning("Data quality detail unavailable", analysis_id=analysis.id, error=str(e))
        return None


def _on_the_close(db, analysis, result: dict, market: dict) -> dict:
    """A report made before 27 Dec 2026 holds the last trade as its price: it opens on NSE's official close of the session it was made on."""
    from app.prices import official_close
    from app.reporting import against_close

    info = result.get("company_info") or {}
    live = info.get("current_price")
    if analysis.status != "COMPLETED" or not isinstance(live, dict) or live.get("price_kind"):
        return result
    try:
        with db.begin_nested():
            close = official_close.for_report(db, analysis.stock_id, analysis.started_at or analysis.created_at, live)
        return against_close.put_in(result, close, market)
    except Exception as e:  # noqa: BLE001 — opens with the price it was saved with, which names its own source
        logger.warning("Official close not read for a saved report", analysis_id=analysis.id, error=str(e))
        return result


def commentary_of(db, analysis, peers: dict | None) -> dict | None:
    """The saved commentary under today's rules (26 Dec 2026), which hold for reports written before them too. The stored text is not changed."""
    from app.fundamental.pipeline import ai_context
    from app.llm import ai_evidence
    from app.llm.ai_schema import in_words

    ai = analysis.ai_analysis
    if not isinstance(ai, dict):
        return ai
    try:
        if ai.get("unavailable") or ai.get("origin"):       # nothing was written, or it was put together from the facts
            return _held(db, analysis, ai, peers)
        ai = check_claims(ai, claim_facts(analysis.metrics, analysis.scores, analysis.risks))
        metrics = analysis.metrics or {}
        context = {"key_metrics": metrics, "peer_position": ai_context.peer_position(peers, (peers or {}).get("company_metrics") or {})}
        with db.begin_nested():
            context["management_statements"] = ai_context.management_statements(db, analysis.stock_id)
        ai = ai_evidence.check_saved(in_words(ai_context.as_printed(ai, peers)), context)
        return _held(db, analysis, ai, peers)
    except Exception as e:  # noqa: BLE001 — a commentary that could not be checked is not shown
        logger.warning("Saved commentary: checks not completed", analysis_id=analysis.id, error=str(e))
        from app.llm import commentary
        return commentary.unavailable("EVIDENCE_VALIDATION_FAILED", [])


def _held(db, analysis, ai: dict, peers: dict | None) -> dict:
    """Every sentence held to the report's facts (llm/narrative.py); what the checks took out, and why, does not leave the app."""
    from app.llm import narrative
    from app.reporting import facts

    sector = (analysis.sector_analysis or {}).get("sector_name")
    with db.begin_nested():
        known = facts.on_file(db, analysis.stock_id, _full_windows_only(analysis.metrics), analysis.scores, peers, analysis.risks, sector)
    return narrative.for_reader(narrative.hold(ai, known, analysis.scores, narrative.company_of(analysis.company_info)))


def get_full_analysis_dict(analysis_id: str, db) -> dict | None:
    """Same shape as `GET /api/fundamental/analyses/{id}`. `None` if not found."""
    analysis = db.query(FundamentalAnalysis).filter_by(id=analysis_id).first()
    if analysis is None:
        return None

    result = analysis_to_dict(analysis)
    # week52_high/low live in financial_data.market (yfinance_client.py),
    # fetched for every analysis already but only exposed here.
    market_snapshot = (analysis.financial_data or {}).get("market") or {}
    if result["company_info"] is not None:
        result["company_info"] = {
            **result["company_info"],
            "week52_high": market_snapshot.get("week52_high"),
            "week52_low": market_snapshot.get("week52_low"),
        }
    result["metrics"] = _full_windows_only(analysis.metrics)
    result["scores"] = analysis.scores
    result["score_breakdown"] = _score_breakdown(db, analysis)
    result["sector_analysis"], result["peers"] = peer_rank.fill(analysis.sector_analysis, analysis.peers)
    result["data_quality"] = _data_quality(analysis, db)
    result["risks"] = analysis.risks or []
    result["catalysts"] = analysis.catalysts or []
    result["ai_analysis"] = commentary_of(db, analysis, result["peers"])
    result["metric_validations"] = analysis.metric_validations
    result = _on_the_close(db, analysis, result, market_snapshot)
    result["report_blueprint"] = None   # the local model's "Deep research" text, removed 15 Nov 2026; stored rows are not read
    return result
