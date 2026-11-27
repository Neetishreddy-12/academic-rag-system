"""Evaluation experiment endpoints (FR20)."""

from __future__ import annotations

from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.admin import require_admin
from app.database.db import get_db
from app.database.models import EvaluationRunRecord
from app.evaluation.experiment_runner import run_evaluation_experiment
from app.schemas.query import EvaluationRunRequest
from app.schemas.response import EvaluationSummaryOut

router = APIRouter(prefix="/api/evaluation", tags=["evaluation"])


@router.post("/run", response_model=EvaluationSummaryOut)
def trigger_evaluation(
    req: EvaluationRunRequest = EvaluationRunRequest(),
    _: str = Depends(require_admin),
    db: Session = Depends(get_db),
) -> EvaluationSummaryOut:
    res = run_evaluation_experiment(db, req)
    return EvaluationSummaryOut(
        evaluation_id=res["evaluation_id"],
        config=res["config"],
        metrics=res["metrics"],
    )


@router.get("", response_model=List[EvaluationSummaryOut])
def list_evaluations(db: Session = Depends(get_db)) -> List[EvaluationSummaryOut]:
    rows = db.query(EvaluationRunRecord).order_by(EvaluationRunRecord.created_at.desc()).all()
    return [
        EvaluationSummaryOut(
            evaluation_id=r.evaluation_id,
            config=r.config_json,
            metrics=r.metrics_json,
            dataset_version=r.dataset_version,
            created_at=r.created_at.isoformat() if r.created_at else None,
        )
        for r in rows
    ]


@router.get("/{evaluation_id}", response_model=EvaluationSummaryOut)
def get_evaluation(evaluation_id: str, db: Session = Depends(get_db)) -> EvaluationSummaryOut:
    rec = db.get(EvaluationRunRecord, evaluation_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Evaluation run not found.")
    return EvaluationSummaryOut(
        evaluation_id=rec.evaluation_id,
        config=rec.config_json,
        metrics=rec.metrics_json,
        dataset_version=rec.dataset_version,
        created_at=rec.created_at.isoformat() if rec.created_at else None,
    )
