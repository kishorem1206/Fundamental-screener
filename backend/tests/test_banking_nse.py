"""banking_ingestion on NSE (2026-12-05): results data file (XBRL) first, results-PDF OCR for the rest."""
from __future__ import annotations

from datetime import date, datetime

import pytest

from tests.conftest import page_with

from app.ingestion.nse_filings import ResultsFiling, _real_url
from app.infrastructure.database import metric_store
from app.ingestion import banking_ingestion as bi

XBRL = b"""<?xml version="1.0" encoding="UTF-8"?>
<xbrli:xbrl xmlns:xbrli="http://www.xbrl.org/2003/instance" xmlns:in-capmkt="http://x">
  <xbrli:context id="OneD"><xbrli:entity><xbrli:identifier scheme="x">B</xbrli:identifier></xbrli:entity>
    <xbrli:period><xbrli:startDate>2026-04-01</xbrli:startDate><xbrli:endDate>2026-06-30</xbrli:endDate></xbrli:period></xbrli:context>
  <in-capmkt:InterestEarned contextRef="OneD" unitRef="INR" decimals="-5">793627800000</in-capmkt:InterestEarned>
  <in-capmkt:InterestExpended contextRef="OneD" unitRef="INR" decimals="-5">458288300000</in-capmkt:InterestExpended>
  <in-capmkt:OtherIncome contextRef="OneD" unitRef="INR" decimals="-5">128216000000</in-capmkt:OtherIncome>
  <in-capmkt:OperatingExpenses contextRef="OneD" unitRef="INR" decimals="-5">181874900000</in-capmkt:OperatingExpenses>
  <in-capmkt:ProvisionsOtherThanTaxAndContingencies contextRef="OneD" unitRef="INR" decimals="-5">30597600000</in-capmkt:ProvisionsOtherThanTaxAndContingencies>
  <in-capmkt:PercentageOfGrossNpa contextRef="OneD" unitRef="pure" decimals="4">0.0117</in-capmkt:PercentageOfGrossNpa>
  <in-capmkt:PercentageOfNpa contextRef="OneD" unitRef="pure" decimals="4">0.0041</in-capmkt:PercentageOfNpa>
  <in-capmkt:ReturnOnAssets contextRef="OneD" unitRef="pure" decimals="4">0.0046</in-capmkt:ReturnOnAssets>
</xbrli:xbrl>"""

FILING = ResultsFiling(period_end=date(2026, 6, 30), basis="STANDALONE", audited=False,
                       xbrl_url="https://nsearchives.nseindia.com/x.xml", readable_url=None, pdf_url=None,
                       published_at=datetime(2026, 7, 18), feed="integrated")
ANNOUNCEMENT = {"an_dt": "18-Jul-2026 14:22:30", "desc": "Outcome of Board Meeting",
                "attchmntFile": "https://nsearchives.nseindia.com/corporate/R.pdf",
                "attchmntText": "Bank has submitted to the Exchange, the financial results for the period ended June 30, 2026"}


class FakeNse:
    def __init__(self, filings=(FILING,)):
        self.filings, self.fetched = list(filings), []

    def fetch(self, url):
        self.fetched.append(url)
        return XBRL

    def results(self, symbol):
        return self.filings


class FakeSession:
    def __init__(self):
        self.gets = []

    def get(self, url, **kw):
        self.gets.append(url)
        return type("R", (), {"status_code": 200, "content": b"%PDF-1.4 results %%EOF",
                              "raise_for_status": lambda self: None})()


def test_xbrl_values_are_converted_to_crore_and_percent():
    v = bi._xbrl_values(XBRL)
    assert v == {"interest_earned": 79362.78, "interest_expended": 45828.83, "other_income": 12821.6,
                 "operating_expenses": 18187.49, "provisions_and_contingencies": 3059.76,
                 "gross_npa_pct": 1.17, "net_npa_pct": 0.41, "return_on_assets_pct": 0.46}


def test_announcement_is_matched_to_its_quarter():
    later = ANNOUNCEMENT | {"an_dt": "17-Oct-2026 13:56:22"}
    before = ANNOUNCEMENT | {"an_dt": "20-Apr-2026 10:00:00"}
    assert bi._announcement_for(date(2026, 6, 30), [later, ANNOUNCEMENT, before]) is ANNOUNCEMENT
    assert bi._announcement_for(date(2025, 6, 30), [later, ANNOUNCEMENT]) is None


