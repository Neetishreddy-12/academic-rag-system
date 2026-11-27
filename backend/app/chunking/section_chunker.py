"""Section-aware & clause-preserving chunker (preferred for regulations & syllabi)."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Tuple

from app.chunking import ChunkItem, approx_token_count, build_chunk_item
from app.chunking.semantic_chunker import _split_large_block
from app.ingestion.parser import ParsedPage

_CLAUSE_HEADING_RE = re.compile(
    r"^(?:(?:Clause|Section|Rule|Article|Unit|Module)\s+[\dA-Za-z.]+[:.\-\s]*.*|"
    r"\d+(?:\.\d+){0,3}\s+[A-Z][^\n]{2,80}|"
    r"[A-Z]{2,5}[- ]?\d{3}\s*[:\-–].*)$"
)


def _split_into_sections(page: ParsedPage) -> List[Tuple[str, str]]:
    sections: List[Tuple[str, str]] = []
    current_heading = page.section_hint or "General"
    current_lines: List[str] = []

    for line in page.text.splitlines():
        stripped = line.strip()
        if stripped and _CLAUSE_HEADING_RE.match(stripped) and not stripped.endswith("."):
            if current_lines:
                body = "\n".join(current_lines).strip()
                if body:
                    sections.append((current_heading, body))
                current_lines = []
            current_heading = stripped[:120]
        current_lines.append(line)

    if current_lines:
        body = "\n".join(current_lines).strip()
        if body:
            sections.append((current_heading, body))
    return sections


def chunk_section_aware(
    pages: List[ParsedPage],
    doc_meta: Dict[str, Any],
    chunk_size: int = 512,
    chunk_overlap: int = 64,
) -> List[ChunkItem]:
    """Chunk documents along logical regulation/syllabus clauses without merging unrelated sections."""
    chunks: List[ChunkItem] = []
    idx = 1

    for page in pages:
        sec_blocks = _split_into_sections(page)
        for heading, body in sec_blocks:
            if approx_token_count(body) <= chunk_size:
                chunks.append(
                    build_chunk_item(
                        doc_meta=doc_meta,
                        idx=idx,
                        page_number=page.page_number,
                        section=heading,
                        text=body,
                        strategy="section_aware",
                    )
                )
                idx += 1
            else:
                for sub in _split_large_block(body, chunk_size, chunk_overlap):
                    chunks.append(
                        build_chunk_item(
                            doc_meta=doc_meta,
                            idx=idx,
                            page_number=page.page_number,
                            section=heading,
                            text=sub,
                            strategy="section_aware",
                        )
                    )
                    idx += 1
    return chunks
