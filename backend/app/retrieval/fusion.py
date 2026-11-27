"""Reciprocal Rank Fusion (RRF) and linear score fusion utilities."""

from __future__ import annotations

from typing import Dict, List

from app.database.vector_store import RetrievedChunk


def reciprocal_rank_fusion(
    ranked_lists: List[List[RetrievedChunk]],
    k: int = 60,
    top_k: int = 20,
) -> List[RetrievedChunk]:
    """Combine multiple ranked lists via RRF(d) = sum_{r} 1 / (k + rank_r(d))."""
    scores: Dict[str, float] = {}
    items: Dict[str, RetrievedChunk] = {}

    for r_list in ranked_lists:
        for rank, item in enumerate(r_list, start=1):
            scores[item.chunk_id] = scores.get(item.chunk_id, 0.0) + 1.0 / (k + rank)
            if item.chunk_id not in items:
                items[item.chunk_id] = item

    # Normalize RRF score to [0, 1] relative to theoretical max (num_lists / (k + 1))
    max_possible = max(1e-9, len(ranked_lists) / (k + 1.0))
    fused: List[RetrievedChunk] = []
    for cid, raw_rrf in sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:top_k]:
        chunk = items[cid]
        fused.append(
            RetrievedChunk(
                chunk_id=chunk.chunk_id,
                document_id=chunk.document_id,
                document_title=chunk.document_title,
                category=chunk.category,
                programme=chunk.programme,
                academic_year=chunk.academic_year,
                version=chunk.version,
                source_url=chunk.source_url,
                effective_from=chunk.effective_from,
                effective_to=chunk.effective_to,
                page_number=chunk.page_number,
                section=chunk.section,
                parent_chunk_id=chunk.parent_chunk_id,
                content=chunk.content,
                score=min(1.0, raw_rrf / max_possible),
                retrieval_method="hybrid_rrf",
            )
        )
    return fused


def linear_hybrid_fusion(
    dense_list: List[RetrievedChunk],
    bm25_list: List[RetrievedChunk],
    dense_weight: float = 0.6,
    bm25_weight: float = 0.4,
    top_k: int = 20,
) -> List[RetrievedChunk]:
    """Weighted linear blend of normalized dense and BM25 scores (R3 baseline)."""
    scores: Dict[str, float] = {}
    items: Dict[str, RetrievedChunk] = {}
    for item in dense_list:
        scores[item.chunk_id] = scores.get(item.chunk_id, 0.0) + dense_weight * item.score
        items[item.chunk_id] = item
    for item in bm25_list:
        scores[item.chunk_id] = scores.get(item.chunk_id, 0.0) + bm25_weight * item.score
        items.setdefault(item.chunk_id, item)

    fused: List[RetrievedChunk] = []
    for cid, sc in sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:top_k]:
        chunk = items[cid]
        fused.append(
            RetrievedChunk(
                chunk_id=chunk.chunk_id,
                document_id=chunk.document_id,
                document_title=chunk.document_title,
                category=chunk.category,
                programme=chunk.programme,
                academic_year=chunk.academic_year,
                version=chunk.version,
                source_url=chunk.source_url,
                effective_from=chunk.effective_from,
                effective_to=chunk.effective_to,
                page_number=chunk.page_number,
                section=chunk.section,
                parent_chunk_id=chunk.parent_chunk_id,
                content=chunk.content,
                score=min(1.0, sc),
                retrieval_method="hybrid",
            )
        )
    return fused
