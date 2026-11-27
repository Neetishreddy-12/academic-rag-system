"""Sparse lexical BM25 retrieval for exact course codes, clause numbers, and years."""

from __future__ import annotations

import re
from typing import List, Optional
from rank_bm25 import BM25Okapi
from sqlalchemy.orm import Session

from app.database.vector_store import RetrievedChunk, vector_store

_WORD_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def tokenize_for_bm25(text: str) -> List[str]:
    """Tokenize preserving course codes like CSE-301 and clause identifiers."""
    tokens = _WORD_RE.findall(text.lower())
    expanded: List[str] = []
    for tok in tokens:
        expanded.append(tok)
        if "-" in tok:
            expanded.extend(part for part in tok.split("-") if part)
    return expanded


def bm25_retrieve(
    db: Session,
    query: str,
    programme: Optional[str] = None,
    academic_year: Optional[str] = None,
    category: Optional[str] = None,
    top_k: int = 10,
) -> List[RetrievedChunk]:
    """Run BM25 lexical search over Approved chunks matching metadata filters."""
    rows = vector_store.fetch_approved_chunks(db, programme=programme, academic_year=academic_year, category=category)
    if not rows:
        return []

    corpus_tokens = [tokenize_for_bm25(f"{chunk.section} {chunk.content}") for chunk, _ in rows]
    query_tokens = tokenize_for_bm25(query)
    if not query_tokens:
        return []

    bm25 = BM25Okapi(corpus_tokens)
    raw_scores = bm25.get_scores(query_tokens)

    results: List[RetrievedChunk] = []
    for (chunk, doc), raw in zip(rows, raw_scores):
        if raw <= 0.0:
            continue
        # Saturating normalization prevents a single weak keyword match from inflating to 1.0
        norm = float(raw / (raw + 2.0))
        results.append(
            RetrievedChunk(
                chunk_id=chunk.chunk_id,
                document_id=doc.document_id,
                document_title=doc.title,
                category=doc.category,
                programme=doc.programme,
                academic_year=doc.academic_year,
                version=doc.version,
                source_url=doc.source_url,
                effective_from=doc.effective_from.isoformat() if doc.effective_from else None,
                effective_to=doc.effective_to.isoformat() if doc.effective_to else None,
                page_number=chunk.page_start,
                section=chunk.section,
                parent_chunk_id=chunk.parent_chunk_id,
                content=chunk.content,
                score=norm,
                retrieval_method="bm25",
            )
        )
    results.sort(key=lambda r: r.score, reverse=True)
    return results[:top_k]
