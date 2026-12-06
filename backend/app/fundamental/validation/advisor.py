"""Opus advisory verifier (Claude migration plan, Phase 6).

After the deterministic checks (app/fundamental/validation/gate.py), an analysis's non-PASS findings go to Opus once, in one
call, for each finding's likely cause and a suggested action. It is advice for the person reading the results:
- Its answer is limited to fixed lists (CAUSES, ACTIONS), a confidence and a short explanation. It has no tools.
- It can never improve a status or change a value: the schema has no status or value field, its advice is stored
  beside the finding (details["advisor"]), and advise() checks that every status is unchanged afterwards.
- An explanation that quotes a number not in what it was sent is dropped (the cause and action are kept).
- "refetch_source" on a statement finding plans at most one re-fetch of the ingest step that owns that statement
  (REFETCH). In "record" validation mode the plan is only recorded; nothing is fetched again.
- Groq may answer if Opus can't (the usual ask() fallback); the answer is then marked used_fallback.
Off unless config.validation_advisor == "on" (each run is a billed Opus call).
"""
from __future__ import annotations

import json
import re
import time
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.logger import logger
from app.fundamental.validation.result import PASS, REJECT, REQUIRES_RETRIEVAL, REQUIRES_RETRY, CheckResult

CAUSES = ("source_layout", "restatement", "rounding", "missing_component", "unit_or_scale", "extraction_error",
          "stale_data", "genuine_inconsistency", "unknown")
ACTIONS = ("no_action", "refetch_source", "review_manually", "check_unit", "fix_extractor")
MOST_FINDINGS = 30           # the most findings sent in one call; REJECTs first
EFFORT = "medium"
MAX_TOKENS = 8_000           # adaptive thinking counts toward it
TIMEOUT_S = 150.0
# The ingest step that re-reads the statement a check reads (app/fundamental/pipeline/full_analysis_tasks.py names).
REFETCH = {"bs_identity": "balance_sheet_history", "bs_identity_bank": "balance_sheet_history",
           "bs_assets_total": "balance_sheet_history", "cash_flow": "cash_flow_history", "pnl": "pnl_history",
           "quarters_vs_year": "quarterly_results"}
_ORDER = {REJECT: 0, REQUIRES_RETRY: 1, REQUIRES_RETRIEVAL: 2}
_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")

_SYSTEM = """You review the findings of deterministic checks on an Indian listed company's financial data, read \
from Screener.in (statements in Rs crore) and the app's price store. For each finding, give its most likely cause \
and one suggested action. You advise only: the checks' statuses stand as they are.

The checks:
- bs_identity: total assets against total liabilities plus equity. bs_identity_bank: total assets against \
deposits, borrowings, other liabilities and equity. bs_assets_total: the asset lines against total assets. PASS \
within the larger of the rounding allowance and 0.5%, WARNING up to 5%, REJECT above 5%.
- cash_flow: operating plus investing plus financing cash flow against the net change in cash. PASS within 1%.
- pnl: revenue minus expenses against operating profit. PASS within 0.5%.
- quarters_vs_year:<line>: the 4 quarters of a year against the annual figure, same statement type. Above 2% is \
a WARNING, never a REJECT, because annual accounts can restate quarters.
- prices_ohlc, prices_fresh: daily bars in order and not stale.
- metric_range:<metric>: a ratio outside its plausible range. report_check:<figure>: a figure printed twice in \
the report disagrees.
Reason "not_checkable" means a component is missing; "unit_mismatch" means a unit could not be read.

Causes: source_layout (the source arranges these lines differently, e.g. a bank's quarterly expenses), \
restatement (a later filing restated the period), rounding, missing_component, unit_or_scale, extraction_error, \
stale_data, genuine_inconsistency, unknown.
Actions: no_action, refetch_source, review_manually, check_unit, fix_extractor.

Answer every finding by its id. Keep each explanation to one or two sentences. Write a number in an \
explanation only exactly as it appears in the findings; do not compute new numbers. Say "unknown" with low \
confidence rather than guess."""


class FindingAdvice(BaseModel):
    model_config = ConfigDict(extra="forbid")      # no status, no value: advice only
    finding: str = Field(description="The finding's id, e.g. F1")
    likely_cause: Literal[CAUSES]
    suggested_action: Literal[ACTIONS]
    confidence: Literal["low", "medium", "high"]
    explanation: str = Field(description="One or two sentences; numbers only as written in the findings")


class Advice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    findings: list[FindingAdvice]


