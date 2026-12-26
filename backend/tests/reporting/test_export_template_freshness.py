"""The PDF and HTML exports must come from the current frontend bundle.

TANLA's 6 Dec PDF was printed from a template built on 15 Nov, so the peer list, the payable-days source and the
net-debt labels the live UI showed were missing from it. Two caches kept it stale: the export HTML was rebuilt only
when missing, and the PDF only when `report_path` was missing."""
from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

import app.reporting.editorial_pdf_service as eps
import app.reporting.html_export_service as hes

_FRONTEND_SRC = Path(__file__).resolve().parents[3] / "frontend" / "src"


def _touch(path: Path, mtime: float) -> Path:
    path.write_text("x", encoding="utf-8")
    os.utime(path, (mtime, mtime))
    return path


@pytest.fixture
def template(tmp_path, monkeypatch):
    t = _touch(tmp_path / "template.html", 2_000)
    monkeypatch.setattr(hes, "_TEMPLATE_PATH", t)
    monkeypatch.setattr(hes.config, "report_layout", "current")     # these are about the template above, whichever layout this machine runs
    return t


def test_html_older_than_template_is_stale(tmp_path, template):
    assert not eps.export_html_is_current(_touch(tmp_path / "a.html", 1_000))


def test_html_newer_than_template_is_current(tmp_path, template):
    assert eps.export_html_is_current(_touch(tmp_path / "a.html", 3_000))


def test_missing_html_is_stale(tmp_path, template):
    assert not eps.export_html_is_current(tmp_path / "missing.html")


def test_pdf_must_be_newer_than_template_and_html(tmp_path, template):
    html = _touch(tmp_path / "a.html", 3_000)
    assert eps.editorial_pdf_is_current(_touch(tmp_path / "a.pdf", 4_000), html)
    assert not eps.editorial_pdf_is_current(_touch(tmp_path / "b.pdf", 2_500), html)   # older than the HTML
    assert not eps.editorial_pdf_is_current(_touch(tmp_path / "c.pdf", 1_500), html)   # older than the template
    assert not eps.editorial_pdf_is_current(tmp_path / "missing.pdf", html)


def _fake_playwright(calls: list):
    class _Page:
        def goto(self, *a, **k): pass
        def evaluate(self, *a, **k): pass
        def wait_for_selector(self, *a, **k): pass
        def emulate_media(self, *a, **k): pass
        def wait_for_timeout(self, *a, **k): pass
        def pdf(self, path, margin=None, prefer_css_page_size=False, print_background=False, **k):
            assert margin is None and prefer_css_page_size and print_background      # the page is the report's own (test below)
            calls.append(("pdf", path)); Path(path).write_text("pdf", encoding="utf-8")

    class _Browser:
        def new_page(self, viewport=None):
            assert viewport and 785 <= viewport["width"] <= 795      # laid out at A4's full width, or the charts shrink the text
            return _Page()
        def close(self): pass

    class _P:
        chromium = type("C", (), {"launch": staticmethod(lambda: _Browser())})()
        def __enter__(self): return self
        def __exit__(self, *a): return False

    return lambda: _P()


@pytest.mark.parametrize("html_mtime, rebuilt", [(1_000, True), (3_000, False)])
def test_generate_pdf_rebuilds_html_only_when_template_is_newer(tmp_path, template, monkeypatch, html_mtime, rebuilt):
    calls: list = []
    _touch(tmp_path / "FA-1.html", html_mtime)
    monkeypatch.setattr(eps.config, "reports_dir", str(tmp_path))
    monkeypatch.setattr(eps, "sync_playwright", _fake_playwright(calls))
    monkeypatch.setattr(hes, "generate_html_export", lambda aid, db: calls.append(("html", aid)))
    path = eps.generate_editorial_pdf("FA-1", db=None)
    assert (("html", "FA-1") in calls) is rebuilt
    assert path == str(tmp_path / "FA-1.pdf") and ("pdf", path) in calls


@pytest.mark.skipif(not _FRONTEND_SRC.is_dir(), reason="frontend/ not present")
def test_the_report_sets_its_own_page():
    """No side margin (a rule at the page's edge was cut, 26 Dec 2026), room for the running header and the foot, and the page number."""
    css = (_FRONTEND_SRC / "pages/full-analysis/report/styles.ts").read_text(encoding="utf-8")
    page = css[css.index("pageFurniture"):]
    assert re.search(r"@page\s*\{[^}]*size:\s*A4[^}]*margin:\s*\d+mm 0 \d+mm", page), "@page must set A4 with no side margin"
    assert "counter(page)" in page and "counter(pages)" in page


@pytest.mark.skipif(not _FRONTEND_SRC.is_dir(), reason="frontend/ not present")
def test_export_template_is_not_older_than_frontend_source():
    newest = max(p.stat().st_mtime for p in _FRONTEND_SRC.rglob("*") if p.is_file())
    template = hes._TEMPLATE_PATH
    assert template.exists(), "export template missing: run `npm run build:export` in frontend/"
    assert template.stat().st_mtime >= newest, (
        "frontend/src changed after the export template was built, so PDFs and HTML exports would show old "
        "components: run `npm run build:export` in frontend/ (HOW_TO_RUN.md)")


def test_each_layout_has_its_own_template_and_a_cached_file_of_the_other_is_drawn_again(tmp_path, template, monkeypatch):
    from app.config import config
    html = tmp_path / "a.html"
    html.write_text("page" + hes._MARK.format("current"), encoding="utf-8")
    assert eps.export_html_is_current(html)
    monkeypatch.setattr(config, "report_layout", "previous")
    assert hes.template_path() == hes._PREVIOUS_PATH and not eps.export_html_is_current(html)
    assert hes._ANALYSIS_TOKEN in hes.read_template() and hes._BUNDLE_TOKEN in hes.read_template()      # the way back is there and whole
    html.write_text("page" + hes._MARK.format("previous"), encoding="utf-8")
    monkeypatch.setattr(config, "report_layout", "current")
    assert not eps.export_html_is_current(html)


def test_the_redesigned_layout_is_the_default():
    from app.config import Settings
    assert Settings.model_fields["report_layout"].default == "current"
    assert "er-few" in hes._TEMPLATE_PATH.read_text(encoding="utf-8")


def test_the_first_file_of_a_report_is_kept_and_never_written_over(tmp_path):
    f = tmp_path / "FA-1.pdf"
    hes.keep_original(f)
    assert not (tmp_path / "originals").exists()
    f.write_text("first")
    hes.keep_original(f)
    f.write_text("second")
    hes.keep_original(f)
    assert (tmp_path / "originals" / "FA-1.pdf").read_text() == "first"
    assert len((tmp_path / "originals" / "SHA256SUMS").read_text().splitlines()) == 1
