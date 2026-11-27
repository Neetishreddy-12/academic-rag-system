"""FastAPI application entrypoint & health check."""

from __future__ import annotations

from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app.api import admin, documents, evaluation, query
from app.config import settings
from app.database.db import get_db, init_db, session_scope
from app.database.models import ChunkRecord, DocumentRecord
from app.database.supabase_client import supabase_adapter
from app.ingestion.seed_corpus import seed_evaluation_runs_if_empty, seed_official_corpus_if_empty


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.ensure_dirs()
    init_db()
    with session_scope() as db:
        seed_official_corpus_if_empty(db)
        seed_evaluation_runs_if_empty(db)
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Evidence-Grounded University Academic Regulations & Syllabus RAG System",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(documents.router)
app.include_router(query.router)
app.include_router(admin.router)
app.include_router(evaluation.router)


@app.get("/api/health")
def health_check(db: Session = Depends(get_db)) -> dict:
    approved_docs = db.query(DocumentRecord).filter(DocumentRecord.approval_status == "Approved").count()
    total_docs = db.query(DocumentRecord).count()
    total_chunks = db.query(ChunkRecord).count()
    programmes = sorted(
        {
            r[0]
            for r in db.query(DocumentRecord.programme)
            .filter(DocumentRecord.approval_status == "Approved")
            .distinct()
            .all()
        }
    )
    years = sorted(
        {
            r[0]
            for r in db.query(DocumentRecord.academic_year)
            .filter(DocumentRecord.approval_status == "Approved")
            .distinct()
            .all()
        }
    )
    return {
        "status": "ok",
        "app": settings.app_name,
        "approved_documents": approved_docs,
        "total_documents": total_docs,
        "total_chunks": total_chunks,
        "programmes": programmes,
        "academic_years": years,
        "supabase_configured": supabase_adapter.is_configured,
        "vector_store_backend": settings.vector_store_backend,
        "embedding_model": settings.embedding_model,
        "llm_provider": settings.llm_provider,
    }