def _round(v):
    if isinstance(v, float):
        return round(v, 2)
    if isinstance(v, dict):
        return {k: _round(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_round(x) for x in v]
    return v


def flagged(results: list[CheckResult]) -> list[CheckResult]:
    """The findings the advisor sees: every non-PASS one, most serious first, at most MOST_FINDINGS."""
    return sorted((r for r in results if r.status != PASS), key=lambda r: _ORDER.get(r.status, 3))[:MOST_FINDINGS]


def findings_text(company_id: str, items: list[CheckResult]) -> str:
    lines = [f"Company: {company_id}", "Findings:"]
    for i, r in enumerate(items, 1):
        row = {"id": f"F{i}", "check": r.check, "status": r.status, "reason": r.reason, "statement_type": r.statement_type,
               "period": r.period, "difference": r.difference, "denominator": r.denominator,
               "ratio_pct": None if r.ratio is None else r.ratio * 100, "tolerance": r.tolerance,
               "details": {k: v for k, v in (r.details or {}).items() if k != "advisor"}}
        lines.append(json.dumps(_round({k: v for k, v in row.items() if v not in (None, {})}), default=str))
    return "\n".join(lines)


def numbers(text: str) -> list[float]:
    out = []
    for m in _NUMBER.findall(text or ""):
        try:
            out.append(float(m.replace(",", "")))
        except ValueError:
            pass
    return out


def grounded(explanation: str, allowed: list[float]) -> bool:
    """Every number in the explanation is one it was sent (signs ignored; 2 and 2.0 agree)."""
    return all(any(abs(n - a) < 0.005 for a in allowed) for n in numbers(explanation))


def refetch_plan(items: list[CheckResult]) -> str | None:
    """At most one ingest step to re-run: the first finding the advisor said to re-fetch whose check reads a
    statement an ingest step owns. Prices, metric ranges and report figures are never re-fetched from here.
    The finding is marked with the plan; in "record" mode nothing runs it."""
    for r in items:
        advice = (r.details or {}).get("advisor") or {}
        task = REFETCH.get(r.check.split(":", 1)[0])
        if advice.get("suggested_action") == "refetch_source" and task:
            advice["refetch_planned"] = task
            return task
    return None


def advise(company_id: str, results: list[CheckResult], *, deadline: float | None = None) -> dict:
    """Ask once for advice on the non-PASS findings and store it in each finding's details["advisor"].
    Returns a summary for the log. Never raises; never changes a status."""
    from app.llm.client import LLMError, ask

    items = flagged(results)
    if not items:
        return {"ran": False}
    statuses = [r.status for r in results]
    user = findings_text(company_id, items)
    allowed = numbers(_SYSTEM) + numbers(user)
    try:
        r = ask(_SYSTEM, user, tier="reasoning", output=Advice, effort=EFFORT, max_tokens=MAX_TOKENS,
                deadline=deadline or time.monotonic() + TIMEOUT_S)
    except LLMError as e:
        logger.warning("validation advisor failed", company_id=company_id, error=str(e))
        return {"ran": True, "ok": False, "error": str(e)}
    summary = {"ran": True, "ok": r.ok and r.parsed is not None, "provider": r.provider, "model": r.model,
               "used_fallback": r.used_fallback, "failure_kind": r.failure_kind, "input_tokens": r.input_tokens,
               "output_tokens": r.output_tokens, "cost_usd": r.cost_usd, "findings": len(items)}
    if not summary["ok"]:
        return summary
    by_id = {f"F{i}": item for i, item in enumerate(items, 1)}
    advised, dropped = 0, 0
    for a in r.parsed.findings:
        item = by_id.pop(a.finding.strip(), None)       # unknown ids and repeats are ignored
        if item is None:
            continue
        keep = grounded(a.explanation, allowed)
        dropped += not keep
        item.details = {**(item.details or {}), "advisor": {
            "likely_cause": a.likely_cause, "suggested_action": a.suggested_action, "confidence": a.confidence,
            "explanation": a.explanation if keep else None, **({"explanation_dropped": "ungrounded_number"} if not keep else {}),
            "provider": r.provider, "model": r.model, "used_fallback": r.used_fallback}}
        advised += 1
    if [x.status for x in results] != statuses:          # the schema can't do this; the check makes sure
        logger.error("validation advisor changed a status; advice discarded", company_id=company_id)
        for x, status in zip(results, statuses):
            x.status = status
            (x.details or {}).pop("advisor", None)
        return {**summary, "ok": False, "failure_kind": "status_changed"}
    summary.update(advised=advised, unanswered=len(by_id), explanations_dropped=dropped, refetch_planned=refetch_plan(items))
    return summary
