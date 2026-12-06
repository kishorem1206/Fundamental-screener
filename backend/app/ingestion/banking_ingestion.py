"""Orchestrates banking-metric ingestion for the pilot sector, per
sector_frameworks/banking.md sections 20-26 (source hierarchy + provenance).

Source: NSE (since 2026-12-05; was BSE). BSE's company lookup (PeerSmartSearch) began answering 403 to
every request, so no BSE filing was reachable; the user's NSE-first rule decided the replacement.
For each quarter two NSE documents are read:
  - NSE_XBRL: the standalone results data file from NSE's integrated-filing feed
    (app/ingestion/nse_filings.py::NseFilings.results). Exact filed values for the P&L lines, GNPA %, NNPA %
    and ROA - HIGH confidence, no OCR or model involved.
  - NSE_FILING_OCR: the results PDF attached to NSE's "Outcome of Board Meeting" announcement, OCR'd and
    read by the model (Claude Haiku, or GPT-OSS in rollback mode) for what the data file doesn't carry:
    capital adequacy, advances, deposits. MEDIUM confidence always (OCR misreads digits occasionally).
  Where both have a field, the data file's value is used.

Two metrics (cost_to_income_ratio, credit_cost) are then DERIVED in Python from
the quarter's figures using period-end balances as an approximation for
averages — LOW confidence, calculation_formula recorded, source="CALCULATED".

NIM is deliberately NOT derived here: banking.md flags it as one of the most
important banking metrics where a 5-10bps move matters, and a period-end-advances
approximation risks being materially wrong. It stays N/A until a source with
average interest-earning assets (e.g. an investor presentation) is ingested.

CASA, PCR, and slippage ratio are not disclosed in the standard SEBI results
format at all — also stay N/A until investor-presentation ingestion exists.

Two entry points:
  - ingest_bank_filing: latest quarter only — fast, used on every analysis run
    (gated 24h by the caller, see orchestrator.py).
  - backfill_bank_history: walks back ~5 years of quarterly filings — slow
    (one OCR+model pass per quarter that has a PDF), used once per company (gated long-TTL by
    the caller) so historical-trend sections of the report have real data.
"""
from __future__ import annotations

import io
import re
import time
import uuid
from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.ingestion import nse_client
from app.ingestion.pdf_ocr import ocr_pdf_pages
from app.infrastructure.database import metric_store
from app.infrastructure.database.models import Document
from app.infrastructure.storage.minio_client import put_document
from app.llm.client import llm_client as default_llm_client
from app.logger import logger

_EXTRACTION_SYSTEM_PROMPT = """You extract figures from OCR'd text of an Indian \
bank's SEBI-format quarterly financial results filing. The text may contain OCR \
noise (misread digits, stray punctuation). Extract ONLY the LATEST quarter column \
(the leftmost "Quarter ended" figures — usually the most recent date, standalone \
results, not "Year ended" and not consolidated if both are present). If a field is \
not present in the text, return null for it. Never invent or estimate a number \
that isn't in the text. Respond with a single JSON object matching this schema:
{
  "period_label": "DD.MM.YYYY or null",
  "unit": "crore",
  "interest_earned": number|null,
  "interest_expended": number|null,
  "other_income": number|null,
  "operating_expenses": number|null,
  "provisions_and_contingencies": number|null,
  "net_profit": number|null,
  "capital_adequacy_ratio_pct": number|null,
  "gross_npa_pct": number|null,
  "net_npa_pct": number|null,
  "return_on_assets_pct": number|null,
  "advances": number|null,
  "deposits": number|null
}"""

_REPORTED_FIELDS = {
    "capital_adequacy_ratio": ("capital_adequacy_ratio_pct", "%"),
    "gross_npa": ("gross_npa_pct", "%"),
    "net_npa": ("net_npa_pct", "%"),
    "roa": ("return_on_assets_pct", "%"),
}


def _parse_period(period_label: str | None, fallback: datetime) -> str:
    if period_label:
        for fmt in ("%d.%m.%Y", "%d-%m-%Y"):
            try:
                return datetime.strptime(period_label.strip(), fmt).date().isoformat()
            except ValueError:
                continue
    return fallback.date().isoformat()


