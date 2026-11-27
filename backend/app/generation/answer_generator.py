"""End-to-end grounded Question Answering orchestrator with refusal, conflict check, and DB audit logging."""

from __future__ import annotations

import time
import uuid
from sqlalchemy.orm import Session

from app.database.models import (
    AnswerRecord,
    AuditLogRecord,
    CitationRecord,
    QueryRecord,
    RetrievalResultRecord,
)
from app.generation.llm_service import generate_answer_text
from app.retrieval.hybrid_search import retrieve_evidence
from app.schemas.query import QueryRequest
from app.schemas.response import QueryResponse
from app.validation.citation_validator import validate_citations
from app.validation.confidence import compute_confidence_score, decide_response, passes_confidence_threshold
from app.validation.conflict_detector import detect_conflicts
from app.validation.evidence_validator import check_applicable_documents_exist, has_relevant_evidence


def answer_question(db: Session, req: QueryRequest) -> QueryResponse:
    """Execute Pipeline B (Query -> Retrieval -> Validation -> Grounded Answer or Refusal)."""
    started = time.perf_counter()
    query_id = f"qry_{uuid.uuid4().hex[:12]}"
    answer_id = f"ans_{uuid.uuid4().hex[:12]}"

    applicable_ok, clarification_msg = check_applicable_documents_exist(
        db=db,
        programme=req.programme,
        academic_year=req.academic_year,
    )

    processed, chunks = retrieve_evidence(
        db=db,
        question=req.question,
        programme=req.programme,
        academic_year=req.academic_year,
        category=req.category,
        retrieval_config=req.retrieval_config,
        top_k=req.top_k,
    )

    q_rec = QueryRecord(
        query_id=query_id,
        question=req.question,
        rewritten_question=processed.rewritten,
        category=processed.inferred_category,
        programme=req.programme,
        academic_year=req.academic_year,
    )
    db.add(q_rec)
    db.flush()

    for rank, ch in enumerate(chunks, start=1):
        db.add(
            RetrievalResultRecord(
                retrieval_id=f"ret_{uuid.uuid4().hex[:12]}",
                query_id=query_id,
                chunk_id=ch.chunk_id,
                retrieval_method=ch.retrieval_method,
                retrieval_score=ch.score,
                reranker_score=ch.reranker_score,
                rank=rank,
            )
        )

    if not applicable_ok:
        latency_ms = int((time.perf_counter() - started) * 1000)
        reason = clarification_msg or "Please specify your programme and academic year."
        db.add(
            AnswerRecord(
                answer_id=answer_id,
                query_id=query_id,
                answer_text=None,
                answer_status="clarification_required",
                refusal_reason=reason,
                confidence_score=0.0,
                conflict_detected=False,
                model_version="policy-gate",
                latency_ms=latency_ms,
            )
        )
        db.commit()
        return QueryResponse(
            query_id=query_id,
            answer_id=answer_id,
            status="clarification_required",
            answer=None,
            citations=[],
            refusal_reason=reason,
            confidence_score=0.0,
            category=processed.inferred_category,
            rewritten_query=processed.rewritten,
            latency_ms=latency_ms,
            model_version="policy-gate",
        )

    relevant_ok = has_relevant_evidence(req.question, chunks)
    conflicts = detect_conflicts(chunks) if relevant_ok else []
    conflicting = len(conflicts) > 0

    if not relevant_ok:
        decision = decide_response(False, True, False, False)
        reason = (
            "I couldn't locate an approved official university document establishing an answer for this query "
            f"(programme: {req.programme or 'unspecified'}, academic year: {req.academic_year or 'unspecified'}). "
            "Please consult the academic office or upload and approve the relevant official document."
        )
        latency_ms = int((time.perf_counter() - started) * 1000)
        db.add(
            AnswerRecord(
                answer_id=answer_id,
                query_id=query_id,
                answer_text=None,
                answer_status="refused",
                refusal_reason=reason,
                confidence_score=0.0,
                conflict_detected=False,
                model_version="evidence-gate",
                latency_ms=latency_ms,
            )
        )
        db.commit()
        return QueryResponse(
            query_id=query_id,
            answer_id=answer_id,
            status="refused",
            answer=None,
            citations=[],
            refusal_reason=reason,
            confidence_score=0.0,
            category=processed.inferred_category,
            rewritten_query=processed.rewritten,
            latency_ms=latency_ms,
            model_version="evidence-gate",
        )

    if conflicting:
        decision = decide_response(True, True, True, False)
        reason = (
            "Conflicting official policies were detected across approved documents for your query. "
            "I cannot choose a policy unilaterally; please review the conflicting versions with your department or exam cell."
        )
        conf_score = compute_confidence_score(chunks, citation_valid=False, has_conflict=True)
        latency_ms = int((time.perf_counter() - started) * 1000)
        db.add(
            AnswerRecord(
                answer_id=answer_id,
                query_id=query_id,
                answer_text=None,
                answer_status="refused",
                refusal_reason=reason,
                confidence_score=conf_score,
                conflict_detected=True,
                model_version="conflict-gate",
                latency_ms=latency_ms,
            )
        )
        db.commit()
        return QueryResponse(
            query_id=query_id,
            answer_id=answer_id,
            status="refused",
            answer=None,
            citations=[],
            refusal_reason=reason,
            confidence_score=conf_score,
            category=processed.inferred_category,
            rewritten_query=processed.rewritten,
            conflict_detected=True,
            conflicts=conflicts,
            latency_ms=latency_ms,
            model_version="conflict-gate",
        )

    raw_answer, model_version = generate_answer_text(req.question, chunks)
    citation_valid, valid_citations, cit_errors = validate_citations(raw_answer, chunks)
    conf_score = compute_confidence_score(chunks, citation_valid=citation_valid, has_conflict=False)
    decision = decide_response(
        relevant_evidence=relevant_ok and passes_confidence_threshold(conf_score),
        applicable_document=applicable_ok,
        conflicting_sources=conflicting,
        citation_valid=citation_valid,
    )

    latency_ms = int((time.perf_counter() - started) * 1000)

    if decision != "GENERATE_ANSWER":
        reason = (
            "Evidence confidence or citation validation failed: " + "; ".join(cit_errors)
            if cit_errors
            else "Confidence in the retrieved official evidence is below the required safety threshold."
        )
        db.add(
            AnswerRecord(
                answer_id=answer_id,
                query_id=query_id,
                answer_text=None,
                answer_status="refused",
                refusal_reason=reason,
                confidence_score=conf_score,
                conflict_detected=False,
                model_version=model_version,
                latency_ms=latency_ms,
            )
        )
        db.commit()
        return QueryResponse(
            query_id=query_id,
            answer_id=answer_id,
            status="refused",
            answer=None,
            citations=[],
            refusal_reason=reason,
            confidence_score=conf_score,
            category=processed.inferred_category,
            rewritten_query=processed.rewritten,
            latency_ms=latency_ms,
            model_version=model_version,
        )

    db.add(
        AnswerRecord(
            answer_id=answer_id,
            query_id=query_id,
            answer_text=raw_answer,
            answer_status="answered",
            refusal_reason=None,
            confidence_score=conf_score,
            conflict_detected=False,
            model_version=model_version,
            latency_ms=latency_ms,
        )
    )
    for cit in valid_citations:
        db.add(
            CitationRecord(
                citation_id=f"cit_{uuid.uuid4().hex[:12]}",
                answer_id=answer_id,
                document_id=cit.document_id,
                chunk_id=cit.chunk_id,
                page_number=cit.page,
                section=cit.section,
                excerpt=cit.excerpt,
                validation_status=cit.validation_status,
            )
        )
    db.add(
        AuditLogRecord(
            log_id=f"log_{uuid.uuid4().hex[:12]}",
            actor="student",
            action="query_answered",
            target_id=answer_id,
            details_json={"query_id": query_id, "citations": len(valid_citations), "confidence": conf_score},
        )
    )
    db.commit()

    return QueryResponse(
        query_id=query_id,
        answer_id=answer_id,
        status="answered",
        answer=raw_answer,
        citations=valid_citations,
        refusal_reason=None,
        confidence_score=conf_score,
        category=processed.inferred_category,
        rewritten_query=processed.rewritten,
        conflict_detected=False,
        conflicts=[],
        latency_ms=latency_ms,
        model_version=model_version,
    )
