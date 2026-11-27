"""Parent-child hierarchical chunker (fine children for retrieval, parent section for LLM context)."""

from __future__ import annotations

from typing import Any, Dict, List

from app.chunking import ChunkItem, build_chunk_item
from app.chunking.fixed_chunker import chunk_fixed
from app.chunking.section_chunker import chunk_section_aware
from app.ingestion.parser import ParsedPage


def chunk_parent_child(
    pages: List[ParsedPage],
    doc_meta: Dict[str, Any],
    parent_size: int = 768,
    child_size: int = 256,
    child_overlap: int = 32,
) -> List[ChunkItem]:
    """Produce parent section chunks and child search chunks linked via parent_chunk_id."""
    parents = chunk_section_aware(pages, doc_meta, chunk_size=parent_size, chunk_overlap=64)
    all_chunks: List[ChunkItem] = []
    child_idx = len(parents) + 1

    for parent in parents:
        parent.chunk_strategy = "parent_child"
        all_chunks.append(parent)
        pseudo_page = ParsedPage(
            page_number=parent.page_number,
            text=parent.text,
            section_hint=parent.section,
        )
        children = chunk_fixed([pseudo_page], doc_meta, chunk_size=child_size, chunk_overlap=child_overlap)
        for ch in children:
            item = build_chunk_item(
                doc_meta=doc_meta,
                idx=child_idx,
                page_number=ch.page_number,
                section=parent.section,
                text=ch.text,
                strategy="parent_child",
                parent_chunk_id=parent.chunk_id,
            )
            all_chunks.append(item)
            child_idx += 1
    return all_chunks


def run_chunker(
    strategy: str,
    pages: List[ParsedPage],
    doc_meta: Dict[str, Any],
    chunk_size: int = 512,
    chunk_overlap: int = 64,
) -> List[ChunkItem]:
    """Dispatch chunking strategy uniformly."""
    norm = (strategy or "section_aware").lower()
    if norm == "fixed":
        return chunk_fixed(pages, doc_meta, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    if norm in ("semantic", "recursive"):
        return chunk_semantic(pages, doc_meta, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    if norm == "parent_child":
        return chunk_parent_child(
            pages,
            doc_meta,
            parent_size=max(chunk_size, 512),
            child_size=min(chunk_size, 256),
            child_overlap=min(chunk_overlap, 64),
        )
    return chunk_section_aware(pages, doc_meta, chunk_size=chunk_size, chunk_overlap=chunk_overlap)


from app.chunking.semantic_chunker import chunk_semantic  # noqa: E402
