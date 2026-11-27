"""Table extraction using pdfplumber preserving row/cell relationships."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List

logger = logging.getLogger("academic_rag.tables")


@dataclass
class ExtractedTable:
    page_number: int
    headers: List[str]
    rows: List[List[str]]
    serialized_text: str


def serialize_table(headers: List[str], rows: List[List[str]], page_number: int) -> str:
    """Serialize table rows as explicit key/value pairs so cell relationships are never lost."""
    clean_headers = [h.strip() if h else f"Column_{i + 1}" for i, h in enumerate(headers)]
    lines = [f"[Table on Page {page_number}]"]
    for row in rows:
        cells = [c.strip().replace("\n", " ") if c else "" for c in row]
        if not any(cells):
            continue
        pairs = []
        for i, val in enumerate(cells):
            col = clean_headers[i] if i < len(clean_headers) else f"Column_{i + 1}"
            if val:
                pairs.append(f"{col}: {val}")
        if pairs:
            lines.append(" | ".join(pairs))
    return "\n".join(lines)


def extract_tables_from_pdf(file_path: Path) -> Dict[int, List[ExtractedTable]]:
    """Extract tables grouped by 1-indexed page number."""
    by_page: Dict[int, List[ExtractedTable]] = {}
    if file_path.suffix.lower() != ".pdf" or not file_path.exists():
        return by_page
    try:
        import pdfplumber

        with pdfplumber.open(str(file_path)) as pdf:
            for page_idx, page in enumerate(pdf.pages, start=1):
                raw_tables = page.extract_tables() or []
                for tbl in raw_tables:
                    if not tbl or len(tbl) < 2:
                        continue
                    headers = [c or "" for c in tbl[0]]
                    rows = [[c or "" for c in r] for r in tbl[1:]]
                    serialized = serialize_table(headers, rows, page_idx)
                    by_page.setdefault(page_idx, []).append(
                        ExtractedTable(
                            page_number=page_idx,
                            headers=headers,
                            rows=rows,
                            serialized_text=serialized,
                        )
                    )
    except Exception as exc:
        logger.warning("Table extraction skipped for %s: %s", file_path.name, exc)
    return by_page
