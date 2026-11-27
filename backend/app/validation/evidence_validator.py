"""Evidence relevance and academic-context applicability checks."""

from __future__ import annotations

import re
from typing import List, Optional
from sqlalchemy.orm import Session

from app.config import settings
from app.database.models import DocumentRecord
from app.database.vector_store import RetrievedChunk

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_COURSE_CODE_RE = re.compile(r"\b[A-Z]{2,5}-\d{3}\b")
_STOPWORDS = {
    "what", "which", "when", "where", "who", "whom", "whose", "why", "how",
    "are", "was", "were", "the", "and", "for", "with", "from", "that", "this",
    "into", "about", "many", "much", "does", "have", "has", "can", "will",
    "course", "student", "students", "university", "rule", "rules",
}


def check_applicable_documents_exist(
    db: Session,
    programme: Optional[str],
    academic_year: Optional[str],
) -> tuple[bool, Optional[str]]:
    """Check whether programme/academic_year context is sufficient and approved docs exist."""
    approved_docs = db.query(DocumentRecord).filter(DocumentRecord.approval_status == "Approved").all()
    if not approved_docs:
        return True, None  # Handled as no relevant evidence (REFUSE)

    programmes_in_corpus = {d.programme for d in approved_docs if d.programme != "All Programmes"}
    years_in_corpus = {d.academic_year for d in approved_docs}

    if len(programmes_in_corpus) > 1 and not programme:
        return False, "Multiple programmes exist in the approved knowledge base. Please specify your programme (e.g., B.Tech CSE) so I cite the exact applicable rules."
    if len(years_in_corpus) > 1 and not academic_year:
        return False, "Regulations differ across academic years. Please select your academic year (e.g., 2026-27) before I answer."
    return True, None


def has_relevant_evidence(question: str, chunks: List[RetrievedChunk]) -> bool:
    """Verify retrieved chunks pass relevance threshold, course-code match, and meaningful query coverage."""
    if not chunks:
        return False
    top = chunks[0]
    best_score = max(top.score, top.reranker_score or 0.0)
    if best_score < settings.min_relevance_threshold:
        return False

    combined_text = " ".join(f"{c.section} {c.content}".lower() for c in chunks[:3])

    # If the question names specific course codes (e.g., CSE-301, XYZ-999), at least one must appear in evidence
    course_codes = _COURSE_CODE_RE.findall(question.upper())
    if course_codes and not any(code.lower() in combined_text for code in course_codes):
        return False

    q_tokens = {
        t
        for t in _TOKEN_RE.findall(question.lower())
        if len(t) >= 3 and t not in _STOPWORDS
    }
    if not q_tokens:
        return best_score >= settings.min_relevance_threshold

    overlap = sum(1 for t in q_tokens if t in combined_text)
    coverage = overlap / len(q_tokens)
    min_hits = 2 if len(q_tokens) >= 4 else 1
    return overlap >= min_hits and coverage >= 0.30
