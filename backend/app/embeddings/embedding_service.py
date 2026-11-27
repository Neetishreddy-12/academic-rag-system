"""Embedding service supporting Sentence-Transformers with deterministic offline fallback."""

from __future__ import annotations

import hashlib
import logging
import os
import re
from typing import Dict, List
import numpy as np

from app.config import settings
from app.embeddings.model_registry import get_model_spec

logger = logging.getLogger("academic_rag.embeddings")
_TOKEN_RE = re.compile(r"[a-z0-9]+")


class EmbeddingService:
    """Produces fixed-dimension normalized embeddings without mixing model vector spaces."""

    def __init__(self) -> None:
        self._models: Dict[str, object] = {}

    def _load_st_model(self, model_name: str):
        if os.getenv("ACADEMIC_RAG_OFFLINE_EMBEDDINGS", "").lower() in ("1", "true", "yes"):
            return None
        if model_name in self._models:
            return self._models[model_name]
        try:
            from sentence_transformers import SentenceTransformer

            model = SentenceTransformer(model_name)
            self._models[model_name] = model
            return model
        except Exception as exc:
            logger.warning("SentenceTransformer '%s' unavailable (%s); using deterministic lexical-hash fallback.", model_name, exc)
            self._models[model_name] = None
            return None

    def _deterministic_fallback(self, texts: List[str], dim: int) -> List[List[float]]:
        """Deterministic normalized vector projection for offline/test environments."""
        vectors: List[List[float]] = []
        for text in texts:
            vec = np.zeros(dim, dtype=np.float32)
            tokens = _TOKEN_RE.findall(text.lower())
            for tok in tokens:
                digest = hashlib.sha256(tok.encode("utf-8")).digest()
                idx = int.from_bytes(digest[:4], "big") % dim
                sign = 1.0 if (digest[4] & 1) == 0 else -1.0
                vec[idx] += sign
                for i in range(len(tok) - 2):
                    tri = tok[i : i + 3]
                    td = hashlib.sha256(tri.encode("utf-8")).digest()
                    t_idx = int.from_bytes(td[:4], "big") % dim
                    vec[t_idx] += 0.35
            norm = float(np.linalg.norm(vec))
            if norm > 0.0:
                vec = vec / norm
            vectors.append(vec.tolist())
        return vectors

    def embed_passages(self, texts: List[str], model_name: str | None = None) -> List[List[float]]:
        if not texts:
            return []
        target = model_name or settings.embedding_model
        spec = get_model_spec(target)
        prefixed = [f"{spec.passage_prefix}{t}" for t in texts]
        st = self._load_st_model(spec.name)
        if st is not None:
            embs = st.encode(prefixed, normalize_embeddings=True, show_progress_bar=False)
            return [e.tolist() for e in embs]
        return self._deterministic_fallback(prefixed, spec.dimension)

    def embed_query(self, query: str, model_name: str | None = None) -> List[float]:
        target = model_name or settings.embedding_model
        spec = get_model_spec(target)
        prefixed = f"{spec.query_prefix}{query}"
        st = self._load_st_model(spec.name)
        if st is not None:
            emb = st.encode([prefixed], normalize_embeddings=True, show_progress_bar=False)[0]
            return emb.tolist()
        return self._deterministic_fallback([prefixed], spec.dimension)[0]


embedding_service = EmbeddingService()
