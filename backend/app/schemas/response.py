"""Answer, citation, source passage, and evaluation response schemas."""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class CitationOut(BaseModel):
    document: str
    document_id: str
    page: int
    section: str
    chunk_id: str
    source_url: Optional[str] = None
    version: Optional[str] = None
    effective_from: Optional[str] = None
    effective_to: Optional[str] = None
    excerpt: Optional[str] = None
    validation_status: Literal["valid", "invalid", "unverified"] = "valid"


class ConflictDetail(BaseModel):
    topic: str
    summary: str
    sources: List[Dict[str, Any]] = Field(default_factory=list)


class QueryResponse(BaseModel):
    query_id: Optional[str] = None
    answer_id: Optional[str] = None
    status: Literal["answered", "refused", "clarification_required", "partial"]
    answer: Optional[str] = None
    citations: List[CitationOut] = Field(default_factory=list)
    refusal_reason: Optional[str] = None
    confidence_score: float = 0.0
    category: Optional[str] = None
    rewritten_query: Optional[str] = None
    conflict_detected: bool = False
    conflicts: List[ConflictDetail] = Field(default_factory=list)
    latency_ms: int = 0
    model_version: str = "extractive"


class SourcePassageOut(BaseModel):
    chunk_id: str
    document_id: str
    document_title: str
    page_number: int
    section: str
    programme: str
    academic_year: str
    version: str
    source_url: str
    effective_from: Optional[str] = None
    effective_to: Optional[str] = None
    content: str
    retrieval_method: str
    retrieval_score: float
    reranker_score: Optional[float] = None
    rank: int


class EvaluationSummaryOut(BaseModel):
    evaluation_id: str
    config: Dict[str, Any]
    metrics: Dict[str, Any]
    dataset_version: str = "v1.0"
    created_at: Optional[str] = None
