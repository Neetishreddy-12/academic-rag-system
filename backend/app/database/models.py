"""SQLAlchemy ORM models matching Section 16 & SRS Section 7."""

from __future__ import annotations

from datetime import date, datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, relationship


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    """Declarative base for relational models."""


class DocumentRecord(Base):
    __tablename__ = "documents"

    document_id = Column(String(64), primary_key=True)
    title = Column(String(255), nullable=False)
    university = Column(String(255), nullable=False, default="Lovely Professional University")
    category = Column(String(100), nullable=False, index=True)
    programme = Column(String(120), nullable=False, index=True)
    academic_year = Column(String(32), nullable=False, index=True)
    version = Column(String(32), nullable=False, default="1.0")
    source_url = Column(Text, nullable=False)
    effective_from = Column(Date, nullable=True)
    effective_to = Column(Date, nullable=True)
    approval_status = Column(String(32), nullable=False, default="Pending", index=True)
    file_hash = Column(String(128), nullable=False, unique=True)
    storage_path = Column(Text, nullable=True)
    file_format = Column(String(16), nullable=False, default="pdf")
    ingestion_status = Column(String(32), nullable=False, default="uploaded")
    ingestion_error = Column(Text, nullable=True)
    chunk_count = Column(Integer, nullable=False, default=0)
    uploaded_by = Column(String(120), nullable=True)
    approved_by = Column(String(120), nullable=True)
    approved_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    chunks = relationship("ChunkRecord", back_populates="document", cascade="all, delete-orphan")


class ChunkRecord(Base):
    __tablename__ = "chunks"

    chunk_id = Column(String(64), primary_key=True)
    document_id = Column(String(64), ForeignKey("documents.document_id", ondelete="CASCADE"), nullable=False, index=True)
    content = Column(Text, nullable=False)
    page_start = Column(Integer, nullable=False, default=1)
    page_end = Column(Integer, nullable=False, default=1)
    section = Column(String(255), nullable=False, default="General")
    parent_chunk_id = Column(String(64), nullable=True, index=True)
    token_count = Column(Integer, nullable=False, default=0)
    chunk_strategy = Column(String(64), nullable=False, default="section_aware")
    embedding_model = Column(String(128), nullable=False, default="all-MiniLM-L6-v2")
    embedding_json = Column(JSON, nullable=True)
    metadata_json = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    document = relationship("DocumentRecord", back_populates="chunks")


class QueryRecord(Base):
    __tablename__ = "queries"

    query_id = Column(String(64), primary_key=True)
    question = Column(Text, nullable=False)
    rewritten_question = Column(Text, nullable=True)
    category = Column(String(100), nullable=True)
    programme = Column(String(120), nullable=True)
    academic_year = Column(String(32), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class RetrievalResultRecord(Base):
    __tablename__ = "retrieval_results"

    retrieval_id = Column(String(64), primary_key=True)
    query_id = Column(String(64), ForeignKey("queries.query_id", ondelete="CASCADE"), nullable=False, index=True)
    chunk_id = Column(String(64), ForeignKey("chunks.chunk_id", ondelete="CASCADE"), nullable=False)
    retrieval_method = Column(String(64), nullable=False)
    retrieval_score = Column(Float, nullable=False, default=0.0)
    reranker_score = Column(Float, nullable=True)
    rank = Column(Integer, nullable=False)


class AnswerRecord(Base):
    __tablename__ = "answers"

    answer_id = Column(String(64), primary_key=True)
    query_id = Column(String(64), ForeignKey("queries.query_id", ondelete="CASCADE"), nullable=False, index=True)
    answer_text = Column(Text, nullable=True)
    answer_status = Column(String(32), nullable=False)
    refusal_reason = Column(Text, nullable=True)
    confidence_score = Column(Float, nullable=False, default=0.0)
    conflict_detected = Column(Boolean, nullable=False, default=False)
    model_version = Column(String(128), nullable=False)
    latency_ms = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class CitationRecord(Base):
    __tablename__ = "citations"

    citation_id = Column(String(64), primary_key=True)
    answer_id = Column(String(64), ForeignKey("answers.answer_id", ondelete="CASCADE"), nullable=False, index=True)
    document_id = Column(String(64), ForeignKey("documents.document_id", ondelete="CASCADE"), nullable=False)
    chunk_id = Column(String(64), ForeignKey("chunks.chunk_id", ondelete="CASCADE"), nullable=False)
    page_number = Column(Integer, nullable=False)
    section = Column(String(255), nullable=False)
    excerpt = Column(Text, nullable=True)
    validation_status = Column(String(32), nullable=False, default="valid")


class FeedbackRecord(Base):
    __tablename__ = "feedback"

    feedback_id = Column(String(64), primary_key=True)
    answer_id = Column(String(64), ForeignKey("answers.answer_id", ondelete="CASCADE"), nullable=False, index=True)
    rating = Column(String(32), nullable=False)
    issue_type = Column(String(100), nullable=True)
    comment = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class AuditLogRecord(Base):
    __tablename__ = "audit_logs"

    log_id = Column(String(64), primary_key=True)
    actor = Column(String(120), nullable=False)
    action = Column(String(100), nullable=False)
    target_id = Column(String(64), nullable=True)
    details_json = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class EvaluationRunRecord(Base):
    __tablename__ = "evaluation_runs"

    evaluation_id = Column(String(64), primary_key=True)
    config_json = Column(JSON, nullable=False)
    metrics_json = Column(JSON, nullable=False)
    retrieval_results_json = Column(JSON, nullable=False, default=list)
    dataset_version = Column(String(32), nullable=False, default="v1.0")
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