def extract_metrics_from_ocr_text(ocr_text: str, llm_client=None) -> dict:
    client = llm_client or default_llm_client
    # This account's Groq tier has an 8000 tokens/minute ceiling and the API
    # reserves the full requested max_tokens against that budget upfront
    # (not just what's actually generated) — confirmed empirically: the
    # default config.llm_max_tokens=4096 pushed every single extraction call
    # over the limit (~4100 input + 4096 reserved output ≈ 8200 > 8000).
    # gpt-oss-20b spends real "reasoning" tokens even in JSON mode — a normal
    # filing measured ~600 reasoning + ~140 JSON tokens (742 completion total
    # on 3308 prompt tokens) — so anything much below ~1500 truncates the
    # reasoning pass and fails Groq's own JSON validation with an opaque,
    # empty-body 400. 3000 leaves comfortable headroom while keeping
    # input+output safely under the 8000 TPM ceiling. A handful of unusually
    # dense filings (e.g. annual results bundling standalone + consolidated
    # tables) can still fail extraction regardless of budget — that's fine,
    # _ingest_one_filing already skips a failed filing gracefully.
    if llm_client is not None:
        return client.chat_json(_EXTRACTION_SYSTEM_PROMPT, ocr_text[:8000], max_tokens=3000)
    # Claude migration, batch 1e-1: Claude Haiku with the schema enforced when config.llm_primary ==
    # "claude"; otherwise exactly the call above (app/llm/client.py::extract_json).
    from app.llm.client import extract_json
    from app.llm.schemas.bank_filing import BankFilingFigures

    return extract_json(_EXTRACTION_SYSTEM_PROMPT, ocr_text[:8000], BankFilingFigures, legacy_max_tokens=3000)


def _to_float(val) -> float | None:
    if val is None:
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


_ANNOUNCEMENTS_URL = "https://www.nseindia.com/api/corporate-announcements"
_RESULTS_DESC = "Outcome of Board Meeting"
_PUBLISH_WINDOW_DAYS = 75  # results are announced within ~45 days of the quarter end (60 for Q4)

# NSE banking-results data file element -> (extracted field, kind). Amounts are filed in rupees,
# ratios as fractions (0.0117 = 1.17 %). Read from the quarter context ("OneD").
_XBRL_FIELDS = {
    "InterestEarned": ("interest_earned", "amount"),
    "InterestExpended": ("interest_expended", "amount"),
    "OtherIncome": ("other_income", "amount"),
    "OperatingExpenses": ("operating_expenses", "amount"),
    "ProvisionsOtherThanTaxAndContingencies": ("provisions_and_contingencies", "amount"),
    "ProfitLossForThePeriod": ("net_profit", "amount"),
    "PercentageOfGrossNpa": ("gross_npa_pct", "ratio"),
    "PercentageOfNpa": ("net_npa_pct", "ratio"),
    "ReturnOnAssets": ("return_on_assets_pct", "ratio"),
}


def _parse_an_dt(row: dict) -> datetime | None:
    try:
        return datetime.strptime((row.get("an_dt") or "").split(" ")[0], "%d-%b-%Y")
    except ValueError:
        return None


def _results_announcements(symbol: str, session, years: float = 0.6) -> list[dict]:
    """NSE "Outcome of Board Meeting" announcements that carry the financial results, newest first.
    The feed is queried in windows of about six months. Never raises."""
    out: list[dict] = []
    to_date = datetime.now()
    earliest = to_date - timedelta(days=int(365 * years))
    while to_date > earliest:
        from_date = max(earliest, to_date - timedelta(days=180))
        try:
            r = session.get(_ANNOUNCEMENTS_URL, timeout=30, headers={"Referer": nse_client.BOOTSTRAP_URL}, params={
                "index": "equities", "symbol": symbol,
                "from_date": from_date.strftime("%d-%m-%Y"), "to_date": to_date.strftime("%d-%m-%Y")})
            r.raise_for_status()
            rows = r.json() or []
        except Exception as e:  # noqa: BLE001
            logger.warning("banking_ingestion: NSE announcements failed", symbol=symbol, error=str(e))
            rows = []
        out += [row for row in rows if row.get("desc") == _RESULTS_DESC and row.get("attchmntFile")
                and "financial result" in (row.get("attchmntText") or "").lower() and _parse_an_dt(row)]
        to_date = from_date - timedelta(days=1)
    out.sort(key=_parse_an_dt, reverse=True)
    return out


def _standalone_results(symbol: str, nse) -> list:
    try:
        return [f for f in nse.results(symbol) if f.basis == "STANDALONE"]
    except Exception as e:  # noqa: BLE001
        logger.warning("banking_ingestion: NSE results feed failed", symbol=symbol, error=str(e))
        return []


