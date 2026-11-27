"""Primary PDF text and page extraction using PyMuPDF (fitz)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import List


@dataclass
class RawPage:
    page_number: int
    text: str
    needs_ocr: bool = False


def load_pdf_pages(file_path: Path, min_chars_for_text: int = 40) -> List[RawPage]:
    """Extract per-page text via PyMuPDF and flag pages with little/no text for selective OCR."""
    if not file_path.exists():
        raise FileNotFoundError(f"PDF not found: {file_path}")

    suffix = file_path.suffix.lower()
    if suffix == ".txt":
        content = file_path.read_text(encoding="utf-8", errors="ignore")
        return [RawPage(page_number=1, text=content, needs_ocr=False)]

    import fitz  # PyMuPDF

    pages: List[RawPage] = []
    with fitz.open(str(file_path)) as doc:
        for idx, page in enumerate(doc, start=1):
            text = page.get_text("text") or ""
            needs_ocr = len(text.strip()) < min_chars_for_text
            pages.append(RawPage(page_number=idx, text=text, needs_ocr=needs_ocr))
    return pages
