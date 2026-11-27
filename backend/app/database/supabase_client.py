"""Supabase integration client for Storage, Auth verification, and pgvector RPCs."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional
import httpx

from app.config import settings

logger = logging.getLogger("academic_rag.supabase")


class SupabaseAdapter:
    """Thin HTTP/SDK wrapper for Supabase Storage, Auth, and pgvector RPCs."""

    def __init__(self) -> None:
        self.url = settings.supabase_url.rstrip("/")
        self.key = settings.supabase_service_role_key or settings.supabase_anon_key
        self.bucket = settings.supabase_storage_bucket

    @property
    def is_configured(self) -> bool:
        return bool(self.url and self.key)

    def _headers(self) -> Dict[str, str]:
        return {
            "apikey": self.key,
            "Authorization": f"Bearer {self.key}",
        }

    def upload_file(self, local_path: Path, object_name: str) -> Optional[str]:
        """Upload an official PDF to Supabase Storage bucket; returns storage path or None."""
        if not self.is_configured or not local_path.exists():
            return None
        endpoint = f"{self.url}/storage/v1/object/{self.bucket}/{object_name}"
        try:
            with local_path.open("rb") as f:
                resp = httpx.post(
                    endpoint,
                    headers={**self._headers(), "Content-Type": "application/pdf", "x-upsert": "true"},
                    content=f.read(),
                    timeout=30.0,
                )
            if resp.status_code in (200, 201):
                return f"{self.bucket}/{object_name}"
            logger.warning("Supabase Storage upload failed (%s): %s", resp.status_code, resp.text)
        except Exception as exc:
            logger.warning("Supabase Storage unavailable: %s", exc)
        return None

    def upsert_chunks_rest(self, rows: List[Dict[str, Any]]) -> bool:
        """Upsert chunk rows (with pgvector embeddings) via Supabase PostgREST."""
        if not self.is_configured or not rows:
            return False
        endpoint = f"{self.url}/rest/v1/chunks"
        try:
            resp = httpx.post(
                endpoint,
                headers={
                    **self._headers(),
                    "Content-Type": "application/json",
                    "Prefer": "resolution=merge-duplicates",
                },
                json=rows,
                timeout=30.0,
            )
            if resp.status_code in (200, 201):
                return True
            logger.warning("Supabase chunk upsert failed (%s): %s", resp.status_code, resp.text)
        except Exception as exc:
            logger.warning("Supabase REST upsert failed: %s", exc)
        return False

    def hybrid_search_rpc(
        self,
        query_text: str,
        query_embedding: List[float],
        programme: Optional[str] = None,
        academic_year: Optional[str] = None,
        category: Optional[str] = None,
        match_count: int = 10,
        rrf_k: int = 60,
    ) -> Optional[List[Dict[str, Any]]]:
        """Invoke public.hybrid_search_chunks RPC on Supabase Postgres."""
        if not self.is_configured:
            return None
        endpoint = f"{self.url}/rest/v1/rpc/hybrid_search_chunks"
        payload = {
            "query_text": query_text,
            "query_embedding": query_embedding,
            "filter_programme": programme,
            "filter_academic_year": academic_year,
            "filter_category": category,
            "match_count": match_count,
            "rrf_k": rrf_k,
        }
        try:
            resp = httpx.post(
                endpoint,
                headers={**self._headers(), "Content-Type": "application/json"},
                json=payload,
                timeout=20.0,
            )
            if resp.status_code == 200:
                return resp.json()
            logger.warning("Supabase RPC hybrid_search_chunks failed (%s): %s", resp.status_code, resp.text)
        except Exception as exc:
            logger.warning("Supabase RPC failed: %s", exc)
        return None

    def verify_user_jwt(self, token: str) -> Optional[Dict[str, Any]]:
        """Verify a Supabase Auth JWT and return user metadata if valid."""
        if not self.is_configured or not token:
            return None
        try:
            resp = httpx.get(
                f"{self.url}/auth/v1/user",
                headers={"apikey": self.key, "Authorization": f"Bearer {token}"},
                timeout=10.0,
            )
            if resp.status_code == 200:
                return resp.json()
        except Exception as exc:
            logger.warning("Supabase JWT verification error: %s", exc)
        return None


supabase_adapter = SupabaseAdapter()