def _announcement_for(period_end: date, announcements: list[dict]) -> dict | None:
    """The results announcement for a quarter: the earliest one published after the quarter ended and
    within the publishing window (a later one is usually a correction or the next quarter)."""
    hits = [a for a in announcements
            if period_end < _parse_an_dt(a).date() <= period_end + timedelta(days=_PUBLISH_WINDOW_DAYS)]
    return min(hits, key=_parse_an_dt) if hits else None


def _xbrl_values(content: bytes) -> dict:
    """Extracted-field values from a results data file (crore and %), only those present."""
    from app.fundamental.bie import xbrl

    inst = xbrl.parse(content)
    out = {}
    for element, (field, kind) in _XBRL_FIELDS.items():
        raw = inst.lookup(element, "OneD")
        value = _to_float(raw)
        if value is None:
            continue
        out[field] = round(value / 1e7, 2) if kind == "amount" else round(value * 100, 4)
    return out


def _compact(text: str) -> str:
    """Layout text with column padding squeezed to two spaces, blank lines dropped."""
    return "\n".join(re.sub(r" {3,}", "  ", line).rstrip() for line in text.splitlines() if line.strip())


def _results_text(pdf_bytes: bytes) -> str:
    """The text the model reads for one results PDF.

    NSE results PDFs usually carry a text layer, which keeps the table's columns in order; Tesseract on the
    page images was seen (HDFC Bank, Sep 2026 quarter) to scramble them ("19.57% 19.95% 18.87% ..." for a
    row whose current-quarter value is 18.87%), so the model picked last quarter's capital adequacy.
    So: the text layer's results-table page, plus the number lines of the statement of assets and
    liabilities (advances, deposits). Only a PDF without a usable text layer is OCR'd, as before."""
    try:
        import pdfplumber

        with pdfplumber.open(io.BytesIO(pdf_bytes)) as doc:
            pages = [_compact(page.extract_text(layout=True) or "") for page in doc.pages[:12]]
    except Exception:  # noqa: BLE001 — not a readable PDF text layer
        pages = []
    lower = [p.lower() for p in pages]
    results = next((p for p, l in zip(pages, lower) if "interest earned" in l and "capital adequacy" in l), None)
    if results is None:
        return ocr_pdf_pages(pdf_bytes, page_indices=[1, 2, 3, 4])
    parts = [results]
    balance = next((p for p, l in zip(pages, lower)
                    if "assets and liabilities" in l and "deposits" in l and "advances" in l), None)
    if balance is not None:
        parts.append("\n".join(line for line in balance.splitlines()
                                if re.search(r"\d", line) or "as at" in line.lower()))
    return "\n\n".join(parts)


def _store_results_pdf(db: Session, company_id: str, url: str, pdf_bytes: bytes) -> None:
    """Durably store the results PDF in MinIO (the extracted CAR/advances can be re-verified later).
    Never raises — a storage failure shouldn't break ingestion."""
    storage_key = f"nse_results/{company_id}/{url.rsplit('/', 1)[-1]}"
    try:
        if db.query(Document).filter_by(storage_key=storage_key).first():
            return
        sha256 = put_document(storage_key, pdf_bytes, content_type="application/pdf")
        if sha256 is None:
            return
        db.add(Document(
            id=str(uuid.uuid4()), company_id=company_id, source="NSE", document_type="QUARTERLY_FILING",
            url=url, sha256=sha256, storage_key=storage_key, file_size=len(pdf_bytes),
            retrieved_at=datetime.now(timezone.utc),
        ))
        db.flush()
    except Exception as e:  # noqa: BLE001
        logger.warning("banking_ingestion: document storage failed", company_id=company_id, error=str(e))


