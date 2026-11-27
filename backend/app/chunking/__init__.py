"""Chunking strategies and metadata builder."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class ChunkItem:
    chunk_id: str
    document_id: str
    document_title: str
    category: str
    programme: str
    academic_year: str
    version: str
    page_number: int
    section: str
    approval_status: str
    text: str
    token_count: int
    parent_chunk_id: Optional[str] = None
    chunk_strategy: str = "section_aware"
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_metadata(self) -> Dict[str, Any]:
        return {
            "chunk_id": self.chunk_id,
            "document_id": self.document_id,
            "document_title": self.document_title,
            "category": self.category,
            "programme": self.programme,
            "academic_year": self.academic_year,
            "version": self.version,
            "page_number": self.page_number,
            "section": self.section,
            "approval_status": self.approval_status.lower(),
            "parent_chunk_id": self.parent_chunk_id,
            "text": self.text,
        }


def approx_token_count(text: str) -> int:
    """Fast whitespace-based token approximation."""
    return len(text.split())


def build_chunk_item(
    doc_meta: Dict[str, Any],
    idx: int,
    page_number: int,
    section: str,
    text: str,
    strategy: str,
    parent_chunk_id: Optional[str] = None,
) -> ChunkItem:
    chunk_id = f"{doc_meta['document_id']}_c{idx:04d}"
    item = ChunkItem(
        chunk_id=chunk_id,
        document_id=doc_meta["document_id"],
        document_title=doc_meta["title"],
        category=doc_meta["category"],
        programme=doc_meta["programme"],
        academic_year=doc_meta["academic_year"],
        version=doc_meta["version"],
        page_number=page_number,
        section=section or "General",
        approval_status=doc_meta.get("approval_status", "Pending"),
        text=text.strip(),
        token_count=approx_token_count(text),
        parent_chunk_id=parent_chunk_id,
        chunk_strategy=strategy,
    )
    item.metadata = item.to_metadata()
    return item
