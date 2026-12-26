"""The printed report's bookmarks and feet, and how its pages hold when a company has too little, too much or too long (user's follow-up
review of the Krishna Defence report, 26 Dec 2026). Every fault scripts/report_ui/layout.py knows is looked for: a heading alone at the foot of a
page, half a page empty beside the other, text over text or outside the margin, a bookmark at the wrong place, a wrong page count."""
from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

pytest.importorskip("playwright")
from app.reporting import pdf_outline  # noqa: E402
from scripts.report_ui import layout, parity, stress  # noqa: E402
from tests.reporting.test_report_ui_parity import FIXTURES, TEMPLATE  # noqa: E402


def _at(page: int, top: float, name: str) -> dict:
    return {"name": name, "page": page, "top": top}


def test_a_foot_names_the_section_a_page_begins_in():
    found = [_at(0, 842, "01"), _at(2, 780, "02"), _at(2, 400, "03"), _at(4, 500, "04")]
    #            cover, goes on from the cover, opens with 02, goes on from 03, 03 above and 04 further down, goes on from 04
    assert pdf_outline.feet(found, 6) == ["", "01", "", "03", "03", "04"]


def test_a_section_that_is_not_in_the_outline_is_an_error_not_a_wrong_bookmark(tmp_path):
    from pypdf import PdfWriter
    w = PdfWriter()
    w.add_blank_page(595, 842)
    w.add_outline_item("Another heading", 0)
    pdf = tmp_path / "x.pdf"
    w.write(str(pdf))
    with pytest.raises(ValueError, match="02"):
        pdf_outline.places(pdf, [{"name": "02 · Business", "title": "Sector-specific operating metrics.", "above": 0}])


def test_the_report_still_goes_out_when_its_bookmarks_cannot_be_made(tmp_path, monkeypatch):
    from app.reporting import editorial_pdf_service as service

    class Page:
        def evaluate(self, js, arg=None):
            return []

        def pdf(self, path, **_):
            Path(path).write_bytes(b"%PDF as printed")

    monkeypatch.setattr(pdf_outline, "places", lambda *_: (_ for _ in ()).throw(ValueError("not found")))
    out = tmp_path / "r.pdf"
    service._print(Page(), out)
    assert out.read_bytes() == b"%PDF as printed" and [p.name for p in tmp_path.iterdir()] == ["r.pdf"]


def _print_all(payloads: dict[str, dict], folder: Path) -> dict[str, dict]:
    from playwright.async_api import async_playwright

    async def go() -> dict[str, dict]:
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            html, few = TEMPLATE.read_text("utf-8"), asyncio.Semaphore(4)

            async def one(name: str, payload: dict) -> tuple[str, dict]:
                async with few:
                    return name, await parity.draw(browser, parity.fill(html, payload), folder / f"{name}.pdf")
            try:
                return dict(await asyncio.gather(*[one(*x) for x in payloads.items()]))
            finally:
                await browser.close()
    return asyncio.run(go())


@pytest.fixture(scope="module")
def printed(tmp_path_factory):
    folder = tmp_path_factory.mktemp("printed")
    payload = {n: parity.read(FIXTURES / f"{n}.payload.json.gz") for n in ("LCL", "HDFCBANK", "TANLA")}
    copies = {f"LCL-{k}": v for k, v in stress.variants(payload["LCL"]).items()} | {"HDFCBANK-no_data": stress.variants(payload["HDFCBANK"])["no_data"]}
    return folder, _print_all(payload | copies, folder)


NAMES = ["LCL", "HDFCBANK", "TANLA", "HDFCBANK-no_data", "LCL-no_data", "LCL-one_acquisition", "LCL-announcements_5", "LCL-announcements_15",
         "LCL-long_names", "LCL-peers_6", "LCL-peers_12", "LCL-no_ai"]


@pytest.mark.parametrize("name", NAMES)
def test_no_page_has_a_fault_of_layout_and_no_word_is_lost(printed, name):
    folder, drawn = printed
    pdf = folder / f"{name}.pdf"
    assert layout.check(str(pdf))["faults"] == []
    assert parity.missing_in_pdf(drawn[name]["text"], pdf) == []


def test_one_bookmark_a_section_and_the_text_can_be_selected(printed):
    from pypdf import PdfReader
    reader = PdfReader(printed[0] / "LCL.pdf")
    marks = [o.title for o in reader.outline]
    assert [m[:2] for m in marks] == [f"{i:02d}" for i in range(1, len(marks) + 1)] and len(marks) == 18
    assert all(len(p.extract_text()) > 200 for p in reader.pages)


def test_the_layout_check_notices_a_wrong_bookmark(printed, tmp_path):
    from pypdf import PdfReader, PdfWriter
    reader = PdfReader(printed[0] / "LCL.pdf")
    marks = [(o.title, reader.get_destination_page_number(o)) for o in reader.outline]
    w = PdfWriter(clone_from=str(printed[0] / "LCL.pdf"))
    del w._root_object["/Outlines"]
    for i, (title, page) in enumerate(marks):
        w.add_outline_item(title, page + (i == 5))
    bad = tmp_path / "bad.pdf"
    w.write(str(bad))
    assert any("bookmark" in f for f in layout.check(str(bad))["faults"])