def test_quarter_uses_data_file_first_and_ocr_for_the_rest(monkeypatch, db):
    monkeypatch.setattr(bi, "ocr_pdf_pages", lambda pdf, page_indices: "Capital Adequacy Ratio 19.57% Advances 3037303.31 GNPA 9.99")
    monkeypatch.setattr(bi, "_store_results_pdf", lambda *a, **k: None)
    monkeypatch.setattr(bi, "extract_metrics_from_ocr_text", lambda text: {
        "gross_npa_pct": 9.99,  # an OCR misread: must lose to the data file
        "capital_adequacy_ratio_pct": 19.57, "advances": 3037303.31, "period_label": "30.06.2026"})
    rows = bi._ingest_quarter(db, "NSE:HDFCBANK", results=FILING, announcement=ANNOUNCEMENT,
                              session=FakeSession(), nse=FakeNse())
    by_key = {r.metric_key: r for r in rows}
    assert float(by_key["gross_npa"].value) == 1.17 and by_key["gross_npa"].source == "NSE_XBRL"
    assert by_key["gross_npa"].confidence == "HIGH" and by_key["gross_npa"].period == "2026-06-30"
    assert float(by_key["capital_adequacy_ratio"].value) == 19.57
    assert by_key["capital_adequacy_ratio"].source == "NSE_FILING_OCR" and by_key["capital_adequacy_ratio"].confidence == "MEDIUM"
    assert by_key["roa"].source == "NSE_XBRL"
    # derived from the data file's P&L lines and the OCR'd advances
    assert float(by_key["cost_to_income_ratio"].value) == round(18187.49 / (79362.78 - 45828.83 + 12821.6) * 100, 2)
    assert float(by_key["credit_cost"].value) == round(3059.76 / 3037303.31 * 100, 2)


def test_quarter_without_a_pdf_still_stores_the_data_file(monkeypatch, db):
    monkeypatch.setattr(bi, "extract_metrics_from_ocr_text", lambda text: pytest.fail("no PDF, no OCR"))
    rows = bi._ingest_quarter(db, "NSE:HDFCBANK", results=FILING, announcement=None, session=FakeSession(), nse=FakeNse())
    assert {r.metric_key for r in rows} == {"gross_npa", "net_npa", "roa", "cost_to_income_ratio"}


def test_latest_quarter_is_ingested(monkeypatch, db):
    seen = {}
    monkeypatch.setattr(bi.nse_client, "_session", lambda: FakeSession())
    monkeypatch.setattr("app.ingestion.nse_filings.NseFilings", lambda session=None: FakeNse())
    monkeypatch.setattr(bi, "_results_announcements", lambda symbol, session, years: [ANNOUNCEMENT])
    monkeypatch.setattr(bi, "_ingest_quarter", lambda db, cid, **kw: seen.update(kw) or ["row"])
    assert bi.ingest_bank_filing(db, "NSE:HDFCBANK", "HDFCBANK") == ["row"]
    assert seen["results"] is FILING and seen["announcement"] is ANNOUNCEMENT


def test_nse_null_pdf_links_are_dropped():
    assert _real_url("https://nsearchives.nseindia.in/corporate/null") is None
    assert _real_url("") is None and _real_url(None) is None
    assert _real_url("https://x/corporate/a.pdf") == "https://x/corporate/a.pdf"


def test_new_sources_are_accepted_by_the_ledger():
    assert {"NSE_XBRL", "NSE_FILING_OCR", "NSE_CONCALL"} <= metric_store.VALID_SOURCES


def test_truncated_pdf_falls_back_to_the_other_archive_host():
    from app.ingestion import nse_client

    class Session:
        def __init__(self):
            self.urls = []

        def get(self, url, **kw):
            self.urls.append(url)
            body = b"%PDF-1.7 cut off" if "//nsearchives." in url else b"%PDF-1.7 whole %%EOF\n"
            return type("R", (), {"status_code": 200, "content": body})()

    s = Session()
    url = "https://nsearchives.nseindia.com/corporate/R.pdf"
    assert nse_client.download_pdf(url, session=s) == b"%PDF-1.7 whole %%EOF\n"
    assert s.urls == [url, "https://archives.nseindia.com/corporate/R.pdf"]
    s2 = Session()
    in_url = "https://nsearchives.nseindia.in/corporate/R.pdf"   # the feed also links the .in host
    assert nse_client.download_pdf(in_url, session=s2) == b"%PDF-1.7 whole %%EOF\n"
    assert s2.urls == [in_url, "https://archives.nseindia.com/corporate/R.pdf"]

    class Broken(Session):
        def get(self, url, **kw):
            return type("R", (), {"status_code": 200, "content": b"%PDF-1.7 cut off"})()

    with pytest.raises(ValueError):
        nse_client.download_pdf(url, session=Broken())


def test_transcripts_are_found_in_any_category_when_the_filing_says_so(monkeypatch):
    from app.ingestion import nse_concall_client as ncc

    rows = [
        {"desc": "Updates", "attchmntText": "Infosys Limited has informed the Exchange regarding 'Earnings Call Transcript'.", "attchmntFile": "a.pdf"},
        {"desc": ncc._CONCALL_DESC, "attchmntText": "Transcript of the analyst meet", "attchmntFile": "b.pdf"},
        {"desc": ncc._CONCALL_DESC, "attchmntText": "Schedule of analyst meet", "attchmntFile": "c.pdf"},
        {"desc": "Updates", "attchmntText": "Transcript of the AGM speech", "attchmntFile": "d.pdf"},
        {"desc": "Updates", "attchmntText": "Earnings call transcript", "attchmntFile": ""},
    ]

    class Session:
        def get(self, *a, **k):
            return type("R", (), {"json": lambda self: rows, "raise_for_status": lambda self: None})()

    found = ncc.find_transcript_filings("INFY", session=Session())
    assert [r["attchmntFile"] for r in found] == ["a.pdf", "b.pdf"]
