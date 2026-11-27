"""Application settings loaded from environment variables."""

from __future__ import annotations

from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict

APP_DIR = Path(__file__).resolve().parent
BACKEND_DIR = APP_DIR.parent
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Configuration for the Academic Intelligence Assistant."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Academic Intelligence Assistant"
    app_env: str = "development"
    log_level: str = "INFO"

    # Database & Supabase
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'academic_rag.db').as_posix()}"
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""
    supabase_storage_bucket: str = "official-documents"

    # Vector Store
    vector_store_backend: str = "memory"  # supabase | qdrant | chroma | memory
    qdrant_url: str = "http://localhost:6333"
    qdrant_collection: str = "academic_chunks"

    # Embeddings & Chunking
    embedding_model: str = "all-MiniLM-L6-v2"
    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    use_cross_encoder: bool = False
    chunk_strategy: str = "section_aware"
    chunk_size: int = 512
    chunk_overlap: int = 64
    top_k: int = 5
    rrf_k: int = 60

    # Confidence & Refusal
    min_relevance_threshold: float = 0.22
    min_confidence_threshold: float = 0.45

    # LLM Generation
    llm_provider: str = "extractive"  # gemini | openai | ollama | extractive
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:3b"

    # Auth & Security
    admin_api_token: str = "change-me-admin-secret"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Filesystem Directories
    documents_dir: Path = PROJECT_ROOT / "documents"
    evaluation_dir: Path = PROJECT_ROOT / "evaluation"
    experiments_dir: Path = PROJECT_ROOT / "experiments"

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def supabase_enabled(self) -> bool:
        return bool(self.supabase_url and (self.supabase_service_role_key or self.supabase_anon_key))

    def ensure_dirs(self) -> None:
        for sub in ("raw", "approved", "processed"):
            (self.documents_dir / sub).mkdir(parents=True, exist_ok=True)
        for writable_dir in (self.evaluation_dir / "results", self.experiments_dir):
            try:
                writable_dir.mkdir(parents=True, exist_ok=True)
            except OSError:
                # Read-only deployment filesystems (e.g. Vercel /var/task) still read committed files
                pass


settings = Settings()
