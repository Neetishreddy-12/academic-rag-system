"""Selective OCR fallback using Tesseract for scanned PDF pages."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger("academic_rag.ocr")


def ocr_pdf_page(file_path: Path, page_number: int, dpi: int = 200) -> Optional[str]:
    """Render a single PDF page via PyMuPDF and extract text with Tesseract OCR."""
    try:
        import fitz
        import pytesseract
        from PIL import Image
        import io

        with fitz.open(str(file_path)) as doc:
            if page_number < 1 or page_number > len(doc):
                return None
            page = doc[page_number - 1]
            pix = page.get_pixmap(dpi=dpi)
            img = Image.open(io.BytesIO(pix.tobytes("png")))
            return pytesseract.image_to_string(img) or ""
    except Exception as exc:
        logger.warning("Selective OCR skipped on page %s (%s): %s", page_number, file_path.name, exc)
        return None