def _ingest_quarter(db: Session, company_id: str, *, results=None, announcement: dict | None, session, nse) -> list:
    """One quarter: the data file's values (HIGH) and the PDF's OCR'd values (MEDIUM) for what the data
    file lacks; then the derived ratios. Never raises — logs and returns what was stored."""
    inserted: list = []
    xbrl_vals: dict = {}
    if results is not None:
        try:
            xbrl_vals = _xbrl_values(nse.fetch(results.xbrl_url))
        except Exception as e:  # noqa: BLE001
            logger.warning("banking_ingestion: results data file unreadable", url=results.xbrl_url, error=str(e))

    ocr_vals: dict = {}
    pdf_url = announcement.get("attchmntFile") if announcement else None
    if pdf_url:
        try:
            pdf_bytes = nse_client.download_pdf(pdf_url, session=session)
            _store_results_pdf(db, company_id, pdf_url, pdf_bytes)
            results_text = _results_text(pdf_bytes)
            ocr_vals = extract_metrics_from_ocr_text(results_text) or {}
            # Only figures printed in the text the model was sent are used (app/fundamental/validation/grounding.py);
            # the data file's values are exact and need no such check.
            from app.fundamental.validation.grounding import PERCENT, ground

            ocr_vals, dropped = ground(ocr_vals, results_text[:8000], scales=PERCENT)
            if dropped:
                logger.warning("banking_ingestion: values not in the results text, not stored",
                               url=pdf_url, dropped=dropped)
        except Exception as e:  # noqa: BLE001
            logger.warning("banking_ingestion: results PDF OCR/extraction failed", url=pdf_url, error=str(e))
    if not xbrl_vals and not ocr_vals:
        return inserted

    announced = _parse_an_dt(announcement) if announcement else None
    source_date = announced or (results.published_at if results is not None else None) or datetime.now()
    if results is not None:
        period = results.period_end.isoformat()
    else:
        period = _parse_period(ocr_vals.get("period_label"), source_date)
    xbrl_url = results.xbrl_url if results is not None else None
    pdf_document = ((announcement or {}).get("attchmntText") or "NSE financial results filing")[:250]

    def value_of(field: str):
        """(value, source, confidence, url, document, raw) for a field: the data file first."""
        if field in xbrl_vals:
            return (xbrl_vals[field], "NSE_XBRL", "HIGH", xbrl_url,
                    f"NSE results data file (XBRL), standalone, quarter ended {period}", str(xbrl_vals[field]))
        value = _to_float(ocr_vals.get(field))
        if value is None:
            return None
        return value, "NSE_FILING_OCR", "MEDIUM", pdf_url, pdf_document, str(ocr_vals.get(field))

    for metric_key, (field, unit) in _REPORTED_FIELDS.items():
        got = value_of(field)
        if got is None:
            continue
        value, source, confidence, url, document, raw = got
        row = metric_store.insert_metric_value(
            db, company_id=company_id, metric_key=metric_key, period=period, value=value, unit=unit,
            source=source, source_tier=1, reported_or_calculated="REPORTED", confidence=confidence,
            source_url=url, source_document=document, source_date=source_date, raw_reported_value=raw,
        )
        if row is not None:
            inserted.append(row)

    # DERIVED, LOW confidence: period-end-balance approximations.
    def num(field):
        got = value_of(field)
        return got[0] if got else None

    opex, interest_earned = num("operating_expenses"), num("interest_earned")
    interest_expended, other_income = num("interest_expended"), num("other_income")
    provisions, advances = num("provisions_and_contingencies"), num("advances")
    derived_url, derived_doc = xbrl_url or pdf_url, pdf_document if pdf_url else f"NSE results data file, {period}"

    if opex is not None and interest_earned is not None and interest_expended is not None and other_income is not None:
        denom = interest_earned - interest_expended + other_income
        if denom:
            row = metric_store.insert_metric_value(
                db, company_id=company_id, metric_key="cost_to_income_ratio", period=period,
                value=round(opex / denom * 100, 2), unit="%", source="CALCULATED", source_tier=2,
                reported_or_calculated="CALCULATED", confidence="LOW",
                calculation_formula="operating_expenses / (interest_earned - interest_expended + other_income) * 100, "
                                    "from the quarter's filed figures (NSE data file where available)",
                source_url=derived_url, source_document=derived_doc, source_date=source_date,
            )
            if row is not None:
                inserted.append(row)

    if provisions is not None and advances:
        row = metric_store.insert_metric_value(
            db, company_id=company_id, metric_key="credit_cost", period=period,
            value=round(provisions / advances * 100, 2), unit="%", source="CALCULATED", source_tier=2,
            reported_or_calculated="ESTIMATED", confidence="LOW",
            calculation_formula="provisions_and_contingencies / period-end advances * 100 (single quarter, "
                                "not annualized; approximates average advances with period-end balance)",
            source_url=derived_url, source_document=derived_doc, source_date=source_date,
        )
        if row is not None:
            inserted.append(row)
    return inserted


