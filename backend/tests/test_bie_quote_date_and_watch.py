"""Phase 7: (1) the NSE price is dated by NSE's own quote time, not the day it was fetched (TANLA's quote fetched on
Saturday 5 Dec 2026 carries lastUpdateTime "04-Dec-2026 16:00:00"); (2) the watch list words each disclosed event by
its kind instead of using acquisition wording for every event."""
from __future__ import annotations

import json
from datetime import date
from types import SimpleNamespace

import pytest

from app.fundamental.bie import editorial, pipeline


@pytest.mark.parametrize("stamp, day", [
    ("04-Dec-2026 16:00:00", date(2026, 12, 4)),
    ("06-Dec-2026 10:31:07", date(2026, 12, 6)),
    (None, None), ("", None), ("-", None), ("2026-12-04", None),
])
def test_quote_day_reads_nse_time(stamp, day):
    assert pipeline._quote_day(stamp) == day


def _run_identity(monkeypatch, stamp):
    meta = json.dumps({"companyName": "Tanla Platforms Limited", "isin": "INE483C01032", "activeSeries": ["EQ"]}).encode()
    entry = {"secInfo": {"basicIndustry": "Software Products"},
             "tradeInfo": {"issuedSize": 134000000, "faceValue": 1, "lastPrice": 644.35, "totalMarketCap": 86339, "ffmc": 48000}}
    if stamp is not None:
        entry["lastUpdateTime"] = stamp
    data = json.dumps({"equityResponse": [entry]}).encode()
    nse = SimpleNamespace(symbol_meta_url=lambda s: "meta", symbol_data_url=lambda s, series: "data",
                          fetch=lambda url, timeout=None: meta if url == "meta" else data)
    docs, facts = {}, []

    def snapshot(**kw):
        docs[kw["document_type"]] = kw
        return SimpleNamespace(id=kw["document_type"])

    build = object.__new__(pipeline.Build)
    build.nse, build.db, build._snapshot = nse, None, snapshot
    monkeypatch.setattr(pipeline, "clear_document_facts", lambda db, doc: None)
    monkeypatch.setattr(pipeline, "record_fact", lambda db, **kw: facts.append(kw))
    build.identity(SimpleNamespace(symbol="TANLA", id="NSE:TANLA", company_name="Tanla"))
    return docs, {f["key"]: f["period_end"] for f in facts}


def test_price_facts_take_the_quote_date(monkeypatch):
    docs, dated = _run_identity(monkeypatch, "04-Dec-2026 16:00:00")
    for key in ("last_price", "market_cap", "free_float_market_cap"):
        assert dated[key] == date(2026, 12, 4), key
    assert docs["NSE_SYMBOL_DATA"]["period_end"] == date(2026, 12, 4)
    # descriptive facts and the metadata file stay dated on the day they were read
    assert dated["basic_industry"] == dated["company_name"] == date.today()
    assert docs["NSE_SYMBOL_META"]["period_end"] == date.today()


def test_price_without_a_quote_time_keeps_the_fetch_day(monkeypatch):
    _, dated = _run_identity(monkeypatch, None)
    assert dated["last_price"] == date.today()


@pytest.mark.parametrize("kind, wording", [
    ("Acquisition", "completion, cost and first reported contribution"),
    ("Regulatory order", "the order's terms, any penalty or appeal, and the effect on operations"),
    ("Litigation", "the outcome, the amount at stake and any provision"),
    ("Restructuring", "approvals, the effective date and the effect on reported figures"),
    ("Scheme of arrangement", "approvals, the effective date and the effect on reported figures"),
    ("Something new", "follow-up filings"),
])
def test_watch_wording_follows_the_event_kind(kind, wording):
    assert editorial._event_watch({"kind": kind, "date": date(2026, 4, 7)}) == f"{kind} disclosed 07 Apr 2026: {wording}"


def test_triggers_use_the_kind_wording():
    r = {"valuation": {"scenarios": {"Base": {"rows": [{"label": "FY2027", "end": date(2027, 3, 31)}]}}, "grid": [], "units": []},
         "cash": {"latest": None}, "lenders": [], "guidance": None,
         "events": [{"kind": "Acquisition", "date": date(2026, 7, 28)}, {"kind": "Regulatory order", "date": date(2026, 4, 7)}]}
    watch = editorial.build_triggers(r)["watch"]
    assert watch[0] == "Acquisition disclosed 28 Jul 2026: completion, cost and first reported contribution"
    assert watch[1] == "Regulatory order disclosed 07 Apr 2026: the order's terms, any penalty or appeal, and the effect on operations"
