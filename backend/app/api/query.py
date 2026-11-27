"""Question answering, source passages, and student feedback endpoints."""

from __future__ import annotations

import uuid
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.db import get_db
from app.database.models import ChunkRecord, DocumentRecord, FeedbackRecord, RetrievalResultRecord
from app.generation.answer_generator import answer_question
from app.schemas.query import FeedbackRequest, QueryRequest
from app.schemas.response import QueryResponse, SourcePassageOut

router = APIRouter(prefix="/api", tags=["query"])


@router.post("/query", response_model=QueryResponse)
def ask_question(req: QueryRequest, db: Session = Depends(get_db)) -> QueryResponse:
    """Ask an academic question and receive a grounded answer with citations or refusal."""
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty.")
    return answer_question(db, req)


@router.get("/query/{query_id}/sources", response_model=List[SourcePassageOut])
def get_query_sources(query_id: str, db: Session = Depends(get_db)) -> List[SourcePassageOut]:
    """Retrieve the ranked supporting passages inspected for a given query_id."""
    rows = (
        db.query(RetrievalResultRecord, ChunkRecord, DocumentRecord)
        .join(ChunkRecord, RetrievalResultRecord.chunk_id == ChunkRecord.chunk_id)
        .join(DocumentRecord, ChunkRecord.document_id == DocumentRecord.document_id)
        .filter(
            RetrievalResultRecord.query_id == query_id,
            DocumentRecord.approval_status == "Approved",
        )
        .order_by(RetrievalResultRecord.rank.asc())
        .all()
    )
    return [
        SourcePassageOut(
            chunk_id=chunk.chunk_id,
            document_id=doc.document_id,
            document_title=doc.title,
            page_number=chunk.page_start,
            section=chunk.section,
            programme=doc.programme,
            academic_year=doc.academic_year,
            version=doc.version,
            source_url=doc.source_url,
            effective_from=doc.effective_from.isoformat() if doc.effective_from else None,
            effective_to=doc.effective_to.isoformat() if doc.effective_to else None,
            content=chunk.content,
            retrieval_method=ret.retrieval_method,
            retrieval_score=ret.retrieval_score,
            reranker_score=ret.reranker_score,
            rank=ret.rank,
        )
        for ret, chunk, doc in rows
    ]


@router.post("/feedback")
def submit_feedback(req: FeedbackRequest, db: Session = Depends(get_db)) -> dict:
    """Collect student feedback on grounded answers or refusals."""
    fb = FeedbackRecord(
        feedback_id=f"fb_{uuid.uuid4().hex[:12]}",
        answer_id=req.answer_id,
        rating=req.rating,
        issue_type=req.issue_type,
        comment=req.comment,
    )
    db.add(fb)
    db.commit()
    return {"status": "recorded", "feedback_id": fb.feedback_id}
