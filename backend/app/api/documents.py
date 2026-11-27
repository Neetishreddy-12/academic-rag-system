"""Document management, approval gate, and ingestion endpoints (FR01-FR07, FR18-FR19)."""

from __future__ import annotations

import shutil
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.admin import is_admin_authorized, require_admin
from app.chunking.parent_child import run_chunker
from app.config import settings
from app.database.db import get_db
from app.database.models import AuditLogRecord, ChunkRecord, DocumentRecord
from app.database.supabase_client import supabase_adapter
from app.database.vector_store import vector_store
from app.embeddings.embedding_service import embedding_service
from app.ingestion.document_validator import compute_file_hash, verify_document_before_indexing
from app.ingestion.parser import parse_document
from app.schemas.document import DocumentOut, DocumentStatusUpdate, IngestionRequest, IngestionResponse

router = APIRouter(prefix="/api", tags=["documents"])


def _to_doc_out(d: DocumentRecord) -> DocumentOut:
    return DocumentOut(
        document_id=d.document_id,
        title=d.title,
        university=d.university,
        category=d.category,
        programme=d.programme,
        academic_year=d.academic_year,
        version=d.version,
        source_url=d.source_url,
        effective_from=d.effective_from,
        effective_to=d.effective_to,
        approval_status=d.approval_status,
        file_hash=d.file_hash,
        storage_path=d.storage_path,
        file_format=d.file_format,
        ingestion_status=d.ingestion_status,
        ingestion_error=d.ingestion_error,
        chunk_count=d.chunk_count,
        uploaded_by=d.uploaded_by,
        approved_by=d.approved_by,
        approved_at=d.approved_at,
        created_at=d.created_at,
    )


def _parse_optional_date(val: Optional[str]) -> Optional[date]:
    if not val or not val.strip():
        return None
    return date.fromisoformat(val.strip())


def run_document_ingestion(
    db: Session,
    doc: DocumentRecord,
    file_path: Path,
    req: IngestionRequest,
) -> IngestionResponse:
    """Parse, clean, extract tables, chunk, embed, and index a verified document."""
    report = verify_document_before_indexing(db, doc, file_path=file_path)
    if not report.passed:
        doc.ingestion_status = "failed"
        doc.ingestion_error = "; ".join(report.errors)
        db.commit()
        raise HTTPException(status_code=400, detail=doc.ingestion_error)

    doc.ingestion_status = "processing"
    doc.ingestion_error = None
    db.commit()

    try:
        parsed = parse_document(file_path, force_ocr=req.force_ocr)
        doc_meta = {
            "document_id": doc.document_id,
            "title": doc.title,
            "category": doc.category,
            "programme": doc.programme,
            "academic_year": doc.academic_year,
            "version": doc.version,
            "approval_status": doc.approval_status,
        }
        chunk_items = run_chunker(
            strategy=req.chunk_strategy,
            pages=parsed.pages,
            doc_meta=doc_meta,
            chunk_size=req.chunk_size,
            chunk_overlap=req.chunk_overlap,
        )

        # Replace prior chunks on re-ingestion
        db.query(ChunkRecord).filter(ChunkRecord.document_id == doc.document_id).delete()
        db.flush()

        vectors = embedding_service.embed_passages(
            [c.text for c in chunk_items],
            model_name=req.embedding_model,
        )

        payload_for_vec = []
        for c, vec in zip(chunk_items, vectors):
            db.add(
                ChunkRecord(
                    chunk_id=c.chunk_id,
                    document_id=doc.document_id,
                    content=c.text,
                    page_start=c.page_number,
                    page_end=c.page_number,
                    section=c.section,
                    parent_chunk_id=c.parent_chunk_id,
                    token_count=c.token_count,
                    chunk_strategy=c.chunk_strategy,
                    embedding_model=req.embedding_model,
                    embedding_json=vec,
                    metadata_json=c.metadata,
                )
            )
            payload_for_vec.append(
                {
                    "chunk_id": c.chunk_id,
                    "document_id": doc.document_id,
                    "text": c.text,
                    "page_number": c.page_number,
                    "section": c.section,
                    "parent_chunk_id": c.parent_chunk_id,
                    "token_count": c.token_count,
                    "chunk_strategy": c.chunk_strategy,
                    "embedding_model": req.embedding_model,
                    "embedding": vec,
                    "metadata": c.metadata,
                }
            )
        db.flush()
        vector_store.upsert_chunks(db, payload_for_vec)

        doc.chunk_count = len(chunk_items)
        doc.ingestion_status = "indexed"
        doc.ingestion_error = None
        db.add(
            AuditLogRecord(
                log_id=f"log_{uuid.uuid4().hex[:12]}",
                actor="admin",
                action="document_ingested",
                target_id=doc.document_id,
                details_json={
                    "chunks": len(chunk_items),
                    "ocr_pages": parsed.ocr_pages,
                    "tables": parsed.tables_extracted,
                    "strategy": req.chunk_strategy,
                    "embedding_model": req.embedding_model,
                },
            )
        )
        db.commit()
        return IngestionResponse(
            document_id=doc.document_id,
            ingestion_status="indexed",
            chunk_count=len(chunk_items),
            ocr_pages=parsed.ocr_pages,
            tables_extracted=parsed.tables_extracted,
            message=f"Indexed {len(chunk_items)} chunks ({doc.approval_status}).",
        )
    except HTTPException:
        raise
    except Exception as exc:
        doc.ingestion_status = "failed"
        doc.ingestion_error = str(exc)
        db.commit()
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {exc}")


