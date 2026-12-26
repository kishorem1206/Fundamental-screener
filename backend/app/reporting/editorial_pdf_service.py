"""Renders the Editorial Report tab (frontend/src/pages/full-analysis/EditorialReport.tsx)
to PDF via headless Chromium — same technique `pdf_report_service.py` already
proved out for the older banking Jinja report, pointed at a different
target: the export HTML bundle's `?view=editorial-print` mode
(frontend/src/main.tsx), which renders the editorial document alone with no
dashboard header/tab chrome. This means the PDF is a true snapshot of the
exact same React component and CSS the "Editorial Report" tab shows live —
not a re-implementation in a different rendering engine, so colours, fonts
and layout are identical by construction, and the only remaining work is
print-specific CSS (see EditorialReport.tsx's `@media print` block) rather
than reproducing the design a second time.

Replaces `equity_pdf_service.generate_pdf_report` as what "Download PDF"
returns (2026-09-21, user's explicit request) — that Node/pdf-renderer path
and the two even older ones (`report_service.py`'s ReportLab renderer,
`pdf_report_service.py` + `html_report_service.py`'s banking-only Playwright
path) are left on disk, unused, per this codebase's established convention
of not deleting previously-verified rendering code that might be wanted
again, rather than actively wiring three renderers at once.
"""
from __future__ import annotations

from pathlib import Path

from playwright.sync_api import sync_playwright

from app.config import config
from app.logger import logger

# The report sets its own page (frontend report/styles.ts, `pageFurniture`): size, margins, the page's colour, the running header with the
# company's name and the foot with the page number, all in the report's own fonts. A header and footer from here would be set in the
# browser's default font, on white (26 Dec 2026). The page is printed edge to edge and the report keeps its own 12 mm at the sides.
# The printed width in CSS pixels (A4). The page is laid out at this width before it is printed: with Playwright's default 1,280 the
# charts were measured for a screen, did not shrink with the page, and Chromium then scaled the whole report down to fit them: 22 pages
# of small print where the same report without them ran to 40 (23 Dec 2026).
_PRINT_WIDTH = int(210 * 96 / 25.4)


def _newer_than(path: Path, *sources: Path) -> bool:
    """True when `path` exists and is at least as new as every source that exists."""
    if not path.exists():
        return False
    built = path.stat().st_mtime
    return all(built >= s.stat().st_mtime for s in sources if s.exists())


def export_html_is_current(html_path: Path) -> bool:
    """A cached export HTML is reused only if it was built from the current template. The template is the
    pre-built frontend bundle (`npm run build:export`); TANLA's 6 Dec PDF came from a 15 Nov template and so
    lacked the peer list, payable-days source and net-debt labels the live UI already showed."""
    from app.reporting.html_export_service import drawn_with_this_layout, template_path
    return _newer_than(html_path, template_path()) and drawn_with_this_layout(html_path)


def editorial_pdf_is_current(pdf_path: Path, html_path: Path) -> bool:
    """A cached PDF is reused only if it is newer than both the template and the export HTML it was printed from."""
    from app.reporting.html_export_service import drawn_with_this_layout, template_path
    return _newer_than(pdf_path, template_path(), html_path) and (not html_path.exists() or drawn_with_this_layout(html_path))


def _print(page, pdf_path: Path) -> None:
    """The report as a PDF, with bookmarks and the names of sections that go on over a page (pdf_outline.py)."""
    from app.reporting import pdf_outline
    sections = page.evaluate(pdf_outline.SECTIONS_JS)
    page.pdf(path=str(pdf_path), **pdf_outline.PRINT)
    feet = pdf_path.with_suffix(".feet")
    try:
        found = pdf_outline.places(pdf_path, sections)
        page.evaluate(pdf_outline.FEET_JS, pdf_outline.by_page(found, pdf_path))
        page.pdf(path=str(feet), prefer_css_page_size=True, print_background=False)
        pdf_outline.finish(pdf_path, found, feet)
    except Exception as e:      # the report itself is printed and whole: it goes out without them
        logger.warning("Editorial PDF without its bookmarks", path=str(pdf_path), error=str(e))
    finally:
        feet.unlink(missing_ok=True)


def generate_editorial_pdf(analysis_id: str, db) -> str:
    """Ensures the export HTML bundle exists for this analysis and was built
    from the current template (rebuilding it otherwise, same as the "Download
    HTML" path), then renders its `?view=editorial-print` route to a
    same-named .pdf via Playwright's native page.pdf(). Returns the PDF's
    file path."""
    from app.reporting.html_export_service import generate_html_export, keep_original

    reports_dir = Path(config.reports_dir).resolve()
    html_path = reports_dir / f"{analysis_id}.html"
    if not export_html_is_current(html_path):
        generate_html_export(analysis_id, db)

    pdf_path = reports_dir / f"{analysis_id}.pdf"
    keep_original(pdf_path)
    print_url = html_path.as_uri() + "?view=editorial-print"

    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": _PRINT_WIDTH, "height": 1000})
            page.goto(print_url, wait_until="load")
            # The export bundle embeds all data inline (no network fetches
            # to wait on), but Google Fonts (Fraunces/Inter) load over the
            # network — wait for them so headings don't fall back to the
            # system serif in the render.
            page.evaluate("document.fonts.ready")
            page.wait_for_selector(".er-root", timeout=15000)
            page.emulate_media(media="print")
            # again now that the report is drawn: a font is asked for only when a word first needs it
            page.evaluate("document.fonts.ready")
            # Recharts (the report's price/trend/waterfall/donut/radar/scatter
            # charts, added 2026-09-21) mounts with a ~300-800ms entrance
            # animation and measures its own width via ResizeObserver, which
            # re-fires asynchronously after emulate_media's print-layout
            # reflow — page.pdf() is a single static capture with no second
            # chance, so this settle wait must outlast both before printing,
            # or a chart can be captured mid-animation or at a stale width.
            page.wait_for_timeout(1200)
            _print(page, pdf_path)
        finally:
            browser.close()

    logger.info("Editorial PDF generated", analysis_id=analysis_id, path=str(pdf_path))
    return str(pdf_path)
