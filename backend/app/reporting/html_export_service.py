"""Builds the standalone "Download HTML" export — an interactive replica of
the live dashboard (same React app, same tab-switching, same Recharts
tooltips), not a re-implementation like the PDF/banking-report paths.

Mechanism: `frontend/export.html` is a second Vite build of the exact same
`frontend/src/` code (via `npm run build:export`, see package.json),
inlined into one offline-capable file by `vite-plugin-singlefile`, with two
placeholder tokens where the analysis data would normally come from a live
`fetch()`. This module fills those placeholders in for one specific
analysis: it calls, in-process, every backend function the dashboard's 11
data-fetching section components call over the network (confirmed by
reading the api/ files + every section component), keyed by the exact request path
`api/client.ts`'s `req()` uses — see `frontend/src/api/client.ts` and
`app/routes/analysis/fundamental.py`'s `download_report`.

The pre-built template lives at
`app/reporting/templates/export_dashboard_template.html` and must be
regenerated (`npm run build:export` in `frontend/`) after any change to
`AnalysisDashboard.tsx` or its section/chart components — see HOW_TO_RUN.md.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path

from fastapi import HTTPException

from app.config import config
from app.logger import logger
from app.fundamental.pipeline.full_analysis_service import get_full_analysis_dict
from app.reporting import against_close, consistency

_TEMPLATE_PATH = Path(__file__).resolve().parent / "templates" / "export_dashboard_template.html"
_PREVIOUS_PATH = _TEMPLATE_PATH.with_name("export_dashboard_template.previous.html.gz")
_MARK = "<!--report-layout:{}-->"
_ANALYSIS_TOKEN = '"__FUNDAMENTAL_SCREENER_EXPORT_ANALYSIS_JSON__"'
_BUNDLE_TOKEN = '"__FUNDAMENTAL_SCREENER_EXPORT_BUNDLE_JSON__"'


def layout() -> str:
    return "previous" if config.report_layout == "previous" else "current"


def template_path() -> Path:
    return _PREVIOUS_PATH if layout() == "previous" else _TEMPLATE_PATH


def read_template() -> str:
    path = template_path()
    return gzip.decompress(path.read_bytes()).decode("utf-8") if path.suffix == ".gz" else path.read_text(encoding="utf-8")


def drawn_with_this_layout(html_path: Path) -> bool:
    """The file ends in the name of the layout it was drawn with. One without a name is from before there were two."""
    if not html_path.exists():
        return False
    with html_path.open("rb") as f:
        f.seek(max(0, html_path.stat().st_size - 64))
        end = f.read().decode("utf-8", "ignore")
    return _MARK.format(layout()) in end or (layout() == "current" and "<!--report-layout:" not in end)


def keep_original(path: Path) -> None:
    """The first file made for a report is kept in reports/originals/ before a later one takes its name: a report that was read stays as it
    was read (user, 26 Dec 2026). A kept file is never written over."""
    kept = path.parent / "originals" / path.name
    if not path.exists() or kept.exists():
        return
    kept.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, kept)
    with (kept.parent / "SHA256SUMS").open("a", encoding="utf-8") as f:
        f.write(f"{hashlib.sha256(kept.read_bytes()).hexdigest()}  {path.name}\n")


def _safe(fn, *args):
    """Best-effort call: on any exception, log and omit the key entirely —
    req()'s embedded-lookup then rejects for that path exactly like a failed
    fetch() would, and every section's own error/empty-state handling
    already covers that (same fallback as a live 404/500 today)."""
    for attempt in (1, 2):   # once more after a moment: one passing database error cost Kotak Bank's report all its research cards
        try:
            return fn(*args)
        except Exception as exc:  # noqa: BLE001
            logger.warning("html export: endpoint failed" + (", omitting from bundle" if attempt == 2 or isinstance(exc, HTTPException) else ", trying again"),
                           fn=getattr(fn, "__name__", str(fn)), args=args, error=f"{type(exc).__name__}: {exc}"[:300])
            if isinstance(exc, HTTPException):   # "not found" is an answer, not a failure
                return None
        if attempt == 1:
            time.sleep(1)
    return None


def build_export_bundle(analysis_id: str, db) -> tuple[dict, dict]:
    """Returns (full_analysis_dict, bundle_dict). Raises ValueError if the
    analysis doesn't exist."""
    full_analysis = get_full_analysis_dict(analysis_id, db)
    if full_analysis is None:
        raise ValueError(f"Analysis {analysis_id} not found")

    company_info = full_analysis.get("company_info") or {}
    cid = company_info.get("stock_id") or full_analysis["stock_id"]
    from app.fundamental.pipeline.analysis_in_hand import reporting_on

    with reporting_on(analysis_id):      # every section reads this analysis, also while it is still running
        bundle = _bundle_for(cid)
    ctx = next((v for k, v in bundle.items() if k.endswith("/research-context") and isinstance(v, dict)), {})
    against_close.deep_methods((ctx.get("deep") or {}).get("valuation"), (full_analysis.get("company_info") or {}).get("current_price"))
    full_analysis["exported_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    full_analysis = _safe(consistency.put_in, full_analysis, bundle) or full_analysis     # before anything is drawn from the two
    return full_analysis, bundle


def _bundle_for(cid: str) -> dict:

    from app.routes.analysis.premium import get_premium_extras
    from app.routes.analysis.history_charts import get_history_charts
    from app.routes.analysis.company_summary import get_company_summary
    from app.routes.analysis.yfinance_extended import get_insider_activity, get_company_news, get_earnings_calendar, get_corporate_actions, get_forward_estimates
    from app.routes.analysis.segments import get_business_segments
    from app.routes.analysis.brands import get_company_brands
    from app.routes.analysis.analyst_consensus import get_analyst_consensus
    from app.routes.analysis.broker_reports import get_broker_reports
    from app.routes.analysis.concall import get_concall_intelligence
    from app.routes.analysis.pl_intelligence import get_pl_intelligence
    from app.routes.analysis.balance_sheet_intelligence import get_balance_sheet_intelligence
    from app.routes.analysis.cash_flow_intelligence import get_cash_flow_intelligence
    from app.routes.analysis.bank_roe import get_bank_roe
    from app.routes.analysis.quarterly_intelligence import get_quarterly_intelligence
    from app.routes.analysis.governance import get_credit_ratings
    from urllib.parse import quote

    from app.routes.analysis.bie import research_context

    bundle: dict = {
        f"/premium/{cid}": _safe(get_premium_extras, cid),
        f"/history-charts/{cid}": _safe(get_history_charts, cid),
        f"/company-summary/{cid}": _safe(get_company_summary, cid),
        f"/yfinance/{cid}/insider-activity": _safe(get_insider_activity, cid),
        f"/segments/{cid}": _safe(get_business_segments, cid),
        f"/brands/{cid}": _safe(get_company_brands, cid),
        f"/yfinance/{cid}/news": _safe(get_company_news, cid),
        f"/yfinance/{cid}/calendar": _safe(get_earnings_calendar, cid),
        f"/yfinance/{cid}/corporate-actions": _safe(get_corporate_actions, cid),
        f"/yfinance/{cid}/forward-estimates": _safe(get_forward_estimates, cid),
        f"/analyst-consensus/{cid}": _safe(get_analyst_consensus, cid),
        f"/broker-reports/{cid}": _safe(get_broker_reports, cid),
        f"/concall/{cid}": _safe(get_concall_intelligence, cid),
        f"/bank-roe/{cid}": _safe(get_bank_roe, cid),
        f"/governance/{cid}/credit-ratings": _safe(get_credit_ratings, cid),
        # Editorial report summary cards (valuation lenses, ownership, market & technical position)
        f"/bie/{quote(cid.split(':')[-1], safe='')}/research-context": _safe(research_context, cid.split(":")[-1]),   # key as encodeURIComponent writes it (M&M → M%26M)
    }

    # These 4 tabs have a Consolidated/Standalone toggle (statement_type
    # query param) — pre-fetch the no-param default plus both explicit
    # variants so the toggle works offline without a live re-fetch.
    for prefix, fn in (
        ("pl-intelligence", get_pl_intelligence),
        ("balance-sheet-intelligence", get_balance_sheet_intelligence),
        ("cash-flow-intelligence", get_cash_flow_intelligence),
        # Quarterly tab: generic quarterly financials + the sector KPI block
        ("quarterly-intelligence", get_quarterly_intelligence),
    ):
        bundle[f"/{prefix}/{cid}"] = _safe(fn, cid, None)
        bundle[f"/{prefix}/{cid}?statement_type=CONSOLIDATED"] = _safe(fn, cid, "CONSOLIDATED")
        bundle[f"/{prefix}/{cid}?statement_type=STANDALONE"] = _safe(fn, cid, "STANDALONE")

    return {k: v for k, v in bundle.items() if v is not None}


def _inject(value) -> str:
    # Global `<`-escape (not just `</script`) since free-text fields —
    # broker names, headlines, AI narrative — could contain `<` anywhere.
    return json.dumps(value, default=str).replace("<", "\\u003c")


def generate_html_export(analysis_id: str, db) -> str:
    """Builds and writes the standalone HTML export, returns its path."""
    full_analysis, bundle = build_export_bundle(analysis_id, db)

    if not template_path().exists():
        raise RuntimeError(
            f"Export template missing at {template_path()} — run "
            f"`npm run build:export` in frontend/ (see HOW_TO_RUN.md)."
        )
    html = read_template()
    if _ANALYSIS_TOKEN not in html or _BUNDLE_TOKEN not in html:
        raise RuntimeError(
            f"Export template at {template_path()} is missing the expected "
            f"placeholder tokens — rebuild it with `npm run build:export`."
        )
    html = html.replace(_ANALYSIS_TOKEN, _inject(full_analysis))
    html = html.replace(_BUNDLE_TOKEN, _inject(bundle))

    reports_dir = Path(config.reports_dir).resolve()
    reports_dir.mkdir(parents=True, exist_ok=True)
    out_path = reports_dir / f"{analysis_id}.html"
    keep_original(out_path)
    out_path.write_text(html + _MARK.format(layout()), encoding="utf-8")

    logger.info("HTML export generated", analysis_id=analysis_id, path=str(out_path))
    return str(out_path)
