"""Run every deterministic check on a company and record the results (plan Phase 2, shadow mode).

    cd backend && uv run python -m app.fundamental.validation.gate --symbols MARUTI,HDFCBANK      # print and record
    cd backend && uv run python -m app.fundamental.validation.gate --symbols MARUTI --dry-run      # print only

In "record" mode (config.validation_mode) nothing acts on a result: the analysis, its scores and its stages
are unchanged. The gate works in its own database session, so a fault here can never roll back or alter the
pipeline's work; it never raises to the caller. The app's two older checks are recorded alongside:
_validate_metrics (plausible ranges) and report_check (figures printed twice agree).
"""
from __future__ import annotations

import argparse
import json
import uuid
from collections import Counter

from app.config import config
from app.infrastructure.database.client import get_db
from app.logger import logger
from app.fundamental.validation import advisor, registry, store
from app.fundamental.validation.result import PASS, REJECT, WARNING, CheckResult

_METRIC_STATUS = {"VALID": PASS, "WARNING": WARNING}
_REPORT_STATUS = {"OK": PASS, "MISMATCH": REJECT, "SKIPPED": WARNING}


def from_metric_validations(company_id: str, validations: dict | None) -> list[CheckResult]:
    out = []
    for key, v in (validations or {}).items():
        status = _METRIC_STATUS.get((v or {}).get("status"))
        if status:
            out.append(CheckResult(f"metric_range:{key}", status, company_id, reason=None if status == PASS else "out_of_range",
                                   details={"value": v.get("value")}))
    return out


def from_report_check(company_id: str, check: dict | None) -> list[CheckResult]:
    out = []
    for c in (check or {}).get("checks") or []:
        status = _REPORT_STATUS.get(c.get("status"))
        if status:
            out.append(CheckResult(f"report_check:{c.get('figure')}", status, company_id,
                                   reason={PASS: None, REJECT: "figures_disagree", WARNING: "not_checkable"}[status],
                                   details={k: v for k, v in c.items() if k not in ("figure", "status")}))
    return out


def check_company(db, company_id: str) -> list[CheckResult]:
    results: list[CheckResult] = []
    for name, run in registry.CHECKS:
        try:
            results.extend(run(db, company_id))
        except Exception as e:  # noqa: BLE001 — one check failing must not stop the others
            db.rollback()
            logger.warning("validation check failed to run", check=name, company_id=company_id, error=str(e))
    return results


def run(company_id: str, *, analysis_id: str | None = None, metric_validations: dict | None = None,
        report_check: dict | None = None, record: bool = True, advise: bool | None = None) -> dict:
    """Check, record (unless mode is "off" or record=False), and return a summary. Never raises.
    `advise`: ask the Opus advisor about the non-PASS findings (default: config.validation_advisor == "on")."""
    mode = config.validation_mode
    if mode == "off":
        return {"mode": mode}
    db = None
    try:
        db = get_db()
        results = check_company(db, company_id) + from_metric_validations(company_id, metric_validations) \
            + from_report_check(company_id, report_check)
        run_id = str(uuid.uuid4())
        advice = None
        if advise is None:
            advise = config.validation_advisor == "on"
        if advise:
            try:
                advice = advisor.advise(company_id, results)
            except Exception as e:  # noqa: BLE001 — advice is optional; the checks' results are recorded regardless
                logger.warning("validation advisor did not run", company_id=company_id, error=str(e))
                advice = {"ran": False, "error": str(e)}
        if record and results:
            store.save(db, run_id, results, mode=mode, analysis_id=analysis_id)
        counts = Counter(r.status for r in results)
        summary = {"mode": mode, "run_id": run_id, "results": len(results), **counts}
        if advice is not None:
            summary["advisor"] = advice
        log = logger.warning if counts.get(REJECT) else logger.info
        log("validation", company_id=company_id, **{k: v for k, v in summary.items() if k != "run_id"})
        return {**summary, "rejects": [r.as_dict() for r in results if r.status == REJECT][:20], "all": results}
    except Exception as e:  # noqa: BLE001
        if db is not None:
            db.rollback()
        logger.warning("validation did not run", company_id=company_id, error=str(e))
        return {"mode": mode, "error": str(e)}
    finally:
        if db is not None:
            db.close()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbols", required=True)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--advise", action="store_true", help="ask the Opus advisor (a billed call per stock with findings)")
    args = ap.parse_args()
    for symbol in args.symbols.split(","):
        out = run(f"NSE:{symbol.strip().upper()}", record=not args.dry_run, advise=True if args.advise else None)
        print(symbol, {k: v for k, v in out.items() if k not in ("rejects", "all")})
        for r in out.get("all", []):
            if r.status != PASS:
                print(f"   {r.status:<18} {r.check:<34} {r.statement_type or '':<12} {r.period or '':<10} {r.reason or ''} "
                      f"diff={r.difference} ratio={round(r.ratio, 4) if r.ratio is not None else None}")
                if (r.details or {}).get("advisor"):
                    print(f"      advisor: {json.dumps(r.details['advisor'], default=str)}")


if __name__ == "__main__":
    main()
