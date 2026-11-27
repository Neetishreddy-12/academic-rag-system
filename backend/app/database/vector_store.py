"""Vector store abstraction supporting Supabase pgvector, Qdrant, ChromaDB, and in-memory SQL-backed store."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Dict, List, Optional
import numpy as np
from sqlalchemy.orm import Session

from app.config import settings
from app.database.models import ChunkRecord, DocumentRecord
from app.database.supabase_client import supabase_adapter

logger = logging.getLogger("academic_rag.vector_store")


@dataclass
class RetrievedChunk:
    chunk_id: str
    document_id: str
    document_title: str
    category: str
    programme: str
    academic_year: str
    version: str
    source_url: str
    effective_from: Optional[str]
    effective_to: Optional[str]
    page_number: int
    section: str
    parent_chunk_id: Optional[str]
    content: str
    score: float
    retrieval_method: str = "dense"
    reranker_score: Optional[float] = None


def _cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0.0:
        return 0.0
    return float(np.dot(a, b) / denom)


class VectorStore:
    """Unified vector store interface across Supabase pgvector, Qdrant, ChromaDB, and local DB."""

    def __init__(self) -> None:
        self.backend = settings.vector_store_backend.lower()
        self._qdrant_client = None

    def _get_qdrant(self):
        if self._qdrant_client is None and self.backend == "qdrant":
            try:
                from qdrant_client import QdrantClient

                self._qdrant_client = QdrantClient(url=settings.qdrant_url)
            except Exception as exc:
                logger.warning("Qdrant unavailable (%s); falling back to relational cosine search.", exc)
        return self._qdrant_client

    def upsert_chunks(
        self,
        db: Session,
        chunks_with_vectors: List[Dict[str, Any]],
    ) -> None:
        """Persist chunk embeddings into relational DB and configured vector backend."""
        for item in chunks_with_vectors:
            rec = db.get(ChunkRecord, item["chunk_id"])
            if rec is not None:
                rec.embedding_json = item["embedding"]
                rec.embedding_model = item["embedding_model"]
                rec.metadata_json = item["metadata"]

        if self.backend == "supabase" and supabase_adapter.is_configured:
            supa_rows = [
                {
                    "chunk_id": item["chunk_id"],
                    "document_id": item["document_id"],
                    "content": item["text"],
                    "page_start": item["page_number"],
                    "page_end": item["page_number"],
                    "section": item["section"],
                    "parent_chunk_id": item.get("parent_chunk_id"),
                    "token_count": item.get("token_count", 0),
                    "chunk_strategy": item.get("chunk_strategy", "section_aware"),
                    "embedding_model": item["embedding_model"],
                    "embedding": item["embedding"],
                    "metadata": item["metadata"],
                }
                for item in chunks_with_vectors
            ]
            supabase_adapter.upsert_chunks_rest(supa_rows)

        elif self.backend == "qdrant":
            client = self._get_qdrant()
            if client is not None and chunks_with_vectors:
                try:
                    from qdrant_client.models import Distance, PointStruct, VectorParams

                    dim = len(chunks_with_vectors[0]["embedding"])
                    collections = [c.name for c in client.get_collections().collections]
                    if settings.qdrant_collection not in collections:
                        client.create_collection(
                            collection_name=settings.qdrant_collection,
                            vectors_config=VectorParams(size=dim, distance=Distance.COSINE),
                        )
                    points = [
                        PointStruct(
                            id=abs(hash(item["chunk_id"])) % (10**12),
                            vector=item["embedding"],
                            payload={**item["metadata"], "text": item["text"]},
                        )
                        for item in chunks_with_vectors
                    ]
                    client.upsert(collection_name=settings.qdrant_collection, points=points)
                except Exception as exc:
                    logger.warning("Qdrant upsert failed: %s", exc)

    def fetch_approved_chunks(
        self,
        db: Session,
        programme: Optional[str] = None,
        academic_year: Optional[str] = None,
        category: Optional[str] = None,
    ) -> List[tuple[ChunkRecord, DocumentRecord]]:
        """Load ONLY Approved chunks matching programme, academic_year, and category filters."""
        query = (
            db.query(ChunkRecord, DocumentRecord)
            .join(DocumentRecord, ChunkRecord.document_id == DocumentRecord.document_id)
            .filter(DocumentRecord.approval_status == "Approved")
        )
        if programme:
            query = query.filter(
                (DocumentRecord.programme == programme)
                | (DocumentRecord.programme == "All Programmes")
                | (DocumentRecord.programme.ilike(f"%{programme}%"))
            )
        if academic_year:
            query = query.filter(DocumentRecord.academic_year == academic_year)
        if category:
            query = query.filter(DocumentRecord.category == category)
        return query.all()

    def dense_search(
        self,
        db: Session,
        query_embedding: List[float],
        programme: Optional[str] = None,
        academic_year: Optional[str] = None,
        category: Optional[str] = None,
        top_k: int = 10,
    ) -> List[RetrievedChunk]:
        """Dense cosine similarity search restricted strictly to Approved documents."""
        rows = self.fetch_approved_chunks(db, programme=programme, academic_year=academic_year, category=category)
        if not rows:
            return []

        q_vec = np.asarray(query_embedding, dtype=np.float32)
        scored: List[RetrievedChunk] = []
        for chunk, doc in rows:
            if not chunk.embedding_json:
                continue
            c_vec = np.asarray(chunk.embedding_json, dtype=np.float32)
            if c_vec.shape != q_vec.shape:
                continue
            sim = _cosine_similarity(q_vec, c_vec)
            scored.append(
                RetrievedChunk(
                    chunk_id=chunk.chunk_id,
                    document_id=doc.document_id,
                    document_title=doc.title,
                    category=doc.category,
                    programme=doc.programme,
                    academic_year=doc.academic_year,
                    version=doc.version,
                    source_url=doc.source_url,
                    effective_from=doc.effective_from.isoformat() if doc.effective_from else None,
                    effective_to=doc.effective_to.isoformat() if doc.effective_to else None,
                    page_number=chunk.page_start,
                    section=chunk.section,
                    parent_chunk_id=chunk.parent_chunk_id,
                    content=chunk.content,
                    score=max(0.0, sim),
                    retrieval_method="dense",
                )
            )
        scored.sort(key=lambda r: r.score, reverse=True)
        return scored[:top_k]


vector_store = VectorStore()
