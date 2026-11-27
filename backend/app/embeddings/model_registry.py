"""Candidate embedding models from Section 11.1 (never mix models in the same index)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict


@dataclass(frozen=True)
class EmbeddingModelSpec:
    name: str
    dimension: int
    query_prefix: str = ""
    passage_prefix: str = ""
    notes: str = ""


EMBEDDING_MODELS: Dict[str, EmbeddingModelSpec] = {
    "all-MiniLM-L6-v2": EmbeddingModelSpec(
        name="all-MiniLM-L6-v2",
        dimension=384,
        notes="Lightweight, fast, strong baseline for local development",
    ),
    "BAAI/bge-small-en-v1.5": EmbeddingModelSpec(
        name="BAAI/bge-small-en-v1.5",
        dimension=384,
        query_prefix="Represent this sentence for searching relevant passages: ",
        notes="Compact English semantic model",
    ),
    "intfloat/e5-base-v2": EmbeddingModelSpec(
        name="intfloat/e5-base-v2",
        dimension=768,
        query_prefix="query: ",
        passage_prefix="passage: ",
        notes="Alternative architecture requiring query/passage prefixes",
    ),
    "BAAI/bge-base-en-v1.5": EmbeddingModelSpec(
        name="BAAI/bge-base-en-v1.5",
        dimension=768,
        query_prefix="Represent this sentence for searching relevant passages: ",
        notes="Larger BGE variant; higher resource cost",
    ),
}


def get_model_spec(model_name: str) -> EmbeddingModelSpec:
    return EMBEDDING_MODELS.get(model_name, EMBEDDING_MODELS["all-MiniLM-L6-v2"])
