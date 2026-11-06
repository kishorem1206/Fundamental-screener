"""The filing's printed text, one page at a time: what every extracted value is checked against."""
from __future__ import annotations

import io
from dataclasses import dataclass

import pdfplumber

from app.ingestion.pdfium_lock import PDFIUM_LOCK

MIN_DECK_CHARS = 1500


@dataclass
class Page:
    number: int
    plain: str


def read_pages(pdf: bytes) -> list[Page]:
    with PDFIUM_LOCK, pdfplumber.open(io.BytesIO(pdf)) as doc:
        return [Page(i, " ".join((page.extract_text() or "").split())) for i, page in enumerate(doc.pages, 1)]
