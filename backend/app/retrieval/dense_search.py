"""Dense semantic retrieval over approved chunks."""

from __future__ import annotations

from typing import List, Optional
from sqlalchemy.orm import Session

from app.database.vector_store import RetrievedChunk, vector_store
from app.embeddings.embedding_service import embedding_service


def dense_retrieve(
    db: Session,
    query: str,
    programme: Optional[str] = None,
    academic_year: Optional[str] = None,
    category: Optional[str] = None,
    top_k: int = 10,
    embedding_model: Optional[str] = None,
) -> List[RetrievedChunk]:
    """Embed query and retrieve top-k dense matches strictly from Approved documents."""
    q_vec = embedding_service.embed_query(query, model_name=embedding_model)
    return vector_store.dense_search(
        db=db,
        query_embedding=q_vec,
        programme=programme,
        academic_year=academic_year,
        category=category,
        top_k=top_k,
    )