@router.post("/documents", response_model=DocumentOut)
async def upload_document(
    file: UploadFile = File(...),
    title: str = Form(...),
    university: str = Form("Lovely Professional University"),
    category: str = Form(...),
    programme: str = Form(...),
    academic_year: str = Form(...),
    version: str = Form("1.0"),
    source_url: str = Form(...),
    effective_from: Optional[str] = Form(default=None),
    effective_to: Optional[str] = Form(default=None),
    actor: str = Depends(require_admin),
    db: Session = Depends(get_db),
) -> DocumentOut:
    """Upload an official document (starts as Pending until administrator approves)."""
    settings.ensure_dirs()
    suffix = Path(file.filename or "document.pdf").suffix.lower()
    if suffix not in (".pdf", ".txt"):
        raise HTTPException(status_code=400, detail="Only PDF (or text) official documents are supported.")

    doc_id = f"doc_{uuid.uuid4().hex[:10]}"
    dest = settings.documents_dir / "raw" / f"{doc_id}_{Path(file.filename or 'doc.pdf').name}"
    with dest.open("wb") as out:
        shutil.copyfileobj(file.file, out)

    file_hash = compute_file_hash(dest)
    existing = db.query(DocumentRecord).filter(DocumentRecord.file_hash == file_hash).first()
    if existing:
        dest.unlink(missing_ok=True)
        raise HTTPException(
            status_code=409,
            detail=f"Duplicate document checksum matches existing document '{existing.title}' ({existing.document_id}).",
        )

    storage_path = supabase_adapter.upload_file(dest, dest.name) or str(dest)

    rec = DocumentRecord(
        document_id=doc_id,
        title=title.strip(),
        university=university.strip(),
        category=category.strip(),
        programme=programme.strip(),
        academic_year=academic_year.strip(),
        version=version.strip(),
        source_url=source_url.strip(),
        effective_from=_parse_optional_date(effective_from),
        effective_to=_parse_optional_date(effective_to),
        approval_status="Pending",
        file_hash=file_hash,
        storage_path=storage_path,
        file_format=suffix.lstrip("."),
        ingestion_status="uploaded",
        uploaded_by=actor,
    )
    db.add(rec)
    db.add(
        AuditLogRecord(
            log_id=f"log_{uuid.uuid4().hex[:12]}",
            actor=actor,
            action="document_uploaded",
            target_id=doc_id,
            details_json={"title": title, "programme": programme, "academic_year": academic_year},
        )
    )
    db.commit()
    db.refresh(rec)
    return _to_doc_out(rec)


