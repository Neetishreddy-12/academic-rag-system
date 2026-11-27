"""Document & ingestion schemas."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field

AcademicCategory = Literal[
    "Academic Regulations",
    "Attendance",
    "Examination Rules",
    "Syllabus",
    "Course Structures",
    "Academic Calendar",
]

ApprovalStatus = Literal["Approved", "Pending", "Rejected", "Deprecated"]
IngestionStatus = Literal["uploaded", "processing", "indexed", "failed"]


class DocumentOut(BaseModel):
    document_id: str
    title: str
    university: str
    category: str
    programme: str
    academic_year: str
    version: str
    source_url: str
    effective_from: Optional[date] = None
    effective_to: Optional[date] = None
    approval_status: ApprovalStatus
    file_hash: str
    storage_path: Optional[str] = None
    file_format: str = "pdf"
    ingestion_status: IngestionStatus = "uploaded"
    ingestion_error: Optional[str] = None
    chunk_count: int = 0
    uploaded_by: Optional[str] = None
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    created_at: Optional[datetime] = None


class DocumentStatusUpdate(BaseModel):
    approval_status: ApprovalStatus
    approved_by: Optional[str] = "admin"
    reason: Optional[str] = None


class IngestionRequest(BaseModel):
    chunk_strategy: str = Field(default="section_aware")
    chunk_size: int = Field(default=512, ge=64, le=2048)
    chunk_overlap: int = Field(default=64, ge=0, le=512)
    embedding_model: str = Field(default="all-MiniLM-L6-v2")
    force_ocr: bool = False


class IngestionResponse(BaseModel):
    document_id: str
    ingestion_status: IngestionStatus
    chunk_count: int
    ocr_pages: int = 0
    tables_extracted: int = 0
    message: str
