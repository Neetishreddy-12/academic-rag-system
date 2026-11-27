"""Fixed-size token chunker (with optional overlap) for C1-C4 baseline experiments."""

from __future__ import annotations

from typing import Any, Dict, List

from app.chunking import ChunkItem, build_chunk_item
from app.ingestion.parser import ParsedPage


def chunk_fixed(
    pages: List[ParsedPage],
    doc_meta: Dict[str, Any],
    chunk_size: int = 512,
    chunk_overlap: int = 64,
) -> List[ChunkItem]:
    """Split pages into fixed-size word/token windows with configurable overlap."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    step = max(1, chunk_size - max(0, min(chunk_overlap, chunk_size - 1)))
    chunks: List[ChunkItem] = []
    idx = 1

    for page in pages:
        words = page.text.split()
        if not words:
            continue
        start = 0
        while start < len(words):
            window = words[start : start + chunk_size]
            text = " ".join(window).strip()
            if text:
                chunks.append(
                    build_chunk_item(
                        doc_meta=doc_meta,
                        idx=idx,
                        page_number=page.page_number,
                        section=page.section_hint,
                        text=text,
                        strategy="fixed",
                    )
                )
                idx += 1
            if start + chunk_size >= len(words):
                break
            start += step
    return chunks
