"""Unified document parser orchestrating PyMuPDF, selective OCR, cleaning, and table extraction."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import List

from app.ingestion.cleaner import clean_page_text, detect_repeated_headers_footers
from app.ingestion.ocr import ocr_pdf_page
from app.ingestion.pdf_loader import load_pdf_pages
from app.ingestion.table_extractor import extract_tables_from_pdf

_SECTION_HEADING_RE = re.compile(
    r"^(?:(?:\d+(?:\.\d+)*|[A-Z]{1,4}\s*\d+)\s+[-–:.]?\s+)?[A-Z][A-Za-z0-9\s,&/()-]{3,80}$"
)


@dataclass
class ParsedPage:
    page_number: int
    text: str
    section_hint: str
    used_ocr: bool = False
    tables_count: int = 0


@dataclass
class ParsedDocument:
    pages: List[ParsedPage] = field(default_factory=list)
    ocr_pages: int = 0
    tables_extracted: int = 0


def infer_section_heading(text: str, fallback: str = "General") -> str:
    """Detect the primary section heading on a page without inventing titles."""
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or len(stripped) < 4 or len(stripped) > 90:
            continue
        lower = stripped.lower()
        if any(
            kw in lower
            for kw in (
                "section",
                "clause",
                "rule",
                "attendance",
                "examination",
                "grading",
                "syllabus",
                "unit",
                "credit",
                "calendar",
                "eligibility",
                "reappear",
                "promotion",
            )
        ) and not stripped.endswith("."):
            return stripped
        if _SECTION_HEADING_RE.match(stripped) and stripped.isupper():
            return stripped.title()
    return fallback


def parse_document(file_path: Path, force_ocr: bool = False) -> ParsedDocument:
    """Parse a PDF (or text file) into cleaned pages with selective OCR and table preservation."""
    raw_pages = load_pdf_pages(file_path)
    tables_by_page = extract_tables_from_pdf(file_path)

    ocr_count = 0
    raw_texts: List[str] = []
    used_ocr_flags: List[bool] = []

    for rp in raw_pages:
        text = rp.text
        used_ocr = False
        if (rp.needs_ocr or force_ocr) and file_path.suffix.lower() == ".pdf":
            ocr_text = ocr_pdf_page(file_path, rp.page_number)
            if ocr_text and len(ocr_text.strip()) > len(text.strip()):
                text = ocr_text
                used_ocr = True
                ocr_count += 1
        raw_texts.append(text)
        used_ocr_flags.append(used_ocr)

    repeated = detect_repeated_headers_footers(raw_texts)
    parsed_pages: List[ParsedPage] = []
    total_tables = 0
    current_section = "General"

    for rp, raw_txt, used_ocr in zip(raw_pages, raw_texts, used_ocr_flags):
        cleaned = clean_page_text(raw_txt, repeated_lines=repeated)
        page_tables = tables_by_page.get(rp.page_number, [])
        if page_tables:
            total_tables += len(page_tables)
            table_block = "\n\n".join(t.serialized_text for t in page_tables)
            cleaned = f"{cleaned}\n\n{table_block}".strip() if cleaned else table_block
        current_section = infer_section_heading(cleaned, fallback=current_section)
        parsed_pages.append(
            ParsedPage(
                page_number=rp.page_number,
                text=cleaned,
                section_hint=current_section,
                used_ocr=used_ocr,
                tables_count=len(page_tables),
            )
        )

    return ParsedDocument(pages=parsed_pages, ocr_pages=ocr_count, tables_extracted=total_tables)