def ingest_bank_filing(db: Session, company_id: str, symbol: str) -> list:
    """The latest quarter's NSE results (data file + results PDF) for a bank, every value stored with
    provenance. Returns the MetricDataPoint rows inserted. Never raises for "nothing found" — logs and
    returns an empty list, since a missing filing is a legitimate, poll-again-later state."""
    from app.ingestion.nse_filings import NseFilings

    session = nse_client._session()
    nse = NseFilings(session=session)
    filings = _standalone_results(symbol, nse)
    announcements = _results_announcements(symbol, session, years=0.6)
    if not filings and not announcements:
        logger.info("banking_ingestion: no NSE results found", symbol=symbol)
        return []
    latest = filings[0] if filings else None
    announcement = _announcement_for(latest.period_end, announcements) if latest else announcements[0]
    if latest is not None and announcements and _parse_an_dt(announcements[0]).date() > (
            latest.period_end + timedelta(days=_PUBLISH_WINDOW_DAYS)):
        latest, announcement = None, announcements[0]   # a newer quarter's PDF is out before its data file
    return _ingest_quarter(db, company_id, results=latest, announcement=announcement, session=session, nse=nse)


def backfill_bank_history(db: Session, company_id: str, symbol: str, years: int = 5) -> list:
    """Walk back `years` of quarterly NSE results and ingest each one. Slow — one OCR+model pass per
    quarter that has a results PDF — intended to run once per company, not on every analysis (see the
    long-TTL gate in orchestrator.py)."""
    from app.ingestion.nse_filings import NseFilings

    session = nse_client._session()
    nse = NseFilings(session=session)
    cutoff = date.today() - timedelta(days=int(365 * years))
    filings = [f for f in _standalone_results(symbol, nse) if f.period_end >= cutoff]
    announcements = _results_announcements(symbol, session, years=years + 0.3)
    logger.info("banking_ingestion: backfill starting", symbol=symbol, quarters_found=len(filings))
    inserted: list = []
    for filing in filings:
        inserted.extend(_ingest_quarter(db, company_id, results=filing,
                                        announcement=_announcement_for(filing.period_end, announcements),
                                        session=session, nse=nse))
        db.flush()
        time.sleep(1.0)  # stay under the model provider's per-minute token/request budget
    logger.info("banking_ingestion: backfill complete", symbol=symbol,
                quarters_processed=len(filings), values_inserted=len(inserted))
    return inserted


def backfill_all_banks(db: Session, max_companies_per_run: int = 3, years: int = 5) -> dict:
    """Batch driver for the 5-year OCR backfill — deliberately NOT called
    inline during a live analysis (removed from orchestrator.py 2026-09-10).
    ~15-20 sequential Groq calls per company reliably collided with the
    provider's per-minute rate limit, stalling a brand-new bank's very first
    analysis on the sector_analysis stage for many minutes (escalating 429
    retry-after backoff, observed up to 30s between attempts). The single
    latest-quarter call (`ingest_bank_filing`) stays inline — it's one Groq
    call, not twenty — so a first-time analysis still gets current CAR/ROA/
    gross_npa/net_npa/credit_cost promptly; the 5-year trend history now
    fills in via this batch job instead, same bounded/resumable pattern as
    `annual_report_ingestion.ingest_all_banks_annual_reports` (uses the same
    `banking_backfill:{company_id}` Redis gate orchestrator.py used to set
    inline, so a company already backfilled — by either path — is skipped).
    Meant to be invoked repeatedly (daily cron, or manually) until the whole
    banking universe is covered.
    """
    from app.ingestion.annual_report_ingestion import _bank_stocks
    from app.infrastructure.redis.client import cache_get, cache_set

    _BACKFILL_GATE_TTL = 60 * 60 * 24 * 30  # 30d — mirrors orchestrator.py's former inline gate

    processed, skipped, failed = [], [], []
    for stock in _bank_stocks(db):
        if len(processed) >= max_companies_per_run:
            break
        gate_key = f"banking_backfill:{stock.id}"
        if cache_get(gate_key):
            skipped.append(stock.id)
            continue
        try:
            rows = backfill_bank_history(db, company_id=stock.id, symbol=stock.symbol, years=years)
            db.commit()
            processed.append({"company_id": stock.id, "values_inserted": len(rows)})
        except Exception as e:
            db.rollback()
            logger.warning("backfill_all_banks: company failed", stock_id=stock.id, error=str(e))
            failed.append(stock.id)
        cache_set(gate_key, "1", _BACKFILL_GATE_TTL)

    logger.info("backfill_all_banks: run complete",
                processed=len(processed), skipped=len(skipped), failed=len(failed))
    return {"processed": processed, "skipped": skipped, "failed": failed}
