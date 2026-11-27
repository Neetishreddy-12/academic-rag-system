"""Vercel Serverless Python entrypoint exposing the FastAPI application."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Use /tmp for ephemeral filesystem writes on Vercel serverless
os.environ.setdefault("ACADEMIC_RAG_OFFLINE_EMBEDDINGS", "true")
os.environ.setdefault("DOCUMENTS_DIR", "/tmp/academic_rag/documents")
if not os.environ.get("DATABASE_URL"):
    os.environ["DATABASE_URL"] = "sqlite:////tmp/academic_rag.db"

from app.main import app  # noqa: E402, F401
