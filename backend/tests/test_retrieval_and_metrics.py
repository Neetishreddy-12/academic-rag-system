"""Unit & integration tests for R1-R5 retrieval and IR/RAG metrics."""

from __future__ import annotations

import os
import pytest

os.environ["ACADEMIC_RAG_OFFLINE_EMBEDDINGS"] = "true"

from app.evaluation.retrieval_metrics import (
    mean_reciprocal_rank,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
)
from app.retrieval.fusion import reciprocal_rank_fusion
from app.database.vector_store import RetrievedChunk


def test_retrieval_metrics_calculations():
    retrieved = ["doc_a", "doc_b", "doc_c", "doc_d", "doc_e"]
    relevant = ["doc_b", "doc_e"]
    assert precision_at_k(retrieved, relevant, k=5) == pytest.approx(0.4)
    assert recall_at_k(retrieved, relevant, k=5) == pytest.approx(1.0)
    assert mean_reciprocal_rank(retrieved, relevant) == pytest.approx(0.5)
    assert 0.0 < ndcg_at_k(retrieved, relevant, k=5) <= 1.0


def test_rrf_fusion_boosts_consensus_chunks():
    def make_chunk(cid: str, score: float) -> RetrievedChunk:
        return RetrievedChunk(
            chunk_id=cid,
            document_id="doc_1",
            document_title="Regulations",
            category="Attendance",
            programme="B.Tech CSE",
            academic_year="2026-27",
            version="1.0",
            source_url="https://lpu.in/reg.pdf",
            effective_from=None,
            effective_to=None,
            page_number=1,
            section="Attendance",
            parent_chunk_id=None,
            content="Minimum attendance is 75%",
            score=score,
        )

    dense = [make_chunk("c1", 0.9), make_chunk("c2", 0.8)]
    bm25 = [make_chunk("c2", 0.95), make_chunk("c3", 0.7)]
    fused = reciprocal_rank_fusion([dense, bm25], k=60, top_k=3)
    assert fused[0].chunk_id == "c2"
