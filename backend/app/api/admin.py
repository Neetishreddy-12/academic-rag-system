"""Administrator RBAC dependency and audit endpoints."""

from __future__ import annotations

from typing import Optional
from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.config import settings
from app.database.db import get_db
from app.database.models import AuditLogRecord
from app.database.supabase_client import supabase_adapter

router = APIRouter(prefix="/api/admin", tags=["admin"])


def is_admin_authorized(
    x_admin_token: Optional[str] = None,
    authorization: Optional[str] = None,
) -> bool:
    """Verify either configured Admin API token or valid Supabase Admin JWT."""
    if x_admin_token and x_admin_token == settings.admin_api_token:
        return True
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
        if token == settings.admin_api_token:
            return True
        user = supabase_adapter.verify_user_jwt(token)
        if user and user.get("app_metadata", {}).get("role") == "admin":
            return True
    return False


def require_admin(
    x_admin_token: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
) -> str:
    """Reject non-admin access to document upload, approval, ingestion, and evaluation runs."""
    if not is_admin_authorized(x_admin_token=x_admin_token, authorization=authorization):
        raise HTTPException(
            status_code=403,
            detail="Administrator privileges required for this operation.",
        )
    return "admin"


@router.get("/audit-logs")
def get_audit_logs(
    limit: int = 50,
    _: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(AuditLogRecord)
        .order_by(AuditLogRecord.created_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "log_id": r.log_id,
            "actor": r.actor,
            "action": r.action,
            "target_id": r.target_id,
            "details": r.details_json,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]
