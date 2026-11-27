"""Query and feedback schemas."""

from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=1)
    programme: Optional[str] = None
    academic_year: Optional[str] = None
    category: Optional[str] = None
    retrieval_config: str = Field(default="R5")  # R1..R5
    top_k: int = Field(default=5, ge=1, le=20)
    use_reranker: Optional[bool] = None


class FeedbackRequest(BaseModel):
    answer_id: str
    rating: Literal["helpful", "not_helpful"]
    issue_type: Optional[str] = None
    comment: Optional[str] = None


class EvaluationRunRequest(BaseModel):
    experiment_name: Optional[str] = None
    chunk_strategy: str = "section_aware"
    chunk_size: int = 512
    chunk_overlap: int = 64
    embedding_model: str = "all-MiniLM-L6-v2"
    retrieval_config: str = "R5"
    top_k: int = 5
    max_questions: Optional[int] = None
