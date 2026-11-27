"""Reproducible experiment runner saving config.json, retrieval_results.json, and metrics.json."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List
from sqlalchemy.orm import Session

from app.config import settings
from app.database.models import EvaluationRunRecord
from app.evaluation.benchmark import load_benchmark_questions
from app.evaluation.rag_metrics import compute_faithfulness, summarize_rag_metrics
from app.evaluation.retrieval_metrics import (
    aggregate_retrieval_metrics,
    mean_reciprocal_rank,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
)
from app.generation.answer_generator import answer_question
from app.retrieval.hybrid_search import retrieve_evidence
from app.schemas.query import EvaluationRunRequest, QueryRequest


def run_evaluation_experiment(db: Session, req: EvaluationRunRequest) -> Dict[str, Any]:
    """Execute a reproducible evaluation run and persist artifacts to experiments/experiment_NNN/ and DB."""
    settings.ensure_dirs()
    questions = load_benchmark_questions(max_questions=req.max_questions)
    eval_id = req.experiment_name or f"experiment_{uuid.uuid4().hex[:6]}"
    exp_dir: Path = settings.experiments_dir / eval_id
    exp_dir.mkdir(parents=True, exist_ok=True)

    retrieval_rows: List[Dict[str, Any]] = []
    rag_rows: List[Dict[str, Any]] = []

    for item in questions:
        q_text = item["question"]
        programme = item.get("programme")
        academic_year = item.get("academic_year")
        expected_doc = item.get("supporting_document_id")
        expected_status = item.get("expected_status", "answered")

        _, chunks = retrieve_evidence(
            db=db,
            question=q_text,
            programme=programme,
            academic_year=academic_year,
            retrieval_config=req.retrieval_config,
            top_k=req.top_k,
            embedding_model=req.embedding_model,
        )
        retrieved_doc_ids = [c.document_id for c in chunks]
        rel_ids = [expected_doc] if expected_doc else []

        if rel_ids:
            ret_metrics = {
                "question_id": item.get("id"),
                "retrieved_docs": retrieved_doc_ids,
                "expected_docs": rel_ids,
                "precision_at_5": precision_at_k(retrieved_doc_ids, rel_ids, k=5),
                "recall_at_5": recall_at_k(retrieved_doc_ids, rel_ids, k=5),
                "mrr": mean_reciprocal_rank(retrieved_doc_ids, rel_ids),
                "ndcg_at_5": ndcg_at_k(retrieved_doc_ids, rel_ids, k=5),
            }
            retrieval_rows.append(ret_metrics)

        resp = answer_question(
            db,
            QueryRequest(
                question=q_text,
                programme=programme,
                academic_year=academic_year,
                retrieval_config=req.retrieval_config,
                top_k=req.top_k,
            ),
        )
        cited_excerpts = [c.excerpt or "" for c in resp.citations]
        wrong_ver = bool(
            expected_doc
            and resp.status == "answered"
            and resp.citations
            and all(c.document_id != expected_doc for c in resp.citations)
        )
        rag_rows.append(
            {
                "question_id": item.get("id"),
                "category": item.get("category"),
                "expected_status": expected_status,
                "actual_status": resp.status,
                "citation_count": len(resp.citations),
                "faithfulness": compute_faithfulness(resp.answer or "", cited_excerpts),
                "wrong_version": wrong_ver,
                "latency_ms": resp.latency_ms,
            }
        )

    ret_summary = aggregate_retrieval_metrics(retrieval_rows)
    rag_summary = summarize_rag_metrics(rag_rows)
    combined_metrics = {**ret_summary, **rag_summary}

    config_payload = {
        "evaluation_id": eval_id,
        "chunk_strategy": req.chunk_strategy,
        "chunk_size": req.chunk_size,
        "chunk_overlap": req.chunk_overlap,
        "embedding_model": req.embedding_model,
        "retrieval_config": req.retrieval_config,
        "top_k": req.top_k,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    (exp_dir / "config.json").write_text(json.dumps(config_payload, indent=2), encoding="utf-8")
    (exp_dir / "retrieval_results.json").write_text(json.dumps(retrieval_rows, indent=2), encoding="utf-8")
    (exp_dir / "metrics.json").write_text(json.dumps(combined_metrics, indent=2), encoding="utf-8")

    rec = EvaluationRunRecord(
        evaluation_id=eval_id,
        config_json=config_payload,
        metrics_json=combined_metrics,
        retrieval_results_json=retrieval_rows,
        dataset_version="v1.0",
    )
    db.merge(rec)
    db.commit()

    return {"evaluation_id": eval_id, "config": config_payload, "metrics": combined_metrics}
