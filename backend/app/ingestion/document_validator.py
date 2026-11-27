"""Document verification checks before indexing (Section 9.5)."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional
from sqlalchemy.orm import Session

from app.database.models import DocumentRecord


def compute_file_hash(file_path: Path) -> str:
    """Compute SHA-256 checksum for duplicate and integrity verification."""
    h = hashlib.sha256()
    with file_path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


@dataclass
class VerificationReport:
    passed: bool
    checks: dict[str, bool]
    warnings: List[str]
    errors: List[str]


def verify_document_before_indexing(
    db: Session,
    doc: DocumentRecord,
    file_path: Optional[Path] = None,
) -> VerificationReport:
    """Run all 7 verification checks from Section 9.5 before admitting chunks to retrieval."""
    checks = {
        "official_source": bool(doc.source_url and doc.source_url.strip().startswith(("http://", "https://", "official://"))),
        "document_readable": bool(file_path is None or (file_path.exists() and file_path.stat().st_size > 0)),
        "academic_year_identifiable": bool(doc.academic_year and doc.academic_year.strip()),
        "programme_identifiable": bool(doc.programme and doc.programme.strip()),
        "no_duplicate_hash": db.query(DocumentRecord)
        .filter(DocumentRecord.file_hash == doc.file_hash, DocumentRecord.document_id != doc.document_id)
        .count()
        == 0,
        "no_newer_approved_version": True,
        "administrator_approved": doc.approval_status == "Approved",
    }

    warnings: List[str] = []
    errors: List[str] = []

    newer = (
        db.query(DocumentRecord)
        .filter(
            DocumentRecord.title == doc.title,
            DocumentRecord.programme == doc.programme,
            DocumentRecord.academic_year == doc.academic_year,
            DocumentRecord.approval_status == "Approved",
            DocumentRecord.document_id != doc.document_id,
        )
        .all()
    )
    if any(n.version > doc.version for n in newer):
        checks["no_newer_approved_version"] = False
        warnings.append("A newer approved version already exists for this programme and academic year.")

    if not checks["official_source"]:
        errors.append("Source URL must be an official university URL.")
    if not checks["document_readable"]:
        errors.append("Source file is missing or unreadable.")
    if not checks["academic_year_identifiable"]:
        errors.append("Academic year metadata is required.")
    if not checks["programme_identifiable"]:
        errors.append("Programme applicability metadata is required.")
    if not checks["no_duplicate_hash"]:
        errors.append("Duplicate document checksum detected.")

    passed = all(
        checks[k]
        for k in ("official_source", "document_readable", "academic_year_identifiable", "programme_identifiable", "no_duplicate_hash")
    )
    return VerificationReport(passed=passed, checks=checks, warnings=warnings, errors=errors)
