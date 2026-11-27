"""Confidence scoring and mandatory decision rules (Section 15.3)."""

from __future__ import annotations

from typing import List, Literal

from app.config import settings
from app.database.vector_store import RetrievedChunk

Decision = Literal["REFUSE", "CLARIFICATION_REQUIRED", "GENERATE_ANSWER"]


def decide_response(
    relevant_evidence: bool,
    applicable_document: bool,
    conflicting_sources: bool,
    citation_valid: bool,
) -> Decision:
    """Exact decision logic mandated in Agent Context Document Section 15.3."""
    if not relevant_evidence:
        return "REFUSE"
    if not applicable_document:
        return "CLARIFICATION_REQUIRED"
    if conflicting_sources:
        return "REFUSE"
    if not citation_valid:
        return "REFUSE"
    return "GENERATE_ANSWER"


def compute_confidence_score(chunks: List[RetrievedChunk], citation_valid: bool, has_conflict: bool) -> float:
    """Compute composite confidence from retrieval relevance, reranker strength, rank gap, and citation validity."""
    if not chunks:
        return 0.0
    top_rel = max(chunks[0].score, chunks[0].reranker_score or 0.0)
    rerank = chunks[0].reranker_score if chunks[0].reranker_score is not None else top_rel
    second = max(chunks[1].score, chunks[1].reranker_score or 0.0) if len(chunks) > 1 else 0.0
    gap = max(0.0, top_rel - second)
    citation_bonus = 0.15 if citation_valid else -0.40
    conflict_penalty = 0.35 if has_conflict else 0.0
    raw = 0.50 * top_rel + 0.30 * rerank + 0.10 * min(1.0, gap * 2.0) + citation_bonus - conflict_penalty
    return round(max(0.0, min(1.0, raw)), 4)


def passes_confidence_threshold(score: float) -> bool:
    return score >= settings.min_confidence_threshold
