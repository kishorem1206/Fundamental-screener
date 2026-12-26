"""What stands behind "Data quality" and "Confidence", as separate answers (user, 26 Dec 2026).

One percentage mixed five questions, so a company listed last year looked as if its figures were poor. Each is answered on its own here,
from the stored analysis; nothing is worked out by a language model and none of it moves a score.

  fields       what the score needs and has, leaving out what a short record cannot give
  history      full years of accounts on file, against the five wanted
  freshness    the newest accounts used, and whether they are older than they should be
  source       which share of the figures that carry a source comes from filings and Screener rather than from Yahoo
  formulas     figures printed in more than one place that agree (reporting/report_check.py)
  sector       whether the industry has its own framework
"""
from __future__ import annotations

from app.reporting import consistency
from app.fundamental.calculations.scoring import DEEP_ENOUGH_YEARS, data_quality_checks

DATA_QUALITY_FORMULA = "checks passed ÷ checks made, less 15 if the accounts are old and 5 for each key field missing (at most 20)"
CONFIDENCE_FORMULA = "0.6 × data quality + 1 for each of six main ratios on file + 5 for an industry framework + 2.5 a year of accounts (at most 10)"
_FIRST_HAND = {"SCREENER", "NSE", "NSE_FILING", "NSE_XBRL", "BSE", "ANNUAL_REPORT", "REPORTED", "FILING"}


def _level(ok: bool, partly: bool) -> str:
    return "GOOD" if ok else "PARTLY" if partly else "LOW"


def detail(analysis, years_on_file: int | None = None) -> dict | None:
    """`years_on_file`: yearly accounts the app holds now. An older report may have been scored on fewer of them; that is not a short record."""
    fd, m = analysis.financial_data or {}, analysis.metrics or {}
    if not fd or not m:
        return None
    sector = (analysis.sector_analysis or {}).get("sector_name") or ""
    checks = data_quality_checks(fd, m, sector)
    years = sum(v is not None for v in ((fd.get("income") or {}).get("revenue") or {}).values())
    short = [c["name"] for c in checks if not c["ok"] and c["needs_years"] and years < c["needs_years"]]
    first_year = min((str(k) for k, v in ((fd.get("income") or {}).get("revenue") or {}).items() if v is not None), default="no year")
    held = max(years, years_on_file or 0)
    late = held > years and years < DEEP_ENOUGH_YEARS
    asked = [c for c in checks if c["name"] not in short]
    missing = [c["name"] for c in asked if not c["ok"]]
    diag = fd.get("diagnostics") or {}
    newest = max((str(k) for k, v in ((fd.get("income") or {}).get("revenue") or {}).items() if v is not None), default=None)
    sources = [str(s).upper() for k, s in (m.get("_metric_sources") or {}).items() if s]
    first = sum(any(s.startswith(f) for f in _FIRST_HAND) for s in sources)
    check = m.get("_report_check") or {}
    audit = check.get("consistency") or {}         # the wider audit when this run has it, else the eight checks of before
    counted = consistency.said(audit)
    matched = bool((analysis.sector_analysis or {}).get("sector_matched"))
    parts = [
        {"key": "fields", "label": "Figures the score needs", "said": f"{len(asked) - len(missing)} of {len(asked)} on file" + (f"; missing: {', '.join(missing)}" if missing else ""),
         "level": _level(not missing, len(missing) <= 2)},
        {"key": "history", "label": "Years of accounts", "said": f"{years} of the {DEEP_ENOUGH_YEARS} wanted" + (f" when this report was made; {held} are on file now, so run the analysis again" if late else f". The yearly accounts used begin with {first_year}, so these need more years than there are: {'; '.join(short)}" if short else ""),
         "level": _level(years >= DEEP_ENOUGH_YEARS, years >= 3)},
        {"key": "freshness", "label": "How recent", "said": (f"accounts to {newest}" if newest else "no accounts") + ("; older than they should be" if diag.get("is_stale") else ""),
         "level": "LOW" if diag.get("is_stale") or not newest else "GOOD"},
        {"key": "sector", "label": "Industry framework", "said": "its own" if matched else "a general one", "level": "GOOD" if matched else "PARTLY"},
    ]
    if sources:
        parts.insert(3, {"key": "source", "label": "Where figures come from", "said": f"{first} of {len(sources)} from filings, NSE or Screener" + ("; the rest from Yahoo" if first < len(sources) else ""),
                         "level": _level(first >= 0.9 * len(sources), first >= 0.6 * len(sources))})
    if counted and audit["repeated"]:      # the same count as the cross-check's own panel; an analysis of before 27 Dec 2026 counted by another rule and shows none
        parts.append({"key": "formulas", "label": "Repeated figures", "said": counted, "level": _level(not audit["discrepancies"], False)})
    return {"parts": parts, "data_quality": round(analysis.data_quality_score) if analysis.data_quality_score is not None else None,
            "confidence": round(analysis.confidence_score) if analysis.confidence_score is not None else None,
            "data_quality_formula": DATA_QUALITY_FORMULA, "confidence_formula": CONFIDENCE_FORMULA}
