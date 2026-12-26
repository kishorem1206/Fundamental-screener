"""The report's design may change, its content may not (user's specification of 26 Dec 2026). A frozen payload is drawn with the template in
use and compared with the words, figures and chart data kept from before the redesign; and the comparison is shown to notice every kind of
change it is there for."""
from __future__ import annotations

import asyncio
import copy
import os
from pathlib import Path

import pytest

pytest.importorskip("playwright")
from scripts.report_ui import parity  # noqa: E402

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "report_ui"
# the installed template; REPORT_UI_TEMPLATE names a build that is not installed yet
TEMPLATE = Path(os.environ.get("REPORT_UI_TEMPLATE") or Path(__file__).resolve().parents[2] / "app" / "reporting" / "templates" / "export_dashboard_template.html")


def _draw(*payloads: dict, pdf: Path | None = None) -> list[dict]:
    from playwright.async_api import async_playwright

    async def go() -> list[dict]:
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            html = TEMPLATE.read_text("utf-8")
            try:
                return list(await asyncio.gather(*[parity.draw(browser, parity.fill(html, x), pdf) for x in payloads]))
            finally:
                await browser.close()
    return asyncio.run(go())


@pytest.mark.parametrize("name", ["LCL", "HDFCBANK", "TANLA"])
def test_words_figures_and_chart_data_are_those_from_before_the_redesign(name, tmp_path):
    """Apart from the changes of content that were asked for, each listed in NAME.expected.json."""
    pdf = tmp_path / f"{name}.pdf"
    now = _draw(parity.read(FIXTURES / f"{name}.payload.json.gz"), pdf=pdf)[0]
    assert parity.differences(parity.read(FIXTURES / f"{name}.manifest.json.gz"), now, limit=10_000) == parity.read(FIXTURES / f"{name}.expected.json")
    assert parity.missing_in_pdf(now["text"], pdf) == []


def _change(payload: dict, what: str) -> dict:
    p = copy.deepcopy(payload)
    a, b = p["analysis"], p["bundle"]
    part = lambda key: next(v for k, v in b.items() if k.startswith(key))
    if what == "amount":
        for k, v in b.items():
            if k.startswith("/cash-flow-intelligence/"):
                v["free_cash_flow"]["reconciliation"]["reported_fcf"] = 295.0
    elif what == "date":
        part("/quarterly-intelligence/")["period"] = "2026-06-30"
    elif what == "missing value":
        a["metrics"]["peg_ratio"] = 0.0
    elif what == "source":
        part("/quarterly-intelligence/")["sector_kpis"]["metrics"][0]["source_label"] = "Annual report"
    elif what == "quote":
        g = part("/concall/")["guidance"][0]
        g["excerpt"] = g["excerpt"].replace("approximately", "about")
    elif what == "chart value":
        part("/premium/")["price_chart"]["1y"][5]["close"] += 0.05
    elif what == "score":
        a["overall_score"] = 80.5
    elif what == "AI sentence":
        a["ai_analysis"]["growth_outlook"] = a["ai_analysis"]["growth_outlook"].replace("rose", "grew")
    elif what == "table row":
        a["peers"]["peers"] = a["peers"]["peers"][:-1]
    return p


@pytest.mark.parametrize("what", ["amount", "date", "missing value", "source", "quote", "chart value", "score", "AI sentence", "table row"])
def test_the_comparison_notices(what):
    payload = parity.read(FIXTURES / "LCL.payload.json.gz")
    changed = _change(payload, what)
    assert parity.digest(changed) != parity.digest(payload)
    assert parity.differences(parity.read(FIXTURES / "LCL.manifest.json.gz"), _draw(changed)[0], limit=10_000) != parity.read(FIXTURES / "LCL.expected.json")


@pytest.mark.parametrize("before, after", [("Investing & financing", "Investing and financing"), ("22.20x", "22.2x"), ("Not disclosed in supplied sources", "0"),
                                          ("−7.6", "7.6")])
def test_the_comparison_notices_wording_precision_and_signs(before, after):
    kept = parity.read(FIXTURES / "LCL.manifest.json.gz")
    changed = copy.deepcopy(kept)
    next(o for o in changed["text"] if o["text"].startswith(before))["text"] = after
    assert parity.differences(kept, changed)


def test_the_comparison_notices_a_lost_cell_and_two_rows_changing_places():
    kept = parity.read(FIXTURES / "LCL.manifest.json.gz")
    without, moved = copy.deepcopy(kept), copy.deepcopy(kept)
    without["text"] = [o for o in without["text"] if o["where"] != "table 0 row 2 col 0"]
    assert parity.differences(kept, without)
    a, b = (next(o for o in moved["text"] if o["where"] == f"table 0 row {i} col 1") for i in (2, 4))
    a["text"], b["text"] = b["text"], a["text"]
    assert parity.differences(kept, moved)


def _drawn(html: str, *ways: dict) -> list[dict]:
    from playwright.async_api import async_playwright

    async def go() -> list[dict]:
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            try:
                return list(await asyncio.gather(*[parity.draw(browser, w.pop("html", html), **w) for w in ways]))
            finally:
                await browser.close()
    return asyncio.run(go())


def test_the_time_printed_is_the_one_saved_with_the_analysis_not_the_readers_clock(tmp_path):
    """FA-2026-000149 said 09:34 pm in one print and 02:00 pm in the next: the page printed the clock of the computer that drew it."""
    payload = parity.read(FIXTURES / "LCL.payload.json.gz")
    payload["analysis"]["completed_at"] = "2026-12-26T16:04:39+00:00"
    later = copy.deepcopy(payload)
    later["analysis"]["completed_at"] = "2026-12-26T08:30:00+00:00"
    nowhere = copy.deepcopy(payload)
    for k in ("completed_at", "started_at", "created_at"):
        nowhere["analysis"][k] = None
    template = TEMPLATE.read_text("utf-8")
    html = parity.fill(template, payload)
    here, abroad, moved, without = _drawn(html, {}, {"clock": "2027-03-01T03:00:00+00:00", "zone": "America/New_York"},
                                          {"html": parity.fill(template, later)}, {"html": parity.fill(template, nowhere)})
    said = lambda d: " ".join(o["text"] for o in d["text"])      # noqa: E731
    assert "finished 26 December 2026, 09:34 pm IST (16:04 UTC)" in said(here)
    assert parity.differences(here, abroad) == []
    assert any("02:00 pm IST" in x for x in parity.differences(here, moved))      # another time is another content
    assert "at a time that is not on file" in said(without) and "Date not on file" in said(without)


def test_another_page_number_is_not_another_content(tmp_path):
    html = parity.fill(TEMPLATE.read_text("utf-8"), parity.read(FIXTURES / "LCL.payload.json.gz"))
    pushed = html.replace("</head>", "<style>@media print { #er-peer { break-before: page; padding-top: 120mm !important } }</style></head>", 1)
    one, two = tmp_path / "one.pdf", tmp_path / "two.pdf"
    a, b = _drawn(html, {"pdf": one}, {"html": pushed, "pdf": two})
    from pypdf import PdfReader
    assert [PdfReader(one).get_destination_page_number(o) for o in PdfReader(one).outline if not isinstance(o, list)] \
        != [PdfReader(two).get_destination_page_number(o) for o in PdfReader(two).outline if not isinstance(o, list)]
    assert parity.differences(a, b) == [] and parity.missing_in_pdf(b["text"], two) == []
