"""Query classification, query rewriting, multi-query decomposition, and R1-R5 retrieval pipeline."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Optional
from sqlalchemy.orm import Session

from app.config import settings
from app.database.models import ChunkRecord, DocumentRecord
from app.database.vector_store import RetrievedChunk
from app.retrieval.bm25_search import bm25_retrieve
from app.retrieval.dense_search import dense_retrieve
from app.retrieval.fusion import linear_hybrid_fusion, reciprocal_rank_fusion
from app.retrieval.reranker import reranker_service

CATEGORY_KEYWORDS: Dict[str, tuple[str, ...]] = {
    "Attendance": ("attendance", "absent", "condonation", "duty leave", "medical leave", "detained", "shortage"),
    "Examination Rules": ("exam", "examination", "reappear", "backlog", "cgpa", "sgpa", "grade", "grading", "passing", "internal"),
    "Syllabus": ("syllabus", "unit", "topic", "module", "lab", "learning outcome", "textbook"),
    "Course Structures": ("credit", "credits", "prerequisite", "elective", "core", "semester subjects", "curriculum", "course code"),
    "Academic Calendar": ("calendar", "holiday", "deadline", "registration", "semester start", "exam schedule", "date"),
    "Academic Regulations": ("regulation", "ordinance", "promotion", "eligibility", "cohort", "probation", "degree"),
}

_REWRITE_EXPANSIONS: Dict[str, str] = {
    "give my exam": "examination eligibility conditions",
    "sit in exam": "examination eligibility conditions",
    "low attendance": "minimum attendance percentage requirement and condonation",
    "fail": "reappear examination and passing criteria",
    "back": "reappear backlog examination rules",
    "cgpa": "grading system CGPA calculation rules",
}


@dataclass
class ProcessedQuery:
    original: str
    rewritten: str
    sub_queries: List[str]
    inferred_category: Optional[str]


def classify_query(question: str, explicit_category: Optional[str] = None) -> Optional[str]:
    """Classify student query into one of the 6 academic categories."""
    if explicit_category:
        return explicit_category
    lower = question.lower()
    best_cat: Optional[str] = None
    best_hits = 0
    for cat, words in CATEGORY_KEYWORDS.items():
        hits = sum(1 for w in words if w in lower)
        if hits > best_hits:
            best_hits = hits
            best_cat = cat
    return best_cat


def rewrite_query_for_retrieval(question: str) -> str:
    """Expand informal phrasing for retrieval ONLY without introducing policy assumptions."""
    rewritten = question.strip()
    lower = rewritten.lower()
    additions: List[str] = []
    for informal, formal in _REWRITE_EXPANSIONS.items():
        if informal in lower:
            additions.append(formal)
    if additions:
        return f"{rewritten} ({'; '.join(additions)})"
    return rewritten


def decompose_multi_query(question: str) -> List[str]:
    """Split multi-part questions joined by 'and' / '?' into sub-queries."""
    parts = [p.strip() for p in re.split(r"\?\s+|\s+and\s+(?=(?:what|how|when|can|is|are))", question, flags=re.IGNORECASE) if p.strip()]
    if len(parts) <= 1:
        return [question]
    return [question] + parts[:3]


def _resolve_parent_chunks(db: Session, results: List[RetrievedChunk]) -> List[RetrievedChunk]:
    """If parent-child chunking was used, lift child hits to their parent context while keeping best score."""
    seen_ids: set[str] = set()
    resolved: List[RetrievedChunk] = []
    for item in results:
        if item.parent_chunk_id:
            parent = db.get(ChunkRecord, item.parent_chunk_id)
            doc = db.get(DocumentRecord, item.document_id) if parent else None
            if parent and doc:
                if parent.chunk_id in seen_ids:
                    continue
                seen_ids.add(parent.chunk_id)
                resolved.append(
                    RetrievedChunk(
                        chunk_id=parent.chunk_id,
                        document_id=doc.document_id,
                        document_title=doc.title,
                        category=doc.category,
                        programme=doc.programme,
                        academic_year=doc.academic_year,
                        version=doc.version,
                        source_url=doc.source_url,
                        effective_from=doc.effective_from.isoformat() if doc.effective_from else None,
                        effective_to=doc.effective_to.isoformat() if doc.effective_to else None,
                        page_number=parent.page_start,
                        section=parent.section,
                        parent_chunk_id=None,
                        content=parent.content,
                        score=item.score,
                        retrieval_method=item.retrieval_method,
                        reranker_score=item.reranker_score,
                    )
                )
                continue
        if item.chunk_id not in seen_ids:
            seen_ids.add(item.chunk_id)
            resolved.append(item)
    return resolved


def retrieve_evidence(
    db: Session,
    question: str,
    programme: Optional[str] = None,
    academic_year: Optional[str] = None,
    category: Optional[str] = None,
    retrieval_config: str = "R5",
    top_k: int = 5,
    embedding_model: Optional[str] = None,
) -> tuple[ProcessedQuery, List[RetrievedChunk]]:
    """Execute configurable R1-R5 retrieval over Approved documents."""
    inferred_cat = classify_query(question, explicit_category=category)
    rewritten = rewrite_query_for_retrieval(question)
    sub_queries = decompose_multi_query(rewritten)
    processed = ProcessedQuery(
        original=question,
        rewritten=rewritten,
        sub_queries=sub_queries,
        inferred_category=inferred_cat,
    )

    cfg = (retrieval_config or "R5").upper()
    candidate_k = max(top_k * 4, 20)

    # First search with category filter if explicit; if empty, relax category filter (still keeping programme/year/Approved)
    dense_lists: List[List[RetrievedChunk]] = []
    bm25_lists: List[List[RetrievedChunk]] = []

    for sub_q in sub_queries:
        if cfg in ("R2", "R3", "R4", "R5"):
            dense_lists.append(
                dense_retrieve(
                    db,
                    sub_q,
                    programme=programme,
                    academic_year=academic_year,
                    category=category,
                    top_k=candidate_k,
                    embedding_model=embedding_model,
                )
            )
        if cfg in ("R1", "R3", "R4", "R5"):
            bm25_lists.append(
                bm25_retrieve(
                    db,
                    sub_q,
                    programme=programme,
                    academic_year=academic_year,
                    category=category,
                    top_k=candidate_k,
                )
            )

    if cfg == "R1":
        candidates = reciprocal_rank_fusion(bm25_lists, k=settings.rrf_k, top_k=top_k) if len(bm25_lists) > 1 else (bm25_lists[0][:top_k] if bm25_lists else [])
    elif cfg == "R2":
        candidates = reciprocal_rank_fusion(dense_lists, k=settings.rrf_k, top_k=top_k) if len(dense_lists) > 1 else (dense_lists[0][:top_k] if dense_lists else [])
    elif cfg == "R3":
        d_flat = dense_lists[0] if dense_lists else []
        b_flat = bm25_lists[0] if bm25_lists else []
        candidates = linear_hybrid_fusion(d_flat, b_flat, top_k=top_k)
    elif cfg == "R4":
        candidates = reciprocal_rank_fusion(dense_lists + bm25_lists, k=settings.rrf_k, top_k=top_k)
    else:  # R5: Hybrid + RRF + CrossEncoder reranking
        fused = reciprocal_rank_fusion(dense_lists + bm25_lists, k=settings.rrf_k, top_k=candidate_k)
        candidates = reranker_service.rerank(question, fused, top_k=top_k)

    resolved = _resolve_parent_chunks(db, candidates)
    return processed, resolved[:top_k]
