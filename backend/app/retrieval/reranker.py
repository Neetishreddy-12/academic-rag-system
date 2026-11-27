"""CrossEncoder candidate reranker with lightweight lexical-overlap fallback."""

from __future__ import annotations

import logging
import math
import os
import re
from typing import List

from app.config import settings
from app.database.vector_store import RetrievedChunk

logger = logging.getLogger("academic_rag.reranker")
_WORD_RE = re.compile(r"[a-z0-9]+")


class RerankerService:
    """Reranks a candidate passage set (never the full corpus)."""

    def __init__(self) -> None:
        self._model = None
        self._attempted = False

    def _get_cross_encoder(self):
        if self._attempted:
            return self._model
        self._attempted = True
        if not settings.use_cross_encoder or os.getenv("ACADEMIC_RAG_OFFLINE_EMBEDDINGS", "").lower() in ("1", "true"):
            return None
        try:
            from sentence_transformers import CrossEncoder

            self._model = CrossEncoder(settings.reranker_model)
        except Exception as exc:
            logger.warning("CrossEncoder unavailable (%s); using heuristic pair scorer.", exc)
            self._model = None
        return self._model

    @staticmethod
    def _heuristic_pair_score(query: str, passage: str, base_score: float) -> float:
        q_terms = set(_WORD_RE.findall(query.lower()))
        p_terms = set(_WORD_RE.findall(passage.lower()))
        if not q_terms:
            return base_score
        coverage = len(q_terms & p_terms) / len(q_terms)
        exact_phrase_bonus = 0.12 if any(t in passage.lower() for t in q_terms if len(t) >= 4) else 0.0
        return min(1.0, 0.55 * coverage + 0.35 * base_score + exact_phrase_bonus)

    def rerank(self, query: str, candidates: List[RetrievedChunk], top_k: int = 5) -> List[RetrievedChunk]:
        if not candidates:
            return []
        ce = self._get_cross_encoder()
        if ce is not None:
            pairs = [(query, c.content) for c in candidates]
            raw_scores = ce.predict(pairs)
            for cand, raw in zip(candidates, raw_scores):
                cand.reranker_score = float(1.0 / (1.0 + math.exp(-float(raw))))
                cand.retrieval_method = f"{cand.retrieval_method}+rerank"
        else:
            for cand in candidates:
                cand.reranker_score = self._heuristic_pair_score(query, f"{cand.section} {cand.content}", cand.score)
                cand.retrieval_method = f"{cand.retrieval_method}+rerank"

        reranked = sorted(candidates, key=lambda c: c.reranker_score or 0.0, reverse=True)
        return reranked[:top_k]


reranker_service = RerankerService()