@router.get("/documents", response_model=List[DocumentOut])
def list_documents(
    include_unapproved: bool = False,
    programme: Optional[str] = None,
    academic_year: Optional[str] = None,
    category: Optional[str] = None,
    x_admin_token: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> List[DocumentOut]:
    """List documents. Students only see Approved documents unless admin credentials are supplied."""
    query = db.query(DocumentRecord)
    admin_ok = is_admin_authorized(x_admin_token=x_admin_token, authorization=authorization)
    if not (include_unapproved and admin_ok):
        query = query.filter(DocumentRecord.approval_status == "Approved")
    if programme:
        query = query.filter(
            (DocumentRecord.programme == programme) | (DocumentRecord.programme == "All Programmes")
        )
    if academic_year:
        query = query.filter(DocumentRecord.academic_year == academic_year)
    if category:
        query = query.filter(DocumentRecord.category == category)

    rows = query.order_by(DocumentRecord.created_at.desc()).all()
    return [_to_doc_out(r) for r in rows]


@router.get("/documents/{document_id}", response_model=DocumentOut)
def get_document(
    document_id: str,
    x_admin_token: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> DocumentOut:
    rec = db.get(DocumentRecord, document_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Document not found.")
    if rec.approval_status != "Approved" and not is_admin_authorized(x_admin_token, authorization):
        raise HTTPException(status_code=403, detail="Unapproved documents are restricted to administrators.")
    return _to_doc_out(rec)


@router.get("/documents/{document_id}/file")
def download_document_file(
    document_id: str,
    db: Session = Depends(get_db),
):
    rec = db.get(DocumentRecord, document_id)
    if not rec or rec.approval_status != "Approved":
        raise HTTPException(status_code=404, detail="Approved document file not found.")
    if rec.storage_path and Path(rec.storage_path).exists():
        path = Path(rec.storage_path)
        media = "application/pdf" if path.suffix.lower() == ".pdf" else "text/plain"
        return FileResponse(path=str(path), media_type=media, filename=path.name)
    raise HTTPException(status_code=404, detail="Local document file not available.")


@router.patch("/documents/{document_id}/status", response_model=DocumentOut)
def update_document_status(
    document_id: str,
    body: DocumentStatusUpdate,
    actor: str = Depends(require_admin),
    db: Session = Depends(get_db),
) -> DocumentOut:
    """Administrator approval gate: Approve, Reject, or Deprecate documents."""
    rec = db.get(DocumentRecord, document_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Document not found.")

    rec.approval_status = body.approval_status
    if body.approval_status == "Approved":
        rec.approved_by = body.approved_by or actor
        rec.approved_at = datetime.now(timezone.utc)
        # Copy file into documents/approved/ if present locally
        if rec.storage_path and Path(rec.storage_path).exists():
            src = Path(rec.storage_path)
            approved_dest = settings.documents_dir / "approved" / src.name
            if src.resolve() != approved_dest.resolve():
                shutil.copy2(src, approved_dest)
                rec.storage_path = str(approved_dest)

    # Keep chunk approval metadata synchronized
    for ch in rec.chunks:
        meta = dict(ch.metadata_json or {})
        meta["approval_status"] = rec.approval_status.lower()
        ch.metadata_json = meta

    db.add(
        AuditLogRecord(
            log_id=f"log_{uuid.uuid4().hex[:12]}",
            actor=actor,
            action=f"status_{body.approval_status.lower()}",
            target_id=document_id,
            details_json={"reason": body.reason or ""},
        )
    )
    db.commit()
    db.refresh(rec)
    return _to_doc_out(rec)


@router.post("/ingestion/{document_id}", response_model=IngestionResponse)
def ingest_document_endpoint(
    document_id: str,
    req: IngestionRequest = IngestionRequest(),
    _: str = Depends(require_admin),
    db: Session = Depends(get_db),
) -> IngestionResponse:
    """Trigger document parsing, cleaning, table extraction, chunking, and embedding."""
    rec = db.get(DocumentRecord, document_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Document not found.")
    if not rec.storage_path or not Path(rec.storage_path).exists():
        raise HTTPException(status_code=400, detail="Document binary not found on disk for ingestion.")
    return run_document_ingestion(db, rec, Path(rec.storage_path), req)
